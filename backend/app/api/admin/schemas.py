import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    AVAILABILITY,
    BRAND_STATUSES,
    DQ_STATUSES,
    GENDERS,
    IMAGE_ROLES,
    IMAGE_USAGE_PERMISSIONS,
    PRODUCT_STATUSES,
)
from app.models.identity import ROLES

BrandStatus = Literal[BRAND_STATUSES]  # type: ignore[valid-type]
ProductStatus = Literal[PRODUCT_STATUSES]  # type: ignore[valid-type]
Gender = Literal[GENDERS]  # type: ignore[valid-type]
AvailabilityT = Literal[AVAILABILITY]  # type: ignore[valid-type]
Role = Literal[ROLES]  # type: ignore[valid-type]
ImageRole = Literal[IMAGE_ROLES]  # type: ignore[valid-type]
ImageUsage = Literal[IMAGE_USAGE_PERMISSIONS]  # type: ignore[valid-type]
DQStatus = Literal[DQ_STATUSES]  # type: ignore[valid-type]

Country = Field(None, pattern=r"^[A-Z]{2}$")
# Format check only: internal domains (.local, .test) are valid for staff accounts.
EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- auth & users ----------


class LoginIn(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=200)


class UserOut(ORM):
    id: uuid.UUID
    email: str
    full_name: str | None
    role: str
    is_active: bool
    last_login_at: datetime | None


class UserIn(BaseModel):
    email: str = Field(pattern=EMAIL_PATTERN, max_length=254)
    full_name: str | None = None
    role: Role = "editor"
    password: str = Field(min_length=12, max_length=200)


class UserPatch(BaseModel):
    full_name: str | None = None
    role: Role | None = None
    is_active: bool | None = None
    password: str | None = Field(None, min_length=12, max_length=200)


# ---------- brands ----------


class BrandOut(ORM):
    id: uuid.UUID
    name: str
    name_ar: str | None
    slug: str
    description: str | None
    description_ar: str | None
    country_of_origin: str | None
    website_url: str | None
    logo_url: str | None
    status: str
    verification_method: str | None
    created_at: datetime
    deleted_at: datetime | None
    product_count: int = 0
    accepts_orders: bool = False
    order_email: str | None = None
    order_webhook_url: str | None = None
    order_webhook_secret: str | None = None
    order_whatsapp: str | None = None
    sponsored_until: date | None = None
    discount_code: str | None = None
    discount_note: str | None = None
    discount_note_ar: str | None = None


class BrandIn(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    name_ar: str | None = Field(None, max_length=200)
    slug: str | None = Field(None, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=200)
    description: str | None = None
    description_ar: str | None = None
    country_of_origin: str | None = Country
    website_url: str | None = Field(None, pattern=r"^https?://")
    logo_url: str | None = Field(None, pattern=r"^https?://")
    status: BrandStatus = "pending"
    verification_method: str | None = Field(None, max_length=100)


class BrandPatch(BaseModel):
    accepts_orders: bool | None = None
    order_email: str | None = Field(None, pattern=EMAIL_PATTERN + "|^$", max_length=254)
    order_webhook_url: str | None = Field(None, pattern=r"^(https?://.+)?$", max_length=500)
    order_whatsapp: str | None = Field(None, pattern=r"^(\+?[0-9 ]{8,20})?$")
    name: str | None = Field(None, min_length=1, max_length=200)
    name_ar: str | None = None
    description: str | None = None
    description_ar: str | None = None
    country_of_origin: str | None = Country
    website_url: str | None = Field(None, pattern=r"^https?://")
    logo_url: str | None = Field(None, pattern=r"^https?://")
    status: BrandStatus | None = None
    verification_method: str | None = Field(None, max_length=100)
    sponsored_until: date | None = None
    discount_code: str | None = Field(None, pattern=r"^\s*([A-Za-z0-9_-]{2,40})?\s*$")
    discount_note: str | None = Field(None, max_length=160)
    discount_note_ar: str | None = Field(None, max_length=160)


# ---------- products ----------


class BrandMini(ORM):
    id: uuid.UUID
    name: str
    slug: str


class ProductRow(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    brand: BrandMini
    category_slug: str | None
    status: str
    gender: str | None
    image_url: str | None
    image_count: int
    min_price: Decimal | None
    currency: str | None
    has_material: bool
    updated_at: datetime


class VariantOut(ORM):
    id: uuid.UUID
    sku: str | None
    size: str | None
    raw_color: str | None
    color_name: str | None = None
    price: Decimal | None
    original_price: Decimal | None
    currency: str
    availability: str
    manual_override: bool = False
    last_checked_at: datetime | None


class ImageOut(ORM):
    id: uuid.UUID
    image_url: str
    image_role: str
    usage_permission_status: str
    sort_order: int
    has_embedding: bool = False


class AttributeOut(BaseModel):
    id: uuid.UUID
    code: str
    value: str | None
    confidence: Decimal
    verification_status: str


class SourceOut(ORM):
    id: uuid.UUID
    product_url: str
    external_product_id: str
    last_checked_at: datetime | None


class ProductDetail(BaseModel):
    id: uuid.UUID
    slug: str
    name: str
    description: str | None
    brand: BrandMini
    category_id: uuid.UUID | None
    gender: str | None
    status: str
    created_at: datetime
    updated_at: datetime
    variants: list[VariantOut]
    images: list[ImageOut]
    attributes: list[AttributeOut]
    sources: list[SourceOut]


class ProductPatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=300)
    description: str | None = None
    category_id: uuid.UUID | None = None
    gender: Gender | None = None
    status: ProductStatus | None = None


class VariantPatch(BaseModel):
    price: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2)
    original_price: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2)
    clear_original_price: bool = False
    availability: AvailabilityT | None = None
    # None = lock automatically when price/stock change; False = let store syncs update again.
    manual_override: bool | None = None


class ImagePatch(BaseModel):
    image_role: ImageRole | None = None
    sort_order: int | None = Field(None, ge=0, le=100)
    usage_permission_status: ImageUsage | None = None


class AttributeSet(BaseModel):
    """Staff-confirmed value: stored as reviewed with confidence 1.0."""

    code: str = Field(pattern=r"^[a-z_]+$")
    option_key: str = Field(pattern=r"^[a-z_]+$")


# ---------- categories ----------


class CategoryIn(BaseModel):
    name_en: str = Field(min_length=1, max_length=120)
    name_ar: str = Field(min_length=1, max_length=120)
    slug: str | None = Field(None, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    parent_id: uuid.UUID | None = None


class CategoryPatch(BaseModel):
    name_en: str | None = Field(None, min_length=1, max_length=120)
    name_ar: str | None = Field(None, min_length=1, max_length=120)
    is_active: bool | None = None
    sort_order: int | None = None


class CategoryAdminOut(ORM):
    id: uuid.UUID
    parent_id: uuid.UUID | None
    slug: str
    name_en: str
    name_ar: str
    is_active: bool
    sort_order: int
    product_count: int = 0


# ---------- operations ----------


class QualityOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    product_slug: str
    issue_type: str
    severity: str
    status: str
    details: dict | None
    resolution_notes: str | None
    created_at: datetime


class QualityPatch(BaseModel):
    status: DQStatus
    resolution_notes: str | None = Field(None, max_length=2000)


class AuditOut(BaseModel):
    id: uuid.UUID
    user_email: str | None
    action: str
    entity_type: str
    entity_id: str | None
    changes: dict | None
    created_at: datetime


class CrawlJobOut(ORM):
    id: uuid.UUID
    source_id: uuid.UUID
    source_url: str | None = None
    brand_id: uuid.UUID | None = None
    brand_name: str | None = None
    options: dict | None = None
    stats: dict | None = None
    job_type: str
    status: str
    attempt: int
    started_at: datetime | None
    finished_at: datetime | None
    products_discovered: int
    products_processed: int
    error_count: int
    error_summary: str | None
    created_at: datetime


# ---------- brand sources & imports ----------

SourcePermission = Literal[
    "unknown",
    "public_structured_data",
    "permitted_html",
    "authorized_feed",
    "authorized_api",
    "public_web",
    "manual_only",
    "denied",
]
# Permissions that allow automated collection — they require explicit confirmation.
COLLECTING_PERMISSIONS = {
    "public_web",
    "public_structured_data",
    "permitted_html",
    "authorized_feed",
    "authorized_api",
}


class DetectIn(BaseModel):
    url: str = Field(min_length=4, max_length=500)


class BrandSourceOut(ORM):
    id: uuid.UUID
    brand_id: uuid.UUID
    source_type: str
    source_url: str
    is_official: bool
    collection_permission: str
    image_usage_basis: str
    platform: str | None
    adapter: str | None
    is_active: bool
    notes: str | None
    last_checked_at: datetime | None
    created_at: datetime
    last_job: "CrawlJobOut | None" = None


class SourceIn(BaseModel):
    source_url: str = Field(pattern=r"^https?://", max_length=500)
    source_type: Literal["website", "instagram", "feed", "api", "directory"] = "website"
    is_official: bool = True
    collection_permission: SourcePermission = "unknown"
    image_usage_basis: ImageUsage = "link_only"
    platform: str | None = Field(None, max_length=50)
    adapter: Literal["shopify", "woocommerce", "structured_data", "html", "rendered"] | None = None
    # Staff confirm they checked the site's terms / robots.txt or have the brand's OK.
    permission_confirmed: bool = False


class SourcePatch(BaseModel):
    collection_permission: SourcePermission | None = None
    image_usage_basis: ImageUsage | None = None
    adapter: Literal["shopify", "woocommerce", "structured_data", "html", "rendered"] | None = None
    platform: str | None = Field(None, max_length=50)
    is_active: bool | None = None
    permission_confirmed: bool = False


class ImportIn(BaseModel):
    max_products: int = Field(200, ge=1, le=5000)
    publish: bool = False  # True: imported products go live immediately; else "review"


# ---------- manual product creation ----------


class VariantIn(BaseModel):
    sku: str | None = Field(None, max_length=120)
    size: str | None = Field(None, max_length=40)
    color: str | None = Field(None, max_length=120)
    price: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2)
    original_price: Decimal | None = Field(None, ge=0, max_digits=12, decimal_places=2)
    currency: str = Field("EGP", pattern=r"^[A-Z]{3}$")
    availability: AvailabilityT = "available"


class ProductIn(BaseModel):
    brand_id: uuid.UUID
    name: str = Field(min_length=1, max_length=300)
    description: str | None = None
    category_id: uuid.UUID | None = None
    gender: Gender | None = None
    status: ProductStatus = "review"
    store_url: str | None = Field(None, pattern=r"^https?://", max_length=1000)
    variants: list[VariantIn] = Field(default_factory=list, max_length=200)


class BulkStatusIn(BaseModel):
    brand_id: uuid.UUID | None = None
    from_status: ProductStatus
    to_status: ProductStatus
