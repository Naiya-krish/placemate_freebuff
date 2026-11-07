"""External service interfaces with a working mock for every one of them.

AGENTS.md rule 7: the app and the whole test suite must run end to end on mocks,
with no paid keys. Each module exposes a ``get_*_provider()`` factory that picks
the configured implementation and falls back to a deterministic mock.

Modules:
    stt       - speech to text (Google STT, mock)
    tts       - text to speech (Google TTS, mock)
    email     - transactional email (SMTP, mock outbox)
    meeting   - video meeting links (external paste, mock)
    sandbox   - code execution (Judge0; never runs user code in the API process)
"""

from app.providers.email import EmailMessage, get_email_provider, read_outbox
from app.providers.meeting import MeetingLink, get_meeting_provider
from app.providers.sandbox import RunResult, get_sandbox, is_real_sandbox
from app.providers.stt import STTProvider, TranscriptResult, get_stt_provider
from app.providers.tts import SpeechResult, TTSProvider, get_tts_provider

__all__ = [
    "EmailMessage",
    "MeetingLink",
    "RunResult",
    "STTProvider",
    "SpeechResult",
    "TTSProvider",
    "TranscriptResult",
    "get_email_provider",
    "get_meeting_provider",
    "get_sandbox",
    "get_stt_provider",
    "get_tts_provider",
    "is_real_sandbox",
    "read_outbox",
]
