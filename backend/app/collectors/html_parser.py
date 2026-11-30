"""Generic collector for sites with no platform API (spec §7.2 stage 4, priority 4).

Finds product pages from the sitemap when there is one, otherwise by following the site's
own internal links from the homepage (same host only, bounded page budget). A page counts
as a product page when it carries machine-readable product data, tried in this order:

1. schema.org JSON-LD   (most shops, incl. many Egyptian platforms)
2. schema.org microdata (itemtype=".../Product" with itemprop fields)
3. OpenGraph product tags (og:type=product, product:price:amount …)

All requests go through PoliteClient: robots.txt is honoured, requests are paced, and a
blocked or forbidden response stops the crawl instead of being worked around.
"""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Iterable, Iterator
from datetime import datetime, timezone
from urllib.parse import urldefrag, urljoin, urlsplit

import httpx
from bs4 import BeautifulSoup

from app.collectors.base import BaseCollector
from app.collectors.http import PoliteClient, SourceBlocked
from app.collectors.structured_data import (
    StructuredDataCollector,
    find_product_nodes,
    parse_product,
)
from app.collectors.types import RawProduct, RawVariant, SourceRef

MAX_PAGES = 400  # crawl budget per run (pages fetched, product or not)
_SKIP = re.compile(
    r"\.(jpe?g|png|gif|webp|svg|pdf|zip|css|js|ico|mp4)(\?|$)|/(cart|checkout|account|login|"
    r"register|wishlist|search|wp-admin|wp-login)\b|[?&](add-to-cart|sort|orderby|filter)=",
    re.I,
)


def _meta(soup: BeautifulSoup, *names: str) -> str | None:
    for name in names:
        tag = soup.find("meta", attrs={"property": name}) or soup.find("meta", attrs={"name": name})
        if tag and tag.get("content"):
            return tag["content"].strip()
    return None


def _itemprop(scope, name: str) -> str | None:
    el = scope.find(attrs={"itemprop": name})
    if el is None:
        return None
    for attr in ("content", "href", "src"):
        if el.get(attr):
            return el[attr].strip()
    text = el.get_text(" ", strip=True)
    return text or None


def parse_microdata(soup: BeautifulSoup, url: str) -> RawProduct | None:
    scope = soup.find(attrs={"itemtype": re.compile(r"schema\.org/Product", re.I)})
    if scope is None:
        return None
    name = _itemprop(scope, "name")
    if not name:
        return None
    image = _itemprop(scope, "image")
    return RawProduct(
        external_id=_itemprop(scope, "sku") or _itemprop(scope, "productID") or url,
        url=url,
        canonical_url=url,
        title=name,
        description=_itemprop(scope, "description"),
        product_type=_itemprop(scope, "category"),
        material_text=_itemprop(scope, "material"),
        images=[urljoin(url, image)] if image else [],
        variants=[
            RawVariant(
                sku=_itemprop(scope, "sku"),
                color=_itemprop(scope, "color"),
                price=_itemprop(scope, "price") or _itemprop(scope, "lowPrice"),
                currency=_itemprop(scope, "priceCurrency"),
                availability=_itemprop(scope, "availability"),
            )
        ],
        payload={"microdata": True},
        fetched_at=datetime.now(timezone.utc),
        evidence="html",
    )


def parse_opengraph(soup: BeautifulSoup, url: str) -> RawProduct | None:
    price = _meta(soup, "product:price:amount", "og:price:amount")
    if _meta(soup, "og:type") != "product" and not price:
        return None
    title = _meta(soup, "og:title") or (soup.title.get_text(strip=True) if soup.title else None)
    if not title:
        return None
    image = _meta(soup, "og:image", "og:image:secure_url")
    canonical = soup.find("link", rel="canonical")
    canon = urljoin(url, canonical["href"]) if canonical and canonical.get("href") else url
    return RawProduct(
        external_id=_meta(soup, "product:retailer_item_id", "product:sku") or canon,
        url=url,
        canonical_url=canon,
        title=title,
        description=_meta(soup, "og:description", "description"),
        images=[urljoin(url, image)] if image else [],
        variants=[
            RawVariant(
                price=price,
                original_price=_meta(soup, "product:original_price:amount"),
                currency=_meta(soup, "product:price:currency", "og:price:currency"),
                availability=_meta(soup, "product:availability", "og:availability"),
                color=_meta(soup, "product:color"),
            )
        ],
        payload={"opengraph": True},
        fetched_at=datetime.now(timezone.utc),
        evidence="html",
    )


def extract_from_html(html: str, url: str) -> RawProduct | None:
    nodes = find_product_nodes(html)
    if nodes:
        raw = parse_product(nodes[0], url)
        if raw.title:
            return raw
    soup = BeautifulSoup(html, "html.parser")
    return parse_microdata(soup, url) or parse_opengraph(soup, url)


class GenericHtmlCollector(BaseCollector):
    key = "html"
    allowed_permissions = frozenset(
        {
            "public_web",
            "permitted_html",
            "public_structured_data",
            "authorized_feed",
            "authorized_api",
        }
    )

    def __init__(self, source: SourceRef, client: PoliteClient | None = None) -> None:
        super().__init__(source)
        self.client = client or PoliteClient()
        self.host = urlsplit(source.source_url).netloc

    def _same_site(self, url: str) -> bool:
        # robots.txt-disallowed links are never queued, so one off-limits link doesn't stop
        # the crawl; a 401/403 from the site still does (SourceBlocked propagates).
        return (
            urlsplit(url).netloc == self.host and not _SKIP.search(url) and self.client.allowed(url)
        )

    def discover_products(self, source: SourceRef) -> Iterable[str]:
        try:
            yield from StructuredDataCollector(source, client=self.client).discover_products(source)
        except (httpx.HTTPError, SourceBlocked, ValueError, SyntaxError):
            return

    def extract_product(self, product_url: str) -> RawProduct | None:
        return extract_from_html(self.client.get(product_url).text, product_url)

    def iter_raw_products(self) -> Iterator[RawProduct]:
        # 1) Sitemap, when the site publishes one.
        seen_products: set[str] = set()
        from_sitemap = False
        for url in self.discover_products(self.source):
            from_sitemap = True
            try:
                raw = self.extract_product(url)
            except httpx.HTTPError:
                continue
            if raw and raw.external_id not in seen_products:
                seen_products.add(raw.external_id)
                yield raw
        if from_sitemap:
            return

        # 2) Otherwise follow the site's own links, breadth-first, within the page budget.
        start = self.source.source_url.rstrip("/") + "/"
        queue, visited = deque([start]), {start}
        fetched = 0
        while queue and fetched < MAX_PAGES:
            url = queue.popleft()
            try:
                resp = self.client.get(url)
            except httpx.HTTPError:
                continue
            fetched += 1
            if "html" not in resp.headers.get("content-type", "html"):
                continue
            raw = extract_from_html(resp.text, url)
            if raw and raw.external_id not in seen_products:
                seen_products.add(raw.external_id)
                yield raw
            soup = BeautifulSoup(resp.text, "html.parser")
            for a in soup.find_all("a", href=True):
                link = urldefrag(urljoin(url, a["href"]))[0]
                if link not in visited and self._same_site(link):
                    visited.add(link)
                    queue.append(link)
