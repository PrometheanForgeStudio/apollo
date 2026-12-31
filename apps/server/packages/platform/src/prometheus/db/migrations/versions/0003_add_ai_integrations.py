"""Add ai_integrations table.

Revision ID: 0003_add_ai_integrations
Revises: 0002_add_user_appearance
Create Date: 2026-12-22
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "0003_add_ai_integrations"
down_revision = "0002_add_user_appearance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_integrations",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=64), nullable=False),
        sa.Column("transport", sa.String(), nullable=False),
        sa.Column("token_env", sa.String(), nullable=True),
        sa.Column("token_header", sa.String(), nullable=True),
        sa.Column("secrets", sa.String(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
        ),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("ai_integrations")
