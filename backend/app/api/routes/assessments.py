"""Aptitude and coding assessments (Phase 2F)."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.api.deps import CurrentUser, DbSession, require_roles
from app.core.config import settings
from app.core.errors import ForbiddenError, NotFoundError
from app.core.flags import is_enabled, require_flag
from app.core.ratelimit import limiter
from app.models.assessment import Assessment, AssessmentAttempt, CodingProblem
from app.models.enums import Role
from app.models.user import User
from app.schemas.phase2 import (
    AnswerSubmit,
    AssessmentCreate,
    AssessmentOut,
    AttemptOut,
    AttemptResultOut,
    CodeOfConductAccept,
    ExplainIn,
    ExplainOut,
    RunCodeIn,
    RunCodeOut,
)
from app.services import assessments, integrity
from app.services.llm.client import LLMClient
from app.services.safety import fence_untrusted, sanitize_text

router = APIRouter(tags=["assessments"])
StaffUser = Annotated[User, Depends(require_roles(Role.OFFICER, Role.ADMIN, Role.FACULTY))]


@router.get("/assessments/available", response_model=list[AssessmentOut])
def available(user: CurrentUser, db: DbSession) -> list[Assessment]:
    from sqlalchemy import or_

    flags = []
    if is_enabled("APTITUDE_ENABLED"):
        flags.append(Assessment.kind == "aptitude")
    if is_enabled("CODING_TESTS_ENABLED"):
        flags.append(Assessment.kind == "coding")
    if not flags:
        raise NotFoundError()
    return (
        db.query(Assessment)
        .filter(
            Assessment.college_id == user.college_id,
            Assessment.is_active.is_(True),
            or_(*flags),
        )
        .order_by(Assessment.created_at.desc())
        .all()
    )


@router.post("/assessments", response_model=AssessmentOut, status_code=201)
def create_assessment(payload: AssessmentCreate, user: StaffUser, db: DbSession) -> Assessment:
    if payload.kind == "aptitude":
        require_flag("APTITUDE_ENABLED")
    else:
        require_flag("CODING_TESTS_ENABLED")
    if payload.mode == "assessment":
        require_flag("ASSESSMENT_MODE_ENABLED")
    if user.role not in {Role.ADMIN.value, Role.OFFICER.value, Role.FACULTY.value}:
        raise ForbiddenError("Only staff create assessments")
    row = Assessment(
        college_id=user.college_id,
        kind=payload.kind,
        mode=payload.mode,
        title=payload.title,
        description=payload.description,
        created_by=user.id,
        opens_at=payload.opens_at,
        closes_at=payload.closes_at,
        duration_minutes=payload.duration_minutes,
        negative_marking=payload.negative_marking,
        sections=payload.sections or [{"section": "quantitative", "count": 5}],
        one_at_a_time=payload.one_at_a_time,
        allow_back=payload.allow_back,
        integrity_enabled=payload.integrity_enabled and is_enabled("INTEGRITY_SIGNALS_ENABLED"),
        integrity_disclosure=payload.integrity_disclosure
        or (
            "Metadata only: tab switches and paste events label confidence. "
            "Clipboard contents, webcam and screen capture are never recorded. "
            "Flags never change your score; a reviewer decides."
        ),
    )
    db.add(row)
    db.flush()
    assessments.assign_batch(db, row, payload.student_ids, user)
    db.commit()
    return row


@router.post("/assessments/{assessment_id}/consent", response_model=AssessmentOut)
def assessment_consent(
    assessment_id: uuid.UUID, payload: CodeOfConductAccept, user: CurrentUser, db: DbSession
) -> Assessment:
    if not is_enabled("INTEGRITY_SIGNALS_ENABLED"):
        raise NotFoundError()
    row = db.get(Assessment, assessment_id)
    if row is None or row.college_id != user.college_id:
        raise NotFoundError("Assessment not found")
    assessments.record_consent(db, user, row)
    return row


@router.post("/assessments/{assessment_id}/attempt", response_model=AttemptOut)
def start_attempt(assessment_id: uuid.UUID, user: CurrentUser, db: DbSession) -> dict:
    row = db.get(Assessment, assessment_id)
    if row is None or row.college_id != user.college_id:
        raise NotFoundError("Assessment not found")
    if row.kind == "aptitude" and not is_enabled("APTITUDE_ENABLED"):
        raise NotFoundError()
    if row.kind == "coding" and not is_enabled("CODING_TESTS_ENABLED"):
        raise NotFoundError()
    assessments.ensure_consent_for_assessment(db, user, row)
    attempt = assessments.build_attempt(db, user, row)
    db.commit()
    return {
        "attempt_id": attempt.id,
        "assessment_id": row.id,
        "status": attempt.status,
        "deadline_at": attempt.deadline_at,
        "questions": assessments.questions_for(attempt),
        "answers": attempt.answers,
        "integrity_level": attempt.integrity_level,
        "integrity_disclosure": row.integrity_disclosure if row.integrity_enabled else "",
    }


@router.post("/attempts/{attempt_id}/answer")
def submit_answer(
    attempt_id: uuid.UUID, payload: AnswerSubmit, user: CurrentUser, db: DbSession
) -> dict:
    attempt = _owned_attempt(db, user, attempt_id)
    if payload.signals:
        integrity.record_signals(
            db,
            subject_kind="attempt",
            subject_id=attempt.id,
            user=user,
            batch=integrity.SignalBatch.from_payload(payload.signals),
        )
    assessments.save_answer(attempt, payload.question_id, payload.answer)
    db.commit()
    return {"saved": True, "deadline_at": attempt.deadline_at}


@router.post("/attempts/{attempt_id}/submit", response_model=AttemptResultOut)
def submit_attempt(attempt_id: uuid.UUID, user: CurrentUser, db: DbSession) -> dict:
    attempt = _owned_attempt(db, user, attempt_id)
    assessment = db.get(Assessment, attempt.assessment_id)
    if assessment is None:
        raise NotFoundError("Assessment not found")
    result = assessments.grade(db, attempt, assessment)
    db.commit()
    return result


@router.get("/attempts/{attempt_id}", response_model=AttemptResultOut)
def attempt_result(attempt_id: uuid.UUID, user: CurrentUser, db: DbSession) -> dict:
    attempt = _owned_attempt(db, user, attempt_id)
    return assessments.result_payload(db, attempt)


@router.get("/coding/problems")
def coding_problems(user: CurrentUser, db: DbSession) -> list[dict]:
    require_flag("CODING_TESTS_ENABLED")
    rows = (
        db.query(CodingProblem)
        .filter(
            CodingProblem.college_id == user.college_id,
            CodingProblem.is_active.is_(True),
        )
        .order_by(CodingProblem.slug.asc())
        .all()
    )
    return [
        {
            "id": str(row.id),
            "slug": row.slug,
            "title": row.title,
            "statement": row.statement,
            "topic": row.topic,
            "difficulty": row.difficulty,
            "languages": row.languages,
            "starter_code": row.starter_code,
        }
        for row in rows
    ]


@router.post("/coding/run", response_model=RunCodeOut)
@limiter.limit(settings.rate_limit_code_run)
def run_code(request: Request, payload: RunCodeIn, user: CurrentUser, db: DbSession) -> dict:
    # Read at request time so an operator kill-switch takes effect immediately.
    require_flag("CODING_TESTS_ENABLED")
    return assessments.run_code(
        db,
        user,
        problem_id=payload.problem_id,
        language=payload.language,
        source=payload.source,
        is_submission=payload.is_submission,
        attempt_id=payload.attempt_id,
    )


@router.post("/coding/explain", response_model=ExplainOut)
def explain(payload: ExplainIn, user: CurrentUser, db: DbSession) -> dict:
    """Verification follow-up: ask the student to explain their own answer."""
    require_flag("ASSESSMENT_MODE_ENABLED")
    llm = LLMClient(db, user, feature="explain_answer")
    from app.schemas.ai import ExplainAnswerAI

    result, _ = llm.structured(
        "explain_answer",
        {
            "question": sanitize_text(payload.question, max_chars=2000),
            "answer_block": fence_untrusted("ANSWER", payload.answer, max_chars=6000),
            "code_block": fence_untrusted("CODE", payload.code, max_chars=12_000),
            "language": payload.language,
        },
        ExplainAnswerAI,
        retries=1,
    )
    return {"questions": result.questions}


@router.get("/assessments/analytics")
def analytics(user: StaffUser, db: DbSession) -> list[dict]:
    from app.services.aggregation import min_group_size

    data = assessments.assessment_analytics(db, user.college_id)
    for item in data:
        item["min_group_size"] = min_group_size()
    return data


def _owned_attempt(db: DbSession, user: User, attempt_id: uuid.UUID) -> AssessmentAttempt:
    attempt = db.get(AssessmentAttempt, attempt_id)
    if attempt is None or attempt.college_id != user.college_id or attempt.user_id != user.id:
        raise NotFoundError("Attempt not found")
    return attempt



