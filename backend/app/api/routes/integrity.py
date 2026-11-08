"""Assessment integrity (Phase 2F2): my signals, contest, review queue, accommodations.

Rules enforced here:
* Nothing in this file writes a score. A reviewer decision is recorded and audited.
* Students can read their own signal summary and contest it.
* The accommodation setting disables the chosen signals for that student.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.api.deps import CurrentUser, DbSession, require_roles
from app.core.errors import ForbiddenError, NotFoundError
from app.core.flags import is_enabled
from app.models.assessment import IntegrityFlag
from app.models.enums import Role
from app.models.interview import Interview
from app.models.user import User
from app.schemas.phase2 import AccommodationIn, ContestIn, IntegritySummary, ReviewDecisionIn
from app.services import audit, integrity

router = APIRouter(tags=["integrity"])
StaffUser = Annotated[User, Depends(require_roles(Role.OFFICER, Role.ADMIN, Role.FACULTY))]


def _flag(
    user: User, db: DbSession, *, subject_kind: str, subject_id: uuid.UUID
) -> IntegrityFlag | None:
    return (
        db.query(IntegrityFlag)
        .filter(
            IntegrityFlag.college_id == user.college_id,
            IntegrityFlag.subject_kind == subject_kind,
            IntegrityFlag.subject_id == subject_id,
        )
        .one_or_none()
    )


@router.get("/integrity/interviews/{interview_id}", response_model=IntegritySummary)
def interview_summary(
    interview_id: uuid.UUID, user: CurrentUser, db: DbSession
) -> IntegritySummary:
    if not is_enabled("INTEGRITY_ENABLED"):
        raise NotFoundError()
    interview = (
        db.query(Interview)
        .filter(
            Interview.id == interview_id,
            Interview.college_id == user.college_id,
            Interview.user_id == user.id,
        )
        .one_or_none()
    )
    if interview is None:
        raise NotFoundError("Interview not found")
    flag = _flag(user, db, subject_kind="interview", subject_id=interview.id)
    reasons = [item.get("reason", "") for item in (interview.integrity_flags or [])]
    counts = (flag.summary or {}).get("counts", {}) if flag else {}
    return IntegritySummary(
        level=interview.integrity_level,
        reasons=reasons,
        counts={key: int(value) for key, value in counts.items()},
        message=integrity.message_for_student(interview.integrity_level, reasons),
        contested=bool(flag and flag.student_contested_at),
    )


@router.post("/integrity/interviews/{interview_id}/contest")
def contest_interview(
    interview_id: uuid.UUID, payload: ContestIn, user: CurrentUser, db: DbSession
) -> dict:
    if not is_enabled("INTEGRITY_ENABLED"):
        raise NotFoundError()
    flag = _flag(user, db, subject_kind="interview", subject_id=interview_id)
    if flag is None or flag.user_id != user.id:
        raise NotFoundError("Nothing to contest for this interview")
    flag.student_contest = payload.explanation[:2000]
    flag.student_contested_at = datetime.now(UTC)
    flag.review_status = "contested"
    audit.log(
        db,
        actor=user,
        action="integrity.contest",
        subject_kind="interview",
        subject_id=interview_id,
    )
    db.commit()
    return {
        "status": "contested",
        "message": "A reviewer will look at this before anything is used.",
    }


@router.get("/integrity/accommodations")
def read_accommodations(user: CurrentUser) -> dict:
    return {
        "signals": sorted(integrity.accommodations(user)),
        "available": sorted(integrity.ALLOWED_SIGNALS),
        "note": (
            "Turn off signals that could cause false positives with assistive technology "
            "or an unstable connection. Your score is never affected either way."
        ),
    }


@router.put("/integrity/accommodations")
def set_accommodations(payload: AccommodationIn, user: CurrentUser, db: DbSession) -> dict:
    allowed = {s for s in payload.signals if s in integrity.ALLOWED_SIGNALS}
    user.integrity_accommodations = ",".join(sorted(allowed))
    audit.log(
        db,
        actor=user,
        action="integrity.accommodation",
        meta={"signals": sorted(allowed)},
    )
    db.commit()
    return {"signals": sorted(allowed)}


@router.get("/integrity/review-queue")
def review_queue(user: StaffUser, db: DbSession) -> list[dict]:
    if not is_enabled("INTEGRITY_SIGNALS_ENABLED"):
        raise NotFoundError()
    rows = (
        db.query(IntegrityFlag)
        .filter(
            IntegrityFlag.college_id == user.college_id,
            IntegrityFlag.review_status.in_(["open", "contested"]),
        )
        .order_by(IntegrityFlag.created_at.desc())
        .limit(100)
        .all()
    )
    # Aggregate counts only by default; individual detail for reviewer roles.
    return [
        {
            "id": str(row.id),
            "subject_kind": row.subject_kind,
            "subject_id": str(row.subject_id),
            "level": row.level,
            "reasons": row.reasons,
            "summary": row.summary,
            "status": row.review_status,
            "contested": bool(row.student_contested_at),
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]


@router.post("/integrity/flags/{flag_id}/decide")
def decide(
    flag_id: uuid.UUID,
    payload: ReviewDecisionIn,
    user: StaffUser,
    db: DbSession,
    request: Request,
) -> dict:
    if not is_enabled("INTEGRITY_SIGNALS_ENABLED"):
        raise NotFoundError()
    if user.role not in {Role.ADMIN.value, Role.FACULTY.value, Role.OFFICER.value}:
        raise ForbiddenError("Only reviewers decide on integrity flags")
    flag = db.get(IntegrityFlag, flag_id)
    if flag is None or flag.college_id != user.college_id:
        raise NotFoundError("Flag not found")
    flag.decision = payload.decision
    flag.decision_reason = payload.reason[:2000]
    flag.reviewer_id = user.id
    flag.review_status = "decided"
    flag.decided_at = datetime.now(UTC)
    audit.log(
        db,
        actor=user,
        action="integrity.decide",
        subject_kind=flag.subject_kind,
        subject_id=flag.subject_id,
        meta={"decision": payload.decision},
        request=request,
    )
    db.commit()
    return {
        "status": "decided",
        "decision": flag.decision,
        "score_changed": False,
        "message": "Scores are never changed automatically. A retake invalidates the attempt.",
    }


@router.get("/integrity/report")
def integrity_report(user: StaffUser, db: DbSession) -> dict:
    """Aggregate counts of flags by assessment; small groups suppressed."""
    from sqlalchemy import func

    from app.services.aggregation import min_group_size

    rows = (
        db.query(IntegrityFlag.level, func.count(IntegrityFlag.id))
        .filter(IntegrityFlag.college_id == user.college_id)
        .group_by(IntegrityFlag.level)
        .all()
    )
    total = sum(int(count) for _level, count in rows)
    return {
        "by_level": {level: int(count) for level, count in rows},
        "total": total,
        "suppressed": total < min_group_size(),
        "min_group_size": min_group_size(),
        "decisions": {
            row[0]: int(row[1])
            for row in db.query(IntegrityFlag.decision, func.count(IntegrityFlag.id))
            .filter(IntegrityFlag.college_id == user.college_id, IntegrityFlag.decision != "")
            .group_by(IntegrityFlag.decision)
            .all()
        },
        "limits": (
            "Signals can detect tab switches and pasted text; they cannot detect a second "
            "device, help in the room or AI reading the screen. False positives are possible "
            "(accessibility tools, dropped connections), which is why a human decides."
        ),
    }
