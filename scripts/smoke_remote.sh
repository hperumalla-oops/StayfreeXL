#!/usr/bin/env bash
# Smoke test a deployed instance:  scripts/smoke_remote.sh https://your-app.vercel.app
# With Supabase auth, set SMOKE_EMAIL / SMOKE_PASSWORD (a test account) and SUPABASE_URL / SUPABASE_ANON_KEY.
set -euo pipefail
BASE="${1:?usage: smoke_remote.sh <base-url>}"
BASE="${BASE%/}"

echo "==> /healthz";  curl -fsS "$BASE/healthz"; echo
echo "==> /status";   curl -fsS "$BASE/status"; echo
echo "==> main page"; curl -fsS "$BASE/" | grep -q "<title>" && echo ok

if [ -n "${SMOKE_EMAIL:-}" ]; then
  TOKEN=$(curl -fsS -X POST "${SUPABASE_URL%/}/auth/v1/token?grant_type=password" \
    -H "apikey: $SUPABASE_ANON_KEY" -H 'Content-Type: application/json' \
    -d "{\"email\":\"$SMOKE_EMAIL\",\"password\":\"$SMOKE_PASSWORD\"}" | sed -E 's/.*"access_token":"([^"]+)".*/\1/')
else
  TOKEN=$(curl -fsS -X POST "$BASE/auth/demo" | sed -E 's/.*"access_token":"([^"]+)".*/\1/')
fi
H="Authorization: Bearer $TOKEN"
CID=$(curl -fsS -X POST "$BASE/consultations" -H "$H" -H 'Content-Type: application/json' -d '{}' | sed -E 's/.*"id":"([^"]+)".*/\1/')
echo "==> consult $CID: running demo script"
python3 - "$BASE" "$TOKEN" "$CID" <<'PY'
import json, sys, urllib.request
base, token, cid = sys.argv[1:4]
def call(method, path, body=None):
    req = urllib.request.Request(base + path, method=method, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=90) as r:
        return json.loads(r.read())
script = call("GET", "/demo/script")
for t in script["turns"]:
    call("POST", f"/consultations/{cid}/text-turn", t)
rx = call("GET", f"/consultations/{cid}/prescription")
print("medicines:", [m["name_as_spoken"] for m in rx["structured"]["medicines"]])
print("flags:", [f["id"] for f in rx["flags"]])
assert rx["structured"]["medicines"], "no medicines extracted"
print("PASS")
PY
