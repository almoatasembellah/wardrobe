"""Fit ID size advice, Build My Outfit, One Order (multi-brand checkout), size-chart admin."""

import io
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.api.v1 import orders as orders_api
from app.db.session import SessionLocal
from app.main import app
from app.models import (
    AppSetting,
    Brand,
    Category,
    Order,
    OrderGroup,
    Product,
    ProductVariant,
    SizeChart,
)
from app.seed import seed
from app.services import orders as order_service
from app.services import payments
from tests.test_admin import CSRF, staff  # noqa: F401 — staff accounts
from tests.test_admin import signed_in as staff_signed_in
from tests.test_image_search import DB_OK
from tests.test_orders import HMAC_SECRET, sign

pytestmark = pytest.mark.skipif(not DB_OK, reason="PostgreSQL with migrations not available")

CUSTOMER = {
    "name": "Al-Mutasim Bellah",
    "phone": "01000000000",
    "city": "Cairo",
    "address": "Zamalek, Cairo",
}
PREFIX = "amb-style-"


def cat(db, slug):
    return db.scalar(select(Category.id).where(Category.slug == slug))


@pytest.fixture
def wardrobe(monkeypatch):
    """Three brands that accept orders; a tee, trousers, sneakers and a belt each priced."""
    monkeypatch.setattr(order_service, "forward_in_background", lambda order_id: None)
    orders_api._placed.clear()
    with SessionLocal() as db, db.begin():
        seed.seed_categories(db)
    with SessionLocal() as db, db.begin():
        db.execute(delete(AppSetting).where(AppSetting.key == "payments"))
        payments.update_settings(
            db, {"checkout_enabled": True, "cod_enabled": True, "shipping_fee": "50"}
        )
        brands = {}
        for name in ("North", "Delta", "Sinai"):
            b = Brand(
                name=f"AMB {name}",
                slug=f"{PREFIX}{name.lower()}",
                status="active",
                accepts_orders=True,
            )
            db.add(b)
            db.flush()
            brands[name] = b
        items = [
            ("North", "tee", "t-shirts", "unisex", [("S", 400), ("M", 400), ("L", 400)]),
            ("Delta", "trousers", "trousers", "unisex", [("30", 700), ("32", 700)]),
            ("Sinai", "sneakers", "sneakers", "unisex", [("42", 900), ("43", 900)]),
            ("North", "belt", "belts", "unisex", [(None, 150)]),
            ("Delta", "pricey-tee", "t-shirts", "unisex", [("M", 5000)]),
        ]
        for brand, slug, category, gender, variants in items:
            p = Product(
                brand_id=brands[brand].id, name=f"AMB {slug}", slug=f"{PREFIX}{slug}",
                status="active", category_id=cat(db, category), gender=gender,
            )  # fmt: skip
            db.add(p)
            db.flush()
            for size, price in variants:
                db.add(
                    ProductVariant(
                        product_id=p.id,
                        size=size,
                        price=Decimal(price),
                        currency="EGP",
                        availability="available",
                    )
                )
        db.add(
            SizeChart(
                brand_id=brands["North"].id,
                category_id=cat(db, "t-shirts"),
                basis="garment",
                sizes={"S": {"chest": 100}, "M": {"chest": 106}, "L": {"chest": 112}},
                size_order=["S", "M", "L"],
            )
        )
    yield
    with SessionLocal() as db, db.begin():
        bids = db.scalars(select(Brand.id).where(Brand.slug.like(f"{PREFIX}%"))).all()
        db.execute(delete(Order).where(Order.brand_id.in_(bids)))
        db.execute(delete(OrderGroup).where(OrderGroup.customer_name == "Al-Mutasim Bellah"))
        pids = db.scalars(select(Product.id).where(Product.brand_id.in_(bids))).all()
        db.execute(delete(ProductVariant).where(ProductVariant.product_id.in_(pids)))
        db.execute(delete(Product).where(Product.id.in_(pids)))
        db.execute(delete(SizeChart).where(SizeChart.brand_id.in_(bids)))
        db.execute(delete(Brand).where(Brand.id.in_(bids)))
        db.execute(delete(AppSetting).where(AppSetting.key == "payments"))


def advise(chest, fit="regular"):
    r = TestClient(app).post(
        "/api/v1/fit/recommend",
        json={"slugs": [f"{PREFIX}tee", f"{PREFIX}trousers"], "body": {"chest": chest}, "fit": fit},
    )
    return r.json()


# ---------- Fit ID ----------


def test_size_advice_uses_the_chart_and_fit_preference(wardrobe) -> None:
    data = advise(96)
    assert data[f"{PREFIX}tee"]["size"] == "M"  # 96 + 8 cm room → 104 ≈ M (106)
    assert data[f"{PREFIX}trousers"]["has_chart"] is False
    assert advise(96, "slim")[f"{PREFIX}tee"]["size"] == "S"  # 96 + 4 → 100
    assert advise(96, "loose")[f"{PREFIX}tee"]["size"] == "L"  # 96 + 14 → 110


def test_sold_out_size_falls_back_to_the_next_best(wardrobe) -> None:
    with SessionLocal() as db, db.begin():
        v = db.scalar(
            select(ProductVariant)
            .join(Product)
            .where(Product.slug == f"{PREFIX}tee", ProductVariant.size == "M")
        )
        v.availability = "unavailable"
    data = advise(96)[f"{PREFIX}tee"]
    assert data["best_overall"] == "M" and data["size"] == "L" and data["in_stock"] is True


def test_half_width_charts_are_doubled(wardrobe) -> None:
    with SessionLocal() as db, db.begin():
        chart = db.scalar(select(SizeChart).join(Brand).where(Brand.slug == f"{PREFIX}north"))
        chart.half_widths = True
        chart.sizes = {"S": {"chest": 50}, "M": {"chest": 53}, "L": {"chest": 56}}
    assert advise(96)[f"{PREFIX}tee"]["size"] == "M"


# ---------- Build My Outfit ----------


def test_outfit_fits_the_budget_and_mixes_brands(wardrobe) -> None:
    r = TestClient(app).post(
        "/api/v1/outfits", json={"budget": 2200, "occasion": "casual", "style": "minimal"}
    )
    data = r.json()
    slots = {i["slot"]: i["product"]["slug"] for i in data["items"]}
    assert (
        slots["top"] == f"{PREFIX}tee"
        and slots["bottom"] == f"{PREFIX}trousers"
        and slots["shoes"] == f"{PREFIX}sneakers"
    )
    assert Decimal(data["total"]) <= 2200
    assert "pricey-tee" not in str(slots)


def test_outfit_too_small_budget_says_how_much_is_needed(wardrobe) -> None:
    data = (
        TestClient(app)
        .post("/api/v1/outfits", json={"budget": 500, "occasion": "casual", "style": "street"})
        .json()
    )
    assert (
        data["items"] == [] and data.get("over_budget") is True and Decimal(data["cheapest"]) > 500
    )


def test_outfit_respects_fit_id_size_stock(wardrobe) -> None:
    with SessionLocal() as db, db.begin():
        for v in db.scalars(
            select(ProductVariant).join(Product).where(Product.slug == f"{PREFIX}tee")
        ):
            v.availability = "unavailable" if v.size in ("M", "L", "S") else v.availability
    data = (
        TestClient(app)
        .post(
            "/api/v1/outfits",
            json={"budget": 9000, "occasion": "casual", "style": "minimal", "body": {"chest": 96}},
        )
        .json()
    )
    tops = [i["product"]["slug"] for i in data["items"] if i["slot"] == "top"]
    assert tops and f"{PREFIX}tee" not in tops  # their size is sold out, so another top is picked


# ---------- One Order ----------


def cart_body(method="cod"):
    with SessionLocal() as db:
        tee_m = db.scalar(
            select(ProductVariant.id)
            .join(Product)
            .where(Product.slug == f"{PREFIX}tee", ProductVariant.size == "M")
        )
        trousers = db.scalar(
            select(ProductVariant.id)
            .join(Product)
            .where(Product.slug == f"{PREFIX}trousers", ProductVariant.size == "32")
        )
        belt = db.scalar(
            select(ProductVariant.id).join(Product).where(Product.slug == f"{PREFIX}belt")
        )
    return {
        "items": [
            {"product_slug": f"{PREFIX}tee", "variant_id": str(tee_m), "quantity": 2},
            {"product_slug": f"{PREFIX}trousers", "variant_id": str(trousers), "quantity": 1},
            {"product_slug": f"{PREFIX}belt", "variant_id": str(belt), "quantity": 1},
        ],
        "payment_method": method,
        "customer": CUSTOMER,
        "locale": "en",
    }


def test_one_checkout_splits_into_one_order_per_brand(wardrobe) -> None:
    r = TestClient(app).post("/api/v1/orders/cart", json=cart_body())
    assert r.status_code == 201, r.text
    data = r.json()
    # North: 2 × 400 + 150 + 50 shipping; Delta: 700 + 50 shipping
    assert data["brands"] == 2 and data["shipping_fee"] == "100.00" and data["total"] == "1750.00"
    status = (
        TestClient(app)
        .get(f"/api/v1/orders/{data['order']}", params={"token": data["token"]})
        .json()
    )
    assert len(status["parts"]) == 2 and {p["total"] for p in status["parts"]} == {
        "1000.00",
        "750.00",
    }
    with SessionLocal() as db:
        group = db.scalar(select(OrderGroup).where(OrderGroup.access_token == data["token"]))
        assert all(o.group_id == group.id and o.status == "placed" for o in group.orders)


def test_card_payment_for_a_group_marks_every_brand_order_paid(wardrobe, monkeypatch) -> None:
    with SessionLocal() as db, db.begin():
        payments.update_settings(
            db,
            {"card_enabled": True, "paymob_public_key": "egy_pk_test", "paymob_integration_id": "4321",
             "paymob_secret_key": "egy_sk_test", "paymob_hmac_secret": HMAC_SECRET},
        )  # fmt: skip
    monkeypatch.setattr(
        payments,
        "create_intention",
        lambda db, order, client=None: "https://accept.paymob.com/unifiedcheckout/?x=1",
    )
    data = TestClient(app).post("/api/v1/orders/cart", json=cart_body("card")).json()
    with SessionLocal() as db:
        group = db.scalar(select(OrderGroup).where(OrderGroup.access_token == data["token"]))
        obj = {
            "id": 1234, "pending": False, "amount_cents": int(group.total * 100), "success": True,
            "is_auth": False, "is_capture": False, "is_standalone_payment": True, "is_voided": False,
            "is_refunded": False, "is_3d_secure": True, "integration_id": 4321, "has_parent_transaction": False,
            "created_at": "2026-11-22T10:00:00", "currency": "EGP", "error_occured": False, "owner": 1,
            "order": {"id": 9, "merchant_order_id": f"{group.number}-{group.access_token[:8]}"},
            "source_data": {"pan": "2346", "sub_type": "MasterCard", "type": "card"},
        }  # fmt: skip
    r = TestClient(app).post(
        "/api/v1/payments/paymob/webhook",
        params={"hmac": sign(obj)},
        json={"type": "TRANSACTION", "obj": obj},
    )
    assert r.json()["matched"] is True
    with SessionLocal() as db:
        group = db.scalar(select(OrderGroup).where(OrderGroup.access_token == data["token"]))
        assert group.payment_status == "paid"
        assert all(o.payment_status == "paid" and o.status == "placed" for o in group.orders)


# ---------- size-chart admin ----------


def test_size_chart_admin_crud_and_csv(wardrobe) -> None:
    with SessionLocal() as db:
        delta = db.scalar(select(Brand.id).where(Brand.slug == f"{PREFIX}delta"))
        trousers_cat = db.scalar(select(Category.id).where(Category.slug == "trousers"))
    editor = staff_signed_in("editor")
    bad = editor.post(
        f"/api/v1/admin/brands/{delta}/size-charts",
        json={"sizes": {"30": {"waist": 999}}},
        headers=CSRF,
    )
    assert bad.status_code == 422
    body = {
        "category_id": str(trousers_cat),
        "sizes": {"30": {"waist": 78, "hip": 98}, "32": {"waist": 83, "hip": 103}},
    }
    r = editor.post(f"/api/v1/admin/brands/{delta}/size-charts", json=body, headers=CSRF)
    assert r.status_code == 201 and r.json()["size_order"] == ["30", "32"]
    assert (
        editor.post(
            f"/api/v1/admin/brands/{delta}/size-charts", json=body, headers=CSRF
        ).status_code
        == 409
    )
    advice = (
        TestClient(app)
        .post(
            "/api/v1/fit/recommend",
            json={"slugs": [f"{PREFIX}trousers"], "body": {"waist": 80, "hip": 98}},
        )
        .json()
    )
    assert advice[f"{PREFIX}trousers"]["size"] == "32"  # 80 + 2 cm → 82 ≈ 83

    csv_text = "size,waist,hip\n30,77,97\n32,82,102\n34,87,107\n"
    r = editor.post(
        f"/api/v1/admin/brands/{delta}/size-charts/csv",
        files={"file": ("chart.csv", io.BytesIO(csv_text.encode()), "text/csv")},
        data={"category_id": str(trousers_cat), "basis": "garment"},
        headers=CSRF,
    )
    assert r.status_code in (200, 201) and r.json()["size_order"] == [
        "30",
        "32",
        "34",
    ]  # replaced, not duplicated
    assert len(editor.get(f"/api/v1/admin/brands/{delta}/size-charts").json()) == 1
    assert (
        staff_signed_in("viewer")
        .delete(f"/api/v1/admin/size-charts/{r.json()['id']}", headers=CSRF)
        .status_code
        == 403
    )
