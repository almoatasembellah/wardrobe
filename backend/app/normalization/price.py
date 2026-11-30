"""Price and currency parsing. Never uses float (spec §5.1)."""

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from app.normalization.text import fold

_CURRENCY_ALIASES = {
    "EGP": ("egp", "le", "l.e", "l.e.", "e£", "ج.م", "ج م", "جم", "جنيه", "جنية", "جنيها"),
    "USD": ("usd", "$", "us$", "دولار"),
    "EUR": ("eur", "€", "يورو"),
    "SAR": ("sar", "ر.س", "ريال"),
    "AED": ("aed", "د.إ", "درهم"),
}
# Longest alias first; matched as a whole token so "sale" never reads as "le".
_ALIAS_PATTERNS = [
    (re.compile(rf"(?<![^\W\d_]){re.escape(fold(alias))}(?![^\W\d_])"), code)
    for code, aliases in _CURRENCY_ALIASES.items()
    for alias in aliases
]
_ALIAS_PATTERNS.sort(key=lambda pc: -len(pc[0].pattern))
_NUMBER = re.compile(r"\d[\d.,]*")
_CENTS = Decimal("0.01")


def _money(value: Decimal) -> Decimal:
    return value.quantize(_CENTS, rounding=ROUND_HALF_UP)


def normalize_currency(raw: str | None, default: str | None = None) -> str | None:
    """Map 'LE', 'ج.م', 'egp', '1,299 EGP' … to ISO 4217. Returns `default` when unrecognised."""
    if not raw:
        return default
    folded = fold(raw)
    for pattern, code in _ALIAS_PATTERNS:
        if pattern.search(folded):
            return code
    return default


def parse_price(raw: str | int | Decimal | None) -> Decimal | None:
    """Parse '1,299.00 EGP', 'LE 1.299', '١٬٢٩٩ ج.م' → Decimal('1299.00').

    Returns None when no unambiguous non-negative amount is present. A missing price is
    NULL, never 0.
    """
    if raw is None:
        return None
    if isinstance(raw, Decimal):
        return _money(raw) if raw >= 0 else None
    if isinstance(raw, int):
        return _money(Decimal(raw)) if raw >= 0 else None

    text = fold(str(raw)).replace("٬", ",").replace("٫", ".")
    if "-" in str(raw).strip()[:1]:
        return None
    numbers = _NUMBER.findall(text)
    if len(numbers) != 1:
        return None  # zero or several amounts ("from 300 to 500") — ambiguous
    num = numbers[0].rstrip(".,")

    if "," in num and "." in num:
        # Whichever separator comes last is the decimal mark.
        if num.rfind(",") > num.rfind("."):
            num = num.replace(".", "").replace(",", ".")
        else:
            num = num.replace(",", "")
    elif "," in num:
        head, _, tail = num.rpartition(",")
        num = num.replace(",", "") if len(tail) == 3 else f"{head.replace(',', '')}.{tail}"
    elif num.count(".") > 1 or (num.count(".") == 1 and len(num.rpartition(".")[2]) == 3):
        num = num.replace(".", "")  # "1.299" — thousands separator, common in EG stores

    try:
        value = Decimal(num)
    except InvalidOperation:
        return None
    return _money(value)
