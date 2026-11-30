"""IndicConformer STT client (self-hosted service, patient turns only after language confirmation)."""
from __future__ import annotations

import httpx
from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.providers.base import ProviderError, STTProvider, STTResult


class IndicConformerSTT(STTProvider):
    name = "indicconformer"
    real = True

    def __init__(self, url: str, token: str = "", timeout: float = 45.0):
        self.url = url.rstrip("/")
        self.token = token
        self.timeout = timeout

    async def transcribe(self, wav: bytes, *, language=None, prompt=None, detect=False) -> STTResult:
        if not language or detect:
            raise ProviderError("IndicConformer needs a confirmed language code (no language detection).")
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        try:
            async for attempt in AsyncRetrying(stop=stop_after_attempt(3), wait=wait_exponential(0.5, max=4),
                                               retry=retry_if_exception_type(httpx.TransportError), reraise=True):
                with attempt:
                    async with httpx.AsyncClient(timeout=self.timeout) as client:
                        r = await client.post(f"{self.url}/transcribe", headers=headers,
                                              files={"audio": ("audio.wav", wav, "audio/wav")},
                                              data={"language": language})
            r.raise_for_status()
            return STTResult(text=(r.json().get("text") or "").strip(), language=language,
                             provider="indicconformer", model="indic-conformer-600m-multilingual")
        except (httpx.HTTPError, ValueError) as e:
            raise ProviderError(f"IndicConformer failed: {e}") from e
