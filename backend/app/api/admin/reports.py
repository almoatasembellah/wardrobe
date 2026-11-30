"""Monthly brand report: what Wardrobe sent a brand (store visits, top products, orders).

The numbers a partner sees when deciding to pay for placement. Months are Cairo calendar
months. Clicks are the "Go to store" redirects recorded by /api/v1/out (one client's clicks
above the per-minute limit are not counted, see api/v1/outbound.py).
"""

from __future__ import annotations

import csv
import io
import re
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.admin.deps import viewer
from app.db.session import get_db
from app.models import Brand, Order, OutboundClick, Product, User
from app.services import sponsorship

router = APIRouter(prefix="/reports", tags=["admin: reports"])
CAIRO = ZoneInfo("Africa/Cairo")
COUNTED_ORDERS = ("placed", "forwarded", "confirmed", "shipped", "delivered")
MONTH = r"^\d{4}-(0[1-9]|1[0-2])$"


def month_bounds(month: str) -> tuple[date, date, datetime, datetime]:
    """First day, last day, and the UTC-aware start/end instants of a Cairo month."""
    y, m = (int(x) for x in month.split("-"))
    first = date(y, m, 1)
    nxt = date(y + (m == 12), m % 12 + 1, 1)
    start = datetime(first.year, first.month, 1, tzinfo=CAIRO)
    end = datetime(nxt.year, nxt.month, 1, tzinfo=CAIRO)
    return first, nxt - timedelta(days=1), start, end


def _previous(month: str) -> str:
    y, m = (int(x) for x in month.split("-"))
    return f"{y - (m == 1)}-{(m - 2) % 12 + 1:02d}"


def build_report(db: Session, brand: Brand, month: str) -> dict:
    first, last, start, end = month_bounds(month)
    in_month = (
        OutboundClick.brand_id == brand.id,
        OutboundClick.clicked_at >= start,
        OutboundClick.clicked_at < end,
    )
    clicks = db.scalar(select(func.count()).where(*in_month)) or 0
    day = func.date(func.timezone("Africa/Cairo", OutboundClick.clicked_at))
    per_day = dict(db.execute(select(day, func.count()).where(*in_month).group_by(day)).all())
    days = []
    d = first
    while d <= last:
        days.append({"date": d.isoformat(), "clicks": int(per_day.get(d, 0))})
        d += timedelta(days=1)

    top = db.execute(
        select(Product.id, Product.name, Product.slug, func.count().label("n"))
        .join(OutboundClick, OutboundClick.product_id == Product.id)
        .where(*in_month)
        .group_by(Product.id)
        .order_by(func.count().desc(), Product.name)
        .limit(10)
    ).all()
    pages = db.execute(
        select(func.coalesce(OutboundClick.source_page, "unknown"), func.count())
        .where(*in_month)
        .group_by(OutboundClick.source_page)
        .order_by(func.count().desc())
        .limit(8)
    ).all()

    _, _, p_start, p_end = month_bounds(_previous(month))
    prev_clicks = (
        db.scalar(
            select(func.count()).where(
                OutboundClick.brand_id == brand.id,
                OutboundClick.clicked_at >= p_start,
                OutboundClick.clicked_at < p_end,
            )
        )
        or 0
    )

    order_rows = db.execute(
        select(Order.status, func.count(), func.coalesce(func.sum(Order.total), 0))
        .where(Order.brand_id == brand.id, Order.created_at >= start, Order.created_at < end)
        .group_by(Order.status)
    ).all()
    counted = [r for r in order_rows if r[0] in COUNTED_ORDERS]
    live = (
        db.scalar(
            select(func.count()).where(
                Product.brand_id == brand.id,
                Product.status.in_(("active", "unavailable")),
                Product.deleted_at.is_(None),
            )
        )
        or 0
    )
    return {
        "brand": {
            "id": str(brand.id),
            "name": brand.name,
            "name_ar": brand.name_ar,
            "slug": brand.slug,
        },
        "month": month,
        "from": first.isoformat(),
        "to": last.isoformat(),
        "clicks": clicks,
        "previous_month_clicks": prev_clicks,
        "days": days,
        "top_products": [
            {"id": str(pid), "name": name, "slug": slug, "clicks": n} for pid, name, slug, n in top
        ],
        "pages": [{"page": page, "clicks": n} for page, n in pages],
        "orders": {
            "count": sum(r[1] for r in counted),
            "total": str(sum((Decimal(r[2]) for r in counted), Decimal(0))),
            "currency": "EGP",
            "by_status": {r[0]: r[1] for r in order_rows},
        },
        "live_products": live,
        "sponsored": sponsorship.is_active(brand.sponsored_until, last)
        or sponsorship.is_active(brand.sponsored_until, first),
        "sponsored_until": brand.sponsored_until.isoformat() if brand.sponsored_until else None,
        "discount_code": brand.discount_code,
    }


def _brand(db: Session, brand_id: uuid.UUID) -> Brand:
    brand = db.get(Brand, brand_id)
    if brand is None:
        raise HTTPException(404, "Brand not found")
    return brand


@router.get("/brand")
def brand_report(
    brand_id: uuid.UUID,
    month: str = Query(..., pattern=MONTH),
    db: Session = Depends(get_db),
    _: User = Depends(viewer),
) -> dict:
    return build_report(db, _brand(db, brand_id), month)


@router.get("/brand.csv")
def brand_report_csv(
    brand_id: uuid.UUID,
    month: str = Query(..., pattern=MONTH),
    db: Session = Depends(get_db),
    _: User = Depends(viewer),
) -> Response:
    r = build_report(db, _brand(db, brand_id), month)
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Wardrobe brand report", r["brand"]["name"], r["month"]])
    w.writerow([])
    w.writerow(["Store visits (clicks)", r["clicks"]])
    w.writerow(["Previous month clicks", r["previous_month_clicks"]])
    w.writerow(["Orders through Wardrobe", r["orders"]["count"]])
    w.writerow(["Order value (EGP)", r["orders"]["total"]])
    w.writerow(["Live products", r["live_products"]])
    w.writerow([])
    w.writerow(["Date", "Clicks"])
    w.writerows([[d["date"], d["clicks"]] for d in r["days"]])
    w.writerow([])
    w.writerow(["Top products", "Clicks"])
    w.writerows([[p["name"], p["clicks"]] for p in r["top_products"]])
    w.writerow([])
    w.writerow(["Page on Wardrobe", "Clicks"])
    w.writerows([[p["page"], p["clicks"]] for p in r["pages"]])
    safe = re.sub(r"[^a-z0-9-]+", "-", r["brand"]["slug"].lower())
    # BOM so Excel opens Arabic product names correctly.
    return Response(
        "﻿" + buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="wardrobe-{safe}-{month}.csv"'},
    )
