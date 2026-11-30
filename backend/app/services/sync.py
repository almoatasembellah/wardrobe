"""Price & stock refresh: re-read every brand's store for the latest prices, discounts and
sold-out sizes. Runs on demand from the admin and once a night on a schedule.

Each source is refreshed with the normal import pipeline (same robots.txt rules, pacing and
review flow), one after another. Sizes staff edited by hand (manual_override) are kept.
The scheduler is a small in-process thread: with several API processes, enable it in one
(DOLABA_SCHEDULER=false in the others).
"""

from __future__ import annotations

import logging
import threading
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.collectors import pipeline
from app.collectors.registry import COLLECTORS
from app.db.session import SessionLocal
from app.models import AppSetting, Brand, BrandSource, CrawlJob

log = logging.getLogger(__name__)

KEY = "sync"
DEFAULTS: dict[str, Any] = {"auto_enabled": True, "hour": 3, "last_auto_date": None}
CAIRO = ZoneInfo("Africa/Cairo")
REFRESH_MAX_PRODUCTS = 5000  # a refresh should see the whole catalogue
CHECK_EVERY_SECONDS = 300


# ---------- settings ----------


def get_settings(db: Session) -> dict[str, Any]:
    row = db.get(AppSetting, KEY)
    return DEFAULTS | (row.value if row and isinstance(row.value, dict) else {})


def set_settings(db: Session, changes: dict[str, Any]) -> dict[str, Any]:
    data = get_settings(db) | {k: v for k, v in changes.items() if k in DEFAULTS and v is not None}
    row = db.get(AppSetting, KEY)
    if row is None:
        db.add(AppSetting(key=KEY, value=data))
    else:
        row.value = data
    return data


def next_run(db: Session, now: datetime | None = None) -> datetime | None:
    s = get_settings(db)
    if not s["auto_enabled"]:
        return None
    local = (now or datetime.now(timezone.utc)).astimezone(CAIRO)
    run = local.replace(hour=int(s["hour"]), minute=0, second=0, microsecond=0)
    if run <= local or s["last_auto_date"] == local.date().isoformat():
        run += timedelta(days=1)
    return run


# ---------- sources ----------


def refreshable_sources(db: Session, brand_id: uuid.UUID | None = None) -> list[BrandSource]:
    """Store sources a refresh can run on (CSV feeds are uploaded, not re-read)."""
    stmt = (
        select(BrandSource)
        .join(Brand, Brand.id == BrandSource.brand_id)
        .where(
            BrandSource.is_active,
            BrandSource.adapter.is_not(None),
            BrandSource.adapter != "manual_import",
            Brand.deleted_at.is_(None),
        )
        .order_by(Brand.name)
    )
    if brand_id:
        stmt = stmt.where(BrandSource.brand_id == brand_id)
    return [
        s
        for s in db.scalars(stmt)
        if s.adapter in COLLECTORS
        and s.collection_permission in COLLECTORS[s.adapter].allowed_permissions
    ]


# ---------- runs ----------

_lock = threading.Lock()
_stop = threading.Event()
_state: dict[str, Any] = {
    "running": False,
    "trigger": None,
    "started_at": None,
    "finished_at": None,
    "total": 0,
    "done": 0,
    "current": None,
    "results": [],
}


def state() -> dict[str, Any]:
    with _lock:
        return dict(_state) | {"results": list(_state["results"])}


def _run(source_ids: list[uuid.UUID], trigger: str) -> None:
    results: list[dict] = []
    try:
        for i, source_id in enumerate(source_ids):
            if _stop.is_set():
                break
            with SessionLocal() as db, db.begin():
                source = db.get(BrandSource, source_id)
                brand = db.get(Brand, source.brand_id)
                job = CrawlJob(
                    source_id=source_id,
                    job_type="refresh",
                    options={"max_products": REFRESH_MAX_PRODUCTS, "trigger": trigger},
                )
                db.add(job)
                db.flush()
                job_id, brand_name = job.id, brand.name
            with _lock:
                _state["current"] = brand_name
            try:
                pipeline.run_import(job_id)
            except Exception:  # noqa: BLE001 — one store failing must not stop the others
                log.exception("Refresh of %s failed", brand_name)
            with SessionLocal() as db:
                job = db.get(CrawlJob, job_id)
                results.append(
                    {
                        "brand": brand_name,
                        "job_id": str(job_id),
                        "status": job.status,
                        "stats": job.stats or {},
                        "error": (job.error_summary or "")[:200] or None,
                    }
                )
            with _lock:
                _state.update(done=i + 1, results=list(results))
    finally:
        with _lock:
            _state.update(
                running=False,
                current=None,
                finished_at=datetime.now(timezone.utc),
                results=list(results),
            )


def start(brand_id: uuid.UUID | None = None, trigger: str = "manual") -> int | None:
    """Start a refresh in the background. Returns the number of sources, or None if busy."""
    with SessionLocal() as db:
        ids = [s.id for s in refreshable_sources(db, brand_id)]
    with _lock:
        if _state["running"]:
            return None
        _stop.clear()
        _state.update(
            running=True,
            trigger=trigger,
            started_at=datetime.now(timezone.utc),
            finished_at=None,
            total=len(ids),
            done=0,
            current=None,
            results=[],
        )
    threading.Thread(target=_run, args=(ids, trigger), daemon=True, name="price-refresh").start()
    return len(ids)


def stop() -> bool:
    with _lock:
        if not _state["running"]:
            return False
    _stop.set()
    return True


# ---------- nightly schedule ----------

_SCHEDULE_LOCK = 0x5741_5244  # any fixed number, unique to the nightly refresh


def due(db: Session, now: datetime | None = None) -> bool:
    s = get_settings(db)
    local = (now or datetime.now(timezone.utc)).astimezone(CAIRO)
    return bool(
        s["auto_enabled"]
        and local.hour == int(s["hour"])
        and s["last_auto_date"] != local.date().isoformat()
    )


def tick(now: datetime | None = None) -> bool:
    """One scheduler check. Returns True when it started the nightly refresh."""
    with SessionLocal() as db:
        # Several API processes may run this check at the same minute: only the one that gets
        # the lock (held until commit) may start tonight's refresh.
        if (
            db.get_bind().dialect.name == "postgresql"
            and not db.execute(
                text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": _SCHEDULE_LOCK}
            ).scalar()
        ):
            return False
        if not due(db, now):
            return False
        local = (now or datetime.now(timezone.utc)).astimezone(CAIRO)
        set_settings(db, {"last_auto_date": local.date().isoformat()})
        db.commit()
    return start(trigger="schedule") is not None


def start_scheduler() -> threading.Thread:
    def loop() -> None:
        while True:
            try:
                tick()
            except Exception:  # noqa: BLE001 — keep the scheduler alive
                log.exception("Price-refresh scheduler check failed")
            threading.Event().wait(CHECK_EVERY_SECONDS)

    thread = threading.Thread(target=loop, daemon=True, name="price-refresh-scheduler")
    thread.start()
    return thread
