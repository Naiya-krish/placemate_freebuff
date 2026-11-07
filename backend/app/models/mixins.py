"""Reusable column sets shared by Phase 1 and Phase 2 tables."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from app.db.columns import JSONType


class TenantMixin:
    """Adds ``college_id`` with an index and cascade delete.

    Every Phase 2 table that belongs to one college uses this mixin so
    ``TenantRepository`` (and its ``hasattr(model, "college_id")`` guard) accept it.
    """

    @declared_attr
    def college_id(cls) -> Mapped[uuid.UUID]:  # noqa: N805
        return mapped_column(
            ForeignKey("colleges.id", ondelete="CASCADE"), index=True, nullable=False
        )


class TimestampMixin:
    @declared_attr
    def created_at(cls) -> Mapped[datetime]:  # noqa: N805
        return mapped_column(
            DateTime(timezone=True), server_default=func.now(), nullable=False
        )

    @declared_attr
    def updated_at(cls) -> Mapped[datetime]:  # noqa: N805
        return mapped_column(
            DateTime(timezone=True),
            server_default=func.now(),
            onupdate=func.now(),
            nullable=False,
        )


class SoftDeleteMixin:
    @declared_attr
    def deleted_at(cls) -> Mapped[datetime | None]:  # noqa: N805
        return mapped_column(DateTime(timezone=True))


class AuditMixin:
    """Who touched the row, for content that humans review."""

    @declared_attr
    def created_by(cls) -> Mapped[uuid.UUID | None]:  # noqa: N805
        return mapped_column(ForeignKey("users.id", ondelete="SET NULL"))

    @declared_attr
    def updated_by(cls) -> Mapped[uuid.UUID | None]:  # noqa: N805
        return mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
