"""API response models. Money is Decimal → serialized as a string."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Generic, Literal, TypeVar

from pydantic import BaseModel, ConfigDict, field_validator

T = TypeVar("T")

PriceStatus = Literal["current", "stale", "unknown"]
Availability = Literal["available", "unavailable", "unknown"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


class CategoryOut(ORM):
    id: uuid.UUID
    slug: str
    name_en: str
    name_ar: str
    children: list["CategoryOut"] = []


class BrandRef(ORM):
    id: uuid.UUID
    slug: str
    name: str
    name_ar: str | None


class BrandSourceOut(ORM):
    source_type: str
    source_url: str
    is_official: bool


class BrandOut(BrandRef):
    description: str | None
    description_ar: str | None
    country_of_origin: str | None
    logo_url: str | None
    website_url: str | None
    status: str
    active_product_count: int = 0

    @field_validator("logo_url")
    @classmethod
    def _only_images(cls, v: str | None) -> str | None:
        # A page link pasted into the logo field would show as a broken picture.
        from app.services.brand_logo import looks_like_image

        return v if v and looks_like_image(v) else None


class BrandDetail(BrandOut):
    social_links: list[BrandSourceOut] = []
    categories: list[CategoryOut] = []


class ColorOut(ORM):
    name_en: str
    name_ar: str
    hex_code: str | None
    normalized_family: str


class PriceOut(BaseModel):
    """A price is only 'current' if checked within the freshness window (spec §9)."""

    amount: Decimal | None
    original_amount: Decimal | None  # only when the source states it
    discount_percent: int | None
    currency: str
    status: PriceStatus
    last_checked_at: datetime | None


class DiscountOut(BaseModel):
    code: str
    note: str | None
    note_ar: str | None


class ProductCard(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    brand: BrandRef
    category_slug: str | None
    image_url: str | None
    hover_image_url: str | None = None
    price: PriceOut | None
    availability: Availability
    colors: list[ColorOut]
    sizes: list[str]
    # Paid placement shown in a curated spot (see services/sponsorship.py).
    sponsored: bool = False


class VariantOut(BaseModel):
    id: uuid.UUID | None = None
    sku: str | None
    size: str | None
    color: ColorOut | None
    raw_color: str | None
    price: PriceOut | None
    availability: Availability


class AttributeOut(BaseModel):
    code: str
    name_en: str
    name_ar: str
    value_en: str | None
    value_ar: str | None
    verified: bool  # False → present as "reported by store", not as fact (spec §7.2 stage 8)


class ProductDetail(ProductCard):
    description: str | None
    gender: str | None
    category: CategoryOut | None
    images: list[str]
    variants: list[VariantOut]
    attributes: list[AttributeOut]
    store_url: str | None
    similar: list[ProductCard]
    alternatives: list[ProductCard]  # same category, other brands
    orderable: bool = False  # can be bought on Wardrobe (checkout on, brand accepts orders)
    discount: DiscountOut | None = None  # partner code to use at the brand's store


class Known(BaseModel, Generic[T]):
    """Distinguishes 'missing' from a real value such as false or 0 (spec §3.6)."""

    known: bool
    value: T | None = None


class CompareRow(BaseModel):
    product: ProductCard
    brand: Known[str]
    product_type: Known[str]
    price: Known[Decimal]
    price_status: PriceStatus
    materials: Known[list[str]]
    colors: Known[list[str]]
    sizes: Known[list[str]]
    availability: Known[str]
    attributes: dict[str, Known[str]]


class SearchResult(Page[ProductCard]):
    interpreted: dict  # what the parser understood — shown as removable filter chips


class ImageSearchResult(Page[ProductCard]):
    similarity: dict[str, float]  # product id → cosine similarity of its best image (0–1)
    model: str
    # Category recognised in the photo and used to filter results (None = not confident).
    detected: dict | None = None
