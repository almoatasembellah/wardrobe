"""Admin → Home page: section order and visibility, featured products and brands, and the
order categories appear in."""

from __future__ import annotations

import contextlib
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.admin.deps import audit, editor, viewer
from app.db.session import get_db
from app.models import Brand, Category, Product, User
from app.services import home, product_order
from app.services.catalog import (
    PUBLIC_BRAND_STATUSES,
    PUBLIC_PRODUCT_STATUSES,
    ProductFilters,
    apply_filters,
    main_image,
    public_products,
)

router = APIRouter(prefix="/home-layout", tags=["admin: home page"])


def _products(db: Session, ids: list[str]) -> list[dict]:
    picked = home._uuids(ids)
    if not picked:
        return []
    rows = db.scalars(
        select(Product)
        .where(Product.id.in_(picked), Product.deleted_at.is_(None))
        .options(selectinload(Product.brand), selectinload(Product.images))
    ).all()
    by_id = {p.id: p for p in rows}
    return [
        {
            "id": str(p.id),
            "name": p.name,
            "slug": p.slug,
            "brand": p.brand.name,
            "image": main_image(p),
            # Hidden products stay in the list but are skipped on the site.
            "visible": p.status in PUBLIC_PRODUCT_STATUSES
            and p.brand.deleted_at is None
            and p.brand.status in PUBLIC_BRAND_STATUSES,
            "status": p.status,
        }
        for i in picked
        if (p := by_id.get(i))
    ]


def _view(db: Session) -> dict:
    layout = home.get_layout(db)
    brands = db.scalars(select(Brand).where(Brand.deleted_at.is_(None)).order_by(Brand.name)).all()
    cats = db.scalars(
        select(Category)
        .where(Category.parent_id.is_(None))
        .order_by(Category.sort_order, Category.name_en)
    ).all()
    return {
        "sections": layout["sections"],
        "featured_products": _products(db, layout["featured_product_ids"]),
        "featured_brand_ids": layout["featured_brand_ids"],
        "brands": [
            {
                "id": str(b.id),
                "name": b.name,
                "status": b.status,
                "visible": b.status in PUBLIC_BRAND_STATUSES,
            }
            for b in brands
        ],
        "categories": [
            {"id": str(c.id), "name_en": c.name_en, "name_ar": c.name_ar, "is_active": c.is_active}
            for c in cats
        ],
        "limits": {
            "products": home.MAX_FEATURED_PRODUCTS,
            "brands": home.MAX_FEATURED_BRANDS,
        },
    }


@router.get("")
def get_home_layout(db: Session = Depends(get_db), _: User = Depends(viewer)) -> dict:
    return _view(db)


class SectionIn(BaseModel):
    key: str
    visible: bool = True


class LayoutIn(BaseModel):
    sections: list[SectionIn] | None = None
    featured_product_ids: list[uuid.UUID] | None = Field(
        None, max_length=home.MAX_FEATURED_PRODUCTS
    )
    featured_brand_ids: list[uuid.UUID] | None = Field(None, max_length=home.MAX_FEATURED_BRANDS)
    category_ids: list[uuid.UUID] | None = None  # top-level categories, in display order


@router.put("")
def save_home_layout(
    body: LayoutIn, db: Session = Depends(get_db), user: User = Depends(editor)
) -> dict:
    before = home.get_layout(db)
    try:
        after = home.set_layout(
            db,
            sections=[s.model_dump() for s in body.sections] if body.sections is not None else None,
            featured_product_ids=body.featured_product_ids,
            featured_brand_ids=body.featured_brand_ids,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    changes = {k: [before[k], after[k]] for k in before if before[k] != after[k]}

    if body.category_ids is not None:
        roots = {c.id: c for c in db.scalars(select(Category).where(Category.parent_id.is_(None)))}
        if set(body.category_ids) != set(roots):
            raise HTTPException(422, "Send every top-level category exactly once.")
        old = [str(c.id) for c in sorted(roots.values(), key=lambda c: (c.sort_order, c.name_en))]
        for i, cid in enumerate(body.category_ids):
            roots[cid].sort_order = (i + 1) * 10
        new = [str(x) for x in body.category_ids]
        if old != new:
            changes["category_order"] = [old, new]

    if changes:
        audit(db, user, "home.layout", "home", None, changes)
    db.commit()
    return _view(db)


# ======================= product order (per category) =======================

order_router = APIRouter(prefix="/product-order", tags=["admin: product order"])


def _card(p: Product) -> dict:
    return {
        "id": str(p.id),
        "name": p.name,
        "brand": p.brand.name,
        "image": main_image(p),
        "visible": p.status in PUBLIC_PRODUCT_STATUSES
        and p.brand.deleted_at is None
        and p.brand.status in PUBLIC_BRAND_STATUSES,
        "status": p.status,
    }


def _target(db: Session, key: str) -> tuple[str, ProductFilters, int]:
    """(label, which products belong to the list, max pinned) for a product-order key."""
    if key == product_order.ALL:
        return "All products", ProductFilters(), product_order.MAX_PINNED
    if key == product_order.NEW_ARRIVALS:
        return "New arrivals", ProductFilters(), product_order.MAX_NEW_ARRIVALS
    if key == product_order.FEATURED:
        return "Featured products", ProductFilters(), home.MAX_FEATURED_PRODUCTS
    if key == product_order.ON_SALE:
        return "On sale", ProductFilters(discounted=True), product_order.MAX_ON_SALE
    if key.startswith(product_order.BRAND_PREFIX):
        brand = None
        with contextlib.suppress(ValueError):
            brand = db.get(Brand, uuid.UUID(key.removeprefix(product_order.BRAND_PREFIX)))
        if brand is None or brand.deleted_at is not None:
            raise HTTPException(404, "Brand not found")
        return brand.name, ProductFilters(brands=[brand.slug]), product_order.MAX_PINNED
    category = None
    with contextlib.suppress(ValueError):
        category = db.get(Category, uuid.UUID(key))
    if category is None:
        raise HTTPException(404, "Category not found")
    return category.name_en, ProductFilters(categories=[category.slug]), product_order.MAX_PINNED


def _get_pins(db: Session, key: str) -> list[uuid.UUID]:
    if key == product_order.FEATURED:  # the home page Featured products list
        return home._uuids(home.get_layout(db)["featured_product_ids"])
    return product_order.get_pins(db, key)


def _order_view(db: Session, key: str, q: str | None) -> dict:
    label, filters, limit = _target(db, key)
    load = (selectinload(Product.brand), selectinload(Product.images))
    pins = _get_pins(db, key)
    rows = (
        db.scalars(
            select(Product).where(Product.id.in_(pins), Product.deleted_at.is_(None)).options(*load)
        ).all()
        if pins
        else []
    )
    by_id = {p.id: p for p in rows}
    pinned = [_card(by_id[i]) for i in pins if i in by_id]

    filters.keywords = [w for w in (q or "").split() if w][:5]
    filters.exclude_ids = pins
    others = db.scalars(
        apply_filters(public_products(), filters)
        .order_by(Product.created_at.desc(), Product.id)
        .options(*load)
        .limit(40)
    ).all()

    cats = db.scalars(select(Category).order_by(Category.sort_order, Category.name_en)).all()
    brands = db.scalars(select(Brand).where(Brand.deleted_at.is_(None)).order_by(Brand.name)).all()
    counts = product_order.pinned_counts(db)
    counts[product_order.FEATURED] = len(home.get_layout(db)["featured_product_ids"])
    return {
        "key": key,
        "label": label,
        "pinned": pinned,
        "others": [_card(p) for p in others],
        "counts": counts,
        "categories": [
            {
                "id": str(c.id),
                "parent_id": str(c.parent_id) if c.parent_id else None,
                "name_en": c.name_en,
                "name_ar": c.name_ar,
            }
            for c in cats
        ],
        "brands": [{"id": str(b.id), "name": b.name, "logo_url": b.logo_url} for b in brands],
        "limit": limit,
    }


@order_router.get("")
def get_product_order(
    key: str = product_order.ALL,
    q: str | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(viewer),
) -> dict:
    return _order_view(db, key, q)


class OrderIn(BaseModel):
    key: str = product_order.ALL
    product_ids: list[uuid.UUID] = Field(max_length=product_order.MAX_PINNED)


@order_router.put("")
def save_product_order(
    body: OrderIn, db: Session = Depends(get_db), user: User = Depends(editor)
) -> dict:
    _label, _filters, limit = _target(db, body.key)  # validates the key
    if len(body.product_ids) > limit:
        raise HTTPException(422, f"This list holds up to {limit} products.")
    before = [str(x) for x in _get_pins(db, body.key)]
    if body.key == product_order.FEATURED:
        after = home.set_layout(db, featured_product_ids=body.product_ids)["featured_product_ids"]
    else:
        after = product_order.set_pins(db, body.key, body.product_ids)
    if before != after:
        audit(db, user, "product.order", "product_list", body.key, {"pinned": [before, after]})
    db.commit()
    return _order_view(db, body.key, None)
