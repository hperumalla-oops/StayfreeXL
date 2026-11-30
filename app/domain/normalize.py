"""Deterministic abbreviation / timing normaliser.

The LLM (or the rule extractor) only finds each medicine's raw words. This module re-derives the
schedule, food timing, duration, PRN and dose quantity from those words so that "BD" always means
morning + night, whatever the model said.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.domain.schema import Medicine, Schedule
from app.domain.text import FRACTIONS, NUM_RE, fmt_qty, to_int, to_number

_FRAC = r"(?:[0-4](?:\.5)?|½|¼|¾|1/2|1/4|3/4)"
EXPLICIT_RE = re.compile(rf"(?<![\d./])({_FRAC})\s*-\s*({_FRAC})\s*-\s*({_FRAC})(?:\s*-\s*({_FRAC}))?(?![\d./])")

QID_RE = re.compile(r"\b(qid|qds|four times|4 times|char baar)\b")
TDS_RE = re.compile(r"\b(tds|tid|t\.d\.s|thrice|three times|3 times|teen baar)\b")
BD_RE = re.compile(r"\b(bd|bid|b\.d|twice|two times|2 times|do baar|do bar)\b")
HS_RE = re.compile(r"\b(hs|h\.s|at bedtime|bedtime)\b")
OD_RE = re.compile(r"\b(od|o\.d|once|once a day|once daily|ek baar|ek bar|daily|every day|roz)\b")
PRN_RE = re.compile(r"\b(sos|prn|when needed|as needed|if needed|when required|as required|if required|zarurat|jarurat|zaroorat)\b")
MAX_RE = re.compile(rf"\b(?:max(?:imum)?\.?|not more than|up ?to|at most)\s*({NUM_RE})\b")

TIME_WORDS = {
    "morning": re.compile(r"\b(morning|breakfast|subah|subha|savere|nashta|nashte)\b"),
    "afternoon": re.compile(r"\b(afternoon|lunch|dopahar|dopehar|noon)\b"),
    "evening": re.compile(r"\b(evening|shaam|sham|evng)\b"),
    "night": re.compile(r"\b(night|dinner|raat|rat ko|bedtime|sleep|sleeping|hs)\b"),
}

FOOD_BEFORE_RE = re.compile(
    r"\b(before (food|meals?|breakfast|lunch|dinner|eating)|empty stomach|khali pet|khane se pehle|khane ke pehle|khaane se pehle|ac)\b"
)
FOOD_AFTER_RE = re.compile(
    r"\b(after (food|meals?|breakfast|lunch|dinner|eating)|khane ke baad|khaane ke baad|khana khane ke baad|khane ke bad|pc)\b"
)
FOOD_WITH_RE = re.compile(r"\b(with (food|meals?|breakfast|lunch|dinner)|khane ke saath|khane ke sath)\b")

_UNIT_DAYS = {"day": 1, "days": 1, "din": 1, "week": 7, "weeks": 7, "hafte": 7, "hafta": 7, "month": 30, "months": 30, "mahine": 30, "mahina": 30}
_UNIT_RE = r"(days?|din|weeks?|hafte|hafta|months?|mahine|mahina)"
DURATION_PREFIXED_RE = re.compile(rf"(?:\bfor\s+|\bx\s*|×\s*)({NUM_RE})\s*{_UNIT_RE}\b")
DURATION_DIGITS_RE = re.compile(rf"\b(\d+)\s*{_UNIT_RE}\b")
DURATION_TAK_RE = re.compile(rf"\b({NUM_RE})\s*{_UNIT_RE}\s*(tak|ke liye)\b")

DOSE_QTY_RE = re.compile(
    r"(?<![\d.])(\d+(?:\.\d+)?|½|¼|¾|1/2|1/4|half|one|two|aadha)\s*(tablets?|tabs?|capsules?|caps?|ml|teaspoons?|tsp|puffs?|drops?|sachets?)\b"
)


@dataclass
class NormalizeResult:
    medicine: Medicine
    found: dict[str, bool] = field(default_factory=dict)


def _strip_name(raw: str, name: str) -> str:
    t = raw.lower()
    n = name.lower().strip()
    if n and n in t:
        t = t.replace(n, " ", 1)
    return " " + re.sub(r"\s+", " ", t) + " "


def _slot_value(tok: str) -> float:
    v = to_number(tok)
    return v if v is not None else 0.0


def time_slots(text: str) -> list[str]:
    return [slot for slot, rx in TIME_WORDS.items() if rx.search(text)]


def parse_schedule(text: str) -> tuple[Schedule | None, float | None, bool]:
    """Return (schedule, dose_quantity_override, assumed_time_of_day)."""
    m = EXPLICIT_RE.search(text)
    if m:
        parts = [g for g in m.groups() if g is not None]
        values = [_slot_value(p) for p in parts]
        if len(values) == 3:
            mo, af, ni = values
            ev = 0.0
        else:
            mo, af, ev, ni = values
        nonzero = [v for v in (mo, af, ev, ni) if v > 0]
        qty = None
        if nonzero and all(v == nonzero[0] for v in nonzero) and nonzero[0] != 1:
            qty = nonzero[0]
        sched = Schedule(morning=int(mo > 0), afternoon=int(af > 0), evening=int(ev > 0), night=int(ni > 0))
        return sched, qty, False

    slots = time_slots(text)
    if QID_RE.search(text):
        return Schedule(morning=1, afternoon=1, evening=1, night=1), None, False
    if TDS_RE.search(text):
        if len(slots) == 3:
            return Schedule(**{s: 1 for s in slots}), None, False
        return Schedule(morning=1, afternoon=1, night=1), None, False
    if BD_RE.search(text):
        if len(slots) == 2:
            return Schedule(**{s: 1 for s in slots}), None, False
        return Schedule(morning=1, night=1), None, False
    if HS_RE.search(text):
        return Schedule(night=1), None, False
    if OD_RE.search(text):
        if len(slots) == 1:
            return Schedule(**{slots[0]: 1}), None, False
        return Schedule(morning=1), None, True
    if slots:
        return Schedule(**{s: 1 for s in slots}), None, False
    return None, None, False


def parse_food(text: str) -> str | None:
    if FOOD_BEFORE_RE.search(text):
        return "before"
    if FOOD_WITH_RE.search(text):
        return "with"
    if FOOD_AFTER_RE.search(text):
        return "after"
    return None


def parse_duration(text: str) -> int | None:
    for rx in (DURATION_PREFIXED_RE, DURATION_TAK_RE, DURATION_DIGITS_RE):
        m = rx.search(text)
        if m:
            n = to_int(m.group(1))
            if n is not None and n > 0:
                return n * _UNIT_DAYS[m.group(2)]
    return None


def parse_dose_quantity(text: str) -> str | None:
    m = DOSE_QTY_RE.search(text)
    if not m:
        return None
    raw, unit = m.group(1), m.group(2)
    v = FRACTIONS.get(raw.lower())
    if v is None:
        v = to_number(raw)
    if v is None:
        return None
    if unit in ("ml", "teaspoon", "teaspoons", "tsp"):
        if unit != "ml":
            return f"{fmt_qty(v * 5)} ml"
        return f"{fmt_qty(v)} ml"
    return fmt_qty(v)


def normalize_medicine(med: Medicine) -> NormalizeResult:
    text = _strip_name(med.raw_text or med.name_as_spoken, med.name_as_spoken)
    m = med.model_copy(deep=True)
    found: dict[str, bool] = {}

    sched, qty, assumed = parse_schedule(text)
    if sched is not None:
        m.schedule = sched
        m.schedule_assumed = assumed
        found["schedule"] = True
    if qty is not None:
        m.dose_quantity = fmt_qty(qty)
        found["dose_quantity"] = True
    explicit_qty = parse_dose_quantity(text)
    if explicit_qty is not None:
        m.dose_quantity = explicit_qty
        found["dose_quantity"] = True

    if PRN_RE.search(text):
        m.as_needed = True
        found["as_needed"] = True
        if sched is None:
            m.schedule = Schedule()
    mx = MAX_RE.search(text)
    if mx:
        m.max_per_day = to_int(mx.group(1))
        found["max_per_day"] = True

    food = parse_food(text)
    if food:
        m.food = food  # type: ignore[assignment]
        found["food"] = True

    days = parse_duration(text)
    if days:
        m.duration_days = days
        found["duration"] = True
    return NormalizeResult(m, found)
