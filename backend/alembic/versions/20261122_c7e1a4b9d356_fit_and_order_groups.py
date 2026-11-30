# ruff: noqa: E501
"""size charts (Fit ID) and multi-brand order groups (One Order)

Revision ID: c7e1a4b9d356
Revises: b3f9c1d7e842
Create Date: 2026-11-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "c7e1a4b9d356"
down_revision: str | None = "b3f9c1d7e842"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)


def upgrade() -> None:
    op.create_table(
        "size_charts",
        sa.Column("id", UUID, nullable=False),
        sa.Column(
            "brand_id",
            UUID,
            sa.ForeignKey(
                "brands.id", ondelete="CASCADE", name=op.f("fk_size_charts_brand_id_brands")
            ),
            nullable=False,
        ),
        sa.Column(
            "category_id",
            UUID,
            sa.ForeignKey(
                "categories.id",
                ondelete="CASCADE",
                name=op.f("fk_size_charts_category_id_categories"),
            ),
            nullable=True,
        ),
        sa.Column("name", sa.String(120), nullable=True),
        sa.Column("basis", sa.String(10), server_default="garment", nullable=False),
        sa.Column("half_widths", sa.Boolean(), server_default="false", nullable=False),
        sa.Column("sizes", postgresql.JSONB(), nullable=False),
        sa.Column("size_order", postgresql.JSONB(), server_default="[]", nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_size_charts")),
        sa.CheckConstraint("basis IN ('garment', 'body')", name=op.f("ck_size_charts_basis")),
    )
    op.create_index("ix_size_charts_brand", "size_charts", ["brand_id"])

    op.create_table(
        "order_groups",
        sa.Column("id", UUID, nullable=False),
        sa.Column("seq", sa.Integer(), sa.Identity(start=5001), nullable=False),
        sa.Column("access_token", sa.String(64), nullable=False),
        sa.Column("payment_method", sa.String(20), nullable=False),
        sa.Column("payment_status", sa.String(10), server_default="unpaid", nullable=False),
        sa.Column("payment_reference", sa.String(100), nullable=True),
        sa.Column("payment_intent_id", sa.String(100), nullable=True),
        sa.Column("payment_provider", sa.String(20), nullable=True),
        sa.Column("customer_name", sa.String(120), nullable=False),
        sa.Column("customer_phone", sa.String(30), nullable=False),
        sa.Column("customer_email", sa.String(254), nullable=True),
        sa.Column("city", sa.String(80), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("subtotal", sa.Numeric(12, 2), nullable=False),
        sa.Column("shipping_fee", sa.Numeric(12, 2), nullable=False),
        sa.Column("total", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(3), server_default="EGP", nullable=False),
        sa.Column("locale", sa.String(5), server_default="ar", nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_order_groups")),
        sa.UniqueConstraint("seq", name=op.f("uq_order_groups_seq")),
        sa.CheckConstraint(
            "payment_status IN ('unpaid', 'paid', 'failed', 'refunded')",
            name=op.f("ck_order_groups_payment_status"),
        ),
        sa.CheckConstraint(
            "payment_method IN ('card', 'cod', 'manual', 'paid_elsewhere')",
            name=op.f("ck_order_groups_payment_method"),
        ),
    )
    op.add_column(
        "orders",
        sa.Column(
            "group_id",
            UUID,
            sa.ForeignKey(
                "order_groups.id", ondelete="SET NULL", name=op.f("fk_orders_group_id_order_groups")
            ),
            nullable=True,
        ),
    )
    op.create_index("ix_orders_group", "orders", ["group_id"])


def downgrade() -> None:
    op.drop_index("ix_orders_group", table_name="orders")
    op.drop_column("orders", "group_id")
    op.drop_table("order_groups")
    op.drop_index("ix_size_charts_brand", table_name="size_charts")
    op.drop_table("size_charts")
