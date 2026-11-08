"""Text-to-speech provider with a deterministic mock (Phase 2E).

The interview always shows the question as text as well, so a missing TTS never
blocks a voice interview (accessibility requirement).
"""

from __future__ import annotations

import hashlib
import struct
from dataclasses import dataclass
from typing import Protocol

from app.core.config import settings


@dataclass
class SpeechResult:
    audio: bytes
    mime_type: str
    seconds: float
    provider: str = "mock"


class TTSProvider(Protocol):
    def synthesise(self, text: str, *, language: str = "en") -> SpeechResult: ...


class MockTTS:
    """Produces a short, valid WAV so the browser has something to play."""

    name = "mock"

    def synthesise(self, text: str, *, language: str = "en") -> SpeechResult:
        words = max(1, len(text.split()))
        seconds = min(20.0, 0.35 * words)
        sample_rate = 16000
        frames = int(seconds * sample_rate)
        seed = int(hashlib.sha256(text.encode("utf-8")).hexdigest()[:4], 16)
        data = bytearray()
        for i in range(frames):
            # A quiet, deterministic tone is enough for tests and UI checks.
            value = int(1200 * ((i // ((seed % 40) + 20)) % 2 * 2 - 1))
            data += struct.pack("<h", value)
        header = b"RIFF" + struct.pack("<I", 36 + len(data)) + b"WAVEfmt "
        header += struct.pack("<IHHIIHH", 16, 1, 1, sample_rate, sample_rate * 2, 2, 16)
        header += b"data" + struct.pack("<I", len(data))
        return SpeechResult(
            audio=header + bytes(data),
            mime_type="audio/wav",
            seconds=seconds,
            provider=self.name,
        )


class GoogleTTS:
    name = "google"

    def synthesise(self, text: str, *, language: str = "en") -> SpeechResult:
        try:
            import google.auth
            import httpx
            from google.auth.transport.requests import Request as GoogleRequest
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("google-auth and httpx are required for Google TTS") from exc
        credentials, _ = google.auth.default(
            scopes=["https://www.googleapis.com/auth/cloud-platform"]
        )
        credentials.refresh(GoogleRequest())
        language_code = {"en": "en-IN", "hi": "hi-IN", "bn": "bn-IN"}.get(language, "en-IN")
        response = httpx.post(
            "https://texttospeech.googleapis.com/v1/text:synthesize",
            json={
                "input": {"text": text[:1000]},
                "voice": {"languageCode": language_code},
                "audioConfig": {"audioEncoding": "MP3"},
            },
            headers={"Authorization": f"Bearer {credentials.token}"},
            timeout=30,
        )
        response.raise_for_status()
        import base64

        audio = base64.b64decode(response.json()["audioContent"])
        return SpeechResult(
            audio=audio,
            mime_type="audio/mpeg",
            seconds=max(1.0, len(text.split()) * 0.35),
            provider=self.name,
        )


def get_tts_provider() -> TTSProvider:
    if settings.tts_provider.lower() == "google" and settings.google_cloud_project:
        return GoogleTTS()
    return MockTTS()
