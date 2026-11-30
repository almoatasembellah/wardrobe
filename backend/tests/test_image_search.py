"""Image search integration tests with a deterministic stand-in embedder (no torch needed)."""

import io
import math

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import delete, select, text

from app.api.v1.image_search import vision_embedder
from app.db.session import SessionLocal, engine
from app.main import app
from app.models import Product, ProductImage, ProductImageEmbedding
from app.seed import demo, demo_images, seed
from app.vision.indexer import MEDIA_ROOT, index_images, pending_images

try:
    with engine.connect() as _c:
        _c.execute(text("SELECT 1 FROM product_image_embeddings LIMIT 1"))
    DB_OK = True
except Exception:  # noqa: BLE001
    DB_OK = False

pytestmark = pytest.mark.skipif(not DB_OK, reason="PostgreSQL with migrations not available")


class ThumbnailEmbedder:
    """16×16 RGB thumbnail = 768 numbers, L2-normalized. Identical images → similarity 1."""

    model_name = "test-thumbnail"
    dim = 768

    def embed_images(self, images):
        out = []
        for img in images:
            px = [c / 255 for p in img.resize((16, 16)).getdata() for c in p]
            norm = math.sqrt(sum(v * v for v in px)) or 1.0
            out.append([v / norm for v in px])
        return out


FAKE = ThumbnailEmbedder()
FAKE_ROWS = delete(ProductImageEmbedding).where(ProductImageEmbedding.model == FAKE.model_name)


@pytest.fixture(scope="module")
def client():
    with SessionLocal() as db, db.begin():
        seed.seed_categories(db)
        seed.seed_colors(db)
        seed.seed_attributes(db)
    with SessionLocal() as db, db.begin():
        demo.load(db)
    with SessionLocal() as db, db.begin():
        demo_images.attach(db)
    with SessionLocal() as db:
        db.execute(
            delete(ProductImageEmbedding).where(ProductImageEmbedding.model == FAKE.model_name)
        )
        db.commit()
        report = index_images(db, FAKE)
        assert report.failed == []
        assert report.embedded >= 12  # every demo product has at least one image

    app.dependency_overrides[vision_embedder] = lambda: FAKE
    yield TestClient(app)
    app.dependency_overrides.pop(vision_embedder, None)
    with SessionLocal() as db:
        db.execute(
            delete(ProductImageEmbedding).where(ProductImageEmbedding.model == FAKE.model_name)
        )
        db.commit()


def demo_png(slug: str) -> bytes:
    return (MEDIA_ROOT / "demo" / f"{slug}.png").read_bytes()


def post(client: TestClient, data: bytes, params: dict | None = None, name: str = "photo.png"):
    return client.post(
        "/api/v1/search/image", params=params or {}, files={"image": (name, data, "image/png")}
    )


def test_same_image_ranks_first(client: TestClient) -> None:
    r = post(client, demo_png("qahira-leather-mini-crossbody-bag-women")).json()
    top = r["items"][0]
    assert top["slug"] == "qahira-leather-mini-crossbody-bag-women"
    assert r["similarity"][top["id"]] == pytest.approx(1.0, abs=1e-3)
    assert r["total"] == 12  # one result per product, however many images it has
    assert r["model"] == FAKE.model_name


def test_results_are_ordered_by_similarity(client: TestClient) -> None:
    r = post(client, demo_png("delta-run-pace-runner-men")).json()
    scores = [r["similarity"][p["id"]] for p in r["items"]]
    assert scores == sorted(scores, reverse=True)


def test_optional_material_filter(client: TestClient) -> None:
    r = post(client, demo_png("qahira-leather-classic-leather-belt-men"), {"material": "cotton"})
    slugs = {p["slug"] for p in r.json()["items"]}
    assert slugs == {
        "nile-thread-essential-cotton-tee-men",
        "nile-thread-essential-cotton-tee-women",
    }


def test_existing_filters_combine(client: TestClient) -> None:
    r = post(client, demo_png("nile-thread-essential-cotton-tee-men"), {"category": "bags"})
    assert {p["category_slug"] for p in r.json()["items"]} == {"crossbody", "handbags"}


def test_lossy_jpeg_reencode_still_matches(client: TestClient) -> None:
    img = Image.open(io.BytesIO(demo_png("nile-thread-linen-midi-dress-women"))).convert("RGB")
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=70)  # lossy re-encode, like a phone photo
    r = post(client, buf.getvalue(), name="photo.jpg").json()
    assert r["items"][0]["slug"] == "nile-thread-linen-midi-dress-women"


def test_invalid_upload_is_rejected(client: TestClient) -> None:
    r = post(client, b"not an image", name="evil.png")
    assert r.status_code == 422


def test_indexing_is_idempotent(client: TestClient) -> None:
    with SessionLocal() as db:
        assert index_images(db, FAKE).embedded == 0


def test_images_without_usage_basis_are_not_embedded(client: TestClient) -> None:
    with SessionLocal() as db:
        product = db.scalars(select(Product).where(Product.slug.like("delta-run-%"))).first()
        extra = ProductImage(
            product_id=product.id,
            image_url="https://example.com/unlicensed.jpg",
            usage_permission_status="unknown",
        )
        db.add(extra)
        db.flush()
        try:
            assert extra.id not in {i.id for i in pending_images(db, FAKE.model_name)}
        finally:
            db.rollback()


def test_index_path_ranks_like_the_exact_scan(client: TestClient, monkeypatch) -> None:
    from app.services import visual_search

    photo = demo_png("delta-run-pace-runner-men")
    exact = post(client, photo).json()
    monkeypatch.setattr(visual_search, "EXACT_SCAN_MAX", 0)  # "big catalogue": use the index
    visual_search._counts.clear()
    used: list[bool] = []
    real_ranked = visual_search.ranked

    def spy(*a, **k):
        used.append(k.get("use_index"))
        return real_ranked(*a, **k)

    monkeypatch.setattr(visual_search, "ranked", spy)
    indexed = post(client, photo, {"page_size": "5"}).json()
    assert used[0] is True
    assert [p["id"] for p in indexed["items"]] == [p["id"] for p in exact["items"][:5]]
    # Asking for more products than the index candidates hold falls back to the exact scan.
    used.clear()
    post(client, photo, {"page_size": "60"})
    assert used == [True, False]
    visual_search._counts.clear()


def test_a_wrong_category_guess_never_hides_the_right_product(client, monkeypatch) -> None:
    from app.services import visual_search
    from app.vision.relevance import Detection

    wrong = Detection("dresses", "Dresses", "فساتين", "leaf", 0.9)
    monkeypatch.setattr(visual_search, "detect_category", lambda *a, **k: wrong)
    r = post(client, demo_png("qahira-leather-mini-crossbody-bag-women")).json()
    assert r["items"][0]["slug"] == "qahira-leather-mini-crossbody-bag-women"
    assert r["detected"]["slug"] == "dresses"  # still offered as a "show only…" suggestion
    assert r["total"] == 12


def test_choosing_a_category_still_filters(client: TestClient) -> None:
    from app.services import visual_search

    with SessionLocal() as db:
        bag = db.scalar(
            select(Product).where(Product.slug == "qahira-leather-mini-crossbody-bag-women")
        )
        from app.models import Category

        slug = db.get(Category, bag.category_id).slug
        assert visual_search.category_tree_ids(db, slug)
    r = post(client, demo_png("delta-run-pace-runner-men"), {"category": slug}).json()
    assert r["items"] and all(p["slug"] != "delta-run-pace-runner-men" for p in r["items"])
