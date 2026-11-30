"""Load reference data (drug catalog, phrase library) from the database."""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import DrugRow, PhraseRow
from app.domain.drugs import Drug, DrugCatalog
from app.domain.render import Phrase, PhraseLibrary


def _f(v) -> float | None:
    return float(v) if v is not None else None


async def load_catalog(session: AsyncSession) -> DrugCatalog:
    rows = (await session.execute(select(DrugRow))).scalars().all()
    return DrugCatalog([
        Drug(id=r.id, generic_name=r.generic_name, brand_names=list(r.brand_names or []), form=r.form, unit=r.unit,
             strengths=[float(s) for s in (r.strengths or [])], max_single_dose=_f(r.max_single_dose),
             max_daily_dose=_f(r.max_daily_dose), transliterations=dict(r.transliterations or {}),
             transliteration_verified=r.transliteration_verified, clinically_reviewed=r.clinically_reviewed)
        for r in rows
    ])


async def load_phrases(session: AsyncSession) -> PhraseLibrary:
    rows = (await session.execute(select(PhraseRow))).scalars().all()
    return PhraseLibrary([
        Phrase(key=r.key, language=r.language, category=r.category, slots=r.slots,
               english_canonical=r.english_canonical, text=r.text, status=r.status)
        for r in rows
    ])
