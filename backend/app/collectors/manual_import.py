"""CSV import for sources entered by staff or supplied by brands (spec §7.2 stage 4, priority 6).

One row per variant. Rows sharing `external_id` form one product.
Columns: external_id, url, title, description, product_type, material, image_urls (| separated),
         sku, size, color, price, original_price, currency, availability
"""

from __future__ import annotations

import csv
from collections.abc import Iterable, Iterator
from datetime import datetime, timezone
from pathlib import Path

from app.collectors.base import BaseCollector
from app.collectors.types import RawProduct, RawVariant, SourceRef


class ManualImportCollector(BaseCollector):
    key = "manual_import"
    allowed_permissions = frozenset({"manual_only", "authorized_feed", "authorized_api"})

    def __init__(self, source: SourceRef, csv_path: str | Path, evidence: str = "manual") -> None:
        super().__init__(source)
        self.csv_path = Path(csv_path)
        self.evidence = evidence  # "feed" when the brand supplied the file

    def _rows(self) -> list[dict[str, str]]:
        with self.csv_path.open(encoding="utf-8-sig", newline="") as f:
            return [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(f)]

    def discover_products(self, source: SourceRef) -> Iterable[str]:
        return list(dict.fromkeys(r["external_id"] for r in self._rows()))

    def extract_product(self, product_url: str) -> RawProduct | None:
        return next((p for p in self.iter_raw_products() if p.external_id == product_url), None)

    def iter_raw_products(self) -> Iterator[RawProduct]:
        grouped: dict[str, list[dict[str, str]]] = {}
        for row in self._rows():
            grouped.setdefault(row["external_id"], []).append(row)
        for ext_id, rows in grouped.items():
            first = rows[0]
            yield RawProduct(
                external_id=ext_id,
                url=first["url"],
                canonical_url=first["url"],
                title=first["title"],
                description=first.get("description") or None,
                product_type=first.get("product_type") or None,
                material_text=first.get("material") or None,
                images=[u for u in first.get("image_urls", "").split("|") if u],
                variants=[
                    RawVariant(
                        sku=r.get("sku") or None,
                        size=r.get("size") or None,
                        color=r.get("color") or None,
                        price=r.get("price") or None,
                        original_price=r.get("original_price") or None,
                        currency=r.get("currency") or None,
                        availability=r.get("availability") or None,
                    )
                    for r in rows
                ],
                payload={"rows": rows},
                fetched_at=datetime.now(timezone.utc),
                evidence=self.evidence,
            )
