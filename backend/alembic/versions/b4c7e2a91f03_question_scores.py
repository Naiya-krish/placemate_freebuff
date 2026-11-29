"""B4: interview_question_scores - per-question coaching grades

Additive only: one new table, no existing column touched.

Every NOT NULL column carries a ``server_default``, so the upgrade applies to a
populated database as well as an empty one (the D1 defect found in the B1
migration was exactly a NOT NULL column without one).

Tenant isolated by construction: ``college_id`` is NOT NULL with a FK and an
index, because every read path filters on it alongside the interview.

``answer_turn_id`` is UNIQUE, which makes "one evaluation per answer" a database
guarantee rather than a convention, and lets a retry be idempotent.

Revision ID: b4c7e2a91f03
Revises: e4a9c1f7d2b8
Create Date: 2026-11-28 09:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "b4c7e2a91f03"
down_revision: str | None = "e4a9c1f7d2b8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _empty(shape: str) -> sa.TextClause:
    if op.get_bind().dialect.name == "postgresql":
        return sa.text(f"'{shape}'::jsonb")
    return sa.text(f"'{shape}'")


def upgrade() -> None:
    op.create_table(
        "interview_question_scores",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("college_id", sa.Uuid(), nullable=False),
        sa.Column("interview_id", sa.Uuid(), nullable=False),
        sa.Column("answer_turn_id", sa.Uuid(), nullable=False),
        sa.Column("question_turn_id", sa.Uuid(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("round", sa.String(16), nullable=False, server_default=sa.text("''")),
        sa.Column("dimension", sa.String(40), nullable=False, server_default=sa.text("''")),
        sa.Column("question", sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column(
            "criteria", JSON, nullable=False, server_default=_empty("[]")
        ),
        sa.Column("score", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("quotes", JSON, nullable=False, server_default=_empty("[]")),
        sa.Column("missed", JSON, nullable=False, server_default=_empty("[]")),
        sa.Column("model_answer", sa.Text(), nullable=False, server_default=sa.text("''")),
        sa.Column(
            "model_answer_source",
            sa.String(10),
            nullable=False,
            server_default=sa.text("'guidance'"),
        ),
        sa.Column("prompt_version", sa.String(32), nullable=False, server_default=sa.text("''")),
        sa.Column("model", sa.String(120), nullable=False, server_default=sa.text("''")),
        sa.Column(
            "status", sa.String(24), nullable=False, server_default=sa.text("'evaluated'")
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(["college_id"], ["colleges.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["interview_id"], ["interviews.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["answer_turn_id"], ["interview_turns.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["question_turn_id"], ["interview_turns.id"], ondelete="SET NULL"),
        sa.UniqueConstraint("answer_turn_id", name="uq_iqs_answer_turn"),
    )
    op.create_index("ix_iqs_college_id", "interview_question_scores", ["college_id"])
    op.create_index("ix_iqs_interview_id", "interview_question_scores", ["interview_id"])
    op.create_index("ix_iqs_question_turn_id", "interview_question_scores", ["question_turn_id"])


def downgrade() -> None:
    op.drop_index("ix_iqs_question_turn_id", table_name="interview_question_scores")
    op.drop_index("ix_iqs_interview_id", table_name="interview_question_scores")
    op.drop_index("ix_iqs_college_id", table_name="interview_question_scores")
    op.drop_table("interview_question_scores")
