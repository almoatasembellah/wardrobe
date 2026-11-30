"""Stores built with JavaScript: sitemap discovery, reading finished pages, multi-brand filing."""

import httpx
import pytest
from sqlalchemy import select

from app.collectors import pipeline
from app.collectors.rendered import extract_rendered
from app.collectors.structured_data import discover_sitemap_products
from app.db.session import SessionLocal
from app.models import Brand
from tests.test_collectors_extra import mock_client
from tests.test_import import (  # noqa: F401 — fixtures reused
    DB_OK,
    run,
    setup_data,
    source,
    store,
)

SITE = "https://js-shop.example.com"

# What a Nuxt/Vue storefront looks like after its JavaScript has run.
RENDERED_PAGE = """
<html><head><meta name="description" content="Relaxed denim with back pockets."></head><body>
<nav><a href="/brands">Brands</a></nav>
<div class="grid">
  <div class="gallery">
    <img src="https://cdn.example.com/p/72697-1.webp" alt="Vega Back Pocket Jeans - Image 1">
    <img src="https://cdn.example.com/p/72697-2.webp" alt="Vega Back Pocket Jeans - Image 2">
    <img src="data:image/gif;base64,R0lGOD" alt="">
  </div>
  <div class="info">
    <a href="/brand/328/Vega/products">Vega</a>
    <div><h1>Vega Back Pocket Jeans</h1>
      <span>-25%</span><span>939 EGP</span><del>1,252 EGP</del></div>
    <div>Size <button>S</button><button>M</button><button>L</button></div>
    <button>Add to Cart</button>
  </div>
</div>
<section>You May Also Like <div>Vega Hoodie 823 EGP 1097 EGP</div></section>
</body></html>
"""


def test_reads_finished_page() -> None:
    raw = extract_rendered(RENDERED_PAGE, f"{SITE}/product/72697")
    assert raw is not None
    assert raw.title == "Vega Back Pocket Jeans"
    assert raw.brand_name == "Vega"
    assert raw.external_id == "/product/72697"
    assert raw.images == [
        "https://cdn.example.com/p/72697-1.webp",
        "https://cdn.example.com/p/72697-2.webp",
    ]
    assert [(v.size, v.price, v.original_price, v.availability) for v in raw.variants] == [
        ("S", "939", "1252", "available"),
        ("M", "939", "1252", "available"),
        ("L", "939", "1252", "available"),
    ]
    assert raw.description == "Relaxed denim with back pockets."


def test_sold_out_and_arabic_prices() -> None:
    html = (
        "<body><div><h1>قميص كتان</h1><p>٩٥٠ ج.م</p><p>950 ج.م</p><p>نفذت الكمية</p></div></body>"
    )
    raw = extract_rendered(html, f"{SITE}/ar/product/9")
    assert raw.title == "قميص كتان"
    assert raw.variants[0].price == "950" and raw.variants[0].availability == "unavailable"


def test_prefers_schema_org_when_the_page_has_it() -> None:
    html = """<html><body><script type="application/ld+json">
    {"@type":"Product","name":"Linen Shirt","sku":"LS-1",
     "offers":{"price":"700","priceCurrency":"EGP"}}</script><h1>Something else 1 EGP</h1></body></html>"""
    raw = extract_rendered(html, f"{SITE}/product/1")
    assert raw.title == "Linen Shirt" and raw.variants[0].price == "700"


def test_page_without_title_or_price_is_skipped() -> None:
    assert extract_rendered("<body><div id='__nuxt'></div></body>", f"{SITE}/product/1") is None


# ---------- sitemaps ----------

ROBOTS = "User-agent: *\nAllow: /\nSitemap: https://js-shop.example.com/sitemapindex.xml\n"
NS = 'xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
INDEX = f"""<sitemapindex {NS}><sitemap><loc>{SITE}/sitemap-en.xml</loc></sitemap>
<sitemap><loc>{SITE}/sitemap-ar.xml</loc></sitemap></sitemapindex>"""
EN = f"""<urlset {NS}><url><loc>{SITE}/about</loc></url><url><loc>{SITE}/product/1</loc></url>
<url><loc>{SITE}/product/2</loc></url></urlset>"""
AR = f"""<urlset {NS}><url><loc>{SITE}/ar/product/1</loc></url><url><loc>{SITE}/ar/product/3</loc></url></urlset>"""


def sitemap_routes(product_page: str = "<div id='__nuxt'></div>") -> dict:
    xml = {"headers": {"content-type": "application/xml"}}
    return {
        "robots": httpx.Response(200, text=ROBOTS),
        "/sitemapindex.xml": httpx.Response(200, text=INDEX, **xml),
        "/sitemap-en.xml": httpx.Response(200, text=EN, **xml),
        "/sitemap-ar.xml": httpx.Response(200, text=AR, **xml),
        "/": httpx.Response(200, text="<html>shop</html>"),
        "/product/1": httpx.Response(200, text=product_page),
    }


def test_sitemap_from_robots_and_index_without_product_names() -> None:
    urls = list(discover_sitemap_products(mock_client(sitemap_routes()), SITE))
    # /about is skipped; /ar/product/1 is the same page as /product/1.
    assert urls == [f"{SITE}/product/1", f"{SITE}/product/2", f"{SITE}/ar/product/3"]


def test_detect_suggests_rendered_reader_for_empty_pages() -> None:
    result = pipeline.detect_source(SITE, mock_client(sitemap_routes()))
    assert result["adapter"] == "rendered"
    assert result["sample_product_url"] == f"{SITE}/product/1"


def test_detect_keeps_schema_org_reader_when_pages_have_it() -> None:
    page = '<script type="application/ld+json">{"@type":"Product","name":"A"}</script>'
    assert (
        pipeline.detect_source(SITE, mock_client(sitemap_routes(page)))["adapter"]
        == "structured_data"
    )


# ---------- multi-brand stores & empty runs (database) ----------

needs_db = pytest.mark.skipif(not DB_OK, reason="PostgreSQL with migrations not available")


@needs_db
def test_products_are_filed_under_the_brand_the_page_names() -> None:
    with SessionLocal() as db:
        store_brand = Brand(
            name="Al-Mutasim Bellah Multi Store", slug="amb-multi-store", status="active"
        )
        db.add(store_brand)
        db.flush()
        look = pipeline._Lookups(db)
        vega = pipeline._brand_for(db, look, store_brand, "AMB Vega Test")
        again = pipeline._brand_for(db, look, store_brand, "amb vega test")
        assert vega.id == again.id and vega.status == "pending"
        assert vega.verification_method == "listed by Al-Mutasim Bellah Multi Store"
        assert pipeline._brand_for(db, look, store_brand, None) is store_brand
        assert (
            pipeline._brand_for(db, look, store_brand, "al-mutasim bellah multi store")
            is store_brand
        )
        db.rollback()  # nothing is kept
    with SessionLocal() as db:
        assert (
            db.scalar(select(Brand).where(Brand.slug.in_(("amb-multi-store", "amb-vega-test"))))
            is None
        )


@needs_db
def test_run_that_finds_nothing_is_reported_as_failed(source, store) -> None:
    store.products = []
    job = run(source)
    assert job.status == "failed"
    assert "No products were found" in (job.error_summary or "")
