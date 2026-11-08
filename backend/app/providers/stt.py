"""Speech-to-text provider with a deterministic mock (Phase 2E).

Privacy rule: raw audio is deleted immediately after transcription. This module
never writes audio to disk beyond the request handler's memory and never logs a
path to a retained file.
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass, field
from typing import Protocol

from app.core.config import settings

logger = logging.getLogger(__name__)


@dataclass
class TranscriptResult:
    text: str
    confidence: float
    low_confidence_spans: list[str] = field(default_factory=list)
    language: str = "en"
    seconds: float = 0.0
    provider: str = "mock"


class STTProvider(Protocol):
    def transcribe(self, audio: bytes, *, language: str = "en") -> TranscriptResult: ...


class MockSTT:
    """Deterministic: the same bytes produce the same text."""

    name = "mock"

    def transcribe(self, audio: bytes, *, language: str = "en") -> TranscriptResult:
        digest = hashlib.sha256(audio or b"silence").hexdigest()
        index = int(digest[:2], 16) % len(_MOCK_ANSWERS)
        text = _MOCK_ANSWERS[index]
        span = "CampusRide"
        return TranscriptResult(
            text=text,
            confidence=0.92,
            low_confidence_spans=[span] if span in text else [],
            language=language,
            seconds=max(1.0, len(audio) / 8000),
            provider=self.name,
        )


_MOCK_ANSWERS = [
    (
        "I owned the backend for CampusRide. I designed the FastAPI service, modelled the "
        "schema in PostgreSQL and added Redis caching that cut p95 latency by 38 percent."
    ),
    (
        "The hardest bug was a cache stampede at peak. I reproduced it with a load test, "
        "added a mutex per key and verified the fix with monitoring."
    ),
    (
        "I would scale the read path first, then shard writes. The trade-off is consistency "
        "versus latency, and I chose latency because reads outnumbered writes ten to one."
    ),
    (
        "In InsightBoard I built the ingestion pipeline and wrote tests for the edge cases. "
        "I learned to measure before optimising."
    ),
]


class GoogleSTT:
    """Google Cloud Speech-to-Text v2 (requires a Google Cloud project)."""

    name = "google"

    def __init__(self) -> None:
        self.language = settings.google_stt_language

    def transcribe(self, audio: bytes, *, language: str = "en") -> TranscriptResult:
        try:
            import google.auth
            import httpx
            from google.auth.transport.requests import Request as GoogleRequest
        except ImportError as exc:  # pragma: no cover - optional dependency
            raise RuntimeError("google-auth and httpx are required for Google STT") from exc
        project = settings.google_cloud_project
        if not project:
            raise RuntimeError("GOOGLE_CLOUD_PROJECT is required for Google STT")
        credentials, _ = google.auth.default(
            scopes=["https://www.googleapis.com/auth/cloud-platform"]
        )
        credentials.refresh(GoogleRequest())
        url = "https://speech.googleapis.com/v1/speech:recognize"
        payload = {
            "config": {
                "encoding": "WEBM_OPUS",
                "languageCode": _google_language(language) or self.language,
                "enableAutomaticPunctuation": True,
            },
            "audio": {"content": _b64(audio)},
        }
        response = httpx.post(
            url,
            json=payload,
            headers={"Authorization": f"Bearer {credentials.token}"},
            timeout=60,
        )
        response.raise_for_status()
        data = response.json()
        results = data.get("results", [])
        text = " ".join(
            r["alternatives"][0]["transcript"] for r in results if r.get("alternatives")
        )
        confidence = results[0]["alternatives"][0].get("confidence", 0.0) if results else 0.0
        return TranscriptResult(
            text=text.strip(),
            confidence=float(confidence),
            language=language,
            seconds=0.0,
            provider=self.name,
        )


def _google_language(code: str) -> str:
    return {"en": "en-IN", "hi": "hi-IN", "bn": "bn-IN"}.get(code, code)


def _b64(data: bytes) -> str:
    import base64

    return base64.b64encode(data).decode("ascii")


def get_stt_provider() -> STTProvider:
    if settings.stt_provider.lower() == "google" and settings.google_cloud_project:
        return GoogleSTT()
    return MockSTT()
