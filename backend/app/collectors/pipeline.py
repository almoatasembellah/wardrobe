"""Import pipeline: collector → normalize → validate → upsert into the catalog (spec §7.2).

    detect_source(url)      what platform a store runs on and which adapter fits
    run_import(job_id)      execute a queued CrawlJob for one brand source

Rules enforced here:
- Identity is (source, external product id): re-running updates, never duplicates (§5.5 r9).
- Raw source data is kept on product_sources; staff edits to name/description win over
  later imports (a field is only refreshed while it still equals the last source value).
- Prices: every change is appended to price_history; an unchanged price only refreshes
  last_checked_at, so the site can show it as current (§9).
- Images get the source's documented usage basis (§5.5 r8).
- Blocking validation issues skip the product; other issues open data-quality reviews.
- Products missing from a complete, successful run are marked unavailable; a failed or
  truncated run never removes anything (§7.4: preserve the last known record).
"""

from __future__ import annotations

import logging
import uuid
from collections import Counter
from collections.abc import Callable
from datetime import datetime, timezone
from urllib.parse import urlsplit

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.collectors.base import BaseCollector, CollectionNotPermitted
from app.collectors.html_parser import extract_from_html
from app.collectors.http import PoliteClient, SourceBlocked
from app.collectors.manual_import import ManualImportCollector
from app.collectors.registry import get_collector
from app.collectors.rendered import playwright_available
from app.collectors.structured_data import discover_sitemap_products, find_product_nodes
from app.collectors.types import NormalizedProduct, RawProduct, SourceRef
from app.db.session import SessionLocal
from app.models import (
    Attribute,
    AttributeOption,
    Brand,
    BrandSource,
    Category,
    Color,
    CrawlJob,
    DataQualityReview,
    PriceHistory,
    Product,
    ProductAttributeValue,
    ProductImage,
    ProductSource,
    ProductVariant,
)
from app.normalization.text import fold

log = logging.getLogger(__name__)

MAX_IMAGES_PER_PRODUCT = 10
DEFAULT_MAX_PRODUCTS = 200

# Overridable in tests (e.g. a PoliteClient with an httpx.MockTransport).
ClientFactory = Callable[[], PoliteClient]
client_factory: ClientFactory = PoliteClient


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _origin(url: str) -> str:
    parts = urlsplit(url if "://" in url else f"https://{url}")
    return f"{parts.scheme}://{parts.netloc}"


# ======================= detection =======================


def detect_source(url: str, client: PoliteClient | None = None) -> dict:
    """Probe a store's public endpoints. Read-only, a handful of polite requests."""
    origin = _origin(url)
    own_client = client is None
    client = client or client_factory()
    result: dict = {"origin": origin, "platform": "unknown", "adapter": None, "notes": []}
    try:
        result["robots_allowed"] = client.allowed(origin + "/")
        if not result["robots_allowed"]:
            result["notes"].append("robots.txt disallows crawling this site.")
            return result
        try:
            data = client.get(f"{origin}/products.json?limit=1").json()
            if isinstance(data, dict) and isinstance(data.get("products"), list):
                result.update(platform="shopify", adapter="shopify")
                result["notes"].append("Shopify store: products come from /products.json.")
                return result
        except (httpx.HTTPError, ValueError, SourceBlocked):
            pass
        try:
            items = client.get(f"{origin}/wp-json/wc/store/v1/products?per_page=1").json()
            if isinstance(items, list):
                result.update(platform="woocommerce", adapter="woocommerce")
                result["notes"].append(
                    "WooCommerce store: products come from its public Store API."
                )
                return result
        except (httpx.HTTPError, ValueError, SourceBlocked):
            pass
        homepage_ok = False
        try:
            html = client.get(origin + "/").text
            homepage_ok = True
            if "woocommerce" in html.lower():
                result["platform"] = "woocommerce"
            if find_product_nodes(html):
                result["notes"].append("Homepage has schema.org Product data.")
        except (httpx.HTTPError, SourceBlocked):
            result["notes"].append("Homepage could not be fetched.")
        sample = next(iter(discover_sitemap_products(client, origin)), None)
        if sample:
            result["sample_product_url"] = sample
            try:
                page = client.get(sample).text
            except (httpx.HTTPError, SourceBlocked):
                page = ""
            if find_product_nodes(page):
                result["adapter"] = "structured_data"
                result["notes"].append("Sitemap found: product pages are read via schema.org data.")
            elif (
                (raw := extract_from_html(page, sample))
                and raw.title
                and any(v.price for v in raw.variants)
            ):
                result["adapter"] = "html"
                result["notes"].append(
                    "Sitemap found: product pages carry microdata/OpenGraph product tags."
                )
            else:
                # The page is an empty shell until its JavaScript runs (Nuxt/Next/React shops).
                result["adapter"] = "rendered"
                result["notes"].append(
                    "Product pages build their content with JavaScript, so Wardrobe opens each one "
                    "in a headless browser and reads the finished page (about 3–5 s per product)."
                )
                if not playwright_available():
                    result["notes"].append(
                        "Install the page reader once in backend: pip install playwright, then "
                        "python -m playwright install chromium."
                    )
        elif homepage_ok:
            # No platform API and no sitemap: walk the site's own links instead.
            result["adapter"] = "html"
            result["notes"].append(
                "No sitemap: Wardrobe will follow the site's links and read product pages "
                "(schema.org, microdata or OpenGraph tags). Slower; try a small limit first."
            )
        else:
            result["notes"].append("Site unreachable — add products by hand or upload a CSV.")
    finally:
        if own_client:
            client.close()
    return result


# ======================= import =======================


class _Lookups:
    """Per-run caches for category/color/attribute ids."""

    def __init__(self, db: Session) -> None:
        self.categories = {
            c.slug: c.id for c in db.scalars(select(Category).where(Category.is_active))
        }
        self.colors = {c.name_en: c.id for c in db.scalars(select(Color))}
        self.brands: dict[str, uuid.UUID] = {}
        material = db.scalar(select(Attribute).where(Attribute.code == "material"))
        self.material_id = material.id if material else None
        self.material_options = (
            {
                o.value_key: o
                for o in db.scalars(
                    select(AttributeOption).where(AttributeOption.attribute_id == material.id)
                )
            }
            if material
            else {}
        )


def _brand_for(db: Session, look: _Lookups, default: Brand, name: str | None) -> Brand:
    """The brand a product belongs to. New brands from a multi-brand store start as
    'pending' (hidden from the site) until staff review and activate them."""
    name = (name or "").strip()
    if not name or fold(name) in (fold(default.name), fold(default.name_ar or "")):
        return default
    key = fold(name)
    if key in look.brands:
        return db.get(Brand, look.brands[key])
    found = db.scalar(
        select(Brand).where(func.lower(Brand.name) == name.lower(), Brand.deleted_at.is_(None))
    )
    if found is None:
        from app.api.admin.deps import slugify

        root = slugify(name)[:180]
        slug, n = root, 2
        while db.scalar(select(Brand.id).where(Brand.slug == slug)):
            slug, n = f"{root}-{n}", n + 1
        found = Brand(
            name=name[:200],
            slug=slug,
            status="pending",
            country_of_origin=default.country_of_origin,
            verification_method=f"listed by {default.name}",
        )
        db.add(found)
        db.flush()
    look.brands[key] = found.id
    return found


def _unique_slug(db: Session, base: str) -> str:
    from app.api.admin.deps import slugify

    root = slugify(base)[:300]
    slug, n = root, 2
    while db.scalar(select(Product.id).where(Product.slug == slug)):
        slug, n = f"{root}-{n}", n + 1
    return slug


def _variant_key(sku: str | None, size: str | None, color: str | None) -> str:
    return f"sku:{sku}" if sku else f"opt:{(size or '').lower()}|{(color or '').lower()}"


def _sync_variants(
    db: Session, product: Product, ps: ProductSource, norm: NormalizedProduct, look: _Lookups
) -> None:
    now = utcnow()
    existing = {
        _variant_key(v.sku, v.size, v.raw_color): v
        for v in product.variants
        if v.product_source_id == ps.id
    }
    seen: set[str] = set()
    for nv in norm.variants:
        key = _variant_key(nv.sku, nv.size, nv.raw_color)
        if key in seen:
            continue
        seen.add(key)
        v = existing.get(key)
        is_new = v is None
        if is_new:
            v = ProductVariant(product_id=product.id, product_source_id=ps.id)
            db.add(v)
        if not is_new and v.manual_override:
            # Staff edited this size by hand: keep their price and stock, just note the check.
            v.last_checked_at = now
            continue
        changed = is_new or (
            v.price != nv.price
            or v.original_price != nv.original_price
            or v.availability != nv.availability
            or v.currency != nv.currency
        )
        v.sku, v.size, v.raw_color = nv.sku, nv.size, nv.raw_color
        v.color_id = look.colors.get(nv.color_name) if nv.color_name else None
        v.price, v.original_price = nv.price, nv.original_price
        v.currency, v.availability = nv.currency, nv.availability
        v.last_checked_at = now
        if changed:
            db.flush()
            db.add(
                PriceHistory(
                    product_variant_id=v.id,
                    product_source_id=ps.id,
                    price=v.price,
                    original_price=v.original_price,
                    currency=v.currency,
                    availability=v.availability,
                )
            )
    # Variants the store no longer lists are kept (history) but marked unavailable.
    for key, v in existing.items():
        if key not in seen and v.availability != "unavailable" and not v.manual_override:
            v.availability = "unavailable"
            v.last_checked_at = now
            db.flush()
            db.add(
                PriceHistory(
                    product_variant_id=v.id,
                    product_source_id=ps.id,
                    price=v.price,
                    original_price=v.original_price,
                    currency=v.currency,
                    availability="unavailable",
                )
            )


def _sync_images(db: Session, product: Product, source: BrandSource, urls: list[str]) -> None:
    have = {i.image_url for i in product.images}
    has_main = any(i.image_role == "main" for i in product.images)
    order = len(product.images)
    for url in urls[:MAX_IMAGES_PER_PRODUCT]:
        if url in have:
            continue
        db.add(
            ProductImage(
                product_id=product.id,
                source_id=source.id,
                image_url=url,
                image_role="gallery" if has_main else "main",
                sort_order=order,
                # No brand agreement → images may only be linked, never processed.
                usage_permission_status=(
                    "link_only"
                    if source.collection_permission == "public_web"
                    else source.image_usage_basis
                ),
            )
        )
        has_main, order = True, order + 1


def _sync_material(
    db: Session, product: Product, source: BrandSource, norm: NormalizedProduct, look: _Lookups
) -> None:
    if not look.material_id:
        return
    values = [a for a in norm.attributes if a.code == "material"]
    current = [a for a in product.attribute_values if a.attribute_id == look.material_id]
    if any(a.verification_status != "extracted" for a in current):
        return  # staff-reviewed or brand-verified material wins
    for a in current:
        if a.source_id == source.id:
            db.delete(a)
    for a in values:
        option = look.material_options.get(a.option_key)
        if option:
            db.add(
                ProductAttributeValue(
                    product_id=product.id,
                    attribute_id=look.material_id,
                    option_id=option.id,
                    raw_value=a.raw_value[:500],
                    confidence=a.confidence,
                    verification_status="extracted",
                    source_id=source.id,
                )
            )


def _open_quality_reviews(db: Session, product: Product, issues, url: str) -> None:
    open_types = set(
        db.scalars(
            select(DataQualityReview.issue_type).where(
                DataQualityReview.product_id == product.id,
                DataQualityReview.status.in_(("open", "in_progress")),
            )
        )
    )
    for issue in issues:
        if issue.issue_type in open_types:
            continue
        open_types.add(issue.issue_type)
        db.add(
            DataQualityReview(
                product_id=product.id,
                issue_type=issue.issue_type,
                severity=issue.severity,
                details={"message": issue.message, "source_url": url},
            )
        )


def upsert_product(
    db: Session,
    source: BrandSource,
    brand: Brand,
    collector: BaseCollector,
    raw: RawProduct,
    look: _Lookups,
    publish: bool,
) -> str:
    """Write one collected product. Returns created / updated / unchanged / skipped."""
    norm = collector.normalize_product(raw)
    issues = collector.validate_product(norm)
    blocking = [i for i in issues if i.blocking]
    if blocking:
        raise ValueError("; ".join(i.message for i in blocking))

    now = utcnow()
    ps = db.scalar(
        select(ProductSource).where(
            ProductSource.source_id == source.id,
            ProductSource.external_product_id == raw.external_id[:200],
        )
    )
    if ps is not None and ps.source_hash == norm.source_hash:
        ps.last_seen_at = ps.last_checked_at = now
        for v in ps.product.variants:
            if v.product_source_id == ps.id:
                v.last_checked_at = now  # price confirmed still current
        return "unchanged"

    category_id = look.categories.get(norm.category_slug) if norm.category_slug else None
    if ps is None:
        # Multi-brand stores: file the product under the brand the page names.
        brand = _brand_for(db, look, brand, raw.brand_name)
        product = Product(
            brand_id=brand.id,
            category_id=category_id,
            name=norm.name[:300],
            description=norm.description,
            gender=norm.gender,
            slug=_unique_slug(db, f"{brand.slug}-{norm.name}"),
            # Imported products wait for review unless the run was started with publish.
            status="active" if publish else "review",
        )
        db.add(product)
        db.flush()
        ps = ProductSource(
            product_id=product.id,
            brand_id=brand.id,
            source_id=source.id,
            external_product_id=raw.external_id[:200],
            first_seen_at=now,
        )
        db.add(ps)
        outcome = "created"
    else:
        product = ps.product
        if product.name == ps.source_title:
            product.name = norm.name[:300]
        if product.description == ps.source_description:
            product.description = norm.description
        if product.category_id is None:
            product.category_id = category_id
        if product.gender is None:
            product.gender = norm.gender
        outcome = "updated"

    ps.product_url = raw.url
    ps.canonical_url = raw.canonical_url
    ps.source_title = norm.name[:300]
    ps.source_description = norm.description
    ps.raw_payload = raw.payload or None
    ps.source_hash = norm.source_hash
    ps.last_seen_at = ps.last_checked_at = now
    db.flush()
    db.refresh(product, ["variants", "images", "attribute_values"])

    _sync_variants(db, product, ps, norm, look)
    _sync_images(db, product, source, norm.images)
    _sync_material(db, product, source, norm, look)
    if product.status == "unavailable" and any(
        v.availability == "available" for v in norm.variants
    ):
        product.status = "active"
    _open_quality_reviews(db, product, issues, raw.url)
    return outcome


def build_collector(
    source: BrandSource, client: PoliteClient, options: dict | None = None
) -> BaseCollector:
    if not source.adapter:
        raise CollectionNotPermitted("No adapter set for this source — run Detect first.")
    ref = SourceRef(
        id=str(source.id),
        brand_id=str(source.brand_id),
        source_url=_origin(source.source_url) if "://" in source.source_url else source.source_url,
        collection_permission=source.collection_permission,
        platform=source.platform,
    )
    if source.adapter == "manual_import":
        csv_path = (options or {}).get("csv_path")
        if not csv_path:
            raise CollectionNotPermitted("Upload a CSV file to import into this source.")
        return ManualImportCollector(ref, csv_path, evidence="feed")
    return get_collector(source.adapter)(ref, client=client)


# Extra caution for sources without a brand agreement (temporary "public_web" mode).
PUBLIC_WEB_MIN_INTERVAL = 3.0


def run_import(job_id: uuid.UUID) -> None:
    """Execute a queued import job. Safe to call from a background thread."""
    with SessionLocal() as db:
        job = db.get(CrawlJob, job_id)
        if job is None or job.status != "queued":
            return
        source = db.get(BrandSource, job.source_id)
        brand = db.get(Brand, source.brand_id)
        options = job.options or {}
        max_products = int(options.get("max_products", DEFAULT_MAX_PRODUCTS))
        public_web = source.collection_permission == "public_web"
        # Without a brand agreement, everything is reviewed by staff before going live.
        publish = bool(options.get("publish", False)) and not public_web
        started = utcnow()
        job.status, job.started_at = "running", started
        db.commit()

        stats: Counter[str] = Counter()
        errors: list[str] = []
        truncated = False
        status = "succeeded"
        client = client_factory()
        if public_web:
            client.min_interval = max(client.min_interval, PUBLIC_WEB_MIN_INTERVAL)
        try:
            collector = build_collector(source, client, options)
            look = _Lookups(db)
            for raw in collector.iter_raw_products():
                if stats["seen"] >= max_products:
                    truncated = True
                    break
                stats["seen"] += 1
                try:
                    stats[upsert_product(db, source, brand, collector, raw, look, publish)] += 1
                    db.commit()
                except Exception as exc:  # noqa: BLE001 — one bad product must not stop the run
                    db.rollback()
                    stats["skipped"] += 1
                    errors.append(f"{raw.url}: {exc}"[:300])
                    log.warning("Import skipped %s: %s", raw.url, exc)
                job = db.get(CrawlJob, job_id)
                job.products_discovered = stats["seen"]
                job.products_processed = stats["created"] + stats["updated"] + stats["unchanged"]
                job.error_count = len(errors)
                db.commit()

            if errors:
                status = "partial"
            if not stats["seen"]:
                status = "failed"
                errors.insert(
                    0,
                    "No products were found on this source. If the store builds its pages with "
                    "JavaScript, press Detect again: Wardrobe will suggest the 'rendered' reader.",
                )
            # A CSV may list only part of a catalogue, so it never retires products.
            complete_listing = source.adapter != "manual_import"
            if complete_listing and not errors and not truncated and stats["seen"]:
                # Complete run: anything this source didn't list any more is unavailable.
                gone = db.scalars(
                    select(ProductSource).where(
                        ProductSource.source_id == source.id,
                        ProductSource.last_seen_at < started,
                    )
                ).all()
                for ps in gone:
                    if ps.product.status == "active":
                        ps.product.status = "unavailable"
                        stats["marked_unavailable"] += 1
        except (CollectionNotPermitted, SourceBlocked) as exc:
            db.rollback()
            status = "failed"
            errors.insert(0, str(exc))
        except Exception as exc:  # noqa: BLE001 — recorded on the job for the dashboard
            db.rollback()
            log.exception("Import job %s failed", job_id)
            status = "failed"
            errors.insert(0, f"{type(exc).__name__}: {exc}"[:300])
        finally:
            client.close()

        job = db.get(CrawlJob, job_id)
        job.status = status
        job.finished_at = utcnow()
        job.error_count = len(errors)
        job.error_summary = "\n".join(errors[:20]) or None
        job.stats = dict(stats) | {"truncated": truncated}
        source = db.get(BrandSource, job.source_id)
        source.last_checked_at = job.finished_at
        db.commit()
        if publish and (stats["created"] or stats["updated"]):
            # Published straight away: make the new photos searchable now (if auto-index is on).
            from app.vision import control as vision_control

            live = db.scalars(
                select(ProductSource.product_id)
                .join(Product, Product.id == ProductSource.product_id)
                .where(ProductSource.source_id == source.id, Product.status == "active")
            ).all()
            vision_control.on_products_live(db, live)


def fail_interrupted_jobs() -> int:
    """Mark jobs left 'running' by a server restart as failed (called at API startup)."""
    with SessionLocal() as db:
        jobs = db.scalars(select(CrawlJob).where(CrawlJob.status.in_(("running", "queued")))).all()
        for job in jobs:
            job.status = "failed"
            job.finished_at = utcnow()
            job.error_summary = "Interrupted: the API restarted while this job was running."
        db.commit()
        return len(jobs)
