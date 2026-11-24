"""adaptive follow-up engine columns (slice B3 - schema only, not yet used)

Additive only, every NOT NULL column carries a ``server_default`` so the migration
applies to a populated database as well as an empty one.

* ``interviews.followup_depth`` - consecutive follow-ups survived in the current
  thread. Resets when the candidate answers strongly or the thread ends.
* ``interviews.followup_plan`` - the engine's persisted view of the current thread
  (dimension, depth, count). ``{}`` whenever the adaptive engine is off, which
  keeps the legacy single follow-up behaviour unchanged.
* ``interview_turns.assessment`` - how the answer was classified
  (``strong|partial|weak|off_topic``) plus the signal that triggered the decision.
* ``interview_turns.dimension`` - the dimension being assessed on that turn, so the
  feedback screen can explain *what* was probed without re-deriving it.

No existing column is modified and no row is rewritten: the defaults are the
previous behaviour.

Why this revision id says "adaptive follow-up" while slice B2 ships the
``project_profiles`` table: during B2 an in-progress draft briefly held this
revision id with the ``project_profiles`` body instead. The id itself was never
applied to an Alembic-stamped database (the dev database is stamped
``616424cdc5cd``; the databases that carry B1 columns have no ``alembic_version``
row at all) and nothing depends on it, but the draft's rationale ("repurposed in
place") no longer holds now that B2 ships as its own revision. This file is
restored to its original content so the revision id always means what it says;
B2 ships as :mod:`e4a9c1f7d2b8` on top of it. See ``docs/adr/018-b2-migration-reconciliation.md``.

Revision ID: c2d5f8b13e46
Revises: b1c4e7a90d21
Create Date: 2026-11-18 12:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c2d5f8b13e46"
down_revision: str | None = "b1c4e7a90d21"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSON = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _empty_json() -> sa.TextClause:
    if op.get_bind().dialect.name == "postgresql":
        return sa.text("'{}'::jsonb")
    return sa.text("'{}'")


def upgrade() -> None:
    empty = _empty_json()

    with op.batch_alter_table("interviews", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("followup_depth", sa.Integer(), nullable=False, server_default=sa.text("0"))
        )
        batch_op.add_column(sa.Column("followup_plan", JSON, nullable=False, server_default=empty))

    with op.batch_alter_table("interview_turns", schema=None) as batch_op:
        batch_op.add_column(sa.Column("assessment", JSON, nullable=False, server_default=empty))
        batch_op.add_column(sa.Column("dimension", sa.String(length=40), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("interview_turns", schema=None) as batch_op:
        batch_op.drop_column("dimension")
        batch_op.drop_column("assessment")

    with op.batch_alter_table("interviews", schema=None) as batch_op:
        batch_op.drop_column("followup_plan")
        batch_op.drop_column("followup_depth")
