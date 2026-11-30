"""contact requests sent from the public site

Revision ID: e4c9a2f7b610
Revises: b5e1c0d4f7a2
Create Date: 2026-11-18
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "e4c9a2f7b610"
down_revision: str | None = "b5e1c0d4f7a2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "contact_requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("brand_name", sa.String(160), nullable=True),
        sa.Column("topic", sa.String(20), server_default="other", nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("locale", sa.String(5), server_default="ar", nullable=False),
        sa.Column("status", sa.String(10), server_default="new", nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.CheckConstraint(
            "topic IN ('brand_listing', 'correction', 'other')",
            name=op.f("ck_contact_requests_topic"),
        ),
        sa.CheckConstraint(
            "status IN ('new', 'handled', 'spam')", name=op.f("ck_contact_requests_status")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_contact_requests")),
    )
    op.create_index(
        "ix_contact_requests_status_created", "contact_requests", ["status", "created_at"]
    )


def downgrade() -> None:
    op.drop_index("ix_contact_requests_status_created", table_name="contact_requests")
    op.drop_table("contact_requests")
