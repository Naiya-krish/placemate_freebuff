"""Admin console: colleges, question bank, rubric versions and usage."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy import func

from app.api.deps import DbSession, Repo, require_roles
from app.core.errors import ApiError, NotFoundError
from app.models.enums import Role
from app.models.interview import Interview
from app.models.question import QuestionBank
from app.models.rubric import RubricVersion
from app.models.usage import UsageEvent
from app.models.user import College, User
from app.schemas.admin import (
    AdminOverview,
    AdminUsageRow,
    CollegeCreate,
    CollegeOut,
    CollegeUpdate,
    QuestionCreate,
    QuestionOut,
    QuestionUpdate,
    RubricCreate,
    RubricOut,
)
from app.services.defaults import ensure_default_rubric
from app.services.embeddings import embed_text

router = APIRouter(prefix="/admin", tags=["admin"])
AdminUser = Annotated[User, Depends(require_roles(Role.ADMIN))]


@router.get("/overview", response_model=AdminOverview)
def admin_overview(user: AdminUser, db: DbSession) -> AdminOverview:
    rows = (
        db.query(
            UsageEvent.college_id,
            College.name,
            UsageEvent.month,
            func.sum(UsageEvent.input_tokens + UsageEvent.output_tokens).label("tokens"),
            func.sum(UsageEvent.cost_usd).label("cost"),
            func.count(func.distinct(UsageEvent.user_id)).label("users"),
        )
        .join(College, College.id == UsageEvent.college_id)
        .group_by(UsageEvent.college_id, College.name, UsageEvent.month)
        .order_by(UsageEvent.month.desc())
        .all()
    )
    usage = [
        AdminUsageRow(
            college_id=row[0],
            college_name=row[1],
            month=row[2],
            tokens=int(row[3] or 0),
            cost_usd=round(float(row[4] or 0), 4),
            users_billable=int(row[5] or 0),
        )
        for row in rows
    ]
    return AdminOverview(
        colleges=db.query(College).count(),
        students=db.query(User).filter(User.role == Role.STUDENT.value).count(),
        interviews=db.query(Interview).filter(Interview.status == "completed").count(),
        usage=usage,
    )


@router.get("/colleges", response_model=list[CollegeOut])
def list_colleges(user: AdminUser, db: DbSession) -> list[CollegeOut]:
    counts: dict[uuid.UUID, int] = {
        row[0]: int(row[1])
        for row in db.query(User.college_id, func.count(User.id))
        .filter(User.role == Role.STUDENT.value)
        .group_by(User.college_id)
        .all()
    }
    colleges = db.query(College).order_by(College.created_at.desc()).all()
    out = []
    for college in colleges:
        row = CollegeOut.model_validate(college)
        row.student_count = int(counts.get(college.id, 0))
        out.append(row)
    return out


@router.post("/colleges", response_model=CollegeOut, status_code=201)
def create_college(payload: CollegeCreate, user: AdminUser, db: DbSession) -> College:
    code = payload.code.strip().upper()
    if db.query(College).filter(func.upper(College.code) == code).first():
        raise ApiError(409, "A college with that code already exists", "college_exists")
    college = College(
        name=payload.name.strip(),
        code=code,
        city=payload.city,
        placement_date=payload.placement_date,
    )
    db.add(college)
    db.flush()
    ensure_default_rubric(db, college.id)
    db.commit()
    db.refresh(college)
    return college


@router.patch("/colleges/{college_id}", response_model=CollegeOut)
def update_college(
    college_id: uuid.UUID, payload: CollegeUpdate, user: AdminUser, db: DbSession
) -> College:
    college = db.get(College, college_id)
    if college is None:
        raise NotFoundError("College not found")
    for field in ("name", "city", "placement_date", "is_active"):
        value = getattr(payload, field)
        if value is not None:
            setattr(college, field, value)
    db.commit()
    db.refresh(college)
    return college


@router.get("/questions", response_model=list[QuestionOut])
def list_questions(
    user: AdminUser, db: DbSession, role: str | None = None, topic: str | None = None
) -> list[QuestionBank]:
    query = db.query(QuestionBank)
    if role:
        query = query.filter(QuestionBank.role == role)
    if topic:
        query = query.filter(QuestionBank.topic == topic)
    return query.order_by(QuestionBank.created_at.desc()).limit(200).all()


@router.post("/questions", response_model=QuestionOut, status_code=201)
def create_question(
    payload: QuestionCreate, user: AdminUser, repo: Repo, db: DbSession
) -> QuestionBank:
    question = QuestionBank(
        college_id=None if payload.is_global else repo.college_id,
        role=payload.role,
        topic=payload.topic,
        difficulty=payload.difficulty,
        prompt=payload.prompt.strip(),
        ideal_answer=payload.ideal_answer.strip(),
        key_points=payload.key_points,
        embedding=embed_text(payload.prompt + " " + " ".join(payload.key_points)),
    )
    db.add(question)
    db.commit()
    db.refresh(question)
    return question


@router.patch("/questions/{question_id}", response_model=QuestionOut)
def update_question(
    question_id: uuid.UUID, payload: QuestionUpdate, user: AdminUser, repo: Repo, db: DbSession
) -> QuestionBank:
    question = repo.get_or_404(QuestionBank, question_id, "Question not found")
    for field in (
        "prompt",
        "ideal_answer",
        "role",
        "topic",
        "difficulty",
        "key_points",
        "is_active",
    ):
        value = getattr(payload, field)
        if value is not None:
            setattr(question, field, value)
    if payload.prompt is not None:
        question.embedding = embed_text(question.prompt + " " + " ".join(question.key_points or []))
    db.commit()
    db.refresh(question)
    return question


@router.delete("/questions/{question_id}", status_code=204)
def delete_question(question_id: uuid.UUID, user: AdminUser, repo: Repo, db: DbSession) -> Response:
    question = repo.get_or_404(QuestionBank, question_id, "Question not found")
    question.is_active = False
    db.commit()
    return Response(status_code=204)


@router.get("/rubrics", response_model=list[RubricOut])
def list_rubrics(user: AdminUser, repo: Repo) -> list[RubricVersion]:
    return repo.query(RubricVersion).order_by(RubricVersion.created_at.desc()).all()


@router.post("/rubrics", response_model=RubricOut, status_code=201)
def create_rubric(
    payload: RubricCreate, user: AdminUser, repo: Repo, db: DbSession
) -> RubricVersion:
    keys = [c.key for c in payload.criteria]
    if len(keys) != len(set(keys)):
        raise ApiError(422, "Rubric criterion keys must be unique", "invalid_rubric")
    total = round(sum(c.weight for c in payload.criteria), 3)
    if abs(total - 1.0) > 0.01:
        raise ApiError(422, f"Criterion weights must sum to 1.0 (got {total})", "invalid_rubric")
    if repo.query(RubricVersion).filter(RubricVersion.version == payload.version).first():
        raise ApiError(409, "That rubric version already exists", "rubric_exists")
    if payload.activate:
        repo.query(RubricVersion).update({"is_active": False})
    rubric = RubricVersion(
        college_id=repo.college_id,
        version=payload.version.strip(),
        label=payload.label.strip(),
        criteria=[c.model_dump() for c in payload.criteria],
        is_active=payload.activate,
    )
    repo.add(rubric)
    db.commit()
    db.refresh(rubric)
    return rubric


@router.post("/rubrics/{rubric_id}/activate", response_model=RubricOut)
def activate_rubric(
    rubric_id: uuid.UUID, user: AdminUser, repo: Repo, db: DbSession
) -> RubricVersion:
    rubric = repo.get_or_404(RubricVersion, rubric_id, "Rubric not found")
    repo.query(RubricVersion).update({"is_active": False})
    rubric.is_active = True
    db.commit()
    db.refresh(rubric)
    return rubric


# --------------------------------------------------------------------------- #
# Content gate, calibration and console settings (launch L6)
# --------------------------------------------------------------------------- #
# These are pilot/study tools, not student features. Gate the whole block behind
def require_study() -> None:
    """Hide the L6 pilot tooling when ``STUDY_ENABLED`` is off.

    404 rather than 403, matching ``require_flag``: an operator should not be able
    to enumerate tooling that this deployment has not enabled.
    """
    from app.core.flags import require_flag

    require_flag("STUDY_ENABLED")


@router.get("/content-gate", dependencies=[Depends(require_study)])
def content_gate(user: AdminUser, repo: Repo, db: DbSession) -> dict:
    """Every placeholder question, resource or role profile still unreviewed."""
    from app.services.seeding import placeholder_question_report

    items = [
        item
        for item in placeholder_question_report(db)
        if item["college_id"] in (None, str(repo.college_id))
    ]
    by_kind: dict[str, int] = {}
    for item in items:
        by_kind[item["kind"]] = by_kind.get(item["kind"], 0) + 1
    return {
        "total": len(items),
        "by_kind": by_kind,
        "items": items[:200],
        "production_blocks_drafts": True,
        "message": (
            "Production scoring rounds only use questions with status=reviewed. "
            "Review each item with a mentor before turning assessment mode on."
        ),
    }


@router.post("/content-gate/review", dependencies=[Depends(require_study)])
def review_content(payload: dict, repo: Repo, db: DbSession, user: AdminUser) -> dict:
    from datetime import UTC, datetime

    from app.models.enums import QuestionStatus
    from app.models.question import QuestionBank
    from app.models.roadmap import LearningResource, RoleProfile

    kind = payload.get("kind")
    try:
        subject_id = uuid.UUID(str(payload.get("subject_id")))
    except (ValueError, TypeError) as exc:
        raise ApiError(422, "subject_id must be a UUID", "invalid_subject") from exc
    decision = payload.get("decision", "approve")
    if kind == "question":
        question = db.get(QuestionBank, subject_id)
        if question is None:
            raise NotFoundError("Question not found")
        question.status = (
            QuestionStatus.REVIEWED.value if decision == "approve" else QuestionStatus.RETIRED.value
        )
        question.reviewed_by = user.id
        question.reviewed_at = datetime.now(UTC)
    elif kind == "resource":
        resource = repo.get_or_404(LearningResource, subject_id, "Resource not found")
        resource.reviewer_id = user.id
        resource.is_active = decision == "approve"
        resource.last_reviewed = datetime.now(UTC).date()
    elif kind == "role_profile":
        role = repo.get_or_404(RoleProfile, subject_id, "Role not found")
        role.reviewed_by = user.id
        role.reviewed_at = datetime.now(UTC)
    else:
        raise ApiError(422, "Unknown content kind", "invalid_kind")
    db.commit()
    return {"status": "reviewed", "decision": decision}


@router.get("/calibration-sets", dependencies=[Depends(require_study)])
def calibration_sets(user: AdminUser, repo: Repo, db: DbSession) -> list[dict]:
    from app.models.human import MentorCalibrationSet

    rows = repo.query(MentorCalibrationSet).order_by(MentorCalibrationSet.created_at.desc()).all()
    return [
        {
            "id": str(row.id),
            "name": row.name,
            "rubric_version": row.rubric_version,
            "items": len(row.items or []),
            "pass_threshold": row.pass_threshold,
            "is_active": row.is_active,
        }
        for row in rows
    ]


@router.post("/calibration-sets", status_code=201, dependencies=[Depends(require_study)])
def create_calibration_set(payload: dict, user: AdminUser, repo: Repo, db: DbSession) -> dict:
    from app.models.human import MentorCalibrationSet

    row = MentorCalibrationSet(
        college_id=repo.college_id,
        name=str(payload.get("name", "Calibration set"))[:120],
        rubric_version=str(payload.get("rubric_version", "v2"))[:32],
        items=payload.get("items", []),
        pass_threshold=float(payload.get("pass_threshold", 0.6)),
    )
    repo.add(row)
    db.commit()
    return {"id": str(row.id)}


@router.get("/settings", dependencies=[Depends(require_study)])
def read_settings(user: AdminUser, repo: Repo, db: DbSession) -> list[dict]:
    from app.models.compliance import SystemSetting

    rows = repo.query(SystemSetting).order_by(SystemSetting.key.asc()).all()
    return [
        {
            "key": row.key,
            "value": row.value,
            "description": row.description,
            "updated_at": row.updated_at.isoformat() if row.updated_at else None,
        }
        for row in rows
    ]


@router.put("/settings/{key}")
def write_setting(key: str, payload: dict, repo: Repo, db: DbSession, user: AdminUser) -> dict:
    from app.models.compliance import SystemSetting

    row = repo.query(SystemSetting).filter(SystemSetting.key == key).one_or_none()
    if row is None:
        row = SystemSetting(college_id=repo.college_id, key=key[:80])
        repo.add(row)
    row.value = payload.get("value", {})
    row.description = str(payload.get("description", ""))[:500]
    row.updated_by = user.id
    db.commit()
    return {"key": row.key, "value": row.value}


@router.get("/review-queues", dependencies=[Depends(require_study)])
def review_queues(user: AdminUser, repo: Repo, db: DbSession) -> dict:
    """Human review queues: disagreements, disputes, integrity and conduct."""
    from sqlalchemy import func

    from app.models.assessment import IntegrityFlag
    from app.models.compliance import DisputeRequest
    from app.models.human import ConductReport, ReviewRequest

    return {
        "disagreements": repo.query(ReviewRequest)
        .filter(ReviewRequest.disagreement_flag.is_(True), ReviewRequest.status == "submitted")
        .count(),
        "pending_reviews": repo.query(ReviewRequest)
        .filter(ReviewRequest.status.in_(["queued", "assigned"]))
        .count(),
        "open_disputes": repo.query(DisputeRequest).filter(DisputeRequest.status == "open").count(),
        "open_integrity_flags": repo.query(IntegrityFlag)
        .filter(IntegrityFlag.review_status.in_(["open", "contested"]))
        .count(),
        "open_conduct_reports": repo.query(ConductReport)
        .filter(ConductReport.status == "open")
        .count(),
        "flagged_questions": int(
            db.query(func.count(QuestionBank.id)).filter(QuestionBank.status == "flagged").scalar()
            or 0
        ),
        "aggregate_only": True,
    }


@router.post("/calibration/status", dependencies=[Depends(require_study)])
def calibration_status(payload: dict, user: AdminUser, db: DbSession) -> dict:
    """Only an admin sets CALIBRATION_PASSED after reading the report."""
    from app.models.compliance import SystemSetting

    passed = bool(payload.get("passed", False))
    setting = SystemSetting(
        college_id=user.college_id,
        key="CALIBRATION_PASSED",
        value={"passed": passed},
        description=str(payload.get("note", ""))[:500],
        updated_by=user.id,
    )
    db.add(setting)
    db.commit()
    return {
        "passed": passed,
        "note": (
            "The 'being calibrated' banner reflects this value from the next restart. "
            "Env var CALIBRATION_PASSED stays the authoritative switch."
        ),
    }


@router.get("/demo-data", dependencies=[Depends(require_study)])
def demo_data_check(db: DbSession, user: AdminUser) -> dict:
    """Is this database still carrying seeded demo accounts?"""
    from sqlalchemy import func

    from app.models.user import User

    count = (
        db.query(func.count(User.id))
        .filter(func.lower(User.email).like("%@placemate.dev"))
        .scalar()
        or 0
    )
    return {
        "demo_accounts": int(count),
        "production_safe": count == 0,
        "fix": "Run `python scripts/cleanup_demo_data.py --yes` before setting ENV=production.",
    }
