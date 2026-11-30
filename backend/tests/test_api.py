"""Integration tests against the local PostgreSQL with seed + demo data.

Skipped automatically when the database is unreachable.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text

from app.db.session import SessionLocal, engine
from app.main import app
from app.models import OutboundClick
from app.seed import demo, seed

try:
    with engine.connect() as _c:
        _c.execute(text("SELECT 1 FROM brands LIMIT 1"))
    DB_OK = True
except Exception:  # noqa: BLE001
    DB_OK = False

pytestmark = pytest.mark.skipif(not DB_OK, reason="PostgreSQL not available / not migrated")


@pytest.fixture(scope="module")
def client() -> TestClient:
    with SessionLocal() as db, db.begin():
        seed.seed_categories(db)
        seed.seed_colors(db)
        seed.seed_attributes(db)
    with SessionLocal() as db, db.begin():
        demo.load(db)
    return TestClient(app)


def slugs(resp) -> set[str]:
    return {p["slug"] for p in resp.json()["items"]}


def test_health(client: TestClient) -> None:
    assert client.get("/health").json()["status"] == "ok"


def test_category_tree(client: TestClient) -> None:
    tree = client.get("/api/v1/categories").json()
    assert [c["slug"] for c in tree] == ["clothing", "shoes", "bags", "accessories"]
    assert len(tree[0]["children"]) == 15


def test_brands_list_and_detail(client: TestClient) -> None:
    brands = client.get("/api/v1/brands", params={"q": "Qahira"}).json()
    assert brands["items"][0]["active_product_count"] == 4
    detail = client.get("/api/v1/brands/demo-qahira-leather").json()
    assert detail["country_of_origin"] == "EG"
    assert {c["slug"] for c in detail["categories"]} == {
        "crossbody",
        "handbags",
        "belts",
        "wallets",
    }


def test_parent_category_includes_children(client: TestClient) -> None:
    r = client.get("/api/v1/products", params={"category": "bags"})
    assert r.json()["total"] == 2  # crossbody + tote (wallet is accessories)


def test_filters_combine(client: TestClient) -> None:
    r = client.get(
        "/api/v1/products",
        params={"material": "leather", "price_max": "1000", "availability": "available"},
    )
    assert slugs(r) == {"qahira-leather-classic-leather-belt-men"}


def test_low_confidence_material_not_used_for_filter(client: TestClient) -> None:
    r = client.get("/api/v1/products", params={"material": "leather"})
    assert "qahira-leather-slim-card-holder-unisex" not in slugs(r)


def test_gender_filter_includes_unisex(client: TestClient) -> None:
    r = client.get("/api/v1/products", params={"gender": "men", "category": "clothing"})
    assert "nile-thread-oversized-fleece-hoodie-unisex" in slugs(r)
    assert "nile-thread-linen-midi-dress-women" not in slugs(r)


def test_discount_and_price_sort(client: TestClient) -> None:
    r = client.get("/api/v1/products", params={"discounted": True, "sort": "price_asc"})
    # Only the demo brands: a local database may also hold imported real brands.
    demo_brands = {"demo-nile-thread", "demo-qahira-leather", "demo-delta-run"}
    items = [i for i in r.json()["items"] if i["brand"]["slug"] in demo_brands]
    assert [i["price"]["discount_percent"] for i in items] == [25, 20, 17]
    assert items[0]["price"]["original_amount"] == "1190.00"


def test_price_freshness(client: TestClient) -> None:
    r = client.get("/api/v1/products", params={"category": "handbags"}).json()
    assert r["items"][0]["price"]["status"] == "stale"  # checked 200h ago
    hoodie = client.get("/api/v1/products/nile-thread-oversized-fleece-hoodie-unisex").json()
    assert hoodie["price"]["status"] == "unknown"  # never checked
    assert hoodie["availability"] == "unknown"


def test_search_spec_examples(client: TestClient) -> None:
    r = client.get("/api/v1/search", params={"q": "Black cotton T-shirt"}).json()
    assert {p["slug"] for p in r["items"]} == {"nile-thread-essential-cotton-tee-men"}
    assert r["interpreted"]["materials"] == ["cotton"]

    r = client.get("/api/v1/search", params={"q": "Linen shirt under EGP 1,000"}).json()
    assert {p["slug"] for p in r["items"]} == {"nile-thread-linen-camp-shirt-men"}

    r = client.get("/api/v1/search", params={"q": "شنطة جلد بني"}).json()
    assert {p["slug"] for p in r["items"]} == {"qahira-leather-mini-crossbody-bag-women"}

    r = client.get("/api/v1/search", params={"q": "حذاء رياضي رجالي"}).json()
    assert {p["slug"] for p in r["items"]} == {"delta-run-pace-runner-men"}


def test_product_detail_flags_unverified_attribute(client: TestClient) -> None:
    d = client.get("/api/v1/products/qahira-leather-slim-card-holder-unisex").json()
    assert d["attributes"][0]["code"] == "material"
    assert d["attributes"][0]["verified"] is False
    assert d["availability"] == "unavailable"


def test_product_detail_alternatives_are_other_brands(client: TestClient) -> None:
    d = client.get("/api/v1/products/delta-run-pace-runner-men").json()
    assert d["similar"][0]["slug"] == "delta-run-pace-runner-women"
    assert d["alternatives"] == []


def test_compare_distinguishes_missing(client: TestClient) -> None:
    items = client.get("/api/v1/products", params={"category": "sneakers"}).json()["items"]
    tee = client.get("/api/v1/products/nile-thread-essential-cotton-tee-men").json()
    ids = ",".join([items[0]["id"], tee["id"]])
    rows = client.get("/api/v1/compare", params={"products": ids}).json()
    assert rows[0]["materials"] == {"known": False, "value": None}
    assert rows[1]["materials"] == {"known": True, "value": ["Cotton"]}


def test_compare_rejects_single_product(client: TestClient) -> None:
    tee = client.get("/api/v1/products/nile-thread-essential-cotton-tee-men").json()
    assert client.get("/api/v1/compare", params={"products": tee["id"]}).status_code == 422


def test_outbound_click_recorded_and_redirects(client: TestClient) -> None:
    tee = client.get("/api/v1/products/nile-thread-essential-cotton-tee-men").json()
    with SessionLocal() as db:
        before = db.scalar(select(func.count(OutboundClick.id)))
    r = client.get(
        f"/api/v1/out/{tee['id']}",
        params={"source_page": "product", "sid": "abc", "utm_source": "ig"},
        follow_redirects=False,
    )
    assert r.status_code == 302
    # The store link, tagged so the brand sees Wardrobe in its own analytics.
    assert r.headers["location"].startswith(tee["store_url"] + "?utm_source=wardrobe")
    with SessionLocal() as db:
        click = db.scalars(select(OutboundClick).order_by(OutboundClick.clicked_at.desc())).first()
        assert db.scalar(select(func.count(OutboundClick.id))) == before + 1
    assert click.campaign == {"utm_source": "ig"}
