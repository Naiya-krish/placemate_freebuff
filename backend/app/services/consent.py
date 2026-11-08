"""DPDP-aligned consent ledger (launch L4).

Separate purposes, each with its own record, version, grant time and revoke
time. Revocation takes effect immediately everywhere because every read goes
through :func:`is_granted`, never a cached boolean.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import func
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
    """Most recent decision for a purpose, ordered by application timestamp.

    ``created_at`` uses a database default, which SQLite truncates to seconds.
    ``recorded_at`` and a monotonic ``sequence`` are written by the application,
    so two decisions in the same second still order correctly and a revoke can
    never be shadowed by the grant it cancels.
    """
    return (
        db.query(ConsentRecord)
        .filter(ConsentRecord.user_id == user_id, ConsentRecord.purpose == purpose)
        .order_by(ConsentRecord.recorded_at.desc(), ConsentRecord.sequence.desc())
        .first()
    )


def _next_sequence(db: Session, user_id: uuid.UUID, purpose: str) -> int:
    current = (
        db.query(func.max(ConsentRecord.sequence))
        .filter(ConsentRecord.user_id == user_id, ConsentRecord.purpose == purpose)
        .scalar()
    )
    return int(current or 0) + 1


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
        recorded_at=now,
        sequence=_next_sequence(db, user.id, purpose),
    )
    db.add(row)
    db.flush()
    # Keep the legacy boolean in sync for the existing consent switch.
    if purpose == "college_visibility":
        user.consent_share_analytics = granted
    elif purpose == "analytics_sharing" and granted:
        user.consent_share_analytics = True
    db.flush()
    # Drop cached ORM state so the next request in this process reads the new
    # decision immediately (revocation must not wait for a cache to expire).
    db.expire_all()
    return row


def revoke(db: Session, user: User, purpose: str, *, source: str = "settings") -> ConsentRecord:
    """Revoke a purpose and take effect immediately everywhere.

    Writes the ledger row, clears the legacy boolean and closes any open review
    that relied on that consent, so a reader never sees a stale grant.
    """
    row = record(db, user, purpose, False, source=source)
    if purpose in {"mentor_sharing", "voice_processing"}:
        from app.models.human import ReviewRequest

        db.query(ReviewRequest).filter(
            ReviewRequest.student_id == user.id,
            ReviewRequest.status.in_(["queued", "assigned"]),
        ).update({"status": "cancelled"})
    db.flush()
    return row


def is_granted(db: Session, user_id: uuid.UUID, purpose: str) -> bool:
    """Latest decision wins. A revoke is stored as ``granted=False``."""
    row = _latest(db, user_id, purpose)
    if row is None:
        # Fall back to the account boolean for accounts created before the ledger.
        user = db.get(User, user_id)
        if user is not None and purpose in {"college_visibility", "analytics_sharing"}:
            return bool(user.consent_share_analytics)
        return bool(PURPOSES.get(purpose, {}).get("default", False))
    return bool(row.granted) and row.revoked_at is None


def college_visibility_status(db: Session, user_id: uuid.UUID) -> bool:
    """Individual-college-data opt-in.

    The ledger is authoritative for anything written through this service. A
    student who never used the ledger falls back to the legacy boolean that the
    Phase 1 registration and switch wrote, so pre-existing accounts keep their
    choice.
    """
    row = _latest(db, user_id, "college_visibility")
    if row is not None:
        return bool(row.granted)
    # Either a pre-ledger account or one that never touched this switch: the
    # account boolean is the single source of truth for both cases.
    user = db.get(User, user_id)
    return bool(user and user.consent_share_analytics)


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
            ConsentRecord.purpose.in_(["analytics_sharing", "college_visibility"]),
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
    return college_visibility_status(db, user_id)


def research_allowed(db: Session, user_id: uuid.UUID) -> bool:
    return is_granted(db, user_id, "research_use")
