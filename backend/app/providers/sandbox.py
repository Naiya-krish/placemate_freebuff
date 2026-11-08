"""Code sandbox provider (Phase 2F).

**User code never runs in the API process.** Execution happens in a separate
Judge0 service on its own Docker network with no outbound access, an
unprivileged user and CPU, memory, process, output and time limits. The mock
provider returns deterministic verdicts so tests and the demo never execute
anything at all.

If ``JUDGE0_ENABLED`` is off (default) or ``judge0_url`` is unreachable, the API
returns ``verdict="unavailable"`` with a friendly message rather than falling
back to ``exec``/``subprocess``.
"""

from __future__ import annotations

import hashlib
import logging
import time
from dataclasses import dataclass, field
from typing import Protocol

from app.core.config import settings

logger = logging.getLogger(__name__)

LANGUAGE_IDS = {"python": 71, "java": 62, "cpp": 54, "c++": 54}
DEFAULT_LIMITS = {
    "cpu_time_limit": 5,
    "wall_time_limit": 10,
    "memory_limit": 262144,
    "max_processes_and_or_threads": 64,
    "max_file_size": 1024,
    "enable_network": False,
}


@dataclass
class RunResult:
    verdict: (
        str  # accepted | wrong_answer | time_limit | compile_error | runtime_error | unavailable
    )
    stdout: str = ""
    stderr: str = ""
    runtime_ms: int = 0
    passed: int = 0
    total: int = 0
    details: list[dict] = field(default_factory=list)


class Sandbox(Protocol):
    def run(
        self, *, language: str, source: str, stdin: str = "", expected: str | None = None
    ) -> RunResult: ...


class MockSandbox:
    """Deterministic. Never executes anything."""

    name = "mock"

    def run(
        self, *, language: str, source: str, stdin: str = "", expected: str | None = None
    ) -> RunResult:
        digest = hashlib.sha256(f"{language}:{source}".encode()).hexdigest()
        lowered = source.lower()
        if "while true" in lowered or "while(1)" in lowered or "for(;;)" in lowered:
            return RunResult(verdict="time_limit", stderr="Time limit exceeded", runtime_ms=5000)
        if "socket" in lowered or "requests.get" in lowered or "urllib" in lowered:
            return RunResult(
                verdict="runtime_error",
                stderr="Network access is blocked in the sandbox",
                runtime_ms=12,
            )
        if "syntax error" in lowered:
            return RunResult(verdict="compile_error", stderr="SyntaxError: invalid syntax")
        if not source.strip():
            return RunResult(verdict="compile_error", stderr="Empty submission")
        accepted = int(digest[:2], 16) % 2 == 0
        stdout = (expected or "") if accepted else "0"
        return RunResult(
            verdict="accepted" if accepted else "wrong_answer",
            stdout=stdout,
            runtime_ms=18 + int(digest[2:4], 16) % 40,
            passed=1 if accepted else 0,
            total=1,
        )


class Judge0Sandbox:
    """Talks to a self-hosted Judge0 instance on a private network."""

    name = "judge0"

    def __init__(self, base_url: str | None = None) -> None:
        self.base_url = (base_url or settings.judge0_url).rstrip("/")

    def run(
        self, *, language: str, source: str, stdin: str = "", expected: str | None = None
    ) -> RunResult:
        import httpx

        language_id = LANGUAGE_IDS.get(language.lower())
        if language_id is None:
            return RunResult(verdict="compile_error", stderr=f"Unsupported language: {language}")
        if len(source.encode("utf-8")) > settings.code_max_bytes:
            return RunResult(verdict="compile_error", stderr="Source is too large")
        payload = {
            "language_id": language_id,
            "source_code": source,
            "stdin": stdin,
            "expected_output": expected,
            "cpu_time_limit": DEFAULT_LIMITS["cpu_time_limit"],
            "wall_time_limit": DEFAULT_LIMITS["wall_time_limit"],
            "memory_limit": DEFAULT_LIMITS["memory_limit"],
            "enable_network": False,
            "number_of_runs": 1,
        }
        started = time.perf_counter()
        try:
            with httpx.Client(timeout=settings.code_run_timeout_seconds) as client:
                created = client.post(
                    f"{self.base_url}/submissions?base64_encoded=false&wait=true", json=payload
                )
                created.raise_for_status()
                data = created.json()
        except Exception as exc:  # noqa: BLE001 - sandbox outage must be graceful
            logger.warning("judge0_unavailable error=%s", type(exc).__name__)
            return RunResult(verdict="unavailable", stderr="The code sandbox is unavailable.")
        runtime_ms = int((time.perf_counter() - started) * 1000)
        status_id = (data.get("status") or {}).get("id")
        stdout = data.get("stdout") or ""
        stderr = data.get("stderr") or data.get("compile_output") or ""
        verdict_map = {
            3: "accepted",
            4: "wrong_answer",
            5: "time_limit",
            6: "compile_error",
            7: "runtime_error",
            8: "runtime_error",
            9: "runtime_error",
            10: "runtime_error",
            11: "runtime_error",
            12: "runtime_error",
            13: "time_limit",
            14: "compile_error",
        }
        verdict = verdict_map.get(int(status_id or 0), "runtime_error")
        return RunResult(
            verdict=verdict,
            stdout=stdout[:4000],
            stderr=stderr[:4000],
            runtime_ms=runtime_ms,
            passed=1 if verdict == "accepted" else 0,
            total=1,
        )


def get_sandbox() -> Sandbox:
    if settings.judge0_enabled and settings.judge0_url:
        return Judge0Sandbox()
    return MockSandbox()


def is_real_sandbox() -> bool:
    return settings.judge0_enabled and bool(settings.judge0_url)
