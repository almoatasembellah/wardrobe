import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, Timestamps, UUIDPk, check_in
from app.models.enums import (
    ATTRIBUTE_DATA_TYPES,
    AVAILABILITY,
    GENDERS,
    IMAGE_ROLES,
    IMAGE_USAGE_PERMISSIONS,
    PRODUCT_STATUSES,
    VERIFICATION_STATUSES,
)

MONEY = Numeric(12, 2)
_FK_SOURCE = "brand_sources.id"


class Category(UUIDPk, Base):
    __tablename__ = "categories"

    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("categories.id", ondelete="RESTRICT")
    )
    name_en: Mapped[str] = mapped_column(String(120))
    name_ar: Mapped[str] = mapped_column(String(120))
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    sort_order: Mapped[int] = mapped_column(Integer, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    parent: Mapped["Category | None"] = relationship(remote_side="Category.id")

    __table_args__ = (Index("ix_categories_parent_id", "parent_id"),)


class Color(UUIDPk, Base):
    __tablename__ = "colors"

    name_en: Mapped[str] = mapped_column(String(60), unique=True)
    name_ar: Mapped[str] = mapped_column(String(60))
    hex_code: Mapped[str | None] = mapped_column(CHAR(7))
    # Filter bucket, e.g. "navy" → "blue".
    normalized_family: Mapped[str] = mapped_column(String(30))
    # Raw spellings that normalize to this color, lower-cased, EN + AR.
    synonyms: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")

    __table_args__ = (
        CheckConstraint("hex_code ~ '^#[0-9A-Fa-f]{6}$'", name="hex_code"),
        Index("ix_colors_family", "normalized_family"),
        Index("ix_colors_synonyms", "synonyms", postgresql_using="gin"),
    )


class Attribute(UUIDPk, Base):
    __tablename__ = "attributes"

    code: Mapped[str] = mapped_column(String(60), unique=True)  # e.g. "material"
    name_en: Mapped[str] = mapped_column(String(120))
    name_ar: Mapped[str] = mapped_column(String(120))
    data_type: Mapped[str] = mapped_column(String(10))
    is_filterable: Mapped[bool] = mapped_column(Boolean, server_default="false")

    options: Mapped[list["AttributeOption"]] = relationship(back_populates="attribute")

    __table_args__ = (
        CheckConstraint(check_in("data_type", ATTRIBUTE_DATA_TYPES), name="data_type"),
    )


class AttributeOption(UUIDPk, Base):
    """Dictionary of allowed values for enum attributes (e.g. materials)."""

    __tablename__ = "attribute_options"

    attribute_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("attributes.id", ondelete="CASCADE")
    )
    value_key: Mapped[str] = mapped_column(String(60))  # e.g. "cotton"
    name_en: Mapped[str] = mapped_column(String(120))
    name_ar: Mapped[str] = mapped_column(String(120))
    synonyms: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    sort_order: Mapped[int] = mapped_column(Integer, server_default="0")

    attribute: Mapped[Attribute] = relationship(back_populates="options")

    __table_args__ = (
        Index("uq_attribute_options_attr_key", "attribute_id", "value_key", unique=True),
        Index("ix_attribute_options_synonyms", "synonyms", postgresql_using="gin"),
    )


class Product(UUIDPk, Timestamps, Base):
    __tablename__ = "products"

    brand_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("brands.id", ondelete="RESTRICT")
    )
    # NULL until classified; uncategorized products go to review.
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("categories.id", ondelete="SET NULL")
    )
    name: Mapped[str] = mapped_column(String(300))
    description: Mapped[str | None] = mapped_column(Text)
    slug: Mapped[str] = mapped_column(String(320), unique=True)
    gender: Mapped[str | None] = mapped_column(String(10))
    status: Mapped[str] = mapped_column(String(20), server_default="review")
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    brand = relationship("Brand")
    category: Mapped[Category | None] = relationship()
    variants: Mapped[list["ProductVariant"]] = relationship(back_populates="product")
    sources: Mapped[list["ProductSource"]] = relationship(back_populates="product")
    images: Mapped[list["ProductImage"]] = relationship(
        back_populates="product", order_by="ProductImage.sort_order"
    )
    attribute_values: Mapped[list["ProductAttributeValue"]] = relationship(back_populates="product")

    __table_args__ = (
        CheckConstraint(check_in("status", PRODUCT_STATUSES), name="status"),
        CheckConstraint(f"gender IS NULL OR {check_in('gender', GENDERS)}", name="gender"),
        Index("ix_products_brand_id", "brand_id"),
        Index("ix_products_category_id", "category_id"),
        Index("ix_products_status_created", "status", "created_at"),
        Index(
            "ix_products_name_trgm",
            "name",
            postgresql_using="gin",
            postgresql_ops={"name": "gin_trgm_ops"},
        ),
    )


class ProductSource(UUIDPk, Base):
    """One listing of a canonical product at one source. Raw data lives here (spec §5.5 rule 5)."""

    __tablename__ = "product_sources"

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE")
    )
    brand_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("brands.id", ondelete="RESTRICT")
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey(_FK_SOURCE, ondelete="RESTRICT")
    )
    external_product_id: Mapped[str] = mapped_column(String(200))
    product_url: Mapped[str] = mapped_column(Text)
    canonical_url: Mapped[str | None] = mapped_column(Text)
    source_title: Mapped[str | None] = mapped_column(Text)
    source_description: Mapped[str | None] = mapped_column(Text)
    raw_payload: Mapped[dict | None] = mapped_column(JSONB)
    source_hash: Mapped[str | None] = mapped_column(String(64))
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    product: Mapped[Product] = relationship(back_populates="sources")

    __table_args__ = (
        # Spec §5.5 rule 9.
        Index(
            "uq_product_sources_source_external",
            "source_id",
            "external_product_id",
            unique=True,
        ),
        Index("ix_product_sources_product_id", "product_id"),
        Index("ix_product_sources_canonical_url", "canonical_url"),
    )


class ProductVariant(UUIDPk, Base):
    __tablename__ = "product_variants"

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE")
    )
    # Which listing this price was observed at.
    product_source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("product_sources.id", ondelete="SET NULL")
    )
    sku: Mapped[str | None] = mapped_column(String(120))
    size: Mapped[str | None] = mapped_column(String(40))
    color_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("colors.id", ondelete="SET NULL")
    )
    raw_color: Mapped[str | None] = mapped_column(String(120))
    price: Mapped[Decimal | None] = mapped_column(MONEY)
    # Pre-discount price; only set when the source states it explicitly.
    original_price: Mapped[Decimal | None] = mapped_column(MONEY)
    currency: Mapped[str] = mapped_column(CHAR(3), server_default="EGP")
    availability: Mapped[str] = mapped_column(String(15), server_default="unknown")
    # Staff set this size's price/stock by hand: store syncs leave those fields alone.
    manual_override: Mapped[bool] = mapped_column(Boolean, server_default="false")
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    product: Mapped[Product] = relationship(back_populates="variants")
    color: Mapped[Color | None] = relationship()

    __table_args__ = (
        CheckConstraint(check_in("availability", AVAILABILITY), name="availability"),
        CheckConstraint("price IS NULL OR price >= 0", name="price_non_negative"),
        CheckConstraint(
            "original_price IS NULL OR price IS NULL OR original_price >= price",
            name="original_price_gte_price",
        ),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="currency_iso"),
        Index("ix_product_variants_product_id", "product_id"),
        Index("ix_product_variants_color_id", "color_id"),
        Index("ix_product_variants_price", "price"),
        Index("ix_product_variants_sku", "sku"),
    )


class ProductAttributeValue(UUIDPk, Base):
    __tablename__ = "product_attribute_values"

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE")
    )
    attribute_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("attributes.id", ondelete="RESTRICT")
    )
    option_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("attribute_options.id", ondelete="RESTRICT")
    )
    raw_value: Mapped[str | None] = mapped_column(Text)
    value_text: Mapped[str | None] = mapped_column(Text)
    value_number: Mapped[Decimal | None] = mapped_column(Numeric)
    confidence: Mapped[Decimal] = mapped_column(Numeric(3, 2))
    verification_status: Mapped[str] = mapped_column(String(20), server_default="extracted")
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey(_FK_SOURCE, ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    product: Mapped[Product] = relationship(back_populates="attribute_values")
    attribute: Mapped[Attribute] = relationship()
    option: Mapped[AttributeOption | None] = relationship()

    __table_args__ = (
        CheckConstraint("confidence BETWEEN 0 AND 1", name="confidence_range"),
        CheckConstraint(
            check_in("verification_status", VERIFICATION_STATUSES), name="verification_status"
        ),
        CheckConstraint(
            "option_id IS NOT NULL OR value_text IS NOT NULL OR value_number IS NOT NULL",
            name="has_value",
        ),
        Index("ix_pav_product_id", "product_id"),
        Index("ix_pav_attribute_option", "attribute_id", "option_id"),
    )


class ProductImage(UUIDPk, Base):
    __tablename__ = "product_images"

    product_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("products.id", ondelete="CASCADE")
    )
    source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey(_FK_SOURCE, ondelete="SET NULL")
    )
    image_url: Mapped[str] = mapped_column(Text)
    image_hash: Mapped[str | None] = mapped_column(String(64))
    # Copy kept by the photo-search indexer (path under media/, e.g. "indexed/ab/ab12….webp").
    cached_path: Mapped[str | None] = mapped_column(String(200))
    image_role: Mapped[str] = mapped_column(String(10), server_default="gallery")
    usage_permission_status: Mapped[str] = mapped_column(String(20), server_default="unknown")
    sort_order: Mapped[int] = mapped_column(Integer, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    product: Mapped[Product] = relationship(back_populates="images")

    __table_args__ = (
        CheckConstraint(check_in("image_role", IMAGE_ROLES), name="image_role"),
        CheckConstraint(
            check_in("usage_permission_status", IMAGE_USAGE_PERMISSIONS),
            name="usage_permission_status",
        ),
        Index("uq_product_images_product_url", "product_id", "image_url", unique=True),
    )


class PriceHistory(UUIDPk, Base):
    """Append-only. Never UPDATE or DELETE rows (spec §5.5 rule 4)."""

    __tablename__ = "price_history"

    product_variant_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("product_variants.id", ondelete="CASCADE")
    )
    product_source_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("product_sources.id", ondelete="SET NULL")
    )
    price: Mapped[Decimal | None] = mapped_column(MONEY)
    original_price: Mapped[Decimal | None] = mapped_column(MONEY)
    currency: Mapped[str] = mapped_column(CHAR(3))
    availability: Mapped[str] = mapped_column(String(15))
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    __table_args__ = (
        CheckConstraint(check_in("availability", AVAILABILITY), name="availability"),
        Index("ix_price_history_variant_recorded", "product_variant_id", "recorded_at"),
    )
