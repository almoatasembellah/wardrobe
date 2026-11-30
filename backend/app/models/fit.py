"""Brand size charts: the real measurements behind S / M / L, used by Fit ID size advice."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPk, check_in

MEASURE_KEYS = ("chest", "waist", "hip", "shoulder", "length", "inseam", "foot_length")
CHART_BASIS = ("garment", "body")


class SizeChart(UUIDPk, Base):
    __tablename__ = "size_charts"

    brand_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("brands.id", ondelete="CASCADE")
    )
    # NULL = applies to all of the brand's products without a more specific chart.
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("categories.id", ondelete="CASCADE")
    )
    name: Mapped[str | None] = mapped_column(String(120))
    # garment = measured on the piece itself; body = the brand's "fits a body of ..." table.
    basis: Mapped[str] = mapped_column(String(10), server_default="garment")
    # Flat garment widths (half circumference): doubled before comparing with the body.
    half_widths: Mapped[bool] = mapped_column(Boolean, server_default="false")
    # {"S": {"chest": 96, "length": 70}, "M": {...}} in centimetres.
    sizes: Mapped[dict[str, Any]] = mapped_column(JSONB)
    size_order: Mapped[list[str]] = mapped_column(JSONB, server_default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (CheckConstraint(check_in("basis", CHART_BASIS), name="basis"),)
