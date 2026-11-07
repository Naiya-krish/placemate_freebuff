"""Aptitude and coding tests (Phase 2F) with assessment integrity (2F2).

Prevention first (no surveillance needed): per-student question order, shuffled
options, parameterised numeric variants, one-question-at-a-time, server-side
deadlines, hidden test cases and rate-limited code runs. Signals are metadata
only and never change a score; a human reviewer decides.
"""

from __future__ import annotations

import random
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.errors import ApiError, ForbiddenError, NotFoundError
from app.models.assessment import (
    AptitudeQuestion,
    Assessment,
    AssessmentAttempt,
    AssessmentBatch,
    CodeSubmission,
    CodingProblem,
    SimilarityCheck,
    TestCase,
)
from app.models.enums import AssessmentMode, AttemptStatus, Role
from app.models.user import User
from app.providers.sandbox import get_sandbox
from app.services import audit, integrity


def _seed_for(assessment_id: uuid.UUID, user_id: uuid.UUID) -> int:
    return int(f"{str(assessment_id)[:8]}{str(user_id)[:8]}", 16) % (2**31)


def _variant_question(question: AptitudeQuestion, rng: random.Random) -> dict[str, Any]:
    spec = question.variant_spec or {}
    stem = question.stem
    options = list(question.options)
    answer_index = question.answer_index
    if spec.get("a") and spec.get("b"):
        a = rng.randint(int(spec["a"][0]), int(spec["a"][1]))
        b = rng.randint(int(spec["b"][0]), int(spec["b"][1]))
        template = str(spec.get("template", stem))
        stem = template.replace("{a}", str(a)).replace("{b}", str(b))
    return {
        "id": str(question.id),
        "section": question.section,
        "topic": question.topic,
        "stem": stem,
        "options": options,
        "kind": "aptitude",
        "_answer_index": answer_index,
    }


def build_attempt(db: Session, user: User, assessment: Assessment) -> AssessmentAttempt:
    now = datetime.now(UTC)
    if assessment.opens_at and _aware(assessment.opens_at) > now:
        raise ApiError(409, "This assessment has not opened yet", "not_open")
    if assessment.closes_at and _aware(assessment.closes_at) < now:
        raise ApiError(409, "This assessment has closed", "closed")
    if not assessment.is_active:
        raise ApiError(409, "This assessment is inactive", "inactive")
    existing = (
        db.query(AssessmentAttempt)
        .filter(
            AssessmentAttempt.assessment_id == assessment.id,
            AssessmentAttempt.user_id == user.id,
        )
        .one_or_none()
    )
    if existing is not None:
        if existing.status in {AttemptStatus.SUBMITTED.value, AttemptStatus.GRADED.value}:
            raise ApiError(409, "You have already submitted this assessment", "already_submitted")
        return existing
    rng = random.Random(_seed_for(assessment.id, user.id))
    questions: list[dict[str, Any]] = []
    if assessment.kind == "aptitude":
        sections = assessment.sections or []
        rows = (
            db.query(AptitudeQuestion)
            .filter(
                AptitudeQuestion.college_id == user.college_id,
                AptitudeQuestion.is_active.is_(True),
            )
            .all()
        )
        if sections:
            wanted = {str(s.get("section")) for s in sections}
            rows = [row for row in rows if row.section in wanted]
        rng.shuffle(rows)
        per = sum(int(s.get("count", 5)) for s in sections) if sections else len(rows)
        for row in rows[:per]:
            item = _variant_question(row, rng)
            order = list(range(len(item["options"])))
            rng.shuffle(order)
            item["options"] = [item["options"][i] for i in order]
            item["_shuffled_index"] = order.index(item["_answer_index"])
            questions.append(item)
    else:
        problems = (
            db.query(CodingProblem)
            .filter(
                CodingProblem.college_id == user.college_id,
                CodingProblem.is_active.is_(True),
            )
            .all()
        )
        rng.shuffle(problems)
        for problem in problems[:2]:
            questions.append(
                {
                    "id": str(problem.id),
                    "section": "coding",
                    "topic": problem.topic,
                    "stem": problem.title,
                    "options": [],
                    "kind": "coding",
                }
            )
    attempt = AssessmentAttempt(
        college_id=user.college_id,
        assessment_id=assessment.id,
        user_id=user.id,
        status=AttemptStatus.IN_PROGRESS.value,
        seed=rng.randint(0, 2**31 - 1),
        started_at=now,
        deadline_at=now + timedelta(minutes=assessment.duration_minutes),
        question_order=questions,
        answers={},
    )
    db.add(attempt)
    db.flush()
    return attempt


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def questions_for(attempt: AssessmentAttempt) -> list[dict[str, Any]]:
    out = []
    for item in attempt.question_order:
        out.append(
            {
                "id": item["id"],
                "section": item["section"],
                "topic": item["topic"],
                "stem": item["stem"],
                "options": item["options"],
                "kind": item.get("kind", "aptitude"),
            }
        )
    return out


def save_answer(attempt: AssessmentAttempt, question_id: str, answer: Any) -> None:
    if attempt.status != AttemptStatus.IN_PROGRESS.value:
        raise ApiError(409, "This attempt is closed", "attempt_closed")
    if attempt.deadline_at and datetime.now(UTC) > _aware(attempt.deadline_at):
        raise ApiError(409, "Time is up for this assessment", "time_up")
    valid = {item["id"] for item in attempt.question_order}
    if question_id not in valid:
        raise ApiError(422, "Unknown question for this attempt", "invalid_question")
    answers = dict(attempt.answers or {})
    answers[question_id] = answer
    attempt.answers = answers


def grade(db: Session, attempt: AssessmentAttempt, assessment: Assessment) -> dict[str, Any]:
    if attempt.status == AttemptStatus.GRADED.value:
        return result_payload(db, attempt)
    score = 0.0
    max_score = 0.0
    per_topic: dict[str, dict[str, float]] = {}
    review: list[dict[str, Any]] = []
    answers = attempt.answers or {}
    for item in attempt.question_order:
        topic = item.get("topic", "general")
        bucket = per_topic.setdefault(topic, {"correct": 0, "total": 0})
        bucket["total"] += 1
        max_score += 1
        if item.get("kind") == "coding":
            submissions = (
                db.query(CodeSubmission)
                .filter(
                    CodeSubmission.attempt_id == attempt.id,
                    CodeSubmission.problem_id == uuid.UUID(item["id"]),
                    CodeSubmission.is_submission.is_(True),
                )
                .order_by(CodeSubmission.created_at.desc())
                .all()
            )
            best = submissions[0] if submissions else None
            if best and best.verdict == "accepted":
                score += 1
                bucket["correct"] += 1
            continue
        given = answers.get(item["id"])
        correct = item.get("_shuffled_index", item.get("_answer_index"))
        if isinstance(given, int) and given == correct:
            score += 1
            bucket["correct"] += 1
        elif given is not None and assessment.negative_marking > 0:
            score -= assessment.negative_marking
        review.append(
            {
                "question_id": item["id"],
                "stem": item["stem"],
                "correct": given == correct,
                "correct_index": correct,
            }
        )
    attempt.score = max(0.0, round(score, 2))
    attempt.max_score = max_score
    attempt.per_topic = {
        topic: {
            "correct": int(values["correct"]),
            "total": int(values["total"]),
            "percent": round(values["correct"] / max(1, values["total"]) * 100),
        }
        for topic, values in per_topic.items()
    }
    attempt.status = AttemptStatus.GRADED.value
    attempt.submitted_at = datetime.now(UTC)
    # Integrity: evaluate metadata, attach a flag and keep the score unchanged.
    level = integrity.evaluate(db, subject_kind="attempt", subject_id=attempt.id)
    attempt.integrity_level = level["level"]
    attempt.needs_review = level["level"] != "clean"
    db.flush()
    payload = result_payload(db, attempt)
    payload["review"] = review
    payload["disclaimer"] = "Practice guidance, not a hiring decision."
    return payload


def result_payload(db: Session, attempt: AssessmentAttempt) -> dict[str, Any]:
    percent = round(float(attempt.score or 0) / max(1.0, float(attempt.max_score or 1)) * 100, 1)
    return {
        "attempt_id": attempt.id,
        "status": attempt.status,
        "score": float(attempt.score or 0),
        "max_score": float(attempt.max_score or 0),
        "percent": percent,
        "per_topic": attempt.per_topic or {},
        "integrity_level": attempt.integrity_level,
        "review": [],
        "needs_review": attempt.needs_review,
        "disclaimer": "Practice guidance, not a hiring decision.",
    }


def run_code(
    db: Session,
    user: User,
    *,
    problem_id: uuid.UUID,
    language: str,
    source: str,
    is_submission: bool,
    attempt_id: uuid.UUID | None,
) -> dict[str, Any]:
    problem = (
        db.query(CodingProblem)
        .filter(CodingProblem.id == problem_id, CodingProblem.college_id == user.college_id)
        .one_or_none()
    )
    if problem is None:
        raise NotFoundError("Problem not found")
    if language not in (problem.languages or ["python"]):
        raise ApiError(422, "That language is not enabled for this problem", "unsupported_language")
    cases = db.query(TestCase).filter(TestCase.problem_id == problem.id).order_by(TestCase.id).all()
    visible = [c for c in cases if not c.hidden]
    hidden = [c for c in cases if c.hidden]
    sandbox = get_sandbox()
    passed = 0
    total = 0
    visible_results: list[dict[str, Any]] = []
    verdict = "accepted"
    output = ""
    error = ""
    runtime = 0
    for case in cases:
        result = sandbox.run(
            language=language,
            source=source,
            stdin=case.stdin,
            expected=case.expected_stdout if not case.hidden else None,
        )
        total += 1
        runtime = max(runtime, result.runtime_ms)
        if result.verdict == "accepted":
            passed += 1
        elif verdict == "accepted":
            verdict = result.verdict
        if not case.hidden:
            # Hidden cases never leak their expected output through any response.
            visible_results.append(
                {
                    "stdin": case.stdin,
                    "expected": case.expected_stdout,
                    "stdout": result.stdout if getattr(case, "hidden", False) is False else "",
                    "verdict": result.verdict,
                }
            )
        if result.stderr and not error:
            error = result.stderr
        if result.stdout and not output:
            output = result.stdout
    if sandbox.name == "mock":
        # Mock is deterministic but does not execute; report honestly.
        verdict = "mock_accepted" if verdict == "accepted" else verdict
    submission = CodeSubmission(
        college_id=user.college_id,
        attempt_id=attempt_id,
        problem_id=problem.id,
        user_id=user.id,
        language=language,
        source_code=source,
        verdict=verdict,
        passed=passed,
        total=total,
        runtime_ms=runtime,
        output_excerpt=(output or error or "")[:4000],
        is_submission=is_submission,
    )
    db.add(submission)
    db.flush()
    if is_submission and attempt_id:
        detect_similarity(db, attempt_id, problem.id, source, user)
    db.commit()
    return {
        "verdict": verdict,
        "passed": passed,
        "total": total,
        "runtime_ms": runtime,
        "output": output[:4000],
        "error": error[:4000],
        "visible_cases": visible_results,
    }


def _tokens(source: str) -> set[str]:
    return set(re.findall(r"[A-Za-z_]+|\d+|[{}()\[\];=+<>-]", source))


def similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def detect_similarity(
    db: Session, attempt_id: uuid.UUID, problem_id: uuid.UUID, source: str, user: User
) -> None:
    """Token-based code similarity against other students in the same assessment."""
    attempt = db.get(AssessmentAttempt, attempt_id)
    if attempt is None:
        return
    peers = (
        db.query(CodeSubmission)
        .filter(
            CodeSubmission.college_id == user.college_id,
            CodeSubmission.problem_id == problem_id,
            CodeSubmission.user_id != user.id,
            CodeSubmission.attempt_id.isnot(None),
        )
        .order_by(CodeSubmission.created_at.desc())
        .limit(50)
        .all()
    )
    for peer in peers:
        score = similarity(source, peer.source_code)
        if score >= 0.9:
            db.add(
                SimilarityCheck(
                    college_id=user.college_id,
                    subject_kind="coding",
                    subject_id=attempt_id,
                    other_subject_id=peer.attempt_id or peer.id,
                    similarity=round(score, 3),
                    flagged=True,
                )
            )


def can_manage(db: Session, user: User) -> bool:
    return user.role in {Role.OFFICER.value, Role.ADMIN.value, Role.FACULTY.value}


def assign_batch(db: Session, assessment: Assessment, student_ids: list[uuid.UUID], actor: User) -> int:
    created = 0
    for student_id in student_ids:
        exists = (
            db.query(AssessmentBatch)
            .filter(
                AssessmentBatch.assessment_id == assessment.id,
                AssessmentBatch.user_id == student_id,
            )
            .one_or_none()
        )
        if exists is None:
            db.add(
                AssessmentBatch(
                    college_id=assessment.college_id,
                    assessment_id=assessment.id,
                    user_id=student_id,
                    assigned_by=actor.id,
                )
            )
            created += 1
    db.flush()
    return created


def assessment_analytics(db: Session, college_id: uuid.UUID) -> list[dict[str, Any]]:
    from app.services.aggregation import min_group_size

    rows = (
        db.query(Assessment, func.count(AssessmentAttempt.id))
        .outerjoin(AssessmentAttempt, AssessmentAttempt.assessment_id == Assessment.id)
        .filter(Assessment.college_id == college_id)
        .group_by(Assessment.id)
        .all()
    )
    size = min_group_size()
    out = []
    for assessment, attempts in rows:
        out.append(
            {
                "id": str(assessment.id),
                "title": assessment.title,
                "kind": assessment.kind,
                "mode": assessment.mode,
                "attempts": int(attempts),
                "suppressed": int(attempts) < size,
            }
        )
    return out


def ensure_consent_for_assessment(db: Session, user: User, assessment: Assessment) -> None:
    if assessment.mode == AssessmentMode.ASSESSMENT.value:
        batch = (
            db.query(AssessmentBatch)
            .filter(
                AssessmentBatch.assessment_id == assessment.id,
                AssessmentBatch.user_id == user.id,
            )
            .one_or_none()
        )
        if batch is None:
            raise ForbiddenError("This assessment was not assigned to you")
        if assessment.integrity_enabled and batch.consent_at is None:
            raise ApiError(
                409,
                "Read the integrity disclosure and accept it before starting.",
                "integrity_consent_required",
            )


def record_consent(db: Session, user: User, assessment: Assessment) -> None:
    batch = (
        db.query(AssessmentBatch)
        .filter(
            AssessmentBatch.assessment_id == assessment.id,
            AssessmentBatch.user_id == user.id,
        )
        .one_or_none()
    )
    if batch is not None:
        batch.consent_at = datetime.now(UTC)
        audit.log(
            db,
            actor=user,
            action="assessment.integrity_consent",
            subject_kind="assessment",
            subject_id=assessment.id,
        )
        db.commit()
