#!/usr/bin/env python3
import argparse
import csv
import json
from pathlib import Path


DEFAULT_EVIDENCE = Path(__file__).resolve().parents[1] / "references" / "grid-storage-quant-evidence.csv"


def load_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return list(csv.DictReader(path.read_text(encoding="utf-8").splitlines()))


def write_csv(path: Path, header: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=header)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in header})


def source_label(source_type: str, model_context: str) -> str:
    if source_type == "xls_benchmark" or "xls" in model_context:
        return "XLS benchmark"
    if source_type == "pdf_training" or "pdf" in model_context:
        return "PDF case model"
    return source_type or "reference"


def comparison_rows(rows: list[dict], province: str) -> list[dict]:
    selected = []
    for row in rows:
        if row.get("province") != province:
            continue
        if "multi_source_revenue_comparison" not in row.get("project_scan_use", ""):
            continue
        label = source_label(row.get("source_type", ""), row.get("model_context", ""))
        scale_mw = row.get("scale_mw", "")
        duration_mwh = row.get("duration_mwh", "")
        scale = f"{scale_mw}MW/{duration_mwh}MWh" if scale_mw and duration_mwh else ""
        total = " ".join(item for item in [row.get("value_raw", ""), row.get("unit", "")] if item).strip()
        selected.append(
            {
                "source_label": label,
                "scale": scale,
                "total_revenue": total,
                "revenue_structure": row.get("evidence_context", ""),
                "project_hint": f"作为{province}同省收益结构弱证据，需用项目文件、官方政策和15min价格校准。",
                "reference": f"E-{len(selected) + 1:03d}",
                "evidence_id": row.get("evidence_id", ""),
                "source_file": row.get("source_file", ""),
                "source_anchor": row.get("source_anchor", ""),
                "confidence": row.get("confidence", ""),
            }
        )
    return selected


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate grid-storage province benchmark runtime artifacts.")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--province", required=True)
    parser.add_argument("--evidence-csv", type=Path, default=DEFAULT_EVIDENCE)
    args = parser.parse_args()

    policy_dir = args.run / "modules" / "policy"
    policy_dir.mkdir(parents=True, exist_ok=True)
    rows = comparison_rows(load_csv(args.evidence_csv), args.province)
    has_xls = any(row["source_label"] == "XLS benchmark" for row in rows)
    has_pdf = any(row["source_label"] == "PDF case model" for row in rows)
    data = {
        "province": args.province,
        "same_province_xls_pdf_hit": has_xls and has_pdf,
        "multi_source_revenue_comparison": rows,
    }
    (policy_dir / "province_benchmark_data.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    write_csv(
        policy_dir / "province_benchmark_rows.csv",
        ["source_label", "scale", "total_revenue", "revenue_structure", "project_hint", "reference", "evidence_id", "source_file", "source_anchor", "confidence"],
        rows,
    )
    lines = ["# Province Benchmark Reference", "", "## 多来源收益对照表", "", "| 参考来源 | 规模口径 | 总收益 | 收益结构 | 对本项目提示 | reference |", "| :--- | :--- | :--- | :--- | :--- | :--- |"]
    for row in rows:
        lines.append(
            f"| {row['source_label']} | {row['scale']} | {row['total_revenue']} | {row['revenue_structure']} | {row['project_hint']} | {row['reference']} |"
        )
    (policy_dir / "province_benchmark_reference.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
