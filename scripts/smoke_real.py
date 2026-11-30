"""Run one real dictation end to end against the configured providers (needs OPENAI_API_KEY + OPENAI_LLM_MODEL).

    python scripts/smoke_real.py [path/to/dictation.wav]

Without a WAV it synthesises the demo dictation with OpenAI TTS first, then transcribes it, extracts
the prescription with Structured Outputs, validates and renders the Kannada patient copy.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.db.seed import DATA_DIR, parse_drugs_csv, parse_phrases_csv  # noqa: E402
from app.domain.drugs import Drug, DrugCatalog  # noqa: E402
from app.domain.render import Phrase, PhraseLibrary  # noqa: E402
from app.providers import build_providers  # noqa: E402
from app.services.prescriptions import build  # noqa: E402

DICTATION = ("BP 140 by 90. Start Amlo 5 OD after breakfast, Metformin 500 BD after food for 30 days. "
             "Avoid salt, walk daily. Review after two weeks.")


def load_local():
    drugs = [Drug(id=r["id"], generic_name=r["generic_name"], brand_names=json.loads(r["brand_names"]), form=r["form"],
                  unit=r["unit"], strengths=json.loads(r["strengths"]), max_single_dose=r["max_single_dose"],
                  max_daily_dose=r["max_daily_dose"], transliterations=json.loads(r["transliterations"]))
             for r in parse_drugs_csv((DATA_DIR / "drugs.csv").read_text(encoding="utf-8"))]
    phrases = [Phrase(**r) for r in parse_phrases_csv((DATA_DIR / "phrases.csv").read_text(encoding="utf-8"))]
    return DrugCatalog(drugs), PhraseLibrary(phrases)


async def main() -> None:
    s = get_settings()
    catalog, phrases = load_local()

    async def loader():
        return catalog

    p = build_providers(s, loader)
    print("providers:", {k: (v.name, v.real) for k, v in p.info.items()})
    if not p.stt.real:
        sys.exit("OPENAI_API_KEY not set")
    if len(sys.argv) > 1:
        wav = Path(sys.argv[1]).read_bytes()
    else:
        print("synthesising demo dictation with TTS…")
        resp = await p.tts.client.audio.speech.create(model=s.OPENAI_TTS_MODEL, voice=s.OPENAI_TTS_VOICE,
                                                      input=DICTATION, response_format="wav")
        wav = resp.content
    stt = await p.stt.transcribe(wav, prompt="Saathi, prescription. Amlo, Metformin, Dolo, Pan-D.", detect=True)
    print("transcript:", stt.text, "| language:", stt.language, "| conf:", stt.confidence)
    rx = await p.llm.extract_prescription(stt.text, advice_keys=phrases.advice_keys(),
                                          drug_hints=[b for d in catalog.drugs.values() for b in d.brand_names])
    out = build(rx, catalog=catalog, phrases=phrases, language="kn", on_date=dt.date.today(), normalize=True)
    print(json.dumps(out["structured"], indent=2, ensure_ascii=False))
    print("flags:", [(f["severity"], f["message"]) for f in out["flags"]])
    print("patient copy:\n" + out["patient_text"])


if __name__ == "__main__":
    asyncio.run(main())
