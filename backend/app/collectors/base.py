"""The collector contract (spec §7.3).

Every adapter implements `discover_products` and `extract_product`. Normalization and
validation are shared here so every source is held to the same rules; adapters override
them only for genuinely source-specific quirks.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Iterator
from dataclasses import asdict
from decimal import Decimal
from typing import ClassVar

from app.collectors.types import (
    NormalizedAttr,
    NormalizedProduct,
    NormalizedVariant,
    RawProduct,
    SourceRef,
    ValidationIssue,
)
from app.normalization import dictionary
from app.normalization.price import normalize_currency, parse_price
from app.normalization.text import fold

# Field-level confidence by how the data was obtained (spec §7.2 stage 8).
EVIDENCE_CONFIDENCE = {
    "feed": Decimal("0.95"),
    "api": Decimal("0.95"),
    "manual": Decimal("0.90"),
    "structured": Decimal("0.80"),
    "html": Decimal("0.60"),
}
# A value found inside free text (title/description) rather than a dedicated field.
INFERRED_PENALTY = Decimal("0.35")

_AVAILABILITY_WORDS = {
    "available": {"instock", "in stock", "available", "true", "limitedavailability", "متاح",
                  "متوفر"},
    "unavailable": {
        "unavailable","outofstock", "out of stock", "soldout", "sold out", "false",
                    "discontinued", "غير متاح", "نفذ", "نفدت الكمية"},
}  # fmt: skip
_GENDER_HINTS = {
    "men": ("men", "mens", "man", "رجالي"),
    "women": ("women", "womens", "woman", "ladies", "نسائي", "حريمي"),
    "kids": ("kids", "boys", "girls", "baby", "اطفال"),
    "unisex": ("unisex",),
}


class CollectionNotPermitted(Exception):
    """The source's collection_permission does not allow this adapter to run."""


class BaseCollector:
    #: Registry key stored in brand_sources.adapter.
    key: ClassVar[str] = "base"
    #: collection_permission values under which this adapter may run.
    allowed_permissions: ClassVar[frozenset[str]] = frozenset()

    def __init__(self, source: SourceRef) -> None:
        if source.collection_permission not in self.allowed_permissions:
            raise CollectionNotPermitted(
                f"{self.key} cannot run on a source with permission "
                f"'{source.collection_permission}'"
            )
        self.source = source

    # ----- adapter-specific -----

    def discover_products(self, source: SourceRef) -> Iterable[str]:
        """Yield product URLs (or IDs) available at the source."""
        raise NotImplementedError

    def extract_product(self, product_url: str) -> RawProduct | None:
        """Fetch one product and return what the source says, unmodified."""
        raise NotImplementedError

    def iter_raw_products(self) -> Iterator[RawProduct]:
        """Default flow: discover then extract each. Bulk APIs override this."""
        for url in self.discover_products(self.source):
            raw = self.extract_product(url)
            if raw is not None:
                yield raw

    # ----- shared -----

    def normalize_product(self, raw_data: RawProduct) -> NormalizedProduct:
        base_conf = EVIDENCE_CONFIDENCE.get(raw_data.evidence, Decimal("0.5"))
        haystack = " ".join(filter(None, [raw_data.title, raw_data.product_type, *raw_data.tags]))

        category = self.infer_category(raw_data.product_type, raw_data.title, raw_data.tags)

        attributes: list[NormalizedAttr] = []
        if raw_data.material_text:
            for m in dictionary.materials().match_all(raw_data.material_text):
                attributes.append(
                    NormalizedAttr("material", m.key, raw_data.material_text, base_conf)
                )
        else:
            # Inferred from title/tags only → low confidence, never shown as fact.
            for m in dictionary.materials().match_all(haystack):
                attributes.append(
                    NormalizedAttr(
                        "material", m.key, haystack, max(base_conf - INFERRED_PENALTY, Decimal(0))
                    )
                )

        variants = []
        for v in raw_data.variants:
            # EGP is the initial market default when a source omits the currency.
            currency = normalize_currency(v.currency, default="EGP")
            color = dictionary.colors().match(v.color) if v.color else None
            price = parse_price(v.price)
            original = parse_price(v.original_price)
            variants.append(
                NormalizedVariant(
                    sku=v.sku or None,
                    size=(v.size or "").strip() or None,
                    color_name=color.key if color else None,
                    raw_color=v.color,
                    price=price,
                    original_price=original if original and price and original > price else None,
                    currency=currency,
                    availability=self.normalize_availability(v.availability),
                )
            )

        return NormalizedProduct(
            raw=raw_data,
            name=" ".join(raw_data.title.split()),
            description=raw_data.description,
            category_slug=category.key if category else None,
            gender=self.infer_gender(haystack),
            attributes=attributes,
            variants=variants,
            images=list(dict.fromkeys(raw_data.images)),
            source_hash=self.hash_raw(raw_data),
        )

    def validate_product(self, product: NormalizedProduct) -> list[ValidationIssue]:
        issues: list[ValidationIssue] = []
        if not product.name:
            issues.append(ValidationIssue("manual_review", "high", "Missing title", blocking=True))
        if not product.raw.url.startswith(("http://", "https://")):
            issues.append(
                ValidationIssue("broken_link", "high", "Invalid product URL", blocking=True)
            )
        if not product.variants or all(v.price is None for v in product.variants):
            issues.append(ValidationIssue("invalid_price", "high", "No parseable price"))
        for v in product.variants:
            if v.price is not None and v.price <= 0:
                issues.append(
                    ValidationIssue("invalid_price", "high", f"Non-positive price {v.price}",
                                    blocking=True)
                )  # fmt: skip
        if product.category_slug is None:
            issues.append(ValidationIssue("missing_attribute", "medium", "Category not mapped"))
        if not any(a.code == "material" for a in product.attributes):
            issues.append(ValidationIssue("missing_attribute", "low", "Material unknown"))
        if any(a.confidence < Decimal("0.5") for a in product.attributes):
            issues.append(ValidationIssue("low_confidence", "low", "Inferred attribute values"))
        if not product.images:
            issues.append(ValidationIssue("missing_attribute", "medium", "No images"))
        return issues

    # ----- helpers -----

    @staticmethod
    def normalize_availability(raw: str | bool | None) -> str:
        if raw is None:
            return "unknown"
        value = fold(str(raw)).rsplit("/", 1)[-1]  # schema.org URLs → last segment
        for state, words in _AVAILABILITY_WORDS.items():
            if value in words:
                return state
        return "unknown"

    @staticmethod
    def infer_category(
        product_type: str | None, title: str | None, tags
    ) -> dictionary.Match | None:
        """Prefer the most specific category from any field: a store's generic type "Bags"
        must not override "Crossbody" in the title."""
        candidates = [
            m
            for text in (product_type, title, *(tags or []))
            if (m := dictionary.categories().match(text))
        ]
        return next(
            (m for m in candidates if m.key not in dictionary.PARENT_CATEGORY_SLUGS),
            candidates[0] if candidates else None,
        )

    @staticmethod
    def infer_gender(text: str) -> str | None:
        words = set(fold(text).replace("'", "").split())
        hits = [g for g, hints in _GENDER_HINTS.items() if words & set(hints)]
        return hits[0] if len(hits) == 1 else None

    @staticmethod
    def hash_raw(raw: RawProduct) -> str:
        data = asdict(raw)
        data.pop("fetched_at", None)
        data.pop("payload", None)
        if data.get("brand_name") is None:
            data.pop("brand_name", None)  # unchanged hashes for single-brand sources
        return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()
