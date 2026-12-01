# Stayfree XL

Voice-first prescription assistant for government hospital OPDs in India. The doctor taps **Record** once.
The app transcribes the consult, fills the intake form from "Token 42, Ramesh Kumar, 50, male", detects the
patient's language (Kannada / Telugu / Hindi / English), and listens for **"Saathi, prescription"** … **"Saathi, done"**.
It then turns the dictation into a structured prescription, checks it, and prints two pages: an English doctor
copy and a patient copy in the patient's language.

> **This is a prototype.** Drug data and translations must be clinically and linguistically verified before
> use with real patients. Dose ranges in `data/drugs.csv` are placeholders (`clinically_reviewed=false`), and
> every Kannada/Telugu phrase in `data/phrases.csv` is a `draft` until a native speaker verifies it.
> When keys are set, audio and text are sent to OpenAI (and to Sarvam once it is enabled).

## One-command start

```bash
docker compose up
```

Open <http://localhost:3000>. You don't need a `.env` file or any keys. Without keys the app runs in **demo mode**:

| Feature | Without keys | With keys |
|---|---|---|
| Transcription | Segments upload; transcript reads `[transcription needs OPENAI_API_KEY]` | OpenAI `whisper-1` (language detection) and then `gpt-4o-transcribe` |
| Prescription extraction | Deterministic rule-based extractor | OpenAI Structured Outputs (`OPENAI_LLM_MODEL`) |
| Patient audio | Unavailable (the reason is shown) | OpenAI TTS `gpt-4o-mini-tts` |
| Auth | "Continue as demo doctor" | Supabase Auth |
| Storage | Local Docker volume `/data` | Supabase Storage (private buckets) |
| Speaker labels | ONNX model, committed to the repo, so always available | same |

In demo mode, use **▶ Run demo consult** or the text-turn box to run the full flow. The demo goes through intake,
Kannada detection, the confirm checkbox, the conversation, dictation, review, approval and print. The banner and
`GET /status` show which features are live.

## The guardrail: no machine translation on the patient copy

The patient copy is rendered **deterministically** (`app/domain/render.py`) from the approved structured
prescription and a static phrase library. The LLM only extracts structure. It never writes patient-facing text.

- Drug names are printed exactly as spoken. A transliteration is added only when the catalog marks it verified.
- Language-independent visuals: a sunrise/sun/sunset/moon dosing grid with digits, a pill→plate food icon,
  days in digits, and the follow-up date as `DD-MM-YYYY`.
- Advice is mapped to a closed set of library keys. For unmatched advice the doctor chooses **omit** or
  **print in English**.
- If any phrase used is `draft`, the patient page carries a **"DRAFT – translation not yet verified"** watermark,
  and approval needs an explicit acknowledgement.
- Patient audio is generated from the same rendered text that is printed.

## Flow and state machine

`created → intake → conversation → prescription → review → approved → printed` (plus `cancelled`).

- Wake phrases are fuzzy-matched and accepted **only from doctor-labelled turns**. Spelling and script variants
  of "saathi" are handled, and an utterance is split when the wake phrase falls mid-utterance.
- Tapping a turn flips its speaker label, and the mode logic re-runs over the whole consult.
- Validation flags: unknown drug (with the top 3 suggestions), fuzzy match, missing strength/schedule/duration,
  OD with no time of day, SOS without a maximum, duplicate drug, unmatched advice, and **red** out-of-range doses.
  Approve stays disabled while any red flag remains. Amber flags must each be acknowledged, and the
  acknowledgements are stored in `prescriptions.acknowledged_flags` and the audit log.
- Any edit creates a new version. Editing after approval sends the consult back to review for re-approval.
- `content_hash` = SHA-256 of the canonical structured JSON plus the rendered patient text. Its first 8 characters
  are printed as the reference.
- `GET /metrics/summary` reports the time from the start wake phrase to approval.

## Environment variables

Copy `.env.example` to `.env` and fill in only what you need. Every variable has a safe default in code.
Placeholder values such as `<openai-key>` and `change-me` are treated as unset.

| Variable | Purpose |
|---|---|
| `OPENAI_API_KEY` | Enables real STT, LLM extraction and TTS |
| `OPENAI_LLM_MODEL` | Required for LLM extraction. If unset, the status reads "model not set" and rule-based extraction is used |
| `OPENAI_STT_MODEL` / `OPENAI_STT_DETECT_MODEL` | Transcription models (defaults `gpt-4o-transcribe` / `whisper-1`) |
| `TTS_PROVIDER`, `OPENAI_TTS_MODEL`, `OPENAI_TTS_VOICE` | Patient audio |
| `STT_PROVIDER`, `PATIENT_STT_PROVIDER` | STT routing: `openai` (default) or `indicconformer` for patient turns after the language is confirmed |
| `INDIC_ASR_URL`, `INDIC_ASR_TOKEN` | Self-hosted IndicConformer service |
| `DATABASE_URL` | Postgres. Defaults to the compose `db` service |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY` | Enable Supabase Auth |
| `GUEST_LOGIN` | `true` (default) shows **Continue as guest doctor** even with Supabase on. All guests share one demo account and its consults |
| `SUPABASE_SERVICE_ROLE_KEY` | Enables Supabase Storage |
| `SUPABASE_JWT_SECRET` | Optional HS256 fallback. Tokens are normally verified through JWKS |
| `APP_SECRET` | Signs demo sessions and file links. Generated at startup if unset (sessions reset on restart) |
| `CRON_SECRET` | Bearer token for `/internal/*` |
| `PROVIDER_MODE` | `auto` (default) or `fake` (forces every fake provider, used in tests) |
| `DEPLOY_TARGET` | `docker` or `vercel`. On `vercel`: NullPool, no startup migrations, no job loop |
| `RUN_MIGRATIONS_ON_STARTUP`, `RUN_JOB_LOOP` | Default true in Docker, false on Vercel |
| `SPEAKER_MODEL_URL`, `SPEAKER_MODEL_SHA256` | Where the speaker model is downloaded from (once, into the temp folder) when `models/speaker.onnx` is not bundled, as on Vercel. The download must match the SHA-256 |
| `SPEAKER_DOCTOR_THRESHOLD`, `SPEAKER_PATIENT_THRESHOLD` | Cosine thresholds for speaker labels |
| `AUDIO_RETENTION_DAYS` | Raw audio segments are deleted after this many days (default 30) |
| `ADMIN_EMAILS` | Comma-separated admins (the demo doctor is admin in demo mode) |

## Database, migrations and seeding

- Schema: `db/migrations/0001_init.sql` (portable and idempotent). Future changes go in new numbered files.
- On startup, the app takes a Postgres advisory lock and applies any migration missing from `schema_migrations`.
  It then seeds the drug catalog, the phrase library and the demo doctor. Seeding never overwrites a
  `verified` phrase.
- To run them by hand: `python -m app.db.migrate` and `python -m app.db.seed` (both use `DATABASE_URL`).

## Supabase setup

1. Create a project. In the SQL editor, run `db/migrations/0001_init.sql`, then `db/supabase/0002_supabase.sql`.
   This adds the sign-up trigger that creates a `doctors` row, RLS policies, and the private buckets
   `audio-segments`, `enrollment` and `patient-audio`.
2. Seed from a laptop: `DATABASE_URL=<session pooler, port 5432> python -m app.db.seed`.
3. Auth → URL configuration: set the Site URL and redirect URLs to your deployment domain.
4. Set `SUPABASE_URL`, `SUPABASE_ANON_KEY` and `SUPABASE_SERVICE_ROLE_KEY`.
   The backend connects with the database password, which bypasses RLS, so every query filters by the doctor ID
   from the verified token.

## Vercel deployment

Vercel runs the FastAPI app through `api/index.py`, which imports `app.main:app`. The built frontend in `web/dist`
is served by Vercel's CDN, and every other path is rewritten to the function. Set Root Directory to `./` and the
Framework Preset to "Other".
`vercel.json` sets `maxDuration: 60`, 2 GB memory, `excludeFiles`, and two crons: `/internal/jobs/run` every
5 minutes and `/internal/cron/retention` daily. The 5-minute cron needs a Pro plan, because Hobby allows daily
crons only. Vercel Cron sends `Authorization: Bearer $CRON_SECRET` when `CRON_SECRET` is set.

Project env vars: `DEPLOY_TARGET=vercel`, `RUN_MIGRATIONS_ON_STARTUP=false`, `RUN_JOB_LOOP=false`,
`DATABASE_URL` (Supabase **transaction pooler**, port 6543; the asyncpg statement cache is disabled automatically),
`SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `OPENAI_API_KEY`, `OPENAI_LLM_MODEL`,
`APP_SECRET`, `CRON_SECRET`. Storage must be Supabase on Vercel.

The server dependencies (`requirements.txt`) include no torch, transformers or SpeechBrain. CI fails the build if
the installed function exceeds 400 MB. After deploying, run `scripts/smoke_remote.sh https://<your-app>.vercel.app`.

## Audio pipeline

- **Browser:** `@ricky0123/vad-web` (Silero VAD, loaded from a CDN) with about 600 ms of trailing silence.
  Segments under 0.4 s are discarded and segments are force-split at 25 s. Each segment is encoded as 16 kHz
  16-bit WAV and goes through an ordered upload queue with retries. A failed segment shows "failed, tap to retry";
  nothing is silently dropped.
- **Server** (`POST /consultations/{id}/utterances`): enforces `seq` order (409 with `expected_seq`) and returns
  the stored result for a repeated `seq`. It then stores the audio, labels the speaker, runs STT, filters
  hallucinations, applies the mode logic, intake extraction and language detection, and returns the events.
  A failed STT is stored, queued as a retry job, and can be retried from the UI.
- **Speaker verification:** WeSpeaker ResNet34 (VoxCeleb) in ONNX (`models/speaker.onnx`, 26 MB) on CPU
  `onnxruntime`, with Kaldi-style fbank features in numpy. The file comes from the sherpa-onnx speaker-recognition
  release. WeSpeaker is Apache-2.0; the VoxCeleb-trained weights are CC BY 4.0. Confirm the licence before
  commercial use.
- **Enrollment:** record 3 clips of about 10 s each in the profile panel.

### Tuning speaker thresholds

```bash
python scripts/calibrate_speaker.py recordings/    # files named doctor_*.wav, patient_*.wav
```

The script prints each file's similarity to the enrolled profile and per-group min, mean and max. Put
`SPEAKER_DOCTOR_THRESHOLD` below the lowest doctor score and `SPEAKER_PATIENT_THRESHOLD` above the highest
patient score.

## Optional: IndicConformer (patient turns)

`services/indic-asr/` is a small FastAPI wrapper around `ai4bharat/indic-conformer-600m-multilingual`. The model
is gated and needs `HF_TOKEN`. The service is not part of the default compose services:

```bash
HF_TOKEN=... docker compose --profile indic up
# then in .env: PATIENT_STT_PROVIDER=indicconformer  INDIC_ASR_URL=http://indic-asr:8001
```

It is used only for patient turns **after** the patient confirms their language, because it does no language
detection.

## Web app (frontend/)

The doctor-facing app is React + Vite + TypeScript in `frontend/`. It builds to `web/dist`, which FastAPI serves
at `/`. `docker compose up` builds it in a Node stage, and Vercel builds it with `buildCommand` in `vercel.json`.
For local development:

```bash
cd frontend && npm ci
npm run dev      # http://localhost:5173, proxies the API to the backend on :3000
npm run build    # writes ../web/dist
```

Every editable field is a plain `<input>`, `<select>` or `<textarea>`, so doctors can dictate edits with Wispr Flow.

## Tests

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
docker run -d -p 55432:5432 -e POSTGRES_USER=stayfree -e POSTGRES_PASSWORD=stayfree -e POSTGRES_DB=stayfree_test postgres:16
pytest -q                          # golden dictation tests, domain, speaker, end-to-end API (fake providers)
bash scripts/check_submission.sh   # docker compose up with no .env, checks /, /healthz, /status, demo consult
python scripts/smoke_real.py       # one real dictation through OpenAI (needs keys)
```

## API

`/healthz`, `/readyz` and `/status` are public. `POST /auth/demo` is available in demo mode only.
`GET/PUT /me` · `POST/GET /voice-profile` · `POST/GET /consultations` · `GET/PATCH /consultations/{id}` ·
`POST /consultations/{id}/text-turn` · `POST /consultations/{id}/utterances` (+ `/{uid}/retry`, `/{uid}/speaker`) ·
`POST /consultations/{id}/end-dictation` · `GET/PATCH /consultations/{id}/prescription` · `POST …/prescription/approve` ·
`GET /consultations/{id}/print` · `GET /consultations/{id}/patient-audio` · `GET /metrics/summary` ·
`POST /internal/jobs/run`, `POST /internal/cron/retention` (bearer `CRON_SECRET`) ·
admin: `POST /admin/phrases/import`, `POST /admin/phrases/{key}/{language}/verify`, `POST /admin/drugs/import`.

## Not built yet

- Milestone 10: Sarvam STT/TTS. The routing for `STT_PROVIDER=sarvam` / `TTS_PROVIDER=sarvam` exists and
  currently falls back with a status message.
- Milestone 11: the WER comparison script.
