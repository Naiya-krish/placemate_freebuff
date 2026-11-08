"""Human mock interviews (Phase 2C/2D): mentors, blind review, peer rounds and
live sessions.

Hard rule (AGENTS.md section 7): human scores live in ``human_scores`` — a
separate table from the AI ``interview_scores`` — and are never merged into
``interviews.overall_score``. Mentors score blind; the AI score is only revealed
after the human submits.
"""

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
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.columns import JSONType
from app.models.mixins import TenantMixin, TimestampMixin


class MentorProfile(Base, TenantMixin, TimestampMixin):
    __tablename__ = "mentor_profiles"
    __table_args__ = (UniqueConstraint("user_id", name="uq_mentor_profile_user"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    kind: Mapped[str] = mapped_column(
        String(20), default="faculty", nullable=False
    )  # faculty|senior|alumnus
    headline: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    languages: Mapped[list[str]] = mapped_column(JSONType, default=lambda: ["en"], nullable=False)
    branches: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    topics: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    weekly_cap: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", nullable=False)
    verification_status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    code_of_conduct_version: Mapped[str | None] = mapped_column(String(20))
    code_of_conduct_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    calibration_passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    availability: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    is_suspended: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rating_avg: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    rating_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)


class ConflictDeclaration(Base, TenantMixin, TimestampMixin):
    __tablename__ = "conflict_declarations"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    mentor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    student_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    branch: Mapped[str | None] = mapped_column(String(60))
    reason: Mapped[str] = mapped_column(String(40), default="close_contact", nullable=False)
    note: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class MentorCalibrationSet(Base, TenantMixin, TimestampMixin):
    __tablename__ = "mentor_calibration_sets"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    rubric_version: Mapped[str] = mapped_column(String(32), default="v2", nullable=False)
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    pass_threshold: Mapped[float] = mapped_column(Float, default=0.6, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class MentorCalibrationResult(Base, TenantMixin, TimestampMixin):
    __tablename__ = "mentor_calibration_results"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    mentor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    calibration_set_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("mentor_calibration_sets.id", ondelete="CASCADE"), nullable=False
    )
    scores: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    agreement: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class ReviewRequest(Base, TenantMixin, TimestampMixin):
    __tablename__ = "review_requests"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # Nullable: a peer round has no AI interview row behind it.
    interview_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    reason: Mapped[str] = mapped_column(String(20), default="requested", nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="queued", nullable=False)
    mentor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    mentor_assigned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    branch: Mapped[str | None] = mapped_column(String(60))
    # Time-limited access link (hashed); expires on submit or at ``expires_at``.
    access_token_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    student_consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    second_mentor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    disagreement_flag: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    student_rating: Mapped[int | None] = mapped_column(Integer)
    student_feedback: Mapped[str] = mapped_column(Text, default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)


class HumanScore(Base, TenantMixin, TimestampMixin):
    """Human rubric scores — never merged with the AI ``interview_scores`` row."""

    __tablename__ = "human_scores"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    # Nullable: peer rounds reference a PeerRound instead of an AI interview.
    interview_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("interviews.id", ondelete="CASCADE"), index=True
    )
    subject_id: Mapped[uuid.UUID | None] = mapped_column(index=True)
    review_request_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("review_requests.id", ondelete="SET NULL"), index=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    rater_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    source: Mapped[str] = mapped_column(String(20), default="mentor", nullable=False)
    blind: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    rubric_version: Mapped[str] = mapped_column(String(32), default="v2", nullable=False)
    criteria: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    overall: Mapped[float | None] = mapped_column(Float)
    comments: Mapped[str] = mapped_column(Text, default="", nullable=False)
    # For peers: practice only, excluded from readiness and analytics.
    counts_toward_readiness: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    double_scored: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    calibration_set: Mapped[str | None] = mapped_column(String(60))


class MentorRating(Base, TenantMixin, TimestampMixin):
    __tablename__ = "mentor_ratings"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    review_request_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("review_requests.id", ondelete="CASCADE"), nullable=False
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    mentor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    usefulness: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comment: Mapped[str] = mapped_column(Text, default="", nullable=False)


# --------------------------------------------------------------------------- #
# Peer rounds (2D)
# --------------------------------------------------------------------------- #
class PeerRound(Base, TenantMixin, TimestampMixin):
    __tablename__ = "peer_rounds"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    host_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    partner_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[str] = mapped_column(String(24), default="invited", nullable=False)
    track_slug: Mapped[str] = mapped_column(String(60), default="swe", nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    interview_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("interviews.id", ondelete="SET NULL")
    )
    # AI-generated question cards from the partner's resume and chosen track.
    cards: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, default=list, nullable=False)
    rubric_sheet: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONType, default=list, nullable=False
    )
    host_feedback: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    partner_feedback: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class MentorSlot(Base, TenantMixin, TimestampMixin):
    __tablename__ = "mentor_slots"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    mentor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    languages: Mapped[list[str]] = mapped_column(JSONType, default=lambda: ["en"], nullable=False)
    branches: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)
    is_open: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class SessionBooking(Base, TenantMixin, TimestampMixin):
    __tablename__ = "session_bookings"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    slot_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("mentor_slots.id", ondelete="CASCADE"), index=True, nullable=False
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    mentor_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    interview_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("interviews.id", ondelete="SET NULL")
    )
    status: Mapped[str] = mapped_column(String(24), default="booked", nullable=False)
    meeting_url: Mapped[str] = mapped_column(String(600), default="", nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Kolkata", nullable=False)
    recording_consent: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reminder_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    backup_mentor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    cancellation_reason: Mapped[str] = mapped_column(Text, default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)


class SessionCredit(Base, TenantMixin, TimestampMixin):
    __tablename__ = "session_credits"
    __table_args__ = (UniqueConstraint("user_id", name="uq_session_credit_user"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    credits: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    strikes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    period: Mapped[str] = mapped_column(String(7), default="", nullable=False)


class ConductReport(Base, TenantMixin, TimestampMixin):
    __tablename__ = "conduct_reports"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    reporter_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    reported_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    session_kind: Mapped[str] = mapped_column(String(24), default="peer", nullable=False)
    session_id: Mapped[uuid.UUID | None] = mapped_column()
    reason: Mapped[str] = mapped_column(String(60), nullable=False)
    detail: Mapped[str] = mapped_column(Text, default="", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="open", nullable=False)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    decision: Mapped[str] = mapped_column(Text, default="", nullable=False)


class BlockedPair(Base, TenantMixin, TimestampMixin):
    __tablename__ = "blocked_pairs"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    blocker_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    blocked_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    reason: Mapped[str] = mapped_column(String(200), default="", nullable=False)
