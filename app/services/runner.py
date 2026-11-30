"""Process queued jobs (STT/TTS retries) and retention housekeeping."""
from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import select

from app.config import Settings
from app.db.models import Consultation, Doctor, PrescriptionRow, Utterance
from app.logging import log
from app.providers import Providers
from app.services import consult, prescriptions
from app.services.context import Ctx
from app.services.jobs import claim, finish


async def _ctx_for(session, settings, providers, doctor_id) -> Ctx | None:
    doctor = await session.get(Doctor, uuid.UUID(str(doctor_id)))
    return Ctx(settings, providers, session, doctor) if doctor else None


async def _run_one(sessionmaker, settings: Settings, providers: Providers, job: dict) -> None:
    async with sessionmaker() as session:
        kind, payload = job["kind"], job["payload"] or {}
        if kind == "stt_retry":
            u = await session.get(Utterance, uuid.UUID(payload["utterance_id"]))
            if u is None or u.stt_status == "ok":
                return
            c = await session.get(Consultation, u.consultation_id)
            ctx = await _ctx_for(session, settings, providers, c.doctor_id)
            res = await consult.retry_utterance(ctx, c, u)
            await session.commit()
            if res["utterance"]["stt_status"] == "failed":
                raise RuntimeError(res["utterance"].get("stt_error") or "STT failed again")
        elif kind == "tts":
            row = await session.get(PrescriptionRow, uuid.UUID(payload["prescription_id"]))
            if row is None or row.tts_status == "ok":
                return
            c = await session.get(Consultation, row.consultation_id)
            ctx = await _ctx_for(session, settings, providers, c.doctor_id)
            await prescriptions.generate_audio(ctx, row, c)
            await session.commit()
            if row.tts_status == "failed":
                raise RuntimeError("TTS failed again")
        elif kind == "retention":
            await run_retention(sessionmaker, settings, providers)
        else:
            raise RuntimeError(f"Unknown job kind {kind}")


async def run_jobs(sessionmaker, settings: Settings, providers: Providers, limit: int = 10) -> dict:
    async with sessionmaker() as session:
        jobs = await claim(session, limit)
    done = failed = 0
    for job in jobs:
        try:
            await _run_one(sessionmaker, settings, providers, job)
            ok, err = True, None
            done += 1
        except Exception as e:  # noqa: BLE001
            ok, err = False, f"{type(e).__name__}: {e}"
            failed += 1
            log.warning("job_failed", job_id=job["id"], kind=job["kind"], error=err[:300])
        async with sessionmaker() as session:
            await finish(session, job["id"], ok, err, job["attempts"], job["max_attempts"])
    return {"claimed": len(jobs), "done": done, "failed": failed}


async def run_retention(sessionmaker, settings: Settings, providers: Providers, batch: int = 500) -> dict:
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=settings.AUDIO_RETENTION_DAYS)
    deleted = 0
    async with sessionmaker() as session:
        rows = (await session.execute(
            select(Utterance).where(Utterance.audio_path.is_not(None), Utterance.created_at < cutoff).limit(batch)
        )).scalars().all()
        for u in rows:
            try:
                await providers.storage.delete("audio-segments", u.audio_path)
            except Exception as e:  # noqa: BLE001
                log.warning("retention_delete_failed", error=str(e)[:200])
                continue
            u.audio_path = None
            u.audio_deleted_at = dt.datetime.now(dt.timezone.utc)
            deleted += 1
        await session.commit()
    log.info("retention_run", deleted=deleted, retention_days=settings.AUDIO_RETENTION_DAYS)
    return {"deleted_segments": deleted, "cutoff": cutoff.isoformat()}
