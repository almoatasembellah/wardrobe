"""Production safety checks, the readiness probe and the one-process nightly lock."""

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, production_problems
from app.main import app

SAFE = dict(
    env="production",
    secret_key="x" * 48,
    cookie_secure=True,
    site_url="https://wardrobe.example",
    api_public_url="https://wardrobe.example",
    media_url="https://wardrobe.example/media",
    cors_origins="https://wardrobe.example",
    allow_private_fetch=False,
)


def test_safe_production_settings_pass():
    assert production_problems(Settings(**SAFE)) == []


@pytest.mark.parametrize(
    ("override", "needle"),
    [
        ({"secret_key": "dev-only-insecure-secret-change-me"}, "SECRET_KEY"),
        ({"secret_key": "short"}, "SECRET_KEY"),
        ({"cookie_secure": False}, "COOKIE_SECURE"),
        ({"allow_private_fetch": True}, "PRIVATE_FETCH"),
        ({"site_url": "http://wardrobe.example"}, "SITE_URL"),
        ({"media_url": "http://localhost:8000/media"}, "MEDIA_URL"),
        ({"cors_origins": "https://wardrobe.example,http://localhost:3100"}, "CORS"),
    ],
)
def test_each_unsafe_setting_is_named(override, needle):
    problems = production_problems(Settings(**{**SAFE, **override}))
    assert any(needle in p for p in problems), problems


def test_ready_reports_database_and_migrations():
    res = TestClient(app).get("/ready")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["status"] == "ok"
    assert body["checks"]["database"] == "ok"
    assert body["checks"]["migrations"] == "ok"


def test_ready_fails_when_migrations_are_behind(monkeypatch):
    import app.main as main

    monkeypatch.setattr(main, "_HEAD", "not-the-current-revision")
    res = TestClient(app).get("/ready")
    assert res.status_code == 503
    assert res.json()["checks"]["migrations"].startswith("behind")


def test_nightly_refresh_skipped_while_another_process_holds_the_lock(monkeypatch):
    from sqlalchemy import text

    from app.db.session import SessionLocal
    from app.services import sync

    started: list[str] = []
    monkeypatch.setattr(sync, "due", lambda db, now=None: True)
    monkeypatch.setattr(sync, "set_settings", lambda db, values: None)
    monkeypatch.setattr(sync, "start", lambda trigger="manual": started.append(trigger) or 1)
    now = datetime(2026, 11, 30, 1, 0, tzinfo=timezone.utc)

    with SessionLocal() as other:  # "the other API process" holds the lock
        other.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": sync._SCHEDULE_LOCK})
        assert sync.tick(now) is False
        other.rollback()
    assert started == []
    assert sync.tick(now) is True
    assert started == ["schedule"]
