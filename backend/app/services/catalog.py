"""Catalog read model: filtering, price freshness and card aggregation."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from sqlalchemy import Select, and_, exists, func, literal, or_, select
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Session, selectinload

from app.core.config import get_settings
from app.models import (
    Attribute,
    AttributeOption,
    Brand,
    Category,
    Color,
    Product,
    ProductAttributeValue,
    ProductVariant,
)
from app.schemas import BrandRef, ColorOut, PriceOut, ProductCard

PUBLIC_PRODUCT_STATUSES = ("active", "unavailable")
PUBLIC_BRAND_STATUSES = ("active",)
Sort = Literal["featured", "relevance", "newest", "price_asc", "price_desc"]


@dataclass
class ProductFilters:
    categories: list[str] = field(default_factory=list)  # slugs; descendants included
    brands: list[str] = field(default_factory=list)  # slugs
    genders: list[str] = field(default_factory=list)
    price_min: Decimal | None = None
    price_max: Decimal | None = None
    colors: list[str] = field(default_factory=list)  # color name_en or family
    materials: list[str] = field(default_factory=list)  # option keys
    sizes: list[str] = field(default_factory=list)
    availability: str | None = None
    discounted: bool = False
    keywords: list[str] = field(default_factory=list)
    exclude_ids: list[uuid.UUID] = field(default_factory=list)


# ---------- freshness & money ----------


def price_status(checked_at: datetime | None, now: datetime | None = None) -> str:
    if checked_at is None:
        return "unknown"
    now = now or datetime.now(timezone.utc)
    window = timedelta(hours=get_settings().price_stale_after_hours)
    return "current" if now - checked_at <= window else "stale"


def discount_percent(price: Decimal | None, original: Decimal | None) -> int | None:
    if price is None or original is None or original <= price or original == 0:
        return None
    pct = (original - price) / original * 100
    return int(pct.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def variant_price(v: ProductVariant) -> PriceOut | None:
    if v.price is None:
        return None
    original = v.original_price if v.original_price and v.original_price > v.price else None
    return PriceOut(
        amount=v.price,
        original_amount=original,
        discount_percent=discount_percent(v.price, original),
        currency=v.currency,
        status=price_status(v.last_checked_at),
        last_checked_at=v.last_checked_at,
    )


def aggregate_availability(variants: list[ProductVariant], product_status: str) -> str:
    if product_status == "unavailable":
        return "unavailable"
    states = {v.availability for v in variants}
    if "available" in states:
        return "available"
    if states == {"unavailable"}:
        return "unavailable"
    return "unknown"


def card_price(variants: list[ProductVariant]) -> PriceOut | None:
    """Lowest price among purchasable variants (falling back to any priced variant)."""
    priced = [v for v in variants if v.price is not None]
    if not priced:
        return None
    pool = [v for v in priced if v.availability != "unavailable"] or priced
    return variant_price(min(pool, key=lambda v: v.price))


# ---------- serialization ----------


def main_image(product: Product) -> str | None:
    usable = [i for i in product.images if i.usage_permission_status != "denied"]
    if not usable:
        return None
    mains = [i for i in usable if i.image_role == "main"]
    return (mains or usable)[0].image_url


def hover_image(product: Product) -> str | None:
    """A second photo for the card's hover swap, if the product has one."""
    main = main_image(product)
    others = sorted(
        (
            i
            for i in product.images
            if i.usage_permission_status != "denied" and i.image_url != main
        ),
        key=lambda i: i.sort_order,
    )
    return others[0].image_url if others else None


def to_card(product: Product) -> ProductCard:
    variants = product.variants
    colors: dict[str, Color] = {v.color.name_en: v.color for v in variants if v.color}
    sizes = sorted({v.size for v in variants if v.size})
    return ProductCard(
        id=product.id,
        slug=product.slug,
        name=product.name,
        brand=BrandRef.model_validate(product.brand),
        category_slug=product.category.slug if product.category else None,
        image_url=main_image(product),
        hover_image_url=hover_image(product),
        price=card_price(variants),
        availability=aggregate_availability(variants, product.status),
        colors=[ColorOut.model_validate(c) for c in colors.values()],
        sizes=sizes,
    )


CARD_LOAD = (
    selectinload(Product.brand),
    selectinload(Product.category),
    selectinload(Product.variants).selectinload(ProductVariant.color),
    selectinload(Product.images),
)


# ---------- query building ----------


def _category_ids_cte(slugs: list[str]):
    roots = select(Category.id).where(Category.slug.in_(slugs)).cte("cat_tree", recursive=True)
    child = select(Category.id).join(roots, Category.parent_id == roots.c.id)
    return roots.union_all(child)


def _variant_exists(*conds):
    return exists().where(ProductVariant.product_id == Product.id, *conds)


def public_products() -> Select:
    return (
        select(Product)
        .join(Brand, Brand.id == Product.brand_id)
        .where(
            Product.status.in_(PUBLIC_PRODUCT_STATUSES),
            Product.deleted_at.is_(None),
            Brand.status.in_(PUBLIC_BRAND_STATUSES),
            Brand.deleted_at.is_(None),
        )
    )


def apply_filters(stmt: Select, f: ProductFilters) -> Select:
    if f.categories:
        tree = _category_ids_cte(f.categories)
        stmt = stmt.where(Product.category_id.in_(select(tree.c.id)))
    if f.brands:
        stmt = stmt.where(Brand.slug.in_(f.brands))
    if f.genders:
        genders = set(f.genders)
        if genders & {"men", "women"}:
            genders.add("unisex")
        stmt = stmt.where(Product.gender.in_(genders))
    if f.price_min is not None or f.price_max is not None:
        conds = [ProductVariant.price.is_not(None)]
        if f.price_min is not None:
            conds.append(ProductVariant.price >= f.price_min)
        if f.price_max is not None:
            conds.append(ProductVariant.price <= f.price_max)
        stmt = stmt.where(_variant_exists(*conds))
    if f.colors:
        stmt = stmt.where(
            _variant_exists(
                ProductVariant.color_id.in_(
                    select(Color.id).where(
                        or_(
                            Color.name_en.in_(f.colors),
                            Color.normalized_family.in_([c.lower() for c in f.colors]),
                        )
                    )
                )
            )
        )
    if f.materials:
        threshold = get_settings().min_verified_confidence
        stmt = stmt.where(
            exists().where(
                ProductAttributeValue.product_id == Product.id,
                ProductAttributeValue.option_id == AttributeOption.id,
                AttributeOption.attribute_id == Attribute.id,
                Attribute.code == "material",
                AttributeOption.value_key.in_(f.materials),
                or_(
                    ProductAttributeValue.verification_status != "extracted",
                    ProductAttributeValue.confidence >= threshold,
                ),
            )
        )
    if f.sizes:
        stmt = stmt.where(
            _variant_exists(func.upper(ProductVariant.size).in_([s.upper() for s in f.sizes]))
        )
    if f.availability == "available":
        stmt = stmt.where(
            Product.status == "active", _variant_exists(ProductVariant.availability == "available")
        )
    elif f.availability == "unavailable":
        stmt = stmt.where(
            or_(
                Product.status == "unavailable",
                and_(
                    _variant_exists(),
                    ~_variant_exists(ProductVariant.availability != "unavailable"),
                ),
            )
        )
    elif f.availability == "unknown":
        stmt = stmt.where(
            Product.status == "active",
            ~_variant_exists(ProductVariant.availability == "available"),
            or_(~_variant_exists(), _variant_exists(ProductVariant.availability == "unknown")),
        )
    if f.discounted:
        stmt = stmt.where(
            _variant_exists(
                ProductVariant.original_price.is_not(None),
                ProductVariant.original_price > ProductVariant.price,
            )
        )
    for kw in f.keywords:
        like = f"%{kw}%"
        stmt = stmt.where(
            or_(
                Product.name.ilike(like),
                Product.description.ilike(like),
                Brand.name.ilike(like),
                Brand.name_ar.ilike(like),
            )
        )
    if f.exclude_ids:
        stmt = stmt.where(Product.id.not_in(f.exclude_ids))
    return stmt


def apply_sort(
    stmt: Select, sort: Sort, keywords: list[str], pinned: list[uuid.UUID] | None = None
) -> Select:
    if sort == "featured" and pinned:
        # Staff-pinned products first, in their order (Admin → Product order), then newest.
        position = func.array_position(literal(pinned, ARRAY(PG_UUID(as_uuid=True))), Product.id)
        return stmt.order_by(position.asc().nulls_last(), Product.created_at.desc(), Product.id)
    if sort in ("price_asc", "price_desc"):
        min_price = (
            select(func.min(ProductVariant.price))
            .where(ProductVariant.product_id == Product.id)
            .scalar_subquery()
        )
        order = (
            min_price.asc().nulls_last() if sort == "price_asc" else min_price.desc().nulls_last()
        )
        return stmt.order_by(order, Product.id)
    if sort == "relevance" and keywords:
        q = literal(" ".join(keywords))
        return stmt.order_by(func.similarity(Product.name, q).desc(), Product.created_at.desc())
    return stmt.order_by(Product.created_at.desc(), Product.id)


def list_products(
    db: Session, f: ProductFilters, sort: Sort, page: int, page_size: int
) -> tuple[list[ProductCard], int]:
    base = apply_filters(public_products(), f)
    total = db.scalar(
        select(func.count()).select_from(base.with_only_columns(Product.id).subquery())
    )
    pinned = None
    if sort == "featured":
        from app.services.product_order import pins_for_listing

        pinned = pins_for_listing(db, f.categories, f.brands, f.discounted)
    stmt = apply_sort(base, sort, f.keywords, pinned).options(*CARD_LOAD)
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    products = db.scalars(stmt).unique().all()
    cards = [to_card(p) for p in products]
    if pinned:  # staff-pinned positions of a sponsoring brand are paid placements
        from app.services import sponsorship

        sponsorship.label(cards, pinned, sponsorship.sponsor_ids(db))
    return cards, total or 0


def attribute_rows(product: Product) -> list[tuple[ProductAttributeValue, bool]]:
    threshold = Decimal(str(get_settings().min_verified_confidence))
    return [
        (pav, pav.verification_status != "extracted" or pav.confidence >= threshold)
        for pav in product.attribute_values
    ]
