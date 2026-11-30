"""WooCommerce stores via the public Store API (`/wp-json/wc/store/v1/products`).

The Store API is WooCommerce's own public, unauthenticated catalogue endpoint (it powers the
shop's block-based pages). Prices come in minor units, e.g. "125000" with
currency_minor_unit=2 → 1250.00.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from datetime import datetime, timezone
from decimal import Decimal
from itertools import product as cartesian
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.collectors.base import BaseCollector
from app.collectors.http import PoliteClient
from app.collectors.types import RawProduct, RawVariant, SourceRef

PER_PAGE = 100
MAX_PAGES = 100
MAX_VARIANTS = 30
API_PATH = "/wp-json/wc/store/v1/products"
_SIZE_NAMES = {"size", "sizes", "المقاس", "مقاس", "pa_size"}
_COLOR_NAMES = {"color", "colour", "colors", "اللون", "لون", "pa_color"}
_MATERIAL_NAMES = {"material", "fabric", "الخامة", "خامة", "pa_material"}


def _minor_to_major(value: str | None, minor_unit: int) -> str | None:
    if value in (None, ""):
        return None
    try:
        return str(Decimal(value) / (Decimal(10) ** minor_unit))
    except ArithmeticError:
        return None


def _html_text(html: str | None) -> str | None:
    text = BeautifulSoup(html or "", "html.parser").get_text(" ", strip=True)
    return text or None


def _terms(attributes: list[dict], names: set[str]) -> list[str]:
    for attr in attributes:
        if str(attr.get("name", "")).strip().lower() in names or attr.get("taxonomy") in names:
            return [t.get("name") for t in attr.get("terms", []) if t.get("name")]
    return []


def parse_woo_product(p: dict, store_url: str) -> RawProduct:
    prices = p.get("prices") or {}
    unit = int(prices.get("currency_minor_unit", 2) or 0)
    price = _minor_to_major(prices.get("sale_price") or prices.get("price"), unit)
    regular = _minor_to_major(prices.get("regular_price"), unit)
    attributes = p.get("attributes") or []
    sizes = _terms(attributes, _SIZE_NAMES) or [None]
    colors = _terms(attributes, _COLOR_NAMES) or [None]
    materials = _terms(attributes, _MATERIAL_NAMES)
    # Store API exposes stock per product, not per variation.
    availability = "available" if p.get("is_in_stock") else "unavailable"

    variants = [
        RawVariant(
            sku=p.get("sku") or None if (size, color) == (None, None) else None,
            size=size,
            color=color,
            price=price,
            original_price=regular if regular and regular != price else None,
            currency=prices.get("currency_code") or None,
            availability=availability,
        )
        for size, color in list(cartesian(sizes, colors))[:MAX_VARIANTS]
    ]
    url = p.get("permalink") or urljoin(store_url, f"/?p={p.get('id')}")
    categories = [c.get("name") for c in p.get("categories", []) if c.get("name")]
    return RawProduct(
        external_id=str(p["id"]),
        url=url,
        canonical_url=url,
        title=_html_text(p.get("name")) or "",
        description=_html_text(p.get("short_description")) or _html_text(p.get("description")),
        product_type=categories[-1] if categories else None,
        tags=categories + [t.get("name") for t in p.get("tags", []) if t.get("name")],
        material_text=", ".join(materials) or None,
        images=[i["src"] for i in p.get("images", []) if i.get("src")],
        variants=variants,
        payload=p,
        fetched_at=datetime.now(timezone.utc),
        evidence="structured",
    )


class WooCommerceCollector(BaseCollector):
    key = "woocommerce"
    allowed_permissions = frozenset(
        {"public_web", "public_structured_data", "authorized_api", "authorized_feed"}
    )

    def __init__(self, source: SourceRef, client: PoliteClient | None = None) -> None:
        super().__init__(source)
        self.client = client or PoliteClient()

    def _pages(self) -> Iterator[list[dict]]:
        for page in range(1, MAX_PAGES + 1):
            url = urljoin(self.source.source_url, f"{API_PATH}?per_page={PER_PAGE}&page={page}")
            items = self.client.get(url).json()
            if not isinstance(items, list) or not items:
                return
            yield items
            if len(items) < PER_PAGE:
                return

    def discover_products(self, source: SourceRef) -> Iterable[str]:
        for batch in self._pages():
            for p in batch:
                yield str(p["id"])

    def extract_product(self, product_url: str) -> RawProduct | None:
        data = self.client.get(urljoin(self.source.source_url, f"{API_PATH}/{product_url}")).json()
        return parse_woo_product(data, self.source.source_url)

    def iter_raw_products(self) -> Iterator[RawProduct]:
        for batch in self._pages():
            for p in batch:
                yield parse_woo_product(p, self.source.source_url)
