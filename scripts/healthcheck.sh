#!/usr/bin/env bash
# Post-deploy health check. Fails (and the freeze stage should hold the line)
# if the app does not answer 200 on /health.
set -euo pipefail
URL="${AURA_HEALTH_URL:-http://127.0.0.1:8000/health}"
TRIES="${AURA_HEALTH_TRIES:-20}"
SLEEP="${AURA_HEALTH_SLEEP:-3}"

if [[ "${AURA_FREEZE:-}" == "1" || "${AURA_FREEZE:-}" == "true" ]]; then
  echo "aura. freeze: AURA_FREEZE is set. Holding the line; not promoting this ship."
  exit 3
fi

echo "health check: ${URL}"
for i in $(seq 1 "$TRIES"); do
  if curl -fsS "$URL" | python3 -c 'import sys,json; d=json.load(sys.stdin); raise SystemExit(0 if d.get("status")=="ok" else 1)'; then
    echo "health check: ok (try ${i})"
    exit 0
  fi
  echo "health check: not ready (try ${i}/${TRIES})"
  sleep "$SLEEP"
done
echo "health check: failed after ${TRIES} tries — freeze the line, do not update the baseline."
exit 2
