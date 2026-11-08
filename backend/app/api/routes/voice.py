"""Voice interview helpers (Phase 2E).

* Raw audio is transcribed **in memory** and never written to storage or disk.
  The response includes ``audio_retained: false`` and a test asserts the storage
  directory stays empty.
* Content scoring uses the transcript only. Delivery metrics (pace, fillers,
  pauses) are computed here and returned separately so they can be shown as
  non-scored coaching tips.

Note: this module deliberately does NOT use ``from __future__ import
annotations`` because FastAPI must resolve ``UploadFile`` at decoration time.
"""

import logging
import re

from fastapi import APIRouter, File, Query, Request, Response, UploadFile
from starlette.concurrency import run_in_threadpool

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.core.errors import ApiError
from app.core.flags import require_flag
from app.core.ratelimit import limiter
from app.models.enums import Role
from app.providers.stt import get_stt_provider
from app.providers.tts import get_tts_provider
from app.schemas.dashboard import UsageSummary
from app.schemas.phase2 import VoiceSpeakIn, VoiceTranscribeOut
from app.services import consent
from app.services.cost import usage_summary

logger = logging.getLogger(__name__)
router = APIRouter(tags=["voice"])

MAX_AUDIO_BYTES = 8 * 1024 * 1024  # ~3 minutes of webm/opus
FILLERS = {"um", "uh", "erm", "like", "you know", "actually", "basically", "so yeah"}
FILLER_PATTERNS = [
    re.compile(rf"\b{re.escape(filler)}\b", re.IGNORECASE)
    for filler in sorted(FILLERS, key=len, reverse=True)
]


def delivery_metrics(text: str, *, duration_seconds: float, language: str) -> dict:
    """Non-scored coaching metrics computed from the transcript."""
    words = re.findall(r"[\w']+", text, flags=re.UNICODE)
    seconds = max(1.0, duration_seconds)
    minutes = seconds / 60
    fillers = sum(len(pattern.findall(text)) for pattern in FILLER_PATTERNS)
    sentences = [s for s in re.split(r"[.!?।]", text) if s.strip()]
    return {
        "words": len(words),
        "words_per_minute": int(len(words) / minutes) if minutes else 0,
        "filler_count": fillers,
        "filler_rate_per_100_words": round(fillers / max(1, len(words)) * 100, 1),
        "avg_sentence_words": round(len(words) / max(1, len(sentences)), 1),
        "pause_note": "Long pauses were not detected; audio is not analysed beyond the transcript.",
        "language": language,
        "scored": False,
        "note": "Delivery tips never change your content score.",
    }


@router.post("/voice/transcribe", response_model=VoiceTranscribeOut)
@limiter.limit(settings.rate_limit_voice)
async def transcribe(
    request: Request,
    user: CurrentUser,
    db: DbSession,
    file: UploadFile = File(...),
    language: str = Query(default="en"),
    duration_seconds: float = Query(default=0, ge=0, le=300),
) -> VoiceTranscribeOut:
    require_flag("VOICE_ENABLED")
    if user.role != Role.STUDENT.value:
        raise ApiError(403, "Voice answers are for student accounts", "forbidden")
    consent.require(db, user, "voice_processing")
    payload = await file.read()
    if not payload:
        raise ApiError(422, "The recording was empty. Please try again.", "empty_audio")
    if len(payload) > MAX_AUDIO_BYTES:
        raise ApiError(
            413, "That recording is too long. Keep it under 3 minutes.", "audio_too_long"
        )

    provider = get_stt_provider()
    result = await run_in_threadpool(provider.transcribe, payload, language=language)
    # The bytes go out of scope here; nothing is persisted.
    del payload
    logger.info("voice_transcribed provider=%s seconds=%.1f", result.provider, result.seconds)
    return VoiceTranscribeOut(
        text=result.text,
        confidence=result.confidence,
        low_confidence_spans=result.low_confidence_spans,
        language=result.language,
        audio_retained=False,
    )


@router.post("/voice/delivery")
def delivery(payload: VoiceSpeakIn, user: CurrentUser, db: DbSession) -> dict:
    """Delivery metrics for an edited transcript. Never affects scoring."""
    require_flag("VOICE_ENABLED")
    return delivery_metrics(payload.text, duration_seconds=60, language=payload.language)


@router.post("/voice/speak")
def speak(payload: VoiceSpeakIn, user: CurrentUser, db: DbSession) -> Response:
    require_flag("VOICE_ENABLED")
    speech = get_tts_provider().synthesise(payload.text, language=payload.language)
    return Response(
        content=speech.audio,
        media_type=speech.mime_type,
        headers={"Cache-Control": "no-store", "X-Audio-Retained": "false"},
    )


@router.get("/voice/usage", response_model=UsageSummary)
def voice_usage(user: CurrentUser, db: DbSession) -> UsageSummary:
    require_flag("VOICE_ENABLED")
    return usage_summary(db, user)
