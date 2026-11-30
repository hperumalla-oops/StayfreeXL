from __future__ import annotations

import json

from app.config import ROOT_DIR
from app.db.seed import parse_drugs_csv, parse_phrases_csv
from app.domain.drugs import Drug, DrugCatalog
from app.domain.render import Phrase, PhraseLibrary


def catalog() -> DrugCatalog:
    rows = parse_drugs_csv((ROOT_DIR / "data" / "drugs.csv").read_text(encoding="utf-8"))
    return DrugCatalog([
        Drug(id=r["id"], generic_name=r["generic_name"], brand_names=json.loads(r["brand_names"]), form=r["form"],
             unit=r["unit"], strengths=json.loads(r["strengths"]), max_single_dose=r["max_single_dose"],
             max_daily_dose=r["max_daily_dose"], transliterations=json.loads(r["transliterations"]),
             transliteration_verified=r["transliteration_verified"], clinically_reviewed=r["clinically_reviewed"])
        for r in rows
    ])


def phrases() -> PhraseLibrary:
    rows = parse_phrases_csv((ROOT_DIR / "data" / "phrases.csv").read_text(encoding="utf-8"))
    return PhraseLibrary([Phrase(**r) for r in rows])
