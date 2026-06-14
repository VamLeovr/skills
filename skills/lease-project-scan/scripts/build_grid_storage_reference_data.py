#!/usr/bin/env python3
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Optional

import xlrd


SKILL_DIR = Path(__file__).resolve().parents[1]
REF_DIR = SKILL_DIR / "references"
CSV_PATH = REF_DIR / "grid-storage-quant-evidence.csv"
JSON_PATH = REF_DIR / "grid-storage-reference-data.json"
AUDIT_PATH = REF_DIR / "grid-storage-evidence-audit.md"
STRUCTURE_PATH = REF_DIR / "grid-storage-province-revenue-structure.md"

PDF_SOURCE = Path("/Users/Shared/share/大储参考资料/0529-独立储能电站系统性培训-电子课件.pdf")
XLS_SOURCE = Path("/Users/Shared/share/大储参考资料/各省独立储能收益汇总表2026.5.17.xls")

SOURCE_IDS = {
    "pdf_training": "SRC-PDF-TRAINING",
    "xls_benchmark": "SRC-XLS-BENCHMARK",
}

SOURCE_FILES = {
    "pdf_training": "0529-独立储能电站系统性培训-电子课件.pdf",
    "xls_benchmark": "各省独立储能收益汇总表2026.5.17.xls",
}

HEADER = [
    "evidence_id",
    "source_id",
    "source_hash",
    "source_file",
    "source_type",
    "source_anchor",
    "source_sheet",
    "source_row",
    "source_column",
    "province",
    "evidence_domain",
    "evidence_subdomain",
    "metric",
    "metric_label_cn",
    "value_raw",
    "value_num",
    "value_min",
    "value_max",
    "unit",
    "scale_mw",
    "duration_mwh",
    "duration_hours",
    "model_context",
    "evidence_context",
    "assumption",
    "evidence_status",
    "needs_official_confirmation",
    "source_conflict",
    "project_scan_use",
    "report_phrase_hint",
    "confidence",
    "notes",
]

CONTROLLED = {
    "source_type": {
        "xls_benchmark",
        "pdf_training",
        "distilled_reference",
        "project_file",
        "official_policy",
        "derived_from_source",
    },
    "evidence_domain": {
        "policy_transition",
        "development_framework",
        "technical_performance",
        "market_signal",
        "province_practice",
        "operator_finance",
        "project_feasibility",
        "official_policy_rule",
    },
    "evidence_status": {
        "reference_only",
        "benchmark_model",
        "training_case_model",
        "market_observation",
        "policy_pointer",
        "official_confirmed",
        "project_file_claim",
        "needs_policy_scan_confirmation",
        "needs_project_material_confirmation",
    },
    "project_scan_use": {
        "revenue_structure",
        "stale_feasibility_check",
        "policy_scan_direction",
        "technical_sensitivity",
        "operator_due_diligence",
        "node_price_backtest",
        "shared_facility_risk_prompt",
        "multi_source_revenue_comparison",
        "official_policy_calibration",
    },
}

SUBDOMAINS = {
    "province_benchmark_revenue_model",
    "training_case_revenue_model",
    "spot_arbitrage",
    "spot_spread",
    "negative_price",
    "primary_frequency",
    "secondary_frequency",
    "peak_shaving",
    "reserve_or_other_auxiliary",
    "capacity_fee",
    "capacity_compensation",
    "capacity_leasing",
    "subsidy",
    "project_return",
    "revenue_model_text",
    "node_price_backtest",
    "grid_connection",
    "shared_booster_or_export_line",
    "equipment_performance",
    "operator_guarantee",
    "financial_lease_review",
}

XLS_METRICS = {
    4: ("annual_revenue_wan", "年收益", "万元/年", "province_benchmark_revenue_model", "revenue_structure"),
    5: ("irr_pct", "税后内部收益率", "%", "project_return", "revenue_structure"),
    6: ("static_payback_years", "静态投资回收期", "年", "project_return", "revenue_structure"),
    7: ("capacity_policy_text", "容量补偿/容量电价政策", "text", "capacity_fee", "policy_scan_direction"),
    8: ("capacity_fee_wan", "容量电费", "万元", "capacity_fee", "revenue_structure"),
    9: ("spot_spread_yuan_per_mwh", "现货价格差", "元/MWh", "spot_spread", "node_price_backtest"),
    10: ("spot_revenue_wan", "现货收益", "万元", "spot_arbitrage", "revenue_structure"),
    11: ("primary_frequency_wan", "一次调频收益", "万元", "primary_frequency", "operator_due_diligence"),
    12: ("secondary_frequency_wan", "二次调频收益", "万元", "secondary_frequency", "operator_due_diligence"),
    13: ("black_start_service_text", "黑启动服务", "text", "reserve_or_other_auxiliary", "policy_scan_direction"),
    14: ("peak_shaving_wan", "调峰调用", "万元", "peak_shaving", "stale_feasibility_check"),
    15: ("reserve_or_other_aux_wan", "旋转备用", "万元", "reserve_or_other_auxiliary", "policy_scan_direction"),
    16: ("battery_technology_text", "电池技术", "text", "equipment_performance", "technical_sensitivity"),
    17: ("policy_summary_text", "相关政策", "text", "revenue_model_text", "policy_scan_direction"),
    18: ("main_revenue_model_text", "收益模式", "text", "revenue_model_text", "policy_scan_direction"),
    19: ("system_efficiency_pct", "系统运行效率", "%", "equipment_performance", "technical_sensitivity"),
}

EXTRA_PDF_CASE_ROWS = [
    {
        "evidence_id": "GS-P070-SX-001",
        "source_anchor": "page 70",
        "province": "山西",
        "metric": "spot_revenue_wan",
        "metric_label_cn": "现货套利收益",
        "value_raw": "1788",
        "unit": "万元/年",
        "assumption": "100MW/200MWh training case model",
        "evidence_subdomain": "training_case_revenue_model",
        "project_scan_use": "multi_source_revenue_comparison",
        "report_phrase_hint": "PDF 山西案例披露现货套利收益 1788 万元/年。",
    },
    {
        "evidence_id": "GS-P070-SX-002",
        "source_anchor": "page 70",
        "province": "山西",
        "metric": "primary_frequency_wan",
        "metric_label_cn": "一次调频收益",
        "value_raw": "367",
        "unit": "万元/年",
        "assumption": "100MW/200MWh training case model",
        "evidence_subdomain": "training_case_revenue_model",
        "project_scan_use": "multi_source_revenue_comparison",
        "report_phrase_hint": "PDF 山西案例披露一次调频收益 367 万元/年。",
    },
    {
        "evidence_id": "GS-P070-SX-003",
        "source_anchor": "page 70",
        "province": "山西",
        "metric": "secondary_frequency_wan",
        "metric_label_cn": "二次调频收益",
        "value_raw": "2194",
        "unit": "万元/年",
        "assumption": "100MW/200MWh training case model",
        "evidence_subdomain": "training_case_revenue_model",
        "project_scan_use": "multi_source_revenue_comparison",
        "report_phrase_hint": "PDF 山西案例披露二次调频收益 2194 万元/年。",
    },
    {
        "evidence_id": "GS-P070-SX-004",
        "source_anchor": "page 70",
        "province": "山西",
        "metric": "reserve_or_other_aux_wan",
        "metric_label_cn": "其他辅助服务收益",
        "value_raw": "128",
        "unit": "万元/年",
        "assumption": "100MW/200MWh training case model",
        "evidence_subdomain": "training_case_revenue_model",
        "project_scan_use": "multi_source_revenue_comparison",
        "report_phrase_hint": "PDF 山西案例披露其他辅助服务收益 128 万元/年。",
    },
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def clean_raw(value) -> str:
    if value is None:
        return "NA"
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return f"{value:.10f}".rstrip("0").rstrip(".")
    text = str(value).strip()
    if text in {"", "/"}:
        return "NA"
    return text.replace("\n", " / ")


def parse_numbers(value_raw: str, metric: str = "", unit: str = "") -> tuple[str, str, str]:
    if value_raw == "NA":
        return "", "", ""
    if metric.endswith("_pct") and re.fullmatch(r"-?\d+(\.\d+)?", value_raw):
        number = float(value_raw)
        if abs(number) <= 1:
            return format_number(number * 100), "", ""
    range_match = re.search(r"(-?\d+(?:\.\d+)?)\s*[-~—]\s*(-?\d+(?:\.\d+)?)", value_raw)
    if range_match:
        return "", format_number(float(range_match.group(1))), format_number(float(range_match.group(2)))
    single_match = re.search(r"-?\d+(?:\.\d+)?", value_raw)
    if not single_match:
        return "", "", ""
    number = float(single_match.group(0))
    return format_number(number), "", ""


def format_number(value: float) -> str:
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.4f}".rstrip("0").rstrip(".")


def scale_fields(assumption: str) -> tuple[str, str, str]:
    match = re.search(r"(\d+(?:\.\d+)?)\s*MW\s*/\s*(\d+(?:\.\d+)?)\s*MWh", assumption)
    if not match:
        return "", "", ""
    mw = float(match.group(1))
    mwh = float(match.group(2))
    hours = mwh / mw if mw else 0
    return format_number(mw), format_number(mwh), format_number(hours)


def normalize_status(status: str, source_type: str, metric: str) -> str:
    status = (status or "").strip()
    if status in CONTROLLED["evidence_status"]:
        return status
    if source_type == "xls_benchmark":
        return "benchmark_model"
    if metric in {"total_revenue", "irr", "spot_revenue_wan", "primary_frequency_wan", "secondary_frequency_wan"}:
        return "training_case_model"
    return "reference_only"


def pdf_mapping(category: str, metric: str) -> tuple[str, str, str]:
    if category == "policy_transition":
        if "leasing" in metric:
            return "policy_transition", "capacity_leasing", "stale_feasibility_check"
        return "policy_transition", "project_return", "stale_feasibility_check"
    if category in {"capacity_price", "capacity_compensation"}:
        return "province_practice", "capacity_compensation", "policy_scan_direction"
    if category == "duration":
        return "province_practice", "training_case_revenue_model", "revenue_structure"
    if category == "equipment":
        return "technical_performance", "equipment_performance", "technical_sensitivity"
    if category == "spot_spread":
        return "market_signal", "spot_spread", "node_price_backtest"
    if category in {"cycles", "node_hint", "utilization", "curtailment", "operation"}:
        return "market_signal", "node_price_backtest", "node_price_backtest"
    if category == "negative_price":
        return "market_signal", "negative_price", "node_price_backtest"
    if category in {"auxiliary", "frequency"}:
        return "province_practice", "primary_frequency", "operator_due_diligence"
    if category == "market_rule":
        return "province_practice", "peak_shaving", "stale_feasibility_check"
    if category in {"revenue_model", "market"}:
        return "province_practice", "training_case_revenue_model", "revenue_structure"
    if category == "revenue_mix":
        return "province_practice", "revenue_model_text", "revenue_structure"
    return "province_practice", "revenue_model_text", "policy_scan_direction"


def source_conflict_for_pdf(province: str, metric: str) -> str:
    if province == "山西" and metric in {
        "total_revenue",
        "irr",
        "spot_revenue_wan",
        "primary_frequency_wan",
        "secondary_frequency_wan",
        "reserve_or_other_aux_wan",
        "capacity_compensation_100mw_200mwh",
    }:
        return "true"
    return "false"


def normalize_pdf_seed(row: dict, source_hash: str) -> dict:
    if "source_type" in row and row.get("source_type") == "pdf_training":
        normalized = {field: row.get(field, "") for field in HEADER}
        normalized["source_hash"] = source_hash
        return normalized

    category = row.get("category", "")
    metric = row.get("metric", "")
    domain, subdomain, project_scan_use = pdf_mapping(category, metric)
    value_raw = clean_raw(row.get("value"))
    value_num, value_min, value_max = parse_numbers(value_raw, metric, row.get("unit", ""))
    assumption = clean_raw(row.get("scale_or_assumption"))
    if assumption == "NA":
        assumption = ""
    scale_mw, duration_mwh, duration_hours = scale_fields(assumption)
    status = normalize_status(row.get("status", ""), "pdf_training", metric)
    needs_confirmation = "true" if status == "needs_policy_scan_confirmation" else "false"
    return {
        "evidence_id": row["evidence_id"],
        "source_id": SOURCE_IDS["pdf_training"],
        "source_hash": source_hash,
        "source_file": SOURCE_FILES["pdf_training"],
        "source_type": "pdf_training",
        "source_anchor": row.get("source_anchor", ""),
        "source_sheet": "",
        "source_row": "",
        "source_column": "",
        "province": row.get("province", ""),
        "evidence_domain": domain,
        "evidence_subdomain": subdomain,
        "metric": metric,
        "metric_label_cn": metric,
        "value_raw": value_raw,
        "value_num": value_num,
        "value_min": value_min,
        "value_max": value_max,
        "unit": row.get("unit", ""),
        "scale_mw": scale_mw,
        "duration_mwh": duration_mwh,
        "duration_hours": duration_hours,
        "model_context": "pdf_training_case_model" if subdomain == "training_case_revenue_model" else "pdf_training_reference",
        "evidence_context": row.get("project_scan_use", ""),
        "assumption": assumption,
        "evidence_status": status,
        "needs_official_confirmation": needs_confirmation,
        "source_conflict": source_conflict_for_pdf(row.get("province", ""), metric),
        "project_scan_use": project_scan_use,
        "report_phrase_hint": row.get("project_scan_use", ""),
        "confidence": "medium",
        "notes": "Migrated from v1 PDF evidence seed.",
    }


def load_pdf_rows(pdf_hash: str) -> list[dict]:
    with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    pdf_rows = []
    for row in rows:
        if row.get("source_type") == "pdf_training" or row.get("source_id") == SOURCE_IDS["pdf_training"]:
            pdf_rows.append(normalize_pdf_seed(row, pdf_hash))
    existing_ids = {row["evidence_id"] for row in pdf_rows}
    for extra in EXTRA_PDF_CASE_ROWS:
        if extra["evidence_id"] in existing_ids:
            continue
        value_num, value_min, value_max = parse_numbers(extra["value_raw"], extra["metric"], extra["unit"])
        scale_mw, duration_mwh, duration_hours = scale_fields(extra["assumption"])
        pdf_rows.append({
            "evidence_id": extra["evidence_id"],
            "source_id": SOURCE_IDS["pdf_training"],
            "source_hash": pdf_hash,
            "source_file": SOURCE_FILES["pdf_training"],
            "source_type": "pdf_training",
            "source_anchor": extra["source_anchor"],
            "source_sheet": "",
            "source_row": "",
            "source_column": "",
            "province": extra["province"],
            "evidence_domain": "province_practice",
            "evidence_subdomain": extra["evidence_subdomain"],
            "metric": extra["metric"],
            "metric_label_cn": extra["metric_label_cn"],
            "value_raw": extra["value_raw"],
            "value_num": value_num,
            "value_min": value_min,
            "value_max": value_max,
            "unit": extra["unit"],
            "scale_mw": scale_mw,
            "duration_mwh": duration_mwh,
            "duration_hours": duration_hours,
            "model_context": "pdf_training_case_model",
            "evidence_context": "山西 PDF training case revenue breakdown.",
            "assumption": extra["assumption"],
            "evidence_status": "training_case_model",
            "needs_official_confirmation": "true",
            "source_conflict": "true",
            "project_scan_use": extra["project_scan_use"],
            "report_phrase_hint": extra["report_phrase_hint"],
            "confidence": "medium",
            "notes": "Supplemental PDF case row from design v2.",
        })
    return pdf_rows


def build_xls_rows(xls_hash: str) -> list[dict]:
    book = xlrd.open_workbook(str(XLS_SOURCE))
    sheet = book.sheet_by_index(0)
    header = [clean_raw(sheet.cell_value(2, col)) for col in range(sheet.ncols)]
    province_cols = [(col, name) for col, name in enumerate(header) if col >= 3 and name != "NA"]
    rows = []
    for actual_row, (metric, label, unit, subdomain, project_scan_use) in XLS_METRICS.items():
        sheet_row = actual_row - 1
        for col, province in province_cols:
            raw = clean_raw(sheet.cell_value(sheet_row, col))
            value_num, value_min, value_max = parse_numbers(raw, metric, unit)
            if metric == "irr_pct" and value_num:
                raw_for_report = raw
            else:
                raw_for_report = raw
            rows.append({
                "evidence_id": f"GS-XLS-R{actual_row:03d}-{province}-{metric}",
                "source_id": SOURCE_IDS["xls_benchmark"],
                "source_hash": xls_hash,
                "source_file": SOURCE_FILES["xls_benchmark"],
                "source_type": "xls_benchmark",
                "source_anchor": f"Sheet1 row {actual_row} column {province}",
                "source_sheet": "Sheet1",
                "source_row": str(actual_row),
                "source_column": province,
                "province": province,
                "evidence_domain": "province_practice",
                "evidence_subdomain": subdomain,
                "metric": metric,
                "metric_label_cn": label,
                "value_raw": raw_for_report,
                "value_num": value_num,
                "value_min": value_min,
                "value_max": value_max,
                "unit": unit,
                "scale_mw": "100",
                "duration_mwh": "200",
                "duration_hours": "2",
                "model_context": "xls_province_benchmark_100mw_200mwh",
                "evidence_context": "100MW/200MWh 省份横向收益 benchmark。",
                "assumption": "100MW/200MWh; EPC 0.9元/Wh; system efficiency 0.88",
                "evidence_status": "reference_only",
                "needs_official_confirmation": "true",
                "source_conflict": "true" if province == "山西" and metric in {"annual_revenue_wan", "irr_pct", "spot_revenue_wan", "primary_frequency_wan", "secondary_frequency_wan", "capacity_fee_wan"} else "false",
                "project_scan_use": project_scan_use,
                "report_phrase_hint": f"XLS benchmark 显示{province}{label}为{raw}{unit if unit != 'text' else ''}。",
                "confidence": "high",
                "notes": "Generated from workbook Sheet1.",
            })
    return rows


def validate_rows(rows: list[dict]) -> None:
    for row in rows:
        missing = [field for field in HEADER if field not in row]
        if missing:
            raise ValueError(f"{row.get('evidence_id')} missing fields: {missing}")
        for field, allowed in CONTROLLED.items():
            if row[field] not in allowed:
                raise ValueError(f"{row['evidence_id']} invalid {field}: {row[field]}")
        if row["evidence_subdomain"] not in SUBDOMAINS:
            raise ValueError(f"{row['evidence_id']} invalid evidence_subdomain: {row['evidence_subdomain']}")
        if row["needs_official_confirmation"] not in {"true", "false"}:
            raise ValueError(f"{row['evidence_id']} invalid needs_official_confirmation")
        if row["source_conflict"] not in {"true", "false"}:
            raise ValueError(f"{row['evidence_id']} invalid source_conflict")


def write_csv(rows: list[dict]) -> None:
    with CSV_PATH.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=HEADER)
        writer.writeheader()
        writer.writerows(rows)


def row_value(rows: list[dict], province: str, metric: str, source_type: str = "xls_benchmark") -> Optional[dict]:
    for row in rows:
        if row["province"] == province and row["metric"] == metric and row["source_type"] == source_type:
            return row
    return None


def amount_text(row: Optional[dict]) -> str:
    if not row:
        return "NA"
    if row["value_num"]:
        value = row["value_num"]
    else:
        value = row["value_raw"]
    return f"{value} {row['unit']}".strip()


def build_reference_data(rows: list[dict], pdf_hash: str, xls_hash: str) -> dict:
    xls_rows = [row for row in rows if row["source_type"] == "xls_benchmark"]
    provinces = sorted({row["province"] for row in xls_rows})
    benchmarks = {}
    for province in provinces:
        item = {}
        for metric in [
            "annual_revenue_wan",
            "irr_pct",
            "static_payback_years",
            "capacity_fee_wan",
            "spot_spread_yuan_per_mwh",
            "spot_revenue_wan",
            "primary_frequency_wan",
            "secondary_frequency_wan",
            "peak_shaving_wan",
            "main_revenue_model_text",
        ]:
            row = row_value(rows, province, metric)
            if not row:
                continue
            key = metric.replace("_wan", "").replace("_pct", "")
            item[key] = row["value_num"] or row["value_raw"]
        benchmarks[province] = item

    shanxi_xls = row_value(rows, "山西", "annual_revenue_wan")
    shanxi_pdf_total = row_value(rows, "山西", "total_revenue", "pdf_training")
    comparisons = {
        "山西": [
            {
                "参考来源": "XLS benchmark",
                "口径类型": "xls_province_benchmark",
                "规模口径": "100MW/200MWh",
                "总收益": amount_text(shanxi_xls),
                "收益结构": "现货套利、一次调频、二次调频",
                "关键假设": "EPC 0.9元/Wh；系统效率 0.88；省份横向 benchmark。",
                "使用方式": "判断山西 benchmark 收益主轴和相对水平。",
                "证据索引": shanxi_xls["source_anchor"] if shanxi_xls else "",
                "source_conflict": True,
            },
            {
                "参考来源": "PDF 山西案例",
                "口径类型": "pdf_training_case_model",
                "规模口径": "100MW/200MWh",
                "总收益": amount_text(shanxi_pdf_total),
                "收益结构": "现货套利 1788 万、一次调频 367 万、二次调频 2194 万、其他辅助 128 万、容量补偿 600 万",
                "关键假设": "培训课件山西案例；需以官方规则和节点 15min 电价回测校准。",
                "使用方式": "补充同省案例收益拆分，提示调频和容量补偿核验重点。",
                "证据索引": shanxi_pdf_total["source_anchor"] if shanxi_pdf_total else "page 70",
                "source_conflict": True,
            },
            {
                "参考来源": "PDF 市场信号",
                "口径类型": "pdf_market_signal",
                "规模口径": "2h 储能/省份观察",
                "总收益": "NA",
                "收益结构": "价差 0.4-0.5 元/kWh，2025 Q3 2h 储能均价差信号 401.32 元/MWh",
                "关键假设": "市场观察值，不等同于项目节点价格。",
                "使用方式": "指导索取节点 15min 价格和运营策略回测。",
                "证据索引": "page 35 / page 67",
                "source_conflict": False,
            },
        ]
    }

    return {
        "schema_version": 2,
        "purpose": "Machine-readable weak-evidence reference pack for grid-side independent storage project scans.",
        "evidence_level": "reference_only_or_needs_confirmation",
        "sources": [
            {
                "source_id": SOURCE_IDS["pdf_training"],
                "source_type": "pdf_training",
                "path": str(PDF_SOURCE),
                "sha256": pdf_hash,
                "anchor_type": "page",
            },
            {
                "source_id": SOURCE_IDS["xls_benchmark"],
                "source_type": "xls_benchmark",
                "path": str(XLS_SOURCE),
                "sha256": xls_hash,
                "anchor_type": "sheet_row_column",
            },
        ],
        "runtime_contract": {
            "quick_takeaway": "Use grid-storage-reference-pack.md plus quick dictionaries and province labels.",
            "standard": "Use reference-pack entry file, domain reference, province card, v2 quant evidence, machine-readable data, multi-source revenue comparison when available, and official policy scan.",
            "deep": "Use all reference-pack files and trace conflicted numbers to original PDF page or XLS row/column.",
        },
        "reference_files": [
            "grid-storage-reference-pack.md",
            "grid-storage-domain-reference.md",
            "grid-storage-regional-practice-reference.md",
            "grid-storage-quant-evidence.csv",
            "grid-storage-reference-data.json",
            "grid-storage-province-revenue-structure.md",
            "grid-storage-evidence-audit.md",
        ],
        "uncovered_or_low_coverage": {
            "上海": {
                "coverage_status": "no reusable benchmark card in current PDF/XLS source pack",
                "use_rule": "Use the general framework only; rely on official Shanghai policy, project feasibility report, operation agreement, settlement rules, and project price data.",
                "must_check": [
                    "capacity_payment",
                    "charge_discharge_settlement",
                    "per_kwh_reward_or_subsidy",
                    "guaranteed_calls",
                    "operator_floor_interaction",
                ],
            }
        },
        "province_benchmarks": benchmarks,
        "multi_source_revenue_comparisons": comparisons,
        "controlled_vocabulary": {key: sorted(value) for key, value in CONTROLLED.items()},
    }


def dominant_revenue_structure(rows: list[dict], province: str) -> str:
    labels = []
    for metric, label in [
        ("spot_revenue_wan", "现货套利"),
        ("primary_frequency_wan", "一次调频"),
        ("secondary_frequency_wan", "二次调频"),
        ("peak_shaving_wan", "调峰"),
        ("capacity_fee_wan", "容量补偿/容量电费"),
    ]:
        row = row_value(rows, province, metric)
        if row and row["value_num"] and float(row["value_num"]) > 0:
            labels.append(f"{label} {row['value_num']} 万")
    model = row_value(rows, province, "main_revenue_model_text")
    if model and model["value_raw"] != "NA":
        labels.append(model["value_raw"])
    return "；".join(labels) if labels else "NA"


def write_structure_markdown(rows: list[dict], data: dict) -> None:
    provinces = sorted(data["province_benchmarks"])
    lines = [
        "# Grid Storage Province Revenue Structure",
        "",
        "用途：从 v2 quant evidence 派生，供 standard/deep runtime 快速判断省份收益结构。所有数字均为弱证据，需由官方政策、项目文件、运营合同和节点价格回测校准。",
        "",
        "## XLS 省份收益结构",
        "",
        "| 省份 | 年收益 | IRR | 静态回收期 | 收益结构提示 |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    for province in provinces:
        annual = amount_text(row_value(rows, province, "annual_revenue_wan"))
        irr = amount_text(row_value(rows, province, "irr_pct"))
        payback = amount_text(row_value(rows, province, "static_payback_years"))
        lines.append(f"| {province} | {annual} | {irr} | {payback} | {dominant_revenue_structure(rows, province)} |")

    lines.extend([
        "",
        "## 多来源收益对照",
        "",
        "触发规则：同省命中 XLS benchmark 与 PDF/蒸馏稿 case model 时，standard 和 deep 报告均输出本表口径。",
        "",
        "| 省份 | 参考来源 | 口径类型 | 规模口径 | 总收益 | 收益结构 | 使用方式 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for province, entries in data["multi_source_revenue_comparisons"].items():
        for entry in entries:
            lines.append(
                f"| {province} | {entry['参考来源']} | {entry['口径类型']} | {entry['规模口径']} | {entry['总收益']} | {entry['收益结构']} | {entry['使用方式']} |"
            )

    STRUCTURE_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_audit_markdown(rows: list[dict]) -> None:
    by_source = Counter(row["source_type"] for row in rows)
    by_domain = Counter(row["evidence_domain"] for row in rows)
    xls_rows = [row for row in rows if row["source_type"] == "xls_benchmark"]
    xls_provinces = sorted({row["province"] for row in xls_rows})
    xls_metrics = sorted({row["metric"] for row in xls_rows})
    conflicts = [row for row in rows if row["source_conflict"] == "true"]

    lines = [
        "# Grid Storage Evidence Audit",
        "",
        "用途：从 `grid-storage-quant-evidence.csv` 派生，用于审阅 v2 schema 覆盖率、来源分布和冲突标记。",
        "",
        "## Source Coverage",
        "",
        "| source_type | rows |",
        "| :--- | ---: |",
    ]
    for source_type, count in sorted(by_source.items()):
        lines.append(f"| {source_type} | {count} |")

    lines.extend([
        "",
        "## Domain Coverage",
        "",
        "| evidence_domain | rows |",
        "| :--- | ---: |",
    ])
    for domain, count in sorted(by_domain.items()):
        lines.append(f"| {domain} | {count} |")

    lines.extend([
        "",
        "## XLS 覆盖率",
        "",
        f"- 省份数：{len(xls_provinces)}",
        f"- 指标数：{len(xls_metrics)}",
        f"- XLS evidence rows：{len(xls_rows)}",
        f"- 覆盖省份：{', '.join(xls_provinces)}",
        "",
        "## source_conflict",
        "",
        "| evidence_id | province | source_type | metric | source_anchor | value_raw |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for row in conflicts[:80]:
        lines.append(
            f"| {row['evidence_id']} | {row['province']} | {row['source_type']} | {row['metric']} | {row['source_anchor']} | {row['value_raw']} |"
        )

    AUDIT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    pdf_hash = sha256(PDF_SOURCE)
    xls_hash = sha256(XLS_SOURCE)
    rows = load_pdf_rows(pdf_hash) + build_xls_rows(xls_hash)
    rows.sort(key=lambda row: (row["source_type"], row["source_anchor"], row["province"], row["metric"], row["evidence_id"]))
    validate_rows(rows)
    write_csv(rows)
    data = build_reference_data(rows, pdf_hash, xls_hash)
    JSON_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    write_structure_markdown(rows, data)
    write_audit_markdown(rows)
    print(f"wrote {len(rows)} evidence rows")


if __name__ == "__main__":
    main()
