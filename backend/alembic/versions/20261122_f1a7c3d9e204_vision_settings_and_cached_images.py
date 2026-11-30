"""photo-search settings table and the indexer's kept image copies

Revision ID: f1a7c3d9e204
Revises: e4c9a2f7b610
Create Date: 2026-11-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "f1a7c3d9e204"
down_revision: str | None = "e4c9a2f7b610"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "app_settings",
        sa.Column("key", sa.String(80), nullable=False),
        sa.Column("value", postgresql.JSONB(), nullable=True),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("key", name=op.f("pk_app_settings")),
    )
    op.add_column("product_images", sa.Column("cached_path", sa.String(200), nullable=True))


def downgrade() -> None:
    op.drop_column("product_images", "cached_path")
    op.drop_table("app_settings")
