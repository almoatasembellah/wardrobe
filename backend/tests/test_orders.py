"""Buying on Dolaba: settings, checkout, Paymob signatures, forwarding to brands, manual orders."""

import hashlib
import hmac
import json
from decimal import Decimal

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.api.v1 import orders as orders_api
from app.db.session import SessionLocal
from app.main import app
from app.models import AppSetting, Brand, Order, Product, ProductVariant
from app.services import orders as order_service
from app.services import payments
from tests.test_admin import CSRF, signed_in, staff  # noqa: F401 — fixtures reused
from tests.test_image_search import DB_OK

pytestmark = pytest.mark.skipif(not DB_OK, reason="PostgreSQL with migrations not available")

HMAC_SECRET = "test-hmac-secret-for-dolaba"
CUSTOMER = {
    "name": "Al-Mutasim Bellah",
    "phone": "01000000000",
    "email": "al-mutasim@orders-test.example",
    "city": "Cairo",
    "address": "Zamalek, Cairo",
}


@pytest.fixture
def shop(monkeypatch):
    """An orderable product (2 sizes) of a brand that accepts orders; checkout with COD on."""
    monkeypatch.setattr(order_service, "forward_in_background", lambda order_id: None)
    orders_api._placed.clear()
    with SessionLocal() as db, db.begin():
        db.execute(delete(AppSetting).where(AppSetting.key == "payments"))
        brand = Brand(
            name="AMB Orders Brand",
            slug="amb-orders-brand",
            status="active",
            accepts_orders=True,
            order_webhook_url="https://brand.example/orders",
            order_webhook_secret="brand-secret",
            order_whatsapp="01011112222",
        )
        db.add(brand)
        db.flush()
        product = Product(
            brand_id=brand.id, name="AMB Linen Shirt", slug="amb-linen-shirt", status="active"
        )
        db.add(product)
        db.flush()
        for size in ("M", "L"):
            db.add(
                ProductVariant(
                    product_id=product.id,
                    size=size,
                    price=Decimal("750.00"),
                    currency="EGP",
                    availability="available",
                )
            )
        payments.update_settings(
            db, {"checkout_enabled": True, "cod_enabled": True, "shipping_fee": "50"}
        )
    with SessionLocal() as db:
        ids = (
            db.scalar(select(Brand.id).where(Brand.slug == "amb-orders-brand")),
            db.scalar(select(Product.id).where(Product.slug == "amb-linen-shirt")),
        )
    yield ids
    with SessionLocal() as db, db.begin():
        db.execute(delete(Order).where(Order.brand_id == ids[0]))
        db.execute(delete(ProductVariant).where(ProductVariant.product_id == ids[1]))
        db.execute(delete(Product).where(Product.id == ids[1]))
        db.execute(delete(Brand).where(Brand.id == ids[0]))
        db.execute(delete(AppSetting).where(AppSetting.key == "payments"))


def variants(product_id):
    with SessionLocal() as db:
        return {
            v.size: str(v.id)
            for v in db.scalars(
                select(ProductVariant).where(ProductVariant.product_id == product_id)
            )
        }


def order_body(product_id, method="cod", **over):
    body = {
        "product_slug": "amb-linen-shirt",
        "variant_id": variants(product_id)["M"],
        "quantity": 2,
        "payment_method": method,
        "customer": CUSTOMER,
        "locale": "en",
    }
    body.update(over)
    return body


# ---------- settings ----------


def test_payment_settings_are_admin_only_and_secrets_hidden(shop) -> None:
    assert signed_in("editor").get("/api/v1/admin/payments/settings").status_code == 403
    admin = signed_in("admin")
    r = admin.patch(
        "/api/v1/admin/payments/settings",
        json={
            "paymob_hmac_secret": HMAC_SECRET,
            "paymob_public_key": "egy_pk_test",
            "paymob_integration_id": "12345",
        },
        headers=CSRF,
    )
    body = r.json()
    assert r.status_code == 200 and body["has_paymob_hmac_secret"] is True
    assert "paymob_hmac_secret" not in body and HMAC_SECRET not in json.dumps(body)
    with SessionLocal() as db:
        stored = db.get(AppSetting, "payments").value["paymob_hmac_secret"]
        assert stored != HMAC_SECRET and payments.secret(db, "paymob_hmac_secret") == HMAC_SECRET
    # Empty value keeps the stored secret.
    admin.patch("/api/v1/admin/payments/settings", json={"paymob_hmac_secret": ""}, headers=CSRF)
    with SessionLocal() as db:
        assert payments.secret(db, "paymob_hmac_secret") == HMAC_SECRET


# ---------- checkout ----------


def test_product_is_orderable_only_when_everything_is_on(shop) -> None:
    client = TestClient(app)
    assert client.get("/api/v1/products/amb-linen-shirt").json()["orderable"] is True
    info = client.get("/api/v1/checkout/amb-linen-shirt").json()
    assert (
        info["methods"] == ["cod"]
        and info["shipping_fee"] == "50.00"
        and len(info["product"]["variants"]) == 2
    )
    with SessionLocal() as db, db.begin():
        db.get(Brand, shop[0]).accepts_orders = False
    assert client.get("/api/v1/products/amb-linen-shirt").json()["orderable"] is False
    assert client.post("/api/v1/orders", json=order_body(shop[1])).status_code == 409


def test_cash_on_delivery_order_uses_database_prices(shop) -> None:
    r = TestClient(app).post("/api/v1/orders", json=order_body(shop[1]) | {"price": "1"})
    assert r.status_code == 201, r.text
    data = r.json()
    assert data["status"] == "placed" and data["total"] == "1550.00"  # 2 × 750 + 50 shipping
    status = TestClient(app).get(f"/api/v1/orders/{data['order']}", params={"token": data["token"]})
    assert status.status_code == 200 and status.json()["items"][0]["size"] == "M"
    assert (
        TestClient(app)
        .get(f"/api/v1/orders/{data['order']}", params={"token": "wrong"})
        .status_code
        == 404
    )


def test_validation_and_size_required(shop) -> None:
    client = TestClient(app)
    assert (
        client.post("/api/v1/orders", json=order_body(shop[1], variant_id=None)).status_code == 422
    )
    assert (
        client.post(
            "/api/v1/orders", json=order_body(shop[1], customer=CUSTOMER | {"phone": "abc"})
        ).status_code
        == 422
    )
    assert (
        client.post("/api/v1/orders", json=order_body(shop[1], method="card")).status_code == 409
    )  # card off


def test_orders_are_rate_limited(shop) -> None:
    client = TestClient(app)
    codes = [client.post("/api/v1/orders", json=order_body(shop[1])).status_code for _ in range(11)]
    assert codes[:10] == [201] * 10 and codes[10] == 429


# ---------- forwarding ----------


def test_forwarding_posts_a_signed_webhook_and_builds_whatsapp_link(shop) -> None:
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["body"], seen["sig"] = request.content, request.headers["X-Dolaba-Signature"]
        return httpx.Response(200)

    data = TestClient(app).post("/api/v1/orders", json=order_body(shop[1])).json()
    with SessionLocal() as db:
        order = db.scalar(select(Order).where(Order.access_token == data["token"]))
        lines = order_service.forward_order(
            db, order, http=httpx.Client(transport=httpx.MockTransport(handler))
        )
        db.commit()
        assert (
            order.status == "forwarded" and order.forwarded_at and "webhook: delivered" in lines[0]
        )
        expected = hmac.new(b"brand-secret", seen["body"], hashlib.sha256).hexdigest()
        assert seen["sig"] == f"sha256={expected}"
        payload = json.loads(seen["body"])
        assert payload["order"] == order.number and payload["items"][0]["quantity"] == 2
        link = order_service.whatsapp_link(order, db.get(Brand, shop[0]))
        assert link.startswith("https://wa.me/201011112222?text=")


# ---------- card payments (Paymob, simulated) ----------


def enable_card():
    with SessionLocal() as db, db.begin():
        payments.update_settings(
            db,
            {
                "card_enabled": True,
                "paymob_public_key": "egy_pk_test",
                "paymob_integration_id": "4321",
                "paymob_secret_key": "egy_sk_test",
                "paymob_hmac_secret": HMAC_SECRET,
            },
        )


def callback_obj(order, success=True, amount=None):
    return {
        "id": 99887766,
        "pending": False,
        "amount_cents": amount if amount is not None else int(order.total * 100),
        "success": success,
        "is_auth": False,
        "is_capture": False,
        "is_standalone_payment": True,
        "is_voided": False,
        "is_refunded": False,
        "is_3d_secure": True,
        "integration_id": 4321,
        "has_parent_transaction": False,
        "created_at": "2026-11-22T10:00:00",
        "currency": "EGP",
        "error_occured": False,
        "owner": 1,
        "order": {"id": 555, "merchant_order_id": f"{order.number}-{order.access_token[:8]}"},
        "source_data": {"pan": "2346", "sub_type": "MasterCard", "type": "card"},
    }


def sign(obj) -> str:
    flat = payments._flatten(obj)
    flat["order"] = obj["order"]["id"]
    return payments.signature(flat, HMAC_SECRET)


def test_card_checkout_creates_intention_and_signed_webhook_marks_paid(shop, monkeypatch) -> None:
    enable_card()
    sent = {}

    def fake_intention(db, order, client=None):
        sent["amount"] = int(order.total * 100)
        order.payment_provider, order.payment_intent_id = "paymob", "pi_test"
        return (
            "https://accept.paymob.com/unifiedcheckout/?publicKey=egy_pk_test&clientSecret=cs_test"
        )

    monkeypatch.setattr(payments, "create_intention", fake_intention)
    data = TestClient(app).post("/api/v1/orders", json=order_body(shop[1], method="card")).json()
    assert data["status"] == "pending_payment" and "unifiedcheckout" in data["redirect_url"]
    assert sent["amount"] == 155000

    with SessionLocal() as db:
        order = db.scalar(select(Order).where(Order.access_token == data["token"]))
        obj = callback_obj(order)
    client = TestClient(app)
    assert (
        client.post(
            "/api/v1/payments/paymob/webhook",
            params={"hmac": "bad"},
            json={"type": "TRANSACTION", "obj": obj},
        ).status_code
        == 401
    )
    # Wrong amount: signed, but not accepted as paid.
    wrong = callback_obj(order, amount=100)
    client.post(
        "/api/v1/payments/paymob/webhook",
        params={"hmac": sign(wrong)},
        json={"type": "TRANSACTION", "obj": wrong},
    )
    with SessionLocal() as db:
        assert db.get(Order, order.id).payment_status == "unpaid"
    r = client.post(
        "/api/v1/payments/paymob/webhook",
        params={"hmac": sign(obj)},
        json={"type": "TRANSACTION", "obj": obj},
    )
    assert r.json()["matched"] is True
    with SessionLocal() as db:
        paid = db.get(Order, order.id)
        assert (paid.payment_status, paid.status, paid.payment_reference) == (
            "paid",
            "placed",
            "99887766",
        )


def test_real_intention_request_shape(shop) -> None:
    enable_card()
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["auth"], seen["body"] = request.headers["Authorization"], json.loads(request.content)
        return httpx.Response(201, json={"id": "pi_1", "client_secret": "cs_1"})

    data = TestClient(app).post("/api/v1/orders", json=order_body(shop[1])).json()
    with SessionLocal() as db:
        order = db.scalar(select(Order).where(Order.access_token == data["token"]))
        url = payments.create_intention(
            db, order, client=httpx.Client(transport=httpx.MockTransport(handler))
        )
    assert seen["auth"] == "Token egy_sk_test"
    assert seen["body"]["amount"] == 155000 and seen["body"]["payment_methods"] == [4321]
    assert seen["body"]["special_reference"].startswith(order.number)
    assert url.endswith("publicKey=egy_pk_test&clientSecret=cs_1")


def test_redirect_signature_confirms_payment(shop) -> None:
    enable_card()
    with SessionLocal() as db, db.begin():
        product = db.get(Product, shop[1])
        order = order_service.create_order(
            db,
            lines=[order_service.Line(product, None, 1)],
            customer=CUSTOMER,
            payment_method="card",
        )
        number, token, cents = order.number, order.access_token, int(order.total * 100)
    params = {k: "" for k in payments.HMAC_FIELDS} | {
        "amount_cents": str(cents), "success": "true", "pending": "false", "id": "777", "order": "1",
    }  # fmt: skip
    params["hmac"] = payments.signature(params, HMAC_SECRET)
    r = TestClient(app).post(
        "/api/v1/payments/paymob/return", json={"order": number, "token": token, "params": params}
    )
    assert r.json()["payment_status"] == "paid"


# ---------- admin ----------


def test_manual_order_and_status_changes(shop) -> None:
    vid = variants(shop[1])["L"]
    body = {
        "items": [
            {"product_id": str(shop[1]), "variant_id": vid, "quantity": 1, "unit_price": "700"}
        ],
        "customer": CUSTOMER,
        "payment_method": "paid_elsewhere",
        "payment_status": "paid",
        "shipping_fee": "0",
    }
    assert (
        signed_in("viewer").post("/api/v1/admin/orders", json=body, headers=CSRF).status_code == 403
    )
    editor = signed_in("editor")
    r = editor.post("/api/v1/admin/orders", json=body, headers=CSRF)
    assert r.status_code == 201, r.text
    order = r.json()
    assert (order["source"], order["status"], order["payment_status"], order["total"]) == (
        "manual",
        "placed",
        "paid",
        "700.00",
    )
    assert order["whatsapp_link"].startswith("https://wa.me/2010")
    r = editor.patch(
        f"/api/v1/admin/orders/{order['id']}", json={"status": "shipped"}, headers=CSRF
    )
    assert r.json()["status"] == "shipped"
    listed = editor.get("/api/v1/admin/orders", params={"q": order["number"]}).json()
    assert listed["total"] == 1 and listed["items"][0]["brand_name"] == "AMB Orders Brand"
    picker = editor.get("/api/v1/admin/orders-products", params={"q": "AMB Linen"}).json()
    assert picker[0]["variants"]


def test_payment_reference_with_a_dash_in_the_token_is_matched(shop) -> None:
    """URL-safe tokens can contain '-': the reference must still find its order."""
    from app.api.v1.orders import _find_paid_order

    data = TestClient(app).post("/api/v1/orders", json=order_body(shop[1])).json()
    with SessionLocal() as db:
        order = db.scalar(select(Order).where(Order.access_token == data["token"]))
        order.access_token = "ab-cd_ef" + order.access_token[8:]
        db.commit()
        assert _find_paid_order(db, f"{order.number}-ab-cd_ef").id == order.id
        assert _find_paid_order(db, f"{order.number}-zz-zz_zz") is None
