"""Server-rendered two-page print view (doctor copy in English + patient copy)."""
from __future__ import annotations

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from app.config import ROOT_DIR
from app.domain.render import SUPPORTED_LANGUAGES
from app.domain.schema import Prescription

_env = Environment(loader=FileSystemLoader(str(ROOT_DIR / "app" / "templates")),
                   autoescape=select_autoescape(["html"]))

FOOD_EN = {"before": "Before food", "after": "After food", "with": "With food", "any": "Any time", "unspecified": "—"}


def qr_svg(data: str) -> Markup:
    import qrcode
    import qrcode.image.svg

    img = qrcode.make(data, image_factory=qrcode.image.svg.SvgPathImage, box_size=8, border=2)
    svg = img.to_string(encoding="unicode")
    if svg.startswith("<?xml"):
        svg = svg.split("?>", 1)[1]
    return Markup(svg)


def render_print(*, settings, doctor, consultation, row, catalog, audio_url: str | None, preview: bool) -> str:
    rx = Prescription.model_validate(row.structured)
    meds = []
    for m in rx.medicines:
        d = catalog.get(m.catalog_id)
        meds.append({"m": m, "generic": d.generic_name if d else None, "food": FOOD_EN.get(m.food, m.food)})
    advice_en = []
    for a in rx.advice:
        advice_en.append({"text": a.raw_text, "key": a.library_key, "mode": a.patient_copy})
    render = row.patient_render or {}
    tmpl = _env.get_template("print.html")
    return tmpl.render(
        app_name=settings.APP_NAME, doctor=doctor, c=consultation, row=row, rx=rx, meds=meds, advice_en=advice_en,
        render=render, language_name=SUPPORTED_LANGUAGES.get(row.patient_language or "en", row.patient_language),
        qr=qr_svg(audio_url) if audio_url else None, preview=preview,
        draft=row.has_draft_phrases, ref=(row.content_hash or "")[:8],
        approved_at=row.approved_at.astimezone().strftime("%d-%m-%Y %H:%M") if row.approved_at else None,
        date=(row.approved_at or row.created_at).strftime("%d-%m-%Y") if (row.approved_at or row.created_at) else "",
        follow_up_date=rx.follow_up.date.strftime("%d-%m-%Y") if rx.follow_up and rx.follow_up.date else None,
        lang=row.patient_language or "en",
    )
