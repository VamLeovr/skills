#!/usr/bin/env python3
"""CLI and persistence boundary for lease-project-scan report fusion v2."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any, Mapping


SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from report_fusion_context import (  # noqa: E402
    BUSINESS_INPUTS,
    READ_MATRIX,
    SOURCE_MANIFEST,
    has_business_inputs,
    load_fusion_context,
    missing_gate_inputs,
    qa_generation_summary,
    qa_rows_from_runtime,
)
from report_fusion_sections import ReportArtifact, md_cell, ref_link, render_report as _render_context_report  # noqa: E402


PAGE_EVIDENCE = "page_evidence_index.csv"


def load_csv(path: Path) -> list[dict[str, str]]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    return list(csv.DictReader(path.read_text(encoding="utf-8-sig").replace("\x00", " ").splitlines()))


def write_csv(path: Path, header: list[str], rows: list[Mapping[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=header)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in header})


def load_json(path: Path) -> dict[str, Any]:
    if not path.exists() or path.stat().st_size == 0:
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def parse_json_cell(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value]
    if not value:
        return []
    try:
        parsed = json.loads(str(value))
    except json.JSONDecodeError:
        return [item.strip() for item in re.split(r"[;,；，]+", str(value)) if item.strip()]
    if isinstance(parsed, list):
        return [str(item) for item in parsed]
    return [str(parsed)]


def collect_references(report_body: str) -> set[str]:
    return set(re.findall(r"\[([FE]-\d{3,})\]\(#[fe]-\d{3,}\)", report_body))


def evidence_map(evidence_rows: list[Mapping[str, Any]]) -> dict[str, Mapping[str, Any]]:
    """Compatibility helper retained for callers of the previous fusion script."""

    return {f"F-{index:03d}": row for index, row in enumerate(evidence_rows, 1)}


def load_c1_artifacts(run_dir: Path) -> dict[str, Any]:
    c1_dir = Path(run_dir) / "modules" / "grid_access"
    assessment_path = c1_dir / "c1_support_assessment.json"
    matrix_path = c1_dir / "c1_scenario_matrix.csv"
    summary_path = c1_dir / "c1_summary.md"
    present = any(path.exists() for path in [assessment_path, matrix_path, summary_path])
    return {
        "present": present,
        "assessment": load_json(assessment_path),
        "rows": load_csv(matrix_path),
        "summary": summary_path.read_text(encoding="utf-8") if summary_path.exists() else "",
    }


def write_blocked_status(run_dir: Path) -> None:
    run_dir = Path(run_dir)
    stale_report = run_dir / "重点核验报告.md"
    payload = {
        "status": "blocked_missing_business_inputs",
        "reason": "report fusion 只合并业务抽取产物；OCR/preflight 台账需要先经过直接源文件阅读和业务字段结构化。",
        "existing_report_status": "stale_invalid" if stale_report.exists() else "absent",
        "required_next_inputs": [SOURCE_MANIFEST, *BUSINESS_INPUTS],
        "missing_gate_inputs": missing_gate_inputs(run_dir),
        "next_step": "Return to agent source reading, read the source files directly, build business extraction artifacts, then rerun report fusion.",
    }
    (run_dir / "report_fusion_blocked.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _write_qa_artifacts(run_dir: Path, rows: list[Mapping[str, Any]], summary: Mapping[str, Any]) -> None:
    qa_dir = Path(run_dir) / "modules" / "report_fusion"
    qa_dir.mkdir(parents=True, exist_ok=True)
    header = [
        "qa_id",
        "qa_type",
        "qa_type_label",
        "business_package",
        "file_id",
        "source_file",
        "source_files",
        "question",
        "business_question",
        "blocking_fields",
        "owner_hint",
        "priority",
        "technical_job_count",
        "source_file_count",
        "reference",
        "evidence_ids",
        "risk_ids",
        "gap_ids",
        "request_key",
    ]
    write_csv(qa_dir / "project_qa_checklist.csv", header, rows)
    (qa_dir / "project_qa_generation_summary.json").write_text(json.dumps(dict(summary), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        "# 项目级业务 QA 清单",
        "",
        "本清单面向客户经理和业务核验。逐页 OCR/视觉任务仍保留在 `vision_jobs.jsonl`，技术任务数量与业务 QA 数量分开统计。",
        "",
        "## 生成摘要",
        "",
        f"- 技术读取矩阵缺口：{summary.get('technical_matrix_gap_rows', 0)} 条。",
        f"- 未闭合 OCR/视觉任务：{summary.get('technical_unfinished_vision_jobs', 0)} 项。",
        f"- 技术读取记录：{summary.get('technical_raw_record_count', 0)} 条；按资料文件去重后：{summary.get('technical_unique_file_count', 0)} 个技术工作项。",
        f"- 两张技术台账重复对应：{summary.get('technical_duplicate_record_count', 0)} 条；这些记录属于同一批资料的不同处理阶段。",
        f"- 业务关键资料文件：{summary.get('business_candidate_file_count', 0)} 份；合并后业务 QA：{summary.get('business_qa_count', 0)} 项。",
        f"- 技术工作项归并为业务 QA 后减少：{summary.get('merged_and_filtered_item_count', 0)} 项。",
        "- 处理口径：读取矩阵记录文件级缺口，vision_jobs记录页面/路线任务；两者先按资料文件去重，再把同一资料包的多个字段缺口合并为一个业务问题。普通文件、历史模板和重复技术任务不进入本清单。",
        "",
        "## 业务问题",
        "",
        "| ID | 类型 | 资料包/代表文件 | 业务核验问题 | 责任方 | 优先级 | reference |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for row in rows:
        lines.append(
            f"| {row.get('qa_id', '')} | {row.get('qa_type_label', '业务补材料/核验')} | {row.get('source_file', '')} | {row.get('business_question') or row.get('question', '')} | {row.get('owner_hint', '')} | {row.get('priority', '')} | {ref_link(row.get('reference', ''))} |"
        )
    (qa_dir / "project_qa_checklist.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_qa_artifacts(run_dir: Path, rows: list[Mapping[str, Any]], summary: Mapping[str, Any] | None = None) -> None:
    """Public persistence helper kept for legacy callers."""

    _write_qa_artifacts(run_dir, rows, summary or {})


def render_report(run_or_context: Any, project_name: str | None = None) -> str | ReportArtifact:
    """Compatibility entry point plus the v2 pure renderer adapter.

    New code should call ``report_fusion_sections.render_report(context)`` and
    receive a ``ReportArtifact``.  Existing callers can still pass a run path
    and receive the Markdown string that the old script returned.
    """

    if isinstance(run_or_context, (str, Path)):
        result = load_fusion_context(Path(run_or_context), project_name or "项目")
        if result.status == "blocked":
            return ""
        return _render_context_report(result.context).markdown
    return _render_context_report(run_or_context)


def render_report_artifact(context: Any) -> ReportArtifact:
    return _render_context_report(context)


def _persist(run_dir: Path, result: Any, artifact: ReportArtifact) -> None:
    context = result.context
    run_dir = Path(run_dir)
    (run_dir / "重点核验报告.md").write_text(artifact.markdown, encoding="utf-8")
    _write_qa_artifacts(run_dir, context.qa, context.read.get("qa_summary", {}))
    (run_dir / "report_fusion_context.json").write_text(json.dumps(context.to_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    diagnostics = {
        "schema_version": "lease_report_fusion.v2",
        "status": result.status,
        "diagnostics": [item.to_dict() if hasattr(item, "to_dict") else dict(item) for item in result.diagnostics],
        "freshness": context.freshness,
    }
    (run_dir / "report_fusion_diagnostics.json").write_text(json.dumps(diagnostics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Fuse lease-project-scan module outputs into a deterministic v2 report.")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--project-name", default="项目")
    args = parser.parse_args()

    if not has_business_inputs(args.run):
        write_blocked_status(args.run)
        return 2
    result = load_fusion_context(args.run, args.project_name)
    if result.status == "blocked":
        write_blocked_status(args.run)
        return 2
    artifact = _render_context_report(result.context)
    _persist(args.run, result, artifact)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
