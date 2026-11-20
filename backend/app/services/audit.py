"""Append-only audit log for sensitive reads and writes.

Only ids, action names and small metadata go in here. Never store resume text,
answers, transcripts, emails or any other personal content (AGENTS.md rule 5).
"""

from __future__ import annotations

import hashlib
import uuid
from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from app.models.compliance import AuditLog
from app.models.user import User

SENSITIVE_ACTIONS = {
    "mentor.view_transcript",
    "mentor.view_resume",
    "mentor.submit_score",
    "admin.view_usage",
    "officer.export_individual",
    "account.export",
    "account.delete",
    "score.dispute",
    "data.export",
}


def _hash_ip(request: Request | None) -> str:
    if request is None:
        return ""
    forwarded = request.headers.get("x-forwarded-for", "")
    ip = (forwarded.split(",")[0].strip() if forwarded else "") or (
        request.client.host if request.client else ""
    )
    if not ip:
        return ""
    return hashlib.sha256(ip.encode("utf-8")).hexdigest()[:32]


def log(
    db: Session,
    *,
    actor: User | None,
    action: str,
    subject_kind: str = "",
    subject_id: uuid.UUID | None = None,
    college_id: uuid.UUID | None = None,
    meta: dict[str, Any] | None = None,
    request: Request | None = None,
) -> AuditLog:
    row = AuditLog(
        college_id=college_id or (actor.college_id if actor else None),
        actor_id=actor.id if actor else None,
        actor_role=actor.role if actor else "system",
        action=action[:80],
        subject_kind=subject_kind[:40],
        subject_id=subject_id,
        meta=_scrub(meta or {}),
        ip_hash=_hash_ip(request),
    )
    db.add(row)
    db.flush()
    return row


_PRIVATE_KEYS = {
    "email",
    "name",
    "answer",
    "transcript",
    "resume_text",
    "content",
    "phone",
    "password",
    "token",
}


def _scrub(meta: dict[str, Any]) -> dict[str, Any]:
    clean: dict[str, Any] = {}
    for key, value in meta.items():
        if key.lower() in _PRIVATE_KEYS:
            clean[key] = "[redacted]"
        elif isinstance(value, str | int | float | bool) or value is None:
            clean[key] = value
        elif isinstance(value, list):
            clean[key] = len(value)
        elif isinstance(value, dict):
            clean[key] = len(value)
        else:
            clean[key] = str(type(value).__name__)
    return clean
