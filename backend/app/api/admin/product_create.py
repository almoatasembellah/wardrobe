"""Manual product entry (spec §7.2 stage 4, priority 6) and bulk status changes."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.api.admin import schemas as s
from app.api.admin.catalog import get_product
from app.api.admin.deps import audit, editor, slugify
from app.db.session import get_db
from app.models import (
    Brand,
    BrandSource,
    Category,
    Color,
    PriceHistory,
    Product,
    ProductSource,
    ProductVariant,
    User,
)
from app.normalization import dictionary
from app.vision import control as vision_control

router = APIRouter(tags=["admin: catalog"])


def _manual_source(db: Session, brand: Brand) -> BrandSource:
    """One 'manual' source per brand holds store links typed in by staff."""
    url = f"manual://{brand.slug}"
    src = db.scalar(
        select(BrandSource).where(BrandSource.brand_id == brand.id, BrandSource.source_url == url)
    )
    if src is None:
        src = BrandSource(
            brand_id=brand.id,
            source_type="manual",
            source_url=url,
            is_official=True,
            collection_permission="manual_only",
            adapter="manual_import",
            image_usage_basis="brand_granted",
        )
        db.add(src)
        db.flush()
    return src


def _add_variant(db: Session, product: Product, ps: ProductSource | None, v: s.VariantIn) -> None:
    if v.original_price is not None and v.price is None:
        raise HTTPException(422, "An original price needs a current price too")
    if v.original_price is not None and v.price is not None and v.original_price < v.price:
        raise HTTPException(422, "Original price must be greater than or equal to the price")
    color = dictionary.colors().match(v.color) if v.color else None
    color_id = db.scalar(select(Color.id).where(Color.name_en == color.key)) if color else None
    variant = ProductVariant(
        product_id=product.id,
        product_source_id=ps.id if ps else None,
        sku=v.sku,
        size=v.size,
        raw_color=v.color,
        color_id=color_id,
        price=v.price,
        original_price=v.original_price,
        currency=v.currency,
        availability=v.availability,
        # Entered by staff from the store just now → counts as a fresh check.
        last_checked_at=datetime.now(timezone.utc),
    )
    db.add(variant)
    db.flush()
    db.add(
        PriceHistory(
            product_variant_id=variant.id,
            product_source_id=variant.product_source_id,
            price=variant.price,
            original_price=variant.original_price,
            currency=variant.currency,
            availability=variant.availability,
        )
    )


@router.post("/products", response_model=s.ProductDetail, status_code=201)
def create_product(body: s.ProductIn, db: Session = Depends(get_db), user: User = Depends(editor)):
    brand = db.get(Brand, body.brand_id)
    if brand is None or brand.deleted_at is not None:
        raise HTTPException(422, "Unknown brand")
    if body.category_id and db.get(Category, body.category_id) is None:
        raise HTTPException(422, "Unknown category")

    base = slugify(f"{brand.slug}-{body.name}")
    slug, n = base, 2
    while db.scalar(select(Product.id).where(Product.slug == slug)):
        slug, n = f"{base}-{n}", n + 1
    product = Product(
        brand_id=brand.id,
        category_id=body.category_id,
        name=body.name,
        description=body.description,
        gender=body.gender,
        status=body.status,
        slug=slug,
    )
    db.add(product)
    db.flush()

    ps = None
    if body.store_url:
        src = _manual_source(db, brand)
        ps = ProductSource(
            product_id=product.id,
            brand_id=brand.id,
            source_id=src.id,
            external_product_id=f"manual-{product.id}",
            product_url=body.store_url,
            canonical_url=body.store_url,
            source_title=body.name,
            source_description=body.description,
            last_seen_at=datetime.now(timezone.utc),
            last_checked_at=datetime.now(timezone.utc),
        )
        db.add(ps)
        db.flush()
    for v in body.variants:
        _add_variant(db, product, ps, v)

    audit(db, user, "product.create", "product", product.id, {"name": [None, product.name]})
    db.commit()
    return get_product(product.id, db, user)


@router.post("/products/{product_id}/variants", response_model=s.ProductDetail, status_code=201)
def add_variant(
    product_id: uuid.UUID,
    body: s.VariantIn,
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(404, "Product not found")
    ps = db.scalar(
        select(ProductSource)
        .where(ProductSource.product_id == product_id)
        .order_by(ProductSource.last_checked_at.desc().nulls_last())
        .limit(1)
    )
    _add_variant(db, product, ps, body)
    audit(
        db, user, "variant.create", "product", product_id,
        {"variant": [None, body.model_dump(mode="json")]},
    )  # fmt: skip
    db.commit()
    db.expire_all()
    return get_product(product_id, db, user)


@router.post("/products/bulk-status")
def bulk_status(body: s.BulkStatusIn, db: Session = Depends(get_db), user: User = Depends(editor)):
    """E.g. publish every product of a brand that's waiting for review after an import."""
    stmt = (
        update(Product)
        .where(Product.status == body.from_status, Product.deleted_at.is_(None))
        .values(status=body.to_status)
        .returning(Product.id)
    )
    if body.brand_id:
        stmt = stmt.where(Product.brand_id == body.brand_id)
    ids = db.scalars(stmt).all()
    audit(
        db, user, "product.bulk_status", "brand", body.brand_id,
        {"status": [body.from_status, body.to_status], "count": [None, len(ids)]},
    )  # fmt: skip
    db.commit()
    if body.to_status == "active":
        vision_control.on_products_live(db, ids)
    return {"updated": len(ids)}
