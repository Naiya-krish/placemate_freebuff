"""Transactional email with a mock outbox (Phase 2D reminders, invites).

In development the mock appends messages to ``storage/outbox.jsonl`` so tests and
the UI can assert a reminder was "sent" without a real mail server. Production
uses SMTP with SPF and DKIM configured on the sending domain (see SETUP).
"""

from __future__ import annotations

import json
import logging
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

from app.core.config import settings

logger = logging.getLogger(__name__)
OUTBOX = Path(settings.storage_local_dir).resolve().parent / "outbox.jsonl"


@dataclass
class EmailMessage:
    to: str
    subject: str
    body: str
    kind: str = "transactional"
    meta: dict[str, str] = field(default_factory=dict)
    sent_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())


class EmailProvider(Protocol):
    def send(self, message: EmailMessage) -> str: ...


class MockEmail:
    name = "mock"

    def send(self, message: EmailMessage) -> str:
        OUTBOX.parent.mkdir(parents=True, exist_ok=True)
        with OUTBOX.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(asdict(message), default=str) + "\n")
        logger.info("email_mock_sent kind=%s", message.kind)
        return f"mock:{message.kind}"


class SMTPEmail:
    name = "smtp"

    def send(self, message: EmailMessage) -> str:
        import smtplib
        from email.message import EmailMessage as StdEmail

        if not settings.smtp_host:
            raise RuntimeError("SMTP_HOST is required for email_provider=smtp")
        mail = StdEmail()
        mail["From"] = settings.email_from
        mail["To"] = message.to
        mail["Subject"] = message.subject
        mail.set_content(message.body)
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as client:
            client.starttls()
            if settings.smtp_user:
                client.login(settings.smtp_user, settings.smtp_password)
            client.send_message(mail)
        return f"smtp:{message.kind}"


def get_email_provider() -> EmailProvider:
    if settings.email_provider.lower() == "smtp" and settings.smtp_host:
        return SMTPEmail()
    return MockEmail()


def read_outbox(limit: int = 50) -> list[dict]:
    if not OUTBOX.exists():
        return []
    lines = OUTBOX.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines[-limit:]]
