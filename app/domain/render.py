"""Deterministic patient-copy renderer.

No machine translation, ever: every patient-language string comes from the static phrase library.
Drug names are printed exactly as spoken (plus a transliteration only if it is verified).
"""
from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import Any

from app.domain.drugs import DrugCatalog, split_name_strength
from app.domain.schema import SLOTS, Prescription
from app.domain.text import norm_key

SUPPORTED_LANGUAGES = {"kn": "Kannada", "te": "Telugu", "hi": "Hindi", "en": "English"}


class PhraseMissingError(Exception):
    def __init__(self, key: str, language: str):
        super().__init__(f"Phrase '{key}' is missing for language '{language}'. Add it to the phrase library; machine translation is never used.")
        self.key = key
        self.language = language


@dataclass
class Phrase:
    key: str
    language: str
    category: str
    slots: str
    english_canonical: str
    text: str
    status: str = "draft"


class PhraseLibrary:
    def __init__(self, phrases: list[Phrase]):
        self._by = {(p.key, p.language): p for p in phrases}
        self._english = {p.key: p.english_canonical for p in phrases}

    def get(self, key: str, language: str) -> Phrase:
        if language == "en":
            if key in self._english:
                # The English canonical text is the source the doctor reads: treat as verified.
                return Phrase(key, "en", "", "", self._english[key], self._english[key], "verified")
            raise PhraseMissingError(key, language)
        p = self._by.get((key, language))
        if p is None:
            raise PhraseMissingError(key, language)
        return p

    def advice_keys(self) -> dict[str, str]:
        """Short advice key -> English canonical text."""
        return {k.split(".", 1)[1]: v for k, v in self._english.items() if k.startswith("advice.")}

    def english(self, key: str) -> str | None:
        return self._english.get(key)

    def counts(self) -> dict[str, dict[str, int]]:
        out: dict[str, dict[str, int]] = {}
        for (key, lang), p in self._by.items():
            c = out.setdefault(lang, {"verified": 0, "draft": 0})
            c[p.status] = c.get(p.status, 0) + 1
        return out


@dataclass
class RenderResult:
    language: str
    medicines: list[dict[str, Any]]
    advice: list[dict[str, Any]]
    follow_up: dict[str, Any] | None
    headings: dict[str, str]
    keys_used: list[str]
    has_draft: bool
    text: str
    draft_keys: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "language": self.language, "medicines": self.medicines, "advice": self.advice,
            "follow_up": self.follow_up, "headings": self.headings, "keys_used": self.keys_used,
            "has_draft": self.has_draft, "draft_keys": self.draft_keys, "text": self.text,
        }


def _fill(template: str, slots: dict[str, str]) -> str:
    def rep(m: re.Match) -> str:
        name = m.group(1)
        if name not in slots:
            raise ValueError(f"Missing slot '{name}' for phrase '{template}'")
        return slots[name]
    return re.sub(r"\{(\w+)\}", rep, template)


class _Renderer:
    def __init__(self, library: PhraseLibrary, language: str):
        self.lib = library
        self.lang = language
        self.used: list[str] = []
        self.draft: list[str] = []

    def phrase(self, key: str, **slots: Any) -> str:
        p = self.lib.get(key, self.lang)
        if key not in self.used:
            self.used.append(key)
        if p.status != "verified" and key not in self.draft:
            self.draft.append(key)
        return _fill(p.text, {k: str(v) for k, v in slots.items()})


def transliteration_for(name_as_spoken: str, catalog_id: str | None, catalog: DrugCatalog | None, language: str) -> str | None:
    if not catalog or not catalog_id or language == "en":
        return None
    drug = catalog.get(catalog_id)
    if not drug or not drug.transliteration_verified:
        return None
    name_part, strength = split_name_strength(name_as_spoken)
    for alias, by_lang in drug.transliterations.items():
        if norm_key(alias) == norm_key(name_part) and by_lang.get(language):
            t = by_lang[language]
            return f"{t} {strength:g}" if strength is not None else t
    return None


def render_patient_copy(rx: Prescription, language: str, library: PhraseLibrary, catalog: DrugCatalog | None = None) -> RenderResult:
    r = _Renderer(library, language)
    lines: list[str] = []
    headings = {
        "medicines": r.phrase("section.medicines"),
        "advice": r.phrase("section.advice"),
        "follow_up": r.phrase("section.followup"),
    }

    meds_out: list[dict[str, Any]] = []
    if rx.medicines:
        lines.append(headings["medicines"])
    for med in rx.medicines:
        parts: list[str] = []
        if med.as_needed:
            parts.append(r.phrase("as_needed.max", n=med.max_per_day) if med.max_per_day else r.phrase("as_needed.plain"))
        timing = [r.phrase(f"timing.{slot}") for slot, v in zip(SLOTS, med.schedule.grid()) if v]
        if timing:
            parts.append(" – ".join(timing))
        parts.append(r.phrase("dose.quantity", n=med.dose_quantity))
        if med.food in ("before", "after", "with"):
            parts.append(r.phrase(f"food.{med.food}"))
        if med.duration_days:
            parts.append(r.phrase("duration.days", n=med.duration_days))
        translit = transliteration_for(med.name_as_spoken, med.catalog_id, catalog, language)
        line = ", ".join(parts)
        meds_out.append({
            "name": med.name_as_spoken,
            "transliteration": translit,
            "strength": med.strength,
            "grid": med.schedule.grid(),
            "dose_quantity": med.dose_quantity,
            "food": med.food,
            "duration_days": med.duration_days,
            "as_needed": med.as_needed,
            "max_per_day": med.max_per_day,
            "text": line,
        })
        lines.append(f"{med.name_as_spoken}{' (' + translit + ')' if translit else ''}: {line}")

    advice_out: list[dict[str, Any]] = []
    for adv in rx.advice:
        if adv.library_key:
            text = r.phrase(f"advice.{adv.library_key}")
            advice_out.append({"key": adv.library_key, "text": text, "english": False})
        elif adv.patient_copy == "english":
            advice_out.append({"key": None, "text": adv.raw_text, "english": True})
    if advice_out:
        lines.append(headings["advice"])
        lines.extend(a["text"] for a in advice_out)

    follow_out = None
    if rx.follow_up and rx.follow_up.date:
        date_s = rx.follow_up.date.strftime("%d-%m-%Y")
        follow_out = {"date": date_s, "text": r.phrase("followup.date", date=date_s)}
        lines.append(headings["follow_up"])
        lines.append(follow_out["text"])

    return RenderResult(
        language=language, medicines=meds_out, advice=advice_out, follow_up=follow_out, headings=headings,
        keys_used=list(r.used), has_draft=bool(r.draft), draft_keys=list(r.draft), text="\n".join(lines),
    )


def canonical_json(rx: Prescription) -> str:
    return json.dumps(rx.model_dump(mode="json"), sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def content_hash(rx: Prescription, patient_text: str) -> str:
    h = hashlib.sha256()
    h.update(canonical_json(rx).encode("utf-8"))
    h.update(b"\n")
    h.update(patient_text.encode("utf-8"))
    return h.hexdigest()
