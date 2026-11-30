---
version: 1
slug: "frontend-src-app-tsx"
primary_target: "frontend/src/App.tsx"
related_targets: ["web/index.html"]
---

# Consult screen (main app, served at /)

Scope: the doctor-facing single-page app (login, consult, review/approve). Visitor mode: Operate.
Audience: high-volume OPD doctor at a shared laptop/tablet, patient beside them; judges running the keyless demo.
Task: record a consult, watch it become a structured prescription, verify, approve, print. Hero moment: the live consult.
Constraints: light theme (bright OPD rooms); nothing playful; plain <input>/<textarea> for Wispr Flow; works with no keys; React + Vite + TS, built to static files served by FastAPI.
Craft bar: Stripe Dashboard (user-named).
Unresolved: none.

## Direction contract

THESIS: The category standard, played straight at Stripe-Dashboard craft: a calm clinical workspace where the live consult is the centre column and state is never ambiguous. It refuses decoration, metaphor and dashboard KPI clutter.

OWN-WORLD: White surfaces on a cool slate-50 ground, slate-900 ink, one deep teal accent (#0E7490 family) for primary actions and selection; doctor turns teal-tinted, patient turns slate-neutral with a green language chip; red/amber only for flags and recording. Inter for UI with Noto Sans Kannada/Telugu for scripts; 1px slate-200 hairlines, 12px card radius, quiet shadows.

STORY: The doctor sees who is in front of them, presses one Record button, watches turns land and the mode advance, says "Saathi, done", then reviews flagged lines, approves and prints. Judges understand all of it within one demo run.

FIRST VIEWPORT: Left rail (240px): product name, New patient, recent consults, voice profile. Centre: consult header (token, patient, mode stepper) over the live transcript card. Right column (400px): intake card, patient language confirm with a large checkbox, and the primary Record/Stop button. Review replaces centre+right when ready. As built, the right column orders Record first, then language, then intake: Record is the one action the doctor takes, while intake fills itself from dictation and is only checked. Below 1180px the columns merge into one stack (Record, transcript, language, intake). Below 860px the rail becomes a slide-over menu behind a top bar, and the stepper becomes a compact "n/5 Mode" indicator.

FORM: canon (category standard, chosen by the user over the roll); seed:2e5370e5199d03f4.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
