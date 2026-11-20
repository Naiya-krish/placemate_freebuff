"""interview plan and question dimension (slice B1)

Additive only:

* ``interviews.plan`` - the declared interview plan (sections, dimension, depth,
  question slots, probe budget). ``{}`` when ``INTERVIEW_PLAN_ENABLED`` is off, in
  which case question selection is unchanged.
* ``questions.dimension`` - the technical dimension a bank row assesses, so a plan
  section can require one. Existing rows keep their behaviour through the
  ``"general"`` default; a deterministic backfill maps the legacy ``topic`` string
  for rows that obviously belong to a technical dimension.

Revision ID: b1c4e7a90d21
Revises: 616424cdc5cd
Create Date: 2026-11-18 10:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "b1c4e7a90d21"
down_revision: str | None = "616424cdc5cd"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")

# Legacy ``questions.topic`` values that unambiguously belong to a technical
# dimension. Everything else stays ``general`` so old behaviour is preserved.
TOPIC_DIMENSIONS: dict[str, str] = {
    "system_design": "system_design",
    "data_modeling": "database_design",
    "api_design": "api_design",
    "security": "security",
    "debugging": "debugging",
    "performance": "performance",
    "scalability": "scalability",
}
QUESTIONS = sa.table(
    "questions",
    sa.column("topic", sa.String(length=40)),
    sa.column("dimension", sa.String(length=40)),
)


def upgrade() -> None:
    # ``server_default`` is required: these tables already hold rows on an
    # existing deployment, and a NOT NULL column without a default cannot be
    # added to a populated table. The defaults also mean an old process writing
    # to the table keeps working after the migration.
    plan_default = sa.text("'{}'")
    if op.get_bind().dialect.name == "postgresql":
        plan_default = sa.text("'{}'::jsonb")

    with op.batch_alter_table("interviews", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("plan", JSON, nullable=False, server_default=plan_default)
        )

    with op.batch_alter_table("questions", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "dimension",
                sa.String(length=40),
                nullable=False,
                server_default="general",
            )
        )
        batch_op.create_index(batch_op.f("ix_questions_dimension"), ["dimension"], unique=False)

    for topic, dimension in TOPIC_DIMENSIONS.items():
        op.execute(
            QUESTIONS.update()
            .where(QUESTIONS.c.topic == topic)
            .values(dimension=dimension)
        )


def downgrade() -> None:
    with op.batch_alter_table("questions", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_questions_dimension"))
        batch_op.drop_column("dimension")

    with op.batch_alter_table("interviews", schema=None) as batch_op:
        batch_op.drop_column("plan")
