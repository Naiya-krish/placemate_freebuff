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
