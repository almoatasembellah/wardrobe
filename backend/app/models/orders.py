"""Orders placed on Wardrobe (checkout) or recorded by staff, forwarded to the brand."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, UUIDPk, check_in

ORDER_STATUSES = (
    "pending_payment",  # card checkout started, not paid yet
    "placed",  # paid, or cash on delivery: ready to go to the brand
    "forwarded",  # sent to the brand
    "confirmed",  # the brand accepted it
    "shipped",
    "delivered",
    "cancelled",
    "refunded",
    "payment_failed",
)
PAYMENT_STATUSES = ("unpaid", "paid", "failed", "refunded")
PAYMENT_METHODS = ("card", "cod", "manual", "paid_elsewhere")
ORDER_SOURCES = ("website", "manual")


class OrderGroup(UUIDPk, Base):
    """One checkout covering several brands ("One Order"): one payment, and one brand order
    per brand underneath. Each brand order ships separately."""

    __tablename__ = "order_groups"

    seq: Mapped[int] = mapped_column(Integer, Identity(start=5001), unique=True)
    access_token: Mapped[str] = mapped_column(String(64))
    payment_method: Mapped[str] = mapped_column(String(20))
    payment_status: Mapped[str] = mapped_column(String(10), server_default="unpaid")
    payment_reference: Mapped[str | None] = mapped_column(String(100))
    payment_intent_id: Mapped[str | None] = mapped_column(String(100))
    payment_provider: Mapped[str | None] = mapped_column(String(20))
    customer_name: Mapped[str] = mapped_column(String(120))
    customer_phone: Mapped[str] = mapped_column(String(30))
    customer_email: Mapped[str | None] = mapped_column(String(254))
    city: Mapped[str] = mapped_column(String(80))
    address: Mapped[str] = mapped_column(Text)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    shipping_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), server_default="EGP")
    locale: Mapped[str] = mapped_column(String(5), server_default="ar")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    orders: Mapped[list["Order"]] = relationship(back_populates="group", order_by="Order.seq")

    @property
    def number(self) -> str:
        return f"DLG-{self.seq}"

    @property
    def items(self) -> list["OrderItem"]:
        """All items across the brand orders (Paymob reads it like a single order)."""
        return [i for o in self.orders for i in o.items]

    __table_args__ = (
        CheckConstraint(check_in("payment_status", PAYMENT_STATUSES), name="payment_status"),
        CheckConstraint(check_in("payment_method", PAYMENT_METHODS), name="payment_method"),
    )


class Order(UUIDPk, Base):
    __tablename__ = "orders"

    seq: Mapped[int] = mapped_column(Integer, Identity(start=1001), unique=True)
    access_token: Mapped[str] = mapped_column(String(64))  # lets the buyer see their order
    source: Mapped[str] = mapped_column(String(10), server_default="website")
    status: Mapped[str] = mapped_column(String(20), server_default="pending_payment")
    payment_method: Mapped[str] = mapped_column(String(20))
    payment_status: Mapped[str] = mapped_column(String(10), server_default="unpaid")
    payment_provider: Mapped[str | None] = mapped_column(String(20))
    payment_reference: Mapped[str | None] = mapped_column(String(100))  # provider transaction id
    payment_intent_id: Mapped[str | None] = mapped_column(String(100))
    brand_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("brands.id"))
    customer_name: Mapped[str] = mapped_column(String(120))
    customer_phone: Mapped[str] = mapped_column(String(30))
    customer_email: Mapped[str | None] = mapped_column(String(254))
    city: Mapped[str] = mapped_column(String(80))
    address: Mapped[str] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    shipping_fee: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(String(3), server_default="EGP")
    locale: Mapped[str] = mapped_column(String(5), server_default="ar")
    forwarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    forward_log: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL")
    )
    group_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("order_groups.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    items: Mapped[list["OrderItem"]] = relationship(
        back_populates="order", cascade="all, delete-orphan", order_by="OrderItem.created_at"
    )
    group: Mapped["OrderGroup | None"] = relationship(back_populates="orders")

    @property
    def number(self) -> str:
        return f"DLB-{self.seq}"

    __table_args__ = (
        CheckConstraint(check_in("status", ORDER_STATUSES), name="status"),
        CheckConstraint(check_in("payment_status", PAYMENT_STATUSES), name="payment_status"),
        CheckConstraint(check_in("payment_method", PAYMENT_METHODS), name="payment_method"),
        CheckConstraint(check_in("source", ORDER_SOURCES), name="source"),
        Index("ix_orders_status_created", "status", "created_at"),
        Index("ix_orders_brand", "brand_id"),
    )


class OrderItem(UUIDPk, Base):
    __tablename__ = "order_items"

    order_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("orders.id", ondelete="CASCADE")
    )
    product_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="SET NULL")
    )
    variant_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("product_variants.id", ondelete="SET NULL")
    )
    product_name: Mapped[str] = mapped_column(String(300))  # snapshot at order time
    size: Mapped[str | None] = mapped_column(String(40))
    color: Mapped[str | None] = mapped_column(String(60))
    store_url: Mapped[str | None] = mapped_column(Text)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    quantity: Mapped[int] = mapped_column(Integer)
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    order: Mapped[Order] = relationship(back_populates="items")

    __table_args__ = (CheckConstraint("quantity > 0", name="quantity_positive"),)
