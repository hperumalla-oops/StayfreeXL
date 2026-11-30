"""Prescription structuring, versioning, edits and approval."""
from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, update

from app.db.models import AuditLog, Consultation, PrescriptionRow, Utterance
from app.domain.advice import match_advice
from app.domain.drugs import DrugCatalog
from app.domain.render import PhraseLibrary, PhraseMissingError, content_hash, render_patient_copy
from app.domain.rule_extract import extract_prescription_rules
from app.domain.schema import Flag, Prescription
from app.domain.validate import apply_catalog, normalize_prescription, resolve_follow_up, validate
from app.logging import log
from app.providers.base import ProviderError
from app.services.context import Ctx
from app.services.errors import conflict, not_found
from app.services.jobs import enqueue
from app.services.reference import load_catalog, load_phrases


def today(ctx: Ctx) -> dt.date:
    try:
        return dt.datetime.now(ZoneInfo(ctx.settings.TIMEZONE)).date()
    except Exception:  # noqa: BLE001
        return dt.date.today()


def build(rx: Prescription, *, catalog: DrugCatalog, phrases: PhraseLibrary, language: str | None,
          on_date: dt.date, normalize: bool, language_confirmed: bool = True) -> dict:
    """Normalise -> match catalog -> validate -> render. Pure apart from its inputs."""
    rx = normalize_prescription(rx, on_date) if normalize else resolve_follow_up(rx.model_copy(deep=True), on_date)
    advice_keys = phrases.advice_keys()
    for adv in rx.advice:
        if adv.library_key and adv.library_key not in advice_keys:
            adv.library_key = None
        if not adv.library_key and adv.patient_copy == "auto" and normalize:
            adv.library_key = match_advice(adv.raw_text, advice_keys)
    rx, flags = apply_catalog(rx, catalog)
    flags += validate(rx, catalog, set(advice_keys))
    if not rx.medicines:
        flags.append(Flag(id="no_medicines", severity="amber", field="medicines", message="No medicines in this prescription."))

    lang = language or "en"
    if not language:
        flags.append(Flag(id="no_language", severity="amber", field="patient_language",
                          message="Patient language not set: patient copy rendered in English."))
    elif not language_confirmed:
        flags.append(Flag(id="language_unconfirmed", severity="amber", field="patient_language",
                          message=f"The patient has not confirmed the language ({language})."))
    render = None
    try:
        render = render_patient_copy(rx, lang, phrases, catalog)
    except PhraseMissingError as e:
        flags.append(Flag(id=f"phrase_missing:{e.key}:{e.language}", severity="red", field="patient_copy",
                          message=str(e)))
    except ValueError as e:
        flags.append(Flag(id="phrase_slot_error", severity="red", field="patient_copy", message=str(e)))
    if render and render.has_draft:
        flags.append(Flag(id="draft_phrases", severity="amber", field="patient_copy",
                          message=f"Patient copy uses {len(render.draft_keys)} phrase(s) not yet verified by a native speaker. "
                                  "It will print with a DRAFT watermark."))
    patient_text = render.text if render else ""
    return {
        "structured": rx.model_dump(mode="json"),
        "flags": [f.model_dump() for f in flags],
        "patient_language": lang,
        "patient_render": render.to_dict() if render else None,
        "patient_text": patient_text,
        "phrase_keys_used": render.keys_used if render else [],
        "has_draft_phrases": bool(render and render.has_draft),
        "content_hash": content_hash(rx, patient_text),
    }


async def latest(ctx: Ctx, consultation_id) -> PrescriptionRow | None:
    return (await ctx.session.execute(
        select(PrescriptionRow).where(PrescriptionRow.consultation_id == consultation_id)
        .order_by(PrescriptionRow.version.desc()).limit(1)
    )).scalar_one_or_none()


async def _save_version(ctx: Ctx, c: Consultation, built: dict, *, dictation: str | None, provider: str | None) -> PrescriptionRow:
    max_v = (await ctx.session.execute(
        select(func.coalesce(func.max(PrescriptionRow.version), 0)).where(PrescriptionRow.consultation_id == c.id)
    )).scalar_one()
    await ctx.session.execute(
        update(PrescriptionRow).where(PrescriptionRow.consultation_id == c.id, PrescriptionRow.status == "draft")
        .values(status="superseded")
    )
    row = PrescriptionRow(consultation_id=c.id, version=max_v + 1, status="draft", dictation_text=dictation,
                          extraction_provider=provider, **built)
    ctx.session.add(row)
    await ctx.session.flush()
    return row


async def dictation_text(ctx: Ctx, c: Consultation) -> str:
    rows = (await ctx.session.execute(
        select(Utterance).where(Utterance.consultation_id == c.id).order_by(Utterance.ordinal)
    )).scalars().all()
    parts = []
    for u in rows:
        if u.dictation_text and u.speaker == "doctor":
            t = u.dictation_text.strip().strip(",").strip()
            if t:
                parts.append(t if t[-1] in ".?!;" else t + ".")
    return " ".join(parts)


async def structure(ctx: Ctx, c: Consultation) -> list[dict]:
    """Run on entering review: dictation -> LLM extraction -> deterministic checks -> render -> version."""
    dictation = await dictation_text(ctx, c)
    catalog = await load_catalog(ctx.session)
    phrases = await load_phrases(ctx.session)
    advice_keys = phrases.advice_keys()
    provider = ctx.providers.llm.name
    extra_flags: list[dict] = []
    if not dictation:
        rx = Prescription()
        extra_flags.append(Flag(id="no_dictation", severity="amber", field="medicines",
                                message="No prescription dictation was captured. Add medicines by hand.").model_dump())
    else:
        hints = sorted({b for d in catalog.drugs.values() for b in d.brand_names})
        try:
            rx = await ctx.providers.llm.extract_prescription(dictation, advice_keys=advice_keys, drug_hints=hints)
        except ProviderError as e:
            log.warning("llm_failed_fallback_rules", error=str(e)[:300])
            rx = extract_prescription_rules(dictation, catalog, advice_keys)
            provider = "rules-fallback"
            extra_flags.append(Flag(id="llm_fallback", severity="amber", field="medicines",
                                    message="AI extraction failed; rule-based extraction was used. Check carefully.").model_dump())
    built = build(rx, catalog=catalog, phrases=phrases, language=c.patient_language, on_date=today(ctx),
                  normalize=True, language_confirmed=c.language_confirmed)
    built["flags"] = extra_flags + built["flags"]
    row = await _save_version(ctx, c, built, dictation=dictation, provider=provider)
    ctx.session.add(AuditLog(doctor_id=ctx.doctor_id, consultation_id=c.id, action="prescription_structured",
                             details={"version": row.version, "provider": provider}))
    return [{"type": "prescription_ready", "prescription_id": str(row.id), "version": row.version}]


async def patch(ctx: Ctx, c: Consultation, rx: Prescription, patient_language: str | None = None) -> PrescriptionRow:
    if c.state not in ("review", "approved", "printed"):
        raise conflict(f"Prescription can only be edited in review (consultation is '{c.state}').")
    prev = await latest(ctx, c.id)
    if prev is None:
        raise not_found("No prescription yet")
    old = Prescription.model_validate(prev.structured)
    rx = rx.model_copy(deep=True)
    for i, med in enumerate(rx.medicines):
        if i < len(old.medicines):
            o = old.medicines[i]
            if med.schedule != o.schedule:
                med.schedule_assumed = False
            if med.name_as_spoken.strip() != o.name_as_spoken.strip() and med.catalog_id == o.catalog_id:
                med.catalog_id = None  # name changed: re-match
                med.strength = None if med.strength == o.strength else med.strength
    if patient_language:
        c.patient_language = patient_language
    catalog = await load_catalog(ctx.session)
    phrases = await load_phrases(ctx.session)
    built = build(rx, catalog=catalog, phrases=phrases, language=c.patient_language, on_date=today(ctx),
                  normalize=False, language_confirmed=c.language_confirmed)
    row = await _save_version(ctx, c, built, dictation=prev.dictation_text, provider="edit")
    if c.state in ("approved", "printed"):
        c.state = "review"  # needs re-approval; c.approved_at keeps the first approval for metrics
    ctx.session.add(AuditLog(doctor_id=ctx.doctor_id, consultation_id=c.id, action="prescription_edited",
                             details={"version": row.version}))
    return row


async def approve(ctx: Ctx, c: Consultation, acknowledged: list[str]) -> PrescriptionRow:
    if c.state != "review":
        raise conflict(f"Only a prescription in review can be approved (consultation is '{c.state}').")
    row = await latest(ctx, c.id)
    if row is None or row.status != "draft":
        raise conflict("No draft prescription to approve.")
    reds = [f for f in row.flags if f["severity"] == "red"]
    if reds:
        raise conflict("Resolve all red flags before approving.", red_flags=reds)
    ambers = {f["id"] for f in row.flags if f["severity"] == "amber"}
    missing = sorted(ambers - set(acknowledged))
    if missing:
        raise conflict("Acknowledge all amber flags to approve.", missing_acknowledgements=missing)
    now = dt.datetime.now(dt.timezone.utc)
    row.status = "approved"
    row.acknowledged_flags = sorted(ambers)
    row.approved_by = ctx.doctor_id
    row.approved_at = now
    c.state = "approved"
    c.approved_at = c.approved_at or now
    ctx.session.add(AuditLog(doctor_id=ctx.doctor_id, consultation_id=c.id, action="prescription_approved",
                             details={"version": row.version, "content_hash": row.content_hash,
                                      "acknowledged_flags": sorted(ambers)}))
    await ctx.session.flush()
    await generate_audio(ctx, row, c)
    return row


async def generate_audio(ctx: Ctx, row: PrescriptionRow, c: Consultation) -> None:
    tts = ctx.providers.tts
    if not row.patient_text:
        row.tts_status = "skipped"
        return
    if not tts.real:
        row.tts_status = "unavailable"
        return
    try:
        audio, ctype = await tts.synthesize(row.patient_text, row.patient_language or "en")
        ext = "mp3" if "mpeg" in ctype else "wav"
        path = await ctx.providers.storage.put("patient-audio", f"{c.doctor_id}/{c.id}/{row.id}.{ext}", audio, ctype)
        row.patient_audio_path = path
        row.tts_status = "ok"
        row.tts_provider = tts.name
    except Exception as e:  # noqa: BLE001
        log.warning("tts_failed", error=str(e)[:300])
        row.tts_status = "failed"
        await enqueue(ctx.session, "tts", {"prescription_id": str(row.id)})
