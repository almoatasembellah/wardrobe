# ruff: noqa: E501
"""orders placed on Dolaba, and how each brand receives them

Revision ID: a8d2e6f1c935
Revises: f1a7c3d9e204
Create Date: 2026-11-22
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "a8d2e6f1c935"
down_revision: str | None = "f1a7c3d9e204"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)


def _in(col: str, values: tuple[str, ...]) -> str:
    return f"{col} IN ({', '.join(repr(v) for v in values)})"


def upgrade() -> None:
    op.add_column(
        "brands", sa.Column("accepts_orders", sa.Boolean(), server_default="false", nullable=False)
    )
    op.add_column("brands", sa.Column("order_email", sa.String(254), nullable=True))
    op.add_column("brands", sa.Column("order_webhook_url", sa.Text(), nullable=True))
    op.add_column("brands", sa.Column("order_webhook_secret", sa.String(64), nullable=True))
    op.add_column("brands", sa.Column("order_whatsapp", sa.String(30), nullable=True))

    op.create_table(
        "orders",
        sa.Column("id", UUID, nullable=False),
        sa.Column("seq", sa.Integer(), sa.Identity(start=1001), nullable=False),
        sa.Column("access_token", sa.String(64), nullable=False),
        sa.Column("source", sa.String(10), server_default="website", nullable=False),
        sa.Column("status", sa.String(20), server_default="pending_payment", nullable=False),
        sa.Column("payment_method", sa.String(20), nullable=False),
        sa.Column("payment_status", sa.String(10), server_default="unpaid", nullable=False),
        sa.Column("payment_provider", sa.String(20), nullable=True),
        sa.Column("payment_reference", sa.String(100), nullable=True),
        sa.Column("payment_intent_id", sa.String(100), nullable=True),
        sa.Column(
            "brand_id",
            UUID,
            sa.ForeignKey("brands.id", name=op.f("fk_orders_brand_id_brands")),
            nullable=False,
        ),
        sa.Column("customer_name", sa.String(120), nullable=False),
        sa.Column("customer_phone", sa.String(30), nullable=False),
        sa.Column("customer_email", sa.String(254), nullable=True),
        sa.Column("city", sa.String(80), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("subtotal", sa.Numeric(12, 2), nullable=False),
        sa.Column("shipping_fee", sa.Numeric(12, 2), server_default="0", nullable=False),
        sa.Column("total", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(3), server_default="EGP", nullable=False),
        sa.Column("locale", sa.String(5), server_default="ar", nullable=False),
        sa.Column("forwarded_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("forward_log", sa.Text(), nullable=True),
        sa.Column(
            "created_by",
            UUID,
            sa.ForeignKey("users.id", ondelete="SET NULL", name=op.f("fk_orders_created_by_users")),
            nullable=True,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_orders")),
        sa.UniqueConstraint("seq", name=op.f("uq_orders_seq")),
        sa.CheckConstraint(
            _in(
                "status",
                (
                    "pending_payment",
                    "placed",
                    "forwarded",
                    "confirmed",
                    "shipped",
                    "delivered",
                    "cancelled",
                    "refunded",
                    "payment_failed",
                ),
            ),
            name=op.f("ck_orders_status"),
        ),
        sa.CheckConstraint(
            _in("payment_status", ("unpaid", "paid", "failed", "refunded")),
            name=op.f("ck_orders_payment_status"),
        ),
        sa.CheckConstraint(
            _in("payment_method", ("card", "cod", "manual", "paid_elsewhere")),
            name=op.f("ck_orders_payment_method"),
        ),
        sa.CheckConstraint(_in("source", ("website", "manual")), name=op.f("ck_orders_source")),
    )
    op.create_index("ix_orders_status_created", "orders", ["status", "created_at"])
    op.create_index("ix_orders_brand", "orders", ["brand_id"])

    op.create_table(
        "order_items",
        sa.Column("id", UUID, nullable=False),
        sa.Column(
            "order_id",
            UUID,
            sa.ForeignKey(
                "orders.id", ondelete="CASCADE", name=op.f("fk_order_items_order_id_orders")
            ),
            nullable=False,
        ),
        sa.Column(
            "product_id",
            UUID,
            sa.ForeignKey(
                "products.id", ondelete="SET NULL", name=op.f("fk_order_items_product_id_products")
            ),
            nullable=True,
        ),
        sa.Column(
            "variant_id",
            UUID,
            sa.ForeignKey(
                "product_variants.id",
                ondelete="SET NULL",
                name=op.f("fk_order_items_variant_id_product_variants"),
            ),
            nullable=True,
        ),
        sa.Column("product_name", sa.String(300), nullable=False),
        sa.Column("size", sa.String(40), nullable=True),
        sa.Column("color", sa.String(60), nullable=True),
        sa.Column("store_url", sa.Text(), nullable=True),
        sa.Column("unit_price", sa.Numeric(12, 2), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("line_total", sa.Numeric(12, 2), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_order_items")),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_order_items_quantity_positive")),
    )


def downgrade() -> None:
    op.drop_table("order_items")
    op.drop_index("ix_orders_brand", table_name="orders")
    op.drop_index("ix_orders_status_created", table_name="orders")
    op.drop_table("orders")
    for col in (
        "order_whatsapp",
        "order_webhook_secret",
        "order_webhook_url",
        "order_email",
        "accepts_orders",
    ):
        op.drop_column("brands", col)
