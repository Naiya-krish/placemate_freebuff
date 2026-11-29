from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import InterviewStatus, Round, Speaker
from app.schemas.common import ORMModel


class InterviewCreate(BaseModel):
    resume_id: uuid.UUID
    role: str = Field(default="swe", max_length=40)
    target_role: str | None = Field(default=None, max_length=80)
    language: str | None = Field(default=None, max_length=8)
    mode: str = Field(default="text", max_length=10)
    track_slug: str | None = Field(default=None, max_length=60)
    phase: str = Field(default="practice", max_length=20)
    # B1: interview focus. Unknown values fall back to "mixed" server-side.
    focus: str | None = Field(default=None, max_length=20)


class RubricCriterionOut(BaseModel):
    key: str
    label: str
    weight: float
    description: str


class RubricOut(BaseModel):
    version: str
    label: str
    criteria: list[RubricCriterionOut]


class TurnOut(ORMModel):
    id: uuid.UUID
    idx: int
    round: Round
    speaker: Speaker
    content: str
    is_followup: bool
    hint_used: bool
    created_at: datetime


class ScoreCriterionOut(BaseModel):
    key: str
    label: str
    weight: float
    score: int
    note: str
    improvement: str
    evidence: str = ""
    low_confidence: bool = False


class InterviewOut(ORMModel):
    id: uuid.UUID
    resume_id: uuid.UUID | None
    role: str
    status: InterviewStatus
    current_round: Round
    rubric_version: str
    prompt_version: str
    model: str
    overall_score: float | None
    duration_seconds: int
    hint_count: int
    variance_flag: bool
    needs_review: bool
    started_at: datetime
    completed_at: datetime | None
    mode: str = "text"
    language: str = "en"
    track_slug: str | None = None
    scoring_status: str = "pending"
    integrity_level: str = "clean"
    disputed: bool = False
    # Empty unless the interview was planned (INTERVIEW_PLAN_ENABLED).
    plan: dict[str, Any] = Field(default_factory=dict)
    plan_summary: list[dict[str, Any]] = Field(default_factory=list)


class InterviewDetail(InterviewOut):
    rubric_scores: list[dict[str, Any]]
    feedback: dict[str, Any]
    turns: list[TurnOut]


class FeedbackOut(BaseModel):
    interview_id: uuid.UUID
    overall_score: float | None
    rubric_version: str
    criteria: list[ScoreCriterionOut]
    feedback: dict[str, Any]
    transcript: list[TurnOut]
    variance_flag: bool
    scoring_status: str = "scored"
    integrity_level: str = "clean"
    integrity_message: str = ""
    disclaimer: str = "Practice guidance, not a hiring decision."
    human_review: list[dict[str, Any]] = Field(default_factory=list)
    # B4: per-question coaching. Empty when the flag is off or the pass has not run.
    # Every entry carries ``is_coaching_only: true`` and none of it is part of
    # ``overall_score``; the UI labels it as coaching, never as the score.
    question_scores: list[dict[str, Any]] = Field(default_factory=list)


class AnswerIn(BaseModel):
    content: str = Field(min_length=1, max_length=4000)


class DisputeIn(BaseModel):
    reason: str = Field(min_length=3, max_length=2000)
