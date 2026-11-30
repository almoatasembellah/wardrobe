"""keep hand-edited sizes out of store syncs

Revision ID: b3f9c1d7e842
Revises: a8d2e6f1c935
Create Date: 2026-11-22
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b3f9c1d7e842"
down_revision: str | None = "a8d2e6f1c935"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "product_variants",
        sa.Column("manual_override", sa.Boolean(), server_default="false", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("product_variants", "manual_override")
