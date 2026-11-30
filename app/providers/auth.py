"""Auth: Supabase JWT verification (JWKS, HS256 fallback) or signed demo session tokens."""
from __future__ import annotations

import asyncio
import time

import jwt

from app.providers.base import AuthError, AuthProvider, AuthUser

DEMO_DOCTOR_ID = "00000000-0000-4000-8000-000000000001"
DEMO_DOCTOR_EMAIL = "demo.doctor@stayfree.local"


class DemoAuth(AuthProvider):
    mode = "demo"

    def __init__(self, secret: str):
        self.secret = secret

    def issue(self, ttl_s: int = 12 * 3600) -> str:
        now = int(time.time())
        return jwt.encode({"sub": DEMO_DOCTOR_ID, "email": DEMO_DOCTOR_EMAIL, "iat": now, "exp": now + ttl_s,
                           "aud": "stayfree-demo"}, self.secret, algorithm="HS256")

    async def verify(self, token: str) -> AuthUser:
        try:
            claims = jwt.decode(token, self.secret, algorithms=["HS256"], audience="stayfree-demo")
        except jwt.PyJWTError as e:
            raise AuthError(f"Invalid session: {e}") from e
        return AuthUser(id=claims["sub"], email=claims.get("email"), name="Demo Doctor")


class SupabaseAuth(AuthProvider):
    mode = "supabase"

    def __init__(self, url: str, jwt_secret: str = "", guest: DemoAuth | None = None):
        self.url = url.rstrip("/")
        self.jwt_secret = jwt_secret
        self.guest = guest  # accepts guest-doctor sessions alongside Supabase ones
        self._jwks = jwt.PyJWKClient(f"{self.url}/auth/v1/.well-known/jwks.json", cache_keys=True, lifespan=3600)

    def _verify_sync(self, token: str) -> dict:
        header = jwt.get_unverified_header(token)
        alg = header.get("alg", "")
        if alg == "HS256":
            if not self.jwt_secret:
                raise AuthError("Token signed with HS256 but SUPABASE_JWT_SECRET is not set")
            return jwt.decode(token, self.jwt_secret, algorithms=["HS256"], audience="authenticated")
        key = self._jwks.get_signing_key_from_jwt(token)
        return jwt.decode(token, key.key, algorithms=["ES256", "RS256", "EdDSA"], audience="authenticated")

    async def verify(self, token: str) -> AuthUser:
        if self.guest is not None:
            try:
                aud = jwt.decode(token, options={"verify_signature": False}).get("aud")
            except jwt.PyJWTError as e:
                raise AuthError(f"Invalid session: {e}") from e
            if aud == "stayfree-demo":
                return await self.guest.verify(token)
        try:
            claims = await asyncio.to_thread(self._verify_sync, token)
        except AuthError:
            raise
        except Exception as e:  # noqa: BLE001
            raise AuthError(f"Invalid Supabase token: {e}") from e
        meta = claims.get("user_metadata") or {}
        return AuthUser(id=claims["sub"], email=claims.get("email"), name=meta.get("name"))
