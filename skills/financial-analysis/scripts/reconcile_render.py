#!/usr/bin/env python3
"""Render reconciliation reports (JSON/MD/CSV), compute canonical input_sha256, and enrich bundle idempotently."""

from __future__ import annotations

import copy
import csv
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, List

from reconcile_catalog import ENGINE_VERSION

CSV_COLUMNS = [
    "period", "scope", "group", "check_id", "check_name", "formula",
    "actual", "expected", "difference", "tolerance", "status", "source", "notes",
]

HARD_FAIL_STATUSES = {"fail"}
UPSTREAM_FAIL_STATUSES = {"upstream_fail"}


def compute_input_sha256(raw_tree: Dict[str, Any]) -> str:
    norm = copy.deepcopy(raw_tree)
    norm.pop("reconciliation", None)
    for key in ("ratios", "risk_signals", "challenge_results"):
        items = norm.get(key)
        if isinstance(items, list):
            filtered = [
                x for x in items
                if not (isinstance(x, dict) and x.get("generated_by") == "reconcile_statements")
            ]
            if filtered:
                norm[key] = filtered
            else:
                norm.pop(key, None)
        else:
            norm.pop(key, None)
    payload = json.dumps(norm, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def build_summary(
    checks: List[Dict[str, Any]],
    coverage_gaps: List[Dict[str, Any]],
    has_partial_extraction: bool,
    periods_with_bs03: List[str],
) -> Dict[str, Any]:
    non_exec = {"skipped_missing_data", "skipped_cross_date", "skipped_subject_mismatch", "not_applicable"}
    hard_fail_ids: List[str] = []
    upstream_fails = 0
    passed = warned = mat_mis = scope_div = cov_lim = skipped = na = executed = 0
    intra = inter = 0

    for c in checks:
        st = c["status"]
        grp = c["group"]
        if grp == "G1-A":
            intra += 1
        elif grp == "G1-B":
            inter += 1
        if st not in non_exec:
            executed += 1
        if st in ("pass", "pass_with_restatement_note"):
            passed += 1
        elif st == "warn":
            warned += 1
        elif st == "material_mismatch":
            mat_mis += 1
        elif st == "scope_divergence_observed":
            scope_div += 1
        elif st == "coverage_limited_diff":
            cov_lim += 1
        elif st == "fail":
            sub_key = c.get("diagnostics", {}).get("sub_key")
            hid = f"{c['period']}:{c['check_id']}:{sub_key}" if sub_key else f"{c['period']}:{c['check_id']}"
            hard_fail_ids.append(hid)
        elif st == "upstream_fail":
            upstream_fails += 1
        elif st == "not_applicable":
            na += 1
        else:
            skipped += 1

    hard_fails = len(hard_fail_ids)
    if hard_fails > 0:
        summary_status = "hard_fail"
    elif upstream_fails > 0:
        summary_status = "upstream_creditbundle_fail"
    elif warned > 0 or mat_mis > 0 or scope_div > 0 or cov_lim > 0:
        summary_status = "pass_with_warnings"
    elif len(coverage_gaps) > 0 or has_partial_extraction:
        summary_status = "pass_with_coverage_gaps"
    else:
        summary_status = "pass"

    return {
        "summary_status": summary_status,
        "total_checks": len(checks),
        "executed_checks": executed,
        "intra_statement_checks": intra,
        "inter_statement_checks": inter,
        "passed": passed,
        "warned": warned,
        "material_mismatches": mat_mis,
        "scope_divergences": scope_div,
        "coverage_limited": cov_lim,
        "hard_fails": hard_fails,
        "hard_fail_check_ids": hard_fail_ids,
        "upstream_creditbundle_fails": upstream_fails,
        "skipped": skipped,
        "not_applicable": na,
        "periods_with_bs03": periods_with_bs03,
    }


def _md_table(headers: List[str], rows: List[List[str]]) -> List[str]:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    for row in rows:
        safe = [str(cell).replace("|", "\\|").replace("\n", " ") for cell in row]
        lines.append("| " + " | ".join(safe) + " |")
    return lines


def render_markdown(report: Dict[str, Any]) -> str:
    s = report["summary"]
    st = s["summary_status"]
    if st == "hard_fail":
        badge = "BLOCKED_BY_HARD_FAIL"
    elif st == "upstream_creditbundle_fail":
        badge = "BLOCKED_BY_UPSTREAM_CREDITBUNDLE"
    else:
        badge = "GO"

    lines: List[str] = [
        f"# 确定性财务勾稽报告（{badge}）",
        "",
        f"- **引擎版本**：`{report['engine_version']}`",
        f"- **汇总状态**：`{st}` | **总检查**：{s['total_checks']}（执行 {s['executed_checks']}，表内 {s['intra_statement_checks']}，跨表 {s['inter_statement_checks']}）",
        f"- **结果统计**：pass={s['passed']}，warn={s['warned']}，material_mismatch={s['material_mismatches']}，scope_divergence={s['scope_divergences']}，coverage_limited={s['coverage_limited']}，hard_fail={s['hard_fails']}，upstream_fail={s['upstream_creditbundle_fails']}",
        "",
    ]

    blockers = [c for c in report["checks"] if c["status"] in ("fail", "upstream_fail")]
    if blockers:
        lines.append("## 阻断清单（Hard Fail / Upstream Fail）")
        rows = []
        for c in blockers:
            diag = c.get("diagnostics") or {}
            diag_txt = diag.get("code", "")
            if diag.get("suspected_scale_errors"):
                diag_txt += " " + "; ".join(f"{h['account']}({h['direction']}x{h['factor']})" for h in diag["suspected_scale_errors"])
            if diag.get("swap_hypothesis"):
                diag_txt += f" [{diag['swap_hypothesis']}]"
            if diag.get("flipped_keys"):
                diag_txt += f" flipped={diag['flipped_keys']}"
            rows.append([c["period"], c["check_id"], c["check_name"], c["status"], str(c["difference"] or ""), (c["notes"] + " " + diag_txt).strip()])
        lines.extend(_md_table(["期间", "Check ID", "检查项", "状态", "差额(元)", "说明与诊断"], rows))
        lines.append("")

    def add_group_section(title: str, groups: set[str]) -> None:
        sub = [c for c in report["checks"] if c["group"] in groups]
        if not sub:
            return
        lines.append(f"## {title}")
        rows = [[c["period"], c["scope"], c["check_id"], c["check_name"], str(c["actual"] or "-"), str(c["expected"] or "-"), str(c["difference"] or "-"), c["status"], c["notes"]] for c in sub]
        lines.extend(_md_table(["期间", "口径", "Check ID", "检查项", "实际值", "期望值", "差额", "状态", "备注"], rows))
        lines.append("")

    add_group_section("G1-A 报表内稽核底表", {"G1-A"})
    add_group_section("G1-B 三表/四表联动稽核底表", {"G1-B"})
    add_group_section("G2 跨期衔接与列头倒置诊断", {"G2"})
    add_group_section("G3 附注明细与前五大校核", {"G3"})
    add_group_section("G4 合并 vs 单体边界拆解", {"G4"})

    chal_diff = [c for c in report["checks"] if c["group"] in ("G5", "G6") and c["status"] in ("material_mismatch", "scope_divergence_observed", "coverage_limited_diff", "upstream_fail")]
    if chal_diff:
        lines.append("## 财务-征信/授信/流水差异表")
        rows = [[c["period"], c["check_id"], c["check_name"], str(c["actual"] or "-"), str(c["expected"] or "-"), str(c["difference"] or "-"), c["status"], c["notes"]] for c in chal_diff]
        lines.extend(_md_table(["期间", "Check ID", "核对项", "财报值", "外部值", "差额", "状态", "说明"], rows))
        lines.append("")

    if report["ratios"]:
        lines.append("## 核心财务比率（G7）")
        rows = [[r["period_id"], r["name"], str(r["value"] if r["value"] is not None else "N/A"), r["status"], r.get("basis", "")] for r in report["ratios"]]
        lines.extend(_md_table(["期间", "指标", "数值", "状态", "口径说明"], rows))
        lines.append("")

    if report["risk_signals"]:
        lines.append("## Minesweeper 量化初筛信号")
        rows = [[r["period_id"], r["signal_id"], r["rule"], r["verdict"], r.get("trigger", ""), r.get("follow_up", "")] for r in report["risk_signals"]]
        lines.extend(_md_table(["期间", "信号 ID", "规则", "结论", "触发说明", "核查动作"], rows))
        lines.append("")

    if report["coverage_gaps"]:
        lines.append("## 覆盖缺口清单（Coverage Gaps）")
        rows = [[g.get("period", ""), g.get("check_id", ""), g.get("reason", "")] for g in report["coverage_gaps"]]
        lines.extend(_md_table(["期间", "检查项", "缺失原因"], rows))
        lines.append("")

    chal_match = [c for c in report["checks"] if c["group"] in ("G5", "G6") and c["status"] == "pass"]
    if chal_match:
        lines.append("## 附录：一致核对记录（Match）")
        rows = [[c["period"], c["check_id"], c["check_name"], str(c["actual"] or "-"), str(c["expected"] or "-"), c["notes"]] for c in chal_match]
        lines.extend(_md_table(["期间", "Check ID", "核对项", "财报值", "外部值", "备注"], rows))
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def write_outputs(out_dir: Path, report: Dict[str, Any]) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "reconciliation_report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (out_dir / "reconciliation_report.md").write_text(render_markdown(report), encoding="utf-8")
    csv_path = out_dir / "reconciliation_checks.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for c in report["checks"]:
            writer.writerow({k: ("" if c.get(k) is None else c.get(k)) for k in CSV_COLUMNS})


def enrich_bundle_atomic(
    bundle_path: Path,
    raw_tree: Dict[str, Any],
    report: Dict[str, Any],
) -> None:
    updated = copy.deepcopy(raw_tree)
    input_sha = compute_input_sha256(raw_tree)

    for key in ("ratios", "risk_signals", "challenge_results"):
        existing = updated.get(key)
        preserved = [
            x for x in (existing if isinstance(existing, list) else [])
            if not (isinstance(x, dict) and x.get("generated_by") == "reconcile_statements")
        ]
        updated[key] = preserved + list(report.get(key, []))

    old_rec = raw_tree.get("reconciliation") if isinstance(raw_tree.get("reconciliation"), dict) else {}
    existing_waivers = old_rec.get("defect_waivers") if isinstance(old_rec.get("defect_waivers"), list) else []
    s = report["summary"]
    updated["reconciliation"] = {
        "engine_version": ENGINE_VERSION,
        "summary_status": s["summary_status"],
        "input_sha256": input_sha,
        "executed_checks": s["executed_checks"],
        "periods_with_bs03": s["periods_with_bs03"],
        "hard_fails": s["hard_fails"],
        "hard_fail_check_ids": s["hard_fail_check_ids"],
        "upstream_creditbundle_fails": s["upstream_creditbundle_fails"],
        "defect_waivers": existing_waivers,
    }

    tmp_path = bundle_path.parent / f".{bundle_path.name}.tmp"
    tmp_path.write_text(json.dumps(updated, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(str(tmp_path), str(bundle_path))
