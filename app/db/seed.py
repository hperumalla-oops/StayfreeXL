"""Idempotent seeding of reference data (drug catalog, phrase library, demo doctor).

Run manually with:  python -m app.db.seed   (uses DATABASE_URL)
Never overwrites a phrase whose status is already 'verified'.
"""
from __future__ import annotations

import asyncio
import csv
import io
import json

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import ROOT_DIR, get_settings
from app.logging import configure_logging, log
from app.providers.auth import DEMO_DOCTOR_EMAIL, DEMO_DOCTOR_ID

DATA_DIR = ROOT_DIR / "data"


def _bool(v: str | None) -> bool:
    return str(v or "").strip().lower() in ("1", "true", "yes", "y")


def _num(v: str | None) -> float | None:
    v = (v or "").strip()
    return float(v) if v else None


def _translit(v: str | None, lang: str, acc: dict) -> None:
    for pair in (v or "").split("|"):
        if "=" in pair:
            brand, t = pair.split("=", 1)
            acc.setdefault(brand.strip(), {})[lang] = t.strip()


def parse_drugs_csv(content: str) -> list[dict]:
    rows = []
    for r in csv.DictReader(io.StringIO(content)):
        if not (r.get("id") or "").strip():
            continue
        translit: dict = {}
        _translit(r.get("translit_kn"), "kn", translit)
        _translit(r.get("translit_te"), "te", translit)
        rows.append({
            "id": r["id"].strip(),
            "generic_name": r["generic_name"].strip(),
            "brand_names": json.dumps([b.strip() for b in (r.get("brand_names") or "").split("|") if b.strip()]),
            "form": (r.get("form") or "").strip() or None,
            "unit": (r.get("unit") or "mg").strip() or "mg",
            "strengths": json.dumps([float(s) for s in (r.get("strengths") or "").split("|") if s.strip()]),
            "max_single_dose": _num(r.get("max_single_dose")),
            "max_daily_dose": _num(r.get("max_daily_dose")),
            "transliterations": json.dumps(translit, ensure_ascii=False),
            "transliteration_verified": _bool(r.get("transliteration_verified")),
            "clinically_reviewed": _bool(r.get("clinically_reviewed")),
        })
    return rows


def parse_phrases_csv(content: str) -> list[dict]:
    rows = []
    for r in csv.DictReader(io.StringIO(content)):
        if not (r.get("key") or "").strip():
            continue
        status = (r.get("status") or "draft").strip().lower()
        rows.append({
            "key": r["key"].strip(), "language": r["language"].strip(), "category": (r.get("category") or "").strip(),
            "slots": (r.get("slots") or "").strip(), "english_canonical": r["english_canonical"].strip(),
            "text": r["text"].strip(), "status": status if status in ("draft", "verified") else "draft",
        })
    return rows


UPSERT_DRUG = text("""
INSERT INTO drugs (id, generic_name, brand_names, form, unit, strengths, max_single_dose, max_daily_dose,
                   transliterations, transliteration_verified, clinically_reviewed, updated_at)
VALUES (:id, :generic_name, CAST(:brand_names AS jsonb), :form, :unit, CAST(:strengths AS jsonb), :max_single_dose,
        :max_daily_dose, CAST(:transliterations AS jsonb), :transliteration_verified, :clinically_reviewed, now())
ON CONFLICT (id) DO UPDATE SET generic_name = EXCLUDED.generic_name, brand_names = EXCLUDED.brand_names,
  form = EXCLUDED.form, unit = EXCLUDED.unit, strengths = EXCLUDED.strengths,
  max_single_dose = EXCLUDED.max_single_dose, max_daily_dose = EXCLUDED.max_daily_dose,
  transliterations = EXCLUDED.transliterations,
  transliteration_verified = drugs.transliteration_verified OR EXCLUDED.transliteration_verified,
  clinically_reviewed = drugs.clinically_reviewed OR EXCLUDED.clinically_reviewed, updated_at = now()
""")

UPSERT_PHRASE = text("""
INSERT INTO phrases (key, language, category, slots, english_canonical, text, status, updated_at)
VALUES (:key, :language, :category, :slots, :english_canonical, :text, :status, now())
ON CONFLICT (key, language) DO UPDATE SET category = EXCLUDED.category, slots = EXCLUDED.slots,
  english_canonical = EXCLUDED.english_canonical, text = EXCLUDED.text, status = EXCLUDED.status, updated_at = now()
WHERE phrases.status <> 'verified'
""")


async def upsert_drugs(session: AsyncSession, rows: list[dict]) -> int:
    for r in rows:
        await session.execute(UPSERT_DRUG, r)
    return len(rows)


async def upsert_phrases(session: AsyncSession, rows: list[dict]) -> int:
    n = 0
    for r in rows:
        res = await session.execute(UPSERT_PHRASE, r)
        n += res.rowcount or 0
    return n


async def seed_all(session: AsyncSession) -> dict:
    drugs = parse_drugs_csv((DATA_DIR / "drugs.csv").read_text(encoding="utf-8"))
    phrases = parse_phrases_csv((DATA_DIR / "phrases.csv").read_text(encoding="utf-8"))
    nd = await upsert_drugs(session, drugs)
    np_ = await upsert_phrases(session, phrases)
    await session.execute(text("""
        INSERT INTO doctors (id, email, name, registration_number, hospital, department, is_admin)
        VALUES (CAST(:id AS uuid), :email, 'Dr. Demo Doctor', 'KMC-DEMO-0001', 'District Government Hospital',
                'General Medicine OPD', true)
        ON CONFLICT (id) DO NOTHING
    """), {"id": DEMO_DOCTOR_ID, "email": DEMO_DOCTOR_EMAIL})
    await session.commit()
    result = {"drugs": nd, "phrases_upserted": np_, "phrases_total": len(phrases)}
    log.info("seeded", **result)
    return result


async def _main() -> None:
    from app.db.engine import dispose_engine, get_sessionmaker

    sm = get_sessionmaker(get_settings())
    async with sm() as s:
        print(await seed_all(s))
    await dispose_engine()


if __name__ == "__main__":
    configure_logging()
    asyncio.run(_main())
