"""Import pipeline + admin source/product endpoints, against an in-memory fake Shopify store."""

import copy
import secrets

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from app.collectors import pipeline
from app.collectors.http import PoliteClient
from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import (
    Brand,
    BrandSource,
    CrawlJob,
    DataQualityReview,
    PriceHistory,
    Product,
    ProductImage,
    ProductSource,
    ProductVariant,
    User,
)
from app.seed import demo, seed

try:
    with engine.connect() as _c:
        _c.execute(text("SELECT options FROM crawl_jobs LIMIT 1"))
    DB_OK = True
except Exception:  # noqa: BLE001
    DB_OK = False

pytestmark = pytest.mark.skipif(not DB_OK, reason="PostgreSQL with migrations not available")

STORE = "https://fake-store.example.com"
BRAND_SLUG = "test-import-brand"
CSRF = {"X-Dolaba-Admin": "1"}
PASSWORD = secrets.token_urlsafe(16)

BASE_PRODUCTS = [
    {
        "id": 101,
        "title": "Linen Resort Shirt",
        "handle": "linen-resort-shirt",
        "body_html": "<p>100% linen, relaxed fit.</p>",
        "product_type": "Shirts",
        "tags": ["men", "linen"],
        "options": [{"name": "Size"}, {"name": "Color"}],
        "variants": [
            {"id": 1, "sku": "LRS-M-BEI", "option1": "M", "option2": "Beige", "price": "1200.00",
             "compare_at_price": "1500.00", "available": True},
            {"id": 2, "sku": "LRS-L-BEI", "option1": "L", "option2": "Beige", "price": "1200.00",
             "compare_at_price": None, "available": False},
        ],
        "images": [{"src": "https://cdn.fake-store.example.com/lrs-1.jpg"},
                   {"src": "https://cdn.fake-store.example.com/lrs-2.jpg"}],
    },
    {
        "id": 102,
        "title": "Canvas Tote Bag",
        "handle": "canvas-tote-bag",
        "body_html": "<p>Everyday tote.</p>",
        "product_type": "Bags",
        "tags": "women, canvas, tote",
        "options": [{"name": "Color"}],
        "variants": [{"id": 3, "sku": "CTB-BLK", "option1": "Black", "price": "650.00",
                      "compare_at_price": None, "available": True}],
        "images": [{"src": "https://cdn.fake-store.example.com/ctb-1.jpg"}],
    },
]  # fmt: skip


class FakeStore:
    """Serves robots.txt and Shopify's paginated /products.json from a mutable list."""

    def __init__(self) -> None:
        self.products = copy.deepcopy(BASE_PRODUCTS)
        self.robots = "User-agent: *\nAllow: /\n"

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text=self.robots)
        if request.url.path == "/products.json":
            page = int(request.url.params.get("page", "1"))
            limit = int(request.url.params.get("limit", "250"))
            chunk = self.products[(page - 1) * limit : page * limit]
            return httpx.Response(200, json={"products": chunk})
        return httpx.Response(404)

    def client(self) -> PoliteClient:
        return PoliteClient(
            min_interval_seconds=0,
            transport=httpx.MockTransport(self.handler),
            sleep=lambda _s: None,
        )


def purge_brand(slug: str) -> None:
    """Test cleanup: price_history is append-only by trigger, so lift it inside one
    transaction (other sessions are blocked by the table lock meanwhile)."""
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE price_history DISABLE TRIGGER price_history_no_update"))
        brand_id = conn.scalar(text("SELECT id FROM brands WHERE slug = :s"), {"s": slug})
        if brand_id:
            for table in ("outbound_clicks", "product_sources", "data_quality_reviews"):
                conn.execute(
                    text(f"DELETE FROM {table} WHERE product_id IN "
                         "(SELECT id FROM products WHERE brand_id = :b)"),
                    {"b": brand_id},
                )  # fmt: skip
            conn.execute(text("DELETE FROM products WHERE brand_id = :b"), {"b": brand_id})
            conn.execute(
                text("DELETE FROM crawl_jobs WHERE source_id IN "
                     "(SELECT id FROM brand_sources WHERE brand_id = :b)"),
                {"b": brand_id},
            )  # fmt: skip
            conn.execute(text("DELETE FROM brand_sources WHERE brand_id = :b"), {"b": brand_id})
            conn.execute(text("DELETE FROM brands WHERE id = :b"), {"b": brand_id})
        conn.execute(text("ALTER TABLE price_history ENABLE TRIGGER price_history_no_update"))


@pytest.fixture
def store(monkeypatch):
    fake = FakeStore()
    monkeypatch.setattr(pipeline, "client_factory", fake.client)
    return fake


@pytest.fixture(scope="module", autouse=True)
def setup_data():
    with SessionLocal() as db, db.begin():
        seed.seed_categories(db)
        seed.seed_colors(db)
        seed.seed_attributes(db)
    with SessionLocal() as db, db.begin():
        demo.load(db)
    purge_brand(BRAND_SLUG)
    with SessionLocal() as db, db.begin():
        db.add(Brand(slug=BRAND_SLUG, name="Test Import Brand", status="active"))
        db.query(User).filter(User.email == "test-importer@dolaba.test").delete()
        db.add(
            User(
                email="test-importer@dolaba.test",
                role="editor",
                password_hash=hash_password(PASSWORD),
            )
        )
    yield
    purge_brand(BRAND_SLUG)
    with SessionLocal() as db, db.begin():
        db.query(User).filter(User.email == "test-importer@dolaba.test").delete()


@pytest.fixture
def source():
    """A fresh Shopify source for each test (old products/jobs removed)."""
    with engine.begin() as conn:
        conn.execute(text("ALTER TABLE price_history DISABLE TRIGGER price_history_no_update"))
        conn.execute(
            text(
                "DELETE FROM product_sources WHERE brand_id = (SELECT id FROM brands WHERE slug=:s)"
            ),
            {"s": BRAND_SLUG},
        )
        conn.execute(
            text("DELETE FROM data_quality_reviews WHERE product_id IN "
                 "(SELECT p.id FROM products p "
                 "JOIN brands b ON b.id = p.brand_id WHERE b.slug = :s)"),
            {"s": BRAND_SLUG},
        )  # fmt: skip
        conn.execute(
            text("DELETE FROM products WHERE brand_id = (SELECT id FROM brands WHERE slug=:s)"),
            {"s": BRAND_SLUG},
        )
        conn.execute(
            text("DELETE FROM crawl_jobs WHERE source_id IN (SELECT bs.id FROM brand_sources bs "
                 "JOIN brands b ON b.id = bs.brand_id WHERE b.slug = :s)"),
            {"s": BRAND_SLUG},
        )  # fmt: skip
        conn.execute(
            text(
                "DELETE FROM brand_sources WHERE brand_id = (SELECT id FROM brands WHERE slug=:s)"
            ),
            {"s": BRAND_SLUG},
        )
        conn.execute(text("ALTER TABLE price_history ENABLE TRIGGER price_history_no_update"))
    with SessionLocal() as db, db.begin():
        brand = db.scalar(select(Brand).where(Brand.slug == BRAND_SLUG))
        src = BrandSource(
            brand_id=brand.id,
            source_type="website",
            source_url=STORE,
            collection_permission="public_structured_data",
            platform="shopify",
            adapter="shopify",
        )
        db.add(src)
        db.flush()
        return src.id


def run(source_id, **options) -> CrawlJob:
    with SessionLocal() as db, db.begin():
        job = CrawlJob(source_id=source_id, job_type="extract", options=options or None)
        db.add(job)
        db.flush()
        job_id = job.id
    pipeline.run_import(job_id)
    with SessionLocal() as db:
        return db.get(CrawlJob, job_id)


def products_of(db) -> list[Product]:
    return db.scalars(
        select(Product).join(Brand).where(Brand.slug == BRAND_SLUG).order_by(Product.name)
    ).all()


# ======================= pipeline =======================


def test_detects_shopify(store) -> None:
    result = pipeline.detect_source(STORE)
    assert (result["platform"], result["adapter"], result["robots_allowed"]) == (
        "shopify", "shopify", True,
    )  # fmt: skip


def test_detect_respects_robots(store) -> None:
    store.robots = "User-agent: *\nDisallow: /\n"
    result = pipeline.detect_source(STORE)
    assert result["robots_allowed"] is False and result["adapter"] is None


def test_first_import_creates_everything(store, source) -> None:
    job = run(source)
    assert job.status == "succeeded", job.error_summary
    assert job.stats["created"] == 2 and job.products_discovered == 2
    with SessionLocal() as db:
        shirt, tote = sorted(products_of(db), key=lambda p: p.name, reverse=True)[:2]
        assert shirt.name == "Linen Resort Shirt" and shirt.status == "review"
        assert shirt.category.slug == "shirts" and shirt.gender == "men"
        assert shirt.description == "100% linen, relaxed fit."
        prices = {v.sku: (v.price, v.original_price, v.availability) for v in shirt.variants}
        assert str(prices["LRS-M-BEI"][0]) == "1200.00" and str(prices["LRS-M-BEI"][1]) == "1500.00"
        assert prices["LRS-L-BEI"][2] == "unavailable"
        assert {v.color.name_en for v in shirt.variants} == {"Beige"}
        imgs = db.scalars(select(ProductImage).where(ProductImage.product_id == shirt.id)).all()
        assert len(imgs) == 2 and {i.usage_permission_status for i in imgs} == {"link_only"}
        assert sum(i.image_role == "main" for i in imgs) == 1
        # Tag "tote" maps to the more specific leaf category over the generic "Bags" type.
        assert tote.category.slug == "handbags"
        history = db.scalar(
            select(func.count()).select_from(PriceHistory).join(ProductVariant)
            .where(ProductVariant.product_id == shirt.id)
        )  # fmt: skip
        assert history == 2


def test_reimport_is_idempotent_and_refreshes_checks(store, source) -> None:
    run(source)
    with SessionLocal() as db:
        before_hist = db.scalar(select(func.count()).select_from(PriceHistory))
        first_check = {v.id: v.last_checked_at for p in products_of(db) for v in p.variants}
    job = run(source)
    assert job.stats.get("unchanged") == 2 and not job.stats.get("created")
    with SessionLocal() as db:
        assert len(products_of(db)) == 2
        assert db.scalar(select(func.count()).select_from(PriceHistory)) == before_hist
        assert all(
            v.last_checked_at > first_check[v.id] for p in products_of(db) for v in p.variants
        )


def test_price_change_appends_history(store, source) -> None:
    run(source)
    store.products[1]["variants"][0]["price"] = "599.00"
    job = run(source)
    assert job.stats["updated"] == 1 and job.stats["unchanged"] == 1
    with SessionLocal() as db:
        v = db.scalar(select(ProductVariant).where(ProductVariant.sku == "CTB-BLK"))
        assert str(v.price) == "599.00"
        history = db.scalars(
            select(PriceHistory.price).where(PriceHistory.product_variant_id == v.id)
            .order_by(PriceHistory.recorded_at)
        ).all()  # fmt: skip
        assert [str(p) for p in history] == ["650.00", "599.00"]


def test_staff_edits_survive_reimport(store, source) -> None:
    run(source)
    with SessionLocal() as db, db.begin():
        tote = next(p for p in products_of(db) if p.name == "Canvas Tote Bag")
        tote.name = "Canvas Tote (staff name)"
    store.products[1]["title"] = "Canvas Tote Bag NEW"
    store.products[0]["title"] = "Linen Resort Shirt NEW"
    run(source)
    with SessionLocal() as db:
        names = {p.name for p in products_of(db)}
        assert names == {"Canvas Tote (staff name)", "Linen Resort Shirt NEW"}


def test_product_gone_from_store_becomes_unavailable(store, source) -> None:
    run(source, publish=True)
    with SessionLocal() as db:
        assert {p.status for p in products_of(db)} == {"active"}
    store.products = store.products[:1]
    job = run(source)
    assert job.stats.get("marked_unavailable") == 1
    with SessionLocal() as db:
        statuses = {p.name: p.status for p in products_of(db)}
        assert statuses == {"Linen Resort Shirt": "active", "Canvas Tote Bag": "unavailable"}


def test_truncated_run_never_marks_unavailable(store, source) -> None:
    run(source, publish=True)
    # Both products are still in the store, but the run stops after one: the second
    # product simply wasn't looked at and must not be treated as gone.
    job = run(source, max_products=1)
    assert job.stats["truncated"] is True and "marked_unavailable" not in job.stats
    with SessionLocal() as db:
        assert {p.status for p in products_of(db)} == {"active"}


def test_unpermitted_source_fails_without_touching_catalog(store, source) -> None:
    with SessionLocal() as db, db.begin():
        db.get(BrandSource, source).collection_permission = "unknown"
    job = run(source)
    assert job.status == "failed" and "permission" in job.error_summary
    with SessionLocal() as db:
        assert products_of(db) == []


def test_robots_block_fails_job(store, source) -> None:
    store.robots = "User-agent: *\nDisallow: /\n"
    job = run(source)
    assert job.status == "failed" and "robots" in job.error_summary.lower()


def test_quality_reviews_opened_for_low_confidence(store, source) -> None:
    run(source)
    with SessionLocal() as db:
        tote = next(p for p in products_of(db) if p.name == "Canvas Tote Bag")
        types = set(
            db.scalars(
                select(DataQualityReview.issue_type).where(DataQualityReview.product_id == tote.id)
            )
        )
        assert "low_confidence" in types  # material inferred from tags only


# ======================= admin endpoints =======================


def signed_in() -> TestClient:
    client = TestClient(app)
    r = client.post(
        "/api/v1/admin/auth/login",
        json={"email": "test-importer@dolaba.test", "password": PASSWORD},
    )
    assert r.status_code == 200, r.text
    return client


def brand_id() -> str:
    with SessionLocal() as db:
        return str(db.scalar(select(Brand.id).where(Brand.slug == BRAND_SLUG)))


def test_source_needs_confirmed_permission(source) -> None:
    client = signed_in()
    body = {"source_url": "https://other.example.com", "collection_permission": "permitted_html"}
    r = client.post(f"/api/v1/admin/brands/{brand_id()}/sources", json=body, headers=CSRF)
    assert r.status_code == 422
    r = client.post(
        f"/api/v1/admin/brands/{brand_id()}/sources",
        json=body | {"permission_confirmed": True, "adapter": "structured_data"},
        headers=CSRF,
    )
    assert r.status_code == 201
    assert "test-importer@dolaba.test" in r.json()["notes"]


def test_import_endpoint_runs_job(store, source) -> None:
    client = signed_in()
    r = client.post(
        f"/api/v1/admin/sources/{source}/import",
        json={"max_products": 50, "publish": False},
        headers=CSRF,
    )
    assert r.status_code == 202
    job = client.get(f"/api/v1/admin/crawl-jobs/{r.json()['id']}").json()
    assert job["status"] == "succeeded" and job["stats"]["created"] == 2
    assert job["brand_name"] == "Test Import Brand"
    # publish everything waiting for review in one go
    r = client.post(
        "/api/v1/admin/products/bulk-status",
        json={"brand_id": brand_id(), "from_status": "review", "to_status": "active"},
        headers=CSRF,
    )
    assert r.json() == {"updated": 2}


def test_import_refused_for_unknown_permission(source) -> None:
    with SessionLocal() as db, db.begin():
        db.get(BrandSource, source).collection_permission = "unknown"
    r = signed_in().post(f"/api/v1/admin/sources/{source}/import", json={}, headers=CSRF)
    assert r.status_code == 422


def test_create_product_manually_with_store_link(source) -> None:
    client = signed_in()
    r = client.post(
        "/api/v1/admin/products",
        json={
            "brand_id": brand_id(),
            "name": "Hand-entered Hoodie",
            "status": "active",
            "store_url": "https://fake-store.example.com/products/hoodie",
            "variants": [
                {"size": "M", "color": "كحلي", "price": "950", "original_price": "1200"},
                {"size": "L", "color": "Navy", "price": "950"},
            ],
        },
        headers=CSRF,
    )
    assert r.status_code == 201, r.text
    p = r.json()
    assert p["status"] == "active" and len(p["variants"]) == 2
    assert {v["color_name"] for v in p["variants"]} == {"Navy"}
    assert p["sources"][0]["product_url"].endswith("/hoodie")
    # Staff-entered prices are fresh checks → shown as current on the public site.
    public = TestClient(app).get(f"/api/v1/products/{p['slug']}").json()
    assert public["price"]["status"] == "current" and public["price"]["discount_percent"] == 21
    out = TestClient(app).get(f"/api/v1/out/{p['id']}", follow_redirects=False)
    assert out.headers["location"].startswith(
        "https://fake-store.example.com/products/hoodie?utm_source=wardrobe"
    )
    # add another variant later
    r = client.post(
        f"/api/v1/admin/products/{p['id']}/variants",
        json={"size": "XL", "color": "Navy", "price": "990"},
        headers=CSRF,
    )
    assert r.status_code == 201 and len(r.json()["variants"]) == 3


def test_create_product_rejects_bad_original_price(source) -> None:
    r = signed_in().post(
        "/api/v1/admin/products",
        json={
            "brand_id": brand_id(),
            "name": "Bad",
            "variants": [{"price": "500", "original_price": "100"}],
        },
        headers=CSRF,
    )
    assert r.status_code == 422
    with SessionLocal() as db:
        assert db.scalar(select(Product.id).where(Product.name == "Bad")) is None  # rolled back


def test_original_price_requires_price(source) -> None:
    with SessionLocal() as db:
        pid = db.scalar(select(Product.id).where(Product.name == "Hand-entered Hoodie"))
    if pid is None:  # created by the manual-product test; create a bare one otherwise
        r = signed_in().post(
            "/api/v1/admin/products", json={"brand_id": brand_id(), "name": "Bare"}, headers=CSRF
        )
        pid = r.json()["id"]
    r = signed_in().post(
        f"/api/v1/admin/products/{pid}/variants", json={"original_price": "449"}, headers=CSRF
    )
    assert r.status_code == 422


def test_sources_listed_with_last_job(store, source) -> None:
    run(source)
    rows = signed_in().get(f"/api/v1/admin/brands/{brand_id()}/sources").json()
    row = next(r for r in rows if r["id"] == str(source))
    assert row["last_job"]["status"] == "succeeded"


def test_product_sources_unique_per_external_id(store, source) -> None:
    run(source)
    run(source)
    with SessionLocal() as db:
        n = db.scalar(
            select(func.count()).select_from(ProductSource).where(ProductSource.source_id == source)
        )
        assert n == 2
