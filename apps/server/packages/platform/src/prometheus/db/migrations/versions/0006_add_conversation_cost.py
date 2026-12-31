"""Track what each conversation has cost.

Revision ID: 0006_add_conversation_cost
Revises: 0005_add_ai_notes
Create Date: 2026-12-24
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0006_add_conversation_cost"
down_revision = "0005_add_ai_notes"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ai_conversations",
        sa.Column("cost_usd", sa.Float(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_column("ai_conversations", "cost_usd")
