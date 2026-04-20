#!/usr/bin/env bash
set -euo pipefail

TARGET_URL="${1:-https://example.com}"
OUTDIR="${TMPDIR:-/tmp}/dd-research-smoke"
mkdir -p "$OUTDIR"

cleanup() {
  if [[ -n "${TARGET_ID:-}" ]]; then
    curl -s "http://localhost:3456/close?target=${TARGET_ID}" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

echo "[1/5] Preflight"
bash ~/.codex/skills/web-access/scripts/check-deps.sh

echo "[2/5] Proxy health"
HEALTH_JSON="$(curl -s http://127.0.0.1:3456/health)"
python3 - "$HEALTH_JSON" <<'PY'
import json, sys
payload = json.loads(sys.argv[1])
if not payload.get("connected"):
    raise SystemExit("proxy is not connected to Chrome")
print("health: connected")
PY

echo "[3/5] Create background tab"
NEW_JSON="$(curl -s "http://localhost:3456/new?url=${TARGET_URL}")"
TARGET_ID="$(python3 -c 'import json,sys; print(json.loads(sys.stdin.read())["targetId"])' <<<"$NEW_JSON")"
echo "target_id: ${TARGET_ID}"

echo "[4/5] Read page title"
INFO_TITLE=""
EVAL_TITLE=""
for _ in 1 2 3 4 5; do
  INFO_JSON="$(curl -s "http://localhost:3456/info?target=${TARGET_ID}")"
  INFO_TITLE="$(python3 -c 'import json,sys; print(json.loads(sys.stdin.read()).get("title",""))' <<<"$INFO_JSON")"
  EVAL_JSON="$(curl -s -X POST "http://localhost:3456/eval?target=${TARGET_ID}" -d 'document.title')"
  EVAL_TITLE="$(python3 -c 'import json,sys; print(json.loads(sys.stdin.read()).get("value",""))' <<<"$EVAL_JSON")"
  if [[ -n "$INFO_TITLE" && -n "$EVAL_TITLE" ]]; then
    break
  fi
  sleep 1
done
if [[ -z "$INFO_TITLE" || -z "$EVAL_TITLE" ]]; then
  echo "failed to read page title"
  exit 1
fi
echo "info_title: ${INFO_TITLE}"
echo "eval_title: ${EVAL_TITLE}"

echo "[5/5] Capture screenshot"
STAMP="$(date +%Y%m%d-%H%M%S)"
SHOT_PATH="${OUTDIR}/smoke-${STAMP}.png"
curl -s "http://localhost:3456/screenshot?target=${TARGET_ID}&file=${SHOT_PATH}" >/dev/null
if [[ ! -s "$SHOT_PATH" ]]; then
  echo "screenshot was not created"
  exit 1
fi
echo "screenshot: ${SHOT_PATH}"

curl -s "http://localhost:3456/close?target=${TARGET_ID}" >/dev/null
TARGET_ID=""

echo "smoke-check: PASS"
