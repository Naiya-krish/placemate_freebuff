"""Feature-flag helpers.

Every non-MVP feature ships behind a flag, off by default until its slice passes.
Flags are read from :mod:`app.core.config` so a single ``.env`` drives both the
API and the web client (the web reads them from ``GET /config``).
"""

from __future__ import annotations

from fastapi import HTTPException, status

from app.core.config import settings

# Grouped for the settings UI and documentation.
FLAG_GROUPS: dict[str, list[str]] = {
    "phase1_launch": [
        "INTEGRITY_ENABLED",
        "ANALYTICS_ENABLED",
        "STUDY_ENABLED",
        "OCR_FALLBACK_ENABLED",
        "SIGNUP_ENABLED",
    ],
    "phase2": [
        "I18N_ENABLED",
        "TRACKS_ENABLED",
        "ROADMAP_ENABLED",
        "HUMAN_MOCK_ENABLED",
        "MENTOR_REVIEW_ENABLED",
        "PEER_ROUNDS_ENABLED",
        "LIVE_SESSIONS_ENABLED",
        "VOICE_ENABLED",
        "APTITUDE_ENABLED",
        "CODING_TESTS_ENABLED",
        "GD_ENABLED",
        "ASSESSMENT_MODE_ENABLED",
        "INTEGRITY_SIGNALS_ENABLED",
    ],
    # Phase B — the differentiator. Always in ``/config`` (the web reads flags from
    # there), so a missing entry would quietly hide a shipped slice.
    "phase_b": [
        "INTERVIEW_PLAN_ENABLED",
        "PROJECT_INTERVIEW_ENABLED",
        "INTERVIEW_PROBING_ENABLED",
        "INTERVIEW_PER_QUESTION_SCORES",
        "HR_DEPTH_ENABLED",
    ],
}


def is_enabled(flag: str) -> bool:
    return settings.flag(flag)


def require_flag(flag: str) -> None:
    """Raise 404 (not 403) so an off flag does not reveal the feature exists."""
    if not is_enabled(flag):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Not found",
        )


def all_flags() -> dict[str, bool]:
    names = {name for group in FLAG_GROUPS.values() for name in group}
    # Never let a shipped flag disappear from /config because a group forgot it.
    from app.core.config import FLAG_NAMES

    names.update(FLAG_NAMES)
    return {name: settings.flag(name) for name in sorted(names)}


def public_flags() -> dict[str, bool]:
    """Flags safe to expose to the browser."""
    return all_flags()
