"""Photo-search indexing as staff control it from the admin.

- Settings (stored in app_settings): auto-index when a product goes live, and whether store
  photos (images we may only link to) are included.
- One indexing run at a time, in a background thread, with live progress and a stop button.
- Products that go live are queued and indexed right away when auto-index is on.
"""

from __future__ import annotations

import logging
import threading
import uuid
from collections.abc import Iterable
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.models import AppSetting, Product, ProductImage, ProductImageEmbedding
from app.vision import embedder as vision_embedder
from app.vision.indexer import index_images

log = logging.getLogger(__name__)

DEFAULTS: dict[str, Any] = {"auto_index": True, "include_store_photos": True}
STORE_PHOTO_PERMISSION = "link_only"
_KEY = "vision"


# ---------- settings ----------


def get_vision_settings(db: Session) -> dict[str, Any]:
    row = db.get(AppSetting, _KEY)
    return DEFAULTS | (row.value if row and isinstance(row.value, dict) else {})


def set_vision_settings(db: Session, changes: dict[str, Any]) -> dict[str, Any]:
    current = get_vision_settings(db)
    new = current | {k: bool(v) for k, v in changes.items() if k in DEFAULTS}
    row = db.get(AppSetting, _KEY)
    if row is None:
        db.add(AppSetting(key=_KEY, value=new))
    else:
        row.value = new
    return new


def embeddable_permissions(db: Session) -> list[str]:
    allowed = list(get_settings().embeddable_permission_list)
    if get_vision_settings(db)["include_store_photos"] and STORE_PHOTO_PERMISSION not in allowed:
        allowed.append(STORE_PHOTO_PERMISSION)
    return allowed


# ---------- runs ----------

_lock = threading.Lock()
_state: dict[str, Any] = {
    "running": False,
    "mode": None,
    "total": 0,
    "done": 0,
    "embedded": 0,
    "failed": 0,
    "started_at": None,
    "finished_at": None,
    "last_result": None,
    "recent_failures": [],
}
_stop = threading.Event()
_queued: set[uuid.UUID] = set()


def state() -> dict[str, Any]:
    with _lock:
        return dict(_state) | {"queued_products": len(_queued)}


def _run(mode: str, product_ids: list[uuid.UUID] | None) -> None:
    try:
        model = vision_embedder.get_embedder()
        with SessionLocal() as db:
            if mode == "rebuild":
                db.execute(
                    delete(ProductImageEmbedding).where(
                        ProductImageEmbedding.model == model.model_name
                    )
                )
                db.commit()

            def on_start(total: int) -> None:
                with _lock:
                    _state["total"] = total

            def on_progress(done: int, embedded: int, failed: int) -> None:
                with _lock:
                    _state.update(done=done, embedded=embedded, failed=failed)

            report = index_images(
                db,
                model,
                permissions=embeddable_permissions(db),
                product_ids=product_ids,
                on_start=on_start,
                on_progress=on_progress,
                should_stop=_stop.is_set,
            )
        result = {
            "embedded": report.embedded,
            "failed": len(report.failed),
            "stopped": report.stopped,
        }
        failures = [{"url": u, "error": e[:200]} for u, e in report.failed[:10]]
    except Exception as exc:  # noqa: BLE001 — shown on the dashboard, not swallowed
        log.exception("Photo-search indexing failed")
        result, failures = {"error": str(exc)[:300]}, []
    with _lock:
        _state.update(
            running=False,
            finished_at=datetime.now(timezone.utc),
            last_result=result | {"mode": mode},
            recent_failures=failures,
        )
        follow_up = list(_queued)
        _queued.clear()
    if follow_up:  # products that went live while this run was busy
        start("products", follow_up)


def start(mode: str = "missing", product_ids: Iterable[uuid.UUID] | None = None) -> bool:
    """Start a run in the background. Returns False when one is already running."""
    ids = list(product_ids) if product_ids is not None else None
    with _lock:
        if _state["running"]:
            if ids:
                _queued.update(ids)
            return False
        _stop.clear()
        _state.update(
            running=True,
            mode=mode,
            total=0,
            done=0,
            embedded=0,
            failed=0,
            started_at=datetime.now(timezone.utc),
            finished_at=None,
        )
    threading.Thread(target=_run, args=(mode, ids), daemon=True, name="photo-index").start()
    return True


def stop() -> bool:
    with _lock:
        if not _state["running"]:
            return False
    _stop.set()
    return True


def on_products_live(db: Session, product_ids: Iterable[uuid.UUID]) -> None:
    """Call after products become active: indexes their photos now if auto-index is on."""
    ids = [i for i in product_ids if i]
    if not ids or not get_vision_settings(db)["auto_index"]:
        return
    if vision_embedder._instance is None:
        return  # model not loaded in this process; the next manual run picks them up
    start("products", ids)


def on_brand_live(db: Session, brand_id: uuid.UUID) -> None:
    ids = db.scalars(
        select(Product.id).where(
            Product.brand_id == brand_id,
            Product.status == "active",
            Product.deleted_at.is_(None),
        )
    ).all()
    on_products_live(db, ids)


def coverage(db: Session) -> dict[str, int]:
    """How many photos of live products are searchable, by kind."""
    from sqlalchemy import func

    from app.models import Brand
    from app.services.catalog import PUBLIC_BRAND_STATUSES, PUBLIC_PRODUCT_STATUSES

    model = get_settings().vision_model
    embedded = (
        select(ProductImageEmbedding.product_image_id)
        .where(ProductImageEmbedding.model == model)
        .scalar_subquery()
    )
    live = (
        select(
            ProductImage.usage_permission_status,
            func.count(),
            func.count().filter(ProductImage.id.in_(embedded)),
        )
        .join(Product, Product.id == ProductImage.product_id)
        .join(Brand, Brand.id == Product.brand_id)
        .where(
            Product.status.in_(PUBLIC_PRODUCT_STATUSES),
            Product.deleted_at.is_(None),
            Brand.status.in_(PUBLIC_BRAND_STATUSES),
        )
        .group_by(ProductImage.usage_permission_status)
    )
    allowed = set(embeddable_permissions(db))
    out = {"live_images": 0, "indexed": 0, "waiting": 0, "excluded": 0, "kept_files": 0}
    for usage, total, done in db.execute(live):
        out["live_images"] += total
        out["indexed"] += done
        if usage in allowed:
            out["waiting"] += total - done
        else:
            out["excluded"] += total - done
    out["kept_files"] = (
        db.scalar(
            select(func.count())
            .select_from(ProductImage)
            .where(ProductImage.cached_path.is_not(None))
        )
        or 0
    )
    return out
