"""Admin → Prices & stock: refresh from stores, the changes feed, quick per-size editing."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.admin import schemas as s
from app.api.admin.deps import admin, audit, editor, viewer
from app.db.session import get_db
from app.models import Brand, CrawlJob, PriceHistory, Product, ProductVariant, User
from app.schemas import Page
from app.services import sync

router = APIRouter(prefix="/updates", tags=["admin: prices & stock"])


# ---------- refresh ----------


@router.get("/status")
def status(db: Session = Depends(get_db), _: User = Depends(viewer)) -> dict:
    sources = sync.refreshable_sources(db)
    last_jobs = {}
    if sources:
        rows = db.execute(
            select(CrawlJob.source_id, CrawlJob.status, CrawlJob.finished_at, CrawlJob.stats)
            .where(CrawlJob.source_id.in_([x.id for x in sources]))
            .order_by(CrawlJob.source_id, CrawlJob.created_at.desc())
            .distinct(CrawlJob.source_id)
        ).all()
        last_jobs = {r.source_id: r for r in rows}
    nxt = sync.next_run(db)
    return {
        "settings": sync.get_settings(db),
        "next_run": nxt.isoformat() if nxt else None,
        "run": sync.state(),
        "sources": [
            {
                "source_id": str(x.id),
                "brand_id": str(x.brand_id),
                "brand_name": x.brand.name,
                "adapter": x.adapter,
                "last_checked_at": x.last_checked_at,
                "last_status": last_jobs[x.id].status if x.id in last_jobs else None,
                "last_stats": (last_jobs[x.id].stats or {}) if x.id in last_jobs else {},
            }
            for x in sources
        ],
    }


class SyncSettingsPatch(BaseModel):
    auto_enabled: bool | None = None
    hour: int | None = Field(None, ge=0, le=23)


@router.patch("/settings")
def update_settings(
    body: SyncSettingsPatch, db: Session = Depends(get_db), user: User = Depends(admin)
) -> dict:
    before = sync.get_settings(db)
    after = sync.set_settings(db, body.model_dump(exclude_none=True))
    changes = {k: [before[k], after[k]] for k in ("auto_enabled", "hour") if before[k] != after[k]}
    if changes:
        audit(db, user, "sync.settings", "sync", None, changes)
    db.commit()
    return status(db, user)


class RefreshIn(BaseModel):
    brand_id: uuid.UUID | None = None


@router.post("/refresh", status_code=202)
def refresh(body: RefreshIn, db: Session = Depends(get_db), user: User = Depends(editor)) -> dict:
    if not sync.refreshable_sources(db, body.brand_id):
        raise HTTPException(
            422, "No store sources to refresh. Add a store link on the brand first."
        )
    count = sync.start(body.brand_id, trigger="manual")
    if count is None:
        raise HTTPException(409, "A refresh is already running")
    audit(db, user, "sync.refresh", "brand" if body.brand_id else "sync", body.brand_id, None)
    db.commit()
    return {"started": True, "sources": count}


@router.post("/stop", status_code=202)
def stop(db: Session = Depends(get_db), user: User = Depends(editor)) -> dict:
    if not sync.stop():
        raise HTTPException(409, "Nothing is running")
    audit(db, user, "sync.stop", "sync", None, None)
    db.commit()
    return {"stopping": True}


# ---------- changes feed ----------

Kind = Literal[
    "price_down", "price_up", "discount_started", "discount_ended", "sold_out", "back_in_stock"
]


def _kinds(prev_price, prev_orig, prev_av, price, orig, av) -> list[str]:
    out = []
    if prev_price is not None and price is not None and price != prev_price:
        out.append("price_down" if price < prev_price else "price_up")
    was_disc = prev_orig is not None and prev_price is not None and prev_orig > prev_price
    is_disc = orig is not None and price is not None and orig > price
    if is_disc and not was_disc:
        out.append("discount_started")
    if was_disc and not is_disc:
        out.append("discount_ended")
    if av == "unavailable" and prev_av != "unavailable":
        out.append("sold_out")
    if prev_av == "unavailable" and av != "unavailable":
        out.append("back_in_stock")
    return out


@router.get("/changes")
def changes(
    days: int = Query(7, ge=1, le=90),
    brand_id: uuid.UUID | None = None,
    kind: Kind | None = None,
    limit: int = Query(200, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(viewer),
) -> dict:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    w = {"partition_by": PriceHistory.product_variant_id, "order_by": PriceHistory.recorded_at}
    h = select(
        PriceHistory.product_variant_id.label("variant_id"),
        PriceHistory.recorded_at,
        PriceHistory.price,
        PriceHistory.original_price,
        PriceHistory.availability,
        func.lag(PriceHistory.price).over(**w).label("prev_price"),
        func.lag(PriceHistory.original_price).over(**w).label("prev_orig"),
        func.lag(PriceHistory.availability).over(**w).label("prev_av"),
    ).subquery()
    stmt = (
        select(
            h,
            ProductVariant.size,
            ProductVariant.raw_color,
            Product.id.label("product_id"),
            Product.name,
            Brand.name.label("brand"),
        )
        .join(ProductVariant, ProductVariant.id == h.c.variant_id)
        .join(Product, Product.id == ProductVariant.product_id)
        .join(Brand, Brand.id == Product.brand_id)
        .where(
            h.c.recorded_at >= since,
            h.c.prev_av.is_not(None),  # the first record of a size isn't a change
            Product.deleted_at.is_(None),
            or_(
                h.c.price.is_distinct_from(h.c.prev_price),
                h.c.original_price.is_distinct_from(h.c.prev_orig),
                h.c.availability.is_distinct_from(h.c.prev_av),
            ),
        )
        .order_by(h.c.recorded_at.desc())
        .limit(2000)
    )
    if brand_id:
        stmt = stmt.where(Product.brand_id == brand_id)
    items, counts = [], dict.fromkeys(Kind.__args__, 0)
    for r in db.execute(stmt):
        kinds = _kinds(
            r.prev_price, r.prev_orig, r.prev_av, r.price, r.original_price, r.availability
        )
        if not kinds:
            continue
        for k in kinds:
            counts[k] += 1
        if kind and kind not in kinds:
            continue
        if len(items) < limit:
            items.append(
                {
                    "at": r.recorded_at,
                    "kinds": kinds,
                    "product_id": str(r.product_id),
                    "product": r.name,
                    "brand": r.brand,
                    "size": r.size,
                    "color": r.raw_color,
                    "price": [
                        str(r.prev_price) if r.prev_price is not None else None,
                        str(r.price) if r.price is not None else None,
                    ],
                    "original_price": [
                        str(r.prev_orig) if r.prev_orig is not None else None,
                        str(r.original_price) if r.original_price is not None else None,
                    ],
                    "availability": [r.prev_av, r.availability],
                }
            )
    return {"items": items, "counts": counts, "days": days}


# ---------- quick edit ----------


class EditProduct(BaseModel):
    id: uuid.UUID
    name: str
    slug: str
    status: str
    brand_id: uuid.UUID
    brand_name: str
    image_url: str | None
    variants: list[s.VariantOut]


@router.get("/products", response_model=Page[EditProduct])
def products(
    q: str | None = Query(None, max_length=100),
    brand_id: uuid.UUID | None = None,
    show: Literal["all", "sold_out", "discounted", "manual"] = "all",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=50),
    db: Session = Depends(get_db),
    _: User = Depends(viewer),
):
    where = [Product.deleted_at.is_(None), Brand.deleted_at.is_(None), Product.status != "removed"]
    if q:
        where.append(or_(Product.name.ilike(f"%{q.strip()}%"), Brand.name.ilike(f"%{q.strip()}%")))
    if brand_id:
        where.append(Product.brand_id == brand_id)
    if show == "sold_out":
        where.append(Product.variants.any(ProductVariant.availability == "unavailable"))
    elif show == "discounted":
        where.append(
            Product.variants.any(
                and_(
                    ProductVariant.original_price.is_not(None),
                    ProductVariant.original_price > ProductVariant.price,
                )
            )
        )
    elif show == "manual":
        where.append(Product.variants.any(ProductVariant.manual_override.is_(True)))
    base = select(Product).join(Brand, Brand.id == Product.brand_id).where(*where)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.scalars(
        base.options(
            selectinload(Product.variants),
            selectinload(Product.images),
            selectinload(Product.brand),
        )
        .order_by(Brand.name, Product.name)
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = []
    for p in rows:
        main = next(
            (i for i in p.images if i.image_role == "main"), p.images[0] if p.images else None
        )
        items.append(
            EditProduct(
                id=p.id,
                name=p.name,
                slug=p.slug,
                status=p.status,
                brand_id=p.brand_id,
                brand_name=p.brand.name,
                image_url=main.image_url if main else None,
                variants=[
                    s.VariantOut.model_validate(v)
                    for v in sorted(p.variants, key=lambda v: (v.raw_color or "", v.size or ""))
                ],
            )
        )
    return Page(items=items, total=total, page=page, page_size=page_size)


class BulkStock(BaseModel):
    availability: Literal["available", "unavailable"]


@router.post("/products/{product_id}/stock", response_model=EditProduct)
def set_product_stock(
    product_id: uuid.UUID,
    body: BulkStock,
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    """Mark every size of a product in stock / sold out at once (kept as a manual edit)."""
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(404, "Product not found")
    now = datetime.now(timezone.utc)
    for v in product.variants:
        if v.availability != body.availability:
            v.availability = body.availability
            v.manual_override = True
            v.last_checked_at = now
            db.add(
                PriceHistory(
                    product_variant_id=v.id,
                    product_source_id=v.product_source_id,
                    price=v.price,
                    original_price=v.original_price,
                    currency=v.currency,
                    availability=v.availability,
                )
            )
    audit(
        db,
        user,
        "product.stock",
        "product",
        product.id,
        {"availability": [None, body.availability]},
    )
    db.commit()
    db.refresh(product)
    main = next(
        (i for i in product.images if i.image_role == "main"),
        product.images[0] if product.images else None,
    )
    return EditProduct(
        id=product.id,
        name=product.name,
        slug=product.slug,
        status=product.status,
        brand_id=product.brand_id,
        brand_name=product.brand.name,
        image_url=main.image_url if main else None,
        variants=[s.VariantOut.model_validate(v) for v in product.variants],
    )
