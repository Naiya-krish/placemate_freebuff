"""Consent ledger, data export, deletion, age gate, legal pages and feedback."""

from __future__ import annotations

import logging
import uuid
from datetime import date, datetime

from fastapi import APIRouter, Request, Response
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.core.errors import ApiError, ForbiddenError
from app.models.compliance import ConsentRecord, FeedbackReport, LegalDocument
from app.schemas.phase2 import (
    AgeDeclaration,
    ConsentState,
    ConsentToggle,
    FeedbackCreate,
    LegalDocumentOut,
)
from app.services import audit, consent, privacy

logger = logging.getLogger(__name__)
router = APIRouter(tags=["privacy"])


@router.get("/consent", response_model=ConsentState)
def read_consent(user: CurrentUser, db: DbSession) -> ConsentState:
    return ConsentState(purposes=consent.snapshot(db, user))


@router.post("/consent", response_model=ConsentState)
def set_consent(
    payload: ConsentToggle, user: CurrentUser, db: DbSession, request: Request
) -> ConsentState:
    if payload.purpose not in consent.PURPOSES:
        raise ApiError(422, "Unknown consent purpose", "invalid_purpose")
    if consent.PURPOSES[payload.purpose]["required"] and not payload.granted:
        raise ApiError(
            422,
            "This consent is required to use PlaceMate. You can delete your account instead.",
            "required_consent",
        )
    if payload.granted:
        consent.record(
            db,
            user,
            payload.purpose,
            True,
            version=payload.version,
            source="settings",
            detail=payload.detail,
        )
    else:
        consent.revoke(db, user, payload.purpose)
    if payload.purpose in {"college_visibility", "analytics_sharing"}:
        audit.log(
            db,
            actor=user,
            action="consent.update",
            subject_kind="consent",
            meta={"purpose": payload.purpose, "granted": payload.granted},
            request=request,
        )
    db.commit()
    db.expire_all()
    return ConsentState(purposes=consent.snapshot(db, db.get(type(user), user.id) or user))


@router.post("/consent/age", response_model=ConsentState)
def declare_age(payload: AgeDeclaration, user: CurrentUser, db: DbSession) -> ConsentState:
    age = (date.today() - payload.date_of_birth).days // 365
    user.date_of_birth = payload.date_of_birth
    user.age_verified = True
    if age < 18:
        if not payload.guardian_consent:
            db.commit()
            raise ApiError(
                403,
                "You need a parent or guardian to confirm before you can continue.",
                "guardian_consent_required",
            )
        user.guardian_consent_recorded = True
        consent.record(
            db,
            user,
            "guardian_consent",
            True,
            source="onboarding",
            detail={"declared_age": age},
        )
    db.commit()
    return ConsentState(purposes=consent.snapshot(db, user))


@router.get("/privacy/export")
def export_data(user: CurrentUser, db: DbSession, request: Request) -> dict:
    audit.log(db, actor=user, action="account.export", request=request)
    db.commit()
    payload = privacy.export_user_data(db, user)
    payload["retention"] = privacy.RETENTION_DAYS
    payload["backup_policy"] = privacy.backup_policy()
    return payload


@router.get("/privacy/inventory")
def data_inventory() -> dict:
    return {
        "retention_days": privacy.RETENTION_DAYS,
        "backup_policy": privacy.backup_policy(),
        "processors": [
            {
                "name": "Google Cloud (Vertex AI / Gemini)",
                "purpose": "Resume parsing, question generation, scoring",
                "data": "Resume text, interview transcript (untrusted data, not used for training)",
            },
            {
                "name": "Google Cloud Storage",
                "purpose": "Resume files",
                "data": "Uploaded PDF/DOCX; deleted with the account",
            },
            {
                "name": "Sentry (optional)",
                "purpose": "Error tracking",
                "data": "No personal data; scrubbing on",
            },
            {
                "name": "PostHog (optional)",
                "purpose": "Pseudonymous funnel counts",
                "data": "Pseudonymous id only",
            },
        ],
    }


@router.get("/legal/{slug}", response_model=LegalDocumentOut)
def legal_document(slug: str, db: DbSession) -> LegalDocument:
    row = (
        db.query(LegalDocument)
        .filter(LegalDocument.slug == slug)
        .order_by(LegalDocument.created_at.desc())
        .first()
    )
    if row is None:
        raise ApiError(404, "Document not found", "not_found")
    return row


@router.get("/legal", response_model=list[LegalDocumentOut])
def legal_index(db: DbSession) -> list[LegalDocument]:
    rows = (
        db.query(LegalDocument)
        .order_by(LegalDocument.slug.asc(), LegalDocument.created_at.desc())
        .all()
    )
    seen: set[str] = set()
    out: list[LegalDocument] = []
    for row in rows:
        if row.slug in seen:
            continue
        seen.add(row.slug)
        out.append(row)
    return out


@router.post("/feedback", status_code=201)
def feedback(payload: FeedbackCreate, user: CurrentUser, db: DbSession) -> dict[str, str]:
    row = FeedbackReport(
        college_id=user.college_id,
        user_id=user.id,
        kind=payload.kind,
        page=payload.page,
        message=payload.message,
    )
    db.add(row)
    db.commit()
    return {"status": "received", "id": str(row.id)}


@router.get("/privacy/consent-history")
def consent_history(user: CurrentUser, db: DbSession) -> list[dict]:
    rows = (
        db.query(ConsentRecord)
        .filter(ConsentRecord.user_id == user.id)
        .order_by(ConsentRecord.created_at.desc())
        .limit(100)
        .all()
    )
    return [
        {
            "purpose": r.purpose,
            "granted": r.granted,
            "version": r.version,
            "granted_at": r.granted_at.isoformat() if r.granted_at else None,
            "revoked_at": r.revoked_at.isoformat() if r.revoked_at else None,
            "source": r.source,
        }
        for r in rows
    ]


def _retention_note() -> str:
    return (
        f"Resumes and transcripts are kept for {privacy.RETENTION_DAYS['resume']} days; "
        "deleting your account removes them immediately."
    )


def ensure_legal_documents(db: Session) -> None:
    """Seed DRAFT legal pages once. Marked draft until legal review."""
    defaults = {
        "terms": (
            "Terms of Use",
            "# Terms of Use\n\n**DRAFT - requires legal review before public launch.**\n\n"
            "PlaceMate is a practice tool for college students. Scores are practice guidance, "
            "never hiring decisions. You agree to use it honestly and not to upload content you "
            "do not own.\n\n"
            "Contact your placement cell for institutional questions.\n",
        ),
        "privacy": (
            "Privacy Policy",
            "# Privacy Policy\n\n**DRAFT - requires legal review before public launch.**\n\n"
            "We process resume and interview data to give you feedback. Your college sees "
            "aggregates only unless you opt in. You can export or delete your data at any time "
            "from Settings.\n",
        ),
        "grievance": (
            "Grievance contact",
            "# Grievance Officer\n\n**DRAFT.**\n\nEmail: grievance@example.edu (replace with "
            "your college's contact before launch). Response within 7 working days.\n",
        ),
        "cookies": (
            "Cookie notice",
            "# Cookie notice\n\n**DRAFT.**\n\nWe use a single HttpOnly refresh cookie to keep you "
            "signed in and a preference cookie for language and theme. No advertising cookies.\n",
        ),
        "integrity": (
            "Assessment integrity policy",
            "# Assessment integrity\n\n**DRAFT - agree with the college before assessments.**\n\n"
            "PlaceMate records metadata only: tab switches, paste events, and answer length changes. "
            "Never clipboard contents, webcam or screen capture. Flags never change a score; a "
            "reviewer decides. You can read your own signal summary and contest it.\n",
        ),
    }
    for slug, (title, body) in defaults.items():
        exists = db.query(LegalDocument).filter(LegalDocument.slug == slug).first()
        if exists is None:
            db.add(
                LegalDocument(
                    slug=slug,
                    title=title,
                    version="1.0",
                    body_markdown=body,
                    draft=True,
                    requires_legal_review=True,
                )
            )
    db.commit()


def require_not_deleted(user: uuid.UUID) -> None:  # pragma: no cover - helper
    if not user:
        raise ForbiddenError("Account not found")
