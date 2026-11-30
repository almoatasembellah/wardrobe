"""Prices & stock: hand edits survive store syncs, the changes feed, the nightly schedule."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.main import app
from app.models import AppSetting, ProductVariant
from app.services import sync
from tests.test_import import (  # noqa: F401 — fixtures reused
    CSRF,
    DB_OK,
    brand_id,
    run,
    setup_data,
    signed_in,
    source,
    store,
)

pytestmark = pytest.mark.skipif(not DB_OK, reason="PostgreSQL with migrations not available")


def variant(sku: str) -> ProductVariant:
    with SessionLocal() as db:
        return db.scalar(select(ProductVariant).where(ProductVariant.sku == sku))


def test_hand_edit_is_kept_when_the_store_syncs(source, store) -> None:
    run(source)
    client = signed_in()
    v = variant("LRS-M-BEI")
    r = client.patch(f"/api/v1/admin/variants/{v.id}", json={"price": "999.00"}, headers=CSRF)
    assert r.status_code == 200 and r.json()["manual_override"] is True

    # The store changes both sizes; only the size nobody touched follows the store.
    store.products[0]["variants"][0]["price"] = "1100.00"
    store.products[0]["variants"][1]["price"] = "1050.00"
    run(source)
    assert str(variant("LRS-M-BEI").price) == "999.00"
    assert str(variant("LRS-L-BEI").price) == "1050.00"

    # Unlock: the next sync takes the store's price again.
    client.patch(f"/api/v1/admin/variants/{v.id}", json={"manual_override": False}, headers=CSRF)
    store.products[0]["variants"][0]["price"] = "1090.00"
    run(source)
    assert str(variant("LRS-M-BEI").price) == "1090.00"


def test_changes_feed_reports_price_discount_and_stock(source, store) -> None:
    run(source)
    first = store.products[0]["variants"]
    first[0]["price"], first[0]["compare_at_price"] = "1000.00", "1500.00"  # cheaper, still on sale
    first[1]["available"] = True  # L back in stock
    store.products[1]["variants"][0]["available"] = False  # tote sold out
    store.products[1]["variants"][0]["compare_at_price"] = "800.00"  # and now discounted
    run(source)

    feed = (
        signed_in()
        .get("/api/v1/admin/updates/changes", params={"days": 1, "brand_id": brand_id()})
        .json()
    )
    kinds = {(i["product"], i["size"] or i["color"]): set(i["kinds"]) for i in feed["items"]}
    assert "price_down" in kinds[("Linen Resort Shirt", "M")]
    assert "back_in_stock" in kinds[("Linen Resort Shirt", "L")]
    assert {"sold_out", "discount_started"} <= kinds[("Canvas Tote Bag", "Black")]
    assert feed["counts"]["sold_out"] >= 1
    only = (
        signed_in()
        .get(
            "/api/v1/admin/updates/changes",
            params={"days": 1, "kind": "sold_out", "brand_id": brand_id()},
        )
        .json()
    )
    assert all("sold_out" in i["kinds"] for i in only["items"])


def test_quick_edit_list_filters_and_bulk_sold_out(source, store) -> None:
    run(source)
    client = signed_in()
    sold = client.get(
        "/api/v1/admin/updates/products", params={"brand_id": brand_id(), "show": "sold_out"}
    ).json()
    assert [p["name"] for p in sold["items"]] == ["Linen Resort Shirt"]  # its L is sold out
    disc = client.get(
        "/api/v1/admin/updates/products", params={"brand_id": brand_id(), "show": "discounted"}
    ).json()
    assert [p["name"] for p in disc["items"]] == ["Linen Resort Shirt"]

    tote = client.get(
        "/api/v1/admin/updates/products", params={"brand_id": brand_id(), "q": "Tote"}
    ).json()["items"][0]
    r = client.post(
        f"/api/v1/admin/updates/products/{tote['id']}/stock",
        json={"availability": "unavailable"},
        headers=CSRF,
    )
    assert all(
        v["availability"] == "unavailable" and v["manual_override"] for v in r.json()["variants"]
    )
    manual = client.get(
        "/api/v1/admin/updates/products", params={"brand_id": brand_id(), "show": "manual"}
    ).json()
    assert [p["name"] for p in manual["items"]] == ["Canvas Tote Bag"]


def test_status_and_refresh_endpoints(source, store, monkeypatch) -> None:
    client = signed_in()
    body = client.get("/api/v1/admin/updates/status").json()
    assert body["settings"]["auto_enabled"] is True and body["settings"]["hour"] == 3
    assert any(s["brand_name"] for s in body["sources"])
    started = []
    monkeypatch.setattr(
        sync,
        "start",
        lambda brand_id=None, trigger="manual": started.append((brand_id, trigger)) or 1,
    )
    r = client.post("/api/v1/admin/updates/refresh", json={"brand_id": brand_id()}, headers=CSRF)
    assert r.status_code == 202 and started[0][1] == "manual"
    assert TestClient(app).get("/api/v1/admin/updates/status").status_code == 401


@pytest.fixture
def clean_sync():
    with SessionLocal() as db, db.begin():
        db.execute(delete(AppSetting).where(AppSetting.key == "sync"))
    yield
    with SessionLocal() as db, db.begin():
        db.execute(delete(AppSetting).where(AppSetting.key == "sync"))


def test_nightly_schedule_runs_once_at_the_chosen_hour(clean_sync, monkeypatch) -> None:
    cairo = ZoneInfo("Africa/Cairo")
    started = []
    monkeypatch.setattr(
        sync, "start", lambda brand_id=None, trigger="manual": started.append(trigger) or 1
    )
    at_two = datetime(2026, 11, 23, 2, 30, tzinfo=cairo).astimezone(timezone.utc)
    at_three = datetime(2026, 11, 23, 3, 10, tzinfo=cairo).astimezone(timezone.utc)
    assert sync.tick(at_two) is False
    assert sync.tick(at_three) is True and started == ["schedule"]
    assert sync.tick(at_three) is False  # once per night
    with SessionLocal() as db:
        assert sync.next_run(db, at_three).date().isoformat() == "2026-11-24"
        sync.set_settings(db, {"auto_enabled": False})
        db.commit()
        assert sync.next_run(db) is None
