"""slowapi limiter, per-user keys and a lightweight WebSocket guard."""

from __future__ import annotations

import time
from collections import defaultdict, deque

from slowapi import Limiter
from slowapi.util import get_remote_address
from starlette.requests import Request

from app.core.config import settings


class FastAPICompatibleLimiter(Limiter):
    """Limiter whose decorator keeps the wrapped endpoint's real signature.

    ``slowapi`` uses ``functools.wraps``, which copies class-body annotations
    as *strings*. FastAPI resolves those strings against the wrapper function,
    so every parameter is mistaken for a query field and the real dependencies
    (current user, DB session) are silently dropped. Pointing
    ``__signature__`` at the wrapped function fixes it without patching slowapi.
    """

    def limit(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        slowapi_decorator = super().limit(*args, **kwargs)

        def decorator(func):  # type: ignore[no-untyped-def]
            wrapped = slowapi_decorator(func)
            import inspect
            import sys
            import typing

            module = sys.modules.get(func.__module__)
            try:
                hints = typing.get_type_hints(
                    func,
                    globalns=vars(module) if module else None,
                    include_extras=True,
                )
            except Exception:  # pragma: no cover - defensive
                hints = {}
            original = inspect.signature(func)
            # Build the signature from CONCRETE annotation objects. Passing the
            # original signature makes inspect re-evaluate string annotations
            # lazily, which is exactly what FastAPI then fails to resolve.
            parameters = [
                param.replace(annotation=hints.get(name, param.annotation))
                for name, param in original.parameters.items()
            ]
            wrapped.__signature__ = original.replace(  # type: ignore[attr-defined]
                parameters=parameters,
                return_annotation=hints.get("return", original.return_annotation),
            )
            wrapped.__annotations__ = hints or getattr(func, "__annotations__", {})
            return wrapped

        return decorator


limiter = FastAPICompatibleLimiter(
    key_func=get_remote_address,
    default_limits=[settings.rate_limit_default],
    storage_uri=settings.rate_limit_storage_uri,
    headers_enabled=False,
)


def user_or_ip(request: Request) -> str:
    auth = request.headers.get("authorization", "")
    if auth.startswith("Bearer "):
        import hashlib

        return hashlib.sha256(auth[7:].encode()).hexdigest()[:24]
    return get_remote_address(request)


class SocketRateGuard:
    """In-process sliding window for WebSocket messages (per connection)."""

    def __init__(self, limit: int = 60, window_seconds: int = 60) -> None:
        self.limit = limit
        self.window = window_seconds
        self.events: deque[float] = deque()

    def allow(self) -> bool:
        now = time.monotonic()
        while self.events and now - self.events[0] > self.window:
            self.events.popleft()
        if len(self.events) >= self.limit:
            return False
        self.events.append(now)
        return True


_hint_counts: defaultdict[str, int] = defaultdict(int)


def note_hint(interview_id: str) -> int:
    _hint_counts[interview_id] += 1
    return _hint_counts[interview_id]
