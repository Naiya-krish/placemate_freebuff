"""Interviews: REST lifecycle, rubric visibility, voice and the WebSocket room."""

from __future__ import annotations

import json
import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from app.api.deps import CurrentUser, DbSession, Repo, user_from_ws
from app.core.config import settings
from app.core.errors import (
    AIOutputError,
    ApiError,
    BudgetExceededError,
    ForbiddenError,
    NotFoundError,
)
from app.core.flags import is_enabled
from app.core.ratelimit import limiter
from app.db.session import SessionLocal
from app.models.compliance import DisputeRequest
from app.models.enums import LANGUAGES, InterviewStatus, Role, Round
from app.models.human import HumanScore, ReviewRequest
from app.models.interview import Interview, InterviewTurn
from app.models.resume import Resume
from app.models.rubric import RubricVersion
from app.models.user import User
from app.schemas.interview import (
    DisputeIn,
    FeedbackOut,
    InterviewCreate,
    InterviewDetail,
    InterviewOut,
    RubricOut,
    ScoreCriterionOut,
    TurnOut,
)
from app.services import analytics_events, gamification, integrity
from app.services.defaults import active_rubric, ensure_default_rubric
from app.services.interview_service import (
    create_interview,
    finish_interview,
    get_owned_interview,
    hint_for,
    plan_summary,
    rubric_for_interview,
    score_finished_interview,
    start_interview,
    submit_answer,
)

logger = logging.getLogger(__name__)
router = APIRouter(tags=["interviews"])


class AnswerFrame(BaseModel):
    content: str = Field(min_length=1, max_length=8000)
    question_id: str | None = None
    idempotency_key: str | None = Field(default=None, max_length=64)
    answer_seconds: int = Field(default=0, ge=0, le=3600)
    signals: dict[str, Any] | None = None
    edited: bool = False


def _rubric(db: DbSession, user: User) -> RubricVersion:
    return ensure_default_rubric(db, user.college_id)


def _probe_intent(probe: dict[str, object]) -> dict[str, object]:
    """Student-facing reason for a follow-up (B3).

    Deliberately narrow: the trigger, the reason sentence and the hypothetical flag.
    The classification list and the claim stay server-side, because they are a reading
    of the candidate's answer and reading them out loud would feel like grading.
    """
    return {
        "trigger": str(probe.get("trigger") or ""),
        "reason": str(probe.get("reason") or ""),
        "hypothetical": bool(probe.get("hypothetical")),
    }


async def _send_section(
    websocket: WebSocket, interview: Interview, *, include_probe: bool = False
) -> None:
    """Announce the current planned section, if the interview has a plan.

    Clients that do not know the event ignore it; the question message is
    unchanged, so nothing breaks when the plan flag is off. A follow-up keeps the
    section of the question it probes, so it is only announced when asked to.
    """
    from app.services.interview_planner import current_section

    interview_obj: Interview = interview
    index = (
        max(0, int(interview_obj.current_index) - 1)
        if include_probe
        else int(interview_obj.current_index)
    )
    section = current_section(
        getattr(interview_obj, "plan", None) or {},
        round_name=interview_obj.current_round,
        index=index,
    )
    if not section:
        return
    await websocket.send_json(
        {
            "type": "section",
            "round": section.get("round", interview.current_round),
            "dimension": section.get("dimension", ""),
            "depth": section.get("depth", "medium"),
            "goal": section.get("goal", ""),
            # B5: the behavioural competency this section assesses, when it has one.
            "competency": section.get("competency", ""),
        }
    )


@router.get("/rubrics/active", response_model=RubricOut)
def get_active_rubric(
    user: CurrentUser,
    db: DbSession,
    track_slug: str | None = None,
    language: str | None = None,
) -> RubricOut:
    rubric = _rubric(db, user)
    criteria = rubric.criteria
    if track_slug and is_enabled("TRACKS_ENABLED"):
        try:
            from app.services.defaults import apply_track_weights
            from app.services.tracks import get_track, track_rubric_variant

            track = get_track(db, user.college_id, track_slug)
            variant = track_rubric_variant(db, track)
            if variant is not None:
                criteria = apply_track_weights(criteria, variant.weights)
        except NotFoundError:
            pass
    return RubricOut(version=rubric.version, label=rubric.label, criteria=criteria)  # type: ignore[arg-type]


@router.get("/languages")
def languages() -> list[dict[str, str]]:
    """Interview languages. The rubric, scale and schema are identical in all."""
    return [{"code": code, "name": name} for code, name in LANGUAGES.items()]


@router.get("/rubrics/versions", response_model=list[RubricOut])
def rubric_versions(user: CurrentUser, db: DbSession) -> list[RubricOut]:
    rows = (
        db.query(RubricVersion)
        .filter(RubricVersion.college_id == user.college_id)
        .order_by(RubricVersion.created_at.desc())
        .all()
    )
    return [
        RubricOut(version=row.version, label=row.label, criteria=row.criteria)  # type: ignore[arg-type]
        for row in rows
    ]


@router.post("/interviews", response_model=InterviewOut, status_code=201)
@limiter.limit(settings.rate_limit_interview)
def create(
    request: Request, payload: InterviewCreate, user: CurrentUser, db: DbSession, repo: Repo
) -> Interview:
    if user.role != Role.STUDENT.value:
        raise ForbiddenError("Only students can take interviews")
    if payload.mode == "voice" and not is_enabled("VOICE_ENABLED"):
        raise NotFoundError()
    resume = repo.get_or_404(Resume, payload.resume_id, "Resume not found")
    if resume.user_id != user.id:
        raise NotFoundError("Resume not found")
    if payload.track_slug and is_enabled("TRACKS_ENABLED"):
        from app.services.tracks import get_track

        track = get_track(db, user.college_id, payload.track_slug)
        user.track_id = track.id
        user.branch_track = track.slug
    language = payload.language if payload.language in LANGUAGES else user.interview_language
    interview = create_interview(
        db,
        user,
        resume=resume,
        role=(payload.role or "auto"),
        target_role=payload.target_role,
        mode=payload.mode,
        language=language or "en",
        phase=payload.phase,
        focus=payload.focus if is_enabled("INTERVIEW_PLAN_ENABLED") else None,
    )
    db.commit()
    db.refresh(interview)
    analytics_events.track(
        db, user, "interview_started", {"role": interview.role, "mode": interview.mode}
    )
    db.commit()
    return interview


@router.get("/interviews", response_model=list[InterviewOut])
def list_interviews(user: CurrentUser, db: DbSession, repo: Repo) -> list[Interview]:
    if user.role != Role.STUDENT.value:
        return []
    return (
        repo.query(Interview)
        .filter(Interview.user_id == user.id)
        .order_by(Interview.started_at.desc())
        .all()
    )


@router.get("/interviews/{interview_id}", response_model=InterviewDetail)
def get_interview(interview_id: uuid.UUID, user: CurrentUser, db: DbSession) -> InterviewDetail:
    interview = get_owned_interview(db, user, interview_id)
    turns = (
        db.query(InterviewTurn)
        .filter(InterviewTurn.interview_id == interview.id)
        .order_by(InterviewTurn.idx.asc())
        .all()
    )
    base = InterviewOut.model_validate(interview)
    base.plan_summary = plan_summary(interview)
    return InterviewDetail(
        **base.model_dump(),
        rubric_scores=interview.rubric_scores,
        feedback=interview.feedback,
        turns=[TurnOut.model_validate(t) for t in turns],
    )


@router.post("/interviews/{interview_id}/finish", response_model=FeedbackOut)
def finish(interview_id: uuid.UUID, user: CurrentUser, db: DbSession) -> FeedbackOut:
    """Score synchronously. Kept for scripted/offline use; the UI uses the queue path."""
    interview = get_owned_interview(db, user, interview_id)
    if interview.status != InterviewStatus.ACTIVE.value and interview.scoring_status == "scored":
        raise ApiError(409, "Interview is already scored", "already_scored")
    rubric = rubric_for_interview(db, user, interview)
    try:
        finish_interview(db, user, interview, rubric)
        db.commit()
    except (AIOutputError, BudgetExceededError) as exc:
        db.rollback()
        raise ApiError(
            503,
            "Scoring is delayed, not lost. Your answers are saved; retry in a minute.",
            "scoring_delayed",
        ) from exc
    db.refresh(interview)
    turns = (
        db.query(InterviewTurn)
        .filter(InterviewTurn.interview_id == interview.id)
        .order_by(InterviewTurn.idx.asc())
        .all()
    )
    analytics_events.track(db, user, "interview_completed", {"role": interview.role})
    db.commit()
    return _feedback(db, interview, turns)


@router.post("/interviews/{interview_id}/complete", response_model=FeedbackOut)
def complete(interview_id: uuid.UUID, user: CurrentUser, db: DbSession) -> FeedbackOut:
    """End the interview immediately and score in the background.

    The report page polls this endpoint (``scoring_status``) and shows a progress
    state until the score is ready.
    """
    interview = get_owned_interview(db, user, interview_id)
    if interview.status == InterviewStatus.COMPLETED.value and interview.scoring_status == "scored":
        turns = _turns(db, interview)
        return _feedback(db, interview, turns)
    if interview.status == InterviewStatus.ACTIVE.value:
        interview.status = InterviewStatus.COMPLETED.value
        interview.completed_at = datetime.now(UTC)
        interview.scoring_status = "queued"
        gamification.touch_streak(user)
        gamification.award_xp(user, 60)
        db.commit()
        _enqueue_scoring(db, interview)
    turns = _turns(db, interview)
    analytics_events.track(db, user, "interview_completed", {"role": interview.role})
    db.commit()
    return _feedback(db, interview, turns)


@router.get("/interviews/{interview_id}/feedback", response_model=FeedbackOut)
def feedback(interview_id: uuid.UUID, user: CurrentUser, db: DbSession) -> FeedbackOut:
    interview = get_owned_interview(db, user, interview_id)
    turns = _turns(db, interview)
    if interview.scoring_status in {"queued", "pending"} and interview.overall_score is None:
        return _feedback(db, interview, turns)
    if interview.overall_score is None:
        raise ApiError(409, "Scoring is not available yet for this interview", "not_scored")
    analytics_events.track(db, user, "score_viewed", {"role": interview.role})
    db.commit()
    return _feedback(db, interview, turns)


@router.post("/interviews/{interview_id}/dispute", status_code=201)
def dispute(interview_id: uuid.UUID, payload: DisputeIn, user: CurrentUser, db: DbSession) -> dict:
    interview = get_owned_interview(db, user, interview_id)
    if interview.overall_score is None:
        raise ApiError(409, "There is no score to dispute yet", "not_scored")
    existing = (
        db.query(DisputeRequest)
        .filter(
            DisputeRequest.subject_kind == "interview",
            DisputeRequest.subject_id == interview.id,
            DisputeRequest.user_id == user.id,
            DisputeRequest.status == "open",
        )
        .one_or_none()
    )
    if existing is not None:
        return {"id": str(existing.id), "status": existing.status}
    row = DisputeRequest(
        college_id=user.college_id,
        user_id=user.id,
        subject_kind="interview",
        subject_id=interview.id,
        reason=payload.reason,
    )
    db.add(row)
    interview.disputed = True
    interview.needs_review = True
    db.flush()
    # Human mock reviews reuse the same queue (slice 2C).
    if is_enabled("HUMAN_MOCK_ENABLED") and is_enabled("MENTOR_REVIEW_ENABLED"):
        try:
            from app.services import mentors

            review = mentors.request_review(
                db,
                user,
                interview,
                reason="flagged",
                share_consent=True,
            )
            row.review_request_id = review.id
        except ApiError:
            db.rollback()
            raise
    analytics_events.track(db, user, "score_disputed", {"role": interview.role})
    db.commit()
    return {
        "id": str(row.id),
        "status": row.status,
        "message": "A reviewer will look at the score. Your feedback helps improve the rubric.",
    }


def _turns(db: DbSession, interview: Interview) -> list[InterviewTurn]:
    return (
        db.query(InterviewTurn)
        .filter(InterviewTurn.interview_id == interview.id)
        .order_by(InterviewTurn.idx.asc())
        .all()
    )


def _feedback(db: DbSession, interview: Interview, turns: list[InterviewTurn]) -> FeedbackOut:
    criteria = []
    for item in interview.rubric_scores or []:
        criteria.append(
            ScoreCriterionOut(
                key=str(item.get("key", "")),
                label=str(item.get("label", item.get("key", ""))),
                weight=float(item.get("weight", 0)),
                score=int(item.get("score", 0)),
                note=str(item.get("note", "")),
                improvement=str(item.get("improvement", "")),
                evidence=str(item.get("evidence", "")),
                low_confidence=bool(item.get("low_confidence")),
            )
        )
    flags = [str(item.get("reason", "")) for item in (interview.integrity_flags or [])]
    human_rows = (
        db.query(HumanScore)
        .join(ReviewRequest, ReviewRequest.id == HumanScore.review_request_id)
        .filter(
            ReviewRequest.interview_id == interview.id,
            HumanScore.source != "peer",
        )
        .all()
    )
    from app.services import question_scoring

    coaching = (
        [question_scoring.as_dict(row) for row in question_scoring.rows_for(db, interview)]
        if question_scoring.enabled()
        else []
    )
    return FeedbackOut(
        interview_id=interview.id,
        overall_score=interview.overall_score,
        rubric_version=interview.rubric_version,
        criteria=criteria,
        feedback=interview.feedback,
        transcript=[TurnOut.model_validate(t) for t in turns],
        variance_flag=interview.variance_flag,
        scoring_status=interview.scoring_status,
        integrity_level=interview.integrity_level,
        integrity_message=integrity.message_for_student(interview.integrity_level, flags)
        if interview.integrity_level != "clean"
        else "",
        human_review=[
            {
                "overall": row.overall,
                "criteria": row.criteria,
                "comments": row.comments,
                "source": row.source,
                "blind": row.blind,
            }
            for row in human_rows
        ],
        question_scores=coaching,
    )


def _score_payload(result: dict[str, Any], interview: Interview) -> dict[str, Any]:
    return {
        "type": "scored",
        "interview_id": str(interview.id),
        "overall": result["overall"],
        "criteria": result["criteria"],
        "feedback": result["feedback"],
        "variance_flag": result["variance_flag"],
        "rubric_version": result["rubric_version"],
        "prompt_version": result["prompt_version"],
        "model": result["model"],
    }


def _enqueue_scoring(db: DbSession, interview: Interview) -> bool:
    """Queue scoring on ARQ. Returns True when the job was accepted.

    The queue is the default (``SCORING_ASYNC_ENABLED``): a slow model call must
    never run inside the WebSocket request. When the setting is explicitly off, or
    Redis is genuinely unreachable, the caller falls back to the synchronous path —
    and that fallback is logged, so it is a visible choice rather than a silent
    one.
    """
    if not settings.scoring_async_enabled:
        logger.info("scoring_async_disabled interview=%s", interview.id)
        return False
    payload = {"interview_id": str(interview.id)}
    try:
        import asyncio

        from arq import create_pool
        from arq.connections import RedisSettings

        async def _push() -> None:
            pool = await create_pool(RedisSettings.from_dsn(settings.redis_url))
            await pool.enqueue_job("score_interview_job", payload["interview_id"])
            await pool.aclose()

        loop = asyncio.new_event_loop()
        try:
            loop.run_until_complete(
                asyncio.wait_for(_push(), timeout=settings.scoring_async_timeout_seconds)
            )
        finally:
            loop.close()
        return True
    except Exception:  # noqa: BLE001 - Redis may be absent in local/offline runs
        logger.warning("scoring_queue_unavailable interview=%s", interview.id)
        return False


def _score_inline(interview_id: str) -> None:
    from app.db.session import SessionLocal

    with SessionLocal() as session:
        interview = session.get(Interview, uuid.UUID(interview_id))
        if interview is None:
            return
        user = session.get(User, interview.user_id)
        if user is None:
            return
        rubric = (
            session.query(RubricVersion)
            .filter(
                RubricVersion.college_id == interview.college_id,
                RubricVersion.version == interview.rubric_version,
            )
            .one_or_none()
        ) or active_rubric(session, interview.college_id)
        score_finished_interview(session, user, interview, rubric)


@router.websocket("/interviews/{interview_id}/ws")
async def interview_ws(websocket: WebSocket, interview_id: uuid.UUID) -> None:
    db = SessionLocal()
    try:
        try:
            user = user_from_ws(websocket, db)
            interview = get_owned_interview(db, user, interview_id)
        except Exception:
            await websocket.close(code=4401, reason="Unauthorized")
            return
        if interview.status != InterviewStatus.ACTIVE.value:
            await websocket.accept()
            await websocket.send_json(
                {
                    "type": "error",
                    "code": "interview_complete",
                    "message": "This interview is already scored.",
                }
            )
            await websocket.close(code=1000)
            return

        await websocket.accept()
        turns = (
            db.query(InterviewTurn)
            .filter(InterviewTurn.interview_id == interview.id)
            .order_by(InterviewTurn.idx.asc())
            .all()
        )
        rubric = (
            db.query(RubricVersion)
            .filter(
                RubricVersion.college_id == user.college_id,
                RubricVersion.version == interview.rubric_version,
            )
            .one_or_none()
        )
        await websocket.send_json(
            {
                "type": "session",
                "interview_id": str(interview.id),
                "role": interview.role,
                "round": interview.current_round,
                "rounds": interview.round_plan or [r.value for r in Round],
                "language": interview.language,
                "mode": interview.mode,
                "track": interview.track_slug,
                "rubric": {
                    "version": interview.rubric_version,
                    "label": rubric.label if rubric else "Standard rubric",
                    "criteria": rubric.criteria if rubric else [],
                },
                "timer_seconds": interview.duration_seconds,
                "question_seconds": settings.interview_question_seconds,
                "deadline_at": interview.deadline_at.isoformat() if interview.deadline_at else None,
                "integrity": is_enabled("INTEGRITY_ENABLED"),
                "xp": user.xp,
                "plan": plan_summary(interview),
            }
        )
        if turns:
            # Reconnect resumes at the current question, not from the start.
            last_question = next((t for t in reversed(turns) if t.speaker == "interviewer"), None)
            if last_question:
                await _send_section(websocket, interview)
                await websocket.send_json(
                    {
                        "type": "question",
                        "id": str(last_question.id),
                        "round": last_question.round,
                        "text": last_question.content,
                        "is_followup": last_question.is_followup,
                        "resumed": True,
                    }
                )
        else:
            await websocket.send_json({"type": "typing", "on": True})
            question = await run_in_threadpool(start_interview, db, user, interview)
            db.commit()
            await _send_section(websocket, interview)
            await websocket.send_json(
                {
                    "type": "question",
                    "id": str(question.id),
                    "round": question.round,
                    "text": question.content,
                    "is_followup": False,
                }
            )
            await websocket.send_json({"type": "typing", "on": False})

        message_count = 0
        while True:
            raw = await websocket.receive_text()
            if len(raw) > 24_000:
                await websocket.send_json(
                    {
                        "type": "error",
                        "code": "message_too_large",
                        "message": "Keep messages under 24 KB.",
                    }
                )
                continue
            message_count += 1
            if message_count > 120:
                await websocket.send_json(
                    {"type": "error", "code": "rate_limited", "message": "Slow down a little."}
                )
                await websocket.close(code=1008)
                return
            try:
                message = json.loads(raw)
            except json.JSONDecodeError:
                await websocket.send_json(
                    {"type": "error", "code": "invalid_json", "message": "Expected JSON messages."}
                )
                continue
            kind = str(message.get("type", ""))

            if kind == "ping":
                await websocket.send_json({"type": "pong"})

            elif kind == "hint":
                interview.hint_count += 1
                gamification.award_xp(user, -5)
                db.commit()
                await websocket.send_json(
                    {
                        "type": "hint",
                        "text": hint_for(db, interview),
                        "xp_penalty": 5,
                        "xp": user.xp,
                        "hints_used": interview.hint_count,
                    }
                )

            elif kind in {"answer", "voice_answer"}:
                try:
                    frame = AnswerFrame.model_validate(message)
                except Exception:  # noqa: BLE001 - pydantic message is enough
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "invalid_answer",
                            "message": "Give a slightly longer answer.",
                        }
                    )
                    continue
                content = frame.content.strip()
                if len(content) < 2:
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "answer_too_short",
                            "message": "Give a slightly longer answer.",
                        }
                    )
                    continue
                if frame.signals:
                    _record_turn_signals(db, user, interview, frame.signals)
                await websocket.send_json({"type": "typing", "on": True})
                try:
                    step = await run_in_threadpool(
                        submit_answer,
                        db,
                        user,
                        interview,
                        content,
                        answer_seconds=frame.answer_seconds,
                        idempotency_key=frame.idempotency_key,
                    )
                    db.commit()
                except BudgetExceededError:
                    db.rollback()
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": "budget_exceeded",
                            "message": (
                                "You have used this month's AI allowance. Your answers are safe; "
                                "it resets on the 1st."
                            ),
                        }
                    )
                    continue
                except (AIOutputError, ApiError) as exc:
                    db.rollback()
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": getattr(exc, "code", "ai_error"),
                            "message": str(getattr(exc, "detail", exc)),
                        }
                    )
                    continue
                await websocket.send_json({"type": "typing", "on": False})
                if step.round_completed:
                    await websocket.send_json(
                        {
                            "type": "round_complete",
                            "round": step.round_completed,
                            "next": step.next_round,
                            "finished": step.finished,
                        }
                    )
                if step.question is not None:
                    # Announce the section whenever the question changes section:
                    # a new round, a new dimension inside a round, or a probe.
                    if step.next_round or not step.question.is_followup:
                        await _send_section(websocket, interview)
                    payload = {
                        "type": "question",
                        "id": str(step.question.id),
                        "round": step.question.round,
                        "text": step.question.content,
                        "is_followup": step.question.is_followup,
                    }
                    # B3: a probe tells the student *why* it was asked. Only the reason,
                    # never the classification label or the score (there is none).
                    if step.probe and step.question.is_followup:
                        payload["probe"] = _probe_intent(step.probe)
                    await websocket.send_json(payload)
                elif step.finished:
                    await websocket.send_json({"type": "finished"})

            elif kind == "finish":
                await websocket.send_json({"type": "typing", "on": True})
                # Mark the interview finished before any model call, so a slow or
                # failing scorer can never leave the session stuck in ACTIVE.
                if interview.status == InterviewStatus.ACTIVE.value:
                    interview.status = InterviewStatus.COMPLETED.value
                    interview.completed_at = datetime.now(UTC)
                    interview.scoring_status = "queued"
                    gamification.touch_streak(user)
                    gamification.award_xp(user, 60)
                    db.commit()

                # Preferred path: hand scoring to the queue and close the socket
                # straight away. The client polls the feedback endpoint, which
                # already reports the "pending" state.
                if await run_in_threadpool(_enqueue_scoring, db, interview):
                    await websocket.send_json({"type": "typing", "on": False})
                    await websocket.send_json(
                        {
                            "type": "scoring_queued",
                            "interview_id": str(interview.id),
                            "scoring_status": "queued",
                            "message": "Your answers are saved. Scoring starts now.",
                        }
                    )
                    await websocket.close(code=1000)
                    return

                # Explicit local fallback: no queue in this environment.
                await websocket.send_json({"type": "typing", "on": True})
                rubric_row = rubric_for_interview(db, user, interview)
                try:
                    result = await run_in_threadpool(
                        finish_interview, db, user, interview, rubric_row
                    )
                    db.commit()
                except (ApiError, AIOutputError, BudgetExceededError) as exc:
                    db.rollback()
                    await websocket.send_json(
                        {
                            "type": "error",
                            "code": getattr(exc, "code", "scoring_delayed"),
                            "message": "Scoring is delayed, not lost. Reopen the interview to retry.",
                        }
                    )
                    continue
                await websocket.send_json({"type": "typing", "on": False})
                await websocket.send_json(_score_payload(result, interview))
                await websocket.close(code=1000)
                return

            else:
                await websocket.send_json(
                    {"type": "error", "code": "unknown_type", "message": "Unknown message type."}
                )

    except WebSocketDisconnect:
        db.rollback()
    except Exception as exc:  # pragma: no cover - defensive
        logger.exception(
            "interview_ws_failed interview=%s error=%s", interview_id, type(exc).__name__
        )
        try:
            await websocket.send_json(
                {
                    "type": "error",
                    "code": "server_error",
                    "message": "The interview room hit an error. Rejoin to continue.",
                }
            )
        except Exception:
            pass
    finally:
        db.close()


def _record_turn_signals(db, user: User, interview: Interview, signals: dict[str, Any]) -> None:
    if not is_enabled("INTEGRITY_ENABLED"):
        return
    batch = integrity.SignalBatch.from_payload(signals)
    integrity.record_signals(
        db,
        subject_kind="interview",
        subject_id=interview.id,
        user=user,
        batch=batch,
    )
    evaluation = integrity.evaluate(db, subject_kind="interview", subject_id=interview.id)
    integrity.attach_to_interview(db, interview, evaluation)


@router.get("/interviews/{interview_id}/ws", include_in_schema=False)
def ws_probe(interview_id: uuid.UUID) -> JSONResponse:
    return JSONResponse(
        {
            "detail": "This endpoint upgrades to a WebSocket. Connect with a short-lived access token."
        },
        status_code=426,
    )
