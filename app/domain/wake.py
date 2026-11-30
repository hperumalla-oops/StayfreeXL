"""Wake phrase detection ("Saathi, prescription" / "Saathi, done")."""
from __future__ import annotations

from dataclasses import dataclass

from rapidfuzz import fuzz

from app.domain.text import WORD_RE

SAATHI_VARIANTS = {"saathi", "sathi", "saathee", "sathee", "saathy", "sathy", "saati", "sati", "saathii",
                   "साथी", "साथि", "ಸಾಥಿ", "ಸಾಥೀ", "ಸಾತಿ", "సాథి", "సాథీ", "సాతి"}
TARGETS = {"start": ["prescription", "prescriptions", "priscription", "rx", "प्रिस्क्रिप्शन", "ಪ್ರಿಸ್ಕ್ರಿಪ್ಷನ್", "ప్రిస్క్రిప్షన్"],
           "done": ["done", "dun", "finish", "finished", "डन", "ಡನ್", "డన్"]}


@dataclass
class WakeMatch:
    kind: str  # "start" | "done"
    start: int  # char offset where the wake phrase begins
    end: int  # char offset where it ends
    score: float


def _is_saathi(word: str, threshold: int) -> bool:
    w = word.lower()
    if w in SAATHI_VARIANTS:
        return True
    return w.isascii() and fuzz.ratio(w, "saathi") >= threshold


def find_wake_phrases(text: str, threshold: int = 80) -> list[WakeMatch]:
    words = [(m.start(), m.end(), m.group()) for m in WORD_RE.finditer(text)]
    out: list[WakeMatch] = []
    i = 0
    while i < len(words) - 1:
        s, _, w = words[i]
        if _is_saathi(w, threshold):
            nxt = words[i + 1][2].lower()
            best_kind, best = None, 0.0
            for kind, targets in TARGETS.items():
                for t in targets:
                    sc = 100.0 if nxt == t else (fuzz.ratio(nxt, t) if nxt.isascii() else 0.0)
                    if sc > best:
                        best_kind, best = kind, sc
            if best_kind and best >= threshold:
                out.append(WakeMatch(best_kind, s, words[i + 1][1], best))
                i += 2
                continue
        i += 1
    return out
