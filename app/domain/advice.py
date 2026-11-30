"""Map free-text advice to the closed set of phrase-library advice keys (deterministic fallback)."""
from __future__ import annotations

import re

from rapidfuzz import fuzz

ADVICE_THRESHOLD = 82

# Extra trigger phrases per key (English + common Hinglish). The phrase library's english_canonical
# text is always included too.
SYNONYMS: dict[str, list[str]] = {
    "avoid_salt": ["avoid salt", "less salt", "low salt", "reduce salt", "no salt", "namak kam", "salt restriction"],
    "walk_daily": ["walk daily", "daily walk", "walk every day", "morning walk", "walking daily", "roz chalna", "brisk walk"],
    "drink_water": ["drink more water", "plenty of water", "drink water", "more fluids", "plenty of fluids", "paani zyada"],
    "take_rest": ["take rest", "rest", "bed rest", "aaram karo", "proper rest"],
    "avoid_oily": ["avoid oily food", "no oily food", "avoid fried food", "less oil", "avoid oil", "tel kam"],
    "complete_course": ["complete the course", "complete full course", "complete the full course", "do not stop antibiotics", "finish the course"],
    "avoid_sugar": ["avoid sugar", "no sweets", "avoid sweets", "less sugar", "cheeni kam", "meetha band"],
    "no_smoking": ["stop smoking", "no smoking", "quit smoking", "avoid smoking", "beedi band"],
    "no_alcohol": ["no alcohol", "avoid alcohol", "stop alcohol", "stop drinking", "sharab band"],
    "eat_fruits_veg": ["eat fruits and vegetables", "more vegetables", "green vegetables", "fruits and vegetables"],
    "sleep_well": ["sleep well", "proper sleep", "sleep on time", "good sleep"],
    "check_sugar": ["check sugar", "check blood sugar", "monitor sugar", "sugar test regularly"],
    "check_bp": ["check bp", "check blood pressure", "monitor bp", "bp check regularly"],
    "warm_water_gargle": ["salt water gargle", "warm water gargle", "gargle", "garara"],
    "steam_inhalation": ["steam inhalation", "take steam", "steam", "bhaap"],
    "light_food": ["light food", "light diet", "easily digestible food", "soft diet", "khichdi"],
    "drink_ors": ["ors after every loose stool", "take ors", "drink ors"],
    "boiled_water": ["boiled water", "drink boiled water", "boiled and cooled water"],
    "avoid_outside_food": ["avoid outside food", "no outside food", "avoid street food", "bahar ka khana band"],
    "wash_hands": ["wash hands", "hand washing", "wash hands before eating"],
    "foot_care": ["foot care", "check feet daily", "take care of feet"],
    "no_self_medication": ["do not stop medicines", "dont stop medicines", "continue medicines", "do not stop tablets"],
    "come_if_worse": ["come back if worse", "come early if worse", "return if symptoms worsen", "if worse come back", "sos visit"],
    "fasting_blood_test": ["fasting blood test", "fasting sugar test", "fbs before next visit", "get fasting blood sugar"],
    "bring_reports": ["bring reports", "bring this paper", "bring old reports"],
    "avoid_cold_drinks": ["avoid cold drinks", "no cold drinks", "avoid ice cream", "no cold water"],
    "reduce_weight": ["reduce weight", "lose weight", "weight loss", "weight kam"],
}


def _norm(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def match_advice(text: str, library_keys: dict[str, str]) -> str | None:
    """Return the best advice key for `text`, or None.

    `library_keys` maps advice key -> english_canonical (only keys present in the library count).
    """
    t = _norm(text)
    if not t:
        return None
    best_key, best_score = None, 0.0
    for key, english in library_keys.items():
        candidates = [english, *SYNONYMS.get(key, [])]
        for c in candidates:
            c_n = _norm(c)
            if not c_n:
                continue
            score = fuzz.token_set_ratio(t, c_n) if len(c_n.split()) > 1 else (100.0 if c_n in t.split() and len(t.split()) <= 3 else fuzz.ratio(t, c_n))
            if score > best_score:
                best_key, best_score = key, score
    return best_key if best_score >= ADVICE_THRESHOLD else None
