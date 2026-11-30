"""Admin → Brand → Logo: find it on the brand's website, pick one, upload, or remove."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.admin.deps import audit, editor
from app.db.session import get_db
from app.models import Brand, BrandSource, User
from app.services import brand_logo

router = APIRouter(prefix="/brands/{brand_id}/logo", tags=["admin: brand logo"])


def _brand(db: Session, brand_id: uuid.UUID) -> Brand:
    brand = db.get(Brand, brand_id)
    if brand is None or brand.deleted_at is not None:
        raise HTTPException(404, "Brand not found")
    return brand


def _site(db: Session, brand: Brand) -> str | None:
    if brand.website_url:
        return brand.website_url
    url = db.scalar(select(BrandSource.source_url).where(BrandSource.brand_id == brand.id).limit(1))
    if not url:
        return None
    from urllib.parse import urlsplit

    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}/"


def _set(db: Session, brand: Brand, user: User, url: str | None, how: str) -> dict:
    before = brand.logo_url
    brand.logo_url = url
    audit(db, user, "brand.logo", "brand", brand.id, {"logo_url": [before, url], "how": how})
    db.commit()
    return {"logo_url": brand.logo_url}


@router.post("/find")
def find_logo(
    brand_id: uuid.UUID, db: Session = Depends(get_db), _: User = Depends(editor)
) -> dict:
    brand = _brand(db, brand_id)
    site = _site(db, brand)
    if not site:
        raise HTTPException(422, "Add the brand's website (or a store link) first.")
    try:
        found = brand_logo.find_candidates(site)
    except brand_logo.LogoError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {"website": site, "candidates": found}


class UseIn(BaseModel):
    url: str = Field(pattern=r"^https?://", max_length=2000)


@router.post("/use")
def use_logo(
    brand_id: uuid.UUID, body: UseIn, db: Session = Depends(get_db), user: User = Depends(editor)
) -> dict:
    brand = _brand(db, brand_id)
    try:
        url = brand_logo.save_from_url(brand.id, body.url)
    except brand_logo.LogoError as exc:
        raise HTTPException(422, str(exc)) from exc
    return _set(db, brand, user, url, "website")


@router.post("/upload")
def upload_logo(
    brand_id: uuid.UUID,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(editor),
) -> dict:
    brand = _brand(db, brand_id)
    try:
        url = brand_logo.save_upload(
            brand.id, file.file.read(brand_logo.MAX_BYTES + 1), file.filename
        )
    except brand_logo.LogoError as exc:
        raise HTTPException(422, str(exc)) from exc
    return _set(db, brand, user, url, "upload")


@router.delete("")
def remove_logo(
    brand_id: uuid.UUID, db: Session = Depends(get_db), user: User = Depends(editor)
) -> dict:
    brand = _brand(db, brand_id)
    brand_logo.remove_files(brand.id)
    return _set(db, brand, user, None, "removed")
