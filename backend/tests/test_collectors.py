"""Collector tests — fully offline via httpx.MockTransport."""

import json
from decimal import Decimal

import httpx
import pytest

from app.collectors import CollectionNotPermitted, get_collector
from app.collectors.base import BaseCollector
from app.collectors.http import PoliteClient, SourceBlocked
from app.collectors.manual_import import ManualImportCollector
from app.collectors.shopify import ShopifyCollector, parse_shopify_product
from app.collectors.structured_data import StructuredDataCollector
from app.collectors.types import SourceRef

STORE = "https://store.example.com"

JSON_LD_PAGE = """
<html><head>
<script type="application/ld+json">
{"@context": "https://schema.org", "@graph": [
  {"@type": "BreadcrumbList"},
  {"@type": "Product", "name": "Linen Camp Shirt", "sku": "LCS-1",
   "url": "https://store.example.com/products/linen-camp-shirt",
   "category": "Shirts", "material": "100% Linen", "color": "Off White",
   "image": ["/img/1.jpg", {"url": "https://cdn.example.com/2.jpg"}],
   "offers": {"@type": "Offer", "price": "1,190.00", "priceCurrency": "EGP",
              "availability": "https://schema.org/InStock"}}
]}
</script></head><body></body></html>
"""

SITEMAP_INDEX = f"""<?xml version="1.0"?>
<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <sitemap><loc>{STORE}/sitemap_products_1.xml</loc></sitemap>
  <sitemap><loc>{STORE}/sitemap_blogs_1.xml</loc></sitemap>
</sitemapindex>"""

SITEMAP_PRODUCTS = f"""<?xml version="1.0"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc>{STORE}/products/linen-camp-shirt</loc></url>
  <url><loc>{STORE}/pages/about</loc></url>
</urlset>"""

SHOPIFY_PRODUCT = {
    "id": 777,
    "title": "Mini Crossbody Bag",
    "handle": "mini-crossbody-bag",
    "body_html": "<p>Genuine leather. <b>Made in Egypt.</b></p>",
    "product_type": "Bags",
    "tags": "women, leather, crossbody",
    "options": [{"name": "Color"}],
    "variants": [
        {"id": 1, "sku": "MCB-BR", "option1": "Cognac", "price": "1850.00",
         "compare_at_price": "2300.00", "available": True},
        {"id": 2, "sku": "MCB-BK", "option1": "Black", "price": "1850.00",
         "compare_at_price": None, "available": False},
    ],
    "images": [{"src": "https://cdn.example.com/mcb.jpg"}],
}  # fmt: skip


def source(permission: str = "public_structured_data") -> SourceRef:
    return SourceRef(id="s1", brand_id="b1", source_url=STORE, collection_permission=permission)


def mock_client(routes: dict[str, httpx.Response], log: list | None = None) -> PoliteClient:
    def handler(request: httpx.Request) -> httpx.Response:
        if log is not None:
            log.append(str(request.url))
        key = request.url.path + (f"?{request.url.query.decode()}" if request.url.query else "")
        resp = routes.get(key) or routes.get(request.url.path)
        if callable(resp):
            return resp(request)
        return resp or httpx.Response(404)

    return PoliteClient(
        min_interval_seconds=0, transport=httpx.MockTransport(handler), sleep=lambda s: None
    )


# ---------- permission gate ----------


def test_unassessed_source_is_refused() -> None:
    with pytest.raises(CollectionNotPermitted):
        StructuredDataCollector(source("unknown"), client=mock_client({}))


def test_denied_source_is_refused_by_every_adapter() -> None:
    for key in ("structured_data", "shopify"):
        with pytest.raises(CollectionNotPermitted):
            get_collector(key)(source("denied"), client=mock_client({}))


def test_shopify_requires_more_than_html_permission() -> None:
    with pytest.raises(CollectionNotPermitted):
        ShopifyCollector(source("permitted_html"), client=mock_client({}))


# ---------- polite client ----------


def test_robots_disallow_blocks_request() -> None:
    client = mock_client(
        {"/robots.txt": httpx.Response(200, text="User-agent: *\nDisallow: /products/")}
    )
    with pytest.raises(SourceBlocked):
        client.get(f"{STORE}/products/x")


def test_forbidden_is_not_retried() -> None:
    log: list[str] = []
    client = mock_client({"/p": httpx.Response(403)}, log)
    with pytest.raises(SourceBlocked):
        client.get(f"{STORE}/p")
    assert log.count(f"{STORE}/p") == 1


def test_transient_errors_retry_with_backoff_then_succeed() -> None:
    calls = {"n": 0}

    def flaky(_req):
        calls["n"] += 1
        return httpx.Response(503) if calls["n"] < 3 else httpx.Response(200, text="ok")

    sleeps: list[float] = []
    client = mock_client({"/p": flaky})
    client._sleep = sleeps.append
    assert client.get(f"{STORE}/p").text == "ok"
    assert sleeps == [2, 4]


def test_retries_are_bounded() -> None:
    log: list[str] = []
    client = mock_client({"/p": httpx.Response(503)}, log)
    with pytest.raises(httpx.HTTPStatusError):
        client.get(f"{STORE}/p")
    assert log.count(f"{STORE}/p") == 4


# ---------- structured data ----------


def test_structured_data_discovery_and_extraction() -> None:
    client = mock_client(
        {
            "/sitemap.xml": httpx.Response(200, text=SITEMAP_INDEX),
            "/sitemap_products_1.xml": httpx.Response(200, text=SITEMAP_PRODUCTS),
            "/products/linen-camp-shirt": httpx.Response(200, text=JSON_LD_PAGE),
        }
    )
    collector = StructuredDataCollector(source(), client=client)
    raws = list(collector.iter_raw_products())
    assert len(raws) == 1
    raw = raws[0]
    assert raw.title == "Linen Camp Shirt"
    assert raw.images == [f"{STORE}/img/1.jpg", "https://cdn.example.com/2.jpg"]

    p = collector.normalize_product(raw)
    assert p.category_slug == "shirts"
    assert [(a.option_key, a.confidence) for a in p.attributes] == [("linen", Decimal("0.80"))]
    v = p.variants[0]
    assert (v.price, v.currency, v.availability, v.color_name) == (
        Decimal("1190.00"), "EGP", "available", "Off-White",
    )  # fmt: skip
    assert collector.validate_product(p) == []


# ---------- shopify ----------


def test_shopify_bulk_listing_and_normalization() -> None:
    client = mock_client(
        {
            "/products.json?limit=250&page=1": httpx.Response(
                200, json={"products": [SHOPIFY_PRODUCT]}
            ),
            "/products.json?limit=250&page=2": httpx.Response(200, json={"products": []}),
        }
    )
    collector = ShopifyCollector(source(), client=client)
    [raw] = list(collector.iter_raw_products())
    assert raw.url == f"{STORE}/products/mini-crossbody-bag"
    assert raw.description == "Genuine leather. Made in Egypt."

    p = collector.normalize_product(raw)
    assert p.category_slug == "crossbody"
    assert p.gender == "women"
    # Material inferred only from tags → low confidence, not presented as fact.
    assert [a.option_key for a in p.attributes] == ["leather"]
    assert p.attributes[0].confidence < Decimal("0.5")
    cognac, black = p.variants
    assert cognac.color_name == "Brown" and cognac.original_price == Decimal("2300.00")
    assert black.availability == "unavailable" and black.original_price is None
    issues = {i.issue_type for i in collector.validate_product(p)}
    assert issues == {"low_confidence"}


def test_source_hash_changes_when_price_changes() -> None:
    p1 = parse_shopify_product(SHOPIFY_PRODUCT, STORE)
    changed = json.loads(json.dumps(SHOPIFY_PRODUCT))
    changed["variants"][0]["price"] = "1700.00"
    p2 = parse_shopify_product(changed, STORE)
    assert BaseCollector.hash_raw(p1) != BaseCollector.hash_raw(p2)
    assert BaseCollector.hash_raw(p1) == BaseCollector.hash_raw(
        parse_shopify_product(SHOPIFY_PRODUCT, STORE)
    )


# ---------- manual import ----------


def test_manual_csv_import_groups_variants(tmp_path) -> None:
    csv_file = tmp_path / "brand.csv"
    csv_file.write_text(
        "external_id,url,title,product_type,material,image_urls,sku,size,color,price,currency,availability\n"
        "A1,https://x.example.com/a1,تيشيرت بيسك,,قطن 100%,https://x.example.com/a1.jpg,A1-S,S,أسود,450,ج.م,متاح\n"
        "A1,https://x.example.com/a1,تيشيرت بيسك,,قطن 100%,https://x.example.com/a1.jpg,A1-M,M,أسود,450,ج.م,نفذ\n",
        encoding="utf-8",
    )
    collector = ManualImportCollector(source("manual_only"), csv_file)
    [raw] = list(collector.iter_raw_products())
    p = collector.normalize_product(raw)
    assert p.category_slug == "t-shirts"
    assert p.attributes[0].option_key == "cotton"
    assert [v.availability for v in p.variants] == ["available", "unavailable"]
    assert {v.currency for v in p.variants} == {"EGP"}
    assert {v.color_name for v in p.variants} == {"Black"}


def test_invalid_price_is_flagged_and_blocking() -> None:
    from app.collectors.types import RawProduct, RawVariant

    collector = ManualImportCollector(source("manual_only"), "unused.csv")
    p = collector.normalize_product(
        RawProduct(external_id="x", url="https://x.example.com", title="Tee",
                   variants=[RawVariant(price="0")])
    )  # fmt: skip
    issues = collector.validate_product(p)
    assert any(i.issue_type == "invalid_price" and i.blocking for i in issues)
