"""Fit ID size advice and Build My Outfit (public).

Shopper measurements arrive with each request and are not stored: Fit ID itself lives on
the shopper's device.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, selectinload

from app.core.ratelimit import RateLimiter
from app.db.session import get_db
from app.models import Category, Product
from app.services import fit as fit_service
from app.services import outfits
from app.services.catalog import public_products

router = APIRouter(tags=["style"])

Fit = Literal["slim", "regular", "loose"]


class Body(BaseModel):
    chest: float | None = None
    waist: float | None = None
    hip: float | None = None
    shoulder: float | None = None
    inseam: float | None = None
    foot_length: float | None = None


class FitIn(BaseModel):
    slugs: list[str] = Field(min_length=1, max_length=40)
    body: Body
    fit: Fit = "regular"


FIT_LIMIT = RateLimiter(limit=60, window=60)
OUTFIT_LIMIT = RateLimiter(limit=20, window=60)


@router.post("/fit/recommend")
def recommend(body: FitIn, request: Request, db: Session = Depends(get_db)) -> dict:
    FIT_LIMIT.check(request)
    """Best size per product for this body. {slug: advice}; products without a chart say so."""
    measures = fit_service.clean_body(body.body.model_dump())
    products = db.scalars(
        public_products()
        .where(Product.slug.in_(body.slugs))
        .options(
            selectinload(Product.variants),
            selectinload(Product.category).selectinload(Category.parent),
        )
    ).all()
    out = {}
    for p in products:
        a = fit_service.recommend(db, p, measures, body.fit, fit_service.in_stock_sizes(p))
        out[p.slug] = {
            "has_chart": a.has_chart,
            "size": a.size,
            "in_stock": a.in_stock,
            "best_overall": a.best_overall,
            "notes": a.notes,
            "needs": a.needs,
            "basis": a.chart_basis,
        }
    return out


class OutfitIn(BaseModel):
    budget: Decimal = Field(gt=0, le=200000)
    occasion: Literal["casual", "work", "evening", "sport", "summer"] = "casual"
    style: Literal["minimal", "street", "classic", "sporty", "boho"] = "minimal"
    gender: Literal["men", "women"] | None = None
    body: Body | None = None
    fit: Fit = "regular"
    include_extra: bool = True


@router.post("/outfits")
def build_outfit(body: OutfitIn, request: Request, db: Session = Depends(get_db)) -> dict:
    OUTFIT_LIMIT.check(request, "Too many looks in a row. Please wait a minute.")
    measures = fit_service.clean_body(body.body.model_dump()) if body.body else None
    try:
        return outfits.build(
            db,
            budget=body.budget,
            occasion=body.occasion,
            style=body.style,
            gender=body.gender,
            body=measures or None,
            fit=body.fit,
            include_extra=body.include_extra,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
