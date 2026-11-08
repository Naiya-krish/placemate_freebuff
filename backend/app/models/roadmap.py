"""Domain roadmap engine (Phase 2B2).

The planner is deterministic Python (``services/roadmap_planner.py``); the LLM may
only write explanations. These tables hold the curated skill graph and the plans.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.columns import JSONType
from app.models.mixins import SoftDeleteMixin, TenantMixin, TimestampMixin


class RoleProfile(Base, TenantMixin, TimestampMixin, SoftDeleteMixin):
    """A target job role, e.g. Data Analyst or Embedded Engineer."""

    __tablename__ = "role_profiles"
    __table_args__ = (UniqueConstraint("college_id", "slug", name="uq_role_profile_slug"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    college_id: Mapped[uuid.UUID | None] = mapped_column(  # type: ignore[assignment]
        ForeignKey("colleges.id", ondelete="CASCADE"), index=True
    )
    slug: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    role_code: Mapped[str] = mapped_column(String(40), default="swe", nullable=False)
    branches: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    is_global: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Skill(Base, TenantMixin, TimestampMixin):
    __tablename__ = "skills"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    college_id: Mapped[uuid.UUID | None] = mapped_column(  # type: ignore[assignment]
        ForeignKey("colleges.id", ondelete="CASCADE"), index=True
    )
    slug: Mapped[str] = mapped_column(String(80), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    # level 1 = awareness … 4 = expert; importance = how much the role needs it
    level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    importance: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    interview_topics: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    question_bank_topics: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    aptitude_topics: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    coding_topics: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    is_global: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class RoleSkill(Base, TenantMixin, TimestampMixin):
    __tablename__ = "role_skills"
    __table_args__ = (UniqueConstraint("role_id", "skill_id", name="uq_role_skill"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("role_profiles.id", ondelete="CASCADE"), index=True, nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"), index=True, nullable=False
    )
    target_level: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    importance: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)


class SkillPrerequisite(Base, TenantMixin, TimestampMixin):
    __tablename__ = "skill_prerequisites"
    __table_args__ = (
        UniqueConstraint("skill_id", "prerequisite_skill_id", name="uq_skill_prerequisite"),
    )

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    skill_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"), index=True, nullable=False
    )
    prerequisite_skill_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"), index=True, nullable=False
    )


class SkillAssessmentLink(Base, TenantMixin, TimestampMixin):
    __tablename__ = "skill_assessment_links"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    skill_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"), index=True, nullable=False
    )
    kind: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # question|aptitude|coding|interview
    topic: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    question_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("questions.id", ondelete="SET NULL")
    )


class LearningResource(Base, TenantMixin, TimestampMixin):
    __tablename__ = "learning_resources"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    skill_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("skills.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    url: Mapped[str] = mapped_column(String(600), default="", nullable=False)
    kind: Mapped[str] = mapped_column(String(40), default="article", nullable=False)
    minutes: Mapped[int] = mapped_column(Integer, default=20, nullable=False)
    source_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    last_reviewed: Mapped[date | None] = mapped_column(Date)
    is_global: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class RoadmapPlan(Base, TenantMixin, TimestampMixin):
    __tablename__ = "roadmap_plans"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    role_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("role_profiles.id", ondelete="SET NULL"), index=True
    )
    role_slug: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    deadline: Mapped[date | None] = mapped_column(Date)
    daily_minutes: Mapped[int] = mapped_column(Integer, default=45, nullable=False)
    planner_version: Mapped[str] = mapped_column(String(32), default="planner-v1", nullable=False)
    inputs_hash: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    plan: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    readiness: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RoadmapTask(Base, TenantMixin, TimestampMixin):
    __tablename__ = "roadmap_tasks"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    plan_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("roadmap_plans.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    ord: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    phase: Mapped[str] = mapped_column(String(20), default="foundations", nullable=False)
    kind: Mapped[str] = mapped_column(String(20), default="learn", nullable=False)
    skill_slug: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    detail: Mapped[str] = mapped_column(Text, default="", nullable=False)
    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("learning_resources.id", ondelete="SET NULL")
    )
    minutes: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date)
    why: Mapped[str] = mapped_column(Text, default="", nullable=False)
    ai_generated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    snoozed_until: Mapped[date | None] = mapped_column(Date)


class SkillProficiency(Base, TenantMixin, TimestampMixin):
    __tablename__ = "skill_proficiencies"
    __table_args__ = (UniqueConstraint("user_id", "skill_slug", name="uq_skill_proficiency"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    skill_slug: Mapped[str] = mapped_column(String(80), nullable=False)
    proficiency: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    evidence: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    # True when the only "evidence" is a resume claim (claimed, unverified).
    claimed_only: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class RoadmapLog(Base, TenantMixin, TimestampMixin):
    __tablename__ = "roadmap_log"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    plan_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("roadmap_plans.id", ondelete="SET NULL")
    )
    event: Mapped[str] = mapped_column(String(40), nullable=False)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
