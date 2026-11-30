"""Storage: Supabase Storage (private buckets, signed URLs) or a local directory."""
from __future__ import annotations

import asyncio
import hashlib
import hmac
import time
from pathlib import Path
from urllib.parse import quote

import httpx
from tenacity import AsyncRetrying, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.providers.base import ProviderError, StorageProvider

BUCKETS = ("audio-segments", "enrollment", "patient-audio")


def _safe(path: str) -> str:
    parts = [p for p in path.replace("\\", "/").split("/") if p not in ("", ".", "..")]
    return "/".join(parts)


def sign_local(secret: str, bucket: str, path: str, exp: int) -> str:
    msg = f"{bucket}/{path}:{exp}".encode()
    return hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()[:32]


class LocalStorage(StorageProvider):
    name = "local"
    real = False

    def __init__(self, root: str, secret: str):
        self.root = Path(root)
        self.secret = secret

    def _file(self, bucket: str, path: str) -> Path:
        if bucket not in BUCKETS:
            raise ProviderError(f"Unknown bucket {bucket}")
        return self.root / bucket / _safe(path)

    async def put(self, bucket, path, data, content_type) -> str:
        f = self._file(bucket, path)

        def _write():
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(data)

        await asyncio.to_thread(_write)
        return _safe(path)

    async def get(self, bucket, path) -> bytes:
        f = self._file(bucket, path)
        if not f.exists():
            raise ProviderError("File not found")
        return await asyncio.to_thread(f.read_bytes)

    async def delete(self, bucket, path) -> None:
        f = self._file(bucket, path)
        await asyncio.to_thread(lambda: f.unlink(missing_ok=True))

    async def signed_url(self, bucket, path, expires_s=300, base_url="") -> str:
        exp = int(time.time()) + expires_s
        sig = sign_local(self.secret, bucket, _safe(path), exp)
        return f"{base_url.rstrip('/')}/files/{bucket}/{quote(_safe(path))}?exp={exp}&sig={sig}"

    def verify(self, bucket: str, path: str, exp: int, sig: str) -> bool:
        if exp < time.time():
            return False
        return hmac.compare_digest(sign_local(self.secret, bucket, _safe(path), exp), sig)


class SupabaseStorage(StorageProvider):
    name = "supabase"
    real = True

    def __init__(self, url: str, service_key: str, timeout: float = 30.0):
        self.base = url.rstrip("/") + "/storage/v1"
        self.headers = {"Authorization": f"Bearer {service_key}", "apikey": service_key}
        self.timeout = timeout

    async def _req(self, method: str, url: str, **kw) -> httpx.Response:
        try:
            async for attempt in AsyncRetrying(stop=stop_after_attempt(3), wait=wait_exponential(0.5, max=4),
                                               retry=retry_if_exception_type(httpx.TransportError), reraise=True):
                with attempt:
                    async with httpx.AsyncClient(timeout=self.timeout) as c:
                        r = await c.request(method, url, headers={**self.headers, **kw.pop("headers", {})}, **kw)
            if r.status_code >= 400:
                raise ProviderError(f"Supabase storage {method} failed: {r.status_code} {r.text[:200]}")
            return r
        except httpx.HTTPError as e:
            raise ProviderError(f"Supabase storage error: {e}") from e

    async def put(self, bucket, path, data, content_type) -> str:
        p = _safe(path)
        await self._req("POST", f"{self.base}/object/{bucket}/{quote(p)}", content=data,
                        headers={"Content-Type": content_type, "x-upsert": "true"})
        return p

    async def get(self, bucket, path) -> bytes:
        r = await self._req("GET", f"{self.base}/object/authenticated/{bucket}/{quote(_safe(path))}")
        return r.content

    async def delete(self, bucket, path) -> None:
        await self._req("DELETE", f"{self.base}/object/{bucket}", json={"prefixes": [_safe(path)]})

    async def signed_url(self, bucket, path, expires_s=300, base_url="") -> str:
        r = await self._req("POST", f"{self.base}/object/sign/{bucket}/{quote(_safe(path))}", json={"expiresIn": expires_s})
        signed = r.json().get("signedURL") or r.json().get("signedUrl")
        if not signed:
            raise ProviderError("Supabase did not return a signed URL")
        return self.base + signed if signed.startswith("/") else signed
