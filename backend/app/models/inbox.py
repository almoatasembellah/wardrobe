from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPk, check_in

REQUEST_TOPICS = ("brand_listing", "correction", "other")
REQUEST_STATUSES = ("new", "handled", "spam")


class ContactRequest(UUIDPk, Base):
    """A message sent from the public site's request form, read by staff in the admin."""

    __tablename__ = "contact_requests"

    name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254))
    brand_name: Mapped[str | None] = mapped_column(String(160))
    topic: Mapped[str] = mapped_column(String(20), server_default="other")
    message: Mapped[str] = mapped_column(Text)
    locale: Mapped[str] = mapped_column(String(5), server_default="ar")
    status: Mapped[str] = mapped_column(String(10), server_default="new")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint(check_in("topic", REQUEST_TOPICS), name="topic"),
        CheckConstraint(check_in("status", REQUEST_STATUSES), name="status"),
        Index("ix_contact_requests_status_created", "status", "created_at"),
    )
