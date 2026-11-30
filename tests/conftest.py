from __future__ import annotations

import os
import tempfile

import pytest

TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql://stayfree:stayfree@localhost:55432/stayfree_test")
os.environ.update({
    "DATABASE_URL": TEST_DB,
    "PROVIDER_MODE": "fake",
    "RUN_JOB_LOOP": "false",
    "RUN_MIGRATIONS_ON_STARTUP": "false",
    "CRON_SECRET": "test-cron",
    "APP_SECRET": "test-secret",
    "LOCAL_STORAGE_DIR": tempfile.mkdtemp(prefix="stayfree-test-"),
    "LOG_LEVEL": "WARNING",
})


def _db_available() -> bool:
    import asyncio

    import asyncpg

    async def probe():
        conn = await asyncpg.connect(TEST_DB, timeout=3)
        await conn.close()

    try:
        asyncio.run(probe())
        return True
    except Exception:  # noqa: BLE001
        return False


DB_OK = _db_available()


@pytest.fixture(scope="session")
async def app():
    if not DB_OK:
        pytest.skip(f"Test database not reachable at {TEST_DB}")
    import asyncpg

    conn = await asyncpg.connect(TEST_DB)
    await conn.execute("DROP SCHEMA public CASCADE; CREATE SCHEMA public;")
    await conn.close()
    from app.db.migrate import run_migrations
    from app.db.seed import seed_all
    from app.main import app as fastapi_app, sessionmaker, settings

    await run_migrations(settings)
    await run_migrations(settings)  # idempotent
    async with sessionmaker() as s:
        await seed_all(s)
        await seed_all(s)  # idempotent
    yield fastapi_app


@pytest.fixture(scope="session")
async def client(app):
    import httpx

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture(scope="session")
async def auth(client):
    r = await client.post("/auth/demo")
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}
