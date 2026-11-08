"""Group-discussion practice (Phase 2G, text first).

An AI moderator and 2-3 simulated participants with different stances discuss a
reviewed topic. Scoring uses the same pipeline principles as interviews:
structured output, schema validation, 3 samples, median, versions stored.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession
from app.core.config import settings
from app.core.errors import ApiError, NotFoundError
from app.core.flags import require_flag
from app.models.assessment import GDSession, GDTopic
from app.models.enums import Role
from app.models.user import User
from app.schemas.ai import GDModeratorAI, GDTurnAI, RubricScoreAI
from app.schemas.phase2 import GDOut, GDStart, GDTurnIn
from app.services.defaults import GD_CRITERIA, GD_RUBRIC_VERSION
from app.services.llm.client import LLMClient
from app.services.safety import detect_injection, fence_untrusted, sanitize_text

router = APIRouter(tags=["gd"])

TURN_LIMIT = 16
TIME_LIMIT_SECONDS = 600


@router.get("/gd/topics")
def topics(user: CurrentUser, db: DbSession) -> list[dict]:
    require_flag("GD_ENABLED")
    rows = (
        db.query(GDTopic)
        .filter(GDTopic.college_id == user.college_id, GDTopic.is_active.is_(True))
        .order_by(GDTopic.title.asc())
        .all()
    )
    return [
        {
            "id": str(row.id),
            "title": row.title,
            "prompt": row.prompt,
            "category": row.category,
            "participants": [s.get("name") for s in row.stances],
        }
        for row in rows
    ]


@router.get("/gd/rubric")
def rubric() -> dict:
    return {"version": GD_RUBRIC_VERSION, "criteria": GD_CRITERIA}


@router.post("/gd", response_model=GDOut)
def start(payload: GDStart, user: CurrentUser, db: DbSession) -> GDSession:
    require_flag("GD_ENABLED")
    if user.role != Role.STUDENT.value:
        from app.core.errors import ForbiddenError

        raise ForbiddenError("Group discussion practice is for students")
    if payload.topic_id:
        topic = (
            db.query(GDTopic)
            .filter(GDTopic.id == payload.topic_id, GDTopic.college_id == user.college_id)
            .one_or_none()
        )
    else:
        topic = (
            db.query(GDTopic)
            .filter(GDTopic.college_id == user.college_id, GDTopic.is_active.is_(True))
            .order_by(GDTopic.created_at.asc())
            .first()
        )
    if topic is None:
        raise NotFoundError("No group-discussion topic is available yet")
    session = GDSession(
        college_id=user.college_id,
        user_id=user.id,
        topic_id=topic.id,
        language=payload.language,
        max_turns=TURN_LIMIT,
        time_limit_seconds=TIME_LIMIT_SECONDS,
        participants=topic.stances,
        rubric=[dict(c) for c in GD_CRITERIA],
        transcript=[
            {
                "turn": 0,
                "speaker": "moderator",
                "content": f"Welcome. Today's topic: {topic.prompt} Please make your opening point.",
                "created_at": datetime.now(UTC).isoformat(),
            }
        ],
        turn_count=1,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


@router.post("/gd/{session_id}/turn", response_model=GDOut)
def take_turn(
    session_id: uuid.UUID, payload: GDTurnIn, user: CurrentUser, db: DbSession
) -> GDSession:
    require_flag("GD_ENABLED")
    session = _owned(db, user, session_id)
    if session.status != "active":
        raise ApiError(409, "This discussion is closed", "gd_closed")
    if session.turn_count >= session.max_turns:
        return _finish(db, user, session)
    message = sanitize_text(payload.message, max_chars=1200)
    if len(message) < 2:
        raise ApiError(422, "Write a slightly longer point", "too_short")
    flags = detect_injection(message)
    _append(session, "candidate", message, flags)
    _participant_replies(db, user, session)
    session.turn_count = len(session.transcript)
    if session.turn_count >= session.max_turns:
        return _finish(db, user, session)
    db.commit()
    db.refresh(session)
    return session


@router.post("/gd/{session_id}/end", response_model=GDOut)
def end(session_id: uuid.UUID, user: CurrentUser, db: DbSession) -> GDSession:
    require_flag("GD_ENABLED")
    session = _owned(db, user, session_id)
    if session.status == "completed":
        return session
    return _finish(db, user, session)


@router.get("/gd/{session_id}", response_model=GDOut)
def read(session_id: uuid.UUID, user: CurrentUser, db: DbSession) -> GDSession:
    require_flag("GD_ENABLED")
    return _owned(db, user, session_id)


@router.get("/gd/mine")
def mine(user: CurrentUser, db: DbSession) -> list[dict]:
    require_flag("GD_ENABLED")
    rows = (
        db.query(GDSession)
        .filter(GDSession.user_id == user.id, GDSession.college_id == user.college_id)
        .order_by(GDSession.created_at.desc())
        .limit(25)
        .all()
    )
    return [
        {
            "id": str(row.id),
            "status": row.status,
            "overall_score": row.overall_score,
            "turn_count": row.turn_count,
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
        for row in rows
    ]


def _owned(db: Session, user: User, session_id: uuid.UUID) -> GDSession:
    row = db.get(GDSession, session_id)
    if row is None or row.college_id != user.college_id or row.user_id != user.id:
        raise NotFoundError("Discussion not found")
    return row


def _append(session: GDSession, speaker: str, content: str, flags: list[str] | None = None) -> None:
    transcript = list(session.transcript or [])
    transcript.append(
        {
            "turn": len(transcript),
            "speaker": speaker,
            "content": content[:1200],
            "flags": flags or [],
            "created_at": datetime.now(UTC).isoformat(),
        }
    )
    session.transcript = transcript


def _participant_replies(db: Session, user: User, session: GDSession) -> None:
    topic = db.get(GDTopic, session.topic_id) if session.topic_id else None
    topic_prompt = topic.prompt if topic else "the topic"
    llm = LLMClient(db, user, feature="gd_turn")
    for stance in (session.participants or [])[:2]:
        variables = {
            "topic": topic_prompt,
            "stance": stance.get("stance", "neutral"),
            "language": session.language,
            "discussion_block": fence_untrusted(
                "DISCUSSION", _transcript_text(session), max_chars=8000
            ),
        }
        try:
            reply, _ = llm.structured("gd_turn", variables, GDTurnAI, retries=0)
            _append(session, str(stance.get("name", "participant")), reply.message)
        except Exception:  # noqa: BLE001 - simulated participants must never block the room
            continue
    if (session.turn_count or 0) % 4 == 3:
        try:
            moderator, _ = llm.structured(
                "gd_moderator",
                {
                    "topic": topic_prompt,
                    "language": session.language,
                    "turn": session.turn_count,
                    "max_turns": session.max_turns,
                    "discussion_block": fence_untrusted(
                        "DISCUSSION", _transcript_text(session), max_chars=8000
                    ),
                },
                GDModeratorAI,
                retries=0,
            )
            _append(session, "moderator", moderator.message)
        except Exception:  # noqa: BLE001
            pass


def _transcript_text(session: GDSession) -> str:
    return "\n".join(
        f"{item.get('speaker')}: {item.get('content')}" for item in (session.transcript or [])
    )


def _finish(db: Session, user: User, session: GDSession) -> GDSession:
    variables = {
        "rubric_block": "\n".join(f"- {c['key']}: {c['description']}" for c in GD_CRITERIA),
        "transcript_block": fence_untrusted(
            "GD_TRANSCRIPT", _transcript_text(session), max_chars=14_000
        ),
        "role": "general",
        "language": session.language,
        "rubric": [dict(c) for c in GD_CRITERIA],
        "answers": [
            item["content"] for item in session.transcript if item.get("speaker") == "candidate"
        ],
        "transcript": _transcript_text(session),
    }
    llm = LLMClient(db, user, feature="gd_scoring")
    samples: list[RubricScoreAI] = []
    model = settings.llm_model_scoring
    for _ in range(max(1, settings.scoring_samples)):
        try:
            sample, meta = llm.structured(
                "gd_scoring",
                variables,
                RubricScoreAI,
                tier="scoring",
                temperature=settings.scoring_temperature,
                retries=1,
            )
            samples.append(sample)
            model = meta.model
        except Exception:  # noqa: BLE001
            continue
    if not samples:
        session.status = "failed"
        db.commit()
        raise ApiError(503, "Scoring is delayed. Please retry in a minute.", "scoring_delayed")
    medians: list[dict[str, Any]] = []
    for criterion in GD_CRITERIA:
        key = str(criterion["key"])
        values = [int(c.score) for sample in samples for c in sample.criteria if c.key == key]
        if not values:
            continue
        values.sort()
        score = values[len(values) // 2]
        medians.append(
            {
                "key": key,
                "label": criterion["label"],
                "weight": float(str(criterion["weight"])),
                "score": score,
                "note": next(
                    (c.note for sample in samples for c in sample.criteria if c.key == key), ""
                ),
                "improvement": next(
                    (c.improvement for sample in samples for c in sample.criteria if c.key == key),
                    "",
                ),
                "evidence": next(
                    (c.evidence for sample in samples for c in sample.criteria if c.key == key), ""
                ),
            }
        )
    overall = round(
        sum(float(str(item["score"])) / 10 * float(str(item["weight"])) * 100 for item in medians),  # type: ignore[arg-type]
        1,
    )
    session.rubric_scores = medians
    session.overall_score = overall
    session.feedback = {
        "summary": samples[0].summary,
        "strengths": samples[0].strengths,
        "improvements": samples[0].improvements,
        "samples_used": len(samples),
        "rubric_label": "Group discussion rubric v1",
        "disclaimer": "Practice guidance, not a hiring decision.",
    }
    session.status = "completed"
    session.completed_at = datetime.now(UTC)
    session.model = model
    db.commit()
    db.refresh(session)
    return session
