"""Add appearance column to users table.

Revision ID: 0002_add_user_appearance
Revises: 0001_initial
Create Date: 2026-12-22
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision = "0002_add_user_appearance"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("appearance", sa.String(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("users", "appearance")
