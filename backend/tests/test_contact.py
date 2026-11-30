"""Public request form and the admin Requests inbox."""

import secrets

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select, text

from app.api.v1 import contact as contact_api
from app.core.security import hash_password
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import AuditLog, ContactRequest, User

try:
    with engine.connect() as _c:
        _c.execute(text("SELECT 1 FROM contact_requests LIMIT 1"))
    DB_OK = True
except Exception:  # noqa: BLE001
    DB_OK = False

pytestmark = pytest.mark.skipif(not DB_OK, reason="PostgreSQL with migrations not available")

CSRF = {"X-Dolaba-Admin": "1"}
PASSWORDS = {role: secrets.token_urlsafe(16) for role in ("editor", "viewer")}
MARK = "contact-test.example"


def staff_email(role: str) -> str:
    return f"test-req-{role}@dolaba.test"


@pytest.fixture(autouse=True)
def clean():
    contact_api._sent.clear()
    with SessionLocal() as db, db.begin():
        db.execute(delete(ContactRequest).where(ContactRequest.email.like(f"%@{MARK}")))
        db.execute(delete(User).where(User.email.like("test-req-%@dolaba.test")))
        for role, pw in PASSWORDS.items():
            db.add(User(email=staff_email(role), role=role, password_hash=hash_password(pw)))
    yield
    contact_api._sent.clear()
    with SessionLocal() as db, db.begin():
        db.execute(delete(ContactRequest).where(ContactRequest.email.like(f"%@{MARK}")))
        db.execute(delete(User).where(User.email.like("test-req-%@dolaba.test")))


def payload(**over) -> dict:
    body = {
        "name": "Mona",
        "email": f"Mona@{MARK}",
        "brand_name": "Nile Linen",
        "topic": "brand_listing",
        "message": "We'd like our store listed.",
        "locale": "en",
    }
    body.update(over)
    return body


def signed_in(role: str) -> TestClient:
    client = TestClient(app)
    r = client.post(
        "/api/v1/admin/auth/login",
        json={"email": staff_email(role), "password": PASSWORDS[role]},
    )
    assert r.status_code == 200, r.text
    return client


def test_request_is_saved() -> None:
    r = TestClient(app).post("/api/v1/contact", json=payload())
    assert r.status_code == 202
    with SessionLocal() as db:
        row = db.scalars(select(ContactRequest).where(ContactRequest.email == f"mona@{MARK}")).one()
        assert (
            row.status == "new" and row.topic == "brand_listing" and row.brand_name == "Nile Linen"
        )


def test_validation() -> None:
    client = TestClient(app)
    assert client.post("/api/v1/contact", json=payload(email="not-an-email")).status_code == 422
    assert client.post("/api/v1/contact", json=payload(message="")).status_code == 422
    assert client.post("/api/v1/contact", json=payload(topic="hack")).status_code == 422


def test_honeypot_stores_nothing() -> None:
    r = TestClient(app).post("/api/v1/contact", json=payload(website="http://spam.example"))
    assert r.status_code == 202
    with SessionLocal() as db:
        assert (
            db.scalar(select(ContactRequest).where(ContactRequest.email.like(f"%@{MARK}"))) is None
        )


def test_rate_limited() -> None:
    client = TestClient(app)
    codes = [client.post("/api/v1/contact", json=payload()).status_code for _ in range(6)]
    assert codes[:5] == [202] * 5 and codes[5] == 429


def test_inbox_requires_staff_and_editor_can_mark_handled() -> None:
    TestClient(app).post("/api/v1/contact", json=payload())
    assert TestClient(app).get("/api/v1/admin/requests").status_code == 401

    viewer = signed_in("viewer")
    page = viewer.get("/api/v1/admin/requests?status=new").json()
    item = next(i for i in page["items"] if i["email"] == f"mona@{MARK}")
    assert (
        viewer.patch(
            f"/api/v1/admin/requests/{item['id']}", json={"status": "handled"}, headers=CSRF
        ).status_code
        == 403
    )

    editor = signed_in("editor")
    assert (
        editor.patch(f"/api/v1/admin/requests/{item['id']}", json={"status": "handled"}).status_code
        == 403
    )  # no CSRF header
    assert (
        editor.patch(
            f"/api/v1/admin/requests/{item['id']}", json={"status": "handled"}, headers=CSRF
        ).status_code
        == 204
    )
    with SessionLocal() as db:
        assert db.get(ContactRequest, item["id"]).status == "handled"
        assert db.scalar(
            select(AuditLog).where(
                AuditLog.entity_id == item["id"], AuditLog.action == "request.update"
            )
        )
    assert "new_requests" in editor.get("/api/v1/admin/overview").json()
