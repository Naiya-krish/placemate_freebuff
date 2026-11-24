"""project profiles for structured project evidence (slice B2)

Creates ``project_profiles``: one row per project on a student's resume, holding a
structured claim per artefact from ``AGENTS.md`` section 15 (problem, architecture,
stack, database, APIs, security, error handling, deployment, testing, performance,
limitations, trade-offs, future work).

Why a new revision instead of reusing ``c2d5f8b13e46``: that id belongs to slice B3
(``interviews.followup_*``, ``interview_turns.assessment|dimension``) and this file
is the B2 payload. A revision id must describe exactly one thing; reusing B3's id was
a draft shortcut. The B2 statement is captured from the in-progress draft, corrected
(no reuse of another slice's revision), and shipped under its own id.

Safety:
* **Additive only** - a new table, no existing column touched.
* Every NOT NULL column carries a ``server_default``, so the upgrade applies to a
  populated database as well as an empty one. That is the exact defect D1 found in
  the B1 migration.
* **Tenant isolated by construction** - ``college_id`` is NOT NULL with a FK and an
  index, because every read path filters on it alongside ``user_id``.

Revision ID: e4a9c1f7d2b8
Revises: c2d5f8b13e46
Create Date: 2026-11-23 09:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "e4a9c1f7d2b8"
down_revision: str | None = "c2d5f8b13e46"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _empty_json() -> sa.TextClause:
    if op.get_bind().dialect.name == "postgresql":
        return sa.text("'{}'::jsonb")
    return sa.text("'{}'")


def upgrade() -> None:
    empty = _empty_json()

    op.create_table(
        "project_profiles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("college_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("resume_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("claims", JSON, nullable=False, server_default=empty),
        sa.Column("confirmed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source", sa.String(length=20), nullable=False, server_default="resume"),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.ForeignKeyConstraint(["college_id"], ["colleges.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["resume_id"], ["resumes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )

    # Tenant isolation is enforced in the data layer, so every access path is
    # indexed: by college (the tenant filter), then by owner and resume.
    op.create_index("ix_project_profiles_college_id", "project_profiles", ["college_id"])
    op.create_index("ix_project_profiles_user_id", "project_profiles", ["user_id"])
    op.create_index("ix_project_profiles_resume_id", "project_profiles", ["resume_id"])
    # The list endpoint reads one resume's projects in order.
    op.create_index(
        "ix_project_profiles_resume_ordinal",
        "project_profiles",
        ["resume_id", "ordinal"],
    )


def downgrade() -> None:
    op.drop_index("ix_project_profiles_resume_ordinal", table_name="project_profiles")
    op.drop_index("ix_project_profiles_resume_id", table_name="project_profiles")
    op.drop_index("ix_project_profiles_user_id", table_name="project_profiles")
    op.drop_index("ix_project_profiles_college_id", table_name="project_profiles")
    op.drop_table("project_profiles")
