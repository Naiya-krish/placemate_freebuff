from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.columns import JSONType
from app.models.enums import InterviewStatus, Round


class Interview(Base):
    __tablename__ = "interviews"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    college_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("colleges.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    resume_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("resumes.id", ondelete="SET NULL"), index=True
    )
    role: Mapped[str] = mapped_column(String(40), default="swe", nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), default=InterviewStatus.ACTIVE.value, nullable=False
    )
    current_round: Mapped[str] = mapped_column(
        String(16), default=Round.PROJECT.value, nullable=False
    )
    current_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    followups_asked: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    hint_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    rubric_version: Mapped[str] = mapped_column(String(32), default="v1", nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), default="v1", nullable=False)
    model: Mapped[str] = mapped_column(String(120), default="mock", nullable=False)
    overall_score: Mapped[float | None] = mapped_column(Float)
    rubric_scores: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, default=list, nullable=False
    )
    feedback: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    variance_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # --- Phase 2 / launch additions (additive, defaulted) ---
    mode: Mapped[str] = mapped_column(String(10), default="text", nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    track_slug: Mapped[str | None] = mapped_column(String(60))
    scoring_status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    integrity_level: Mapped[str] = mapped_column(String(20), default="clean", nullable=False)
    integrity_flags: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, default=list, nullable=False
    )
    round_plan: Mapped[list[str]] = mapped_column(
        JSONType, default=lambda: ["project", "technical", "hr"], nullable=False
    )
    tokens_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    current_question_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    phase: Mapped[str] = mapped_column(String(20), default="practice", nullable=False)
    question_set: Mapped[str] = mapped_column(String(4), default="", nullable=False)
    proctored: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    disputed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    second_judge_score: Mapped[float | None] = mapped_column(Float)

    # --- B1: declared interview plan (sections, dimensions, probe budgets) ---
    # Empty when ``INTERVIEW_PLAN_ENABLED`` is off; the legacy round plan then drives
    # question selection exactly as before.
    plan: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)

    # --- B3: adaptive probing (schema shipped by revision c2d5f8b13e46) ---
    # ``followup_depth`` is the length of the probe thread currently open, i.e. how
    # many follow-ups in a row have been spent since the last direct question.
    # ``followup_plan`` holds the engine's view of that thread:
    # ``{dimension, trigger, claim, trigger_turn_id, thread_turn_ids, count, depth}``.
    # Both stay empty/zero when ``INTERVIEW_PROBING_ENABLED`` is off, which keeps the
    # pre-B3 behaviour byte-identical.
    followup_depth: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    followup_plan: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)


class InterviewTurn(Base):
    __tablename__ = "interview_turns"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    college_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("colleges.id", ondelete="CASCADE"), index=True, nullable=False
    )
    interview_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), index=True, nullable=False
    )
    idx: Mapped[int] = mapped_column(Integer, nullable=False)
    round: Mapped[str] = mapped_column(String(16), nullable=False)
    speaker: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_followup: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    hint_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # --- additions ---
    question_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("questions.id", ondelete="SET NULL"), index=True
    )
    idle_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    answer_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(String(64), index=True)
    source: Mapped[str] = mapped_column(String(20), default="text", nullable=False)
    edited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    delivery_metrics: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)

    # --- B3: adaptive probing (schema shipped by revision c2d5f8b13e46) ---
    # A candidate turn carries the validated assessment of that answer (how it was
    # classified and why a probe was or was not justified). An interviewer turn
    # carries the dimension it examines. Both are empty/None before B3 or when the
    # feature is off. See ``app/services/probing.py``.
    assessment: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    dimension: Mapped[str | None] = mapped_column(String(40))


class InterviewScore(Base):
    __tablename__ = "interview_scores"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    college_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("colleges.id", ondelete="CASCADE"), index=True, nullable=False
    )
    interview_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    samples: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    medians: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    overall: Mapped[float] = mapped_column(Float, nullable=False)
    spread: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    variance_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rubric_version: Mapped[str] = mapped_column(String(32), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    # --- additions ---
    evidence_check: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    low_confidence_criteria: Mapped[list[str]] = mapped_column(
        JSONType, default=list, nullable=False
    )
    second_judge: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    scoring_status: Mapped[str] = mapped_column(String(24), default="scored", nullable=False)
    error: Mapped[str] = mapped_column(Text, default="", nullable=False)
    feedback_prompt_version: Mapped[str] = mapped_column(String(32), default="", nullable=False)


class InterviewQuestionScore(Base):
    """Slice B4 - coaching grade for ONE answered question.

    Deliberately a separate table from ``interview_scores``: that row is the scored
    result that feeds readiness and officer analytics, and this one must never be
    able to reach them. Keeping them in different tables means an aggregate query has
    to name this table explicitly, so "coaching only" is a property of the schema and
    not of a convention someone could forget.

    Nothing here is ever summed into ``interviews.overall_score`` or
    ``interview_scores.overall``. See ``docs/adr/020-b4-coaching-scores.md``.
    """

    __tablename__ = "interview_question_scores"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    college_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("colleges.id", ondelete="CASCADE"), index=True, nullable=False
    )
    interview_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), index=True, nullable=False
    )
    # The candidate turn this grades. Unique: one evaluation per answer, so a retry
    # or a reconnect can never double-grade the same turn.
    answer_turn_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("interview_turns.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    # The interviewer turn that asked the question, when it is known.
    question_turn_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("interview_turns.id", ondelete="SET NULL"), index=True
    )

    position: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    round: Mapped[str] = mapped_column(String(16), default="", nullable=False)
    dimension: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    question: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # The question's own rubric keys are reused (no new rubric is invented), so a
    # per-question score is comparable with the whole-interview criteria.
    criteria: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    # Weighted 0-100 convenience value for display only. Never aggregated.
    score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # At least one of these is a verbatim quote from the answer, checked
    # deterministically by ``services.question_scoring`` the same way the
    # whole-interview scorer checks its evidence.
    quotes: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    missed: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    # "bank" when the model answer came from reviewed question-bank content,
    # "guidance" when we had to generate it. The UI must label the second one.
    model_answer: Mapped[str] = mapped_column(Text, default="", nullable=False)
    model_answer_source: Mapped[str] = mapped_column(String(10), default="guidance", nullable=False)

    prompt_version: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    model: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="evaluated", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
