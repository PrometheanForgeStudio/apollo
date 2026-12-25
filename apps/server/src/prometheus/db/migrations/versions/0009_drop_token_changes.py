"""MCP tokens only read: drop the flag that let them change things.

Revision ID: 0009_drop_token_changes
Revises: 0008_add_triggers
Create Date: 2026-12-24
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0009_drop_token_changes"
down_revision = "0008_add_triggers"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("api_tokens") as table:
        table.drop_column("allow_changes")


def downgrade() -> None:
    column = sa.Column("allow_changes", sa.Boolean(), nullable=False, server_default=sa.false())
    op.add_column("api_tokens", column)
