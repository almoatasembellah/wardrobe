"""Admin sessions end on logout, password change and role change (session_version)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.security import SESSION_COOKIE
from app.db.session import SessionLocal
from app.main import app
from app.models import User
from tests.test_admin import (
    CSRF,
    PASSWORDS,
    email,
    signed_in,
    staff,  # noqa: F401 — creates the staff test accounts
)
from tests.test_image_search import DB_OK

pytestmark = pytest.mark.skipif(not DB_OK, reason="PostgreSQL with migrations not available")


def _stolen_copy(client: TestClient) -> TestClient:
    """A second client holding the same cookie (e.g. a copied or stolen cookie)."""
    other = TestClient(app)
    other.cookies.set(SESSION_COOKIE, client.cookies.get(SESSION_COOKIE))
    return other


def test_logout_ends_the_session_everywhere() -> None:
    client = signed_in("viewer")
    copy = _stolen_copy(client)
    assert copy.get("/api/v1/admin/auth/me").status_code == 200
    assert client.post("/api/v1/admin/auth/logout", headers=CSRF).status_code == 204
    assert copy.get("/api/v1/admin/auth/me").status_code == 401
    # Signing in again works and gives a fresh session.
    assert signed_in("viewer").get("/api/v1/admin/auth/me").status_code == 200


def test_password_change_by_admin_ends_old_sessions() -> None:
    editor = signed_in("editor")
    assert editor.get("/api/v1/admin/auth/me").status_code == 200
    with SessionLocal() as db:
        editor_id = db.scalar(select(User.id).where(User.email == email("editor")))
    admin = signed_in("admin")
    r = admin.patch(
        f"/api/v1/admin/users/{editor_id}", json={"password": PASSWORDS["editor"]}, headers=CSRF
    )
    assert r.status_code == 200, r.text
    assert editor.get("/api/v1/admin/auth/me").status_code == 401


def test_old_tokens_without_a_version_still_match_version_zero() -> None:
    # Tokens issued before this change carry no "sv": they count as version 0.
    import jwt

    from app.core.config import get_settings
    from app.core.security import decode_session_token

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email("viewer")))
    token = jwt.encode(
        {"sub": str(user.id), "aud": "dolaba-admin", "exp": 4102444800},
        get_settings().secret_key,
        algorithm="HS256",
    )
    assert decode_session_token(token) == (user.id, 0)
