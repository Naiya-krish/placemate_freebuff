"""Slice B5 - the behavioural answer library.

A student writes up their own STAR stories once (one per competency, or more) and reuses
them: before an HR round to rehearse, and after one to fix the answer that scored badly.

Design notes, and why each matters:

* **It is the student's own words about their own life.** Nothing here is generated, and
  nothing here is evidence for the interviewer unless the student explicitly marks a story
  as ``approved``. A draft is private rehearsal material, never resumed into an interview.
* **STAR is checked, not assumed.** ``missing_star`` is computed on save from the same
  deterministic detector the interview uses (``services/competencies.py``), so the library
  and the live round agree about what "a complete story" means. The check is advisory: a
  student may save an incomplete draft, and the UI shows what is missing.
* **Tenant isolated by construction**, like every other student-owned table.
"""

from __future__ import annotations

import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.columns import JSONType
from app.models.mixins import TenantMixin, TimestampMixin

#: The four STAR parts, in order.
STAR_PARTS: tuple[str, ...] = ("situation", "task", "action", "result")


class AnswerStory(TenantMixin, TimestampMixin, Base):
    __tablename__ = "answer_stories"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )

    # One of ``services.competencies.COMPETENCY_KEYS``, validated at the API boundary.
    competency: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(120), default="", nullable=False)

    # The four STAR parts, as the student wrote them. Free text, owned by the student.
    situation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    task: Mapped[str] = mapped_column(Text, default="", nullable=False)
    action: Mapped[str] = mapped_column(Text, default="", nullable=False)
    result: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # Which STAR parts the deterministic detector could NOT find in the combined text, at
    # the last save. Advisory only: it tells the student what to strengthen.
    missing: Mapped[list[str]] = mapped_column(JSONType, default=list, nullable=False)

    # Only an approved story may be offered as rehearsal material in an HR round.
    approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


def star_text(story: AnswerStory) -> str:
    """The four parts joined in STAR order, ready for the deterministic detector.

    Every part is kept, including a near-duplicate. Do not deduplicate here: an Action
    that repeats the Situation is still an Action, and fuzzy matching would hide it.
    """
    return " ".join(
        getattr(story, part).strip() for part in STAR_PARTS if getattr(story, part).strip()
    )
