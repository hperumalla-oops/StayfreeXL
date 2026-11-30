"""End-to-end API tests with fake providers (no keys)."""
from __future__ import annotations

import io
import json
import math
import struct
import wave

import pytest

from app.config import ROOT_DIR

pytestmark = pytest.mark.asyncio(loop_scope="session")


def wav_bytes(seconds=1.0, freq=220.0, rate=16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<h", int(8000 * math.sin(2 * math.pi * freq * i / rate)))
                               for i in range(int(seconds * rate))))
    return buf.getvalue()


async def new_consult(client, auth, consent=True):
    r = await client.post("/consultations", json={"recording_consent": consent}, headers=auth)
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def turn(client, auth, cid, speaker, text, language=None):
    r = await client.post(f"/consultations/{cid}/text-turn", json={"speaker": speaker, "text": text, "language": language},
                          headers=auth)
    assert r.status_code == 200, r.text
    return r.json()


async def run_demo(client, auth, cid):
    script = json.loads((ROOT_DIR / "data" / "demo_consult.json").read_text(encoding="utf-8"))
    last = None
    for t in script["turns"]:
        last = await turn(client, auth, cid, t["speaker"], t["text"], t["language"])
    return last


async def test_public_endpoints(client):
    assert (await client.get("/healthz")).json() == {"ok": True}
    assert (await client.get("/readyz")).status_code == 200
    r = await client.get("/")
    assert r.status_code == 200 and "Stayfree XL" in r.text
    s = (await client.get("/status")).json()
    assert s["demo_mode"] is True and s["auth_mode"] == "demo"
    assert s["phrase_library"]["kn"]["draft"] > 30
    assert any("demo mode" in m for m in s["messages"])


async def test_auth_required(client):
    assert (await client.get("/me")).status_code == 401
    assert (await client.get("/me", headers={"Authorization": "Bearer nope"})).status_code == 401
    assert (await client.get("/consultations")).status_code == 401


async def test_me(client, auth):
    r = await client.get("/me", headers=auth)
    assert r.json()["is_admin"] is True
    r = await client.put("/me", json={"name": "Dr. Asha Rao", "registration_number": "KMC-1234"}, headers=auth)
    assert r.json()["name"] == "Dr. Asha Rao"


async def test_full_demo_flow(client, auth):
    cid = await new_consult(client, auth)
    last = await run_demo(client, auth, cid)
    types = [e["type"] for e in last["events"]]
    assert "prescription_ready" in types, last
    view = (await client.get(f"/consultations/{cid}", headers=auth)).json()
    c = view["consultation"]
    assert c["state"] == "review"
    assert (c["token"], c["patient_name"], c["patient_age"], c["patient_sex"]) == ("42", "Ramesh Kumar", 50, "male")
    assert c["language_detected"] == "kn" and c["patient_language"] == "kn"
    assert len(view["utterances"]) == 13
    modes = [u["mode"] for u in view["utterances"]]
    assert modes[0] == "intake" and modes[1] == "intake" and modes[3] == "conversation"

    rx = view["prescription"]
    names = [m["name_as_spoken"] for m in rx["structured"]["medicines"]]
    assert names == ["Amlo 5", "Metformin 500", "Dolo 650"]
    assert rx["patient_language"] == "kn" and rx["has_draft_phrases"]
    flag_ids = {f["id"] for f in rx["flags"]}
    assert "language_unconfirmed" in flag_ids and "draft_phrases" in flag_ids
    assert not [f for f in rx["flags"] if f["severity"] == "red"]

    # Patient confirms language, doctor edits (adds duration to Amlo) -> new version
    r = await client.patch(f"/consultations/{cid}", json={"language_confirmed": True}, headers=auth)
    assert r.json()["consultation"]["language_confirmed"]
    structured = rx["structured"]
    structured["medicines"][0]["duration_days"] = 30
    r = await client.patch(f"/consultations/{cid}/prescription", json={"prescription": structured}, headers=auth)
    assert r.status_code == 200, r.text
    rx2 = r.json()
    assert rx2["version"] == 2
    ids2 = {f["id"] for f in rx2["flags"]}
    assert "missing_duration:0" not in ids2 and "language_unconfirmed" not in ids2

    # Approve: missing ack -> 409, then OK
    r = await client.post(f"/consultations/{cid}/prescription/approve", json={"acknowledged_amber_flags": []}, headers=auth)
    assert r.status_code == 409 and r.json()["missing_acknowledgements"]
    ambers = [f["id"] for f in rx2["flags"] if f["severity"] == "amber"]
    r = await client.post(f"/consultations/{cid}/prescription/approve", json={"acknowledged_amber_flags": ambers}, headers=auth)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "approved" and r.json()["consultation"]["state"] == "approved"

    # Double approve -> 409
    r = await client.post(f"/consultations/{cid}/prescription/approve", json={"acknowledged_amber_flags": ambers}, headers=auth)
    assert r.status_code == 409

    # Patient audio unavailable in demo mode
    r = await client.get(f"/consultations/{cid}/patient-audio", headers=auth)
    assert r.json() == {"available": False, "reason": "OPENAI_API_KEY not set"}

    # Print
    token = auth["Authorization"].split()[1]
    r = await client.get(f"/consultations/{cid}/print?token={token}")
    assert r.status_code == 200
    html = r.text
    assert "Amlo 5" in html and "ಬೆಳಿಗ್ಗೆ" in html and "DRAFT" in html and "Digitally approved by" in html
    assert "1-0-0-0" in html
    view = (await client.get(f"/consultations/{cid}", headers=auth)).json()
    assert view["consultation"]["state"] == "printed"

    # Edit after approval -> new version, back to review
    structured = r_struct = (await client.get(f"/consultations/{cid}/prescription", headers=auth)).json()["structured"]
    r_struct["advice"].append({"raw_text": "Avoid climbing stairs", "library_key": None, "patient_copy": "auto"})
    r = await client.patch(f"/consultations/{cid}/prescription", json={"prescription": structured}, headers=auth)
    assert r.json()["version"] == 3 and r.json()["consultation"]["state"] == "review"
    assert any(f["id"].startswith("advice_unmatched") for f in r.json()["flags"])

    m = (await client.get("/metrics/summary", headers=auth)).json()
    assert m["approved"] >= 1


async def test_red_flag_blocks_approval(client, auth):
    cid = await new_consult(client, auth)
    await turn(client, auth, cid, "doctor", "Saathi prescription")
    await turn(client, auth, cid, "doctor", "Amlo 50 OD at night for 30 days")
    r = await client.post(f"/consultations/{cid}/end-dictation", headers=auth)
    assert r.status_code == 200
    rx = r.json()["prescription"]
    assert any(f["severity"] == "red" for f in rx["flags"])
    ambers = [f["id"] for f in rx["flags"] if f["severity"] == "amber"]
    r = await client.post(f"/consultations/{cid}/prescription/approve", json={"acknowledged_amber_flags": ambers}, headers=auth)
    assert r.status_code == 409 and r.json()["red_flags"]
    # Printing before approval is refused, preview allowed
    assert (await client.get(f"/consultations/{cid}/print", headers=auth)).status_code == 409
    assert (await client.get(f"/consultations/{cid}/print?preview=1", headers=auth)).status_code == 200


async def test_state_conflicts(client, auth):
    cid = await new_consult(client, auth)
    r = await client.post(f"/consultations/{cid}/end-dictation", headers=auth)
    assert r.status_code == 409
    r = await client.post(f"/consultations/{cid}/prescription/approve", json={}, headers=auth)
    assert r.status_code == 409
    r = await client.patch(f"/consultations/{cid}/prescription", json={"prescription": {"medicines": []}}, headers=auth)
    assert r.status_code == 409
    r = await client.patch(f"/consultations/{cid}", json={"state": "cancelled"}, headers=auth)
    assert r.json()["consultation"]["state"] == "cancelled"
    r = await client.post(f"/consultations/{cid}/text-turn", json={"speaker": "doctor", "text": "hi"}, headers=auth)
    assert r.status_code == 409
    assert (await client.get("/consultations/00000000-0000-0000-0000-000000000000", headers=auth)).status_code == 404
    assert (await client.get("/consultations/not-a-uuid", headers=auth)).status_code == 404


async def test_speaker_correction_triggers_wake(client, auth):
    cid = await new_consult(client, auth)
    await turn(client, auth, cid, "patient", "ನಮಸ್ಕಾರ")
    r = await turn(client, auth, cid, "unknown", "Saathi prescription")
    assert r["consultation"]["state"] == "conversation"
    uid = r["utterance"]["id"]
    await turn(client, auth, cid, "doctor", "Dolo 650 SOS max 3 a day")
    r = await client.post(f"/consultations/{cid}/utterances/{uid}/speaker", json={"speaker": "doctor"}, headers=auth)
    assert r.json()["consultation"]["state"] == "prescription"
    r = await turn(client, auth, cid, "doctor", "Saathi done")
    assert r["consultation"]["state"] == "review"
    rx = (await client.get(f"/consultations/{cid}/prescription", headers=auth)).json()
    assert rx["structured"]["medicines"][0]["name_as_spoken"] == "Dolo 650"


async def test_audio_upload_ordering_and_idempotency(client, auth):
    cid = await new_consult(client, auth, consent=False)
    files = {"audio": ("a.wav", wav_bytes(), "audio/wav")}
    r = await client.post(f"/consultations/{cid}/utterances", data={"seq": "1", "start_ms": "0"}, files=files, headers=auth)
    assert r.status_code == 409  # no consent
    await client.patch(f"/consultations/{cid}", json={"recording_consent": True}, headers=auth)
    r = await client.post(f"/consultations/{cid}/utterances", data={"seq": "2", "start_ms": "0"}, files=files, headers=auth)
    assert r.status_code == 409 and r.json()["expected_seq"] == 1
    r1 = await client.post(f"/consultations/{cid}/utterances", data={"seq": "1", "start_ms": "0", "end_ms": "1000"},
                           files=files, headers=auth)
    assert r1.status_code == 200, r1.text
    u = r1.json()["utterance"]
    assert u["transcript"] == "[transcription needs OPENAI_API_KEY]" and u["stt_status"] == "skipped"
    assert u["speaker"] == "unknown"
    r1b = await client.post(f"/consultations/{cid}/utterances", data={"seq": "1", "start_ms": "0"}, files=files, headers=auth)
    assert r1b.json()["utterance"]["id"] == u["id"]
    r = await client.post(f"/consultations/{cid}/utterances", data={"seq": "2"},
                          files={"audio": ("a.wav", b"not a wav", "audio/wav")}, headers=auth)
    assert r.status_code == 422


async def test_internal_endpoints(client):
    assert (await client.post("/internal/jobs/run")).status_code == 401
    r = await client.post("/internal/jobs/run", headers={"Authorization": "Bearer test-cron"})
    assert r.status_code == 200 and "claimed" in r.json()
    r = await client.get("/internal/cron/retention", headers={"Authorization": "Bearer test-cron"})
    assert r.status_code == 200 and "deleted_segments" in r.json()


async def test_admin_phrase_verify_and_import(client, auth):
    r = await client.post("/admin/phrases/advice.avoid_salt/kn/verify", headers=auth)
    assert r.json()["status"] == "verified"
    csv_text = "key,language,category,slots,english_canonical,text,status\nadvice.avoid_salt,kn,advice,,Eat less salt,CHANGED,draft\n"
    r = await client.post("/admin/phrases/import", content=csv_text, headers={**auth, "Content-Type": "text/csv"})
    assert r.status_code == 200, r.text
    adv = (await client.get("/phrases/advice?language=kn", headers=auth)).json()["advice"]
    salt = next(a for a in adv if a["key"] == "avoid_salt")
    assert salt["status"] == "verified" and salt["text"] != "CHANGED"
    r = await client.post("/admin/drugs/import", content="id,generic_name,brand_names\ntestdrug,Testamol,Testo\n",
                          headers={**auth, "Content-Type": "text/csv"})
    assert r.json()["rows"] == 1
    assert (await client.get("/drugs?q=Testo", headers=auth)).json()["results"][0]["catalog_id"] == "testdrug"


async def test_voice_profile_without_model(client, auth):
    r = await client.get("/voice-profile", headers=auth)
    assert r.json()["enrolled"] is False
    r = await client.post("/voice-profile", files=[("clips", ("a.wav", wav_bytes(), "audio/wav"))], headers=auth)
    assert r.status_code == 503  # fake mode: no speaker model


async def test_idempotent_create(client, auth):
    h = {**auth, "Idempotency-Key": "abc-123"}
    a = (await client.post("/consultations", json={}, headers=h)).json()["id"]
    b = (await client.post("/consultations", json={}, headers=h)).json()["id"]
    assert a == b
