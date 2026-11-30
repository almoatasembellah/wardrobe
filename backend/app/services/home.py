"""The home page layout staff control from the admin: which sections show and in what order,
and which products / brands are featured first."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AppSetting, Brand, Product
from app.services.catalog import (
    CARD_LOAD,
    PUBLIC_BRAND_STATUSES,
    ProductFilters,
    list_products,
    public_products,
    to_card,
)

KEY = "home_layout"
# The hero is always first; these follow it in the stored order.
SECTIONS = (
    "new_arrivals",
    "featured_products",
    "on_sale",
    "about",
    "band",
    "featured_brands",
    "categories",
    "stats",
)
MAX_FEATURED_PRODUCTS = 24
MAX_FEATURED_BRANDS = 8


def get_layout(db: Session) -> dict[str, Any]:
    row = db.get(AppSetting, KEY)
    raw = row.value if row and isinstance(row.value, dict) else {}
    stored = [
        s for s in raw.get("sections", []) if isinstance(s, dict) and s.get("key") in SECTIONS
    ]
    seen = {s["key"] for s in stored}
    sections = [{"key": s["key"], "visible": bool(s.get("visible", True))} for s in stored]
    # Sections added in a later version (or never saved) appear in their default place.
    for key in SECTIONS:
        if key not in seen:
            sections.insert(min(SECTIONS.index(key), len(sections)), {"key": key, "visible": True})
    return {
        "sections": sections,
        "featured_product_ids": [str(x) for x in raw.get("featured_product_ids", [])],
        "featured_brand_ids": [str(x) for x in raw.get("featured_brand_ids", [])],
    }


def set_layout(
    db: Session,
    sections: list[dict[str, Any]] | None = None,
    featured_product_ids: list[uuid.UUID] | None = None,
    featured_brand_ids: list[uuid.UUID] | None = None,
) -> dict[str, Any]:
    data = get_layout(db)
    if sections is not None:
        keys = [s["key"] for s in sections]
        if sorted(keys) != sorted(SECTIONS):
            raise ValueError("Send every home section exactly once.")
        data["sections"] = [{"key": s["key"], "visible": bool(s["visible"])} for s in sections]
    if featured_product_ids is not None:
        data["featured_product_ids"] = list(dict.fromkeys(str(x) for x in featured_product_ids))[
            :MAX_FEATURED_PRODUCTS
        ]
    if featured_brand_ids is not None:
        data["featured_brand_ids"] = list(dict.fromkeys(str(x) for x in featured_brand_ids))[
            :MAX_FEATURED_BRANDS
        ]
    row = db.get(AppSetting, KEY)
    if row is None:
        db.add(AppSetting(key=KEY, value=data))
    else:
        row.value = data
    return data


def _uuids(values: list[str]) -> list[uuid.UUID]:
    out = []
    for v in values:
        try:
            out.append(uuid.UUID(v))
        except ValueError:
            continue
    return out


def featured_products(db: Session, ids: list[str], fallback: int = 8) -> tuple[list, bool]:
    """Picked products in the staff's order (only the ones shoppers can see), and whether
    they were picked. With none picked, discounted (else the newest) products fill in."""
    picked = _uuids(ids)
    if picked:
        rows = db.scalars(public_products().where(Product.id.in_(picked)).options(*CARD_LOAD)).all()
        by_id = {p.id: p for p in rows}
        cards = [to_card(by_id[i]) for i in picked if i in by_id]
        if cards:
            return cards, True
    cards, _ = list_products(db, ProductFilters(discounted=True), "newest", 1, fallback)
    if len(cards) < fallback:  # top up with other products so the grid's rows stay full
        more, _ = list_products(
            db,
            ProductFilters(exclude_ids=[c.id for c in cards]),
            "price_desc",
            1,
            fallback - len(cards),
        )
        cards += more
    return cards, False


def featured_brand_slugs(db: Session, ids: list[str]) -> list[str]:
    picked = _uuids(ids)
    if not picked:
        return []
    rows = db.execute(
        select(Brand.id, Brand.slug).where(
            Brand.id.in_(picked),
            Brand.deleted_at.is_(None),
            Brand.status.in_(PUBLIC_BRAND_STATUSES),
        )
    ).all()
    by_id = {r.id: r.slug for r in rows}
    return [by_id[i] for i in picked if i in by_id]


def sponsored_brand_slugs(db: Session, slugs: list[str], sponsors: set) -> list[str]:
    """Featured brands whose placement is paid for: the site labels their cards."""
    if not slugs or not sponsors:
        return []
    return list(db.scalars(select(Brand.slug).where(Brand.slug.in_(slugs), Brand.id.in_(sponsors))))


def new_arrivals(db: Session, limit: int = 12) -> list:
    """Staff-pinned products first (Admin > Product order > New arrivals), then the newest."""
    from app.services import product_order

    pins = product_order.get_pins(db, product_order.NEW_ARRIVALS)
    cards = []
    if pins:
        rows = db.scalars(public_products().where(Product.id.in_(pins)).options(*CARD_LOAD)).all()
        by_id = {p.id: p for p in rows}
        cards = [to_card(by_id[i]) for i in pins if i in by_id][:limit]
    if len(cards) < limit:
        more, _ = list_products(
            db,
            ProductFilters(exclude_ids=[c.id for c in cards]),
            "newest",
            1,
            limit - len(cards),
        )
        cards += more
    return cards


def on_sale(db: Session, limit: int = 12) -> tuple[list, int]:
    """Discounted products: staff-pinned ones first (Admin > Product order > On sale), then the
    newest discounts. A pinned product that is no longer discounted is skipped. Also returns
    how many products are on sale in total."""
    from app.services import product_order
    from app.services.catalog import apply_filters

    pins = product_order.get_pins(db, product_order.ON_SALE)
    pinned: list = []
    if pins:
        stmt = apply_filters(
            public_products().where(Product.id.in_(pins)), ProductFilters(discounted=True)
        )
        by_id = {p.id: p for p in db.scalars(stmt.options(*CARD_LOAD)).unique()}
        pinned = [to_card(by_id[i]) for i in pins if i in by_id][:limit]
    rest, others = list_products(
        db,
        ProductFilters(discounted=True, exclude_ids=[c.id for c in pinned]),
        "newest",
        1,
        max(limit - len(pinned), 1),
    )
    return (pinned + rest)[:limit], others + len(pinned)
