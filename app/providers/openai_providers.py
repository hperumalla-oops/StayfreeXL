"""OpenAI implementations: STT (whisper-1 detection + gpt-4o-transcribe), LLM extraction, TTS."""
from __future__ import annotations

import datetime as dt
from typing import Literal

import openai
from pydantic import BaseModel, ValidationError
from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.domain.language import map_language
from app.domain.schema import AdviceItem, FollowUp, IntakeFields, Medicine, Prescription, Schedule, Vitals
from app.logging import log
from app.providers.base import LLMProvider, ProviderError, STTProvider, STTResult, TTSProvider

TRANSIENT = (openai.APIConnectionError, openai.APITimeoutError, openai.RateLimitError, openai.InternalServerError)


def _retrying(attempts: int = 3) -> AsyncRetrying:
    return AsyncRetrying(
        stop=stop_after_attempt(attempts),
        wait=wait_exponential(multiplier=0.5, max=4),
        retry=retry_if_exception_type(TRANSIENT),
        reraise=True,
    )


def make_client(api_key: str, timeout: float) -> openai.AsyncOpenAI:
    return openai.AsyncOpenAI(api_key=api_key, timeout=timeout, max_retries=0)


# ------------------------------------------------------------------ STT
class OpenAISTT(STTProvider):
    name = "openai"
    real = True

    def __init__(self, client: openai.AsyncOpenAI, model: str, detect_model: str):
        self.client = client
        self.model = model
        self.detect_model = detect_model

    async def _verbose(self, model: str, wav: bytes, language: str | None, prompt: str | None) -> STTResult:
        kwargs: dict = {"model": model, "file": ("audio.wav", wav, "audio/wav"), "response_format": "verbose_json"}
        if language:
            kwargs["language"] = language
        if prompt:
            kwargs["prompt"] = prompt
        async for attempt in _retrying():
            with attempt:
                r = await self.client.audio.transcriptions.create(**kwargs)
        segs = getattr(r, "segments", None) or []
        logprobs = [s.avg_logprob for s in segs if getattr(s, "avg_logprob", None) is not None]
        nsp = [s.no_speech_prob for s in segs if getattr(s, "no_speech_prob", None) is not None]
        duration = getattr(r, "duration", None)
        return STTResult(
            text=(r.text or "").strip(),
            language=map_language(getattr(r, "language", None)) or language,
            provider="openai", model=model,
            confidence=(sum(logprobs) / len(logprobs)) if logprobs else None,
            no_speech_prob=max(nsp) if nsp else None,
            duration_ms=int(duration * 1000) if duration else None,
        )

    async def transcribe(self, wav: bytes, *, language=None, prompt=None, detect=False) -> STTResult:
        try:
            if detect:
                return await self._verbose(self.detect_model, wav, None, prompt)
            if self.model.startswith("whisper"):
                return await self._verbose(self.model, wav, language, prompt)
            kwargs: dict = {"model": self.model, "file": ("audio.wav", wav, "audio/wav"), "response_format": "json"}
            if language:
                kwargs["language"] = language
            if prompt:
                kwargs["prompt"] = prompt
            confidence = None
            try:
                async for attempt in _retrying():
                    with attempt:
                        r = await self.client.audio.transcriptions.create(**kwargs, include=["logprobs"])
                lps = getattr(r, "logprobs", None) or []
                vals = [getattr(x, "logprob", None) for x in lps]
                vals = [v for v in vals if v is not None]
                confidence = sum(vals) / len(vals) if vals else None
            except openai.BadRequestError:
                # Model doesn't support logprobs: treat the result as unscored.
                async for attempt in _retrying():
                    with attempt:
                        r = await self.client.audio.transcriptions.create(**kwargs)
            return STTResult(text=(r.text or "").strip(), language=language, provider="openai", model=self.model,
                             confidence=confidence)
        except openai.OpenAIError as e:
            raise ProviderError(f"OpenAI STT failed: {type(e).__name__}: {e}") from e


# ------------------------------------------------------------------ LLM (Structured Outputs)
class LLMVitals(BaseModel):
    bp_systolic: int | None
    bp_diastolic: int | None
    pulse: int | None
    temp: float | None
    spo2: int | None
    weight: float | None


class LLMSchedule(BaseModel):
    morning: int
    afternoon: int
    evening: int
    night: int


class LLMMedicine(BaseModel):
    raw_text: str
    name_as_spoken: str
    strength: str | None
    form: str | None
    dose_quantity: str
    schedule: LLMSchedule
    as_needed: bool
    max_per_day: int | None
    food: Literal["before", "after", "with", "any", "unspecified"]
    duration_days: int | None
    route: str | None


class LLMAdvice(BaseModel):
    raw_text: str
    library_key: str | None


class LLMFollowUp(BaseModel):
    in_days: int | None
    date: str | None
    raw_text: str


class LLMPrescription(BaseModel):
    vitals: LLMVitals
    diagnosis: str | None
    medicines: list[LLMMedicine]
    advice: list[LLMAdvice]
    follow_up: LLMFollowUp | None


class LLMIntake(BaseModel):
    token: str | None
    patient_name: str | None
    patient_age: int | None
    patient_sex: Literal["male", "female", "other"] | None


RX_SYSTEM = """You extract structured prescriptions from an Indian government-hospital OPD doctor's dictation.
The dictation is fast, code-mixed (English/Hindi/Kannada/Telugu) shorthand, e.g.
"BP 140 by 90. Start Amlo 5 OD after breakfast, Metformin 500 BD after food for 30 days. Avoid salt. Review after two weeks."
Rules:
- One medicine entry per drug. raw_text = the exact words the doctor said for that drug (all of its dosing words).
- name_as_spoken = the drug name and strength exactly as said (e.g. "Amlo 5", "Pan-D", "Dolo 650"). Never translate, expand or correct drug names.
- schedule: counts for morning/afternoon/evening/night. OD=once, BD=morning+night, TDS=morning+afternoon+night, QID=all four, HS=night; "1-0-1" = morning-afternoon-night.
- as_needed true for SOS/PRN/"when needed"; max_per_day only if stated.
- food: before/after/with food when said, else "unspecified". duration_days only if stated (weeks x7, months x30).
- dose_quantity: "1" unless stated ("½", "2", "5 ml").
- advice: each piece of non-drug advice as its own item; library_key must be one of the allowed keys below or null if none fits. Never invent keys.
- follow_up: in_days if a relative time was said; date as YYYY-MM-DD only if an explicit date was said.
- Do not invent anything the doctor did not say. Leave unknown values null.
Allowed advice keys (key: meaning):
{advice}
Common drug names this doctor uses: {drugs}"""

INTAKE_SYSTEM = """Extract OPD intake details the doctor read out from the patient's file, e.g.
"Token 42, Ramesh Kumar, 50, male". Return token (digits as text), patient_name, patient_age (years), patient_sex.
Use null for anything not said. Do not guess."""


def _to_domain(p: LLMPrescription) -> Prescription:
    fu = None
    if p.follow_up:
        date = None
        if p.follow_up.date:
            try:
                date = dt.date.fromisoformat(p.follow_up.date)
            except ValueError:
                date = None
        fu = FollowUp(in_days=p.follow_up.in_days, date=date, raw_text=p.follow_up.raw_text)
    return Prescription(
        vitals=Vitals(**p.vitals.model_dump()),
        diagnosis=p.diagnosis,
        medicines=[
            Medicine(**{**m.model_dump(exclude={"schedule"}), "schedule": Schedule(**m.schedule.model_dump())})
            for m in p.medicines
        ],
        advice=[AdviceItem(raw_text=a.raw_text, library_key=a.library_key) for a in p.advice],
        follow_up=fu,
    )


class OpenAILLM(LLMProvider):
    name = "openai"
    real = True

    def __init__(self, client: openai.AsyncOpenAI, model: str):
        self.client = client
        self.model = model

    async def _parse(self, system: str, user: str, schema: type[BaseModel]):
        last_err: Exception | None = None
        for _ in range(2):  # reject and retry once on validation failure
            try:
                async for attempt in _retrying():
                    with attempt:
                        completion = await self.client.chat.completions.parse(
                            model=self.model,
                            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                            response_format=schema,
                        )
                msg = completion.choices[0].message
                if msg.parsed is None:
                    raise ProviderError(f"LLM refused or returned nothing: {msg.refusal}")
                return msg.parsed
            except (ValidationError, ProviderError) as e:
                last_err = e
                log.warning("llm_validation_failed", error=str(e)[:300])
            except openai.OpenAIError as e:
                raise ProviderError(f"OpenAI LLM failed: {type(e).__name__}: {e}") from e
        raise ProviderError(f"LLM output invalid after retry: {last_err}")

    async def extract_prescription(self, dictation: str, *, advice_keys, drug_hints) -> Prescription:
        advice = "\n".join(f"- {k}: {v}" for k, v in sorted(advice_keys.items()))
        system = RX_SYSTEM.format(advice=advice, drugs=", ".join(drug_hints[:120]))
        parsed: LLMPrescription = await self._parse(system, dictation, LLMPrescription)
        return _to_domain(parsed)

    async def extract_intake(self, text: str) -> IntakeFields:
        parsed: LLMIntake = await self._parse(INTAKE_SYSTEM, text, LLMIntake)
        return IntakeFields(**parsed.model_dump())


# ------------------------------------------------------------------ TTS
TTS_INSTRUCTIONS = ("Speak slowly and clearly, in a calm, friendly tone, like a nurse explaining medicines "
                    "to an elderly patient.")


class OpenAITTS(TTSProvider):
    name = "openai"
    real = True

    def __init__(self, client: openai.AsyncOpenAI, model: str, voice: str):
        self.client = client
        self.model = model
        self.voice = voice

    async def synthesize(self, text: str, language: str) -> tuple[bytes, str]:
        try:
            async for attempt in _retrying():
                with attempt:
                    resp = await self.client.audio.speech.create(
                        model=self.model, voice=self.voice, input=text[:4000],
                        instructions=TTS_INSTRUCTIONS, response_format="mp3",
                    )
            return resp.content, "audio/mpeg"
        except openai.OpenAIError as e:
            raise ProviderError(f"OpenAI TTS failed: {type(e).__name__}: {e}") from e
