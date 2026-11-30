"""Shopify storefronts via the public `/products.json` endpoint.

Runs only when the source has been assessed as permitting it. The endpoint does not
state the store currency, so it is taken from the source configuration (default EGP).
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from datetime import datetime, timezone
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from app.collectors.base import BaseCollector
from app.collectors.http import PoliteClient
from app.collectors.types import RawProduct, RawVariant, SourceRef

PAGE_LIMIT = 250
MAX_PAGES = 200
_SIZE_OPTIONS = {"size", "المقاس", "مقاس"}
_COLOR_OPTIONS = {"color", "colour", "اللون", "لون"}


def parse_shopify_product(p: dict, store_url: str, currency: str = "EGP") -> RawProduct:
    options = [str(o.get("name", "")).strip().lower() for o in p.get("options", [])]

    def option_value(variant: dict, names: set[str]) -> str | None:
        for i, name in enumerate(options[:3], start=1):
            if name in names:
                return variant.get(f"option{i}")
        return None

    tags = p.get("tags") or []
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]
    url = urljoin(store_url, f"/products/{p['handle']}")
    description = (
        BeautifulSoup(p.get("body_html") or "", "html.parser").get_text(" ", strip=True) or None
    )

    return RawProduct(
        external_id=str(p["id"]),
        url=url,
        canonical_url=url,
        title=p.get("title") or "",
        description=description,
        product_type=p.get("product_type") or None,
        tags=tags,
        images=[img["src"] for img in p.get("images", []) if img.get("src")],
        variants=[
            RawVariant(
                sku=v.get("sku") or None,
                size=option_value(v, _SIZE_OPTIONS),
                color=option_value(v, _COLOR_OPTIONS),
                price=v.get("price"),
                original_price=v.get("compare_at_price"),
                currency=currency,
                availability="available"
                if v.get("available") is True
                else "unavailable"
                if v.get("available") is False
                else None,
            )
            for v in p.get("variants", [])
        ],
        payload=p,
        fetched_at=datetime.now(timezone.utc),
        evidence="structured",
    )


class ShopifyCollector(BaseCollector):
    key = "shopify"
    allowed_permissions = frozenset({"public_web", "public_structured_data", "authorized_api"})

    def __init__(
        self, source: SourceRef, client: PoliteClient | None = None, currency: str = "EGP"
    ) -> None:
        super().__init__(source)
        self.client = client or PoliteClient()
        self.currency = currency

    def _pages(self) -> Iterator[list[dict]]:
        for page in range(1, MAX_PAGES + 1):
            url = urljoin(self.source.source_url, f"/products.json?limit={PAGE_LIMIT}&page={page}")
            products = self.client.get(url).json().get("products", [])
            if not products:
                return
            yield products

    def discover_products(self, source: SourceRef) -> Iterable[str]:
        for batch in self._pages():
            for p in batch:
                yield urljoin(source.source_url, f"/products/{p['handle']}")

    def extract_product(self, product_url: str) -> RawProduct | None:
        data = self.client.get(f"{product_url.rstrip('/')}.json").json()
        return parse_shopify_product(data["product"], self.source.source_url, self.currency)

    def iter_raw_products(self) -> Iterator[RawProduct]:
        # Bulk listing already contains full product data — one request per 250 products.
        for batch in self._pages():
            for p in batch:
                yield parse_shopify_product(p, self.source.source_url, self.currency)
