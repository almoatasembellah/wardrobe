"""Admin operations: overview metrics, data quality, visual index, crawl jobs, audit, users."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.api.admin import schemas as s
from app.api.admin.deps import admin, apply_changes, audit, editor, viewer
from app.core.config import get_settings
from app.core.security import hash_password
from app.db.session import get_db
from app.models import (
    AuditLog,
    Brand,
    ContactRequest,
    CrawlJob,
    DataQualityReview,
    Order,
    OutboundClick,
    Product,
    ProductImage,
    ProductImageEmbedding,
    ProductVariant,
    User,
)
from app.schemas import Page
from app.vision import control as vision_control
from app.vision import embedder as vision_embedder

router = APIRouter(tags=["admin: operations"])


def _counts(db: Session, column, *where) -> dict[str, int]:
    stmt = select(column, func.count()).where(*where).group_by(column)
    return {k: v for k, v in db.execute(stmt).all()}


@router.get("/overview")
def overview(db: Session = Depends(get_db), _: User = Depends(viewer)) -> dict:
    """Dashboard metrics (spec §8 'Dashboard Overview')."""
    now = datetime.now(timezone.utc)
    stale_before = now - timedelta(hours=get_settings().price_stale_after_hours)
    last_success = db.scalar(
        select(func.max(CrawlJob.finished_at)).where(CrawlJob.status == "succeeded")
    )
    finished = _counts(db, CrawlJob.status)
    done = sum(finished.get(k, 0) for k in ("succeeded", "partial", "failed"))
    model = get_settings().vision_model
    return {
        "brands": _counts(db, Brand.status, Brand.deleted_at.is_(None)),
        "products": _counts(db, Product.status, Product.deleted_at.is_(None)),
        "open_reviews": db.scalar(
            select(func.count()).where(DataQualityReview.status.in_(("open", "in_progress")))
        ),
        "stale_prices": db.scalar(
            select(func.count()).where(
                ProductVariant.price.is_not(None),
                or_(
                    ProductVariant.last_checked_at.is_(None),
                    ProductVariant.last_checked_at < stale_before,
                ),
            )
        ),
        "products_without_image": db.scalar(
            select(func.count())
            .select_from(Product)
            .where(Product.deleted_at.is_(None), ~Product.images.any())
        ),
        "images": {
            "total": db.scalar(select(func.count()).select_from(ProductImage)),
            "embedded": db.scalar(
                select(func.count(func.distinct(ProductImageEmbedding.product_image_id))).where(
                    ProductImageEmbedding.model == model
                )
            ),
        },
        "new_orders": db.scalar(select(func.count()).where(Order.status == "placed")),
        "new_requests": db.scalar(select(func.count()).where(ContactRequest.status == "new")),
        "clicks_7d": db.scalar(
            select(func.count()).where(OutboundClick.clicked_at >= now - timedelta(days=7))
        ),
        "collection": {
            "success_rate": round(finished.get("succeeded", 0) / done, 3) if done else None,
            "last_successful_sync": last_success,
            "jobs": finished,
        },
        "vision": {
            "model": model,
            "loaded": vision_embedder._instance is not None,
            **vision_control.state(),
        },
    }


# ---------- data quality ----------


@router.get("/quality", response_model=Page[s.QualityOut])
def list_quality(
    status: str | None = "open",
    issue_type: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(viewer),
):
    stmt = select(DataQualityReview, Product.name, Product.slug).join(
        Product, Product.id == DataQualityReview.product_id
    )
    if status:
        stmt = stmt.where(DataQualityReview.status == status)
    if issue_type:
        stmt = stmt.where(DataQualityReview.issue_type == issue_type)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(
        stmt.order_by(DataQualityReview.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    items = [
        s.QualityOut(
            id=r.id,
            product_id=r.product_id,
            product_name=name,
            product_slug=slug,
            issue_type=r.issue_type,
            severity=r.severity,
            status=r.status,
            details=r.details,
            resolution_notes=r.resolution_notes,
            created_at=r.created_at,
        )
        for r, name, slug in rows
    ]
    return Page(items=items, total=total, page=page, page_size=page_size)


@router.patch("/quality/{review_id}", status_code=204)
def update_quality(
    review_id: uuid.UUID,
    body: s.QualityPatch,
    db: Session = Depends(get_db),
    user: User = Depends(editor),
):
    review = db.get(DataQualityReview, review_id)
    if review is None:
        raise HTTPException(404, "Review not found")
    data = body.model_dump(exclude_unset=True)
    if body.status in ("resolved", "dismissed"):
        data["resolved_at"] = datetime.now(timezone.utc)
        data["assigned_to"] = user.id
    changes = apply_changes(review, data)
    audit(db, user, "quality.update", "quality_review", review.id, changes)
    db.commit()


# ---------- photo-search index ----------


class VisionSettingsPatch(BaseModel):
    auto_index: bool | None = None
    include_store_photos: bool | None = None


def _vision_status(db: Session) -> dict:
    return {
        "model": get_settings().vision_model,
        "loaded": vision_embedder._instance is not None,
        "settings": vision_control.get_vision_settings(db),
        "coverage": vision_control.coverage(db),
        "run": vision_control.state(),
    }


@router.get("/vision")
def vision_status(db: Session = Depends(get_db), _: User = Depends(viewer)) -> dict:
    return _vision_status(db)


@router.patch("/vision/settings")
def vision_settings(
    body: VisionSettingsPatch, db: Session = Depends(get_db), user: User = Depends(admin)
) -> dict:
    before = vision_control.get_vision_settings(db)
    after = vision_control.set_vision_settings(db, body.model_dump(exclude_none=True))
    changes = {k: [before[k], after[k]] for k in after if before.get(k) != after[k]}
    if changes:
        audit(db, user, "vision.settings", "vision", None, changes)
    db.commit()
    return _vision_status(db)


@router.post("/vision/reindex", status_code=202)
def reindex(
    mode: str = Query("missing", pattern="^(missing|rebuild)$"),
    db: Session = Depends(get_db),
    user: User = Depends(editor),
) -> dict:
    """missing: index photos of live products that have no vector yet.
    rebuild: drop every vector and index again (kept copies avoid re-downloading)."""
    try:
        vision_embedder.get_embedder()  # the copy already loaded in the API process
    except vision_embedder.VisionUnavailable as exc:
        raise HTTPException(503, str(exc)) from exc
    if not vision_control.start(mode):
        raise HTTPException(409, "Indexing is already running")
    audit(db, user, "vision.reindex", "vision", None, {"mode": [None, mode]})
    db.commit()
    return {"started": True, "mode": mode}


@router.post("/vision/stop", status_code=202)
def stop_reindex(db: Session = Depends(get_db), user: User = Depends(editor)) -> dict:
    if not vision_control.stop():
        raise HTTPException(409, "Nothing is running")
    audit(db, user, "vision.stop", "vision", None, None)
    db.commit()
    return {"stopping": True}


# ---------- collection ----------


@router.get("/crawl-jobs", response_model=Page[s.CrawlJobOut])
def list_crawl_jobs(
    status: str | None = None,
    brand_id: uuid.UUID | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(viewer),
):
    from app.api.admin.sources import job_out
    from app.models import BrandSource

    stmt = select(CrawlJob)
    if status:
        stmt = stmt.where(CrawlJob.status == status)
    if brand_id:
        stmt = stmt.join(BrandSource, BrandSource.id == CrawlJob.source_id).where(
            BrandSource.brand_id == brand_id
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    jobs = db.scalars(
        stmt.order_by(CrawlJob.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    return Page(items=[job_out(db, j) for j in jobs], total=total, page=page, page_size=page_size)


# ---------- audit log ----------


@router.get("/audit", response_model=Page[s.AuditOut])
def list_audit(
    entity_type: str | None = None,
    entity_id: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(admin),
):
    stmt = select(AuditLog, User.email).outerjoin(User, User.id == AuditLog.user_id)
    if entity_type:
        stmt = stmt.where(AuditLog.entity_type == entity_type)
    if entity_id:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(
        stmt.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size)
    ).all()
    items = [
        s.AuditOut(
            id=a.id,
            user_email=email,
            action=a.action,
            entity_type=a.entity_type,
            entity_id=a.entity_id,
            changes=a.changes,
            created_at=a.created_at,
        )
        for a, email in rows
    ]
    return Page(items=items, total=total, page=page, page_size=page_size)


# ---------- users (admin only) ----------


@router.get("/users", response_model=list[s.UserOut])
def list_users(db: Session = Depends(get_db), _: User = Depends(admin)):
    return db.scalars(select(User).order_by(User.created_at)).all()


@router.post("/users", response_model=s.UserOut, status_code=201)
def create_user(body: s.UserIn, db: Session = Depends(get_db), user: User = Depends(admin)):
    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(409, "A user with this email already exists")
    new = User(
        email=email,
        full_name=body.full_name,
        role=body.role,
        password_hash=hash_password(body.password),
    )
    db.add(new)
    db.flush()
    audit(
        db, user, "user.create", "user", new.id, {"email": [None, email], "role": [None, new.role]}
    )
    db.commit()
    return new


@router.patch("/users/{user_id}", response_model=s.UserOut)
def update_user(
    user_id: uuid.UUID,
    body: s.UserPatch,
    db: Session = Depends(get_db),
    user: User = Depends(admin),
):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(404, "User not found")
    data = body.model_dump(exclude_unset=True, exclude={"password"})
    if target.id == user.id and (
        data.get("is_active") is False or data.get("role", "admin") != "admin"
    ):
        raise HTTPException(422, "You can't deactivate or demote your own account")
    changes = apply_changes(target, data)
    if body.password:
        target.password_hash = hash_password(body.password)
        changes["password"] = ["***", "***"]  # never log password material
    if body.password or "role" in changes or "is_active" in changes:
        target.session_version += 1  # old sessions of this user stop working
    audit(db, user, "user.update", "user", target.id, changes)
    db.commit()
    return target
