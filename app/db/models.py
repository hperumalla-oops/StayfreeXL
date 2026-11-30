"""SQLAlchemy models mapped exactly to db/migrations/0001_init.sql (tables are created by SQL, not ORM)."""
from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, Numeric, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column
from sqlalchemy.schema import FetchedValue


class Base(DeclarativeBase):
    pass


def _uuid_pk():
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _now(**kw):
    return mapped_column(DateTime(timezone=True), server_default=func.now(), **kw)


class Doctor(Base):
    __tablename__ = "doctors"
    id: Mapped[uuid.UUID] = _uuid_pk()
    email: Mapped[str | None] = mapped_column(Text)
    name: Mapped[str | None] = mapped_column(Text)
    registration_number: Mapped[str | None] = mapped_column(Text)
    hospital: Mapped[str | None] = mapped_column(Text)
    department: Mapped[str | None] = mapped_column(Text)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = _now()
    updated_at: Mapped[dt.datetime] = _now(onupdate=func.now())


class VoiceProfile(Base):
    __tablename__ = "voice_profiles"
    doctor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("doctors.id"), primary_key=True)
    embedding: Mapped[list[float]] = mapped_column(JSONB)
    model_name: Mapped[str] = mapped_column(Text)
    clip_count: Mapped[int] = mapped_column(Integer, default=0)
    clip_paths: Mapped[list[str]] = mapped_column(JSONB, default=list)
    quality: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[dt.datetime] = _now()
    updated_at: Mapped[dt.datetime] = _now(onupdate=func.now())


class DrugRow(Base):
    __tablename__ = "drugs"
    id: Mapped[str] = mapped_column(Text, primary_key=True)
    generic_name: Mapped[str] = mapped_column(Text)
    brand_names: Mapped[list[str]] = mapped_column(JSONB, default=list)
    form: Mapped[str | None] = mapped_column(Text)
    unit: Mapped[str] = mapped_column(Text, default="mg")
    strengths: Mapped[list[float]] = mapped_column(JSONB, default=list)
    max_single_dose: Mapped[float | None] = mapped_column(Numeric)
    max_daily_dose: Mapped[float | None] = mapped_column(Numeric)
    transliterations: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    transliteration_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    clinically_reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[dt.datetime] = _now(onupdate=func.now())


class PhraseRow(Base):
    __tablename__ = "phrases"
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    language: Mapped[str] = mapped_column(Text, primary_key=True)
    category: Mapped[str] = mapped_column(Text)
    slots: Mapped[str] = mapped_column(Text, default="")
    english_canonical: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="draft")
    verified_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    verified_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[dt.datetime] = _now(onupdate=func.now())


class Consultation(Base):
    __tablename__ = "consultations"
    id: Mapped[uuid.UUID] = _uuid_pk()
    doctor_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("doctors.id"))
    state: Mapped[str] = mapped_column(Text, default="created")
    token: Mapped[str | None] = mapped_column(Text)
    patient_name: Mapped[str | None] = mapped_column(Text)
    patient_age: Mapped[int | None] = mapped_column(Integer)
    patient_sex: Mapped[str | None] = mapped_column(Text)
    patient_language: Mapped[str | None] = mapped_column(Text)
    language_detected: Mapped[str | None] = mapped_column(Text)
    language_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    recording_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    next_audio_seq: Mapped[int] = mapped_column(Integer, default=1)
    idempotency_key: Mapped[str | None] = mapped_column(Text)
    dictation_started_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    review_started_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    approved_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    printed_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[dt.datetime] = _now()
    updated_at: Mapped[dt.datetime] = _now(onupdate=func.now())


class Utterance(Base):
    __tablename__ = "utterances"
    id: Mapped[uuid.UUID] = _uuid_pk()
    consultation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("consultations.id"))
    ordinal: Mapped[int] = mapped_column(BigInteger, server_default=FetchedValue())
    seq: Mapped[int | None] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(Text)
    speaker: Mapped[str] = mapped_column(Text, default="unknown")
    speaker_score: Mapped[float | None] = mapped_column(Float)
    speaker_corrected: Mapped[bool] = mapped_column(Boolean, default=False)
    start_ms: Mapped[int | None] = mapped_column(Integer)
    end_ms: Mapped[int | None] = mapped_column(Integer)
    audio_path: Mapped[str | None] = mapped_column(Text)
    audio_deleted_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    transcript: Mapped[str | None] = mapped_column(Text)
    language: Mapped[str | None] = mapped_column(Text)
    stt_provider: Mapped[str | None] = mapped_column(Text)
    stt_model: Mapped[str | None] = mapped_column(Text)
    stt_status: Mapped[str] = mapped_column(Text, default="pending")
    stt_confidence: Mapped[float | None] = mapped_column(Float)
    no_speech_prob: Mapped[float | None] = mapped_column(Float)
    stt_error: Mapped[str | None] = mapped_column(Text)
    mode: Mapped[str | None] = mapped_column(Text)
    dictation_text: Mapped[str | None] = mapped_column(Text)
    result: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    idempotency_key: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = _now()


class PrescriptionRow(Base):
    __tablename__ = "prescriptions"
    id: Mapped[uuid.UUID] = _uuid_pk()
    consultation_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("consultations.id"))
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(Text, default="draft")
    dictation_text: Mapped[str | None] = mapped_column(Text)
    structured: Mapped[dict[str, Any]] = mapped_column(JSONB)
    flags: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, default=list)
    patient_language: Mapped[str | None] = mapped_column(Text)
    patient_render: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    patient_text: Mapped[str | None] = mapped_column(Text)
    phrase_keys_used: Mapped[list[str]] = mapped_column(JSONB, default=list)
    has_draft_phrases: Mapped[bool] = mapped_column(Boolean, default=False)
    content_hash: Mapped[str | None] = mapped_column(Text)
    acknowledged_flags: Mapped[list[str]] = mapped_column(JSONB, default=list)
    extraction_provider: Mapped[str | None] = mapped_column(Text)
    approved_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("doctors.id"))
    approved_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    patient_audio_path: Mapped[str | None] = mapped_column(Text)
    tts_status: Mapped[str | None] = mapped_column(Text)
    tts_provider: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = _now()


class Job(Base):
    __tablename__ = "jobs"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, server_default=FetchedValue())
    kind: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    status: Mapped[str] = mapped_column(Text, default="queued")
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=5)
    run_after: Mapped[dt.datetime] = _now()
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = _now()
    updated_at: Mapped[dt.datetime] = _now(onupdate=func.now())


class AuditLog(Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, server_default=FetchedValue())
    doctor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    consultation_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    action: Mapped[str] = mapped_column(Text)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[dt.datetime] = _now()
