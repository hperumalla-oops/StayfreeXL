"""Provider interfaces. Each has a real and a fake implementation."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.domain.schema import IntakeFields, Prescription


class ProviderError(Exception):
    """An external provider failed after retries."""


@dataclass
class ProviderInfo:
    name: str
    real: bool
    detail: str = ""


@dataclass
class STTResult:
    text: str
    language: str | None
    provider: str
    model: str | None = None
    confidence: float | None = None  # mean avg_logprob / logprob when available, else None (unscored)
    no_speech_prob: float | None = None
    duration_ms: int | None = None


class STTProvider(ABC):
    name = "stt"
    real = False

    @abstractmethod
    async def transcribe(self, wav: bytes, *, language: str | None = None, prompt: str | None = None,
                         detect: bool = False) -> STTResult: ...


class TTSProvider(ABC):
    name = "tts"
    real = False
    unavailable_reason: str | None = None

    @abstractmethod
    async def synthesize(self, text: str, language: str) -> tuple[bytes, str]:
        """Return (audio bytes, content type)."""


class LLMProvider(ABC):
    name = "llm"
    real = False

    @abstractmethod
    async def extract_prescription(self, dictation: str, *, advice_keys: dict[str, str], drug_hints: list[str]) -> Prescription: ...

    @abstractmethod
    async def extract_intake(self, text: str) -> IntakeFields: ...


class SpeakerVerifier(ABC):
    name = "speaker"
    real = False
    model_name = "none"

    @abstractmethod
    def embed(self, wav: bytes) -> list[float] | None: ...

    @staticmethod
    def similarity(a: list[float], b: list[float]) -> float:
        import numpy as np

        va, vb = np.asarray(a, dtype=np.float32), np.asarray(b, dtype=np.float32)
        denom = float(np.linalg.norm(va) * np.linalg.norm(vb)) or 1.0
        return float(np.dot(va, vb) / denom)


class StorageProvider(ABC):
    name = "storage"
    real = False

    @abstractmethod
    async def put(self, bucket: str, path: str, data: bytes, content_type: str) -> str: ...

    @abstractmethod
    async def get(self, bucket: str, path: str) -> bytes: ...

    @abstractmethod
    async def delete(self, bucket: str, path: str) -> None: ...

    @abstractmethod
    async def signed_url(self, bucket: str, path: str, expires_s: int = 300, base_url: str = "") -> str: ...


@dataclass
class AuthUser:
    id: str
    email: str | None
    name: str | None = None


class AuthError(Exception):
    pass


class AuthProvider(ABC):
    mode = "demo"

    @abstractmethod
    async def verify(self, token: str) -> AuthUser: ...
