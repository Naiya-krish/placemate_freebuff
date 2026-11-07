"""Public runtime configuration for the web client.

Exposes feature flags, supported languages and limits. Never exposes secrets,
model names or credentials.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.core.config import settings
from app.core.flags import FLAG_GROUPS, public_flags

router = APIRouter(tags=["config"])


@router.get("/config")
def runtime_config() -> dict:
    return {
        "app_name": settings.app_name,
        "api_version": settings.api_version,
        "env": settings.env,
        "demo_mode": settings.demo_mode,
        "policy_version": settings.policy_version,
        "calibration_passed": settings.calibration_passed,
        "flags": public_flags(),
        "flag_groups": FLAG_GROUPS,
        "languages": ["en", "hi", "bn"],
        "limits": {
            "max_upload_mb": settings.max_upload_mb,
            "min_group_size": settings.min_group_size,
            "voice_max_utterance_seconds": settings.voice_max_utterance_seconds,
            "code_max_bytes": settings.code_max_bytes,
            "interview_question_seconds": settings.interview_question_seconds,
        },
        "score_disclaimer": "Practice guidance, not a hiring decision.",
    }
