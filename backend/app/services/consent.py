"""DPDP-aligned consent ledger (launch L4).

Separate purposes, each with its own record, version, grant time and revoke
time. Revocation takes effect immediately everywhere because every read goes
through :func:`is_granted`, never a cached boolean.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import ApiError
from app.models.compliance import ConsentRecord
from app.models.user import User

# Purposes the platform understands. Adding one requires a migration for stored
# preferences and a UI string, so keep this list short and explicit.
PURPOSES: dict[str, dict[str, Any]] = {
    "service": {
        "title": "Use PlaceMate",
        "default": True,
        "required": True,
        "description": "Store your resume, interview transcripts and scores so the product works.",
    },
    "college_visibility": {
        "title": "Share my individual readiness with my college",
        "default": False,
        "required": False,
        "description": "Off by default. Officers see aggregates unless you opt in.",
    },
    "analytics_sharing": {
        "title": "Share anonymous usage statistics",
        "default": False,
        "required": False,
        "description": "Pseudonymous funnel counts only. Never names, emails or answers.",
    },
    "research_use": {
        "title": "Use my anonymised data for research",
        "default": False,
        "required": False,
        "description": "Anonymised exports for calibration and fairness studies.",
    },
    "integrity_monitoring": {
        "title": "Interview integrity signal disclosure",
        "default": False,
        "required": False,
        "description": (
            "Tab-hidden and paste events, as metadata only, to label confidence. "
            "Never clipboard contents, webcam or screen capture."
        ),
    },
    "mentor_sharing": {
        "title": "Share my resume and transcript with a mentor",
        "default": False,
        "required": False,
        "description": "Only for a human mock you request. Mentors see the minimum and score blind.",
    },
    "voice_processing": {
        "title": "Process my voice answers",
        "default": False,
        "required": False,
        "description": "Audio is transcribed and deleted immediately; only the transcript is kept.",
    },
    "guardian_consent": {
        "title": "Guardian consent (under 18)",
        "default": False,
        "required": False,
        "description": "Recorded on behalf of a guardian. Required before an under-18 account is active.",
    },
}


def _latest(db: Session, user_id: uuid.UUID, purpose: str) -> ConsentRecord | None:
    return (
        db.query(ConsentRecord)
        .filter(ConsentRecord.user_id == user_id, ConsentRecord.purpose == purpose)
        .order_by(ConsentRecord.created_at.desc(), ConsentRecord.id.desc())
        .first()
    )


def record(
    db: Session,
    user: User,
    purpose: str,
    granted: bool,
    *,
    version: str | None = None,
    source: str = "settings",
    detail: dict[str, Any] | None = None,
) -> ConsentRecord:
    if purpose not in PURPOSES:
        raise ApiError(422, f"Unknown consent purpose: {purpose}", "invalid_purpose")
    now = datetime.now(UTC)
    row = ConsentRecord(
        college_id=user.college_id,
        user_id=user.id,
        purpose=purpose,
        version=version or settings.policy_version,
        granted=granted,
        granted_at=now if granted else None,
        revoked_at=None if granted else now,
        source=source,
        detail=detail or {},
    )
    db.add(row)
    # Keep the legacy boolean in sync for the existing consent switch.
    if purpose == "analytics_sharing" or purpose == "college_visibility":
        user.consent_share_analytics = granted
    db.flush()
    return row


def is_granted(db: Session, user_id: uuid.UUID, purpose: str) -> bool:
    row = _latest(db, user_id, purpose)
    return bool(row and row.granted and row.revoked_at is None)


def snapshot(db: Session, user: User) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for purpose, meta in PURPOSES.items():
        row = _latest(db, user.id, purpose)
        out[purpose] = {
            "granted": bool(row.granted) if row else bool(meta["default"]),
            "version": row.version if row else settings.policy_version,
            "updated_at": row.created_at.isoformat() if row and row.created_at else None,
            "title": meta["title"],
            "description": meta["description"],
            "required": meta["required"],
            "default": meta["default"],
        }
    # Backfill the legacy switch so a pre-ledger account reads correctly.
    legacy = (
        db.query(ConsentRecord)
        .filter(
            ConsentRecord.user_id == user.id,
            ConsentRecord.purpose == "analytics_sharing",
        )
        .count()
    )
    if legacy == 0 and user.consent_share_analytics:
        out["college_visibility"]["granted"] = True
        out["analytics_sharing"]["granted"] = True
    return out


def backfill_for_user(db: Session, user: User) -> None:
    """Write default ledger rows once, at registration or first login."""
    for purpose, meta in PURPOSES.items():
        if _latest(db, user.id, purpose) is None:
            granted = bool(meta["default"])
            if purpose == "college_visibility" or purpose == "analytics_sharing":
                granted = bool(user.consent_share_analytics)
            db.add(
                ConsentRecord(
                    college_id=user.college_id,
                    user_id=user.id,
                    purpose=purpose,
                    version=settings.policy_version,
                    granted=granted,
                    granted_at=datetime.now(UTC) if granted else None,
                    source="registration",
                )
            )
    db.flush()


def require(db: Session, user: User, purpose: str) -> None:
    if not is_granted(db, user.id, purpose):
        raise ApiError(
            403,
            f"This action needs consent: {PURPOSES[purpose]['title']}",
            "consent_required",
        )


def college_visibility(db: Session, user_id: uuid.UUID) -> bool:
    return is_granted(db, user_id, "college_visibility")


def research_allowed(db: Session, user_id: uuid.UUID) -> bool:
    return is_granted(db, user_id, "research_use")
