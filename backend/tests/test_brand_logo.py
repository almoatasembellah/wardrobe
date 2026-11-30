"""Brand logos: finding candidates on a brand's site, downloading, uploading, removing."""

import io
import uuid

import httpx
import pytest
from PIL import Image
from sqlalchemy import delete

from app.collectors.http import PoliteClient
from app.db.session import SessionLocal
from app.models import AuditLog, Brand
from app.services import brand_logo
from tests.test_admin import CSRF, signed_in, staff  # noqa: F401 — creates the staff test accounts
from tests.test_image_search import DB_OK

HTML = """
<html><head>
<link rel="icon" href="/favicon.ico">
<link rel="apple-touch-icon" href="/apple.png">
<meta property="og:image" content="https://cdn.example/banner.jpg">
<script type="application/ld+json">
{"@context":"https://schema.org","@graph":[{"@type":"Organization","name":"X",
 "logo":{"@type":"ImageObject","url":"https://cdn.example/brand-logo.png"}}]}
</script>
</head><body>
<header><a class="site-logo" href="/"><img src="/img/header.png" alt="X"></a>
<img src="/img/flag.png" alt="EG"></header>
</body></html>
"""


def png(size=(40, 20), color=(200, 30, 30, 255)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", size, color).save(buf, "PNG")
    return buf.getvalue()


def test_candidates_are_ranked_best_first() -> None:
    found = brand_logo.candidates_from_html(HTML, "https://shop.example/")
    urls = [c["url"] for c in found]
    assert urls[0] == "https://cdn.example/brand-logo.png"
    assert urls[1] == "https://shop.example/img/header.png"
    assert "https://shop.example/img/flag.png" not in urls  # header image without a logo hint
    assert urls.index("https://shop.example/apple.png") < urls.index(
        "https://shop.example/favicon.ico"
    )
    assert "https://cdn.example/banner.jpg" in urls


def test_download_respects_robots_and_keeps_a_png(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(brand_logo, "LOGO_DIR", tmp_path)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nDisallow: /private/\n")
        if request.url.path == "/logo.png":
            return httpx.Response(200, content=png(), headers={"content-type": "image/png"})
        return httpx.Response(404)

    client = PoliteClient(min_interval_seconds=0, transport=httpx.MockTransport(handler))
    bid = uuid.uuid4()
    url = brand_logo.save_from_url(bid, "https://shop.example/logo.png", client)
    assert url.endswith(".png") and "/brand-logos/" in url
    saved = list(tmp_path.glob(f"{bid}-*.png"))
    assert len(saved) == 1
    with Image.open(saved[0]) as img:
        assert img.mode == "RGBA"  # transparency kept

    with pytest.raises(brand_logo.LogoError, match="robots"):
        brand_logo.save_from_url(bid, "https://shop.example/private/logo.png", client)
    # SVG stays a link (never served from our domain).
    assert brand_logo.save_from_url(bid, "https://shop.example/a.svg", client).endswith("a.svg")


def test_upload_rejects_svg_and_junk(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(brand_logo, "LOGO_DIR", tmp_path)
    with pytest.raises(brand_logo.LogoError, match="SVG"):
        brand_logo.save_upload(uuid.uuid4(), b"<svg xmlns='x'></svg>", "logo.svg")
    with pytest.raises(brand_logo.LogoError):
        brand_logo.save_upload(uuid.uuid4(), b"not an image", "logo.png")


@pytest.mark.skipif(not DB_OK, reason="PostgreSQL with migrations not available")
def test_upload_and_remove_through_the_admin(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(brand_logo, "LOGO_DIR", tmp_path)
    with SessionLocal() as db, db.begin():
        brand = Brand(slug=f"logo-test-{uuid.uuid4().hex[:6]}", name="Logo Test", status="active")
        db.add(brand)
        db.flush()
        bid = brand.id
    try:
        viewer = signed_in("viewer")
        r = viewer.post(
            f"/api/v1/admin/brands/{bid}/logo/upload",
            files={"file": ("l.png", png(), "image/png")},
            headers=CSRF,
        )
        assert r.status_code == 403
        editor = signed_in("editor")
        r = editor.post(
            f"/api/v1/admin/brands/{bid}/logo/upload",
            files={"file": ("l.png", png(), "image/png")},
            headers=CSRF,
        )
        assert r.status_code == 200, r.text
        assert "/brand-logos/" in r.json()["logo_url"]
        assert editor.post(f"/api/v1/admin/brands/{bid}/logo/find", headers=CSRF).status_code == 422
        r = editor.delete(f"/api/v1/admin/brands/{bid}/logo", headers=CSRF)
        assert r.json()["logo_url"] is None
        assert list(tmp_path.glob("*.png")) == []
    finally:
        with SessionLocal() as db, db.begin():
            db.execute(delete(AuditLog).where(AuditLog.entity_id == str(bid)))
            db.execute(delete(Brand).where(Brand.id == bid))


def test_light_logos_are_marked_and_page_links_are_hidden(tmp_path, monkeypatch) -> None:
    from app.schemas import BrandOut

    monkeypatch.setattr(brand_logo, "LOGO_DIR", tmp_path)
    buf = io.BytesIO()
    img = Image.new("RGBA", (60, 20), (0, 0, 0, 0))
    img.paste((255, 255, 255, 255), (5, 5, 40, 15))
    img.save(buf, "PNG")
    assert brand_logo.save_upload(uuid.uuid4(), buf.getvalue(), "w.png").endswith("-light.png")
    assert not brand_logo.save_upload(uuid.uuid4(), png(), "d.png").endswith("-light.png")

    base = dict(
        id=uuid.uuid4(), name="X", name_ar=None, slug="x", description=None,
        description_ar=None, country_of_origin=None, website_url=None, status="active",
    )  # fmt: skip
    assert BrandOut(**base, logo_url="https://shop.example/").logo_url is None
    assert BrandOut(**base, logo_url="https://cdn.example/l.png?v=2").logo_url
