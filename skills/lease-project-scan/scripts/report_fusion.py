#!/usr/bin/env python3
import argparse
import csv
import json
import re
from pathlib import Path


READ_MATRIX = "read_completeness_matrix.csv"
PAGE_EVIDENCE = "page_evidence_index.csv"


def load_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return list(csv.DictReader(path.read_text(encoding="utf-8").splitlines()))


def write_csv(path: Path, header: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=header)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in header})


def load_json(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def parse_json_cell(value) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value]
    if not value:
        return []
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return [item.strip() for item in str(value).split(";") if item.strip()]
    if isinstance(parsed, list):
        return [str(item) for item in parsed]
    return [str(parsed)]


def ref_link(ref: str) -> str:
    ref = (ref or "").strip()
    if re.fullmatch(r"[FE]-\d{3}", ref):
        return f"[{ref}](#{ref.lower()})"
    return ref


def normalize_calculated(value) -> str:
    if value is True:
        return "✓"
    if value is False or value is None:
        return "-"
    text = str(value).strip()
    if text in {"✓", "是", "有", "已测算", "测算", "作为主收益"}:
        return "✓"
    if "未" in text or text in {"-", "无", "否"}:
        return "-"
    return "✓" if text else "-"


def normalize_treatment(value) -> str:
    text = str(value or "").strip()
    return text.replace("暂无法判断", "无法判断")


def load_revenue_rows(run_dir: Path) -> list[dict]:
    payload = load_json(run_dir / "modules" / "feasibility" / "revenue_audit.json")
    raw_rows = payload.get("revenue_assumptions") or payload.get("rows") or []
    rows = []
    for row in raw_rows:
        item = row.get("item") or row.get("收益项") or row.get("revenue_item") or ""
        calculated = row.get("file_calculated", row.get("文件是否测算", row.get("可研是否测算")))
        basis = row.get("file_basis") or row.get("文件口径") or row.get("可研测算口径") or ""
        treatment = row.get("model_treatment") or row.get("模型处理") or row.get("处理建议") or ""
        reference = row.get("reference") or row.get("benchmark_reference") or row.get("证据索引") or ""
        if item:
            rows.append(
                {
                    "item": item,
                    "file_calculated": normalize_calculated(calculated),
                    "file_basis": basis,
                    "model_treatment": normalize_treatment(treatment),
                    "reference": reference,
                }
            )
    return rows


def load_benchmark_rows(run_dir: Path) -> list[dict]:
    payload = load_json(run_dir / "modules" / "policy" / "province_benchmark_data.json")
    if not payload.get("same_province_xls_pdf_hit"):
        return []
    return payload.get("multi_source_revenue_comparison", [])


def evidence_map(evidence_rows: list[dict]) -> dict[str, dict]:
    mapped = {}
    for index, row in enumerate(evidence_rows, start=1):
        mapped[f"F-{index:03d}"] = row
    return mapped


def collect_references(report_body: str) -> set[str]:
    return set(re.findall(r"\[([FE]-\d{3})\]\(#[fe]-\d{3}\)", report_body))


def qa_rows_from_runtime(run_dir: Path, matrix_rows: list[dict], run_status: dict) -> list[dict]:
    rows = []
    for matrix in matrix_rows:
        missing = parse_json_cell(matrix.get("critical_fields_missing", ""))
        permission = matrix.get("report_permission", "")
        if permission not in {"scoped_claims_required", "technical_failure_only"} and not missing:
            continue
        rows.append(
            {
                "qa_id": f"QA-{len(rows) + 1:03d}",
                "qa_type": "ocr_gap",
                "file_id": matrix.get("file_id", ""),
                "source_file": matrix.get("path") or matrix.get("file_name", ""),
                "question": f"请补充或确认：{matrix.get('file_name', '')} 中的 {', '.join(missing) or '关键字段'}。",
                "blocking_fields": json.dumps(missing, ensure_ascii=False),
                "owner_hint": "客户/电网/运营方",
                "priority": "P0" if matrix.get("critical_doc_class") == "grid_access_opinion" else "P1",
                "reference": "F-001",
            }
        )
    for job in run_status.get("unfinished_jobs", []):
        fields = job.get("blocking_fields") or []
        rows.append(
            {
                "qa_id": f"QA-{len(rows) + 1:03d}",
                "qa_type": "unfinished_vision_job",
                "file_id": job.get("file_id", ""),
                "source_file": job.get("source_file", ""),
                "question": f"完成 {job.get('source_file', '')} 第 {job.get('page_range', '')} 页 OCR/视觉核验。",
                "blocking_fields": json.dumps(fields, ensure_ascii=False),
                "owner_hint": "内部复核",
                "priority": "P0",
                "reference": "F-001",
            }
        )
    return rows


def write_qa_artifacts(run_dir: Path, qa_rows: list[dict]) -> None:
    qa_dir = run_dir / "modules" / "report_fusion"
    qa_dir.mkdir(parents=True, exist_ok=True)
    header = ["qa_id", "qa_type", "file_id", "source_file", "question", "blocking_fields", "owner_hint", "priority", "reference"]
    write_csv(qa_dir / "project_qa_checklist.csv", header, qa_rows)
    lines = ["# Project QA Checklist", "", "| ID | 类型 | 文件 | 问题 | 优先级 | reference |", "| :--- | :--- | :--- | :--- | :--- | :--- |"]
    for row in qa_rows:
        lines.append(
            f"| {row['qa_id']} | {row['qa_type']} | {row['source_file']} | {row['question']} | {row['priority']} | {ref_link(row['reference'])} |"
        )
    (qa_dir / "project_qa_checklist.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def revenue_table(rows: list[dict]) -> list[str]:
    lines = [
        "| 收益项 | 文件是否测算 | 文件口径 | 模型处理 | reference |",
        "| :--- | :---: | :--- | :--- | :--- |",
    ]
    if not rows:
        lines.append("| - | - | 未定位结构化收益测算。 | 无法判断 | - |")
        return lines
    for row in rows:
        lines.append(
            f"| {row['item']} | {row['file_calculated']} | {row['file_basis']} | {row['model_treatment']} | {ref_link(row['reference'])} |"
        )
    return lines


def benchmark_table(rows: list[dict]) -> list[str]:
    lines = [
        "| 参考来源 | 规模口径 | 总收益 | 收益结构 | 对本项目提示 | reference |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for row in rows:
        lines.append(
            f"| {row.get('source_label', '')} | {row.get('scale', '')} | {row.get('total_revenue', '')} | {row.get('revenue_structure', '')} | {row.get('project_hint', '')} | {ref_link(row.get('reference', ''))} |"
        )
    return lines


def risk_rows(run_dir: Path, qa_rows: list[dict]) -> list[dict]:
    rows = load_csv(run_dir / "risk_register.csv")
    if rows:
        return rows
    generated = []
    for row in qa_rows:
        generated.append(
            {
                "risk_fact": f"{row['source_file']} 仍有 {row['blocking_fields']} 未闭合。",
                "lease_debt_impact": "关键文件读取未闭合时，项目第一还款来源和关键运营条件只能作范围判断。",
                "action": row["question"],
                "reference": row.get("reference", ""),
            }
        )
    return generated


def evidence_index_lines(evidence: dict[str, dict], required_refs: set[str]) -> list[str]:
    lines = ["## 证据索引", ""]
    for ref in sorted(required_refs):
        if ref.startswith("F-") and ref in evidence:
            row = evidence[ref]
            excerpt = row.get("ocr_text_excerpt") or row.get("locator_text") or ""
            lines.extend(
                [
                    f"### {ref}",
                    "",
                    f"{row.get('file_name', '')}，第 {row.get('page_no', '')} 页，{excerpt}",
                    "",
                ]
            )
        else:
            lines.extend([f"### {ref}", "", "模块引用，未在页级证据中展开。", ""])
    return lines


def render_report(run_dir: Path, project_name: str) -> str:
    matrix_rows = load_csv(run_dir / READ_MATRIX)
    page_evidence_rows = load_csv(run_dir / PAGE_EVIDENCE)
    run_status = load_json(run_dir / "run_status.json")
    qa_rows = qa_rows_from_runtime(run_dir, matrix_rows, run_status)
    write_qa_artifacts(run_dir, qa_rows)

    revenue_rows = load_revenue_rows(run_dir)
    benchmark_rows = load_benchmark_rows(run_dir)
    risks = risk_rows(run_dir, qa_rows)
    evidence = evidence_map(page_evidence_rows)

    lines = [
        f"# {project_name}重点核验报告",
        "",
        f"状态：{run_status.get('report_stage_recommendation', 'final')}",
        "",
        "## 1. 文件读取情况",
        "",
    ]
    if qa_rows:
        lines.append(f"存在 {len(qa_rows)} 项待读取/待确认事项，详见 [project_qa_checklist.md](modules/report_fusion/project_qa_checklist.md)。[F-001](#f-001)")
    else:
        lines.append("关键文件读取状态未触发 QA。")

    lines.extend(
        [
            "",
            "## 6. 收益模式与测算复核",
            "",
        ]
    )
    if benchmark_rows:
        lines.extend(
            [
                "### 6.1 多来源收益对照表（弱证据）",
                "",
                *benchmark_table(benchmark_rows),
                "",
            ]
        )
    lines.extend(
        [
            "### 6.2 收益假设处理表",
            "",
            *revenue_table(revenue_rows),
            "",
            "## 10. 风险提示与待核验项",
            "",
            "风险事实 -> 租赁债权影响 -> 可执行核验动作",
            "",
            "| 风险事实 | 租赁债权影响 | 可执行核验动作 | reference |",
            "| :--- | :--- | :--- | :--- |",
        ]
    )
    for risk in risks:
        lines.append(
            f"| {risk.get('risk_fact', '')} | {risk.get('lease_debt_impact', '')} | {risk.get('action', '')} | {ref_link(risk.get('reference', ''))} |"
        )

    body = "\n".join(lines) + "\n"
    required_refs = collect_references(body)
    return body + "\n" + "\n".join(evidence_index_lines(evidence, required_refs)) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Fuse lease-project-scan module outputs into a deterministic report.")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--project-name", default="项目")
    args = parser.parse_args()

    report = render_report(args.run, args.project_name)
    (args.run / "重点核验报告.md").write_text(report, encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
