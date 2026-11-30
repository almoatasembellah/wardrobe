"""Admin API: authentication, roles, CSRF, audit trail and the main editing flows."""

import io
import secrets
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import delete, func, select, text

from app.api.admin import auth as admin_auth
from app.core.security import SESSION_COOKIE, hash_password
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import AuditLog, Brand, PriceHistory, Product, ProductVariant, User
from app.seed import demo, seed

try:
    with engine.connect() as _c:
        _c.execute(text("SELECT 1 FROM users LIMIT 1"))
    DB_OK = True
except Exception:  # noqa: BLE001
    DB_OK = False

pytestmark = pytest.mark.skipif(not DB_OK, reason="PostgreSQL with migrations not available")

CSRF = {"X-Dolaba-Admin": "1"}
# Generated per run, never stored anywhere.
PASSWORDS = {role: secrets.token_urlsafe(16) for role in ("admin", "editor", "viewer")}


def email(role: str) -> str:
    return f"test-{role}@dolaba.test"


@pytest.fixture(scope="module", autouse=True)
def staff():
    with SessionLocal() as db, db.begin():
        seed.seed_categories(db)
        seed.seed_colors(db)
        seed.seed_attributes(db)
    with SessionLocal() as db, db.begin():
        demo.load(db)
    with SessionLocal() as db, db.begin():
        db.execute(delete(User).where(User.email.like("test-%@dolaba.test")))
        for role, pw in PASSWORDS.items():
            db.add(User(email=email(role), role=role, password_hash=hash_password(pw)))
    yield
    with SessionLocal() as db, db.begin():
        db.execute(delete(User).where(User.email.like("%@dolaba.test")))


def signed_in(role: str) -> TestClient:
    client = TestClient(app)
    r = client.post(
        "/api/v1/admin/auth/login", json={"email": email(role), "password": PASSWORDS[role]}
    )
    assert r.status_code == 200, r.text
    return client


def joggers_variant(db) -> ProductVariant:
    return db.scalars(
        select(ProductVariant)
        .join(Product)
        .where(Product.slug == "delta-run-training-joggers-unisex", ProductVariant.size == "M")
    ).one()


# ---------- authentication ----------


def test_requires_sign_in() -> None:
    assert TestClient(app).get("/api/v1/admin/overview").status_code == 401


def test_login_sets_secure_session_cookie() -> None:
    client = TestClient(app)
    r = client.post(
        "/api/v1/admin/auth/login", json={"email": email("admin"), "password": PASSWORDS["admin"]}
    )
    cookie = r.headers["set-cookie"].lower()
    assert SESSION_COOKIE in cookie and "httponly" in cookie and "samesite=strict" in cookie
    assert client.get("/api/v1/admin/auth/me").json()["role"] == "admin"


def test_wrong_password_rejected_without_revealing_which_part() -> None:
    client = TestClient(app)
    bad = client.post("/api/v1/admin/auth/login", json={"email": email("admin"), "password": "x"})
    unknown = client.post(
        "/api/v1/admin/auth/login", json={"email": "nobody@dolaba.test", "password": "x"}
    )
    assert bad.status_code == unknown.status_code == 401
    assert bad.json() == unknown.json()


def test_repeated_failures_are_throttled() -> None:
    client = TestClient(app)
    body = {"email": "throttle@dolaba.test", "password": "wrong"}
    codes = [client.post("/api/v1/admin/auth/login", json=body).status_code for _ in range(6)]
    assert codes[:5] == [401] * 5 and codes[5] == 429
    admin_auth._failures.clear()


def test_tampered_cookie_is_rejected() -> None:
    client = TestClient(app)
    client.cookies.set(SESSION_COOKIE, "eyJhbGciOiJIUzI1NiJ9.e30.forged")
    assert client.get("/api/v1/admin/auth/me").status_code == 401


def test_logout_clears_session() -> None:
    client = signed_in("viewer")
    client.post("/api/v1/admin/auth/logout")
    assert client.get("/api/v1/admin/auth/me").status_code == 401


# ---------- roles & CSRF ----------


def test_changes_require_csrf_header() -> None:
    client = signed_in("editor")
    with SessionLocal() as db:
        pid = db.scalar(select(Product.id).where(Product.slug.like("delta-run-%")))
    assert client.patch(f"/api/v1/admin/products/{pid}", json={"name": "x"}).status_code == 403


def test_viewer_can_read_but_not_edit() -> None:
    client = signed_in("viewer")
    rows = client.get("/api/v1/admin/products").json()["items"]
    assert rows
    r = client.patch(f"/api/v1/admin/products/{rows[0]['id']}", json={"name": "x"}, headers=CSRF)
    assert r.status_code == 403


def test_only_admins_manage_users() -> None:
    assert signed_in("editor").get("/api/v1/admin/users").status_code == 403
    admin = signed_in("admin")
    me = admin.get("/api/v1/admin/auth/me").json()
    r = admin.patch(f"/api/v1/admin/users/{me['id']}", json={"role": "viewer"}, headers=CSRF)
    assert r.status_code == 422  # can't demote yourself


# ---------- editing flows ----------


def test_product_edit_is_audited() -> None:
    client = signed_in("editor")
    with SessionLocal() as db:
        product = db.scalars(
            select(Product).where(Product.slug.like("delta-run-pace-runner-men"))
        ).one()
    original = product.name
    try:
        r = client.patch(
            f"/api/v1/admin/products/{product.id}", json={"name": "Pace Runner 2"}, headers=CSRF
        )
        assert r.status_code == 200 and r.json()["name"] == "Pace Runner 2"
        with SessionLocal() as db:
            log = db.scalars(
                select(AuditLog)
                .where(AuditLog.entity_id == str(product.id), AuditLog.action == "product.update")
                .order_by(AuditLog.created_at.desc())
            ).first()
        assert log.changes == {"name": [original, "Pace Runner 2"]}
    finally:
        client.patch(f"/api/v1/admin/products/{product.id}", json={"name": original}, headers=CSRF)


def test_price_correction_appends_history_and_marks_checked() -> None:
    client = signed_in("editor")
    with SessionLocal() as db:
        v = joggers_variant(db)
        before = db.scalar(select(func.count()).where(PriceHistory.product_variant_id == v.id))
    try:
        r = client.patch(f"/api/v1/admin/variants/{v.id}", json={"price": "700.00"}, headers=CSRF)
        assert r.status_code == 200
        body = r.json()
        assert body["price"] == "700.00"
        checked = datetime.fromisoformat(body["last_checked_at"].replace("Z", "+00:00"))
        assert (datetime.now(timezone.utc) - checked).total_seconds() < 60
        with SessionLocal() as db:
            after = db.scalar(select(func.count()).where(PriceHistory.product_variant_id == v.id))
        assert after == before + 1
    finally:
        client.patch(f"/api/v1/admin/variants/{v.id}", json={"price": "750.00"}, headers=CSRF)


def test_original_price_below_price_rejected() -> None:
    client = signed_in("editor")
    with SessionLocal() as db:
        v = joggers_variant(db)
    r = client.patch(f"/api/v1/admin/variants/{v.id}", json={"original_price": "10"}, headers=CSRF)
    assert r.status_code == 422


def test_staff_confirmed_material_is_reviewed() -> None:
    client = signed_in("editor")
    with SessionLocal() as db:
        pid = db.scalar(select(Product.id).where(Product.slug == "delta-run-pace-runner-women"))
    try:
        r = client.put(
            f"/api/v1/admin/products/{pid}/attributes",
            json={"code": "material", "option_key": "canvas"},
            headers=CSRF,
        )
        [attr] = r.json()["attributes"]
        assert (attr["value"], attr["verification_status"], attr["confidence"]) == (
            "Canvas",
            "reviewed",
            "1.00",
        )
    finally:
        detail = client.get(f"/api/v1/admin/products/{pid}").json()
        for a in detail["attributes"]:
            client.delete(f"/api/v1/admin/products/{pid}/attributes/{a['id']}", headers=CSRF)


def test_image_upload_and_delete() -> None:
    client = signed_in("editor")
    with SessionLocal() as db:
        pid = db.scalar(select(Product.id).where(Product.slug == "delta-run-pace-runner-women"))
    buf = io.BytesIO()
    Image.new("RGB", (300, 400), "pink").save(buf, "PNG")
    r = client.post(
        f"/api/v1/admin/products/{pid}/images",
        files={"image": ("shoe.png", buf.getvalue(), "image/png")},
        headers=CSRF,
    )
    assert r.status_code == 201, r.text
    img = r.json()
    path = img["image_url"].split("/media/", 1)[1]
    from app.vision.indexer import MEDIA_ROOT

    assert (MEDIA_ROOT / path).exists()
    assert client.delete(f"/api/v1/admin/images/{img['id']}", headers=CSRF).status_code == 204
    assert not (MEDIA_ROOT / path).exists()


def test_rejects_non_image_upload() -> None:
    client = signed_in("editor")
    with SessionLocal() as db:
        pid = db.scalar(select(Product.id).where(Product.slug == "delta-run-pace-runner-women"))
    r = client.post(
        f"/api/v1/admin/products/{pid}/images",
        files={"image": ("x.png", b"<?php echo 1; ?>", "image/png")},
        headers=CSRF,
    )
    assert r.status_code == 422


def test_brand_create_and_soft_delete_hides_it_publicly() -> None:
    client = signed_in("editor")
    r = client.post(
        "/api/v1/admin/brands",
        json={"name": "Test Atelier", "country_of_origin": "EG", "status": "active"},
        headers=CSRF,
    )
    assert r.status_code == 201
    brand = r.json()
    assert brand["slug"].startswith("test-atelier")
    public = TestClient(app).get(f"/api/v1/brands/{brand['slug']}")
    assert public.status_code == 200
    r = client.delete(f"/api/v1/admin/brands/{brand['id']}", headers=CSRF)
    assert r.status_code == 200 and r.json()["products_removed"] == 0
    assert TestClient(app).get(f"/api/v1/brands/{brand['slug']}").status_code == 404
    with SessionLocal() as db:
        kept = db.get(Brand, brand["id"])
        assert kept.deleted_at is not None  # kept, not erased
        # Test cleanup only: remove the row so repeated runs don't accumulate test brands.
        db.delete(kept)
        db.commit()


def test_brand_delete_preview_counts_and_removes_products() -> None:
    client = signed_in("editor")
    brand = client.post(
        "/api/v1/admin/brands",
        json={"name": "Al-Mutasim Bellah Delete Test", "status": "active"},
        headers=CSRF,
    ).json()
    with SessionLocal() as db:
        for i, status in enumerate(("active", "active", "review")):
            db.add(
                Product(
                    brand_id=brand["id"], name=f"AMB item {i}", slug=f"amb-del-{i}", status=status
                )
            )
        db.commit()
    preview = client.get(f"/api/v1/admin/brands/{brand['id']}/delete-preview").json()
    assert (preview["total"], preview["active"], preview["review"]) == (3, 2, 1)
    assert preview["brand_is_live"] is True
    r = client.delete(f"/api/v1/admin/brands/{brand['id']}", headers=CSRF)
    assert r.json()["products_removed"] == 3
    with SessionLocal() as db:
        items = db.scalars(select(Product).where(Product.brand_id == brand["id"])).all()
        assert all(p.deleted_at is not None and p.status == "removed" for p in items)
        audit_row = db.scalar(
            select(AuditLog).where(
                AuditLog.entity_id == brand["id"], AuditLog.action == "brand.delete"
            )
        )
        assert audit_row.changes["products_removed"] == [None, 3]
        for p in items:  # test cleanup
            db.delete(p)
        db.delete(db.get(Brand, brand["id"]))
        db.commit()


def test_overview_metrics() -> None:
    data = signed_in("viewer").get("/api/v1/admin/overview").json()
    assert data["products"]["active"] >= 12
    assert {"open_reviews", "stale_prices", "images", "collection", "vision"} <= data.keys()
