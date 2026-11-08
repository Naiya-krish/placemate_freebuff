from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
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
from app.models.enums import Role


class College(Base):
    __tablename__ = "colleges"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    city: Mapped[str | None] = mapped_column(String(120))
    placement_date: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class User(Base):
    __tablename__ = "users"
    __table_args__ = (UniqueConstraint("college_id", "email", name="uq_user_college_email"),)

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    college_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("colleges.id", ondelete="CASCADE"), index=True, nullable=False
    )
    email: Mapped[str] = mapped_column(String(320), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    hashed_password: Mapped[str | None] = mapped_column(String(255))
    google_sub: Mapped[str | None] = mapped_column(String(120), unique=True)
    role: Mapped[str] = mapped_column(String(20), default=Role.STUDENT.value, nullable=False)
    branch: Mapped[str | None] = mapped_column(String(60))
    target_role: Mapped[str | None] = mapped_column(String(80))
    avatar_url: Mapped[str | None] = mapped_column(String(500))
    xp: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    streak_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_active_date: Mapped[date | None] = mapped_column(Date)
    consent_share_analytics: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    consent_policy_version: Mapped[str | None] = mapped_column(String(20))
    onboarding_complete: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # --- Phase 2 (all additive and defaulted) ---
    # Locale: 'en' | 'hi' | 'bn'. Interview language may differ from UI language.
    locale: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    interview_language: Mapped[str] = mapped_column(String(8), default="en", nullable=False)
    track_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("tracks.id", ondelete="SET NULL"))
    branch_track: Mapped[str | None] = mapped_column(String(40))
    school_grade: Mapped[str | None] = mapped_column(String(40))
    year_of_study: Mapped[int | None] = mapped_column(Integer)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    guardian_consent_recorded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    age_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    # Accommodation: comma-separated signal names to suppress (accessibility).
    integrity_accommodations: Mapped[str] = mapped_column(Text, default="", nullable=False)
    mfa_secret: Mapped[str | None] = mapped_column(String(64))
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_mentor_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    study_arm: Mapped[str] = mapped_column(String(20), default="control", nullable=False)
    notification_prefs: Mapped[dict[str, bool]] = mapped_column(
        JSONType, default=dict, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    @property
    def is_student(self) -> bool:
        return self.role == Role.STUDENT.value

    @property
    def is_staff(self) -> bool:
        return self.role in {Role.OFFICER.value, Role.ADMIN.value}
