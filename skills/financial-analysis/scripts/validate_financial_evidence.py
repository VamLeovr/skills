#!/usr/bin/env python3
"""Validate financial evidence contract and optional --strict-reconcile anti-drift gate."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

SCOPE_ALIASES = {"consolidated": "consolidated", "group": "consolidated", "parent_standalone": "parent_standalone", "single_entity": "parent_standalone", "standalone": "parent_standalone", "parent": "parent_standalone"}
VALID_SUMMARY = {"pass", "pass_with_coverage_gaps", "pass_with_warnings", "hard_fail", "upstream_creditbundle_fail"}
VALID_VERDICTS = {"pass", "attention", "material_attention", "unavailable"}
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")


def is_strict_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def compute_input_sha256(raw_tree: Dict[str, Any]) -> str:
    norm = copy.deepcopy(raw_tree)
    norm.pop("reconciliation", None)
    for key in ("ratios", "risk_signals", "challenge_results"):
        items = norm.get(key)
        filtered = [x for x in items if not (isinstance(x, dict) and x.get("generated_by") == "reconcile_statements")] if isinstance(items, list) else []
        if filtered:
            norm[key] = filtered
        else:
            norm.pop(key, None)
    return hashlib.sha256(json.dumps(norm, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def resolve_period_id(period: Dict[str, Any], default_scope: str) -> str:
    pid = period.get("period_id")
    if isinstance(pid, str) and pid.strip():
        return pid.strip()
    as_of = str(period.get("as_of") or "").strip()[:10]
    rs = str(period.get("scope") or default_scope or "consolidated").strip().lower()
    return f"{as_of}_{SCOPE_ALIASES.get(rs, rs)}"


def _nonempty_str(v: Any) -> bool:
    return isinstance(v, str) and bool(v.strip())


def _nonempty_str_list(v: Any) -> bool:
    return isinstance(v, list) and bool(v) and all(_nonempty_str(x) for x in v)


def _list_or_err(data: Dict[str, Any], key: str, errors: List[str], prefix: str = "") -> List[Any]:
    val = data.get(key)
    if isinstance(val, list):
        return val
    if key in data:
        errors.append(f"{prefix}{key} must be an array")
    return []


def validate_strict_reconcile(data: Dict[str, Any], errors: List[str]) -> None:
    rec = data.get("reconciliation")
    if not isinstance(rec, dict):
        errors.append("strict-reconcile: missing reconciliation object")
        return
    if not _nonempty_str(rec.get("engine_version")):
        errors.append("strict-reconcile: reconciliation.engine_version must be non-empty string")
    st = rec.get("summary_status")
    if st not in VALID_SUMMARY:
        errors.append(f"strict-reconcile: invalid summary_status: {st!r}")
    sha = rec.get("input_sha256")
    if not isinstance(sha, str) or not HEX64_RE.match(sha):
        errors.append("strict-reconcile: input_sha256 must be 64-char lowercase hex")
    elif sha != compute_input_sha256(data):
        errors.append("strict-reconcile: input_sha256 mismatch (input data drifted after reconciliation)")

    ec, hf, uf = rec.get("executed_checks"), rec.get("hard_fails"), rec.get("upstream_creditbundle_fails")
    if not is_strict_int(ec) or ec <= 0:
        errors.append("strict-reconcile: executed_checks must be strict int > 0")
    if not is_strict_int(hf) or hf < 0:
        errors.append("strict-reconcile: hard_fails must be strict int >= 0")
    if not is_strict_int(uf) or uf < 0:
        errors.append("strict-reconcile: upstream_creditbundle_fails must be strict int >= 0")

    hids = rec.get("hard_fail_check_ids")
    if not isinstance(hids, list) or not all(_nonempty_str(x) for x in hids):
        errors.append("strict-reconcile: hard_fail_check_ids must be list of non-empty strings")
    elif is_strict_int(hf) and len(hids) != hf:
        errors.append("strict-reconcile: len(hard_fail_check_ids) must equal hard_fails")

    bs03 = rec.get("periods_with_bs03")
    if not isinstance(bs03, list) or not all(isinstance(x, str) for x in bs03):
        errors.append("strict-reconcile: periods_with_bs03 must be list of strings")
    else:
        subj = data.get("subject")
        ds = str((subj if isinstance(subj, dict) else {}).get("scope") or "consolidated")
        periods_raw = data.get("periods")
        exp = {resolve_period_id(p, ds) for p in periods_raw if isinstance(p, dict)} if isinstance(periods_raw, list) else set()
        if not exp or (exp - set(bs03)):
            errors.append(f"strict-reconcile: periods_with_bs03 missing periods: {sorted(exp - set(bs03))}")

    if is_strict_int(hf) and is_strict_int(uf) and st in VALID_SUMMARY:
        if (hf > 0 and st != "hard_fail") or (hf == 0 and uf > 0 and st != "upstream_creditbundle_fail") or (hf == 0 and uf == 0 and st in ("hard_fail", "upstream_creditbundle_fail")):
            errors.append("strict-reconcile: summary_status inconsistent with fail counts")
    if is_strict_int(uf) and uf > 0:
        errors.append("strict-reconcile: upstream_creditbundle_fails > 0 cannot be waived")

    if is_strict_int(hf) and hf > 0:
        waivers = rec.get("defect_waivers")
        if not isinstance(waivers, list) or not waivers:
            errors.append("strict-reconcile: hard_fails > 0 requires non-empty defect_waivers")
        else:
            covered: set[str] = set()
            for i, w in enumerate(waivers):
                if not isinstance(w, dict) or not _nonempty_str_list(w.get("check_ids")) or not _nonempty_str(w.get("reason")) or not _nonempty_str_list(w.get("refs")):
                    errors.append(f"strict-reconcile: defect_waivers[{i}] requires non-empty check_ids[], reason, refs[]")
                else:
                    covered.update(w["check_ids"])
            if isinstance(hids, list) and (set(hids) - covered):
                errors.append(f"strict-reconcile: uncovered hard_fail_check_ids: {sorted(set(hids) - covered)}")

    for i, res in enumerate(_list_or_err(data, "challenge_results", errors, "strict-reconcile: ")):
        if isinstance(res, dict) and res.get("status") == "material_mismatch":
            if not _nonempty_str(res.get("as_of")) or not _nonempty_str_list(res.get("source_refs")):
                errors.append(f"strict-reconcile: challenge_results[{i}] requires as_of and non-empty source_refs")
    for i, sig in enumerate(_list_or_err(data, "risk_signals", errors, "strict-reconcile: ")):
        if not isinstance(sig, dict) or not _nonempty_str(sig.get("signal_id")) or not _nonempty_str(sig.get("rule")) or sig.get("verdict") not in VALID_VERDICTS or not _nonempty_str(sig.get("follow_up")):
            errors.append(f"strict-reconcile: risk_signals[{i}] missing required fields or invalid verdict")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--strict-reconcile", action="store_true")
    args = parser.parse_args()
    try:
        data = json.loads(args.bundle.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"ERROR: cannot read JSON: {exc}")
        return 2

    errors: List[str] = []
    if not isinstance(data, dict):
        print("financial evidence validation failed\n- root must be a JSON object")
        return 1
    for key in ("bundle_version", "subject", "periods", "sources"):
        if key not in data:
            errors.append(f"missing root key: {key}")
    if data.get("bundle_version") != "financial-evidence.v1":
        errors.append("bundle_version must be financial-evidence.v1")
    subj = data.get("subject", {})
    if not isinstance(subj, dict) or not subj.get("name") or not subj.get("scope"):
        errors.append("subject.name and subject.scope are required")
    for key in ("periods", "sources", "challenge_results", "risk_signals", "ratios"):
        if key in data and not isinstance(data[key], list):
            errors.append(f"{key} must be an array")
    for idx, p in enumerate(data.get("periods") if isinstance(data.get("periods"), list) else []):
        if not isinstance(p, dict):
            errors.append(f"periods[{idx}] must be an object")
            continue
        if not p.get("as_of"):
            errors.append(f"periods[{idx}] missing as_of")
        if p.get("audit_status") not in {"audited", "unaudited", "reported", "unknown"}:
            errors.append(f"periods[{idx}] has invalid audit_status")
    for idx, res in enumerate(data.get("challenge_results") if isinstance(data.get("challenge_results"), list) else []):
        if not isinstance(res, dict):
            errors.append(f"challenge_results[{idx}] must be an object")
            continue
        if res.get("status") not in {"match", "material_mismatch", "unavailable"}:
            errors.append(f"challenge_results[{idx}] has invalid status")
        if res.get("status") == "material_mismatch" and not res.get("verification_action"):
            errors.append(f"challenge_results[{idx}] missing verification_action")
    if args.strict_reconcile:
        validate_strict_reconcile(data, errors)
    if errors:
        print("financial evidence validation failed")
        for err in errors:
            print(f"- {err}")
        return 1
    print("financial evidence validation passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
