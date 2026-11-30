"""Maps brand_sources.adapter → collector class."""

from app.collectors.base import BaseCollector
from app.collectors.html_parser import GenericHtmlCollector
from app.collectors.manual_import import ManualImportCollector
from app.collectors.rendered import RenderedPageCollector
from app.collectors.shopify import ShopifyCollector
from app.collectors.structured_data import StructuredDataCollector
from app.collectors.woocommerce import WooCommerceCollector

COLLECTORS: dict[str, type[BaseCollector]] = {
    c.key: c
    for c in (
        ShopifyCollector,
        WooCommerceCollector,
        StructuredDataCollector,
        GenericHtmlCollector,
        RenderedPageCollector,
        ManualImportCollector,
    )
}


def get_collector(adapter: str) -> type[BaseCollector]:
    try:
        return COLLECTORS[adapter]
    except KeyError as exc:
        raise KeyError(f"No collector registered for adapter '{adapter}'") from exc
