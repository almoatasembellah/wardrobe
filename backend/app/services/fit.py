"""Fit ID: recommend the size that fits, from the shopper's body and the brand's size chart.

The shopper's measurements never leave their device except in this one request; nothing
is stored on the server.

How a size is chosen:
  1. Find the chart: the product's category, else its parent category, else brand-wide.
  2. Work out what matters for this kind of piece (tops: chest, then shoulder and length;
     trousers: waist, then hip and inseam; dresses: chest, waist, hip; shoes: foot length).
  3. For a garment-measured chart, the piece should be the body plus some room ("ease"),
     more for a loose preference, less for a slim one. A body-measured chart is compared
     directly.
  4. Each size gets a penalty: too tight counts 3× more than too loose, and the main
     measurement counts double. The lowest penalty wins among sizes in stock.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category, Product, SizeChart

FitPref = str  # "slim" | "regular" | "loose"

# Extra room (cm) a garment needs over the body, by fit preference.
EASE = {
    "chest": {"slim": 4, "regular": 8, "loose": 14},
    "waist": {"slim": 0, "regular": 2, "loose": 6},
    "hip": {"slim": 2, "regular": 5, "loose": 9},
    "shoulder": {"slim": 0, "regular": 1, "loose": 3},
    "foot_length": {"slim": 0.5, "regular": 1.0, "loose": 1.5},
}
WIDTHS = ("chest", "waist", "hip")

KIND_KEYS = {
    "top": ("chest", "shoulder", "length"),
    "bottom": ("waist", "hip", "inseam"),
    "dress": ("chest", "waist", "hip"),
    "shoes": ("foot_length",),
}
TOP = {"t-shirts", "shirts", "hoodies", "jackets", "sportswear"}
BOTTOM = {"trousers", "jeans"}
SHOES = {"shoes", "sneakers", "formal-shoes", "boots", "sandals", "heels"}


@dataclass
class Advice:
    has_chart: bool
    size: str | None = None
    in_stock: bool = True
    best_overall: str | None = None  # the best fit even if sold out
    notes: list[dict[str, Any]] = field(default_factory=list)  # per measurement: snug/good/roomy
    needs: list[str] = field(default_factory=list)  # measurements the shopper should add
    chart_basis: str | None = None


def kind_of(product: Product) -> str | None:
    cat = product.category
    slugs = {cat.slug} if cat else set()
    if cat and cat.parent_id and getattr(cat, "parent", None):
        slugs.add(cat.parent.slug)
    if slugs & SHOES:
        return "shoes"
    if "dresses" in slugs:
        return "dress"
    if slugs & BOTTOM:
        return "bottom"
    if slugs & TOP or "clothing" in slugs:
        return "top"
    return None


def chart_for(db: Session, product: Product) -> SizeChart | None:
    charts = db.scalars(select(SizeChart).where(SizeChart.brand_id == product.brand_id)).all()
    if not charts:
        return None
    by_cat = {c.category_id: c for c in charts}
    if product.category_id in by_cat:
        return by_cat[product.category_id]
    cat = db.get(Category, product.category_id) if product.category_id else None
    if cat and cat.parent_id in by_cat:
        return by_cat[cat.parent_id]
    return by_cat.get(None)


def _garment(chart: SizeChart, values: dict[str, Any], key: str) -> float | None:
    v = values.get(key)
    if v in (None, ""):
        return None
    v = float(v)
    return v * 2 if chart.half_widths and key in WIDTHS else v


def _label(diff: float) -> str:
    if diff < -1:
        return "tight"
    if diff < 1.5:
        return "snug" if diff < 0 else "good"
    if diff < 6:
        return "good"
    return "roomy"


def recommend(
    db: Session,
    product: Product,
    body: dict[str, float],
    fit: FitPref = "regular",
    available_sizes: set[str] | None = None,
) -> Advice:
    chart = chart_for(db, product)
    if chart is None:
        return Advice(has_chart=False)
    kind = kind_of(product) or "top"
    keys = [k for k in KIND_KEYS[kind] if any(k in (row or {}) for row in chart.sizes.values())]
    usable = [k for k in keys if body.get(k)]
    advice = Advice(has_chart=True, chart_basis=chart.basis)
    advice.needs = [k for k in keys if not body.get(k)]
    if not usable:
        return advice

    fit = fit if fit in ("slim", "regular", "loose") else "regular"
    scored: list[tuple[float, str, list[dict[str, Any]]]] = []
    order = chart.size_order or list(chart.sizes)
    for size in order:
        values = chart.sizes.get(size) or {}
        penalty, notes, counted = 0.0, [], 0
        for i, key in enumerate(usable):
            garment = _garment(chart, values, key)
            if garment is None:
                continue
            target = float(body[key])
            if chart.basis == "garment" and key in EASE:
                target += EASE[key][fit]
            diff = garment - target
            weight = 2.0 if i == 0 else 1.0
            penalty += weight * (3 * -diff if diff < 0 else diff)
            notes.append({"measure": key, "diff_cm": round(diff, 1), "fit": _label(diff)})
            counted += 1
        if counted:
            scored.append((penalty, size, notes))
    if not scored:
        return advice

    scored.sort(key=lambda t: t[0])
    advice.best_overall = scored[0][1]
    stock = {s.upper() for s in available_sizes} if available_sizes is not None else None
    for _, size, notes in scored:
        if stock is None or size.upper() in stock:
            advice.size, advice.notes = size, notes
            advice.in_stock = True
            return advice
    advice.size, advice.notes, advice.in_stock = scored[0][1], scored[0][2], False
    return advice


def in_stock_sizes(product: Product) -> set[str]:
    return {v.size for v in product.variants if v.size and v.availability != "unavailable"}


def clean_body(raw: dict[str, Any]) -> dict[str, float]:
    """Keep plausible centimetre values only."""
    limits = {
        "chest": (50, 200), "waist": (40, 200), "hip": (50, 220), "shoulder": (25, 70),
        "length": (30, 150), "inseam": (40, 110), "foot_length": (12, 35),
    }  # fmt: skip
    out = {}
    for key, (lo, hi) in limits.items():
        try:
            v = float(Decimal(str(raw.get(key))))
        except (ArithmeticError, TypeError, ValueError):
            continue
        if lo <= v <= hi:
            out[key] = v
    return out
