"""Import every model so Base.metadata is complete (Alembic relies on this)."""

from app.models.analytics import OutboundClick
from app.models.brands import Brand, BrandSource
from app.models.catalog import (
    Attribute,
    AttributeOption,
    Category,
    Color,
    PriceHistory,
    Product,
    ProductAttributeValue,
    ProductImage,
    ProductSource,
    ProductVariant,
)
from app.models.collection import CrawlJob
from app.models.fit import SizeChart
from app.models.identity import AuditLog, User
from app.models.inbox import ContactRequest
from app.models.orders import Order, OrderGroup, OrderItem
from app.models.quality import DataQualityReview
from app.models.settings import AppSetting
from app.models.vision import ProductImageEmbedding

__all__ = [
    "AppSetting",
    "Attribute",
    "AuditLog",
    "AttributeOption",
    "Brand",
    "BrandSource",
    "Category",
    "Color",
    "ContactRequest",
    "CrawlJob",
    "DataQualityReview",
    "Order",
    "OrderGroup",
    "OrderItem",
    "OutboundClick",
    "PriceHistory",
    "Product",
    "ProductAttributeValue",
    "ProductImage",
    "ProductImageEmbedding",
    "ProductSource",
    "ProductVariant",
    "SizeChart",
    "User",
]
