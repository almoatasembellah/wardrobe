"""Product pages that build their content with JavaScript (Nuxt, Next, React storefronts).

Plain HTTP gets an empty shell from these sites, so this adapter opens each product page
from the site's sitemap in a headless browser, waits for it to finish loading, and reads
the finished page — exactly what a visitor sees.

Rules are the same as every other adapter: robots.txt is checked for every page, requests
are paced per host (at least 3 s), the browser identifies itself with Wardrobe's own
User-Agent (it never pretends to be a person's browser), and images, fonts and media are
not downloaded.

Reading order on each page: schema.org JSON-LD → microdata/OpenGraph → the visible page
(title, price, brand link, gallery). The page reading is generic, not tied to one store.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from datetime import datetime, timezone
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup, Tag

from app.collectors.base import BaseCollector, CollectionNotPermitted
from app.collectors.html_parser import extract_from_html
from app.collectors.http import PoliteClient
from app.collectors.structured_data import (
    discover_sitemap_products,
    find_product_nodes,
    parse_product,
)
from app.collectors.types import RawProduct, RawVariant, SourceRef
from app.core.netguard import BlockedAddress, check_url

MIN_INTERVAL = 3.0
# Placeholders, spinners and icons are not product photos.
_NOT_A_PHOTO = re.compile(r"^data:|\.svg(\?|$)|placeholder|spinner|loading|blank\.(gif|png)", re.I)
_PIXEL = bytes.fromhex(
    "47494638396101000100800000000000ffffff21f90401000000002c00000000010001000002024401003b"
)
_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
PAGE_TIMEOUT_MS = 30_000

_NUM = r"(\d{1,3}(?:[,\s]\d{3})+|\d+)(?:[.,](\d{1,2}))?"
_CUR = r"(EGP|LE|L\.E\.?|ج\.?\s?م\.?|جنيه)"
PRICE_RE = re.compile(rf"(?:{_CUR}\s*{_NUM})|(?:{_NUM}\s*{_CUR})", re.I)
BRAND_HREF = re.compile(r"/(brand|brands|vendor|vendors|designer|designers)(/|\?|$)", re.I)
SIZE_RE = re.compile(
    r"^(XXS|XS|S|M|L|XL|XXL|XXXL|2XL|3XL|4XL|\d{2}(\.5)?|ONE SIZE|FREE SIZE)$", re.I
)
SOLD_OUT = re.compile(r"sold out|out of stock|unavailable|غير متاح|نفذ|نفدت", re.I)
IN_STOCK = re.compile(r"add to cart|add to bag|buy now|أضف|اضف إلى|اشتري الآن", re.I)


def _amount(match: re.Match) -> str:
    groups = [g for g in match.groups()]
    # groups: cur, int, dec | int, dec, cur
    whole, dec = (groups[1], groups[2]) if groups[0] else (groups[3], groups[4])
    whole = re.sub(r"[,\s]", "", whole or "").translate(_DIGITS)
    dec = dec.translate(_DIGITS) if dec else dec
    return f"{whole}.{dec}" if dec else whole


def _info_block(h1: Tag) -> Tag:
    """The smallest ancestor of the title that also shows a price (the product's info column)."""
    node: Tag = h1
    for _ in range(8):
        if node.parent is None or not isinstance(node.parent, Tag):
            break
        node = node.parent
        if PRICE_RE.search(node.get_text(" ", strip=True)):
            return node
    return node


def _scopes(info: Tag, levels: int = 3) -> list[Tag]:
    """The info column and up to `levels` ancestors around it (nearest first)."""
    out, node = [info], info
    for _ in range(levels):
        if not isinstance(node.parent, Tag) or node.parent.name in ("body", "html"):
            break
        node = node.parent
        out.append(node)
    return out


def _gallery_images(info: Tag, title: str, page_url: str) -> list[str]:
    """Pictures beside the info column (the gallery), else pictures named after the product."""
    found: list[str] = []
    for scope in _scopes(info)[1:]:
        for img in scope.find_all("img"):
            if info in img.parents:
                continue
            src = img.get("src") or img.get("data-src") or ""
            if src and not _NOT_A_PHOTO.search(src):
                found.append(urljoin(page_url, src))
        if found:
            break
    if not found:
        body = info.find_parent("body")
        for img in body.find_all("img") if body else []:
            src = img.get("src") or ""
            if (
                title.lower() in (img.get("alt") or "").lower()
                and src
                and not _NOT_A_PHOTO.search(src)
            ):
                found.append(urljoin(page_url, img["src"]))
    return list(dict.fromkeys(found))[:12]


def _brand(info: Tag) -> str | None:
    for scope in _scopes(info, levels=2):
        for a in scope.find_all("a", href=True):
            if BRAND_HREF.search(urlsplit(a["href"]).path) and a.get_text(strip=True):
                return a.get_text(" ", strip=True)
    return None


def extract_rendered(html: str, page_url: str) -> RawProduct | None:
    """Read one finished product page. Pure function (no browser) so it can be tested."""
    nodes = find_product_nodes(html)
    if nodes:
        return parse_product(nodes[0], page_url)
    from_tags = extract_from_html(html, page_url)
    if from_tags and from_tags.title and any(v.price for v in from_tags.variants):
        return from_tags

    soup = BeautifulSoup(html, "html.parser")
    h1 = soup.find("h1")
    title = h1.get_text(" ", strip=True) if h1 else ""
    if not h1 or not title:
        return None
    info = _info_block(h1)
    text = info.get_text(" ", strip=True)
    prices = [_amount(m) for m in PRICE_RE.finditer(text)]
    if not prices:
        return None
    price = prices[0]
    original = prices[1] if len(prices) > 1 and float(prices[1]) > float(price) else None

    brand = _brand(info)

    # The product's whole column (sizes, Add to cart) can sit just outside the title+price
    # block: widen while no other product's price comes into view.
    detail = info
    for scope in _scopes(info, levels=2)[1:]:
        if len(PRICE_RE.findall(scope.get_text(" ", strip=True))) != len(prices):
            break
        detail = scope
    detail_text = detail.get_text(" ", strip=True)
    availability = (
        "unavailable"
        if SOLD_OUT.search(detail_text)
        else "available"
        if IN_STOCK.search(detail_text)
        else None
    )
    sizes: list[str] = []
    for el in detail.find_all(["button", "option", "label"]):
        label = el.get_text(" ", strip=True)
        if SIZE_RE.match(label) and label.upper() not in sizes:
            sizes.append(label.upper())
    variants = [
        RawVariant(
            size=s, price=price, original_price=original, currency="EGP", availability=availability
        )
        for s in sizes
    ] or [
        RawVariant(price=price, original_price=original, currency="EGP", availability=availability)
    ]

    meta = soup.find("meta", attrs={"name": "description"})
    return RawProduct(
        external_id=urlsplit(page_url).path.rstrip("/") or page_url,
        url=page_url,
        title=title,
        description=(meta.get("content") or None) if meta else None,
        images=_gallery_images(info, title, page_url),
        variants=variants,
        brand_name=brand,
        payload={"reader": "rendered-page", "prices_seen": prices[:4]},
        fetched_at=datetime.now(timezone.utc),
        evidence="html",
    )


def playwright_available() -> bool:
    try:
        import playwright.sync_api  # noqa: F401
    except ImportError:
        return False
    return True


class RenderedPageCollector(BaseCollector):
    key = "rendered"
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
        self.client.min_interval = max(self.client.min_interval, MIN_INTERVAL)

    def discover_products(self, source: SourceRef) -> Iterable[str]:
        return discover_sitemap_products(self.client, source.source_url)

    def iter_raw_products(self) -> Iterator[RawProduct]:
        try:
            from playwright.sync_api import Error as PlaywrightError
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            raise CollectionNotPermitted(
                "This store needs the page reader. Install it once in backend: "
                "pip install playwright  then  python -m playwright install chromium"
            ) from exc

        urls = list(self.discover_products(self.source))
        if not urls:
            return
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                context = browser.new_context(user_agent=self.client.user_agent, locale="en-US")

                # Skip heavy downloads without the store noticing: images get a 1×1 placeholder
                # (galleries often draw thumbnails only after images "load"), fonts and media
                # are dropped. The page's own scripts and data still load normally.
                def _route(route) -> None:
                    kind = route.request.resource_type
                    try:
                        check_url(route.request.url)
                    except BlockedAddress:
                        route.abort()  # SSRF guard: no private/loopback hosts
                        return
                    if kind == "image":
                        route.fulfill(status=200, content_type="image/gif", body=_PIXEL)
                    elif kind in ("media", "font"):
                        route.abort()
                    else:
                        route.continue_()

                context.route("**/*", _route)
                page = context.new_page()
                for url in urls:
                    if not self.client.allowed(url):
                        continue
                    self.client.pace(url)
                    try:
                        page.goto(url, wait_until="networkidle", timeout=PAGE_TIMEOUT_MS)
                        page.wait_for_selector("h1", timeout=10_000)
                    except PlaywrightError:
                        continue  # one slow page must not stop the run
                    raw = extract_rendered(page.content(), url)
                    if raw is not None:
                        yield raw
            finally:
                browser.close()

    def extract_product(self, product_url: str) -> RawProduct | None:  # pragma: no cover
        raise NotImplementedError(
            "Rendered pages are read in iter_raw_products (one browser per run)."
        )
