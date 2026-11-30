"""source image basis and job stats

Revision ID: aee7e46c98c6
Revises: d7f2b8a41c03
Create Date: 2026-11-17 19:01:05.792018
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "aee7e46c98c6"
down_revision: str | None = "d7f2b8a41c03"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

IMAGE_USAGE = "'unknown', 'link_only', 'brand_feed', 'brand_granted', 'denied'"


def upgrade() -> None:
    op.add_column(
        "brand_sources",
        sa.Column(
            "image_usage_basis", sa.String(length=20), server_default="link_only", nullable=False
        ),
    )
    op.create_check_constraint(
        op.f("ck_brand_sources_image_usage_basis"),
        "brand_sources",
        f"image_usage_basis IN ({IMAGE_USAGE})",
    )
    op.add_column(
        "crawl_jobs", sa.Column("options", postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    )
    op.add_column(
        "crawl_jobs", sa.Column("stats", postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("crawl_jobs", "stats")
    op.drop_column("crawl_jobs", "options")
    op.drop_constraint(op.f("ck_brand_sources_image_usage_basis"), "brand_sources", type_="check")
    op.drop_column("brand_sources", "image_usage_basis")
