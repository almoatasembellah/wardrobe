"""Synonym dictionaries for colors, materials and categories.

A `Dictionary` maps raw strings to canonical keys. It is built from the seed JSON
(for workers and tests) and can be rebuilt from DB rows once admins edit synonyms.
Matching is exact on folded text first, then whole-phrase containment (longest synonym
wins). Nothing is guessed: no match → None, and the caller stores NULL (spec §5.5 rule 6).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from app.normalization.text import fold

_SEED = Path(__file__).resolve().parents[1] / "seed" / "data"


@dataclass(frozen=True)
class Match:
    key: str
    matched: str  # the synonym that matched
    exact: bool  # whole raw value matched (vs. phrase found inside longer text)


@dataclass
class Dictionary:
    _index: dict[str, str] = field(default_factory=dict)
    _patterns: list[tuple[re.Pattern[str], str, str]] = field(default_factory=list)

    @classmethod
    def from_pairs(cls, pairs: dict[str, list[str]]) -> Dictionary:
        d = cls()
        for key, synonyms in pairs.items():
            for syn in {key, *synonyms}:
                folded = fold(syn)
                if folded:
                    d._index.setdefault(folded, key)
        for folded, key in sorted(d._index.items(), key=lambda kv: -len(kv[0])):
            pattern = re.compile(rf"(?<![\w]){re.escape(folded)}(?![\w])")
            d._patterns.append((pattern, key, folded))
        return d

    def match(self, raw: str | None) -> Match | None:
        if not raw:
            return None
        folded = fold(raw)
        if folded in self._index:
            return Match(self._index[folded], folded, exact=True)
        for pattern, key, syn in self._patterns:
            if pattern.search(folded):
                return Match(key, syn, exact=False)
        return None

    def extract(self, folded: str) -> tuple[list[Match], str]:
        """Consume every synonym found in already-folded text, longest first.

        Returns the matches and the leftover text, so "faux leather" is taken before
        "leather" can match inside it.
        """
        found: dict[str, Match] = {}
        for pattern, key, syn in self._patterns:
            if pattern.search(folded):
                found.setdefault(key, Match(key, syn, exact=False))
                folded = pattern.sub(" ", folded)
        return list(found.values()), " ".join(folded.split())

    def match_all(self, raw: str | None) -> list[Match]:
        """All distinct keys found in free text, e.g. '60% cotton 40% polyester'."""
        if not raw:
            return []
        folded = fold(raw)
        found: dict[str, Match] = {}
        for pattern, key, syn in self._patterns:
            if key not in found and pattern.search(folded):
                found[key] = Match(key, syn, exact=False)
        return list(found.values())


def _load(name: str) -> list[dict]:
    return json.loads((_SEED / name).read_text(encoding="utf-8"))


@lru_cache
def colors() -> Dictionary:
    return Dictionary.from_pairs({c["en"]: c["synonyms"] + [c["ar"]] for c in _load("colors.json")})


@lru_cache
def attribute_options(code: str) -> Dictionary:
    for attr in _load("attributes.json"):
        if attr["code"] == code:
            return Dictionary.from_pairs(
                {o["key"]: o["synonyms"] + [o["en"], o["ar"]] for o in attr["options"]}
            )
    raise KeyError(f"Unknown attribute code: {code}")


def materials() -> Dictionary:
    return attribute_options("material")


# Raw product-type words → category slug (spec §7.2 stage 6: "Tee / T-Shirt → T-Shirt").
_CATEGORY_SYNONYMS: dict[str, list[str]] = {
    "t-shirts": [
        "t shirt",
        "tshirt",
        "tee",
        "tees",
        "polo",
        "bbt",
        "baby tee",
        "long sleeve tee",
        "long sleeve t shirt",
        "تيشيرت",
        "تي شيرت",
        "تيشرت",
        "بولو",
    ],
    "shirts": ["shirt", "blouse", "long sleeve shirt", "oxford shirt", "قميص", "بلوزة", "بلوزه"],
    "trousers": ["trousers", "pants", "chinos", "joggers", "sweatpants", "بنطلون", "بنطال", "شينو"],
    "jeans": ["jeans", "jean", "جينز", "بنطلون جينز"],
    "dresses": ["dress", "فستان", "فساتين"],
    # Admin-added (2026-11-22) and 2026-11-30 categories. Longer phrases win over shorter
    # ones, so "long sleeve shirt" stays a shirt and "short socks" stays socks.
    "top": [
        "tops",
        "tank",
        "tank top",
        "tank tops",
        "tanktop",
        "compression tank",
        "crop top",
        "camisole",
        "cami",
        "bodysuit",
        "body suit",
        "long sleeve",
        "long sleeves",
        "half sleeve top",
        "توب",
        "بادي",
    ],
    "sweater": [
        "sweater",
        "sweaters",
        "jumper",
        "pullover",
        "cardigan",
        "knitwear",
        "knit wear",
        "سويتر",
        "بلوفر",
        "كارديجان",
    ],
    "socks": ["socks", "sock", "short socks", "ankle socks", "شراب", "شرابات"],
    "suit": ["suit", "suits", "بدلة", "بدله"],
    "shorts": ["shorts", "swim shorts", "swimshorts", "boxer shorts", "شورت", "شورتات"],
    "skirts": ["skirt", "skirts", "جيبة", "جيبه", "تنورة"],
    "sets": [
        "set",
        "sets",
        "skirt set",
        "co-ord",
        "co ord",
        "coord",
        "two piece",
        "matching set",
        "طقم",
        "اطقم",
    ],
    "jackets": ["jacket", "coat", "blazer", "bomber", "جاكيت", "جاكت", "بليزر", "معطف", "بالطو"],
    "hoodies": ["hoodie", "hoody", "sweatshirt", "هودي", "سويت شيرت"],
    "sportswear": ["activewear", "leggings", "sports bra", "tracksuit", "ليجن", "ترينج"],
    "sneakers": [
        "sneakers",
        "sneaker",
        "trainers",
        "running shoes",
        "كوتشي",
        "حذاء رياضي",
        "سنيكرز",
    ],
    "formal-shoes": [
        "oxford",
        "derby",
        "loafers",
        "loafer",
        "classic shoes",
        "جزمة كلاسيك",
        "لوفر",
    ],
    "boots": ["boots", "boot", "بوت", "بووت"],
    "sandals": ["sandals", "sandal", "slides", "slippers", "صندل", "شبشب"],
    "heels": ["heels", "pumps", "stilettos", "كعب", "هاي هيلز"],
    "handbags": ["handbag", "tote", "shoulder bag", "شنطة يد", "شنطه يد", "توت"],
    "backpacks": ["backpack", "rucksack", "شنطة ظهر", "شنطه ظهر"],
    "crossbody": ["crossbody", "cross body", "sling bag", "شنطة كروس", "كروس"],
    "travel-bags": ["duffel", "luggage", "suitcase", "travel bag", "شنطة سفر", "شنطه سفر"],
    "watches": ["watch", "ساعة", "ساعه"],
    "jewelry": [
        "necklace",
        "bracelet",
        "ring",
        "earrings",
        "anklet",
        "سلسلة",
        "انسيال",
        "خاتم",
        "حلق",
    ],
    "belts": ["belt", "حزام", "حزام جلد"],
    "wallets": ["wallet", "cardholder", "card holder", "محفظة", "محفظه"],
    "sunglasses": ["sunglasses", "shades", "نظارة شمس", "نظاره شمس"],
    "hats": ["hat", "cap", "beanie", "bucket hat", "كاب", "قبعة", "طاقية"],
    # Parent categories — used only when no more specific word is present.
    "bags": ["bag", "bags", "شنطة", "شنطه", "شنط"],
    "shoes": ["shoes", "shoe", "footwear", "حذاء", "جزمة", "جزمه", "احذية"],
    "accessories": ["accessories", "accessory", "اكسسوارات", "اكسسوار"],
}


PARENT_CATEGORY_SLUGS = frozenset({"bags", "shoes", "accessories"})


@lru_cache
def categories() -> Dictionary:
    return Dictionary.from_pairs(_CATEGORY_SYNONYMS)
