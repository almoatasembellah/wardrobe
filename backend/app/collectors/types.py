"""Data shapes flowing through the pipeline: Raw → Normalized → (validated) → DB."""

from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Any


@dataclass
class SourceRef:
    """The subset of a brand_sources row a collector needs. Decoupled from the ORM."""

    id: str
    brand_id: str
    source_url: str
    collection_permission: str
    platform: str | None = None


@dataclass
class RawVariant:
    sku: str | None = None
    size: str | None = None
    color: str | None = None
    price: str | None = None
    original_price: str | None = None
    currency: str | None = None
    availability: str | None = None


@dataclass
class RawProduct:
    """Exactly what the source said. Stored verbatim in product_sources.raw_payload."""

    external_id: str
    url: str
    title: str
    description: str | None = None
    product_type: str | None = None
    tags: list[str] = field(default_factory=list)
    material_text: str | None = None
    images: list[str] = field(default_factory=list)
    variants: list[RawVariant] = field(default_factory=list)
    canonical_url: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)
    fetched_at: datetime | None = None
    # How the data was obtained → drives confidence (spec §7.2 stage 8).
    evidence: str = "structured"  # "feed" | "api" | "structured" | "html" | "manual"
    # Set when one source sells several brands (a multi-brand store): the product is filed
    # under this brand instead of the source's own brand.
    brand_name: str | None = None


@dataclass
class NormalizedAttr:
    code: str
    option_key: str
    raw_value: str
    confidence: Decimal


@dataclass
class NormalizedVariant:
    sku: str | None
    size: str | None
    color_name: str | None  # canonical colors.name_en, or None if unrecognised
    raw_color: str | None
    price: Decimal | None
    original_price: Decimal | None
    currency: str
    availability: str  # available | unavailable | unknown


@dataclass
class NormalizedProduct:
    raw: RawProduct
    name: str
    description: str | None
    category_slug: str | None
    gender: str | None
    attributes: list[NormalizedAttr]
    variants: list[NormalizedVariant]
    images: list[str]
    source_hash: str


@dataclass
class ValidationIssue:
    issue_type: str  # matches data_quality_reviews.issue_type
    severity: str
    message: str
    blocking: bool = False  # True → quarantine, do not publish
