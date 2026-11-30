import uuid
from datetime import date, datetime

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Timestamps, UUIDPk, check_in
from app.models.enums import (
    BRAND_STATUSES,
    COLLECTION_PERMISSIONS,
    IMAGE_USAGE_PERMISSIONS,
    SOURCE_TYPES,
)


class Brand(UUIDPk, Timestamps, Base):
    __tablename__ = "brands"

    name: Mapped[str] = mapped_column(String(200))
    name_ar: Mapped[str | None] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(200), unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    description_ar: Mapped[str | None] = mapped_column(Text)
    # Where the brand is from — distinct from where it sells (spec §2.3).
    country_of_origin: Mapped[str | None] = mapped_column(CHAR(2))
    selling_countries: Mapped[list[str]] = mapped_column(
        ARRAY(CHAR(2)), server_default=text("ARRAY['EG']::char(2)[]")
    )
    logo_url: Mapped[str | None] = mapped_column(Text)
    # A brand can exist without an active website (spec §5.5 rule 7).
    website_url: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), server_default="pending")
    verification_method: Mapped[str | None] = mapped_column(String(100))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Orders placed on Wardrobe for this brand and how they reach the brand.
    accepts_orders: Mapped[bool] = mapped_column(Boolean, server_default="false")
    order_email: Mapped[str | None] = mapped_column(String(254))
    order_webhook_url: Mapped[str | None] = mapped_column(Text)
    order_webhook_secret: Mapped[str | None] = mapped_column(String(64))
    order_whatsapp: Mapped[str | None] = mapped_column(String(30))
    # Partnership: curated placements are labelled "Sponsored" through this day (Cairo time),
    # and a code shoppers can use at the brand's store.
    sponsored_until: Mapped[date | None] = mapped_column(Date)
    discount_code: Mapped[str | None] = mapped_column(String(40))
    discount_note: Mapped[str | None] = mapped_column(String(160))
    discount_note_ar: Mapped[str | None] = mapped_column(String(160))

    sources: Mapped[list["BrandSource"]] = relationship(back_populates="brand")

    __table_args__ = (
        CheckConstraint(check_in("status", BRAND_STATUSES), name="status"),
        CheckConstraint("country_of_origin ~ '^[A-Z]{2}$'", name="country_iso2"),
        Index("ix_brands_status", "status"),
        Index(
            "ix_brands_name_trgm",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        ),
    )


class BrandSource(UUIDPk, Base):
    __tablename__ = "brand_sources"

    brand_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("brands.id", ondelete="CASCADE")
    )
    source_type: Mapped[str] = mapped_column(String(20))
    source_url: Mapped[str] = mapped_column(Text)
    is_official: Mapped[bool] = mapped_column(Boolean, server_default="false")
    collection_permission: Mapped[str] = mapped_column(String(30), server_default="unknown")
    # Source assessment (spec §7.2 stage 3–4).
    platform: Mapped[str | None] = mapped_column(String(50))  # shopify, woocommerce, custom…
    adapter: Mapped[str | None] = mapped_column(String(50))  # collector key in the registry
    # Scheduled refresh (spec §7.2 stage 11). NULL = not scheduled.
    refresh_interval_minutes: Mapped[int | None] = mapped_column(Integer)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    # Usage basis recorded on images imported from this source (spec §5.5 rule 8).
    # "link_only" = we may link/hotlink but not process; set "brand_granted"/"brand_feed"
    # only when the brand allows it — those images get indexed for photo search.
    image_usage_basis: Mapped[str] = mapped_column(String(20), server_default="link_only")
    notes: Mapped[str | None] = mapped_column(Text)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    brand: Mapped[Brand] = relationship(back_populates="sources")

    __table_args__ = (
        CheckConstraint(check_in("source_type", SOURCE_TYPES), name="source_type"),
        CheckConstraint(
            check_in("collection_permission", COLLECTION_PERMISSIONS),
            name="collection_permission",
        ),
        CheckConstraint(
            "refresh_interval_minutes IS NULL OR refresh_interval_minutes >= 15",
            name="refresh_interval_min",
        ),
        CheckConstraint(
            check_in("image_usage_basis", IMAGE_USAGE_PERMISSIONS), name="image_usage_basis"
        ),
        Index("ix_brand_sources_brand_id", "brand_id"),
        Index("uq_brand_sources_brand_url", "brand_id", "source_url", unique=True),
    )
