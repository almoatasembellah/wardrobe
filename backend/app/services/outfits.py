"""Build My Outfit: a full look from different brands, in stock in the shopper's size,
within their budget.

1. Slots come from the occasion (e.g. work = shirt + trousers + shoes + an accessory).
2. Candidates: live, in-stock products of the right category and gender; when the shopper
   has a Fit ID and the brand has a size chart, the recommended size must be in stock.
3. Style match: the same fashion AI as photo search compares each product's photo with a
   description such as "minimal clean neutral work shirt" (zero-shot). Without the AI,
   newest and discounted pieces are preferred instead.
4. The best combination within budget wins; using two pieces from the same brand costs a
   little, so looks mix brands. Every slot also returns alternatives to swap in.
"""

from __future__ import annotations

import itertools
import logging
import math
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import Brand, Category, Product, ProductImageEmbedding
from app.services import fit as fit_service
from app.services import orders as order_service
from app.services.catalog import PUBLIC_BRAND_STATUSES, PUBLIC_PRODUCT_STATUSES, to_card

log = logging.getLogger(__name__)

STYLES = {
    "minimal": "minimal clean neutral",
    "street": "streetwear oversized urban",
    "classic": "classic tailored smart",
    "sporty": "sporty athletic",
    "boho": "bohemian relaxed earthy",
}
OCCASIONS = {
    "casual": "casual everyday",
    "work": "office work",
    "evening": "evening party",
    "sport": "gym sport",
    "summer": "summer holiday",
}
# (slot, category slugs incl. parents, required?, noun for the AI prompt)
SLOTS: dict[str, list[tuple[str, tuple[str, ...], bool, str]]] = {
    "casual": [
        ("top", ("t-shirts", "shirts", "hoodies"), True, "top"),
        ("bottom", ("jeans", "trousers"), True, "trousers"),
        ("shoes", ("sneakers", "sandals"), True, "shoes"),
        ("extra", ("bags", "accessories"), False, "accessory"),
    ],
    "work": [
        ("top", ("shirts", "jackets"), True, "shirt"),
        ("bottom", ("trousers",), True, "trousers"),
        ("shoes", ("formal-shoes", "sneakers", "boots"), True, "shoes"),
        ("extra", ("belts", "watches", "handbags"), False, "accessory"),
    ],
    "evening_women": [
        ("dress", ("dresses",), True, "dress"),
        ("shoes", ("heels", "sandals", "formal-shoes"), True, "shoes"),
        ("extra", ("handbags", "crossbody", "jewelry"), False, "bag"),
    ],
    "evening": [
        ("top", ("shirts", "jackets"), True, "shirt"),
        ("bottom", ("trousers",), True, "trousers"),
        ("shoes", ("formal-shoes", "boots"), True, "shoes"),
        ("extra", ("watches", "belts"), False, "accessory"),
    ],
    "sport": [
        ("top", ("sportswear", "t-shirts", "hoodies"), True, "sport top"),
        ("bottom", ("sportswear", "trousers"), True, "sport pants"),
        ("shoes", ("sneakers",), True, "sneakers"),
    ],
    "summer": [
        ("top", ("t-shirts", "shirts"), True, "top"),
        ("bottom", ("trousers", "jeans"), True, "trousers"),
        ("shoes", ("sandals", "sneakers"), True, "shoes"),
        ("extra", ("sunglasses", "hats", "bags"), False, "accessory"),
    ],
}
TOP_K = 8
SAME_BRAND_PENALTY = 0.08


@dataclass
class Candidate:
    product: Product
    price: Decimal
    score: float
    size: str | None
    advice: fit_service.Advice | None
    variant_id: str | None = None


def _slots(occasion: str, gender: str | None) -> list[tuple[str, tuple[str, ...], bool, str]]:
    if occasion == "evening" and gender == "women":
        return SLOTS["evening_women"]
    return SLOTS.get(occasion, SLOTS["casual"])


def _category_ids(db: Session, slugs: tuple[str, ...]) -> set:
    cats = db.scalars(select(Category)).all()
    wanted = {c.id for c in cats if c.slug in slugs}
    # include children of a wanted parent (e.g. "bags" → handbags, crossbody...)
    return wanted | {c.id for c in cats if c.parent_id in wanted}


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=False)) / (
        (math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))) or 1.0
    )


def _text_vectors(prompts: list[str]) -> list[list[float]] | None:
    from app.vision import embedder as vision_embedder

    model = vision_embedder._instance  # only if the API already has it loaded
    if model is None:
        return None
    try:
        return model.embed_texts(prompts)
    except Exception as exc:  # noqa: BLE001 — style matching is a bonus, never a failure
        log.info("Outfit AI unavailable: %s", exc)
        return None


def _product_vectors(db: Session, product_ids: list) -> dict:
    from app.core.config import get_settings

    rows = db.execute(
        select(ProductImageEmbedding.product_id, ProductImageEmbedding.embedding).where(
            ProductImageEmbedding.product_id.in_(product_ids),
            ProductImageEmbedding.model == get_settings().vision_model,
        )
    ).all()
    out: dict = {}
    for pid, vec in rows:
        out.setdefault(pid, list(vec))  # first image is enough
    return out


def build(
    db: Session,
    *,
    budget: Decimal,
    occasion: str,
    style: str,
    gender: str | None,
    body: dict[str, float] | None = None,
    fit: str = "regular",
    include_extra: bool = True,
) -> dict:
    slots = _slots(occasion, gender)
    if not include_extra:
        slots = [s for s in slots if s[2]]
    prompts = [
        f"a {STYLES.get(style, style)} {OCCASIONS.get(occasion, occasion)} {noun}"
        + (f" for {gender}" if gender in ("men", "women") else "")
        for _, _, _, noun in slots
    ]
    text_vecs = _text_vectors(prompts)

    per_slot: dict[str, list[Candidate]] = {}
    for (slot, slugs, _required, _noun), i in zip(slots, range(len(slots)), strict=True):
        cat_ids = _category_ids(db, slugs)
        stmt = (
            select(Product)
            .join(Brand, Brand.id == Product.brand_id)
            .where(
                Product.status.in_(PUBLIC_PRODUCT_STATUSES),
                Product.deleted_at.is_(None),
                Brand.status.in_(PUBLIC_BRAND_STATUSES),
                Brand.deleted_at.is_(None),
                Product.category_id.in_(cat_ids),
            )
            .options(
                selectinload(Product.variants),
                selectinload(Product.images),
                selectinload(Product.brand),
                selectinload(Product.category).selectinload(Category.parent),
                selectinload(Product.sources),
            )
            .order_by(Product.created_at.desc())
            .limit(300)
        )
        if gender in ("men", "women"):
            stmt = stmt.where((Product.gender.in_((gender, "unisex"))) | Product.gender.is_(None))
        products = db.scalars(stmt).all()
        vectors = _product_vectors(db, [p.id for p in products]) if text_vecs else {}
        cands: list[Candidate] = []
        for rank, p in enumerate(products):
            stock = [
                v for v in p.variants if v.price is not None and v.availability != "unavailable"
            ]
            if not stock:
                continue
            advice, size = None, None
            if body and slot != "extra":
                advice = fit_service.recommend(db, p, body, fit, fit_service.in_stock_sizes(p))
                if advice.has_chart and advice.size and not advice.in_stock:
                    continue  # their size is sold out here
                size = advice.size if advice.has_chart else None
            variant = next(
                (v for v in stock if size and (v.size or "").upper() == size.upper()), stock[0]
            )
            price = Decimal(variant.price)
            if text_vecs and p.id in vectors:
                score = _cosine(text_vecs[i], vectors[p.id])
            else:
                score = 0.15 - rank * 0.0005  # newest first when the AI can't judge
            if variant.original_price and variant.original_price > variant.price:
                score += 0.01  # a small nudge for pieces on sale
            cands.append(Candidate(p, price, score, size, advice, str(variant.id)))
        cands.sort(key=lambda c: c.score, reverse=True)
        per_slot[slot] = cands

    wanted = [s[0] for s in slots if s[2]]
    optional = [s[0] for s in slots if not s[2]]
    # A slot with nothing in stock is left out (and reported), as long as a look remains.
    missing = [s for s in wanted if not per_slot.get(s)]
    required = [s for s in wanted if per_slot.get(s)]
    if len(required) < 2:
        return {
            "items": [],
            "missing": missing,
            "total": "0",
            "budget": str(budget),
            "ai": bool(text_vecs),
        }

    best: tuple[float, Decimal, tuple] | None = None
    # Only pieces that fit the budget on their own can be combined.
    pools = [[c for c in per_slot[s] if c.price <= budget][:TOP_K] for s in required]
    for combo in itertools.product(*pools):
        total = sum((c.price for c in combo), Decimal("0"))
        if total > budget:
            continue
        brands = [c.product.brand_id for c in combo]
        score = sum(c.score for c in combo) - SAME_BRAND_PENALTY * (len(brands) - len(set(brands)))
        if best is None or (score, total) > (best[0], best[1]):
            best = (score, total, combo)
    if best is None:
        cheapest = sum((min(c.price for c in per_slot[s]) for s in required), Decimal("0"))
        return {
            "items": [],
            "missing": [],
            "over_budget": True,
            "cheapest": str(cheapest),
            "total": "0",
            "budget": str(budget),
            "ai": bool(text_vecs),
        }

    chosen = dict(zip(required, best[2], strict=True))
    total = best[1]
    for slot in optional:  # add the best accessory that still fits the budget
        brands = {c.product.brand_id for c in chosen.values()}
        for c in per_slot.get(slot, [])[: TOP_K * 2]:
            if total + c.price <= budget and c.product.brand_id not in brands:
                chosen[slot], total = c, total + c.price
                break

    def card(c: Candidate) -> dict:
        data = to_card(c.product).model_dump(mode="json")
        data["outfit_price"] = str(c.price)
        data["variant_id"] = c.variant_id
        data["recommended_size"] = c.size
        data["orderable"] = order_service.orderable(db, c.product)
        data["fit_notes"] = c.advice.notes if c.advice and c.advice.has_chart else []
        return data

    order = [s[0] for s in slots]
    return {
        "items": [{"slot": s, "product": card(chosen[s])} for s in order if s in chosen],
        "alternatives": {
            s: [card(c) for c in per_slot.get(s, []) if c.product.id != chosen[s].product.id][:6]
            for s in order
            if s in chosen
        },
        "total": str(total),
        "budget": str(budget),
        "ai": bool(text_vecs),
        "missing": missing,
    }
