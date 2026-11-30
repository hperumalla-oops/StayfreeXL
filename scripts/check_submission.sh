#!/usr/bin/env bash
# Submission smoke test: builds and starts with NO .env, checks the main screen and demo mode, tears down.
set -euo pipefail
cd "$(dirname "$0")/.."

PROJECT=stayfree-check
BASE=http://localhost:3000
APP_NAME="Stayfree XL"
MOVED_ENV=""

cleanup() {
  docker compose -p "$PROJECT" down -v --remove-orphans >/dev/null 2>&1 || true
  if [ -n "$MOVED_ENV" ]; then mv "$MOVED_ENV" .env; fi
}
trap cleanup EXIT

if [ -f .env ]; then MOVED_ENV=".env.check-backup"; mv .env "$MOVED_ENV"; echo "Temporarily moved .env aside"; fi

echo "==> docker compose up -d --build (no .env)"
docker compose -p "$PROJECT" up -d --build

echo "==> waiting for /healthz"
for i in $(seq 1 90); do
  if curl -fsS "$BASE/healthz" >/dev/null 2>&1; then break; fi
  sleep 2
  if [ "$i" = 90 ]; then echo "FAIL: /healthz never came up"; docker compose -p "$PROJECT" logs api | tail -50; exit 1; fi
done
echo "    ok"

echo "==> GET / shows the app"
curl -fsS "$BASE/" | grep -q "$APP_NAME" || { echo "FAIL: main page missing '$APP_NAME'"; exit 1; }
echo "    ok"

echo "==> waiting for /readyz (migrations + seed)"
for i in $(seq 1 30); do
  if curl -fsS "$BASE/readyz" >/dev/null 2>&1; then break; fi
  sleep 2
  if [ "$i" = 30 ]; then echo "FAIL: /readyz"; exit 1; fi
done
echo "    ok"

echo "==> GET /status reports demo mode"
STATUS=$(curl -fsS "$BASE/status")
echo "$STATUS" | grep -q '"demo_mode":true' || { echo "FAIL: not in demo mode: $STATUS"; exit 1; }
echo "    ok"

echo "==> demo consult through the API"
TOKEN=$(curl -fsS -X POST "$BASE/auth/demo" | sed -E 's/.*"access_token":"([^"]+)".*/\1/')
CID=$(curl -fsS -X POST "$BASE/consultations" -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d '{}' | sed -E 's/.*"id":"([^"]+)".*/\1/')
turn() { curl -fsS -X POST "$BASE/consultations/$CID/text-turn" -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d "$1" >/dev/null; }
turn '{"speaker":"doctor","text":"Token 42, Ramesh Kumar, 50, male."}'
turn '{"speaker":"doctor","text":"Saathi, prescription."}'
turn '{"speaker":"doctor","text":"Metformin 500 BD after food for 30 days."}'
turn '{"speaker":"doctor","text":"Saathi, done."}'
curl -fsS "$BASE/consultations/$CID/prescription" -H "Authorization: Bearer $TOKEN" | grep -q 'Metformin 500' || { echo "FAIL: prescription"; exit 1; }
echo "    ok"

echo "PASS: submission check"
