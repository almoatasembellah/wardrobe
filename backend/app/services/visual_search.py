"""Search the catalogue by photo: rank products by their closest image embedding.

Used by `POST /api/v1/search/image` and by the accuracy test (`python -m app.vision.evaluate`),
so both measure exactly the same ranking.

Two ways to rank, chosen by how many images are indexed for the model:
- up to EXACT_SCAN_MAX images: an exact scan of the filtered set (always correct, fast at
  that size);
- above it, with no category/brand filter: the nearest ANN_CANDIDATES images come from the
  HNSW index (pgvector iterative
  scan, so filters still return enough rows), then they're grouped per product. Results are
  approximate but the cost no longer grows with the catalogue.
"""

from __future__ import annotations

import time
import uuid
from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import and_, case, func, literal, select, text
from sqlalchemy.orm import Session, aliased

from app.models import Category, Product, ProductImageEmbedding
from app.services.catalog import CARD_LOAD, ProductFilters, apply_filters, public_products
from app.vision.embedder import Embedder
from app.vision.relevance import (
    CategoryRef,
    Detection,
    detect_category,
    similarity_cutoff,
    supports_text,
)

CUTOFF_SAMPLE = 100  # best matches inspected to find where relevance drops off
EXACT_SCAN_MAX = 20_000  # indexed images; above this the HNSW index supplies candidates
ANN_CANDIDATES = 400  # nearest images taken from the index for page 1 (more for later pages)
ANN_MAX = 1_000
# The detected category is never a hard filter: it lost the right product whenever the guess
# was wrong or the product had no category (R@10 54% with the filter vs 99% without, accuracy
# test 2026-11-30). It can nudge ranking by this bonus (taken off the distance), but on that
# test any bonus lowered R@1 (the guess is right only ~57% of the time), so it is 0 until real
# customer photos show otherwise. The site shows the guess as a "show only …" suggestion.
CATEGORY_BONUS = 0.0
_COUNT_TTL = 300.0
_counts: dict[str, tuple[float, int]] = {}


def indexed_images(db: Session, model: str) -> int:
    """How many images are embedded with this model (cached for a few minutes)."""
    hit = _counts.get(model)
    now = time.monotonic()
    if hit and now - hit[0] < _COUNT_TTL:
        return hit[1]
    n = (
        db.scalar(
            select(func.count())
            .select_from(ProductImageEmbedding)
            .where(ProductImageEmbedding.model == model)
        )
        or 0
    )
    _counts[model] = (now, n)
    return n


def category_tree_ids(db: Session, slug: str) -> list[uuid.UUID]:
    """The category and its sub-categories."""
    parent = aliased(Category)
    return list(
        db.scalars(
            select(Category.id)
            .outerjoin(parent, parent.id == Category.parent_id)
            .where((Category.slug == slug) | (parent.slug == slug))
        )
    )


def leaf_categories(db: Session) -> list[CategoryRef]:
    parent = aliased(Category)
    rows = db.execute(
        select(Category, parent)
        .join(parent, parent.id == Category.parent_id)
        .where(Category.is_active)
        .order_by(Category.sort_order)
    ).all()
    return [
        CategoryRef(c.slug, c.name_en, c.name_ar, p.slug, p.name_en, p.name_ar) for c, p in rows
    ]


def index_path(db: Session, filters: ProductFilters, model: str) -> bool:
    """Take candidates from the HNSW index? Only for a big catalogue with no category or brand
    filter (a filter already shrinks the set, so the exact scan is faster there)."""
    return (
        not filters.categories and not filters.brands and indexed_images(db, model) > EXACT_SCAN_MAX
    )


def ranked(
    db: Session,
    filters: ProductFilters,
    vector: list[float],
    model: str,
    exclude_image_ids: Iterable[uuid.UUID] = (),
    use_index: bool | None = None,
    prefer_category_ids: Iterable[uuid.UUID] = (),
    bonus: float = CATEGORY_BONUS,
    candidates: int = ANN_CANDIDATES,
):
    """(statement of (product_id, distance) grouped per product, distance column, id column).

    `use_index` forces a path (tests and benchmarks); None picks by catalogue size."""
    exclude = list(exclude_image_ids)
    dist = ProductImageEmbedding.embedding.cosine_distance(vector)
    base = apply_filters(public_products(), filters).join(
        ProductImageEmbedding,
        and_(ProductImageEmbedding.product_id == Product.id, ProductImageEmbedding.model == model),
    )
    if exclude:
        base = base.where(ProductImageEmbedding.product_image_id.not_in(exclude))
    if use_index is None:
        use_index = index_path(db, filters, model)

    prefer = list(prefer_category_ids)

    def adjusted(raw, category_col):
        if not prefer or not bonus:
            return raw
        return raw - case((category_col.in_(prefer), literal(bonus)), else_=literal(0.0))

    if not use_index:
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("SET LOCAL enable_seqscan = on"))  # undo a failed index attempt
        distance = adjusted(func.min(dist), Product.category_id).label("distance")
        stmt = base.with_only_columns(Product.id, distance).group_by(
            Product.id, Product.category_id
        )
        return stmt, distance, Product.id

    if db.get_bind().dialect.name == "postgresql":
        # Keep walking the index until enough rows pass the filters (pgvector >= 0.8).
        k = max(40, min(int(candidates), ANN_MAX))
        db.execute(text(f"SET LOCAL hnsw.ef_search = {k}"))
        db.execute(text("SET LOCAL hnsw.iterative_scan = relaxed_order"))
        # 3 KB vectors live in TOAST, so the planner underrates a full scan's cost and may
        # skip the index; the index is the whole point of this path.
        db.execute(text("SET LOCAL enable_seqscan = off"))
    # The nearest images come from the embeddings table alone, so PostgreSQL walks the HNSW
    # index; joining products here makes it fall back to a full scan. Filters become an
    # "allowed products" condition the iterative index scan checks as it goes.
    allowed = apply_filters(public_products(), filters).with_only_columns(Product.id)
    pie = ProductImageEmbedding
    near = select(pie.product_id.label("pid"), dist.label("d")).where(
        pie.model == model, pie.product_id.in_(allowed)
    )
    if exclude:
        near = near.where(pie.product_image_id.not_in(exclude))
    nearest = near.order_by(dist).limit(max(40, min(int(candidates), ANN_MAX))).subquery()
    distance = adjusted(func.min(nearest.c.d), Product.category_id).label("distance")
    stmt = (
        select(nearest.c.pid, distance)
        .join(Product, Product.id == nearest.c.pid)
        .group_by(nearest.c.pid, Product.category_id)
    )
    return stmt, distance, nearest.c.pid


@dataclass
class SearchResult:
    rows: list[tuple[uuid.UUID, float]]  # (product id, distance), best first
    total: int
    detection: Detection | None
    products: dict[uuid.UUID, Product]


def search(
    db: Session,
    embedder: Embedder,
    vector: list[float],
    filters: ProductFilters,
    auto_category: bool = True,
    page: int = 1,
    page_size: int = 24,
    exclude_image_ids: Iterable[uuid.UUID] = (),
    load_products: bool = True,
    bonus: float | None = None,
) -> SearchResult:
    exclude = list(exclude_image_ids)
    bonus = CATEGORY_BONUS if bonus is None else bonus
    calibrated = supports_text(embedder)  # real vision-language model, not a test stub
    model = embedder.model_name

    detection = None
    prefer: list[uuid.UUID] = []
    if auto_category and not filters.categories:
        detection = detect_category(embedder, vector, leaf_categories(db))
        if detection:
            prefer = category_tree_ids(db, detection.slug)

    # enough nearest images for the requested page (products have several photos each)
    k = max(ANN_CANDIDATES, page * page_size * 10)
    wanted = page * page_size

    def rank_page(use_index: bool) -> tuple[int, list[tuple[uuid.UUID, float]]] | None:
        stmt, distance, pid = ranked(
            db, filters, vector, model, exclude, use_index=use_index,
            prefer_category_ids=prefer, bonus=bonus, candidates=k,
        )  # fmt: skip
        if use_index:
            found = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
            if found < wanted:
                return None  # the index ran out (e.g. neighbours all hidden): scan exactly
        best = db.execute(stmt.order_by(distance).limit(1)).first()
        if best is not None and calibrated:
            top = db.execute(stmt.order_by(distance).limit(CUTOFF_SAMPLE)).all()
            keep_from = similarity_cutoff([1 - float(d) for _, d in top])
            stmt = stmt.having(distance <= 1 - keep_from + 1e-9)
        total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = [
            (r[0], float(r[1]))
            for r in db.execute(
                stmt.order_by(distance, pid).offset((page - 1) * page_size).limit(page_size)
            ).all()
        ]
        return total, rows

    use_index = index_path(db, filters, model)
    out = rank_page(True) if use_index else None
    total, rows = out if out is not None else rank_page(False)  # type: ignore[misc]
    if use_index and db.get_bind().dialect.name == "postgresql":
        db.execute(text("SET LOCAL enable_seqscan = on"))  # back to normal for the rest
    products: dict[uuid.UUID, Product] = {}
    if load_products and rows:
        products = {
            p.id: p
            for p in db.scalars(
                select(Product).where(Product.id.in_([r[0] for r in rows])).options(*CARD_LOAD)
            ).unique()
        }
    return SearchResult(rows, total, detection, products)
