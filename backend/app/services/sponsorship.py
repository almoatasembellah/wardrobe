"""Paid placements must be labelled (consumer protection and plain honesty).

A card is "sponsored" only when BOTH hold:
- its brand's `sponsored_until` is today or later (Cairo time), and
- the card sits in a curated spot: a featured section, or pinned by staff in Product order.
The same brand's products shown in normal, organic positions carry no label.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Brand

CAIRO = ZoneInfo("Africa/Cairo")


def today() -> date:
    return datetime.now(CAIRO).date()


def is_active(until: date | None, on: date | None = None) -> bool:
    return until is not None and until >= (on or today())


def sponsor_ids(db: Session) -> set[uuid.UUID]:
    return set(
        db.scalars(
            select(Brand.id).where(Brand.sponsored_until >= today(), Brand.deleted_at.is_(None))
        )
    )


def label(cards: list, curated_ids: Iterable, sponsors: set[uuid.UUID]) -> list:
    """Set `sponsored` on cards that are curated AND belong to a sponsoring brand."""
    curated = {str(i) for i in curated_ids}
    for card in cards:
        card.sponsored = card.brand.id in sponsors and str(card.id) in curated
    return cards
