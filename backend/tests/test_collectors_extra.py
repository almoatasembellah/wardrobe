"""WooCommerce Store API, generic HTML crawling, 'public_web' safeguards and CSV upload."""

from decimal import Decimal

import httpx
import pytest
from sqlalchemy import select

from app.collectors import pipeline
from app.collectors.html_parser import GenericHtmlCollector, extract_from_html
from app.collectors.http import PoliteClient
from app.collectors.types import SourceRef
from app.collectors.woocommerce import WooCommerceCollector, parse_woo_product
from app.db.session import SessionLocal
from app.models import BrandSource, Product, ProductImage
from tests.test_import import (  # noqa: F401 — fixtures reused
    BRAND_SLUG,
    CSRF,
    DB_OK,
    FakeStore,
    brand_id,
    products_of,
    run,
    setup_data,
    signed_in,
    source,
    store,
)

SITE = "https://shop.example.com"

WOO_PRODUCT = {
    "id": 77,
    "name": "Linen Midi Dress",
    "permalink": f"{SITE}/product/linen-midi-dress/",
    "short_description": "<p>Breathable <b>linen</b> dress.</p>",
    "description": "<p>Long description</p>",
    "prices": {"price": "145000", "regular_price": "180000", "sale_price": "145000",
               "currency_code": "EGP", "currency_minor_unit": 2},
    "is_in_stock": True,
    "images": [{"src": f"{SITE}/img/dress.jpg"}],
    "categories": [{"name": "Women"}, {"name": "Dresses"}],
    "tags": [{"name": "women"}],
    "attributes": [
        {"name": "Size", "terms": [{"name": "S"}, {"name": "M"}]},
        {"name": "Color", "terms": [{"name": "Off White"}]},
        {"name": "Material", "terms": [{"name": "100% Linen"}]},
    ],
}  # fmt: skip


def mock_client(routes: dict) -> PoliteClient:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return routes.get("robots", httpx.Response(200, text="User-agent: *\nAllow: /"))
        key = request.url.path + (f"?{request.url.query.decode()}" if request.url.query else "")
        return routes.get(key) or routes.get(request.url.path) or httpx.Response(404)

    return PoliteClient(
        min_interval_seconds=0, transport=httpx.MockTransport(handler), sleep=lambda s: None
    )


def ref(permission: str = "public_web") -> SourceRef:
    return SourceRef(id="s", brand_id="b", source_url=SITE, collection_permission=permission)


# ---------- WooCommerce ----------


def test_woo_parse_converts_minor_units_and_expands_variants() -> None:
    raw = parse_woo_product(WOO_PRODUCT, SITE)
    assert raw.description == "Breathable linen dress."
    assert raw.product_type == "Dresses" and raw.material_text == "100% Linen"
    assert [(v.size, v.color) for v in raw.variants] == [("S", "Off White"), ("M", "Off White")]
    assert raw.variants[0].price == "1450" and raw.variants[0].original_price == "1800"


def test_woo_collector_paginates_and_normalizes() -> None:
    client = mock_client(
        {
            "/wp-json/wc/store/v1/products?per_page=100&page=1": httpx.Response(
                200, json=[WOO_PRODUCT]
            )
        }
    )
    collector = WooCommerceCollector(ref(), client=client)
    [raw] = list(collector.iter_raw_products())
    p = collector.normalize_product(raw)
    assert p.category_slug == "dresses" and p.gender == "women"
    assert p.variants[0].price == Decimal("1450.00") and p.variants[0].original_price == Decimal(
        "1800.00"
    )
    assert p.variants[0].color_name == "Off-White"
    assert [a.option_key for a in p.attributes] == ["linen"]


def test_detect_finds_woocommerce() -> None:
    client = mock_client(
        {
            "/products.json?limit=1": httpx.Response(404),
            "/wp-json/wc/store/v1/products?per_page=1": httpx.Response(200, json=[WOO_PRODUCT]),
        }
    )
    result = pipeline.detect_source(SITE, client=client)
    assert (result["platform"], result["adapter"]) == ("woocommerce", "woocommerce")


def test_detect_falls_back_to_html_crawler_without_sitemap() -> None:
    client = mock_client({"/": httpx.Response(200, text="<html><a href='/p/1'>x</a></html>")})
    assert pipeline.detect_source(SITE, client=client)["adapter"] == "html"


# ---------- generic HTML ----------

OG_PAGE = """<html><head>
<meta property="og:type" content="product"><meta property="og:title" content="Canvas Sneakers">
<meta property="og:image" content="/img/sneaker.jpg">
<meta property="product:price:amount" content="1,250"><meta property="product:price:currency" content="EGP">
<meta property="product:availability" content="instock">
<link rel="canonical" href="https://shop.example.com/p/canvas-sneakers">
</head><body><a href="/">home</a></body></html>"""

MICRODATA_PAGE = """<html><body><div itemscope itemtype="https://schema.org/Product">
<h1 itemprop="name">Leather Belt</h1><meta itemprop="sku" content="BELT-9">
<img itemprop="image" src="/img/belt.jpg"><span itemprop="material">Genuine leather</span>
<div itemprop="offers" itemscope itemtype="https://schema.org/Offer">
<span itemprop="price" content="499.00">499 EGP</span><meta itemprop="priceCurrency" content="EGP">
<link itemprop="availability" href="https://schema.org/OutOfStock"></div></div></body></html>"""


def test_opengraph_product_page() -> None:
    raw = extract_from_html(OG_PAGE, f"{SITE}/p/canvas-sneakers?ref=x")
    assert raw.title == "Canvas Sneakers" and raw.canonical_url == f"{SITE}/p/canvas-sneakers"
    assert raw.images == [f"{SITE}/img/sneaker.jpg"]
    assert (raw.variants[0].price, raw.variants[0].currency) == ("1,250", "EGP")


def test_microdata_product_page() -> None:
    raw = extract_from_html(MICRODATA_PAGE, f"{SITE}/p/belt")
    assert (raw.title, raw.external_id, raw.material_text) == (
        "Leather Belt",
        "BELT-9",
        "Genuine leather",
    )
    assert raw.variants[0].price == "499.00"


def test_non_product_page_is_ignored() -> None:
    assert extract_from_html("<html><title>About us</title></html>", f"{SITE}/about") is None


def test_crawler_follows_links_skips_cart_and_respects_robots() -> None:
    home = "<a href='/collections/men'>Men</a><a href='/cart'>Cart</a><a href='https://other.com/x'>x</a>"
    category = "<a href='/p/canvas-sneakers'>s</a><a href='/p/belt'>b</a><a href='/private/p'>p</a>"
    fetched: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        fetched.append(request.url.path)
        pages = {
            "/robots.txt": "User-agent: *\nDisallow: /private/\n",
            "/": home,
            "/collections/men": category,
            "/p/canvas-sneakers": OG_PAGE,
            "/p/belt": MICRODATA_PAGE,
        }
        if request.url.path in pages:
            return httpx.Response(
                200, text=pages[request.url.path], headers={"content-type": "text/html"}
            )
        return httpx.Response(404)

    client = PoliteClient(
        min_interval_seconds=0, transport=httpx.MockTransport(handler), sleep=lambda s: None
    )
    collector = GenericHtmlCollector(ref(), client=client)
    titles = sorted(r.title for r in collector.iter_raw_products())
    assert titles == ["Canvas Sneakers", "Leather Belt"]
    assert "/cart" not in fetched and "/private/p" not in fetched  # skipped / robots-disallowed
    assert not any("other.com" in f for f in fetched)


def test_html_collector_refuses_unassessed_source() -> None:
    from app.collectors import CollectionNotPermitted

    with pytest.raises(CollectionNotPermitted):
        GenericHtmlCollector(ref("unknown"), client=mock_client({}))


# ---------- public_web safeguards (pipeline) ----------

pytestmark_db = pytest.mark.skipif(not DB_OK, reason="PostgreSQL not available")


@pytestmark_db
def test_public_web_forces_review_link_only_and_slow_pacing(store, source, monkeypatch) -> None:
    clients: list[PoliteClient] = []

    def factory():
        c = store.client()
        clients.append(c)
        return c

    monkeypatch.setattr(pipeline, "client_factory", factory)
    with SessionLocal() as db, db.begin():
        src = db.get(BrandSource, source)
        src.collection_permission = "public_web"
        src.image_usage_basis = "brand_granted"  # ignored without an agreement
    job = run(source, publish=True)
    assert job.status == "succeeded"
    assert clients[0].min_interval >= pipeline.PUBLIC_WEB_MIN_INTERVAL
    with SessionLocal() as db:
        assert {p.status for p in products_of(db)} == {"review"}  # publish ignored
        imgs = db.scalars(
            select(ProductImage)
            .join(Product)
            .where(Product.id.in_([p.id for p in products_of(db)]))
        ).all()
        assert {i.usage_permission_status for i in imgs} == {"link_only"}


@pytestmark_db
def test_public_web_source_needs_confirmation(source) -> None:
    client = signed_in()
    body = {"source_url": "https://no-agreement.example.com", "collection_permission": "public_web",
            "adapter": "html"}  # fmt: skip
    r = client.post(f"/api/v1/admin/brands/{brand_id()}/sources", json=body, headers=CSRF)
    assert r.status_code == 422
    r = client.post(
        f"/api/v1/admin/brands/{brand_id()}/sources",
        json=body | {"permission_confirmed": True},
        headers=CSRF,
    )
    assert r.status_code == 201 and r.json()["collection_permission"] == "public_web"


# ---------- CSV upload ----------


@pytestmark_db
def test_csv_template_downloads() -> None:
    r = signed_in().get("/api/v1/admin/csv-template")
    assert r.status_code == 200 and r.text.lstrip("﻿").startswith("external_id,url,title")


@pytestmark_db
def test_csv_upload_imports_products(source) -> None:
    sheet = (
        "external_id,url,title,product_type,material,image_urls,size,color,price,original_price,availability\n"
        "SC-1,https://brand.example.com/scarf,وشاح حرير,Scarf,حرير,,One size,أحمر,399,499,متاح\n"
        "TR-1,https://brand.example.com/trousers,Wide Linen Trousers,Pants,Linen,,M,Beige,1100,,available\n"
        "TR-1,https://brand.example.com/trousers,Wide Linen Trousers,Pants,Linen,,L,Beige,1100,,sold out\n"
    )
    client = signed_in()
    r = client.post(
        f"/api/v1/admin/brands/{brand_id()}/import-csv",
        files={"file": ("products.csv", sheet.encode("utf-8-sig"), "text/csv")},
        data={"publish": "false"},
        headers=CSRF,
    )
    assert r.status_code == 202, r.text
    job = client.get(f"/api/v1/admin/crawl-jobs/{r.json()['id']}").json()
    assert job["status"] == "succeeded" and job["stats"]["created"] == 2, job
    with SessionLocal() as db:
        names = {p.name: p for p in products_of(db)}
        trousers = names["Wide Linen Trousers"]
        assert trousers.category.slug == "trousers"
        assert sorted(v.availability for v in trousers.variants) == ["available", "unavailable"]
        assert "وشاح حرير" in names


@pytestmark_db
def test_csv_upload_rejects_missing_columns(source) -> None:
    r = signed_in().post(
        f"/api/v1/admin/brands/{brand_id()}/import-csv",
        files={"file": ("bad.csv", b"name,cost\nx,1\n", "text/csv")},
        headers=CSRF,
    )
    assert r.status_code == 422 and "missing columns" in r.json()["detail"]
