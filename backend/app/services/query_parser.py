"""Turn a free-text search into structured filters + leftover keywords (spec §3.2).

"Linen shirt under EGP 1,000" → material=linen, category=shirts, price_max=1000
"شنطة جلد بني"               → category=bags, material=leather, color=Brown
"حذاء رياضي رجالي"           → category=sneakers, gender=men

Pure function, no DB — the same parser can later feed Meilisearch filters.
"""

import re
from dataclasses import dataclass, field
from decimal import Decimal

from app.normalization import dictionary
from app.normalization.price import parse_price
from app.normalization.text import fold

_AMOUNT = r"(?:egp|le|l\.e\.?|ج\.?م|جنيه)?\s*(\d[\d.,]*)\s*(?:egp|le|l\.e\.?|ج\.?م|جنيه)?"
_PRICE_MAX = re.compile(
    rf"(?:under|below|less than|max|up to|<|تحت|اقل من|لحد|بحد اقصي)\s*{_AMOUNT}"
)
_PRICE_MIN = re.compile(rf"(?:over|above|more than|min|from|>|فوق|اكثر من|اكتر من|من)\s*{_AMOUNT}")

_GENDER_WORDS = {
    "men": ["men", "mens", "men's", "man", "male", "رجالي", "رجالى", "رجال", "شبابي"],
    "women": [
        "women",
        "womens",
        "women's",
        "woman",
        "ladies",
        "female",
        "نسائي",
        "حريمي",
        "حريمى",
        "ستاتي",
    ],
    "kids": [
        "kids",
        "kid",
        "children",
        "boys",
        "girls",
        "baby",
        "اطفال",
        "ولادي",
        "اولادي",
        "بناتي",
    ],
    "unisex": ["unisex", "يونيسكس"],
}
_GENDERS = dictionary.Dictionary.from_pairs(_GENDER_WORDS)
_STOPWORDS = {
    "for",
    "in",
    "the",
    "a",
    "with",
    "and",
    "egp",
    "le",
    "ج.م",
    "جنيه",
    "لل",
    "ل",
    "في",
    "و",
}


@dataclass
class ParsedQuery:
    raw: str
    keywords: list[str] = field(default_factory=list)
    category_slug: str | None = None
    colors: list[str] = field(default_factory=list)  # color name_en
    materials: list[str] = field(default_factory=list)  # attribute option keys
    gender: str | None = None
    price_min: Decimal | None = None
    price_max: Decimal | None = None


def parse_query(q: str) -> ParsedQuery:
    parsed = ParsedQuery(raw=q)
    text = fold(q)

    if m := _PRICE_MAX.search(text):
        parsed.price_max = parse_price(m.group(1))
        text = text.replace(m.group(0), " ")
    if m := _PRICE_MIN.search(text):
        parsed.price_min = parse_price(m.group(1))
        text = text.replace(m.group(0), " ")

    genders, text = _GENDERS.extract(text)
    if len(genders) == 1:
        parsed.gender = genders[0].key

    # Category first: "running shoes" must not leave "shoes" for anything else.
    cats, text = dictionary.categories().extract(text)
    if cats:
        # extract() runs longest-synonym first, so the first match is the most specific.
        parsed.category_slug = cats[0].key

    mats, text = dictionary.materials().extract(text)
    parsed.materials = [m.key for m in mats]
    cols, text = dictionary.colors().extract(text)
    parsed.colors = [c.key for c in cols]

    parsed.keywords = [w for w in text.split() if w not in _STOPWORDS and len(w) > 1]
    return parsed
