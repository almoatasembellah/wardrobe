"""users.session_version: bumping it signs a user out everywhere

Revision ID: d4a8e2c6f913
Revises: c7e1a4b9d356
Create Date: 2026-11-29
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d4a8e2c6f913"
down_revision: str | None = "c7e1a4b9d356"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("session_version", sa.Integer(), server_default="0", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("users", "session_version")
