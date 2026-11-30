"""Fake providers: used automatically when a key is missing, so the full demo works offline."""
from __future__ import annotations

import io
import math
import struct
import wave

from app.domain.drugs import DrugCatalog
from app.domain.rule_extract import extract_intake_rules, extract_prescription_rules
from app.domain.schema import IntakeFields, Prescription
from app.providers.base import LLMProvider, SpeakerVerifier, STTProvider, STTResult, TTSProvider

DEMO_TRANSCRIPT = "[transcription needs OPENAI_API_KEY]"


class FakeSTT(STTProvider):
    name = "fake"
    real = False

    async def transcribe(self, wav: bytes, *, language=None, prompt=None, detect=False) -> STTResult:
        return STTResult(text=DEMO_TRANSCRIPT, language=None, provider="fake", model=None)


def beep_wav(seconds: float = 0.6, freq: float = 660.0, rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        n = int(seconds * rate)
        frames = b"".join(
            struct.pack("<h", int(6000 * math.sin(2 * math.pi * freq * i / rate) * min(1.0, (n - i) / 800)))
            for i in range(n)
        )
        w.writeframes(frames)
    return buf.getvalue()


class FakeTTS(TTSProvider):
    name = "fake"
    real = False

    def __init__(self, reason: str):
        self.unavailable_reason = reason

    async def synthesize(self, text: str, language: str) -> tuple[bytes, str]:
        return beep_wav(), "audio/wav"


class RuleBasedLLM(LLMProvider):
    """Deterministic rule-based extractor standing in for the LLM."""

    name = "rules"
    real = False

    def __init__(self, catalog_loader):
        self._catalog_loader = catalog_loader  # callable returning the current DrugCatalog

    async def extract_prescription(self, dictation: str, *, advice_keys, drug_hints) -> Prescription:
        catalog: DrugCatalog = await self._catalog_loader()
        return extract_prescription_rules(dictation, catalog, advice_keys)

    async def extract_intake(self, text: str) -> IntakeFields:
        return extract_intake_rules(text)


class FakeSpeaker(SpeakerVerifier):
    name = "fake"
    real = False
    model_name = "none"

    def embed(self, wav: bytes):
        return None
