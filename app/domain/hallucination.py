"""Filter Whisper's known hallucinations on silence / noise."""
from __future__ import annotations

import re

BLOCKLIST = [
    "thank you for watching", "thanks for watching", "please subscribe", "subscribe to my channel",
    "like and subscribe", "subtitles by", "subtitles by the amara.org community", "amara.org",
    "transcribed by", "thank you so much for watching", "see you in the next video", "bye bye",
    "ご視聴ありがとうございました", "продолжение следует", "sous-titres", "untertitel",
    "you", "thank you", "thank you.", "music", "[music]", "(music)", "silence",
]


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s.\[\]()]", " ", t.lower())).strip(" .")


def is_hallucination(text: str, no_speech_prob: float | None = None, avg_logprob: float | None = None,
                     max_no_speech: float = 0.6) -> bool:
    t = _norm(text or "")
    if not t:
        return True
    if no_speech_prob is not None and no_speech_prob > max_no_speech and (avg_logprob is None or avg_logprob < -0.5):
        return True
    for b in BLOCKLIST:
        bn = _norm(b)
        if t == bn or (len(bn) > 8 and bn in t and len(t) <= len(bn) + 12):
            return True
    return False
