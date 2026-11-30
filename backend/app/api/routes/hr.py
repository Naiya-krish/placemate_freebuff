"""Slice B5 - the behavioural answer library API.

Every route requires ``HR_DEPTH_ENABLED``. With the flag off the router is not mounted, so
the paths 404 rather than 403: a disabled feature must not be enumerable.

Security posture, matching ``routes/projects.py``:

* **Tenant isolated.** Every query filters ``college_id`` *and* ``user_id``. A story that
  belongs to another student, in this college or any other, is a 404 and never a 403 - that
  would confirm the row exists.
* **Students only.** Officers and admins see aggregates elsewhere; they cannot read a
  student's personal stories through this route.
* **Untrusted text.** The body is the student's own writing, stored as data and length
  capped. It is never executed, never used as a prompt, and never reaches an interviewer.
* **Fail closed.** A missing migration is a 503 with a clear message, not a 500 trace.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field
from sqlalchemy.exc import OperationalError, ProgrammingError

from app.api.deps import CurrentUser, DbSession
from app.core.errors import ApiError, NotFoundError
from app.core.flags import require_flag
from app.models.enums import Role
from app.models.story import AnswerStory
from app.services.competencies import (
    COMPETENCIES,
    COMPETENCY_BY_KEY,
    COMPETENCY_KEYS,
    detect_star,
    missing_star,
)

logger = logging.getLogger(__name__)

router = APIRouter(tags=["hr"])

MAX_PART = 1200
MAX_TITLE = 120

STAR_PARTS: tuple[str, ...] = ("situation", "task", "action", "result")


class StoryIn(BaseModel):
    competency: str = Field(min_length=2, max_length=40)
    title: str = Field(default="", max_length=MAX_TITLE)
    situation: str = Field(default="", max_length=MAX_PART)
    task: str = Field(default="", max_length=MAX_PART)
    action: str = Field(default="", max_length=MAX_PART)
    result: str = Field(default="", max_length=MAX_PART)
    approved: bool = False


class StoryPatch(BaseModel):
    title: str | None = Field(default=None, max_length=MAX_TITLE)
    situation: str | None = Field(default=None, max_length=MAX_PART)
    task: str | None = Field(default=None, max_length=MAX_PART)
    action: str | None = Field(default=None, max_length=MAX_PART)
    result: str | None = Field(default=None, max_length=MAX_PART)
    approved: bool | None = None


def _student(user: CurrentUser) -> None:
    require_flag("HR_DEPTH_ENABLED")
    if user.role != Role.STUDENT.value:
        raise ApiError(403, "The answer library is a student feature", "forbidden")


def _table_ready(db: DbSession) -> None:
    try:
        db.query(AnswerStory.id).limit(1).all()
    except (OperationalError, ProgrammingError) as exc:
        logger.warning("answer_stories table unavailable: %s", type(exc).__name__)
        raise ApiError(
            503,
            "The answer library is not available yet. Run the database migrations.",
            "migrations_pending",
        ) from exc


def _competency(value: str) -> str:
    key = (value or "").strip().lower().replace("-", "_").replace(" ", "_")
    if key not in COMPETENCY_KEYS:
        raise ApiError(422, f"Unknown competency: {value}", "unknown_competency")
    return key


def _story_text(story: AnswerStory) -> str:
    """The four parts joined, in STAR order, for the deterministic detector."""
    return " ".join(getattr(story, part) for part in STAR_PARTS if getattr(story, part))


def _recompute_missing(story: AnswerStory) -> None:
    story.missing = missing_star(_story_text(story))


def _out(story: AnswerStory) -> dict[str, Any]:
    entry = COMPETENCY_BY_KEY[story.competency]
    return {
        "id": str(story.id),
        "competency": story.competency,
        "competency_label": entry.label,
        "title": story.title,
        "situation": story.situation,
        "task": story.task,
        "action": story.action,
        "result": story.result,
        "star": detect_star(_story_text(story)),
        "missing": list(story.missing or []),
        "approved": story.approved,
        "created_at": story.created_at.isoformat() if story.created_at else None,
        "updated_at": story.updated_at.isoformat() if story.updated_at else None,
    }


def _owned(db: DbSession, user: CurrentUser, story_id: uuid.UUID) -> AnswerStory:
    story = (
        db.query(AnswerStory)
        .filter(
            AnswerStory.id == story_id,
            AnswerStory.college_id == user.college_id,
            AnswerStory.user_id == user.id,
        )
        .one_or_none()
    )
    if story is None:
        raise NotFoundError("Story not found")
    return story


@router.get("/hr/competencies")
def list_competencies(user: CurrentUser) -> dict[str, Any]:
    """The taxonomy, so the UI renders the same list the interview plans from."""
    require_flag("HR_DEPTH_ENABLED")
    return {
        "competencies": [
            {"key": c.key, "label": c.label, "goal": c.goal, "prompts": list(c.prompts)}
            for c in COMPETENCIES
        ],
        "star_parts": list(STAR_PARTS),
    }


@router.get("/hr/stories")
def list_stories(user: CurrentUser, db: DbSession) -> dict[str, Any]:
    _student(user)
    _table_ready(db)
    rows = (
        db.query(AnswerStory)
        .filter(AnswerStory.college_id == user.college_id, AnswerStory.user_id == user.id)
        .order_by(AnswerStory.competency.asc(), AnswerStory.updated_at.desc())
        .all()
    )
    covered = {row.competency for row in rows}
    return {
        "stories": [_out(row) for row in rows],
        "covered": sorted(covered),
        "uncovered": [key for key in COMPETENCY_KEYS if key not in covered],
    }


@router.post("/hr/stories", status_code=201)
def create_story(payload: StoryIn, user: CurrentUser, db: DbSession) -> dict[str, Any]:
    _student(user)
    _table_ready(db)
    story = AnswerStory(
        college_id=user.college_id,
        user_id=user.id,
        competency=_competency(payload.competency),
        title=payload.title.strip(),
        situation=payload.situation.strip(),
        task=payload.task.strip(),
        action=payload.action.strip(),
        result=payload.result.strip(),
        approved=payload.approved,
    )
    _recompute_missing(story)
    db.add(story)
    db.commit()
    db.refresh(story)
    return _out(story)


@router.patch("/hr/stories/{story_id}")
def update_story(
    story_id: uuid.UUID, payload: StoryPatch, user: CurrentUser, db: DbSession
) -> dict[str, Any]:
    _student(user)
    _table_ready(db)
    story = _owned(db, user, story_id)
    for field in STAR_PARTS:
        value = getattr(payload, field)
        if value is not None:
            setattr(story, field, value.strip())
    if payload.title is not None:
        story.title = payload.title.strip()
    if payload.approved is not None:
        story.approved = payload.approved
    # Recomputed on every edit: a story is only "complete" as of its last save.
    _recompute_missing(story)
    db.commit()
    db.refresh(story)
    return _out(story)


@router.delete("/hr/stories/{story_id}", status_code=204, response_class=Response)
def delete_story(story_id: uuid.UUID, user: CurrentUser, db: DbSession) -> Response:
    _student(user)
    _table_ready(db)
    story = _owned(db, user, story_id)
    db.delete(story)
    db.commit()
    return Response(status_code=204)
