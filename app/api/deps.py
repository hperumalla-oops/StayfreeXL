from __future__ import annotations

import hmac
import uuid
from collections.abc import AsyncIterator

import structlog
from fastapi import Depends, Header, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Doctor
from app.providers.auth import DEMO_DOCTOR_ID
from app.providers.base import AuthError
from app.services.context import Ctx


async def get_session(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessionmaker() as session:
        yield session


def _bearer(authorization: str | None) -> str | None:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


async def get_ctx(
    request: Request,
    session: AsyncSession = Depends(get_session),
    authorization: str | None = Header(default=None),
    token: str | None = Query(default=None, description="Session token (for links opened in a new tab)"),
) -> Ctx:
    raw = _bearer(authorization) or token
    if not raw:
        raise HTTPException(401, "Not signed in")
    providers = request.app.state.providers
    settings = request.app.state.settings
    try:
        user = await providers.auth.verify(raw)
    except AuthError as e:
        raise HTTPException(401, str(e)) from e
    doctor = await session.get(Doctor, uuid.UUID(user.id))
    if doctor is None:
        # Normally created by the Supabase sign-up trigger; create it here if the trigger is missing.
        doctor = Doctor(id=uuid.UUID(user.id), email=user.email, name=user.name)
        session.add(doctor)
        await session.flush()
    is_admin = (user.email or "").lower() in settings.admin_emails or (
        providers.auth.mode == "demo" and str(doctor.id) == DEMO_DOCTOR_ID)
    if is_admin and not doctor.is_admin:
        doctor.is_admin = True
    structlog.contextvars.bind_contextvars(doctor_id=str(doctor.id))
    return Ctx(settings=settings, providers=providers, session=session, doctor=doctor,
               base_url=str(request.base_url).rstrip("/"))


async def admin_ctx(ctx: Ctx = Depends(get_ctx)) -> Ctx:
    if not ctx.doctor.is_admin:
        raise HTTPException(403, "Admin only")
    return ctx


async def cron_auth(request: Request, authorization: str | None = Header(default=None)) -> None:
    secret = request.app.state.settings.key("CRON_SECRET")
    if not secret:
        raise HTTPException(503, "CRON_SECRET not set")
    got = _bearer(authorization) or ""
    if not hmac.compare_digest(got, secret):
        raise HTTPException(401, "Bad cron secret")
