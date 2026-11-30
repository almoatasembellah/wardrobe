import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, UUIDPk, check_in
from app.models.enums import CRAWL_JOB_STATUSES, CRAWL_JOB_TYPES

MAX_ATTEMPTS = 5  # bounded retries — no infinite loops (spec §7.4)


class CrawlJob(UUIDPk, Base):
    __tablename__ = "crawl_jobs"

    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("brand_sources.id", ondelete="CASCADE")
    )
    job_type: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), server_default="queued")
    attempt: Mapped[int] = mapped_column(Integer, server_default="1")
    # Set when this job is a retry of an earlier one.
    parent_job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("crawl_jobs.id", ondelete="SET NULL")
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    products_discovered: Mapped[int] = mapped_column(Integer, server_default="0")
    products_processed: Mapped[int] = mapped_column(Integer, server_default="0")
    error_count: Mapped[int] = mapped_column(Integer, server_default="0")
    error_summary: Mapped[str | None] = mapped_column(Text)
    # What was asked for, e.g. {"max_products": 500, "publish": false}.
    options: Mapped[dict | None] = mapped_column(JSONB)
    # Outcome counters, e.g. {"created": 12, "updated": 3, "unchanged": 40, "skipped": 1}.
    stats: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        CheckConstraint(check_in("job_type", CRAWL_JOB_TYPES), name="job_type"),
        CheckConstraint(check_in("status", CRAWL_JOB_STATUSES), name="status"),
        CheckConstraint(f"attempt BETWEEN 1 AND {MAX_ATTEMPTS}", name="attempt_range"),
        Index("ix_crawl_jobs_source_created", "source_id", "created_at"),
        Index("ix_crawl_jobs_status", "status"),
    )
