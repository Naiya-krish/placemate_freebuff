"""Retry, 429 backoff and circuit breaker shared by every LLM provider.

Google's budget alerts notify; they do not stop spend. This module plus the
application-level caps in :mod:`app.services.cost` keep a runaway call loop from
costing money or hammering a quota-limited API.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)

RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}


class CircuitOpenError(RuntimeError):
    """The breaker is open; callers must degrade gracefully, never fake a score."""


@dataclass
class CircuitBreaker:
    failure_threshold: int = 5
    cooldown_seconds: int = 60
    failures: int = 0
    opened_at: float | None = None
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def allow(self) -> bool:
        with self._lock:
            if self.opened_at is None:
                return True
            if time.monotonic() - self.opened_at >= self.cooldown_seconds:
                # Half-open: let one call through to probe recovery.
                self.opened_at = None
                self.failures = 0
                return True
            return False

    def record_success(self) -> None:
        with self._lock:
            self.failures = 0
            self.opened_at = None

    def record_failure(self) -> None:
        with self._lock:
            self.failures += 1
            if self.failures >= self.failure_threshold:
                self.opened_at = time.monotonic()


_breakers: dict[str, CircuitBreaker] = {}
_breaker_lock = threading.Lock()


def breaker_for(name: str) -> CircuitBreaker:
    with _breaker_lock:
        if name not in _breakers:
            _breakers[name] = CircuitBreaker(
                failure_threshold=settings.llm_circuit_breaker_failures,
                cooldown_seconds=settings.llm_circuit_breaker_cooldown_seconds,
            )
        return _breakers[name]


def _is_retryable(exc: Exception) -> bool:
    status = getattr(exc, "status_code", None)
    if isinstance(status, int) and status in RETRYABLE_STATUS:
        return True
    text = str(exc).lower()
    return any(
        marker in text
        for marker in ("429", "quota", "resource exhausted", "rate limit", "timeout", "unavailable")
    )


def call_with_resilience[T](
    fn: Callable[[], T],
    *,
    provider: str,
    attempts: int | None = None,
    on_error: Callable[[Exception], Any] | None = None,
) -> T:
    """Run ``fn`` with bounded retries and a circuit breaker.

    A 429/quota error backs off exponentially (respecting ``Retry-After`` when
    the exception exposes it). The breaker opens after repeated failures so the
    rest of the request path returns a friendly "AI is busy" message instead of
    stacking timeouts.
    """
    breaker = breaker_for(provider)
    if not breaker.allow():
        raise CircuitOpenError(f"{provider} circuit is open; retry later")
    limit = attempts or settings.llm_max_retries
    last: Exception | None = None
    for attempt in range(max(1, limit)):
        try:
            result = fn()
            breaker.record_success()
            return result
        except Exception as exc:  # noqa: BLE001 - provider surface
            last = exc
            if on_error is not None:
                on_error(exc)
            if not _is_retryable(exc) or attempt == limit - 1:
                breaker.record_failure()
                raise
            retry_after = getattr(exc, "retry_after", None)
            delay = (
                float(retry_after)
                if retry_after
                else (settings.llm_retry_backoff_seconds * (2**attempt))
            )
            logger.warning(
                "llm_retry provider=%s attempt=%s delay=%.1fs error=%s",
                provider,
                attempt + 1,
                delay,
                type(exc).__name__,
            )
            time.sleep(min(delay, 30))
    assert last is not None
    raise last
