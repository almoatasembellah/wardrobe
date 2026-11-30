from decimal import Decimal

import pytest

from app.normalization import dictionary
from app.normalization.price import normalize_currency, parse_price
from app.normalization.text import fold


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("أسود", "اسود"),
        ("اسوَد", "اسود"),
        ("كحلى", "كحلي"),
        ("شنطة", "شنطه"),
        ("T-Shirt", "t shirt"),
        ("Écru", "ecru"),
        ("قطن ١٠٠٪", "قطن 100%"),
    ],
)
def test_fold_unifies_variants(a: str, b: str) -> None:
    assert fold(a) == fold(b)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1,299.00 EGP", Decimal("1299.00")),
        ("LE 1.299", Decimal("1299.00")),
        ("١٬٢٩٩ ج.م", Decimal("1299.00")),
        ("EGP 450", Decimal("450.00")),
        ("1.299,50 €", Decimal("1299.50")),
        ("899.5", Decimal("899.50")),
        (750, Decimal("750.00")),
        (Decimal("12.345"), Decimal("12.35")),
    ],
)
def test_parse_price(raw, expected: Decimal) -> None:
    assert parse_price(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "Sold out", "from 300 to 500", "-50", -5])
def test_parse_price_returns_none_when_ambiguous_or_missing(raw) -> None:
    assert parse_price(raw) is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("EGP", "EGP"),
        ("LE", "EGP"),
        ("L.E.", "EGP"),
        ("ج.م", "EGP"),
        ("1,299 جنيه", "EGP"),
        ("$", "USD"),
        ("usd", "USD"),
    ],
)
def test_normalize_currency(raw: str, expected: str) -> None:
    assert normalize_currency(raw) == expected


def test_currency_does_not_match_inside_words() -> None:
    assert normalize_currency("Summer sale") is None
    assert normalize_currency("Summer sale", default="EGP") == "EGP"


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Jet Black", "Black"),
        ("Noir", "Black"),
        ("أسود", "Black"),
        ("كحلي", "Navy"),
        ("Heather Grey", "Grey"),
        ("نبيتى", "Burgundy"),
    ],
)
def test_color_synonyms(raw: str, expected: str) -> None:
    m = dictionary.colors().match(raw)
    assert m is not None and m.key == expected


def test_color_found_inside_title_is_not_exact() -> None:
    m = dictionary.colors().match("Oversized Tee - Navy Blue")
    assert m is not None
    assert m.key == "Navy"  # longest synonym wins over "blue"
    assert m.exact is False


def test_unknown_color_returns_none() -> None:
    assert dictionary.colors().match("Galaxy Shimmer") is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Cotton 100%", "cotton"),
        ("Pure Cotton", "cotton"),
        ("قطن", "cotton"),
        ("PU leather", "faux_leather"),
        ("Genuine Leather", "leather"),
        ("جلد طبيعى", "leather"),
    ],
)
def test_material_synonyms(raw: str, expected: str) -> None:
    m = dictionary.materials().match(raw)
    assert m is not None and m.key == expected


def test_material_blend_finds_all() -> None:
    keys = {m.key for m in dictionary.materials().match_all("60% Cotton, 40% Polyester")}
    assert keys == {"cotton", "polyester"}


def test_faux_leather_not_reported_as_leather() -> None:
    keys = {m.key for m in dictionary.materials().match_all("Vegan leather crossbody")}
    assert "faux_leather" in keys


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Basic Tee", "t-shirts"),
        ("تيشيرت قطن", "t-shirts"),
        ("Leather Belt", "belts"),
        ("شنطة ظهر", "backpacks"),
        ("Running Shoes", "sneakers"),
    ],
)
def test_category_synonyms(raw: str, expected: str) -> None:
    m = dictionary.categories().match(raw)
    assert m is not None and m.key == expected


def test_new_category_words_2026_11_30() -> None:
    from app.collectors.base import BaseCollector as B

    cases = {
        "Essential Cotton Shorts": "shorts",
        "Mavin Essential Short Socks": "socks",
        "Stealth Compression Tank": "top",
        "Seamless Bodysuit": "top",
        "Long Sleeve Shirt": "shirts",
        "Classic Oxford Shirt": "shirts",
        "Short Sleeve Tee": "t-shirts",
        "Ruffled Knit Skirt Set": "sets",
        "Knit Skirt": "skirts",
        "Crew Neck Knit Sweater": "sweater",
        "Oxford Leather Shoes": "formal-shoes",
    }
    for title, slug in cases.items():
        m = B.infer_category(None, title, [])
        assert m is not None and m.key == slug, (title, m)
