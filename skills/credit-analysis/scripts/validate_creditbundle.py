#!/usr/bin/env python3
"""Validate the source-fidelity invariants of a creditbundle v1 file."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def fail(message: str, errors: list[str]) -> None:
    errors.append(message)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    args = parser.parse_args()

    errors: list[str] = []
    try:
        data = json.loads(args.bundle.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"ERROR: cannot read JSON: {exc}")
        return 2

    required = {
        "bundle_version",
        "subject",
        "as_of",
        "unit_policy",
        "summary",
        "source_manifest",
    }
    missing = sorted(required - set(data))
    if missing:
        fail(f"missing root keys: {', '.join(missing)}", errors)

    if data.get("bundle_version") != "creditbundle.v1":
        fail("bundle_version must be creditbundle.v1", errors)

    subject = data.get("subject", {})
    if not isinstance(subject, dict) or not subject.get("legal_name"):
        fail("subject.legal_name is required", errors)

    for key in (
        "direct_unsettled",
        "credit_facilities",
        "other_borrower_responsibility",
        "guarantee_transaction_responsibility",
        "material_mismatches",
        "coverage_gaps",
        "source_manifest",
    ):
        if key in data and not isinstance(data[key], list):
            fail(f"{key} must be an array", errors)

    bank_ledger = data.get("bank_ledger", {})
    if bank_ledger and not isinstance(bank_ledger, dict):
        fail("bank_ledger must be an object", errors)
    for index, record in enumerate(bank_ledger.get("bank_summary", [])):
        if not isinstance(record, dict):
            fail(f"bank_ledger.bank_summary[{index}] must be an object", errors)
            continue
        quota = record.get("credit_quota", {})
        if isinstance(quota, dict) and quota.get("status") == "derived":
            fail(f"bank_summary[{index}] derives comprehensive quota", errors)
        if isinstance(quota, dict) and quota.get("status") == "reported" and quota.get("value") in (None, ""):
            fail(f"bank_summary[{index}] reports quota without a value", errors)

    for section in (
        "direct_unsettled",
        "credit_facilities",
        "other_borrower_responsibility",
        "guarantee_transaction_responsibility",
    ):
        for index, record in enumerate(data.get(section, [])):
            if not isinstance(record, dict):
                fail(f"{section}[{index}] must be an object", errors)
                continue
            if not record.get("record_id"):
                fail(f"{section}[{index}] missing record_id", errors)
            if not record.get("source_ref"):
                fail(f"{section}[{index}] missing source_ref", errors)

    for index, mismatch in enumerate(data.get("material_mismatches", [])):
        if mismatch.get("status") != "material_mismatch":
            fail(f"material_mismatches[{index}] must have status material_mismatch", errors)
        if not mismatch.get("verification_action"):
            fail(f"material_mismatches[{index}] missing verification_action", errors)

    if errors:
        print("creditbundle validation failed")
        for error in errors:
            print(f"- {error}")
        return 1

    print("creditbundle validation passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
