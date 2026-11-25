#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEFAULT_OCR_DIR="${LEASE_PROJECT_SCAN_OCR_DIR:-/Users/vamlevord/.codex/ocr}"
REGISTRY_PATH="${1:-$DEFAULT_OCR_DIR/ocr_capability_registry.json}"
HISTORY_DIR="${LEASE_PROJECT_SCAN_OCR_HISTORY_DIR:-$DEFAULT_OCR_DIR/healthcheck-history}"
LATEST_REPORT="${LEASE_PROJECT_SCAN_OCR_LATEST_REPORT:-$DEFAULT_OCR_DIR/healthcheck-latest.md}"

mkdir -p "$(dirname "$REGISTRY_PATH")" "$HISTORY_DIR"

python3 "$SCRIPT_DIR/ocr_healthcheck.py" \
  --mode full \
  --write "$REGISTRY_PATH" \
  --history-dir "$HISTORY_DIR" \
  --latest-report "$LATEST_REPORT" \
  --print-json
