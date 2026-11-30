"""B5: answer_stories - the student's own behavioural (STAR) answer library

Additive only: one new table, no existing column touched. Every NOT NULL column carries a
``server_default`` so the upgrade applies to a populated database as well as an empty one.

Tenant isolated by construction: ``college_id`` is NOT NULL with a FK and an index, because
every read path filters on it alongside ``user_id``.

Revision ID: b5d81f3c2a44
Revises: b4c7e2a91f03
Create Date: 2026-11-29 10:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "b5d81f3c2a44"
down_revision: str | None = "b4c7e2a91f03"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _empty_list() -> sa.TextClause:
    if op.get_bind().dialect.name == "postgresql":
        return sa.text("'[]'::jsonb")
    return sa.text("'[]'")


def upgrade() -> None:
    op.create_table(
        "answer_stories",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("college_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("competency", sa.String(40), nullable=False),
        sa.Column("title", sa.String(120), nullable=False, server_default=sa.text("''")),
        sa.Column("situation", sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column("task", sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column("action", sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column("result", sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column("missing", JSON, nullable=False, server_default=_empty_list()),
        sa.Column("approved", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(["college_id"], ["colleges.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
    )
    op.create_index("ix_answer_stories_college_id", "answer_stories", ["college_id"])
    op.create_index("ix_answer_stories_user_id", "answer_stories", ["user_id"])
    op.create_index("ix_answer_stories_competency", "answer_stories", ["competency"])


def downgrade() -> None:
    op.drop_index("ix_answer_stories_competency", table_name="answer_stories")
    op.drop_index("ix_answer_stories_user_id", table_name="answer_stories")
    op.drop_index("ix_answer_stories_college_id", table_name="answer_stories")
    op.drop_table("answer_stories")
