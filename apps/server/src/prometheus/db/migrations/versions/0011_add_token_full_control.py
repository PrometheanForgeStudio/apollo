"""Let an MCP token have full control: everything the web app can do.

Revision ID: 0011_add_token_full_control
Revises: 0010_add_transcript
Create Date: 2026-12-25
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0011_add_token_full_control"
down_revision = "0010_add_transcript"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Tokens made before this stay read-only.
    column = sa.Column("full_control", sa.Boolean(), nullable=False, server_default=sa.false())
    op.add_column("api_tokens", column)


def downgrade() -> None:
    with op.batch_alter_table("api_tokens") as table:
        table.drop_column("full_control")
