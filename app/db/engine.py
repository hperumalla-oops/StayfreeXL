"""Async SQLAlchemy engine, created once per process. Works with Supabase's transaction pooler."""
from __future__ import annotations

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.config import Settings

_engine: AsyncEngine | None = None
_sessionmaker: async_sessionmaker[AsyncSession] | None = None


def split_url(url: str) -> tuple[str, str | None]:
    """Return (asyncpg DSN without libpq-only params, ssl mode)."""
    parts = urlsplit(url)
    scheme = parts.scheme.split("+")[0]
    if scheme == "postgres":
        scheme = "postgresql"
    query = dict(parse_qsl(parts.query))
    ssl = query.pop("sslmode", None) or query.pop("ssl", None)
    return urlunsplit((scheme, parts.netloc, parts.path, urlencode(query), parts.fragment)), ssl


def asyncpg_connect_kwargs(ssl: str | None) -> dict:
    kw: dict = {"statement_cache_size": 0}
    if ssl and ssl not in ("disable", "allow", "prefer"):
        kw["ssl"] = "require"
    return kw


def get_engine(settings: Settings) -> AsyncEngine:
    global _engine, _sessionmaker
    if _engine is None:
        dsn, ssl = split_url(settings.DATABASE_URL)
        url = dsn.replace("postgresql://", "postgresql+asyncpg://", 1)
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}prepared_statement_cache_size=0"
        connect_args = asyncpg_connect_kwargs(ssl)
        # Unique prepared statement names keep pgbouncer / Supavisor transaction mode happy.
        connect_args["prepared_statement_name_func"] = lambda: f"__asyncpg_{uuid4()}__"
        kwargs: dict = {"connect_args": connect_args, "pool_pre_ping": True}
        if settings.is_vercel:
            kwargs["poolclass"] = NullPool
        else:
            kwargs.update(pool_size=5, max_overflow=5, pool_recycle=300)
        _engine = create_async_engine(url, **kwargs)
        _sessionmaker = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


def get_sessionmaker(settings: Settings) -> async_sessionmaker[AsyncSession]:
    get_engine(settings)
    assert _sessionmaker is not None
    return _sessionmaker


async def dispose_engine() -> None:
    global _engine, _sessionmaker
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _sessionmaker = None
