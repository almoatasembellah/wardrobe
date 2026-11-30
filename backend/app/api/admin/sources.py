"""Brand sources (store websites/feeds) and product imports from them."""

from __future__ import annotations

import csv
import io
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.admin import schemas as s
from app.api.admin.deps import apply_changes, audit, editor, viewer
from app.collectors import pipeline
from app.db.session import get_db
from app.models import Brand, BrandSource, CrawlJob, User

router = APIRouter(tags=["admin: sources & imports"])

PERMISSION_HELP = (
    "Choose a collection permission and confirm you checked the site's terms and robots.txt "
    "(or have the brand's written OK) before Wardrobe collects from it."
)


def job_out(db: Session, job: CrawlJob) -> s.CrawlJobOut:
    out = s.CrawlJobOut.model_validate(job)
    row = db.execute(
        select(BrandSource.source_url, Brand.id, Brand.name)
        .join(Brand, Brand.id == BrandSource.brand_id)
        .where(BrandSource.id == job.source_id)
    ).first()
    if row:
        out.source_url, out.brand_id, out.brand_name = row
    return out


def _source_out(db: Session, src: BrandSource) -> s.BrandSourceOut:
    out = s.BrandSourceOut.model_validate(src)
    last = db.scalar(
        select(CrawlJob)
        .where(CrawlJob.source_id == src.id)
        .order_by(CrawlJob.created_at.desc())
        .limit(1)
    )
    out.last_job = job_out(db, last) if last else None
    return out


def _confirmation_note(user: User, permission: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    return f"Permission '{permission}' confirmed by {user.email} on {stamp}."


@router.post("/sources/detect")
def detect(body: s.DetectIn, _: User = Depends(editor)) -> dict:
    """Check robots.txt and find the store platform. A few polite, read-only requests."""
    url = body.url if "://" in body.url else f"https://{body.url}"
    try:
        return pipeline.detect_source(url)
    except Exception as exc:  # noqa: BLE001 — network failures are reported, not raised
        raise HTTPException(502, f"Could not reach {url}: {exc}") from exc


@router.get("/brands/{brand_id}/sources", response_model=list[s.BrandSourceOut])
def list_sources(brand_id: uuid.UUID, db: Session = Depends(get_db), _: User = Depends(viewer)):
    sources = db.scalars(
        select(BrandSource).where(BrandSource.brand_id == brand_id).order_by(BrandSource.created_at)
    ).all()
    return [_source_out(db, src) for src in sources]


@router.post("/brands/{brand_id}/sources", response_model=s.BrandSourceOut, status_code=201)
def create_source(
    brand_id: uuid.UUID,
    body: s.SourceIn,
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    if db.get(Brand, brand_id) is None:
        raise HTTPException(404, "Brand not found")
    if body.collection_permission in s.COLLECTING_PERMISSIONS and not body.permission_confirmed:
        raise HTTPException(422, PERMISSION_HELP)
    data = body.model_dump(exclude={"permission_confirmed"})
    src = BrandSource(brand_id=brand_id, **data)
    if body.collection_permission in s.COLLECTING_PERMISSIONS:
        src.notes = _confirmation_note(user, body.collection_permission)
    db.add(src)
    try:
        db.flush()
    except IntegrityError as exc:
        if getattr(exc.orig, "sqlstate", None) == "23505":  # unique_violation
            raise HTTPException(409, "This brand already has a source with that URL") from exc
        raise HTTPException(422, f"Invalid source: {str(exc.orig).splitlines()[0]}") from exc
    audit(db, user, "source.create", "brand_source", src.id, {"url": [None, src.source_url]})
    db.commit()
    return _source_out(db, src)


@router.patch("/sources/{source_id}", response_model=s.BrandSourceOut)
def update_source(
    source_id: uuid.UUID,
    body: s.SourcePatch,
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    src = db.get(BrandSource, source_id)
    if src is None:
        raise HTTPException(404, "Source not found")
    data = body.model_dump(exclude_unset=True, exclude={"permission_confirmed"})
    new_perm = data.get("collection_permission")
    if (
        new_perm in s.COLLECTING_PERMISSIONS
        and new_perm != src.collection_permission
        and not body.permission_confirmed
    ):
        raise HTTPException(422, PERMISSION_HELP)
    changes = apply_changes(src, data)
    if new_perm in s.COLLECTING_PERMISSIONS and "collection_permission" in changes:
        src.notes = _confirmation_note(user, new_perm)
    if changes:
        audit(db, user, "source.update", "brand_source", src.id, changes)
        db.commit()
    return _source_out(db, src)


@router.post("/sources/{source_id}/import", response_model=s.CrawlJobOut, status_code=202)
def start_import(
    source_id: uuid.UUID,
    body: s.ImportIn,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    """Queue an import and run it after the response. Poll /crawl-jobs/{id} for progress."""
    src = db.get(BrandSource, source_id)
    if src is None:
        raise HTTPException(404, "Source not found")
    if not src.is_active:
        raise HTTPException(422, "This source is deactivated")
    if src.collection_permission not in s.COLLECTING_PERMISSIONS:
        raise HTTPException(422, f"Collection is not permitted for this source. {PERMISSION_HELP}")
    if not src.adapter:
        raise HTTPException(422, "No adapter set — run Detect and save the source again")
    running = db.scalar(
        select(CrawlJob.id).where(
            CrawlJob.source_id == src.id, CrawlJob.status.in_(("queued", "running"))
        )
    )
    if running:
        raise HTTPException(409, "An import for this source is already running")
    job = CrawlJob(source_id=src.id, job_type="extract", options=body.model_dump())
    db.add(job)
    db.flush()
    audit(db, user, "source.import", "brand_source", src.id, {"options": [None, body.model_dump()]})
    db.commit()
    background.add_task(pipeline.run_import, job.id)
    return job_out(db, job)


# ---------- CSV / Excel-export upload (brand-supplied sheets, spec §7.2 priority 2 & 6) ----------

CSV_COLUMNS = [
    "external_id", "url", "title", "description", "product_type", "material", "image_urls",
    "sku", "size", "color", "price", "original_price", "currency", "availability",
]  # fmt: skip
CSV_EXAMPLE = [
    "TEE-001", "https://brand.com/products/basic-tee", "Basic Cotton Tee", "Soft everyday tee",
    "T-Shirt", "100% Cotton", "https://brand.com/img/tee-1.jpg|https://brand.com/img/tee-2.jpg",
    "TEE-001-M-BLK", "M", "Black", "450", "550", "EGP", "available",
]  # fmt: skip
IMPORT_DIR = Path(__file__).resolve().parents[3] / "data" / "imports"  # not web-served
MAX_CSV_BYTES = 10 * 1024 * 1024


@router.get("/csv-template", response_class=PlainTextResponse)
def csv_template(_: User = Depends(viewer)) -> PlainTextResponse:
    """One row per variant; rows with the same external_id form one product."""
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(CSV_COLUMNS)
    writer.writerow(CSV_EXAMPLE)
    return PlainTextResponse(
        "﻿" + buf.getvalue(),  # BOM so Excel opens Arabic text correctly
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="dolaba-products-template.csv"'},
    )


@router.post("/brands/{brand_id}/import-csv", response_model=s.CrawlJobOut, status_code=202)
def import_csv(
    brand_id: uuid.UUID,
    background: BackgroundTasks,
    file: UploadFile = File(...),
    publish: bool = Form(False),
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    """Import a CSV the brand sent (or staff prepared). Uses the brand's 'feed' source."""
    brand = db.get(Brand, brand_id)
    if brand is None or brand.deleted_at is not None:
        raise HTTPException(404, "Brand not found")
    data = file.file.read(MAX_CSV_BYTES + 1)
    if len(data) > MAX_CSV_BYTES:
        raise HTTPException(422, "CSV larger than 10 MB")
    try:
        header = next(csv.reader(io.StringIO(data.decode("utf-8-sig"))))
    except (UnicodeDecodeError, StopIteration) as exc:
        raise HTTPException(422, "Not a UTF-8 CSV file (in Excel: Save As → CSV UTF-8)") from exc
    missing = {"external_id", "url", "title", "price"} - {h.strip() for h in header}
    if missing:
        raise HTTPException(422, f"CSV is missing columns: {', '.join(sorted(missing))}")

    url = f"feed://{brand.slug}"
    src = db.scalar(
        select(BrandSource).where(BrandSource.brand_id == brand.id, BrandSource.source_url == url)
    )
    if src is None:
        src = BrandSource(
            brand_id=brand.id,
            source_type="feed",
            source_url=url,
            is_official=True,
            collection_permission="authorized_feed",
            adapter="manual_import",
            image_usage_basis="brand_feed",
            notes=_confirmation_note(user, "authorized_feed") + " (CSV supplied to Wardrobe)",
        )
        db.add(src)
        db.flush()
    IMPORT_DIR.mkdir(parents=True, exist_ok=True)
    path = IMPORT_DIR / f"{uuid.uuid4().hex}.csv"
    path.write_bytes(data)
    job = CrawlJob(
        source_id=src.id,
        job_type="extract",
        options={"csv_path": str(path), "publish": publish, "max_products": 5000,
                 "filename": file.filename},
    )  # fmt: skip
    db.add(job)
    db.flush()
    audit(db, user, "source.import_csv", "brand", brand.id, {"file": [None, file.filename]})
    db.commit()
    background.add_task(pipeline.run_import, job.id)
    return job_out(db, job)


@router.get("/crawl-jobs/{job_id}", response_model=s.CrawlJobOut)
def get_job(job_id: uuid.UUID, db: Session = Depends(get_db), _: User = Depends(viewer)):
    job = db.get(CrawlJob, job_id)
    if job is None:
        raise HTTPException(404, "Job not found")
    return job_out(db, job)
