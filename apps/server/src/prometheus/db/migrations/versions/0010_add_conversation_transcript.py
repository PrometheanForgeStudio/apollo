"""Keep the whole chat apart from the history the model gets, which compaction shortens.

Revision ID: 0010_add_transcript
Revises: 0009_drop_token_changes
Create Date: 2026-12-24
"""

from __future__ import annotations

import sqlalchemy as sa
import sqlmodel
from alembic import op

revision = "0010_add_transcript"
down_revision = "0009_drop_token_changes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    column = sa.Column("transcript", sqlmodel.sql.sqltypes.AutoString(), nullable=True)
    op.add_column("ai_conversations", column)


def downgrade() -> None:
    with op.batch_alter_table("ai_conversations") as table:
        table.drop_column("transcript")
