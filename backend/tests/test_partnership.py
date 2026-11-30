"""Sponsored labels only on curated spots, admin-only sponsorship, discount codes, UTM tags."""

import copy
import secrets
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.api.v1.outbound import with_utm
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.main import app
from app.models import AppSetting, Brand, Product, User
from app.seed import demo, seed
from app.services import home, sponsorship

CSRF = {"X-Dolaba-Admin": "1"}
PASSWORDS = {r: secrets.token_urlsafe(16) for r in ("admin", "editor")}
BRAND = "demo-qahira-leather"


def _email(role: str) -> str:
    return f"test-partner-{role}@dolaba.test"


@pytest.fixture(scope="module")
def client():
    with SessionLocal() as db, db.begin():
        seed.seed_categories(db)
        seed.seed_colors(db)
        seed.seed_attributes(db)
    with SessionLocal() as db, db.begin():
        demo.load(db)
    with SessionLocal() as db, db.begin():
        db.execute(delete(User).where(User.email.like("test-partner-%")))
        for role, pw in PASSWORDS.items():
            db.add(User(email=_email(role), role=role, password_hash=hash_password(pw)))
    yield TestClient(app)
    with SessionLocal() as db, db.begin():
        db.execute(delete(User).where(User.email.like("test-partner-%")))


def _signed_in(role: str) -> TestClient:
    c = TestClient(app, headers=CSRF)
    r = c.post(
        "/api/v1/admin/auth/login", json={"email": _email(role), "password": PASSWORDS[role]}
    )
    assert r.status_code == 200, r.text
    return c


@pytest.fixture()
def admin_client(client):
    return _signed_in("admin")


@pytest.fixture()
def editor_client(client):
    return _signed_in("editor")


@pytest.fixture()
def db_brand(client):
    with SessionLocal() as db:
        brand = db.scalar(select(Brand).where(Brand.slug == BRAND))
        before = (brand.sponsored_until, brand.discount_code, brand.discount_note)
        db.expunge(brand)
    yield brand
    with SessionLocal() as db, db.begin():
        b = db.get(Brand, brand.id)
        b.sponsored_until, b.discount_code, b.discount_note = before


@pytest.fixture()
def sponsored_featured(client):
    """BRAND pays until next month, one of its products is featured, it has a code."""
    with SessionLocal() as db, db.begin():
        brand = db.scalar(select(Brand).where(Brand.slug == BRAND))
        product = db.scalar(select(Product).where(Product.brand_id == brand.id).limit(1))
        saved = (brand.sponsored_until, brand.discount_code, brand.discount_note,
                 brand.discount_note_ar)  # fmt: skip
        row = db.get(AppSetting, home.KEY)
        saved_layout = copy.deepcopy(row.value) if row else None
        brand.sponsored_until = sponsorship.today() + timedelta(days=30)
        brand.discount_code, brand.discount_note = "WARDROBE10", "10% off"
        brand.discount_note_ar = "خصم 10%"
        home.set_layout(db, featured_product_ids=[product.id], featured_brand_ids=[brand.id])
        pid = product.id
    yield pid, BRAND
    with SessionLocal() as db, db.begin():
        brand = db.scalar(select(Brand).where(Brand.slug == BRAND))
        (brand.sponsored_until, brand.discount_code, brand.discount_note,
         brand.discount_note_ar) = saved  # fmt: skip
        row = db.get(AppSetting, home.KEY)
        if saved_layout is None:
            if row:
                db.delete(row)
        else:
            row.value = saved_layout


class _Card:
    def __init__(self, cid, brand_id):
        self.id, self.sponsored = cid, False
        self.brand = type("B", (), {"id": brand_id})()


def test_label_needs_both_sponsor_and_curated_spot():
    import uuid

    paid, other = uuid.uuid4(), uuid.uuid4()
    a, b, c = _Card(uuid.uuid4(), paid), _Card(uuid.uuid4(), paid), _Card(uuid.uuid4(), other)
    sponsorship.label([a, b, c], [a.id, c.id], {paid})
    assert a.sponsored is True  # paid brand, pinned
    assert b.sponsored is False  # paid brand, organic position
    assert c.sponsored is False  # pinned, brand not paying


def test_sponsorship_ends_after_its_last_day():
    today = sponsorship.today()
    assert sponsorship.is_active(today)
    assert not sponsorship.is_active(today - timedelta(days=1))
    assert not sponsorship.is_active(None)


def test_utm_added_once_and_kept_when_present():
    url = with_utm("https://store.example/p/tee?variant=3", "Product Page")
    assert url.startswith("https://store.example/p/tee?variant=3&utm_source=wardrobe")
    assert "utm_content=product-page" in url
    tagged = "https://store.example/p?utm_source=insta"
    assert with_utm(tagged, "home") == tagged


def test_brand_partnership_fields(admin_client, editor_client, db_brand):
    url = f"/api/v1/admin/brands/{db_brand.id}"
    until = str(sponsorship.today() + timedelta(days=30))
    r = editor_client.patch(url, json={"sponsored_until": until})
    assert r.status_code == 403  # editors can't sell placements
    r = editor_client.patch(url, json={"discount_code": " wardrobe10 ", "discount_note": "10% off"})
    assert r.status_code == 200, r.text
    assert r.json()["discount_code"] == "WARDROBE10"
    r = admin_client.patch(url, json={"sponsored_until": until})
    assert r.status_code == 200 and r.json()["sponsored_until"] == until
    r = admin_client.patch(url, json={"discount_code": ""})
    assert r.json()["discount_code"] is None


def test_home_labels_only_curated_sponsored_products(client, sponsored_featured):
    product_id, brand_slug = sponsored_featured
    home = client.get("/api/v1/home").json()
    featured = {p["id"]: p for p in home["featured_products"]}
    assert featured[str(product_id)]["sponsored"] is True
    listing = client.get("/api/v1/products", params={"brand": brand_slug, "sort": "newest"})
    assert all(p["sponsored"] is False for p in listing.json()["items"])  # organic list
    assert brand_slug in home["sponsored_brands"]


def test_product_page_shows_partner_code(client, sponsored_featured):
    product_id, _ = sponsored_featured
    from app.db.session import SessionLocal
    from app.models import Product

    with SessionLocal() as db:
        slug = db.get(Product, product_id).slug
    d = client.get(f"/api/v1/products/{slug}").json()
    assert d["discount"] == {"code": "WARDROBE10", "note": "10% off", "note_ar": "خصم 10%"}


def test_monthly_brand_report_counts_cairo_month(client, admin_client, editor_client):
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from app.models import OutboundClick

    cairo = ZoneInfo("Africa/Cairo")
    with SessionLocal() as db, db.begin():
        brand = db.scalar(select(Brand).where(Brand.slug == BRAND))
        prods = db.scalars(select(Product).where(Product.brand_id == brand.id).limit(2)).all()
        bid = brand.id
        rows = [  # (product, Cairo time, session)
            (prods[0], datetime(2025, 10, 1, 0, 10, tzinfo=cairo), "s1"),  # first minute of Oct
            (prods[0], datetime(2025, 10, 15, 12, 0, tzinfo=cairo), "s1"),
            (prods[1], datetime(2025, 10, 31, 23, 50, tzinfo=cairo), "s2"),  # last minutes of Oct
            (prods[1], datetime(2025, 11, 1, 0, 5, tzinfo=cairo), "s3"),  # November (UTC: Oct 31)
            (prods[0], datetime(2025, 9, 30, 23, 0, tzinfo=cairo), "s4"),  # September
        ]
        ids = []
        for p, at, sid in rows:
            c = OutboundClick(product_id=p.id, brand_id=bid, anonymous_session_id=sid,
                              source_page="product", destination_url="https://x.example",
                              clicked_at=at)  # fmt: skip
            db.add(c)
            db.flush()
            ids.append(c.id)
    try:
        r = editor_client.get(
            "/api/v1/admin/reports/brand", params={"brand_id": str(bid), "month": "2025-10"}
        )
        assert r.status_code == 200, r.text
        rep = r.json()
        assert rep["clicks"] == 3 and "visitors" not in rep
        assert rep["previous_month_clicks"] == 1
        assert (
            len(rep["days"]) == 31
            and rep["days"][0]["clicks"] == 1
            and rep["days"][30]["clicks"] == 1
        )
        assert rep["top_products"][0]["clicks"] == 2
        assert rep["pages"] == [{"page": "product", "clicks": 3}]
        csv_r = admin_client.get(
            "/api/v1/admin/reports/brand.csv", params={"brand_id": str(bid), "month": "2025-10"}
        )
        assert csv_r.status_code == 200 and csv_r.headers["content-type"].startswith("text/csv")
        assert "Store visits (clicks),3" in csv_r.text
        assert (
            TestClient(app)
            .get("/api/v1/admin/reports/brand", params={"brand_id": str(bid), "month": "2025-10"})
            .status_code
            == 401
        )
        bad = editor_client.get(
            "/api/v1/admin/reports/brand", params={"brand_id": str(bid), "month": "2025-13"}
        )
        assert bad.status_code == 422
    finally:
        with SessionLocal() as db, db.begin():
            db.execute(delete(OutboundClick).where(OutboundClick.id.in_(ids)))
