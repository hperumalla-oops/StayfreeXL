"""Small text helpers shared by the domain modules."""
from __future__ import annotations

import re

NUMBER_WORDS = {
    "a": 1, "an": 1, "one": 1, "ek": 1, "two": 2, "do": 2, "three": 3, "teen": 3, "four": 4, "char": 4,
    "five": 5, "paanch": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11,
    "twelve": 12, "fourteen": 14, "fifteen": 15, "twenty": 20, "thirty": 30, "sixty": 60, "ninety": 90,
}
NUM_RE = r"(?:\d+|" + "|".join(sorted(NUMBER_WORDS, key=len, reverse=True)) + r")"

FRACTIONS = {"½": 0.5, "1/2": 0.5, "half": 0.5, "aadha": 0.5, "¼": 0.25, "1/4": 0.25, "¾": 0.75, "3/4": 0.75}


def to_number(token: str) -> float | None:
    t = token.strip().lower()
    if t in FRACTIONS:
        return FRACTIONS[t]
    if t in NUMBER_WORDS:
        return float(NUMBER_WORDS[t])
    try:
        return float(t)
    except ValueError:
        return None


def to_int(token: str) -> int | None:
    n = to_number(token)
    return int(n) if n is not None else None


def norm_key(s: str) -> str:
    """Lowercase alphanumerics only, for alias matching ("Pan-D" -> "pand")."""
    return re.sub(r"[^a-z0-9]", "", s.lower())


def fmt_qty(value: float) -> str:
    if value == 0.5:
        return "½"
    if value == 0.25:
        return "¼"
    if value == 0.75:
        return "¾"
    return f"{value:g}"


# Words: any run of characters that are not whitespace or ASCII/Indic punctuation.
WORD_RE = re.compile(r"[^\s.,;:!?\"'()\[\]{}…।॥]+")
