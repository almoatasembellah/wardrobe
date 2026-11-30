"""Admin: brand size charts (the measurements behind each size), used by Fit ID."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.admin.deps import audit, editor, viewer
from app.db.session import get_db
from app.models import Brand, Category, SizeChart, User
from app.models.fit import MEASURE_KEYS

router = APIRouter(tags=["admin: size charts"])

Basis = Literal["garment", "body"]


class ChartIn(BaseModel):
    category_id: uuid.UUID | None = None
    name: str | None = Field(None, max_length=120)
    basis: Basis = "garment"
    half_widths: bool = False
    sizes: dict[str, dict[str, float | None]] = Field(min_length=1, max_length=30)
    size_order: list[str] | None = None

    @field_validator("sizes")
    @classmethod
    def _check(cls, sizes: dict) -> dict:
        clean: dict[str, dict[str, float]] = {}
        for size, values in sizes.items():
            label = size.strip()[:20]
            if not label:
                raise ValueError("Every row needs a size name")
            row = {}
            for key, value in (values or {}).items():
                if key not in MEASURE_KEYS:
                    raise ValueError(f"Unknown measurement '{key}'")
                if value in (None, ""):
                    continue
                if not 1 <= float(value) <= 300:
                    raise ValueError(f"{label} {key}: enter centimetres between 1 and 300")
                row[key] = float(value)
            if not row:
                raise ValueError(f"Size {label} has no measurements")
            clean[label] = row
        return clean


class ChartOut(BaseModel):
    id: uuid.UUID
    brand_id: uuid.UUID
    category_id: uuid.UUID | None
    category_name: str | None
    name: str | None
    basis: str
    half_widths: bool
    sizes: dict
    size_order: list[str]
    updated_at: datetime


def _out(db: Session, c: SizeChart) -> ChartOut:
    cat = db.get(Category, c.category_id) if c.category_id else None
    return ChartOut(
        id=c.id,
        brand_id=c.brand_id,
        category_id=c.category_id,
        category_name=cat.name_en if cat else None,
        name=c.name,
        basis=c.basis,
        half_widths=c.half_widths,
        sizes=c.sizes,
        size_order=c.size_order or list(c.sizes),
        updated_at=c.updated_at,
    )


def _brand(db: Session, brand_id: uuid.UUID) -> Brand:
    brand = db.get(Brand, brand_id)
    if brand is None or brand.deleted_at is not None:
        raise HTTPException(404, "Brand not found")
    return brand


def _clash(db: Session, brand_id, category_id, exclude=None) -> None:
    stmt = select(SizeChart.id).where(
        SizeChart.brand_id == brand_id,
        SizeChart.category_id.is_(None)
        if category_id is None
        else SizeChart.category_id == category_id,
    )
    if exclude:
        stmt = stmt.where(SizeChart.id != exclude)
    if db.scalar(stmt):
        raise HTTPException(
            409, "This brand already has a chart for that category. Edit it instead."
        )


@router.get("/brands/{brand_id}/size-charts", response_model=list[ChartOut])
def list_charts(brand_id: uuid.UUID, db: Session = Depends(get_db), _: User = Depends(viewer)):
    _brand(db, brand_id)
    charts = db.scalars(select(SizeChart).where(SizeChart.brand_id == brand_id)).all()
    return [_out(db, c) for c in charts]


@router.post("/brands/{brand_id}/size-charts", response_model=ChartOut, status_code=201)
def create_chart(
    brand_id: uuid.UUID, body: ChartIn, db: Session = Depends(get_db), user: User = Depends(editor)
):
    _brand(db, brand_id)
    if body.category_id and db.get(Category, body.category_id) is None:
        raise HTTPException(422, "Unknown category")
    _clash(db, brand_id, body.category_id)
    chart = SizeChart(
        brand_id=brand_id,
        category_id=body.category_id,
        name=body.name,
        basis=body.basis,
        half_widths=body.half_widths,
        sizes=body.sizes,
        size_order=body.size_order or list(body.sizes),
    )
    db.add(chart)
    db.flush()
    audit(db, user, "size_chart.create", "brand", brand_id, {"sizes": [None, list(body.sizes)]})
    db.commit()
    return _out(db, chart)


@router.patch("/size-charts/{chart_id}", response_model=ChartOut)
def update_chart(
    chart_id: uuid.UUID, body: ChartIn, db: Session = Depends(get_db), user: User = Depends(editor)
):
    chart = db.get(SizeChart, chart_id)
    if chart is None:
        raise HTTPException(404, "Size chart not found")
    _clash(db, chart.brand_id, body.category_id, exclude=chart.id)
    chart.category_id, chart.name, chart.basis = body.category_id, body.name, body.basis
    chart.half_widths, chart.sizes = body.half_widths, body.sizes
    chart.size_order = body.size_order or list(body.sizes)
    audit(
        db, user, "size_chart.update", "brand", chart.brand_id, {"sizes": [None, list(body.sizes)]}
    )
    db.commit()
    return _out(db, chart)


@router.delete("/size-charts/{chart_id}", status_code=204)
def delete_chart(chart_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(editor)):
    chart = db.get(SizeChart, chart_id)
    if chart is None:
        raise HTTPException(404, "Size chart not found")
    audit(db, user, "size_chart.delete", "brand", chart.brand_id, None)
    db.delete(chart)
    db.commit()


TEMPLATE = (
    "size,"
    + ",".join(MEASURE_KEYS)
    + "\nS,96,80,96,44,70,,\nM,102,86,102,46,72,,\nL,108,92,108,48,74,,\n"
)


@router.get("/size-charts/template.csv", response_class=PlainTextResponse)
def template(_: User = Depends(viewer)) -> PlainTextResponse:
    return PlainTextResponse(
        TEMPLATE,
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="dolaba-size-chart.csv"'},
    )


@router.post("/brands/{brand_id}/size-charts/csv", response_model=ChartOut, status_code=201)
def upload_chart(
    brand_id: uuid.UUID,
    file: UploadFile = File(...),
    category_id: str = Form(""),
    basis: Basis = Form("garment"),
    half_widths: bool = Form(False),
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    """One row per size: size,chest,waist,hip,shoulder,length,inseam,foot_length (cm).
    Replaces the chart for that category if one exists."""
    _brand(db, brand_id)
    raw = file.file.read(200_000).decode("utf-8-sig", errors="replace")
    sizes: dict[str, dict] = {}
    for row in csv.DictReader(io.StringIO(raw)):
        label = (row.get("size") or "").strip()
        if label:
            sizes[label] = {k: row.get(k) for k in MEASURE_KEYS if (row.get(k) or "").strip()}
    try:
        body = ChartIn(
            category_id=uuid.UUID(category_id) if category_id else None,
            basis=basis,
            half_widths=half_widths,
            sizes=sizes,
            size_order=list(sizes),
        )
    except ValueError as exc:
        raise HTTPException(422, f"CSV problem: {exc}") from exc
    existing = db.scalar(
        select(SizeChart).where(
            SizeChart.brand_id == brand_id,
            SizeChart.category_id.is_(None)
            if body.category_id is None
            else SizeChart.category_id == body.category_id,
        )
    )
    if existing:
        return update_chart(existing.id, body, db, user)
    return create_chart(brand_id, body, db, user)
