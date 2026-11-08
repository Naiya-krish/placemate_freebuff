"""Branch tracks (Phase 2B): config-driven, never hard-coded per branch."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import (
    Boolean,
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
from app.models.mixins import TenantMixin, TimestampMixin


class Track(Base, TenantMixin, TimestampMixin):
    """A role/branch preparation track.

    ``college_id`` is nullable so platform admins can publish global tracks that
    every college inherits. ``slug`` is stable, ``name`` is localisable data.
    """

    __tablename__ = "tracks"
    __table_args__ = (UniqueConstraint("college_id", "slug", name="uq_track_college_slug"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    college_id: Mapped[uuid.UUID | None] = mapped_column(  # type: ignore[assignment]
        ForeignKey("colleges.id", ondelete="CASCADE"), index=True
    )
    slug: Mapped[str] = mapped_column(String(60), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # e.g. ["CSE", "IT", "ECE"], target role codes, or "all"
    branches: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    target_roles: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    # dual-track branches (ECE/EEE) expose two sub-tracks in the UI
    dual_track: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sub_tracks: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    # ordered list of round descriptors: [{"key": "software", "rounds": ["project","technical","hr"]}]
    round_plan: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    question_set_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("track_question_sets.id", ondelete="SET NULL")
    )
    rubric_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("track_rubrics.id", ondelete="SET NULL")
    )
    resume_rules: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, default=list, nullable=False
    )
    # Deep-dive mode adds data-cleaning/leakage/metrics probes (AI/DS track).
    project_probe_mode: Mapped[str] = mapped_column(String(40), default="general", nullable=False)
    roadmap_role_slug: Mapped[str | None] = mapped_column(String(60))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    is_global: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    recommendation_priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class TrackQuestionSet(Base, TenantMixin, TimestampMixin):
    __tablename__ = "track_question_sets"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # {"technical": ["bank question ids or external keys"], "hr": [...]}
    items: Mapped[dict[str, list[str]]] = mapped_column(JSONType, default=dict, nullable=False)
    source_note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_global: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class TrackRubric(Base, TenantMixin, TimestampMixin):
    """Rubric weight variant. Structure stays identical; only weights vary."""

    __tablename__ = "track_rubrics"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    base_version: Mapped[str] = mapped_column(String(32), default="v2", nullable=False)
    weights: Mapped[dict[str, float]] = mapped_column(JSONType, default=dict, nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_global: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class TrackResumeRule(Base, TenantMixin, TimestampMixin):
    __tablename__ = "track_resume_rules"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    track_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("tracks.id", ondelete="CASCADE"), index=True, nullable=False
    )
    kind: Mapped[str] = mapped_column(String(40), nullable=False)  # require|boost|bridge|flag
    target: Mapped[str] = mapped_column(String(120), nullable=False)
    detail: Mapped[str] = mapped_column(Text, default="", nullable=False)
    weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)


class BridgeResumeDraft(Base, TenantMixin, TimestampMixin):
    """Bridge resume builder output; every claim must be traceable to the source."""

    __tablename__ = "bridge_resume_drafts"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    resume_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    track_slug: Mapped[str] = mapped_column(String(60), nullable=False)
    target_role: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    sections: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    gaps: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    guard_report: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    model: Mapped[str] = mapped_column(String(120), default="mock", nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), default="v2", nullable=False)
