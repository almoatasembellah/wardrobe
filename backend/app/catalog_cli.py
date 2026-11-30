"""Catalogue maintenance from the command line. Every change is written to the audit log.

    python -m app.catalog_cli add-categories          # categories.json entries missing from the DB
    python -m app.catalog_cli reclassify [--dry-run]  # fill EMPTY category/gender from store data
    python -m app.catalog_cli publish [--dry-run]     # complete products in review → live
    python -m app.catalog_cli brand-status <slug> active

`reclassify` never overwrites a value staff or an import already set: it re-reads the stored
store data (product type, title, tags) with the current word lists. `publish` only takes
products that have a category, at least one usable photo and a price; the rest stay in review
and are listed with what's missing.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.collectors.base import BaseCollector
from app.db.session import SessionLocal
from app.models import AuditLog, Brand, Category, Product, ProductSource
from app.vision import control as vision_control

SEED = Path(__file__).resolve().parent / "seed" / "data" / "categories.json"


def _audit(db: Session, action: str, entity_type: str, entity_id, changes: dict) -> None:
    db.add(
        AuditLog(
            user_id=None,  # command line: shown as "system" in the audit log
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            changes=changes,
        )
    )


def add_categories(db: Session) -> list[str]:
    """Insert categories from categories.json that the DB lacks. Existing ones (names, order
    chosen in the admin) are left exactly as they are."""
    added: list[str] = []
    by_slug = {c.slug: c for c in db.scalars(select(Category))}
    for root in json.loads(SEED.read_text(encoding="utf-8")):
        parent = by_slug.get(root["slug"])
        if parent is None:
            continue  # a missing top level is a bigger change: do it in the admin
        siblings = [c for c in by_slug.values() if c.parent_id == parent.id]
        order = max((c.sort_order for c in siblings), default=-1) + 1
        for child in root.get("children", []):
            if child["slug"] in by_slug:
                continue
            cat = Category(slug=child["slug"], name_en=child["en"], name_ar=child["ar"],
                           parent=parent, sort_order=order)  # fmt: skip
            db.add(cat)
            db.flush()
            by_slug[cat.slug] = cat
            order += 1
            added.append(cat.slug)
            _audit(db, "category.create", "category", cat.id,
                   {"slug": [None, cat.slug], "name_en": [None, cat.name_en]})  # fmt: skip
    return added


def _tags(raw: dict) -> list[str]:
    tags = raw.get("tags") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",")]
    # Stores tag every piece of a co-ord "set": as a lone tag it says nothing about the item.
    return [t for t in tags if t and t.strip().lower() not in {"set", "sets"}]


def reclassify(db: Session, statuses: tuple[str, ...]) -> dict:
    categories = {c.slug: c.id for c in db.scalars(select(Category))}
    products = db.scalars(
        select(Product)
        .where(Product.status.in_(statuses), Product.deleted_at.is_(None))
        .where((Product.category_id.is_(None)) | (Product.gender.is_(None)))
    ).all()
    sources = {
        s.product_id: s
        for s in db.scalars(
            select(ProductSource).where(ProductSource.product_id.in_([p.id for p in products]))
        )
    }
    report = {"checked": len(products), "category": 0, "gender": 0, "examples": []}
    for p in products:
        raw = (sources[p.id].raw_payload if p.id in sources else None) or {}
        ptype, tags = raw.get("product_type"), _tags(raw)
        changes: dict[str, list] = {}
        if p.category_id is None:
            m = BaseCollector.infer_category(ptype, p.name, tags)
            if m and m.key in categories:
                p.category_id = categories[m.key]
                changes["category"] = [None, m.key]
                report["category"] += 1
        if p.gender is None:
            g = BaseCollector.infer_gender(" ".join(filter(None, [p.name, ptype, *tags])))
            if g:
                p.gender = g
                changes["gender"] = [None, g]
                report["gender"] += 1
        if changes:
            _audit(db, "product.reclassify", "product", p.id, changes)
            if len(report["examples"]) < 12:
                report["examples"].append(f"{p.name} → {changes}")
    return report


def missing(p: Product) -> list[str]:
    out = []
    if p.category_id is None:
        out.append("category")
    if not any(i.usage_permission_status != "denied" for i in p.images):
        out.append("photo")
    if not any(v.price is not None for v in p.variants):
        out.append("price")
    return out


def publish(db: Session) -> dict:
    products = db.scalars(
        select(Product)
        .where(Product.status == "review", Product.deleted_at.is_(None))
        .options(
            selectinload(Product.images),
            selectinload(Product.variants),
            selectinload(Product.brand),
        )  # fmt: skip
        .order_by(Product.name)
    ).all()
    live, kept = [], []
    for p in products:
        gaps = missing(p)
        if gaps:
            kept.append((p, gaps))
            continue
        p.status = "active"
        _audit(db, "product.publish", "product", p.id, {"status": ["review", "active"]})
        live.append(p)
    return {"published": live, "kept": kept}


def brand_status(db: Session, slug: str, status: str) -> Brand:
    brand = db.scalar(select(Brand).where(Brand.slug == slug))
    if brand is None:
        raise SystemExit(f"No brand {slug}")
    if brand.status != status:
        _audit(db, "brand.update", "brand", brand.id, {"status": [brand.status, status]})
        brand.status = status
    return brand


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.catalog_cli")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("add-categories").add_argument("--dry-run", action="store_true")
    rc = sub.add_parser("reclassify")
    rc.add_argument("--dry-run", action="store_true")
    rc.add_argument("--statuses", default="review,active,unavailable")
    sub.add_parser("publish").add_argument("--dry-run", action="store_true")
    bs = sub.add_parser("brand-status")
    bs.add_argument("slug")
    bs.add_argument("status", choices=["active", "inactive", "pending"])
    bs.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to cp1252

    with SessionLocal() as db:
        if args.cmd == "add-categories":
            print("added:", add_categories(db) or "nothing")
        elif args.cmd == "reclassify":
            r = reclassify(db, tuple(args.statuses.split(",")))
            print(f"checked {r['checked']} · category filled {r['category']} · "
                  f"gender filled {r['gender']}")  # fmt: skip
            for line in r["examples"]:
                print("  ", line)
        elif args.cmd == "publish":
            r = publish(db)
            print(f"published {len(r['published'])} · kept in review {len(r['kept'])}")
            for p, gaps in r["kept"]:
                print(f"   kept: {p.brand.name} · {p.name} · missing {', '.join(gaps)}")
        else:
            b = brand_status(db, args.slug, args.status)
            print(f"{b.name}: {b.status}")
        if args.dry_run:
            db.rollback()
            print("(dry run: nothing saved)")
            return 0
        db.commit()
        if args.cmd == "publish" and r["published"]:
            # Same hook as the admin's Publish button (indexes photos if auto-index is on and
            # the model is loaded in this process; otherwise Admin → Photo search shows them
            # as waiting).
            vision_control.on_products_live(db, [p.id for p in r["published"]])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
