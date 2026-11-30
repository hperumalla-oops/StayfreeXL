"""Drug catalog and deterministic fuzzy matching (never substitutes silently)."""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from rapidfuzz import fuzz, process

from app.domain.text import norm_key

MATCH_THRESHOLD = 88  # fuzzy score needed to accept a match (an amber "check" flag is still raised)


@dataclass
class Drug:
    id: str
    generic_name: str
    brand_names: list[str]
    form: str | None = None
    unit: str = "mg"
    strengths: list[float] = field(default_factory=list)
    max_single_dose: float | None = None
    max_daily_dose: float | None = None
    # {"Amlo": {"kn": "ಆಮ್ಲೋ", "te": "ఆమ్లో"}}
    transliterations: dict[str, dict[str, str]] = field(default_factory=dict)
    transliteration_verified: bool = False
    clinically_reviewed: bool = False

    @property
    def aliases(self) -> list[str]:
        return [*self.brand_names, self.generic_name]

    def display(self) -> str:
        brands = ", ".join(self.brand_names[:3])
        return f"{self.generic_name} ({brands})" if brands else self.generic_name


@dataclass
class DrugMatch:
    drug: Drug | None
    alias: str | None
    score: float
    exact: bool
    name_part: str
    strength_value: float | None
    suggestions: list[dict]


_STRENGTH_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(mg|mcg|g|ml)?\s*$", re.I)


def split_name_strength(name_as_spoken: str) -> tuple[str, float | None]:
    """'Amlo 5' -> ('Amlo', 5.0); 'Dolo 650 mg' -> ('Dolo', 650.0); 'Pan-D' -> ('Pan-D', None)."""
    s = name_as_spoken.strip()
    m = _STRENGTH_RE.search(s)
    if m and m.start() > 0:
        name = s[: m.start()].strip(" -")
        if name:
            return name, float(m.group(1))
    return s, None


class DrugCatalog:
    def __init__(self, drugs: list[Drug]):
        self.drugs = {d.id: d for d in drugs}
        self._alias_index: dict[str, tuple[Drug, str]] = {}
        for d in drugs:
            for alias in d.aliases:
                k = norm_key(alias)
                if k and k not in self._alias_index:
                    self._alias_index[k] = (d, alias)
        self._keys = list(self._alias_index.keys())

    def get(self, drug_id: str | None) -> Drug | None:
        return self.drugs.get(drug_id) if drug_id else None

    def exact(self, name: str) -> tuple[Drug, str] | None:
        return self._alias_index.get(norm_key(name))

    def is_known_word(self, word: str, threshold: float = MATCH_THRESHOLD) -> tuple[Drug, str, float] | None:
        k = norm_key(word)
        if len(k) < 3:
            hit = self._alias_index.get(k)
            return (hit[0], hit[1], 100.0) if hit else None
        hit = self._alias_index.get(k)
        if hit:
            return hit[0], hit[1], 100.0
        best = process.extractOne(k, self._keys, scorer=fuzz.ratio)
        if best and best[1] >= threshold and len(k) >= 5:
            d, alias = self._alias_index[best[0]]
            return d, alias, float(best[1])
        return None

    def suggestions(self, name: str, limit: int = 3) -> list[dict]:
        k = norm_key(name)
        if not k:
            return []
        results = process.extract(k, self._keys, scorer=fuzz.WRatio, limit=limit * 4)
        out: list[dict] = []
        seen: set[str] = set()
        for key, score, _ in results:
            d, alias = self._alias_index[key]
            if d.id in seen:
                continue
            seen.add(d.id)
            out.append({"catalog_id": d.id, "name": alias, "generic_name": d.generic_name, "score": round(float(score))})
            if len(out) >= limit:
                break
        return out

    def match(self, name_as_spoken: str) -> DrugMatch:
        name_part, strength = split_name_strength(name_as_spoken)
        hit = self.exact(name_part) or self.exact(name_as_spoken)
        if hit:
            return DrugMatch(hit[0], hit[1], 100.0, True, name_part, strength, [])
        k = norm_key(name_part)
        if len(k) >= 4:
            best = process.extractOne(k, self._keys, scorer=fuzz.ratio)
            if best and best[1] >= MATCH_THRESHOLD:
                d, alias = self._alias_index[best[0]]
                return DrugMatch(d, alias, float(best[1]), False, name_part, strength, self.suggestions(name_part))
        return DrugMatch(None, None, 0.0, False, name_part, strength, self.suggestions(name_part))
