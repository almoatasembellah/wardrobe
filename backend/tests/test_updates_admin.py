"""Prices & stock schedule settings: admin only."""

import pytest
from sqlalchemy import delete

from app.db.session import SessionLocal
from app.models import AppSetting
from tests.test_admin import CSRF, staff  # noqa: F401 — creates the staff test accounts
from tests.test_admin import signed_in as staff_signed_in
from tests.test_image_search import DB_OK

pytestmark = pytest.mark.skipif(not DB_OK, reason="PostgreSQL with migrations not available")


@pytest.fixture
def clean_sync():
    with SessionLocal() as db, db.begin():
        db.execute(delete(AppSetting).where(AppSetting.key == "sync"))
    yield
    with SessionLocal() as db, db.begin():
        db.execute(delete(AppSetting).where(AppSetting.key == "sync"))


def test_schedule_settings_are_admin_only(clean_sync) -> None:
    assert (
        staff_signed_in("editor")
        .patch("/api/v1/admin/updates/settings", json={"hour": 4}, headers=CSRF)
        .status_code
        == 403
    )
    r = staff_signed_in("admin").patch(
        "/api/v1/admin/updates/settings", json={"hour": 4}, headers=CSRF
    )
    assert r.status_code == 200 and r.json()["settings"]["hour"] == 4
