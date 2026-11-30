from __future__ import annotations

import datetime as dt

import pytest

from app.domain.hallucination import is_hallucination
from app.domain.language import detect_patient_language, map_language, script_language
from app.domain.mode import replay, ReplayUtterance, step
from app.domain.normalize import normalize_medicine
from app.domain.render import PhraseLibrary, PhraseMissingError, content_hash, render_patient_copy
from app.domain.rule_extract import extract_intake_rules
from app.domain.schema import AdviceItem, FollowUp, Medicine, Prescription, Schedule
from app.domain.wake import find_wake_phrases
from tests.helpers import catalog, phrases

LIB = phrases()
CAT = catalog()


@pytest.mark.parametrize("raw,grid", [
    ("OD at night", [0, 0, 0, 1]), ("BD", [1, 0, 0, 1]), ("twice a day", [1, 0, 0, 1]), ("TDS", [1, 1, 0, 1]),
    ("TID", [1, 1, 0, 1]), ("QID", [1, 1, 1, 1]), ("HS", [0, 0, 0, 1]), ("1-0-1", [1, 0, 1 * 0, 1]),
    ("0-0-1", [0, 0, 0, 1]), ("1-1-1-1", [1, 1, 1, 1]), ("three times a day", [1, 1, 0, 1]),
    ("subah", [1, 0, 0, 0]), ("dopahar", [0, 1, 0, 0]),
])
def test_schedule_abbreviations(raw, grid):
    m = normalize_medicine(Medicine(raw_text=f"X {raw}", name_as_spoken="X")).medicine
    assert m.schedule.grid() == grid


def test_od_without_time_is_assumed_and_flagged():
    m = normalize_medicine(Medicine(raw_text="Atorva 10 OD", name_as_spoken="Atorva 10")).medicine
    assert m.schedule.grid() == [1, 0, 0, 0] and m.schedule_assumed


def test_food_and_prn():
    m = normalize_medicine(Medicine(raw_text="Pan 40 khali pet", name_as_spoken="Pan 40")).medicine
    assert m.food == "before"
    m = normalize_medicine(Medicine(raw_text="Dolo 650 when needed max 4", name_as_spoken="Dolo 650")).medicine
    assert m.as_needed and m.max_per_day == 4


def test_wake_phrases():
    assert [w.kind for w in find_wake_phrases("Saathi, prescription.")] == ["start"]
    assert [w.kind for w in find_wake_phrases("ok sathi done")] == ["done"]
    assert [w.kind for w in find_wake_phrases("ಸಾಥಿ prescription")] == ["start"]
    assert find_wake_phrases("the saathi of the patient") == []


def test_step_mid_utterance_split():
    r = step("conversation", "doctor", "Okay take rest. Saathi prescription Amlo 5 OD after breakfast")
    assert r.state == "prescription" and r.dictation_text == "Amlo 5 OD after breakfast"
    r = step("prescription", "doctor", "Review after two weeks. Saathi done")
    assert r.state == "review" and r.dictation_text == "Review after two weeks."
    r = step("conversation", "patient", "Saathi prescription")
    assert r.state == "conversation"
    r = step("intake", "patient", "namaskara")
    assert r.state == "conversation"


def test_replay():
    us = [ReplayUtterance("1", "doctor", "Token 4, Ravi, 30, male"), ReplayUtterance("2", "patient", "hello"),
          ReplayUtterance("3", "unknown", "Saathi prescription"), ReplayUtterance("4", "doctor", "Dolo 650 SOS")]
    state, _ = replay("intake", us)
    assert state == "conversation"
    us[2] = ReplayUtterance("3", "doctor", "Saathi prescription")
    state, res = replay("intake", us)
    assert state == "prescription" and res["4"].dictation_text == "Dolo 650 SOS"


def test_intake_rules():
    f = extract_intake_rules("Token 42, Ramesh Kumar, 50, male.")
    assert (f.token, f.patient_name, f.patient_age, f.patient_sex) == ("42", "Ramesh Kumar", 50, "male")
    f = extract_intake_rules("token number 7 Lakshmi Devi 34 years female")
    assert (f.token, f.patient_name, f.patient_age, f.patient_sex) == ("7", "Lakshmi Devi", 34, "female")


def test_language_detection():
    assert detect_patient_language([("kn", 1000)]) is None
    assert detect_patient_language([("kn", 1000), ("kn", 1200)]) == "kn"
    assert detect_patient_language([("kn", 1000), ("te", 1200)]) is None
    assert detect_patient_language([("te", 4500)]) == "te"
    assert map_language("Kannada") == "kn" and map_language("telugu") == "te"
    assert script_language("ನಮಸ್ಕಾರ") == "kn" and script_language("నమస్కారం") == "te"


def test_hallucination_filter():
    assert is_hallucination("Thank you for watching!")
    assert is_hallucination("hello", no_speech_prob=0.9, avg_logprob=-1.2)
    assert not is_hallucination("Amlo 5 OD after breakfast", no_speech_prob=0.1, avg_logprob=-0.3)


def _rx():
    return Prescription(
        medicines=[Medicine(raw_text="Amlo 5 OD", name_as_spoken="Amlo 5", catalog_id="amlodipine",
                            schedule=Schedule(morning=1), food="after", duration_days=30),
                   Medicine(raw_text="Dolo 650 SOS", name_as_spoken="Dolo 650", catalog_id="paracetamol",
                            as_needed=True, max_per_day=3)],
        advice=[AdviceItem(raw_text="Avoid salt", library_key="avoid_salt"),
                AdviceItem(raw_text="Avoid stairs", patient_copy="english"),
                AdviceItem(raw_text="Something", patient_copy="omit")],
        follow_up=FollowUp(in_days=14, date=dt.date(2026, 12, 14), raw_text="review after two weeks"),
    )


def test_render_kannada():
    r = render_patient_copy(_rx(), "kn", LIB, CAT)
    assert r.medicines[0]["name"] == "Amlo 5"
    assert r.medicines[0]["transliteration"] is None  # not verified
    assert "ಬೆಳಿಗ್ಗೆ" in r.medicines[0]["text"] and "ಊಟದ ನಂತರ" in r.medicines[0]["text"] and "30" in r.medicines[0]["text"]
    assert "3" in r.medicines[1]["text"]
    assert [a["text"] for a in r.advice] == ["ಉಪ್ಪು ಕಡಿಮೆ ತಿನ್ನಿ", "Avoid stairs"]
    assert r.follow_up["date"] == "14-12-2026"
    assert r.has_draft and "advice.avoid_salt" in r.keys_used


def test_render_telugu_and_english():
    r = render_patient_copy(_rx(), "te", LIB, CAT)
    assert "ఉదయం" in r.medicines[0]["text"]
    e = render_patient_copy(_rx(), "en", LIB, CAT)
    assert not e.has_draft and "Morning" in e.medicines[0]["text"]


def test_render_missing_phrase_raises():
    lib = PhraseLibrary([p for p in LIB._by.values() if p.key != "food.after"])  # noqa: SLF001
    with pytest.raises(PhraseMissingError):
        render_patient_copy(_rx(), "kn", lib, CAT)
    with pytest.raises(PhraseMissingError):
        render_patient_copy(_rx(), "hi", LIB, CAT)


def test_verified_transliteration_printed():
    cat = catalog()
    cat.drugs["amlodipine"].transliteration_verified = True
    r = render_patient_copy(_rx(), "kn", LIB, cat)
    assert r.medicines[0]["transliteration"] == "ಆಮ್ಲೋ 5"


def test_content_hash_stable():
    rx = _rx()
    r = render_patient_copy(rx, "kn", LIB, CAT)
    assert content_hash(rx, r.text) == content_hash(Prescription.model_validate(rx.model_dump()), r.text)
    rx2 = _rx()
    rx2.medicines[0].duration_days = 10
    assert content_hash(rx, r.text) != content_hash(rx2, r.text)
