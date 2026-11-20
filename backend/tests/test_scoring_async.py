"""Scoring must not run inside the WebSocket request (slice A5).

A slow or failing model call used to hold the interview socket open. Scoring is
now queued by default; the synchronous path is an explicit configuration choice
for environments with no Redis, and that choice is logged.
"""

from __future__ import annotations

import pytest

from app.core.config import settings


def test_scoring_is_async_by_default() -> None:
    # The default must be the queue: holding a socket during a paid model call is
    # the defect, not the feature.
    assert settings.scoring_async_enabled is True


def test_enqueue_returns_false_when_async_is_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.api.routes import interviews as routes

    monkeypatch.setattr(settings, "scoring_async_enabled", False)
    # No DB access is needed on this path; it returns before touching the session.
    assert routes._enqueue_scoring(None, _StubInterview()) is False


def test_enqueue_returns_false_when_redis_is_unreachable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.api.routes import interviews as routes

    monkeypatch.setattr(settings, "scoring_async_enabled", True)
    # A DSN nothing listens on: the push must fail fast, not hang the request.
    monkeypatch.setattr(settings, "redis_url", "redis://127.0.0.1:6399/0")
    monkeypatch.setattr(settings, "scoring_async_timeout_seconds", 0.5)
    assert routes._enqueue_scoring(None, _StubInterview()) is False


class _StubInterview:
    """Minimal stand-in: the enqueue path only reads ``id``."""

    import uuid as _uuid

    id = _uuid.UUID("00000000-0000-0000-0000-000000000001")


def test_finish_marks_completed_before_any_model_call() -> None:
    """A scoring failure must never leave the interview stuck in ACTIVE.

    The WS handler flips the status before enqueueing. Pinned here so a refactor
    cannot move the model call back in front of the state change.
    """
    import inspect

    from app.api.routes import interviews as routes

    source = inspect.getsource(routes.interview_ws)
    finish = source.split('elif kind == "finish"', 1)[1].split("else:", 1)[0]
    completed_at = finish.index("InterviewStatus.COMPLETED.value")
    queue_call = finish.index("_enqueue_scoring")
    inline = finish.index("finish_interview")
    assert completed_at < queue_call, "status must be set before enqueueing"
    assert completed_at < inline, "status must be set before the inline scorer"
