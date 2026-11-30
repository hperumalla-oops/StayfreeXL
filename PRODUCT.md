# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Government hospital OPD doctors in India who see a very high volume of patients. They work on one shared laptop or tablet on the consultation desk, with the patient sitting right next to them. The doctor runs the screen. The patient touches it once, to confirm their language with a single large checkbox.

They need screens that read at a glance, take few steps, and make errors hard to commit. Every extra click or ambiguous state costs time across dozens of consults a day, and a mistake ends up on a patient's prescription.

Secondary audiences:
- **Patients** (often elderly or low-literacy, speaking Kannada or Telugu; Hindi and English are also supported) receive the printed patient copy and the patient audio.
- **Native-speaker reviewers** verify the phrase library through the admin endpoints.

## Product Purpose

Stayfree XL listens to the whole consult from one Record tap. It does four things:
1. Fills the intake form from the doctor's first words.
2. Detects the patient's language.
3. Turns the doctor's fast, code-mixed dictation ("Saathi, prescription … Saathi, done") into a structured, validated prescription.
4. Prints an English doctor copy and a patient copy in the patient's language.

**Current success:** hackathon judges run `docker compose up` with no keys, open http://localhost:3000, and understand and complete the demo consult within minutes. The demo runs from intake through language detection, dictation, review, approval and print.

Pilot success (later, not yet measured) is dictation-to-approval time (`GET /metrics/summary`) and safe, correct prescriptions.

## Positioning

**No machine translation ever writes patient-facing text.** The doctor usually cannot read Kannada or Telugu script, so the patient copy is rendered deterministically:
- Every phrase comes from a static, verifiable phrase library.
- Drug names are printed exactly as the doctor said them.
- Language-independent visuals (dosing-icon grid, digits, food icons, dates) let the doctor check the copy without reading the script.

The LLM only extracts structure. Deterministic code validates everything it returns.

## Operating Context

- **The room:** a busy OPD room with background noise, one shared device, and a doctor speaking a mix of English, Hindi and the patient's language.
- **Turn labels:** the doctor enrolls their voice once. Every turn is labelled doctor, patient or unknown, and one tap fixes a wrong label.
- **Voice commands:** "Saathi, prescription" starts dictation and "Saathi, done" (or Stop) ends it.
- **Review and approval:** the doctor reviews the result as an editable table with red and amber flags. Red flags block approval. Each amber flag needs an explicit acknowledgement.
- **Paper:** two A4 pages print, and the doctor signs the paper. The app also stores a digital approval record.
- **Demo mode:** without keys, the "Run demo consult" button and the typed-turn box drive the full flow.

## Capabilities and Constraints

- **Stack:** React + Vite + TypeScript app in `frontend/`, built to static files in `web/dist/` and served by FastAPI.
  - Every editable field uses plain `<input>` and `<textarea>` elements, so doctors can also dictate edits with Wispr Flow.
  - The print view is server-rendered Jinja2 (`app/templates/print.html`) using bundled Noto Sans, Noto Sans Kannada and Noto Sans Telugu, so printing works offline.
- **Deployment:** runs in Docker for the judges and on Vercel for production.
  - The page must load and work with no keys, showing clear "key not set" messages instead of failing.
  - Microphone use needs HTTPS or localhost.
- **Consult flow:** `created → intake → conversation → prescription → review → approved → printed` (plus `cancelled`).
- **Terminology:**
  - Token: the patient's file number.
  - OD / BD / TDS / QID / HS / SOS: standard Indian prescription shorthand for dosing frequency.
  - Red / amber flags: blocking errors / warnings that need acknowledgement.
  - Draft phrases: translations not yet verified.
- **Draft watermark:** every phrase in the library is currently `draft`, so every patient copy prints with the "DRAFT – translation not yet verified" watermark.
- **Undecided:** visual direction for the doctor-facing UI. The current page was deliberately built "passable, not pretty".

## Brand Commitments

- The product name is **Stayfree XL**. It lives in the `APP_NAME` config value.
- **"Saathi"** (companion) is the assistant's persona and voice, not only the wake word.

## Evidence on Hand

- Demo consult script: `data/demo_consult.json` (Kannada-speaking patient, hypertension plus diabetes).
- Drug catalog: `data/drugs.csv` (~40 drugs; clinical dose ranges are placeholders).
- Phrase library: `data/phrases.csv` (Kannada and Telugu drafts).
- No real pilot data, testimonials, metrics or clinical validation exist yet. Do not fabricate any.

## Product Principles

1. **Safety over speed, but never slow.** Every shortcut must keep the doctor in control of what reaches the patient. Validation is visible and never silent.
2. **Glanceable and low-error.** One primary action at a time. The current mode is always obvious, and states can't be misread across a desk.
3. **The doctor can verify what they can't read.** Patient-facing output is deterministic and checkable through icons, digits and English canonical text.
4. **Works with nothing configured.** Demo mode is a first-class experience, not an error state.
5. **Voice first, touch to correct.** Speech drives the flow. One tap fixes it.

## Accessibility & Inclusion

- **Patient copy** (print and audio): big type, icons over text, and digits that low-literacy and elderly patients can use. Dosing timing and food instructions must work without reading.
- **Doctor screen:** must be legible and operable at arm's length on a shared laptop or tablet, with large touch targets for one-tap corrections. The patient-facing language checkbox must be large and unmistakable.
