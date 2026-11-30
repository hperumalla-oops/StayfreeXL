"""Startup migration runner: applies db/migrations/*.sql in filename order under an advisory lock.

Run manually with:  python -m app.db.migrate   (uses DATABASE_URL)
"""
from __future__ import annotations

import asyncio

import asyncpg

from app.config import ROOT_DIR, Settings, get_settings
from app.db.engine import asyncpg_connect_kwargs, split_url
from app.logging import configure_logging, log

MIGRATIONS_DIR = ROOT_DIR / "db" / "migrations"
LOCK_ID = 727_431_001  # arbitrary constant for pg_advisory_lock


async def connect(settings: Settings) -> asyncpg.Connection:
    dsn, ssl = split_url(settings.DATABASE_URL)
    return await asyncpg.connect(dsn, timeout=15, **asyncpg_connect_kwargs(ssl))


async def run_migrations(settings: Settings | None = None) -> list[str]:
    settings = settings or get_settings()
    conn = await connect(settings)
    applied_now: list[str] = []
    try:
        await conn.execute("SELECT pg_advisory_lock($1)", LOCK_ID)
        try:
            await conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations (filename text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
            )
            done = {r["filename"] for r in await conn.fetch("SELECT filename FROM schema_migrations")}
            for f in sorted(MIGRATIONS_DIR.glob("*.sql")):
                if f.name in done:
                    continue
                sql = f.read_text(encoding="utf-8")
                async with conn.transaction():
                    await conn.execute(sql)
                    await conn.execute("INSERT INTO schema_migrations (filename) VALUES ($1) ON CONFLICT DO NOTHING", f.name)
                applied_now.append(f.name)
                log.info("migration_applied", file=f.name)
        finally:
            await conn.execute("SELECT pg_advisory_unlock($1)", LOCK_ID)
    finally:
        await conn.close()
    return applied_now


if __name__ == "__main__":
    configure_logging()
    print(asyncio.run(run_migrations()))
