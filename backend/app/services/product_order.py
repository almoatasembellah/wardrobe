"""Product order staff set in the admin: for each category (and for "all products"), a list
of products shown first, in the chosen order. Everything else follows, newest first.

Stored in app_settings["product_order"] as {"all": [ids], "<category id>": [ids]}.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AppSetting, Brand, Category

KEY = "product_order"
ALL = "all"
NEW_ARRIVALS = "new_arrivals"
ON_SALE = "on_sale"
FEATURED = "featured"  # stored with the home page layout (services.home)
BRAND_PREFIX = "brand:"
MAX_PINNED = 60
MAX_NEW_ARRIVALS = 12
MAX_ON_SALE = 24


def _raw(db: Session) -> dict[str, list[str]]:
    row = db.get(AppSetting, KEY)
    value: Any = row.value if row else None
    return value if isinstance(value, dict) else {}


def get_pins(db: Session, key: str) -> list[uuid.UUID]:
    out = []
    for v in _raw(db).get(key, []):
        try:
            out.append(uuid.UUID(str(v)))
        except ValueError:
            continue
    return out


def set_pins(db: Session, key: str, ids: list[uuid.UUID]) -> list[str]:
    data = dict(_raw(db))
    clean = list(dict.fromkeys(str(x) for x in ids))[:MAX_PINNED]
    if clean:
        data[key] = clean
    else:
        data.pop(key, None)
    row = db.get(AppSetting, KEY)
    if row is None:
        db.add(AppSetting(key=KEY, value=data))
    else:
        row.value = data
    return clean


def pinned_counts(db: Session) -> dict[str, int]:
    return {k: len(v) for k, v in _raw(db).items() if isinstance(v, list)}


def pins_for_listing(
    db: Session,
    category_slugs: list[str],
    brand_slugs: list[str] | None = None,
    discounted: bool = False,
) -> list[uuid.UUID]:
    """Which list applies to a product listing: the category's own list when exactly one
    category is browsed (falling back to its parent's), the brand's list when one brand is
    browsed, else the "all products" list."""
    if len(category_slugs) > 1:
        return []
    if not category_slugs:
        if brand_slugs:
            if len(brand_slugs) > 1:
                return []
            brand_id = db.scalar(select(Brand.id).where(Brand.slug == brand_slugs[0]))
            return get_pins(db, f"{BRAND_PREFIX}{brand_id}") if brand_id else []
        return get_pins(db, ON_SALE if discounted else ALL)
    cat = db.scalar(select(Category).where(Category.slug == category_slugs[0]))
    while cat is not None:
        pins = get_pins(db, str(cat.id))
        if pins:
            return pins
        cat = db.get(Category, cat.parent_id) if cat.parent_id else None
    return []
