"""REST API."""
from __future__ import annotations

import asyncio
import datetime as dt
import hashlib
import hmac
import json
from typing import Literal

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import admin_ctx, cron_auth, get_ctx, get_session
from app.config import ROOT_DIR
from app.db.models import Consultation, PhraseRow, PrescriptionRow, VoiceProfile
from app.db.seed import parse_drugs_csv, parse_phrases_csv, upsert_drugs, upsert_phrases
from app.domain.schema import Prescription
from app.providers.auth import DemoAuth
from app.providers.storage import LocalStorage
from app.services import consult, prescriptions as rxsvc
from app.services.context import Ctx
from app.services.errors import ServiceError, conflict, not_found
from app.services.print_view import render_print
from app.services.reference import load_catalog, load_phrases
from app.services.runner import run_jobs, run_retention

router = APIRouter()
MAX_UPLOAD = int(4.4 * 1024 * 1024)


# ------------------------------------------------------------------ health / status
@router.get("/healthz")
async def healthz():
    return {"ok": True}


import traceback
from fastapi import Request
from fastapi.responses import PlainTextResponse

@router.exception_handler(Exception)
async def debug_handler(request: Request, exc: Exception):
    tb = traceback.format_exc()
    print(tb, flush=True)
    return PlainTextResponse(tb, status_code=500)




@router.get("/readyz")
async def readyz(session: AsyncSession = Depends(get_session)):
    try:
        await asyncio.wait_for(session.execute(text("SELECT 1")), timeout=5)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(503, f"Database not reachable: {type(e).__name__}") from e
    return {"ok": True}


@router.get("/status")
async def status(request: Request):
    st = request.app.state
    p = st.providers
    phrase_counts: dict = {}
    db_ok = True
    try:
        async with st.sessionmaker() as s:
            rows = (await s.execute(select(PhraseRow.language, PhraseRow.status, func.count())
                                    .group_by(PhraseRow.language, PhraseRow.status))).all()
            for lang, status_, n in rows:
                phrase_counts.setdefault(lang, {"verified": 0, "draft": 0})[status_] = n
    except Exception:  # noqa: BLE001
        db_ok = False
    providers = {k: {"name": v.name, "real": v.real, "detail": v.detail} for k, v in p.info.items()}
    providers["speaker"]["loaded"] = bool(getattr(p.speaker, "loaded", False))
    demo = not p.stt.real
    messages = list(p.messages)
    if not db_ok:
        messages.insert(0, "Database not reachable.")
    if any(c.get("draft") for c in phrase_counts.values()):
        messages.append("Phrase library has draft (unverified) translations: patient copies print with a DRAFT watermark.")
    return {
        "app_name": st.settings.APP_NAME,
        "demo_mode": demo,
        "auth_mode": p.auth.mode,
        "guest_login": isinstance(p.auth, DemoAuth) or getattr(p.auth, "guest", None) is not None,
        "deploy_target": st.settings.DEPLOY_TARGET,
        "database": "ok" if db_ok else "unreachable",
        "providers": providers,
        "phrase_library": phrase_counts,
        "messages": messages,
        "supabase": {"url": st.settings.key("SUPABASE_URL"), "anon_key": st.settings.key("SUPABASE_ANON_KEY")}
        if p.auth.mode == "supabase" else None,
    }


# ------------------------------------------------------------------ auth / profile
@router.post("/auth/demo")
async def auth_demo(request: Request):
    auth = request.app.state.providers.auth
    guest = auth if isinstance(auth, DemoAuth) else getattr(auth, "guest", None)
    if guest is None:
        raise HTTPException(404, "Guest login is turned off (GUEST_LOGIN=false)")
    return {"access_token": guest.issue(), "token_type": "bearer"}


def ser_doctor(d) -> dict:
    return {"id": str(d.id), "email": d.email, "name": d.name, "registration_number": d.registration_number,
            "hospital": d.hospital, "department": d.department, "is_admin": d.is_admin}


import logging, traceback
@router.get("/me")
async def me(ctx: Ctx = Depends(get_ctx)):
    try:
        out = ser_doctor(ctx.doctor)
        await ctx.session.commit()
        return out

    except Exception:
        logging.error(traceback.format_exc())
        raise


class MeIn(BaseModel):
    name: str | None = None
    registration_number: str | None = None
    hospital: str | None = None
    department: str | None = None


@router.put("/me")
async def put_me(body: MeIn, ctx: Ctx = Depends(get_ctx)):
    for k, v in body.model_dump(exclude_unset=True).items():
        setattr(ctx.doctor, k, v)
    out = ser_doctor(ctx.doctor)
    await ctx.session.commit()
    return out


# ------------------------------------------------------------------ voice profile
@router.post("/voice-profile")
async def post_voice_profile(clips: list[UploadFile] = File(...), ctx: Ctx = Depends(get_ctx)):
    verifier = ctx.providers.speaker
    if not verifier.real:
        raise HTTPException(503, "Speaker model not available")
    if not 1 <= len(clips) <= 5:
        raise HTTPException(422, "Send 3 clips of about 10 seconds each")
    datas = [await c.read() for c in clips]
    if sum(len(d) for d in datas) > MAX_UPLOAD:
        raise HTTPException(413, "Enrollment upload too large (max 4.4 MB)")
    embs, paths = [], []
    for i, d in enumerate(datas):
        try:
            e = await asyncio.to_thread(verifier.embed, d)
        except Exception as ex:  # noqa: BLE001
            raise HTTPException(422, f"Clip {i + 1} is not a readable PCM WAV: {ex}") from ex
        if e is None:
            raise HTTPException(422, f"Clip {i + 1} is too short")
        embs.append(e)
        paths.append(await ctx.providers.storage.put("enrollment", f"{ctx.doctor_id}/clip{i + 1}.wav", d, "audio/wav"))
    from app.providers.speaker import average_embeddings

    pair = [verifier.similarity(embs[i], embs[j]) for i in range(len(embs)) for j in range(i + 1, len(embs))]
    quality = {"pairwise_min": min(pair) if pair else None, "pairwise_mean": sum(pair) / len(pair) if pair else None}
    prof = await ctx.session.get(VoiceProfile, ctx.doctor_id)
    if prof is None:
        prof = VoiceProfile(doctor_id=ctx.doctor_id)
        ctx.session.add(prof)
    prof.embedding = average_embeddings(embs)
    prof.model_name = verifier.model_name
    prof.clip_count = len(embs)
    prof.clip_paths = paths
    prof.quality = quality
    await ctx.session.commit()
    warn = None
    if quality["pairwise_min"] is not None and quality["pairwise_min"] < 0.5:
        warn = "Clips are not very similar to each other; re-record in a quiet room for better speaker labels."
    return {"enrolled": True, "clip_count": len(embs), "quality": quality, "warning": warn}


@router.get("/voice-profile")
async def get_voice_profile(ctx: Ctx = Depends(get_ctx)):
    prof = await ctx.session.get(VoiceProfile, ctx.doctor_id)
    if prof is None:
        return {"enrolled": False, "speaker_model_available": ctx.providers.speaker.real}
    return {"enrolled": True, "model_name": prof.model_name, "clip_count": prof.clip_count, "quality": prof.quality,
            "speaker_model_available": ctx.providers.speaker.real}


# ------------------------------------------------------------------ consultations
class ConsultIn(BaseModel):
    recording_consent: bool = False


@router.post("/consultations", status_code=201)
async def create_consultation(body: ConsultIn | None = None, ctx: Ctx = Depends(get_ctx),
                              idempotency_key: str | None = Header(default=None)):
    c = await consult.create(ctx, idempotency_key, recording_consent=bool(body and body.recording_consent))
    out = consult.ser_consultation(c)
    await ctx.session.commit()
    return out


@router.get("/consultations")
async def list_consultations(ctx: Ctx = Depends(get_ctx), limit: int = 20):
    rows = (await ctx.session.execute(
        select(Consultation).where(Consultation.doctor_id == ctx.doctor_id)
        .order_by(Consultation.created_at.desc()).limit(min(limit, 100))
    )).scalars().all()
    return {"consultations": [consult.ser_consultation(c) for c in rows]}


@router.get("/consultations/{cid}")
async def get_consultation(cid: str, ctx: Ctx = Depends(get_ctx)):
    c = await consult.get_consultation(ctx, cid)
    return await consult.full_view(ctx, c)


class ConsultPatch(BaseModel):
    token: str | None = None
    patient_name: str | None = None
    patient_age: int | None = Field(default=None, ge=0, le=130)
    patient_sex: Literal["male", "female", "other"] | None = None
    patient_language: Literal["kn", "te", "hi", "en"] | None = None
    language_confirmed: bool | None = None
    recording_consent: bool | None = None
    state: Literal["cancelled"] | None = None


@router.patch("/consultations/{cid}")
async def patch_consultation(cid: str, body: ConsultPatch, ctx: Ctx = Depends(get_ctx)):
    c = await consult.get_consultation(ctx, cid, lock=True)
    events = await consult.patch(ctx, c, body.model_dump(exclude_unset=True))
    out = {"consultation": consult.ser_consultation(c), "events": events}
    await ctx.session.commit()
    return out


class TextTurnIn(BaseModel):
    speaker: Literal["doctor", "patient", "unknown"]
    text: str = Field(min_length=1, max_length=4000)
    language: str | None = None


@router.post("/consultations/{cid}/text-turn")
async def text_turn(cid: str, body: TextTurnIn, ctx: Ctx = Depends(get_ctx)):
    c = await consult.get_consultation(ctx, cid, lock=True)
    out = await consult.text_turn(ctx, c, body.speaker, body.text, body.language)
    await ctx.session.commit()
    return out


@router.post("/consultations/{cid}/utterances")
async def upload_utterance(cid: str, audio: UploadFile = File(...), seq: int = Form(...),
                           start_ms: int | None = Form(default=None), end_ms: int | None = Form(default=None),
                           ctx: Ctx = Depends(get_ctx), idempotency_key: str | None = Header(default=None)):
    data = await audio.read()
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "Segment too large (max 4.4 MB); split at 25 s")
    if len(data) < 44 or data[:4] != b"RIFF":
        raise HTTPException(422, "audio must be a PCM WAV file")
    return await consult.audio_turn(ctx, cid, data, seq, start_ms, end_ms, idempotency_key)


@router.post("/consultations/{cid}/utterances/{uid}/retry")
async def retry_utterance(cid: str, uid: str, ctx: Ctx = Depends(get_ctx)):
    c = await consult.get_consultation(ctx, cid, lock=True)
    u = await consult.get_utterance(ctx, c, uid)
    out = await consult.retry_utterance(ctx, c, u)
    await ctx.session.commit()
    return out


class SpeakerIn(BaseModel):
    speaker: Literal["doctor", "patient", "unknown"]


@router.post("/consultations/{cid}/utterances/{uid}/speaker")
async def set_speaker(cid: str, uid: str, body: SpeakerIn, ctx: Ctx = Depends(get_ctx)):
    c = await consult.get_consultation(ctx, cid, lock=True)
    u = await consult.get_utterance(ctx, c, uid)
    out = await consult.correct_speaker(ctx, c, u, body.speaker)
    await ctx.session.commit()
    return out


@router.post("/consultations/{cid}/end-dictation")
async def end_dictation(cid: str, ctx: Ctx = Depends(get_ctx)):
    c = await consult.get_consultation(ctx, cid, lock=True)
    out = await consult.end_dictation(ctx, c)
    await ctx.session.commit()
    out["prescription"] = consult.ser_prescription(await rxsvc.latest(ctx, c.id))
    return out


# ------------------------------------------------------------------ prescription
@router.get("/consultations/{cid}/prescription")
async def get_prescription(cid: str, ctx: Ctx = Depends(get_ctx)):
    c = await consult.get_consultation(ctx, cid)
    row = await rxsvc.latest(ctx, c.id)
    if row is None:
        raise not_found("No prescription yet")
    return consult.ser_prescription(row)


class RxPatch(BaseModel):
    prescription: Prescription
    patient_language: Literal["kn", "te", "hi", "en"] | None = None


@router.patch("/consultations/{cid}/prescription")
async def patch_prescription(cid: str, body: RxPatch, ctx: Ctx = Depends(get_ctx)):
    c = await consult.get_consultation(ctx, cid, lock=True)
    row = await rxsvc.patch(ctx, c, body.prescription, body.patient_language)
    out = consult.ser_prescription(row)
    out["consultation"] = consult.ser_consultation(c)
    await ctx.session.commit()
    return out


class ApproveIn(BaseModel):
    acknowledged_amber_flags: list[str] = Field(default_factory=list)


@router.post("/consultations/{cid}/prescription/approve")
async def approve(cid: str, body: ApproveIn, ctx: Ctx = Depends(get_ctx)):
    c = await consult.get_consultation(ctx, cid, lock=True)
    row = await rxsvc.approve(ctx, c, body.acknowledged_amber_flags)
    out = consult.ser_prescription(row)
    out["consultation"] = consult.ser_consultation(c)
    await ctx.session.commit()
    return out


def public_audio_sig(secret: str, pid: str) -> str:
    return hmac.new(secret.encode(), f"audio:{pid}".encode(), hashlib.sha256).hexdigest()[:24]


@router.get("/consultations/{cid}/print", response_class=HTMLResponse)
async def print_view(cid: str, request: Request, preview: bool = False, ctx: Ctx = Depends(get_ctx)):
    c = await consult.get_consultation(ctx, cid, lock=True)
    row = await rxsvc.latest(ctx, c.id)
    if row is None:
        raise not_found("No prescription yet")
    if row.status != "approved" and not preview:
        raise conflict("Approve the prescription before printing (or open with ?preview=1).")
    catalog = await load_catalog(ctx.session)
    audio_url = None
    if row.patient_audio_path:
        audio_url = f"{ctx.base_url}/public/audio/{row.id}?sig={public_audio_sig(ctx.settings.APP_SECRET, str(row.id))}"
    html = render_print(settings=ctx.settings, doctor=ctx.doctor, consultation=c, row=row, catalog=catalog,
                        audio_url=audio_url, preview=preview)
    if not preview and c.state == "approved":
        c.state = "printed"
        c.printed_at = dt.datetime.now(dt.timezone.utc)
    await ctx.session.commit()
    return HTMLResponse(html)


@router.get("/consultations/{cid}/patient-audio")
async def patient_audio(cid: str, ctx: Ctx = Depends(get_ctx)):
    c = await consult.get_consultation(ctx, cid)
    row = await rxsvc.latest(ctx, c.id)
    tts = ctx.providers.tts
    if not tts.real:
        return {"available": False, "reason": tts.unavailable_reason}
    if row is None or row.status != "approved":
        return {"available": False, "reason": "Approve the prescription first"}
    if not row.patient_audio_path:
        return {"available": False, "reason": f"Patient audio not ready (status: {row.tts_status or 'pending'})"}
    url = await ctx.providers.storage.signed_url("patient-audio", row.patient_audio_path, 600, ctx.base_url)
    return {"available": True, "url": url}


@router.get("/public/audio/{pid}")
async def public_audio(pid: str, sig: str, request: Request, session: AsyncSession = Depends(get_session)):
    st = request.app.state
    if not hmac.compare_digest(public_audio_sig(st.settings.APP_SECRET, pid), sig):
        raise HTTPException(403, "Bad link")
    import uuid as _uuid

    try:
        row = await session.get(PrescriptionRow, _uuid.UUID(pid))
    except ValueError as e:
        raise HTTPException(404, "Not found") from e
    if row is None or not row.patient_audio_path:
        raise HTTPException(404, "Audio not available")
    url = await st.providers.storage.signed_url("patient-audio", row.patient_audio_path, 600, str(request.base_url))
    return RedirectResponse(url)


@router.get("/files/{bucket}/{path:path}")
async def local_file(bucket: str, path: str, exp: int, sig: str, request: Request):
    storage = request.app.state.providers.storage
    if not isinstance(storage, LocalStorage) or not storage.verify(bucket, path, exp, sig):
        raise HTTPException(403, "Link expired or invalid")
    try:
        data = await storage.get(bucket, path)
    except Exception as e:  # noqa: BLE001
        raise HTTPException(404, "Not found") from e
    ctype = "audio/mpeg" if path.endswith(".mp3") else "audio/wav"
    return Response(data, media_type=ctype)


# ------------------------------------------------------------------ reference data for the UI
@router.get("/phrases/advice")
async def advice_phrases(language: str = "kn", ctx: Ctx = Depends(get_ctx)):
    lib = await load_phrases(ctx.session)
    out = []
    for key, english in sorted(lib.advice_keys().items()):
        try:
            p = lib.get(f"advice.{key}", language)
            out.append({"key": key, "english": english, "text": p.text, "status": p.status})
        except Exception:  # noqa: BLE001
            out.append({"key": key, "english": english, "text": None, "status": "missing"})
    return {"language": language, "advice": out}


@router.get("/drugs")
async def drugs(q: str = "", ctx: Ctx = Depends(get_ctx)):
    cat = await load_catalog(ctx.session)
    if q:
        return {"results": cat.suggestions(q, limit=8)}
    return {"results": [{"catalog_id": d.id, "name": d.brand_names[0] if d.brand_names else d.generic_name,
                         "generic_name": d.generic_name} for d in cat.drugs.values()]}


@router.get("/demo/script")
async def demo_script():
    return json.loads((ROOT_DIR / "data" / "demo_consult.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------ metrics
@router.get("/metrics/summary")
async def metrics_summary(ctx: Ctx = Depends(get_ctx)):
    row = (await ctx.session.execute(text("""
        SELECT count(*) AS consults,
               count(*) FILTER (WHERE approved_at IS NOT NULL) AS approved,
               count(*) FILTER (WHERE approved_at IS NOT NULL AND dictation_started_at IS NOT NULL) AS timed,
               avg(EXTRACT(EPOCH FROM approved_at - dictation_started_at)) FILTER (WHERE approved_at > dictation_started_at) AS avg_s,
               percentile_cont(0.5) WITHIN GROUP (ORDER BY EXTRACT(EPOCH FROM approved_at - dictation_started_at))
                   FILTER (WHERE approved_at > dictation_started_at) AS median_s,
               percentile_cont(0.9) WITHIN GROUP (ORDER BY EXTRACT(EPOCH FROM approved_at - dictation_started_at))
                   FILTER (WHERE approved_at > dictation_started_at) AS p90_s,
               min(EXTRACT(EPOCH FROM approved_at - dictation_started_at)) FILTER (WHERE approved_at > dictation_started_at) AS min_s
        FROM consultations WHERE doctor_id = :d
    """), {"d": ctx.doctor_id})).mappings().one()

    def r(v):
        return round(float(v), 1) if v is not None else None

    return {"consultations": row["consults"], "approved": row["approved"], "timed": row["timed"],
            "dictation_to_approval_seconds": {"avg": r(row["avg_s"]), "median": r(row["median_s"]),
                                              "p90": r(row["p90_s"]), "min": r(row["min_s"])}}


# ------------------------------------------------------------------ internal (cron)
@router.api_route("/internal/jobs/run", methods=["GET", "POST"], dependencies=[Depends(cron_auth)])
async def internal_jobs(request: Request, limit: int = 10):
    st = request.app.state
    return await run_jobs(st.sessionmaker, st.settings, st.providers, limit=min(limit, 50))


@router.api_route("/internal/cron/retention", methods=["GET", "POST"], dependencies=[Depends(cron_auth)])
async def internal_retention(request: Request):
    st = request.app.state
    return await run_retention(st.sessionmaker, st.settings, st.providers)


# ------------------------------------------------------------------ admin
async def _csv_body(request: Request, file: UploadFile | None) -> str:
    if file is not None:
        return (await file.read()).decode("utf-8-sig")
    return (await request.body()).decode("utf-8-sig")


@router.post("/admin/phrases/import")
async def admin_phrases_import(request: Request, file: UploadFile | None = File(default=None), ctx: Ctx = Depends(admin_ctx)):
    rows = parse_phrases_csv(await _csv_body(request, file))
    n = await upsert_phrases(ctx.session, rows)
    await ctx.session.commit()
    return {"rows": len(rows), "upserted": n, "note": "Phrases already verified are never overwritten."}


@router.post("/admin/phrases/{key}/{language}/verify")
async def admin_phrase_verify(key: str, language: str, ctx: Ctx = Depends(admin_ctx)):
    p = await ctx.session.get(PhraseRow, (key, language))
    if p is None:
        raise not_found("Phrase not found")
    p.status = "verified"
    p.verified_by = ctx.doctor_id
    p.verified_at = dt.datetime.now(dt.timezone.utc)
    await ctx.session.commit()
    return {"key": key, "language": language, "status": "verified"}


@router.post("/admin/drugs/import")
async def admin_drugs_import(request: Request, file: UploadFile | None = File(default=None), ctx: Ctx = Depends(admin_ctx)):
    rows = parse_drugs_csv(await _csv_body(request, file))
    n = await upsert_drugs(ctx.session, rows)
    await ctx.session.commit()
    return {"rows": n}


def install_error_handlers(app) -> None:
    from fastapi.responses import JSONResponse

    from app.domain.mode import InvalidTransition

    @app.exception_handler(ServiceError)
    async def _svc(_, exc: ServiceError):
        return JSONResponse({"detail": exc.message, **exc.extra}, status_code=exc.status)

    @app.exception_handler(InvalidTransition)
    async def _tr(_, exc: InvalidTransition):
        return JSONResponse({"detail": str(exc)}, status_code=409)
