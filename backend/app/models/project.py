"""Project profiles: structured evidence for the projects a resume claims (slice B2).

`AGENTS.md` section 15 requires that *"students must be able to explain every
important project they present in their resumes"*, across problem, architecture,
stack, database, APIs, security, error handling, deployment, testing, performance,
limitations, trade-offs and future work.

Before this table the interviewer received one flat string containing the first
project's name. A ``ProjectProfile`` is the structured version of that evidence:

* ``claims`` holds one entry per artefact, each carrying **what the resume said**,
  where it came from, and whether the **student has confirmed** it.
* ``confirmed_at`` is set only by the student. The resume alone is never treated as
  proof of ownership (``AGENTS.md`` section 15: *never assume project ownership from
  resume text alone*).

Nothing here is inferred as fact. An artefact with no supporting text stays
``empty``; a claim the extractor was unsure about is marked ``inferred``.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.columns import JSONType
from app.models.mixins import TenantMixin, TimestampMixin

# The artefact list, in the order an interviewer would work through a project.
# Kept here (not in the service) so the API, the UI and the tests share one order.
ARTEFACTS: tuple[str, ...] = (
    "problem",
    "architecture",
    "stack",
    "database",
    "apis",
    "security",
    "error_handling",
    "deployment",
    "testing",
    "performance",
    "limitations",
    "tradeoffs",
    "future_work",
)


class ProjectProfile(TenantMixin, TimestampMixin, Base):
    __tablename__ = "project_profiles"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    resume_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("resumes.id", ondelete="CASCADE"), index=True, nullable=False
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    # Position in the resume, so "every project" can be covered in order and a
    # question never refers to a project that is not on the resume.
    ordinal: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # {"problem": {"text": str, "source": "resume|student|inferred|empty",
    #              "confidence": "high|medium|low"}, ...} keyed by ARTEFACTS.
    claims: Mapped[dict[str, Any]] = mapped_column(JSONType, default=dict, nullable=False)

    # Interviewers probe what a student *claims*, and only after they confirm it.
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # "resume" until the student edits it, then "student".
    source: Mapped[str] = mapped_column(String(20), default="resume", nullable=False)
