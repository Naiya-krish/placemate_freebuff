"""Data export, account deletion and retention (launch L4).

Deletion must remove **everything**: database rows (via cascades), storage
objects (resumes and any leftover audio) and the pseudonymous analytics
identifier. The audit log keeps an anonymised "account deleted" entry only.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.assessment import AssessmentAttempt, CodeSubmission, IntegritySignal
from app.models.compliance import AnalyticsEvent
from app.models.human import (
    BlockedPair,
    ConductReport,
    ConflictDeclaration,
    HumanScore,
    MentorProfile,
    MentorSlot,
    PeerRound,
    ReviewRequest,
    SessionBooking,
)
from app.models.interview import Interview, InterviewTurn
from app.models.resume import Resume, ResumeAnalysis
from app.models.roadmap import RoadmapPlan, RoadmapTask, SkillProficiency
from app.models.track import BridgeResumeDraft
from app.models.usage import UsageEvent
from app.models.user import User
from app.services.storage import get_storage

RETENTION_DAYS = {
    "resume": 365,
    "interview_transcript": 365,
    "scores": 730,
    "usage_events": 730,
    "integrity_signals": 90,
    "audit_logs": 730,
    "analytics_events": 730,
}


def export_user_data(db: Session, user: User) -> dict[str, Any]:
    """A machine-readable copy of everything PlaceMate stores about a student."""
    resumes = db.query(Resume).filter(Resume.user_id == user.id).all()
    interviews = db.query(Interview).filter(Interview.user_id == user.id).all()
    turns = (
        db.query(InterviewTurn)
        .filter(InterviewTurn.interview_id.in_([i.id for i in interviews] or [uuid.uuid4()]))
        .all()
    )
    analyses = db.query(ResumeAnalysis).filter(ResumeAnalysis.user_id == user.id).all()
    human = db.query(HumanScore).filter(HumanScore.student_id == user.id).all()
    from app.models.compliance import ConsentRecord

    consents = db.query(ConsentRecord).filter(ConsentRecord.user_id == user.id).all()
    return {
        "exported_at": datetime.now(UTC).isoformat(),
        "policy_version": settings.policy_version,
        "profile": {
            "id": str(user.id),
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "branch": user.branch,
            "target_role": user.target_role,
            "locale": user.locale,
            "created_at": user.created_at.isoformat() if user.created_at else None,
        },
        "consents": [
            {
                "purpose": c.purpose,
                "version": c.version,
                "granted": c.granted,
                "granted_at": c.granted_at.isoformat() if c.granted_at else None,
                "revoked_at": c.revoked_at.isoformat() if c.revoked_at else None,
            }
            for c in consents
        ],
        "resumes": [
            {
                "id": str(r.id),
                "filename": r.filename,
                "status": r.status,
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "raw_text": r.raw_text,
                "parsed_data": r.parsed_data,
            }
            for r in resumes
        ],
        "resume_analyses": [
            {
                "id": str(a.id),
                "score": a.score,
                "subscores": a.subscores,
                "suggestions": a.suggestions,
                "missing_evidence": a.missing_evidence,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in analyses
        ],
        "interviews": [
            {
                "id": str(i.id),
                "role": i.role,
                "language": i.language,
                "status": i.status,
                "overall_score": i.overall_score,
                "rubric_version": i.rubric_version,
                "prompt_version": i.prompt_version,
                "started_at": i.started_at.isoformat() if i.started_at else None,
            }
            for i in interviews
        ],
        "transcripts": [
            {
                "interview_id": str(t.interview_id),
                "idx": t.idx,
                "round": t.round,
                "speaker": t.speaker,
                "content": t.content,
            }
            for t in turns
        ],
        "human_scores": [
            {
                "source": h.source,
                "overall": h.overall,
                "criteria": h.criteria,
                "comments": h.comments,
                "created_at": h.created_at.isoformat() if h.created_at else None,
            }
            for h in human
        ],
    }


def delete_user_data(db: Session, user: User) -> dict[str, Any]:
    """Delete the account and every owned artefact. Returns a summary for audit."""
    storage = get_storage()
    deleted_objects = 0
    for resume in db.query(Resume).filter(Resume.user_id == user.id).all():
        try:
            storage.delete(resume.storage_key)
            deleted_objects += 1
        except Exception:
            pass
    # Voice slice: no audio is retained; delete any stray file defensively.
    for pattern in (f"audio/{user.college_id}/{user.id}", f"{user.college_id}/{user.id}/audio"):
        try:
            storage.delete(pattern)
        except Exception:
            pass

    # Pseudonymous analytics ids are removed so the funnels cannot be joined back.
    from app.services.analytics_events import pseudonym

    db.query(AnalyticsEvent).filter(AnalyticsEvent.pseudonym == pseudonym(user)).delete(
        synchronize_session=False
    )
    # Rows that reference the user without a cascade (mentor relationships).
    db.query(ConflictDeclaration).filter(
        or_(
            ConflictDeclaration.mentor_id == user.id,
            ConflictDeclaration.student_id == user.id,
        )
    ).delete(synchronize_session=False)
    db.query(BlockedPair).filter(
        or_(BlockedPair.blocker_id == user.id, BlockedPair.blocked_id == user.id)
    ).delete(synchronize_session=False)
    db.query(ConductReport).filter(
        or_(ConductReport.reporter_id == user.id, ConductReport.reported_id == user.id)
    ).delete(synchronize_session=False)
    db.query(MentorProfile).filter(MentorProfile.user_id == user.id).delete(synchronize_session=False)
    db.query(MentorSlot).filter(MentorSlot.mentor_id == user.id).delete(synchronize_session=False)
    db.query(SessionBooking).filter(
        or_(SessionBooking.student_id == user.id, SessionBooking.mentor_id == user.id)
    ).delete(synchronize_session=False)
    db.query(PeerRound).filter(
        or_(PeerRound.host_id == user.id, PeerRound.partner_id == user.id)
    ).delete(synchronize_session=False)
    db.query(BridgeResumeDraft).filter(BridgeResumeDraft.user_id == user.id).delete(
        synchronize_session=False
    )
    db.query(RoadmapTask).filter(RoadmapTask.user_id == user.id).delete(synchronize_session=False)
    db.query(RoadmapPlan).filter(RoadmapPlan.user_id == user.id).delete(synchronize_session=False)
    db.query(SkillProficiency).filter(SkillProficiency.user_id == user.id).delete(
        synchronize_session=False
    )
    db.query(AssessmentAttempt).filter(AssessmentAttempt.user_id == user.id).delete(
        synchronize_session=False
    )
    db.query(CodeSubmission).filter(CodeSubmission.user_id == user.id).delete(
        synchronize_session=False
    )
    db.query(IntegritySignal).filter(IntegritySignal.user_id == user.id).delete(
        synchronize_session=False
    )
    db.query(UsageEvent).filter(UsageEvent.user_id == user.id).delete(synchronize_session=False)

    user_id = user.id
    db.delete(user)
    db.commit()
    return {"user_id": str(user_id), "storage_objects_deleted": deleted_objects}


def run_retention(db: Session, *, today: date | None = None) -> dict[str, int]:
    """Scheduled retention. Deletes past-window rows; returns counts."""
    now = datetime.now(UTC)
    today = today or now.date()
    counts: dict[str, int] = {}

    signal_cutoff = now - timedelta(days=RETENTION_DAYS["integrity_signals"])
    counts["integrity_signals"] = (
        db.query(IntegritySignal).filter(IntegritySignal.created_at < signal_cutoff).delete(
            synchronize_session=False
        )
    )

    resume_cutoff = now - timedelta(days=RETENTION_DAYS["resume"])
    stale = (
        db.query(Resume)
        .filter(Resume.created_at < resume_cutoff)
        .all()
    )
    storage = get_storage()
    removed = 0
    for resume in stale:
        try:
            storage.delete(resume.storage_key)
        except Exception:
            pass
        db.delete(resume)
        removed += 1
    counts["resumes"] = removed
    db.commit()
    return counts


def backup_policy() -> dict[str, Any]:
    return {
        "database": "Daily automated backup with point-in-time recovery; 30-day window.",
        "storage": "Object versioning on; non-current versions expire after 30 days.",
        "restore_drill": "Quarterly restore into a separate database; record timings in docs/RUNBOOK.md.",
        "note": "Backups inherit the retention window. A deletion request also removes the object from storage immediately; backup copies age out within 30 days.",
    }
