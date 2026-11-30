"""Text folding shared by normalization and search, for Arabic and English."""

import re
import unicodedata

_ARABIC_DIACRITICS = re.compile(r"[ؐ-ًؚ-ٰٟۖ-ۭـ]")  # + tatweel
_ARABIC_INDIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "01234567890123456789")
_ARABIC_LETTER_FOLD = str.maketrans(
    {
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ٱ": "ا",
        "ى": "ي",  # alef maqsura → ya (Egyptian spelling uses both)
        "ة": "ه",  # ta marbuta → ha
        "ؤ": "و",
        "ئ": "ي",
        "٪": "%",
        "،": ",",
    }
)
_WS = re.compile(r"\s+")


def fold(value: str) -> str:
    """Lower-case, strip accents/diacritics, unify Arabic letter variants and digits.

    Used on both sides of every dictionary match, so "أسود", "اسود" and "اسوَد" all match.
    """
    s = unicodedata.normalize("NFKC", value)
    s = _ARABIC_DIACRITICS.sub("", s)
    s = s.translate(_ARABIC_INDIC_DIGITS).translate(_ARABIC_LETTER_FOLD)
    # Drop Latin accents (é → e) without touching Arabic letters.
    s = "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")
    s = s.lower().replace("-", " ").replace("_", " ")
    return _WS.sub(" ", s).strip()
