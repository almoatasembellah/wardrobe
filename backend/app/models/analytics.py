import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPk


class OutboundClick(UUIDPk, Base):
    """A redirect to a retailer. Records intent only — never a purchase (spec §3.8)."""

    __tablename__ = "outbound_clicks"

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE")
    )
    brand_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("brands.id", ondelete="CASCADE")
    )
    product_source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("product_sources.id", ondelete="SET NULL")
    )
    anonymous_session_id: Mapped[str | None] = mapped_column(String(64))
    source_page: Mapped[str | None] = mapped_column(String(200))  # Wardrobe page that linked out
    referrer_page: Mapped[str | None] = mapped_column(Text)  # HTTP referrer
    destination_url: Mapped[str] = mapped_column(Text)
    campaign: Mapped[dict | None] = mapped_column(JSONB)  # utm_* parameters
    clicked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("ix_outbound_clicks_product_clicked", "product_id", "clicked_at"),
        Index("ix_outbound_clicks_brand_clicked", "brand_id", "clicked_at"),
    )
