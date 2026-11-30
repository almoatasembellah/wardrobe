"""Photo-search indexer controls: settings, kept copies, per-product runs, auto-index hooks."""

import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import delete, select

from app.db.session import SessionLocal
from app.main import app
from app.models import AppSetting, Brand, Product, ProductImage, ProductImageEmbedding
from app.vision import control, indexer
from app.vision.indexer import index_images
from tests.test_admin import CSRF, signed_in, staff  # noqa: F401 — fixtures reused
from tests.test_image_search import DB_OK, FAKE, FAKE_ROWS

pytestmark = pytest.mark.skipif(not DB_OK, reason="PostgreSQL with migrations not available")


def png(color: tuple[int, int, int]) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (40, 40), color).save(buf, "PNG")
    return buf.getvalue()


@pytest.fixture
def clean_settings():
    with SessionLocal() as db, db.begin():
        db.execute(delete(AppSetting).where(AppSetting.key == "vision"))
    yield
    with SessionLocal() as db, db.begin():
        db.execute(delete(AppSetting).where(AppSetting.key == "vision"))
        db.execute(FAKE_ROWS)


@pytest.fixture
def store_product():
    """A live product with one store photo (link_only) on a live brand."""
    with SessionLocal() as db, db.begin():
        brand = Brand(name="Al-Mutasim Bellah Index Test", slug="amb-index-test", status="active")
        db.add(brand)
        db.flush()
        product = Product(
            brand_id=brand.id, name="AMB Test Tee", slug="amb-index-test-tee", status="active"
        )
        db.add(product)
        db.flush()
        img = ProductImage(
            product_id=product.id,
            image_url="https://cdn.store.example/amb-tee.png",
            image_role="main",
            usage_permission_status="link_only",
        )
        db.add(img)
        db.flush()
        ids = (brand.id, product.id, img.id)
    yield ids
    with SessionLocal() as db, db.begin():
        db.execute(delete(ProductImageEmbedding).where(ProductImageEmbedding.product_id == ids[1]))
        db.execute(delete(ProductImage).where(ProductImage.product_id == ids[1]))
        db.execute(delete(Product).where(Product.id == ids[1]))
        db.execute(delete(Brand).where(Brand.id == ids[0]))


def test_settings_default_and_store_photo_switch(clean_settings) -> None:
    with SessionLocal() as db:
        assert control.get_vision_settings(db) == {"auto_index": True, "include_store_photos": True}
        assert "link_only" in control.embeddable_permissions(db)
        control.set_vision_settings(db, {"include_store_photos": False, "unknown": True})
        db.commit()
        assert "link_only" not in control.embeddable_permissions(db)
        assert "unknown" not in control.get_vision_settings(db)


def test_store_photos_are_indexed_and_the_file_is_kept(clean_settings, store_product) -> None:
    _, product_id, image_id = store_product
    data = png((200, 40, 40))
    calls = []

    def fetch(url: str) -> bytes:
        calls.append(url)
        return data

    with SessionLocal() as db:
        perms = control.embeddable_permissions(db)
        report = index_images(db, FAKE, fetch=fetch, permissions=perms, product_ids=[product_id])
        assert report.embedded == 1 and calls == ["https://cdn.store.example/amb-tee.png"]
        img = db.get(ProductImage, image_id)
        kept = indexer.KEEP_ROOT / img.cached_path
        assert img.cached_path.startswith("indexed/") and kept.read_bytes() == data
        assert "dolaba-test-media-" in str(indexer.KEEP_ROOT)  # never the real media folder

        # Rebuild: the kept copy is used, nothing is downloaded again.
        db.execute(FAKE_ROWS)
        db.commit()
        calls.clear()
        report = index_images(db, FAKE, fetch=fetch, permissions=perms, product_ids=[product_id])
        assert report.embedded == 1 and calls == []


def test_store_photos_skipped_when_switched_off(clean_settings, store_product) -> None:
    with SessionLocal() as db:
        control.set_vision_settings(db, {"include_store_photos": False})
        db.commit()
        perms = control.embeddable_permissions(db)
        report = index_images(
            db,
            FAKE,
            fetch=lambda u: png((1, 2, 3)),
            permissions=perms,
            product_ids=[store_product[1]],
        )
        assert report.embedded == 0


def test_only_live_products_are_indexed(clean_settings, store_product) -> None:
    _, product_id, _ = store_product
    with SessionLocal() as db:
        db.get(Product, product_id).status = "review"
        db.commit()
        report = index_images(
            db,
            FAKE,
            fetch=lambda u: png((9, 9, 9)),
            permissions=["link_only"],
            product_ids=[product_id],
        )
        assert report.embedded == 0


def test_stop_ends_the_run_between_batches(clean_settings, store_product) -> None:
    with SessionLocal() as db:
        report = index_images(
            db,
            FAKE,
            fetch=lambda u: png((5, 5, 5)),
            permissions=["link_only"],
            product_ids=[store_product[1]],
            should_stop=lambda: True,
        )
        assert report.stopped and report.embedded == 0


def test_publishing_queues_photos_when_auto_index_is_on(
    clean_settings, store_product, monkeypatch
) -> None:
    started = []
    monkeypatch.setattr(control.vision_embedder, "_instance", object())  # "model loaded"
    monkeypatch.setattr(
        control, "start", lambda mode="missing", ids=None: started.append((mode, list(ids)))
    )
    _, product_id, _ = store_product
    with SessionLocal() as db:
        db.get(Product, product_id).status = "review"
        db.commit()

    editor = signed_in("editor")
    r = editor.patch(
        f"/api/v1/admin/products/{product_id}", json={"status": "active"}, headers=CSRF
    )
    assert r.status_code == 200
    assert started == [("products", [product_id])]

    with SessionLocal() as db:
        control.set_vision_settings(db, {"auto_index": False})
        db.commit()
    started.clear()
    editor.patch(f"/api/v1/admin/products/{product_id}", json={"status": "review"}, headers=CSRF)
    editor.patch(f"/api/v1/admin/products/{product_id}", json={"status": "active"}, headers=CSRF)
    assert started == []


def test_admin_vision_endpoints(clean_settings) -> None:
    assert TestClient(app).get("/api/v1/admin/vision").status_code == 401
    viewer = signed_in("viewer")
    body = viewer.get("/api/v1/admin/vision").json()
    assert set(body) >= {"model", "loaded", "settings", "coverage", "run"}
    assert body["settings"]["auto_index"] is True
    # Settings are admin-only; the change is audited.
    assert (
        viewer.patch(
            "/api/v1/admin/vision/settings", json={"auto_index": False}, headers=CSRF
        ).status_code
        == 403
    )
    admin = signed_in("admin")
    r = admin.patch("/api/v1/admin/vision/settings", json={"auto_index": False}, headers=CSRF)
    assert r.status_code == 200 and r.json()["settings"]["auto_index"] is False
    assert (
        admin.post("/api/v1/admin/vision/stop", headers=CSRF).status_code == 409
    )  # nothing running
    with SessionLocal() as db:
        assert (
            db.scalar(select(AppSetting).where(AppSetting.key == "vision")).value["auto_index"]
            is False
        )
