"""Consultation flow: turns (audio or typed), speaker labels, STT, mode logic, intake, language."""
from __future__ import annotations

import asyncio
import datetime as dt
import uuid

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.db.models import AuditLog, Consultation, PrescriptionRow, Utterance, VoiceProfile
from app.domain.hallucination import is_hallucination
from app.domain.language import detect_patient_language, script_language
from app.domain.mode import LIVE_STATES, ReplayUtterance, replay, step
from app.logging import log
from app.providers.base import ProviderError
from app.providers.fakes import DEMO_TRANSCRIPT
from app.providers.speaker import wav_duration_ms
from app.services import prescriptions as rxsvc
from app.services.context import Ctx
from app.services.errors import ServiceError, conflict, not_found
from app.services.jobs import enqueue

INTAKE_FIELDS = ("token", "patient_name", "patient_age", "patient_sex")
WAKE_PROMPT = "Saathi, prescription. Saathi, done. OD, BD, TDS, SOS, after food, before food."


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


# ------------------------------------------------------------------ serialisers
def ser_consultation(c: Consultation) -> dict:
    return {
        "id": str(c.id), "state": c.state, "token": c.token, "patient_name": c.patient_name,
        "patient_age": c.patient_age, "patient_sex": c.patient_sex, "patient_language": c.patient_language,
        "language_detected": c.language_detected, "language_confirmed": c.language_confirmed,
        "recording_consent": c.recording_consent, "next_audio_seq": c.next_audio_seq,
        "dictation_started_at": c.dictation_started_at.isoformat() if c.dictation_started_at else None,
        "approved_at": c.approved_at.isoformat() if c.approved_at else None,
        "created_at": c.created_at.isoformat() if c.created_at else None,
    }


def ser_utterance(u: Utterance) -> dict:
    return {
        "id": str(u.id), "seq": u.seq, "ordinal": u.ordinal, "source": u.source, "speaker": u.speaker,
        "speaker_score": u.speaker_score, "speaker_corrected": u.speaker_corrected, "start_ms": u.start_ms,
        "end_ms": u.end_ms, "transcript": u.transcript, "language": u.language, "stt_provider": u.stt_provider,
        "stt_model": u.stt_model, "stt_status": u.stt_status, "stt_confidence": u.stt_confidence,
        "stt_error": u.stt_error, "mode": u.mode, "dictation_text": u.dictation_text,
        "has_audio": bool(u.audio_path),
    }


def ser_prescription(p: PrescriptionRow | None) -> dict | None:
    if p is None:
        return None
    return {
        "id": str(p.id), "version": p.version, "status": p.status, "structured": p.structured, "flags": p.flags,
        "patient_language": p.patient_language, "patient_render": p.patient_render, "patient_text": p.patient_text,
        "phrase_keys_used": p.phrase_keys_used, "has_draft_phrases": p.has_draft_phrases,
        "content_hash": p.content_hash, "acknowledged_flags": p.acknowledged_flags,
        "extraction_provider": p.extraction_provider, "dictation_text": p.dictation_text,
        "approved_at": p.approved_at.isoformat() if p.approved_at else None,
        "tts_status": p.tts_status, "has_audio": bool(p.patient_audio_path),
    }


# ------------------------------------------------------------------ loading
async def get_consultation(ctx: Ctx, cid: str | uuid.UUID, *, lock: bool = False) -> Consultation:
    try:
        cid = uuid.UUID(str(cid))
    except ValueError as e:
        raise not_found("Consultation not found") from e
    q = select(Consultation).where(Consultation.id == cid, Consultation.doctor_id == ctx.doctor_id)
    if lock:
        q = q.with_for_update()
    c = (await ctx.session.execute(q.execution_options(populate_existing=True))).scalar_one_or_none()
    if c is None:
        raise not_found("Consultation not found")
    return c


async def get_utterance(ctx: Ctx, c: Consultation, uid: str) -> Utterance:
    try:
        u_id = uuid.UUID(str(uid))
    except ValueError as e:
        raise not_found("Utterance not found") from e
    u = (await ctx.session.execute(
        select(Utterance).where(Utterance.id == u_id, Utterance.consultation_id == c.id)
    )).scalar_one_or_none()
    if u is None:
        raise not_found("Utterance not found")
    return u


async def utterances(ctx: Ctx, c: Consultation) -> list[Utterance]:
    return list((await ctx.session.execute(
        select(Utterance).where(Utterance.consultation_id == c.id).order_by(Utterance.ordinal)
    )).scalars().all())


async def full_view(ctx: Ctx, c: Consultation) -> dict:
    return {
        "consultation": ser_consultation(c),
        "utterances": [ser_utterance(u) for u in await utterances(ctx, c)],
        "prescription": ser_prescription(await rxsvc.latest(ctx, c.id)),
    }


# ------------------------------------------------------------------ create / patch
async def create(ctx: Ctx, idempotency_key: str | None, recording_consent: bool = False) -> Consultation:
    if idempotency_key:
        existing = (await ctx.session.execute(select(Consultation).where(
            Consultation.doctor_id == ctx.doctor_id, Consultation.idempotency_key == idempotency_key))).scalar_one_or_none()
        if existing:
            return existing
    c = Consultation(doctor_id=ctx.doctor_id, state="created", idempotency_key=idempotency_key,
                     recording_consent=recording_consent)
    ctx.session.add(c)
    await ctx.session.flush()
    await ctx.session.refresh(c)
    return c


async def patch(ctx: Ctx, c: Consultation, fields: dict) -> list[dict]:
    events: list[dict] = []
    for k in ("token", "patient_name", "patient_age", "patient_sex", "recording_consent"):
        if k in fields:
            setattr(c, k, fields[k])
    if "patient_language" in fields and fields["patient_language"]:
        if fields["patient_language"] not in ("kn", "te", "hi", "en"):
            raise ServiceError(422, "patient_language must be one of kn, te, hi, en")
        c.patient_language = fields["patient_language"]
    if "language_confirmed" in fields:
        c.language_confirmed = bool(fields["language_confirmed"])
        if c.language_confirmed and not c.patient_language:
            c.patient_language = c.language_detected
        ctx.session.add(AuditLog(doctor_id=ctx.doctor_id, consultation_id=c.id, action="language_confirmed",
                                 details={"language": c.patient_language, "confirmed": c.language_confirmed}))
    if fields.get("state") == "cancelled":
        if c.state == "cancelled":
            raise conflict("Consultation is already cancelled.")
        c.state = "cancelled"
        events.append({"type": "mode_changed", "mode": "cancelled"})
    return events


# ------------------------------------------------------------------ mode logic
def _usable_text(u: Utterance) -> str:
    if u.stt_status != "ok" or not u.transcript or u.transcript == DEMO_TRANSCRIPT:
        return ""
    return u.transcript


async def _update_language(ctx: Ctx, c: Consultation) -> list[dict]:
    if c.language_confirmed:
        return []
    rows = (await ctx.session.execute(
        select(Utterance.language, Utterance.start_ms, Utterance.end_ms)
        .where(Utterance.consultation_id == c.id, Utterance.speaker == "patient", Utterance.stt_status == "ok")
        .order_by(Utterance.ordinal)
    )).all()
    samples = [(r.language, (r.end_ms - r.start_ms) if r.start_ms is not None and r.end_ms is not None else 0) for r in rows]
    lang = detect_patient_language(samples)
    if lang and lang != c.language_detected:
        c.language_detected = lang
        c.patient_language = lang
        return [{"type": "language_detected", "language": lang}]
    return []


async def _intake(ctx: Ctx, c: Consultation, text: str) -> list[dict]:
    if not text.strip():
        return []
    try:
        fields = await ctx.providers.llm.extract_intake(text)
    except ProviderError as e:
        log.warning("intake_llm_failed", error=str(e)[:200])
        from app.domain.rule_extract import extract_intake_rules

        fields = extract_intake_rules(text)
    filled = {}
    for k in INTAKE_FIELDS:
        v = getattr(fields, k)
        if v not in (None, "") and getattr(c, k) in (None, ""):
            setattr(c, k, v)
            filled[k] = v
    return [{"type": "intake_extracted", "fields": filled}] if filled else []


async def _enter_states(ctx: Ctx, c: Consultation, prev: str) -> list[dict]:
    events: list[dict] = []
    if c.state == "prescription" and prev != "prescription" and not c.dictation_started_at:
        c.dictation_started_at = now()
    if c.state == "review" and prev != "review":
        c.review_started_at = now()
        await ctx.session.flush()
        try:
            events += await rxsvc.structure(ctx, c)
        except Exception as e:  # noqa: BLE001
            log.exception("structure_failed")
            events.append({"type": "error", "message": f"Structuring failed: {e}. Use end-dictation to retry."})
    return events


async def process_new(ctx: Ctx, c: Consultation, u: Utterance) -> list[dict]:
    """Apply one new utterance (the latest in order) to the consultation."""
    events: list[dict] = []
    prev = c.state
    if c.state == "created":
        c.state = "intake"
        events.append({"type": "mode_changed", "mode": "intake"})
    text = _usable_text(u)
    if c.state not in LIVE_STATES:
        u.mode = c.state
        return events
    res = step(c.state, u.speaker, text, ctx.settings.WAKE_THRESHOLD)
    u.mode = res.mode_at_start
    u.dictation_text = res.dictation_text
    c.state = res.state
    events += res.events
    if res.mode_at_start == "intake" and u.speaker != "patient" and text:
        events += await _intake(ctx, c, text)
    if u.speaker == "patient":
        await ctx.session.flush()
        events += await _update_language(ctx, c)
    events += await _enter_states(ctx, c, prev)
    return events


async def recompute(ctx: Ctx, c: Consultation, touched: Utterance | None = None) -> list[dict]:
    """Re-run mode logic over all utterances (after a label correction or a late STT retry)."""
    events: list[dict] = []
    await ctx.session.flush()
    if c.state in LIVE_STATES:
        prev = c.state
        utts = await utterances(ctx, c)
        state, results = replay("intake", [ReplayUtterance(str(u.id), u.speaker, _usable_text(u)) for u in utts],
                                ctx.settings.WAKE_THRESHOLD)
        for u in utts:
            r = results[str(u.id)]
            u.mode = r.mode_at_start
            u.dictation_text = r.dictation_text
        c.state = state
        if state != prev:
            events.append({"type": "mode_changed", "mode": state})
        if touched is not None and touched.mode == "intake" and touched.speaker != "patient":
            events += await _intake(ctx, c, _usable_text(touched))
        events += await _update_language(ctx, c)
        events += await _enter_states(ctx, c, prev)
    else:
        events += await _update_language(ctx, c)
    return events


# ------------------------------------------------------------------ typed turns
async def text_turn(ctx: Ctx, c: Consultation, speaker: str, text: str, language: str | None) -> dict:
    if c.state == "cancelled":
        raise conflict("Consultation is cancelled.")
    lang = language if language in ("kn", "te", "hi", "en") else script_language(text)
    u = Utterance(consultation_id=c.id, source="text", speaker=speaker, transcript=text.strip(), language=lang,
                  stt_status="ok", stt_provider="text")
    ctx.session.add(u)
    await ctx.session.flush()
    await ctx.session.refresh(u)
    events = await process_new(ctx, c, u)
    result = {"utterance": ser_utterance(u), "events": events, "consultation": ser_consultation(c)}
    u.result = result
    return result


# ------------------------------------------------------------------ audio turns
async def label_speaker(ctx: Ctx, wav: bytes) -> tuple[str, float | None]:
    verifier = ctx.providers.speaker
    if not verifier.real:
        return "unknown", None
    profile = await ctx.session.get(VoiceProfile, ctx.doctor_id)
    if profile is None:
        return "unknown", None
    try:
        emb = await asyncio.to_thread(verifier.embed, wav)
    except Exception as e:  # noqa: BLE001
        log.warning("speaker_embed_failed", error=str(e)[:200])
        return "unknown", None
    if emb is None:
        return "unknown", None
    score = verifier.similarity(emb, profile.embedding)
    if score >= ctx.settings.SPEAKER_DOCTOR_THRESHOLD:
        return "doctor", score
    if score <= ctx.settings.SPEAKER_PATIENT_THRESHOLD:
        return "patient", score
    return "unknown", score


async def _brand_prompt(ctx: Ctx) -> str:
    from app.services.reference import load_catalog

    cat = await load_catalog(ctx.session)
    brands = [b for d in cat.drugs.values() for b in d.brand_names[:2]]
    return f"{WAKE_PROMPT} {', '.join(brands[:60])}."


async def run_stt(ctx: Ctx, c: Consultation, u: Utterance, wav: bytes) -> bool:
    detect = not c.language_confirmed
    if detect:
        provider, lang = ctx.providers.stt, None
    elif u.speaker == "patient":
        provider, lang = ctx.providers.patient_stt, c.patient_language
    else:
        provider, lang = ctx.providers.stt, None
    prompt = None if u.speaker == "patient" else await _brand_prompt(ctx)
    try:
        res = await provider.transcribe(wav, language=lang, prompt=prompt, detect=detect)
    except ProviderError as e:
        fb = ctx.providers.fallback_stt
        res = None
        if fb is not None:
            try:
                res = await fb.transcribe(wav, language=lang, prompt=prompt, detect=detect)
            except ProviderError as e2:
                e = e2
        if res is None:
            u.stt_status = "failed"
            u.stt_error = str(e)[:500]
            await enqueue(ctx.session, "stt_retry", {"utterance_id": str(u.id), "consultation_id": str(c.id),
                                                     "doctor_id": str(ctx.doctor_id)})
            return False
    u.stt_provider = res.provider
    u.stt_model = res.model
    u.stt_confidence = res.confidence
    u.no_speech_prob = res.no_speech_prob
    u.stt_error = None
    if not provider.real and res.provider == "fake":
        u.transcript = res.text
        u.stt_status = "skipped"
        return False
    if is_hallucination(res.text, res.no_speech_prob, res.confidence, ctx.settings.NO_SPEECH_PROB_MAX):
        u.transcript = res.text
        u.stt_status = "dropped"
        return False
    u.transcript = res.text
    u.language = res.language or lang or script_language(res.text)
    u.stt_status = "ok"
    return True


async def audio_turn(ctx: Ctx, cid: str, wav: bytes, seq: int, start_ms: int | None, end_ms: int | None,
                     idempotency_key: str | None) -> dict:
    c = await get_consultation(ctx, cid)
    if c.state == "cancelled":
        raise conflict("Consultation is cancelled.")
    if not c.recording_consent:
        raise conflict("Recording consent has not been recorded for this consultation.")
    existing = (await ctx.session.execute(
        select(Utterance).where(Utterance.consultation_id == c.id, Utterance.seq == seq))).scalar_one_or_none()
    if existing is not None:
        return existing.result or {"utterance": ser_utterance(existing), "events": [], "consultation": ser_consultation(c)}
    if seq != c.next_audio_seq:
        raise conflict(f"Out-of-order segment: expected seq {c.next_audio_seq}.", expected_seq=c.next_audio_seq)

    path = f"{ctx.doctor_id}/{c.id}/{seq:05d}.wav"
    await ctx.providers.storage.put("audio-segments", path, wav, "audio/wav")
    if end_ms is None and start_ms is not None:
        end_ms = start_ms + wav_duration_ms(wav)
    u = Utterance(consultation_id=c.id, seq=seq, source="audio", start_ms=start_ms, end_ms=end_ms, audio_path=path,
                  stt_status="pending", idempotency_key=idempotency_key)
    ctx.session.add(u)
    c.next_audio_seq = seq + 1
    try:
        await ctx.session.commit()
    except IntegrityError:
        await ctx.session.rollback()
        c = await get_consultation(ctx, cid)
        existing = (await ctx.session.execute(
            select(Utterance).where(Utterance.consultation_id == c.id, Utterance.seq == seq))).scalar_one()
        return existing.result or {"utterance": ser_utterance(existing), "events": [], "consultation": ser_consultation(c)}

    u.speaker, u.speaker_score = await label_speaker(ctx, wav)
    ok = await run_stt(ctx, c, u, wav)
    await ctx.session.commit()

    c = await get_consultation(ctx, cid, lock=True)
    events: list[dict] = []
    if ok:
        events = await process_new(ctx, c, u)
    elif u.stt_status == "failed":
        events.append({"type": "error", "message": "Transcription failed; it will be retried.", "utterance_id": str(u.id)})
    else:
        if c.state == "created":
            c.state = "intake"
            events.append({"type": "mode_changed", "mode": "intake"})
        u.mode = c.state
    result = {"utterance": ser_utterance(u), "events": events, "consultation": ser_consultation(c)}
    if u.stt_status != "failed":
        u.result = result
    await ctx.session.commit()
    return result


async def retry_utterance(ctx: Ctx, c: Consultation, u: Utterance) -> dict:
    if u.source != "audio" or not u.audio_path:
        raise conflict("Only audio utterances with stored audio can be retried.")
    if u.stt_status == "ok":
        return {"utterance": ser_utterance(u), "events": [], "consultation": ser_consultation(c)}
    wav = await ctx.providers.storage.get("audio-segments", u.audio_path)
    ok = await run_stt(ctx, c, u, wav)
    events = await recompute(ctx, c, u) if ok else []
    result = {"utterance": ser_utterance(u), "events": events, "consultation": ser_consultation(c)}
    if ok:
        u.result = result
    return result


async def correct_speaker(ctx: Ctx, c: Consultation, u: Utterance, speaker: str) -> dict:
    if speaker not in ("doctor", "patient", "unknown"):
        raise ServiceError(422, "speaker must be doctor, patient or unknown")
    u.speaker = speaker
    u.speaker_corrected = True
    ctx.session.add(AuditLog(doctor_id=ctx.doctor_id, consultation_id=c.id, action="speaker_corrected",
                             details={"utterance_id": str(u.id), "speaker": speaker}))
    events = await recompute(ctx, c, u)
    return {"utterance": ser_utterance(u), "events": events, "consultation": ser_consultation(c)}


async def end_dictation(ctx: Ctx, c: Consultation) -> dict:
    if c.state == "prescription":
        prev = c.state
        c.state = "review"
        events = [{"type": "mode_changed", "mode": "review"}] + await _enter_states(ctx, c, prev)
    elif c.state == "review" and await rxsvc.latest(ctx, c.id) is None:
        events = await rxsvc.structure(ctx, c)
    else:
        raise conflict(f"Cannot end dictation: consultation is '{c.state}', not 'prescription'.")
    return {"events": events, "consultation": ser_consultation(c)}
