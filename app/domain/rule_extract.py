"""Rule-based extraction of a Prescription and intake fields from dictation text.

Used by the fake LLM provider (demo mode, tests) and as a deterministic safety net. Real LLM
output goes through the same normaliser/validator afterwards.
"""
from __future__ import annotations

import re

from app.domain.advice import match_advice
from app.domain.drugs import DrugCatalog
from app.domain.normalize import (
    BD_RE, EXPLICIT_RE, FOOD_AFTER_RE, FOOD_BEFORE_RE, HS_RE, MAX_RE, OD_RE, PRN_RE, QID_RE, TDS_RE,
    TIME_WORDS, parse_duration,
)
from app.domain.schema import AdviceItem, FollowUp, IntakeFields, Medicine, Prescription, Vitals
from app.domain.text import NUM_RE, to_int

FILLER = {"start", "tab", "tablet", "tabs", "cap", "capsule", "caps", "syp", "syrup", "give", "continue",
          "add", "inj", "injection", "then", "also", "and", "plus", "rx", "t", "c", "take"}
NOT_DRUG = {"bp", "pulse", "temp", "temperature", "spo2", "sat", "weight", "review", "follow", "come", "avoid",
            "walk", "drink", "eat", "diagnosis", "dx", "type", "for", "after", "before", "max", "day", "days",
            "week", "weeks", "sugar", "rbs", "fbs", "ppbs", "hba1c", "age", "token", "saathi", "sathi", "patient",
            "no", "do", "less", "reduce", "stop", "check", "get", "bring", "drink", "rest", "sleep", "take",
            "pr", "rr", "hr", "impression", "advice", "complaints", "c/o", "k/c/o", "known", "case", "history",
            "years", "year", "old", "male", "female", "the", "a", "an", "is", "has", "with", "in", "on", "at",
            "of", "to", "x", "if", "only", "when", "every", "once", "twice", "tablets", "capsules", "ml", "mg",
            "drops", "puffs", "sachet", "sachets", "times", "time", "daily", "teaspoon", "teaspoons", "tsp", "half",
            "morning", "night", "evening", "afternoon", "food", "breakfast", "lunch", "dinner", "raat", "subah",
            "shaam", "khane", "baad", "pehle", "bp", "od", "bd", "tds", "tid", "qid", "hs", "sos", "prn"}

VITALS_RE = {
    "bp": re.compile(r"\bbp\s*(?:is|of|:)?\s*(\d{2,3})\s*(?:/|by|over|upon)\s*(\d{2,3})", re.I),
    "pulse": re.compile(r"\b(?:pulse|pr|heart rate|hr)\s*(?:is|:)?\s*(\d{2,3})", re.I),
    "temp": re.compile(r"\b(?:temp|temperature)\s*(?:is|:)?\s*(\d{2,3}(?:\.\d)?)", re.I),
    "spo2": re.compile(r"\b(?:spo2|sp o2|saturation|sats?)\s*(?:is|:)?\s*(\d{2,3})", re.I),
    "weight": re.compile(r"\b(?:weight|wt)\s*(?:is|:)?\s*(\d{1,3}(?:\.\d)?)\s*(?:kg|kgs|kilo)?", re.I),
}
DIAGNOSIS_RE = re.compile(r"\b(?:diagnosis|dx|impression|provisional diagnosis)\s*(?:is|:|-)?\s*(.+)", re.I)
FOLLOWUP_RE = re.compile(
    rf"\b(?:review|follow[- ]?up|come back|revisit|next visit|dobara aana|phir aana)\b[^0-9a-z]*(?:after|in|on|within)?\s*({NUM_RE})\s*(days?|din|weeks?|hafte|hafta|months?|mahine|mahina)",
    re.I,
)
FOLLOWUP_DATE_RE = re.compile(r"\b(?:review|follow[- ]?up|come back)\b.*?(\d{1,2})[-/.](\d{1,2})[-/.](\d{2,4})", re.I)
FOLLOWUP_ANY_RE = re.compile(r"\b(review|follow[- ]?up|come back|revisit)\b", re.I)

CONTINUATION_RE = re.compile(r"^\s*(max|maximum|for|after|before|x|only|up ?to|not more|khane|both)\b", re.I)
ADVICE_START_RE = re.compile(r"^\s*(avoid|walk|drink|eat|stop|reduce|check|no|less|do not|don't|dont|sleep|wash|bring|get|come|complete|take rest|rest)\b", re.I)
SENTENCE_SPLIT_RE =re.compile(r"\.(?!\d)|(?<!\d)\.|[;\n!?]")
TOKEN_RE = re.compile(r"[A-Za-z][A-Za-z0-9\-/+]*|\d+(?:\.\d+)?")


def _has_dosing(text: str) -> bool:
    t = " " + text.lower() + " "
    return bool(
        EXPLICIT_RE.search(t) or QID_RE.search(t) or TDS_RE.search(t) or BD_RE.search(t) or HS_RE.search(t)
        or OD_RE.search(t) or PRN_RE.search(t) or MAX_RE.search(t) or FOOD_AFTER_RE.search(t)
        or FOOD_BEFORE_RE.search(t) or parse_duration(t) or any(rx.search(t) for rx in TIME_WORDS.values())
    )


def _frequency_like(tok: str) -> bool:
    t = " " + tok.lower() + " "
    return bool(EXPLICIT_RE.search(t) or QID_RE.search(t) or TDS_RE.search(t) or BD_RE.search(t)
                or HS_RE.search(t) or re.search(r"\b(od|sos|prn)\b", t))


def find_drug_mentions(clause: str, catalog: DrugCatalog) -> list[tuple[int, int, str]]:
    """Return [(start, end, name_as_spoken)] for each medicine mention in the clause."""
    tokens = [(m.start(), m.end(), m.group()) for m in TOKEN_RE.finditer(clause)]
    found: list[tuple[int, int, str]] = []
    i = 0
    while i < len(tokens):
        s, e, tok = tokens[i]
        low = tok.lower()
        if low in FILLER or low in NOT_DRUG or tok[0].isdigit():
            i += 1
            continue
        name_end_idx = None
        # Try two-word names first ("Met XL", "Montair LC"), then one word.
        for width in (2, 1):
            if i + width > len(tokens):
                continue
            cand = clause[tokens[i][0]: tokens[i + width - 1][1]]
            if width == 2 and tokens[i + 1][2][0].isdigit():
                continue
            if catalog.is_known_word(cand):
                name_end_idx = i + width - 1
                break
        if name_end_idx is None:
            # Unknown drug: a capitalised-or-not word followed by a strength number or a frequency.
            nxt = tokens[i + 1][2] if i + 1 < len(tokens) else ""
            nxt2 = tokens[i + 2][2] if i + 2 < len(tokens) else ""
            after_num = clause[tokens[i + 1][1]:] if i + 1 < len(tokens) else ""
            strength_then_dosing = nxt[:1].isdigit() and (nxt2.lower() in {"mg", "mcg"} or _frequency_like(after_num))
            if len(tok) >= 3 and (strength_then_dosing or _frequency_like(nxt)):
                name_end_idx = i
            else:
                i += 1
                continue
        end = tokens[name_end_idx][1]
        j = name_end_idx + 1
        # Attach the strength number ("Amlo 5", "Dolo 650 mg") unless it is a dosing pattern like 1-0-1.
        if j < len(tokens) and tokens[j][2][0].isdigit():
            after = clause[tokens[j][0]: tokens[j][0] + 8]
            if not re.match(r"\d+(?:\.\d+)?\s*-\s*\d", after) and not re.match(r"\d+\s*(tab|cap|ml|day|din|week|time)", clause[tokens[j][0]:].lower()):
                end = tokens[j][1]
                j += 1
                if j < len(tokens) and tokens[j][2].lower() in {"mg", "mcg", "g"}:
                    end = tokens[j][1]
                    j += 1
        found.append((s, end, clause[s:end]))
        i = j
    return found


def _strip_fillers(text: str) -> str:
    words = text.strip().split()
    while words and words[0].lower().strip(",") in FILLER:
        words.pop(0)
    return " ".join(words)


def extract_prescription_rules(text: str, catalog: DrugCatalog, advice_keys: dict[str, str]) -> Prescription:
    rx = Prescription()
    vitals = Vitals()
    current: Medicine | None = None

    for sentence in SENTENCE_SPLIT_RE.split(text):
        sentence = sentence.strip()
        if not sentence:
            continue

        # Vitals can share a sentence with other content: pull them out first.
        m = VITALS_RE["bp"].search(sentence)
        if m:
            vitals.bp_systolic, vitals.bp_diastolic = int(m.group(1)), int(m.group(2))
            sentence = (sentence[: m.start()] + sentence[m.end():]).strip(" ,")
        for k in ("pulse", "temp", "spo2", "weight"):
            m = VITALS_RE[k].search(sentence)
            if m:
                val = float(m.group(1))
                setattr(vitals, k, int(val) if k in ("pulse", "spo2") else val)
                sentence = (sentence[: m.start()] + sentence[m.end():]).strip(" ,")
        if not sentence:
            continue

        m = DIAGNOSIS_RE.search(sentence)
        if m:
            rx.diagnosis = m.group(1).strip(" ,")
            current = None
            continue

        if FOLLOWUP_ANY_RE.search(sentence) and not find_drug_mentions(sentence, catalog):
            fu = FollowUp(raw_text=sentence)
            m = FOLLOWUP_RE.search(sentence)
            if m:
                n = to_int(m.group(1)) or 0
                unit = m.group(2).lower()
                mult = 7 if unit.startswith(("week", "haft")) else 30 if unit.startswith(("month", "mahin")) else 1
                fu.in_days = n * mult
            else:
                d = FOLLOWUP_DATE_RE.search(sentence)
                if d:
                    import datetime as dt
                    y = int(d.group(3))
                    y = y + 2000 if y < 100 else y
                    try:
                        fu.date = dt.date(y, int(d.group(2)), int(d.group(1)))
                    except ValueError:
                        pass
            rx.follow_up = fu
            current = None
            continue

        if not CONTINUATION_RE.match(sentence):
            current = None
        for clause in [c.strip() for c in sentence.split(",")]:
            if not clause:
                continue
            if ADVICE_START_RE.match(clause):
                current = None
            mentions = find_drug_mentions(clause, catalog)
            if mentions:
                for idx, (s, e, name) in enumerate(mentions):
                    seg_end = mentions[idx + 1][0] if idx + 1 < len(mentions) else len(clause)
                    raw = _strip_fillers(clause[s:seg_end].strip(" ,"))
                    raw = re.sub(r"\s+and\s*$", "", raw)
                    current = Medicine(raw_text=raw, name_as_spoken=name.strip())
                    rx.medicines.append(current)
            elif current is not None and _has_dosing(clause):
                current.raw_text = f"{current.raw_text}, {clause}"
            else:
                current = None
                cleaned = _strip_fillers(clause)
                if len(cleaned) < 2:
                    continue
                rx.advice.append(AdviceItem(raw_text=cleaned, library_key=match_advice(cleaned, advice_keys)))

    rx.vitals = vitals
    return rx


# ---------------------------------------------------------------- intake
INTAKE_TOKEN_RE = re.compile(r"\btoken\s*(?:number|no\.?|num|#)?\s*[:\-]?\s*(\d{1,6})", re.I)
INTAKE_AGE_RE = re.compile(r"(?<![\d.])(\d{1,3})\s*(?:years?|yrs?|y/?o|saal|varsha|ವರ್ಷ|సంవత్సరాలు)?(?:\s*old)?\b", re.I)
INTAKE_SEX_RE = re.compile(r"\b(male|female|man|woman|boy|girl|purush|mahila|other|m|f)\b", re.I)
SEX_MAP = {"male": "male", "man": "male", "boy": "male", "purush": "male", "m": "male",
           "female": "female", "woman": "female", "girl": "female", "mahila": "female", "f": "female", "other": "other"}


def extract_intake_rules(text: str) -> IntakeFields:
    out = IntakeFields()
    rest = text
    m = INTAKE_TOKEN_RE.search(rest)
    if m:
        out.token = m.group(1)
        rest = rest[: m.start()] + " " + rest[m.end():]
    sex = INTAKE_SEX_RE.search(rest)
    age = None
    for am in INTAKE_AGE_RE.finditer(rest):
        v = int(am.group(1))
        if 0 < v < 120:
            age = am
            break
    name_end = min([x.start() for x in (age, sex) if x is not None], default=None)
    if age:
        out.patient_age = int(age.group(1))
    if sex:
        out.patient_sex = SEX_MAP[sex.group(1).lower()]  # type: ignore[assignment]
    if name_end is not None:
        name = rest[:name_end]
        name = re.sub(r"\b(patient|name|is|mr|mrs|ms|shri|smt)\b\.?", " ", name, flags=re.I)
        name = re.sub(r"[^A-Za-zऀ-ॿఀ-೿\s.]", " ", name)
        name = re.sub(r"\s+", " ", name).strip(" .")
        if 1 < len(name) <= 60:
            out.patient_name = name.title() if name.isascii() else name
    return out
