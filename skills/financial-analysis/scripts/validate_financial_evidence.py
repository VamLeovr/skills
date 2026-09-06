#!/usr/bin/env python3
"""Validate the minimal financial evidence contract."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    args = parser.parse_args()
    try:
        data = json.loads(args.bundle.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"ERROR: cannot read JSON: {exc}")
        return 2

    errors: list[str] = []
    for key in ("bundle_version", "subject", "periods", "sources"):
        if key not in data:
            errors.append(f"missing root key: {key}")
    if data.get("bundle_version") != "financial-evidence.v1":
        errors.append("bundle_version must be financial-evidence.v1")
    subject = data.get("subject", {})
    if not isinstance(subject, dict) or not subject.get("name") or not subject.get("scope"):
        errors.append("subject.name and subject.scope are required")
    if not isinstance(data.get("periods", []), list):
        errors.append("periods must be an array")
    if not isinstance(data.get("sources", []), list):
        errors.append("sources must be an array")

    for index, period in enumerate(data.get("periods", [])):
        if not isinstance(period, dict):
            errors.append(f"periods[{index}] must be an object")
            continue
        if not period.get("as_of"):
            errors.append(f"periods[{index}] missing as_of")
        if period.get("audit_status") not in {"audited", "unaudited", "reported", "unknown"}:
            errors.append(f"periods[{index}] has invalid audit_status")

    for index, result in enumerate(data.get("challenge_results", [])):
        if not isinstance(result, dict):
            errors.append(f"challenge_results[{index}] must be an object")
            continue
        if result.get("status") not in {"match", "material_mismatch", "unavailable"}:
            errors.append(f"challenge_results[{index}] has invalid status")
        if result.get("status") == "material_mismatch" and not result.get("verification_action"):
            errors.append(f"challenge_results[{index}] missing verification_action")

    if errors:
        print("financial evidence validation failed")
        for error in errors:
            print(f"- {error}")
        return 1
    print("financial evidence validation passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
