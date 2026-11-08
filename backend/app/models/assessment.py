"""Assessments (Phase 2F aptitude + coding, 2F2 integrity, 2G group discussion)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.columns import JSONType
from app.models.mixins import TenantMixin, TimestampMixin


class Assessment(Base, TenantMixin, TimestampMixin):
    """A timed aptitude or coding test. ``mode`` distinguishes practice/assessment."""

    __tablename__ = "assessments"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(20), default="aptitude", nullable=False)
    mode: Mapped[str] = mapped_column(String(20), default="practice", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    # assessment mode: window for the whole batch
    opens_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closes_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    sections: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    negative_marking: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    shuffle: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    one_at_a_time: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allow_back: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    integrity_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    integrity_disclosure: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AssessmentBatch(Base, TenantMixin, TimestampMixin):
    __tablename__ = "assessment_batches"
    __table_args__ = (UniqueConstraint("assessment_id", "user_id", name="uq_batch_user"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    assigned_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AptitudeQuestion(Base, TenantMixin, TimestampMixin):
    __tablename__ = "aptitude_questions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    section: Mapped[str] = mapped_column(String(40), default="quantitative", nullable=False)
    topic: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    difficulty: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)
    stem: Mapped[str] = mapped_column(Text, nullable=False)
    options: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    answer_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # Numeric template for parameterised variants, e.g. "A train travels {a} km in {b} h"
    variant_spec: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class CodingProblem(Base, TenantMixin, TimestampMixin):
    __tablename__ = "coding_problems"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    statement: Mapped[str] = mapped_column(Text, nullable=False)
    topic: Mapped[str] = mapped_column(String(60), default="array", nullable=False)
    difficulty: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)
    languages: Mapped[list[str]] = mapped_column(
        JSONType, default=lambda: ["python"], nullable=False
    )
    starter_code: Mapped[dict[str, str]] = mapped_column(JSONType, default=dict, nullable=False)
    time_limit_ms: Mapped[int] = mapped_column(Integer, default=2000, nullable=False)
    memory_limit_kb: Mapped[int] = mapped_column(Integer, default=262144, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class TestCase(Base, TenantMixin, TimestampMixin):
    __tablename__ = "test_cases"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    problem_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("coding_problems.id", ondelete="CASCADE"), index=True, nullable=False
    )
    stdin: Mapped[str] = mapped_column(Text, default="", nullable=False)
    expected_stdout: Mapped[str] = mapped_column(Text, default="", nullable=False)
    hidden: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    weight: Mapped[int] = mapped_column(Integer, default=1, nullable=False)


class AssessmentAttempt(Base, TenantMixin, TimestampMixin):
    __tablename__ = "assessment_attempts"
    __table_args__ = (
        UniqueConstraint("assessment_id", "user_id", name="uq_attempt_user_assessment"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    assessment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("assessments.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), default="in_progress", nullable=False)
    seed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    # Server-side deadline: the client clock is never trusted.
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    question_order: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, default=list, nullable=False
    )
    answers: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    score: Mapped[float | None] = mapped_column(Float)
    max_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    per_topic: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    integrity_level: Mapped[str] = mapped_column(String(20), default="clean", nullable=False)
    needs_review: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class CodeSubmission(Base, TenantMixin, TimestampMixin):
    __tablename__ = "code_submissions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    attempt_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("assessment_attempts.id", ondelete="CASCADE"), index=True
    )
    problem_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("coding_problems.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    language: Mapped[str] = mapped_column(String(20), default="python", nullable=False)
    source_code: Mapped[str] = mapped_column(Text, default="", nullable=False)
    verdict: Mapped[str] = mapped_column(String(24), default="pending", nullable=False)
    passed: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    runtime_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_excerpt: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_submission: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class IntegritySignal(Base, TenantMixin, TimestampMixin):
    """Event METADATA only. Never clipboard contents, keystrokes, webcam or screen."""

    __tablename__ = "integrity_signals"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    subject_kind: Mapped[str] = mapped_column(String(20), default="interview", nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(index=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    turn_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("interview_turns.id", ondelete="CASCADE")
    )
    question_id: Mapped[uuid.UUID | None] = mapped_column()
    signal_type: Mapped[str] = mapped_column(String(40), nullable=False)
    count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    chars: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    detail: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)


class IntegrityFlag(Base, TenantMixin, TimestampMixin):
    __tablename__ = "integrity_flags"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    subject_kind: Mapped[str] = mapped_column(String(20), default="interview", nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(index=True, nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    level: Mapped[str] = mapped_column(String(20), default="review", nullable=False)
    reasons: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    summary: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    review_status: Mapped[str] = mapped_column(String(20), default="open", nullable=False)
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    decision: Mapped[str] = mapped_column(String(30), default="", nullable=False)
    decision_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    student_contest: Mapped[str] = mapped_column(Text, default="", nullable=False)
    student_contested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class SimilarityCheck(Base, TenantMixin, TimestampMixin):
    __tablename__ = "similarity_checks"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    subject_kind: Mapped[str] = mapped_column(String(20), default="coding", nullable=False)
    subject_id: Mapped[uuid.UUID] = mapped_column(index=True, nullable=False)
    other_subject_id: Mapped[uuid.UUID] = mapped_column(nullable=False)
    similarity: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    flagged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


# --------------------------------------------------------------------------- #
# Group discussion (2G)
# --------------------------------------------------------------------------- #
class GDTopic(Base, TenantMixin, TimestampMixin):
    __tablename__ = "gd_topics"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(40), default="general", nullable=False)
    stances: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class GDSession(Base, TenantMixin, TimestampMixin):
    __tablename__ = "gd_sessions"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    topic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("gd_topics.id", ondelete="SET NULL"), index=True
    )
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    max_turns: Mapped[int] = mapped_column(Integer, default=16, nullable=False)
    turn_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    time_limit_seconds: Mapped[int] = mapped_column(Integer, default=600, nullable=False)
    participants: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, default=list, nullable=False
    )
    rubric: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    transcript: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    overall_score: Mapped[float | None] = mapped_column(Float)
    rubric_scores: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, default=list, nullable=False
    )
    feedback: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    rubric_version: Mapped[str] = mapped_column(String(32), default="gd-v1", nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), default="v2", nullable=False)
    model: Mapped[str] = mapped_column(String(120), default="mock", nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
