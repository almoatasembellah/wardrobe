"""Home page layout: section order and visibility, featured products in the chosen order."""

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.main import app
from app.models import AppSetting, AuditLog, Brand, Category, Product
from app.services import home
from app.services.catalog import public_products
from tests.test_admin import CSRF, signed_in, staff  # noqa: F401 — creates the staff test accounts
from tests.test_image_search import DB_OK
from tests.test_import import setup_data  # noqa: F401 — seeds categories and demo products

pytestmark = pytest.mark.skipif(not DB_OK, reason="PostgreSQL with migrations not available")


@pytest.fixture
def clean_layout():
    with SessionLocal() as db:
        cats = {c.id: c.sort_order for c in db.scalars(select(Category))}

    def wipe():
        with SessionLocal() as db, db.begin():
            db.execute(delete(AppSetting).where(AppSetting.key == home.KEY))
            db.execute(delete(AuditLog).where(AuditLog.action == "home.layout"))
            for c in db.scalars(select(Category)):
                if c.id in cats:
                    c.sort_order = cats[c.id]

    wipe()
    yield
    wipe()


def test_default_layout_lists_every_section(clean_layout) -> None:
    r = TestClient(app).get("/api/v1/home")
    assert r.status_code == 200
    assert r.json()["sections"] == list(home.SECTIONS)
    assert r.json()["featured_products_picked"] is False


def test_staff_order_sections_and_featured_products(clean_layout) -> None:
    with SessionLocal() as db:
        ids = [str(p.id) for p in db.scalars(public_products().limit(3))]
    assert len(ids) == 3
    editor = signed_in("editor")
    sections = [{"key": k, "visible": k != "band"} for k in reversed(home.SECTIONS)]
    r = editor.put(
        "/api/v1/admin/home-layout",
        json={"sections": sections, "featured_product_ids": [ids[2], ids[0], ids[2]]},
        headers=CSRF,
    )
    assert r.status_code == 200, r.text
    assert [p["id"] for p in r.json()["featured_products"]] == [ids[2], ids[0]]  # no duplicates

    public = TestClient(app).get("/api/v1/home").json()
    assert public["sections"] == [k for k in reversed(home.SECTIONS) if k != "band"]
    assert [p["id"] for p in public["featured_products"]] == [ids[2], ids[0]]
    assert public["featured_products_picked"] is True


def test_hidden_products_are_skipped_on_the_site(clean_layout) -> None:
    with SessionLocal() as db, db.begin():
        product = db.scalars(public_products().limit(1)).first()
        pid, status = product.id, product.status
    editor = signed_in("editor")
    editor.put("/api/v1/admin/home-layout", json={"featured_product_ids": [str(pid)]}, headers=CSRF)
    try:
        with SessionLocal() as db, db.begin():
            db.get(Product, pid).status = "review"
        admin_view = editor.get("/api/v1/admin/home-layout").json()
        assert admin_view["featured_products"][0]["visible"] is False
        public = TestClient(app).get("/api/v1/home").json()
        assert str(pid) not in [p["id"] for p in public["featured_products"]]
        assert public["featured_products_picked"] is False  # falls back to automatic picks
    finally:
        with SessionLocal() as db, db.begin():
            db.get(Product, pid).status = status


def test_category_order_and_validation(clean_layout) -> None:
    editor = signed_in("editor")
    roots = editor.get("/api/v1/admin/home-layout").json()["categories"]
    assert len(roots) >= 2
    order = [c["id"] for c in reversed(roots)]
    r = editor.put("/api/v1/admin/home-layout", json={"category_ids": order}, headers=CSRF)
    assert [c["id"] for c in r.json()["categories"]] == order
    public = [c["id"] for c in TestClient(app).get("/api/v1/categories").json()]
    assert public[: len(order)] == order

    bad = editor.put("/api/v1/admin/home-layout", json={"category_ids": order[:1]}, headers=CSRF)
    assert bad.status_code == 422
    bad = editor.put(
        "/api/v1/admin/home-layout",
        json={"sections": [{"key": "about", "visible": True}]},
        headers=CSRF,
    )
    assert bad.status_code == 422


def test_viewers_cannot_change_the_layout(clean_layout) -> None:
    viewer = signed_in("viewer")
    assert viewer.get("/api/v1/admin/home-layout").status_code == 200
    r = viewer.put("/api/v1/admin/home-layout", json={"featured_product_ids": []}, headers=CSRF)
    assert r.status_code == 403


@pytest.fixture
def clean_order():
    def wipe():
        with SessionLocal() as db, db.begin():
            db.execute(delete(AppSetting).where(AppSetting.key == "product_order"))
            db.execute(delete(AuditLog).where(AuditLog.action == "product.order"))

    wipe()
    yield
    wipe()


def test_pinned_products_lead_all_products_and_their_category(clean_order) -> None:
    client = TestClient(app)
    newest = [p["id"] for p in client.get("/api/v1/products?page_size=60").json()["items"]]
    assert len(newest) >= 4
    last, third = newest[-1], newest[2]
    editor = signed_in("editor")
    r = editor.put(
        "/api/v1/admin/product-order",
        json={"key": "all", "product_ids": [last, third]},
        headers=CSRF,
    )
    assert r.status_code == 200, r.text
    assert [p["id"] for p in r.json()["pinned"]] == [last, third]
    assert last not in [p["id"] for p in r.json()["others"]]

    items = [p["id"] for p in client.get("/api/v1/products?page_size=60").json()["items"]]
    assert items[:2] == [last, third]
    assert sorted(items) == sorted(newest)  # nothing lost, nothing duplicated
    # An explicit sort ignores the pins.
    explicit = client.get("/api/v1/products?page_size=60&sort=newest").json()["items"]
    assert [p["id"] for p in explicit] == newest

    # A category's own list.
    with SessionLocal() as db:
        product = db.scalars(public_products().where(Product.category_id.is_not(None))).first()
        cat = db.get(Category, product.category_id)
        root = cat if cat.parent_id is None else db.get(Category, cat.parent_id)
        pid, slug, root_id = str(product.id), cat.slug, str(root.id)
    editor.put(
        "/api/v1/admin/product-order", json={"key": root_id, "product_ids": [pid]}, headers=CSRF
    )
    listed = client.get(f"/api/v1/products?category={slug}").json()["items"]
    assert listed[0]["id"] == pid  # subcategories use the parent's list

    # Clearing a list goes back to newest first.
    editor.put("/api/v1/admin/product-order", json={"key": "all", "product_ids": []}, headers=CSRF)
    items = [p["id"] for p in client.get("/api/v1/products?page_size=60").json()["items"]]
    assert items == newest


def test_product_order_permissions_and_bad_category(clean_order) -> None:
    viewer = signed_in("viewer")
    assert viewer.get("/api/v1/admin/product-order").status_code == 200
    r = viewer.put("/api/v1/admin/product-order", json={"product_ids": []}, headers=CSRF)
    assert r.status_code == 403
    editor = signed_in("editor")
    bad = editor.put(
        "/api/v1/admin/product-order", json={"key": "nope", "product_ids": []}, headers=CSRF
    )
    assert bad.status_code == 404


def test_new_arrivals_featured_and_brand_lists(clean_order, clean_layout) -> None:
    client = TestClient(app)
    editor = signed_in("editor")
    with SessionLocal() as db:
        rows = db.scalars(public_products().order_by(Product.created_at)).all()
        oldest = str(rows[0].id)
        brand_product = rows[-1]
        brand_key = f"brand:{brand_product.brand_id}"
        brand_slug = db.get(Brand, brand_product.brand_id).slug
        other = str(brand_product.id)

    # New arrivals: the pinned (old) product leads, the newest fill the rest.
    r = editor.put(
        "/api/v1/admin/product-order",
        json={"key": "new_arrivals", "product_ids": [oldest]},
        headers=CSRF,
    )
    assert r.status_code == 200, r.text
    home_data = client.get("/api/v1/home").json()
    assert home_data["new_arrivals"][0]["id"] == oldest
    assert len({p["id"] for p in home_data["new_arrivals"]}) == len(home_data["new_arrivals"])

    # Featured products: the same list as Admin → Home page.
    editor.put(
        "/api/v1/admin/product-order",
        json={"key": "featured", "product_ids": [other]},
        headers=CSRF,
    )
    assert [p["id"] for p in client.get("/api/v1/home").json()["featured_products"]] == [other]
    assert editor.get("/api/v1/admin/home-layout").json()["featured_products"][0]["id"] == other

    # A brand's own list leads its brand page.
    with SessionLocal() as db:
        ids = [
            str(p.id)
            for p in db.scalars(public_products().where(Product.brand_id == brand_product.brand_id))
        ]
    last = ids[-1]
    editor.put(
        "/api/v1/admin/product-order", json={"key": brand_key, "product_ids": [last]}, headers=CSRF
    )
    listed = client.get(f"/api/v1/products?brand={brand_slug}").json()["items"]
    assert listed[0]["id"] == last

    too_many = editor.put(
        "/api/v1/admin/product-order",
        json={"key": "new_arrivals", "product_ids": [str(uuid.uuid4()) for _ in range(13)]},
        headers=CSRF,
    )
    assert too_many.status_code == 422


def test_on_sale_section_lists_discounted_products_pinned_first(clean_order) -> None:
    client = TestClient(app)
    sale = client.get("/api/v1/products?discounted=true&page_size=60&sort=newest").json()
    assert sale["total"] >= 2, "demo data should include discounted products"
    ids = [p["id"] for p in sale["items"]]
    data = client.get("/api/v1/home").json()
    assert "on_sale" in data["sections"]
    assert data["on_sale_total"] == sale["total"]
    assert [p["id"] for p in data["on_sale"]] == ids[:12]

    # Pin the oldest deal, plus a product that isn't discounted (skipped on the site).
    with SessionLocal() as db:
        full_price = next(str(p.id) for p in db.scalars(public_products()) if str(p.id) not in ids)
    editor = signed_in("editor")
    r = editor.put(
        "/api/v1/admin/product-order",
        json={"key": "on_sale", "product_ids": [ids[-1], full_price]},
        headers=CSRF,
    )
    assert r.status_code == 200, r.text
    assert full_price not in [p["id"] for p in r.json()["others"]]  # candidates are deals only
    data = client.get("/api/v1/home").json()
    assert data["on_sale"][0]["id"] == ids[-1]
    assert full_price not in [p["id"] for p in data["on_sale"]]
    # The "View all deals" page uses the same order.
    listed = client.get("/api/v1/products?discounted=true").json()["items"]
    assert listed[0]["id"] == ids[-1]


def test_home_carries_counts_and_featured_brands(clean_layout) -> None:
    """The home page needs one call: counts and featured brand cards come with /home."""
    client = TestClient(app)
    home = client.get("/api/v1/home").json()
    products_total = client.get("/api/v1/products", params={"page_size": 1}).json()["total"]
    brands_total = client.get("/api/v1/brands", params={"page_size": 1}).json()["total"]
    assert home["stats"] == {
        "products": products_total,
        "brands": brands_total,
        "on_sale": home["on_sale_total"],
    }
    details = home["featured_brand_details"]
    assert details and all(
        {"slug", "name", "active_product_count", "categories"} <= d.keys() for d in details
    )
    if home["featured_brands"]:
        assert [d["slug"] for d in details] == home["featured_brands"]
