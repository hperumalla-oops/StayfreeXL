"""Job table for retries and housekeeping (claimed with FOR UPDATE SKIP LOCKED)."""
from __future__ import annotations

import datetime as dt

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Job


async def enqueue(session: AsyncSession, kind: str, payload: dict, delay_s: int = 5, max_attempts: int = 5) -> None:
    session.add(Job(kind=kind, payload=payload, status="queued", max_attempts=max_attempts,
                    run_after=dt.datetime.now(dt.timezone.utc) + dt.timedelta(seconds=delay_s)))


CLAIM_SQL = text("""
UPDATE jobs SET status = 'running', attempts = attempts + 1, updated_at = now()
WHERE id IN (
  SELECT id FROM jobs
  WHERE (status = 'queued' AND run_after <= now())
     OR (status = 'running' AND updated_at < now() - interval '10 minutes')
  ORDER BY run_after
  FOR UPDATE SKIP LOCKED
  LIMIT :limit
)
RETURNING id, kind, payload, attempts, max_attempts
""")


async def claim(session: AsyncSession, limit: int) -> list[dict]:
    rows = (await session.execute(CLAIM_SQL, {"limit": limit})).mappings().all()
    await session.commit()
    return [dict(r) for r in rows]


async def finish(session: AsyncSession, job_id: int, ok: bool, error: str | None, attempts: int, max_attempts: int) -> None:
    if ok:
        await session.execute(text("UPDATE jobs SET status='done', last_error=NULL, updated_at=now() WHERE id=:id"), {"id": job_id})
    else:
        failed = attempts >= max_attempts
        backoff = min(3600, 15 * (2 ** max(0, attempts - 1)))
        await session.execute(text("""
            UPDATE jobs SET status=:st, last_error=:err, updated_at=now(),
                   run_after = now() + make_interval(secs => :backoff)
            WHERE id=:id"""), {"st": "failed" if failed else "queued", "err": (error or "")[:2000], "id": job_id, "backoff": float(backoff)})
    await session.commit()
