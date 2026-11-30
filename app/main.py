"""FastAPI application (same app for Docker and Vercel)."""
from __future__ import annotations

import asyncio
import contextlib
import time
import uuid
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import install_error_handlers, router
from app.config import ROOT_DIR, get_settings
from app.db.engine import dispose_engine, get_sessionmaker
from app.logging import configure_logging, log
from app.providers import build_providers
from app.services.reference import load_catalog

settings = get_settings()
configure_logging(settings.LOG_LEVEL)
sessionmaker = get_sessionmaker(settings)


async def _catalog_loader():
    async with sessionmaker() as s:
        return await load_catalog(s)


providers = build_providers(settings, _catalog_loader)


async def _migrate_and_seed() -> bool:
    from app.db.migrate import run_migrations
    from app.db.seed import seed_all

    try:
        applied = await run_migrations(settings)
        async with sessionmaker() as s:
            await seed_all(s)
        log.info("startup_db_ready", applied=applied)
        return True
    except Exception as e:  # noqa: BLE001
        log.warning("startup_db_failed", error=f"{type(e).__name__}: {e}"[:300])
        return False


async def _retry_db_in_background() -> None:
    for attempt in range(1, 30):
        await asyncio.sleep(min(2 * attempt, 15))
        if await _migrate_and_seed():
            return
    log.error("startup_db_gave_up: the app is running but the database is not ready")


async def _job_loop() -> None:
    from app.services.runner import run_jobs, run_retention

    last_retention = 0.0
    while True:
        try:
            await run_jobs(sessionmaker, settings, providers, limit=10)
            if time.time() - last_retention > 24 * 3600:
                await run_retention(sessionmaker, settings, providers)
                last_retention = time.time()
        except Exception as e:  # noqa: BLE001
            log.warning("job_loop_error", error=str(e)[:300])
        await asyncio.sleep(30)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if settings.generated_secret:
        log.warning("APP_SECRET not set: generated a random one for this process (sessions reset on restart).")
    tasks = []
    if settings.run_migrations and not await _migrate_and_seed():
        tasks.append(asyncio.create_task(_retry_db_in_background()))
    if settings.run_job_loop:
        tasks.append(asyncio.create_task(_job_loop()))
    log.info("startup", app=settings.APP_NAME, deploy_target=settings.DEPLOY_TARGET, auth=providers.auth.mode,
             messages=providers.messages)
    yield
    for t in tasks:
        t.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await t
    await dispose_engine()


app = FastAPI(title=settings.APP_NAME, lifespan=lifespan)
app.state.settings = settings
app.state.providers = providers
app.state.sessionmaker = sessionmaker


@app.middleware("http")
async def request_context(request: Request, call_next):
    structlog.contextvars.clear_contextvars()
    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
    cid = None
    parts = request.url.path.split("/")
    if len(parts) > 2 and parts[1] == "consultations":
        cid = parts[2]
    structlog.contextvars.bind_contextvars(request_id=rid, consultation_id=cid)
    t0 = time.perf_counter()
    response = await call_next(request)
    response.headers["x-request-id"] = rid
    if request.url.path not in ("/healthz",):
        log.info("request", method=request.method, path=request.url.path, status=response.status_code,
                 ms=round((time.perf_counter() - t0) * 1000))
    return response


install_error_handlers(app)
app.include_router(router)
app.mount("/static", StaticFiles(directory=str(ROOT_DIR / "app" / "static")), name="static")

_INDEX = ROOT_DIR / "web" / "index.html"


@app.get("/", response_class=HTMLResponse, include_in_schema=False)
async def index():
    html = _INDEX.read_text(encoding="utf-8").replace("{{APP_NAME}}", settings.APP_NAME)
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})
