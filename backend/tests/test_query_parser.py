from decimal import Decimal

from app.services.query_parser import parse_query


def test_spec_example_black_cotton_tshirt() -> None:
    p = parse_query("Black cotton T-shirt")
    assert p.category_slug == "t-shirts"
    assert p.materials == ["cotton"]
    assert p.colors == ["Black"]
    assert p.keywords == []


def test_spec_example_linen_shirt_under_price() -> None:
    p = parse_query("Linen shirt under EGP 1,000")
    assert p.category_slug == "shirts"
    assert p.materials == ["linen"]
    assert p.price_max == Decimal("1000.00")


def test_spec_example_arabic_brown_leather_bag() -> None:
    p = parse_query("شنطة جلد بني")
    assert p.category_slug == "bags"
    assert p.materials == ["leather"]
    assert p.colors == ["Brown"]


def test_spec_example_arabic_mens_sneakers() -> None:
    p = parse_query("حذاء رياضي رجالي")
    assert p.category_slug == "sneakers"
    assert p.gender == "men"


def test_specific_category_beats_parent() -> None:
    assert parse_query("leather backpack").category_slug == "backpacks"
    assert parse_query("شنطة ظهر").category_slug == "backpacks"


def test_faux_leather_is_not_leather() -> None:
    assert parse_query("faux leather jacket").materials == ["faux_leather"]


def test_women_does_not_match_men() -> None:
    assert parse_query("women linen dress").gender == "women"


def test_arabic_price_range() -> None:
    p = parse_query("فستان اقل من ٢٠٠٠ جنيه")
    assert p.category_slug == "dresses"
    assert p.price_max == Decimal("2000.00")


def test_unknown_words_remain_keywords() -> None:
    p = parse_query("vintage oversized hoodie")
    assert p.category_slug == "hoodies"
    assert "vintage" in p.keywords
