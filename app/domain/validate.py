"""Catalog matching + validation flags. Pure functions."""
from __future__ import annotations

import datetime as dt
import re

from app.domain.drugs import DrugCatalog
from app.domain.normalize import normalize_medicine
from app.domain.schema import Flag, Prescription
from app.domain.text import FRACTIONS, to_number


def _qty_value(q: str) -> tuple[float | None, bool]:
    """Return (numeric quantity, is_volume)."""
    s = (q or "1").strip().lower()
    if "ml" in s:
        return to_number(re.sub(r"[^\d.]", "", s) or "0"), True
    if s in FRACTIONS:
        return FRACTIONS[s], False
    return to_number(s), False


def normalize_prescription(rx: Prescription, today: dt.date | None = None) -> Prescription:
    """Run the deterministic normaliser over every medicine and resolve the follow-up date."""
    out = rx.model_copy(deep=True)
    out.medicines = [normalize_medicine(m).medicine for m in out.medicines]
    out = resolve_follow_up(out, today)
    return out


def resolve_follow_up(rx: Prescription, today: dt.date | None) -> Prescription:
    if rx.follow_up and rx.follow_up.date is None and rx.follow_up.in_days and today:
        rx.follow_up.date = today + dt.timedelta(days=rx.follow_up.in_days)
    return rx


def apply_catalog(rx: Prescription, catalog: DrugCatalog, *, keep_existing_ids: bool = True) -> tuple[Prescription, list[Flag]]:
    """Fill catalog_id / strength / form from the catalog. Returns flags for matching problems."""
    out = rx.model_copy(deep=True)
    flags: list[Flag] = []
    for i, med in enumerate(out.medicines):
        field = f"medicines[{i}].name_as_spoken"
        drug = catalog.get(med.catalog_id) if keep_existing_ids and med.catalog_id else None
        match = catalog.match(med.name_as_spoken)
        if drug is None:
            drug = match.drug
            if drug is None:
                med.catalog_id = None
                flags.append(Flag(id=f"unmatched_drug:{i}", severity="amber", field=field,
                                  message=f"'{med.name_as_spoken}' is not in the drug catalog. Check the name.",
                                  suggestions=match.suggestions))
                continue
            if not match.exact:
                flags.append(Flag(id=f"fuzzy_drug:{i}", severity="amber", field=field,
                                  message=f"'{med.name_as_spoken}' matched to {match.alias} ({drug.generic_name}). Confirm.",
                                  suggestions=match.suggestions))
        med.catalog_id = drug.id
        if not med.form and drug.form:
            med.form = drug.form
        if not med.strength:
            value = match.strength_value if match.drug is drug else None
            if value is not None:
                med.strength = f"{value:g} {drug.unit}"
            elif len(drug.strengths) == 1:
                med.strength = f"{drug.strengths[0]:g} {drug.unit}"
    return out, flags


def _strength_value(strength: str | None) -> float | None:
    if not strength:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)", strength)
    return float(m.group(1)) if m else None


def validate(rx: Prescription, catalog: DrugCatalog, advice_keys: set[str]) -> list[Flag]:
    flags: list[Flag] = []
    seen: dict[str, int] = {}
    for i, med in enumerate(rx.medicines):
        base = f"medicines[{i}]"
        drug = catalog.get(med.catalog_id)
        if not med.strength and drug and len(drug.strengths) > 1:
            flags.append(Flag(id=f"missing_strength:{i}", severity="amber", field=f"{base}.strength",
                              message=f"Strength not stated for {med.name_as_spoken}.",
                              suggestions=[{"value": f"{s:g} {drug.unit}"} for s in drug.strengths]))
        if drug and med.strength:
            sv = _strength_value(med.strength)
            if sv is not None and drug.strengths and sv not in drug.strengths:
                flags.append(Flag(id=f"unusual_strength:{i}", severity="amber", field=f"{base}.strength",
                                  message=f"{med.strength} is not a listed strength of {drug.generic_name}.",
                                  suggestions=[{"value": f"{s:g} {drug.unit}"} for s in drug.strengths]))
        if med.schedule.total() == 0 and not med.as_needed:
            flags.append(Flag(id=f"missing_schedule:{i}", severity="amber", field=f"{base}.schedule",
                              message=f"No schedule for {med.name_as_spoken}. When should it be taken?"))
        if med.schedule_assumed:
            flags.append(Flag(id=f"od_time:{i}", severity="amber", field=f"{base}.schedule",
                              message=f"{med.name_as_spoken}: once a day, but time of day not said (morning assumed). Time of day?"))
        if med.as_needed and not med.max_per_day:
            flags.append(Flag(id=f"prn_max:{i}", severity="amber", field=f"{base}.max_per_day",
                              message=f"{med.name_as_spoken} is 'when needed' but has no maximum per day."))
        if not med.duration_days and not med.as_needed:
            flags.append(Flag(id=f"missing_duration:{i}", severity="amber", field=f"{base}.duration_days",
                              message=f"Duration not stated for {med.name_as_spoken}."))
        qty, is_volume = _qty_value(med.dose_quantity)
        if qty is None or qty <= 0:
            flags.append(Flag(id=f"missing_dose:{i}", severity="amber", field=f"{base}.dose_quantity",
                              message=f"Dose quantity unclear for {med.name_as_spoken}."))
        # Dose range check (only for solid doses where the catalog has a range).
        if drug and qty and not is_volume:
            sv = _strength_value(med.strength)
            if sv is not None:
                single = sv * qty
                per_day = med.max_per_day if med.as_needed and med.max_per_day else med.schedule.total()
                daily = single * per_day
                if drug.max_single_dose is not None and single > float(drug.max_single_dose):
                    flags.append(Flag(id=f"dose_single:{i}", severity="red", field=f"{base}.dose_quantity",
                                      message=f"Check dose: {single:g} {drug.unit} per dose of {drug.generic_name} exceeds catalog max {float(drug.max_single_dose):g} {drug.unit}."))
                if drug.max_daily_dose is not None and daily > float(drug.max_daily_dose):
                    flags.append(Flag(id=f"dose_daily:{i}", severity="red", field=f"{base}.schedule",
                                      message=f"Check dose: {daily:g} {drug.unit}/day of {drug.generic_name} exceeds catalog max {float(drug.max_daily_dose):g} {drug.unit}/day."))
        key = med.catalog_id or med.name_as_spoken.strip().lower()
        if key in seen:
            flags.append(Flag(id=f"duplicate:{i}", severity="amber", field=f"{base}.name_as_spoken",
                              message=f"{med.name_as_spoken} appears more than once (also medicine {seen[key] + 1})."))
        else:
            seen[key] = i

    for i, adv in enumerate(rx.advice):
        if adv.library_key and adv.library_key not in advice_keys:
            adv.library_key = None
        if not adv.library_key and adv.patient_copy == "auto":
            flags.append(Flag(id=f"advice_unmatched:{i}", severity="amber", field=f"advice[{i}]",
                              message=f"'{adv.raw_text}' is not in the phrase library: omit it or print it in English."))
    return flags
