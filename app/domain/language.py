"""Patient language detection helpers."""
from __future__ import annotations

from collections import Counter

WHISPER_LANGUAGE_MAP = {"kannada": "kn", "telugu": "te", "hindi": "hi", "english": "en",
                        "kn": "kn", "te": "te", "hi": "hi", "en": "en"}
ALLOWED = {"kn", "te", "hi", "en"}


def map_language(name: str | None) -> str | None:
    if not name:
        return None
    return WHISPER_LANGUAGE_MAP.get(name.strip().lower())


def script_language(text: str) -> str | None:
    """Guess language from the script (used for typed turns and as a sanity check)."""
    counts = Counter()
    for ch in text:
        o = ord(ch)
        if 0x0C80 <= o <= 0x0CFF:
            counts["kn"] += 1
        elif 0x0C00 <= o <= 0x0C7F:
            counts["te"] += 1
        elif 0x0900 <= o <= 0x097F:
            counts["hi"] += 1
        elif ch.isascii() and ch.isalpha():
            counts["en"] += 1
    if not counts:
        return None
    return counts.most_common(1)[0][0]


def detect_patient_language(samples: list[tuple[str | None, int]]) -> str | None:
    """samples: [(language, duration_ms)] for patient utterances in order.

    Detected when >= 2 utterances agree (and that language leads), or >= 4 s of speech in it.
    """
    langs = [(l, d) for l, d in samples if l in ALLOWED]
    if not langs:
        return None
    counts = Counter(l for l, _ in langs)
    durations: Counter = Counter()
    for l, d in langs:
        durations[l] += d or 0
    top, n = counts.most_common(1)[0]
    others = [c for l, c in counts.items() if l != top]
    if n >= 2 and all(n > c for c in others):
        return top
    top_d, d = durations.most_common(1)[0] if durations else (None, 0)
    if top_d and d >= 4000 and all(d > v for l, v in durations.items() if l != top_d):
        return top_d
    return None
