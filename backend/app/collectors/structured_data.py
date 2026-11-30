"""schema.org Product extraction from JSON-LD (spec §7.2 stage 4, priority 3).

Discovers product URLs from the site's XML sitemap, then reads the JSON-LD `Product`
(or `ProductGroup` with `hasVariant`) on each page. HTML outside JSON-LD is not parsed.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

import httpx
from bs4 import BeautifulSoup

from app.collectors.base import BaseCollector
from app.collectors.http import PoliteClient, SourceBlocked
from app.collectors.types import RawProduct, RawVariant, SourceRef

_SITEMAP_NS = "{http://www.sitemaps.org/schemas/sitemap/0.9}"
PRODUCT_URL_HINT = re.compile(r"/(products?|p|item|shop)/", re.I)
MAX_SITEMAPS = 50


def _as_list(value: Any) -> list:
    if value is None:
        return []
    return value if isinstance(value, list) else [value]


def _types(node: dict) -> set[str]:
    return {str(t).rsplit("/", 1)[-1] for t in _as_list(node.get("@type"))}


def _text(value: Any) -> str | None:
    if isinstance(value, dict):
        value = value.get("name") or value.get("@value")
    if isinstance(value, list):
        value = ", ".join(str(_text(v)) for v in value if _text(v))
    return str(value).strip() if value not in (None, "") else None


def find_product_nodes(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    nodes: list[dict] = []
    for tag in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(tag.string or "")
        except (json.JSONDecodeError, TypeError):
            continue
        stack = _as_list(data)
        while stack:
            node = stack.pop()
            if not isinstance(node, dict):
                continue
            stack.extend(_as_list(node.get("@graph")))
            if _types(node) & {"Product", "ProductGroup"}:
                nodes.append(node)
    return nodes


def _offers(node: dict) -> list[dict]:
    out = []
    for offer in _as_list(node.get("offers")):
        if not isinstance(offer, dict):
            continue
        if "AggregateOffer" in _types(offer) and offer.get("offers"):
            out.extend(o for o in _as_list(offer["offers"]) if isinstance(o, dict))
        else:
            out.append(offer)
    return out


def _variant_from(node: dict, offer: dict) -> RawVariant:
    spec = offer.get("priceSpecification") or {}
    if isinstance(spec, list):
        spec = spec[0] if spec else {}
    return RawVariant(
        sku=_text(offer.get("sku")) or _text(node.get("sku")),
        size=_text(node.get("size")),
        color=_text(node.get("color")),
        price=_text(offer.get("price") or offer.get("lowPrice") or spec.get("price")),
        # Only an explicit "list price" counts as an original price — never guessed.
        original_price=_text(spec.get("price"))
        if "ListPrice" in str(spec.get("priceType", ""))
        else None,
        currency=_text(offer.get("priceCurrency") or spec.get("priceCurrency")),
        availability=_text(offer.get("availability")),
    )


def parse_product(node: dict, page_url: str) -> RawProduct:
    variants: list[RawVariant] = []
    for child in _as_list(node.get("hasVariant")):
        if isinstance(child, dict):
            variants.extend(_variant_from(child, o) for o in _offers(child) or [{}])
    if not variants:
        variants = [_variant_from(node, o) for o in _offers(node)] or [RawVariant()]

    images = []
    for img in _as_list(node.get("image")):
        src = img.get("url") if isinstance(img, dict) else img
        if src:
            images.append(urljoin(page_url, str(src)))

    return RawProduct(
        external_id=_text(node.get("productGroupID") or node.get("sku") or node.get("@id"))
        or page_url,
        url=_text(node.get("url")) or page_url,
        canonical_url=_text(node.get("url")),
        title=_text(node.get("name")) or "",
        description=_text(node.get("description")),
        product_type=_text(node.get("category")),
        material_text=_text(node.get("material")),
        images=images,
        variants=variants,
        payload=node,
        fetched_at=datetime.now(timezone.utc),
        evidence="structured",
    )


_LOCALE_PREFIX = re.compile(r"^/(ar|en|fr)(?=/)", re.I)


def discover_sitemap_products(client: PoliteClient, site_url: str) -> Iterator[str]:
    """Product page URLs from the site's sitemaps.

    Starts from the sitemaps named in robots.txt plus /sitemap.xml, follows sitemap indexes
    (product-named children first; all children when none is named after products), and
    yields each product once — /ar/product/1 and /en/product/1 count as the same page.
    """
    queue = [*client.sitemaps(site_url), urljoin(site_url, "/sitemap.xml")]
    seen_maps: set[str] = set()
    seen_pages: set[str] = set()
    while queue and len(seen_maps) < MAX_SITEMAPS:
        sitemap_url = queue.pop(0)
        if sitemap_url in seen_maps:
            continue
        seen_maps.add(sitemap_url)
        try:
            root = ElementTree.fromstring(client.get(sitemap_url).content)
        except (httpx.HTTPError, ElementTree.ParseError, SourceBlocked):
            continue
        locs = [(loc.text or "").strip() for loc in root.iter(f"{_SITEMAP_NS}loc")]
        if root.tag == f"{_SITEMAP_NS}sitemapindex":
            product_maps = [u for u in locs if "product" in u.lower()]
            queue.extend(product_maps or locs)
            continue
        for url in locs:
            if not PRODUCT_URL_HINT.search(url):
                continue
            key = _LOCALE_PREFIX.sub("", urlsplit(url).path).rstrip("/").lower()
            if key not in seen_pages:
                seen_pages.add(key)
                yield url


class StructuredDataCollector(BaseCollector):
    key = "structured_data"
    allowed_permissions = frozenset(
        {
            "public_web",
            "public_structured_data",
            "permitted_html",
            "authorized_feed",
            "authorized_api",
        }
    )

    def __init__(self, source: SourceRef, client: PoliteClient | None = None) -> None:
        super().__init__(source)
        self.client = client or PoliteClient()

    def discover_products(self, source: SourceRef) -> Iterable[str]:
        return discover_sitemap_products(self.client, source.source_url)

    def extract_product(self, product_url: str) -> RawProduct | None:
        nodes = find_product_nodes(self.client.get(product_url).text)
        return parse_product(nodes[0], product_url) if nodes else None
