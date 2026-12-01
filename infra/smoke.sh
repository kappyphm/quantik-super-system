#!/usr/bin/env bash
# End-to-end smoke test through the public gateway (user path).
# Usage: infra/smoke.sh [base_url]   (default http://localhost:8080)
# Env: DEMO_CODE (default demo), SMOKE_SYMBOL (default FPT),
#      SMOKE_ANALYSIS_TIMEOUT (seconds, default 180)
set -euo pipefail
BASE="${1:-http://localhost:8080}"
DEMO_CODE="${DEMO_CODE:-demo}"
SYMBOL="${SMOKE_SYMBOL:-FPT}"
TIMEOUT="${SMOKE_ANALYSIS_TIMEOUT:-180}"

step() { printf '\n== %s ==\n' "$1"; }
json_get() { python3 -c "import json,sys; d=json.load(sys.stdin); print(eval(sys.argv[1]))" "$1"; }

step "health ready via gateway"
for svc in identity screening analysis; do
  curl -fsS "$BASE/api/$svc/health/ready"; echo
done

step "web home via gateway"
curl -fsS "$BASE/" -o /tmp/quantik-smoke-home.html && head -c 200 /tmp/quantik-smoke-home.html; echo

step "demo login + me + plans"
TOKEN=$(curl -fsS -X POST "$BASE/api/identity/api/v1/auth/demo/exchange" \
  -H 'Content-Type: application/json' -d "{\"code\":\"$DEMO_CODE\"}" | json_get "d['access_token']")
curl -fsS "$BASE/api/identity/api/v1/me" -H "Authorization: Bearer $TOKEN" | json_get "d['account']['email'] + ' plan=' + d['plan']['code']"
curl -fsS "$BASE/api/identity/api/v1/plans" | json_get "','.join(p['code'] for p in d['plans'])"

step "create order + payos link (stub accepted when PayOS unset)"
ORDER_ID=$(curl -fsS -X POST "$BASE/api/identity/api/v1/orders" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"plan_code":"pro"}' | json_get "d['id']")
curl -fsS -X POST "$BASE/api/identity/api/v1/orders/$ORDER_ID/payos-link" \
  -H "Authorization: Bearer $TOKEN" | json_get "d['status']"

step "screening latest"
curl -fsS "$BASE/api/screening/api/v1/screenings/latest" | json_get "'run=' + str(d['run'])[:120]"

step "analysis job for $SYMBOL (poll up to ${TIMEOUT}s)"
JOB_ID=$(curl -fsS -X POST "$BASE/api/analysis/api/v1/analyses" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d "{\"symbol\":\"$SYMBOL\"}" | json_get "d['job_id']")
echo "job=$JOB_ID"
DEADLINE=$((SECONDS + TIMEOUT))
while true; do
  STATUS=$(curl -fsS "$BASE/api/analysis/api/v1/analyses/$JOB_ID" \
    -H "Authorization: Bearer $TOKEN" | json_get "d['status']")
  echo "status=$STATUS"
  case "$STATUS" in
    SUCCEEDED) break ;;
    FAILED)
      BODY=$(curl -fsS "$BASE/api/analysis/api/v1/analyses/$JOB_ID" -H "Authorization: Bearer $TOKEN")
      echo "$BODY"
      if echo "$BODY" | grep -q "VNSTOCK_AUTH_FAILED"; then
        echo "SMOKE BLOCKED: DNSE credentials rejected by provider (VNSTOCK_AUTH_FAILED). Renew DNSE API keys / re-run vnstock auth, then re-run smoke."
        exit 2
      fi
      echo "SMOKE FAILED: analysis job FAILED"; exit 1 ;;
  esac
  if [ "$SECONDS" -ge "$DEADLINE" ]; then echo "SMOKE FAILED: timeout"; exit 1; fi
  sleep 5
done

echo; echo "SMOKE OK base=$BASE symbol=$SYMBOL"
