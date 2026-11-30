import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPk, check_in
from app.models.enums import DQ_ISSUE_TYPES, DQ_SEVERITIES, DQ_STATUSES


class DataQualityReview(UUIDPk, Base):
    __tablename__ = "data_quality_reviews"

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE")
    )
    issue_type: Mapped[str] = mapped_column(String(30))
    severity: Mapped[str] = mapped_column(String(10), server_default="medium")
    status: Mapped[str] = mapped_column(String(15), server_default="open")
    # Machine-readable context, e.g. {"attribute": "material"} or {"duplicate_of": "<uuid>"}.
    details: Mapped[dict | None] = mapped_column(JSONB)
    # FK to users is added when the users table arrives with admin auth (Phase 4).
    assigned_to: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    resolution_notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(check_in("issue_type", DQ_ISSUE_TYPES), name="issue_type"),
        CheckConstraint(check_in("severity", DQ_SEVERITIES), name="severity"),
        CheckConstraint(check_in("status", DQ_STATUSES), name="status"),
        Index("ix_dq_reviews_status_severity", "status", "severity"),
        Index("ix_dq_reviews_product_id", "product_id"),
    )
