"""Golden tests: dictation -> rule extraction -> normaliser -> catalog -> flags."""
from __future__ import annotations

import datetime as dt

import pytest

from app.domain.rule_extract import extract_prescription_rules
from app.domain.validate import apply_catalog, normalize_prescription, validate
from tests.helpers import catalog, phrases

CAT = catalog()
LIB = phrases()
ADVICE = LIB.advice_keys()
TODAY = dt.date(2026, 11, 30)


def run(text: str):
    rx = extract_prescription_rules(text, CAT, ADVICE)
    rx = normalize_prescription(rx, TODAY)
    rx, flags = apply_catalog(rx, CAT)
    flags += validate(rx, CAT, set(ADVICE))
    return rx, {f.id: f for f in flags}


def grid(m):
    return m.schedule.grid()


# (dictation, expected per-medicine dict, expected flag ids present, flag ids absent)
GOLDEN = [
    ("Amlo 5 OD after breakfast",
     [dict(catalog_id="amlodipine", strength="5 mg", grid=[1, 0, 0, 0], food="after")],
     {"missing_duration:0"}, {"od_time:0", "unmatched_drug:0"}),
    ("Metformin 500 BD after food for 30 days",
     [dict(catalog_id="metformin", strength="500 mg", grid=[1, 0, 0, 1], food="after", duration_days=30)],
     set(), {"missing_duration:0", "missing_schedule:0"}),
    ("Dolo 650 SOS for fever, max 3 a day",
     [dict(catalog_id="paracetamol", as_needed=True, max_per_day=3, grid=[0, 0, 0, 0])],
     set(), {"prn_max:0", "missing_schedule:0", "missing_duration:0"}),
    ("Pan-D 1-0-0 before breakfast for 14 days",
     [dict(catalog_id="pantoprazole_domperidone", grid=[1, 0, 0, 0], food="before", duration_days=14, strength="40 mg")],
     set(), {"unmatched_drug:0"}),
    ("Telma 40 raat ko khane ke baad",
     [dict(catalog_id="telmisartan", grid=[0, 0, 0, 1], food="after", strength="40 mg")],
     {"missing_duration:0"}, set()),
    ("Xyzzolin 20 BD for 5 days",
     [dict(catalog_id=None, grid=[1, 0, 0, 1], duration_days=5)],
     {"unmatched_drug:0"}, set()),
    ("Amlo 50 OD at night for 30 days",
     [dict(catalog_id="amlodipine", grid=[0, 0, 0, 1], strength="50 mg")],
     {"dose_single:0", "dose_daily:0"}, {"od_time:0"}),
    ("Atorva 10 OD for 30 days",
     [dict(catalog_id="atorvastatin", grid=[1, 0, 0, 0], duration_days=30)],
     {"od_time:0"}, set()),
    ("Metformin 500 BD after food for 30 days. Avoid climbing stairs.",
     [dict(catalog_id="metformin")],
     {"advice_unmatched:0"}, set()),
    ("Cetirizine 10 HS for 5 days",
     [dict(catalog_id="cetirizine", grid=[0, 0, 0, 1], duration_days=5)], set(), set()),
    ("Augmentin 625 TDS after food for 5 days",
     [dict(catalog_id="amoxicillin_clavulanate", grid=[1, 1, 0, 1], food="after", duration_days=5)], set(), set()),
    ("Shelcal 500 ½-0-½ after food for 30 days",
     [dict(catalog_id="calcium_vitamin_d3", grid=[1, 0, 0, 1], dose_quantity="½", duration_days=30)], set(), set()),
    ("Glycomet 500 do baar khane ke baad 30 din",
     [dict(catalog_id="metformin", grid=[1, 0, 0, 1], food="after", duration_days=30)], set(), set()),
    ("Metformin 500 subah shaam khane ke baad for 30 days",
     [dict(catalog_id="metformin", grid=[1, 0, 1, 0], food="after", duration_days=30)], set(), set()),
    ("Dolo 650 SOS",
     [dict(catalog_id="paracetamol", as_needed=True)], {"prn_max:0"}, set()),
    ("Dolo 650 2 tablets TDS for 3 days",
     [dict(catalog_id="paracetamol", dose_quantity="2", grid=[1, 1, 0, 1])], {"dose_single:0"}, {"dose_daily:0"}),
    ("Amlo 5 OD morning for 30 days. Amlodipine 5 OD at night for 30 days.",
     [dict(catalog_id="amlodipine", grid=[1, 0, 0, 0]), dict(catalog_id="amlodipine", grid=[0, 0, 0, 1])],
     {"duplicate:1"}, set()),
    ("Brufen 400 QID for 3 days after food",
     [dict(catalog_id="ibuprofen", grid=[1, 1, 1, 1], food="after", duration_days=3)], set(), {"dose_daily:0"}),
    ("Azee 500 once daily in the morning for 3 days",
     [dict(catalog_id="azithromycin", grid=[1, 0, 0, 0], duration_days=3)], set(), {"od_time:0"}),
    ("Ondem 4 1-1-1 before food for 3 days",
     [dict(catalog_id="ondansetron", grid=[1, 1, 0, 1], food="before")], set(), set()),
    ("Pantop D 1-0-0 before breakfast for 7 days",
     [dict(catalog_id="pantoprazole_domperidone", grid=[1, 0, 0, 0])], set(), set()),
    ("Metformen 500 BD for 30 days",
     [dict(catalog_id="metformin")], {"fuzzy_drug:0"}, set()),
]


@pytest.mark.parametrize("text,meds,present,absent", GOLDEN, ids=[g[0][:40] for g in GOLDEN])
def test_golden(text, meds, present, absent):
    rx, flags = run(text)
    assert len(rx.medicines) == len(meds), [m.model_dump() for m in rx.medicines]
    for m, exp in zip(rx.medicines, meds):
        for k, v in exp.items():
            got = grid(m) if k == "grid" else getattr(m, k)
            assert got == v, f"{k}: {got!r} != {v!r} for {m.model_dump()}"
    for f in present:
        assert f in flags, f"expected flag {f}, got {sorted(flags)}"
    for f in absent:
        assert f not in flags, f"unexpected flag {f}: {flags[f].message}"


def test_full_demo_dictation():
    text = ("BP 140 by 90. Diagnosis hypertension with type 2 diabetes. Start Amlo 5 OD after breakfast, "
            "Metformin 500 BD after food for 30 days. Dolo 650 SOS for headache, max 3 a day. "
            "Avoid salt, walk daily. Review after two weeks.")
    rx, flags = run(text)
    assert rx.vitals.bp_systolic == 140 and rx.vitals.bp_diastolic == 90
    assert rx.diagnosis.startswith("hypertension")
    assert [m.catalog_id for m in rx.medicines] == ["amlodipine", "metformin", "paracetamol"]
    assert [a.library_key for a in rx.advice] == ["avoid_salt", "walk_daily"]
    assert rx.follow_up.in_days == 14
    assert rx.follow_up.date == TODAY + dt.timedelta(days=14)
    assert not [f for f in flags.values() if f.severity == "red"]


def test_vitals_and_followup_variants():
    rx, _ = run("BP 130/80, pulse 88, SpO2 98. Weight 72 kg. Follow up after 10 days.")
    assert (rx.vitals.bp_systolic, rx.vitals.pulse, rx.vitals.spo2, rx.vitals.weight) == (130, 88, 98, 72.0)
    assert rx.follow_up.in_days == 10
