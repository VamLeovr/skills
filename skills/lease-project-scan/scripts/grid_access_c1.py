#!/usr/bin/env python3
"""Deterministic C1 bidirectional grid-access evaluator for lease-project-scan v3."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path
from typing import Any


def _ensure_runtime(required: tuple[str, ...] = ()) -> None:
    try:
        from scripts import _runtime
    except ImportError:
        try:
            import _runtime  # type: ignore[no-redef]
        except ImportError:
            return
    _runtime.ensure_runtime(required)


SCHEMA_VERSION = "grid_access_c1.v3"
SOURCE_READING_MANIFEST = "source_reading_manifest.json"
MISSING = ""

C1_HEADER = [
    "scenario_id",
    "year",
    "season",
    "operation_mode",
    "outage_equipment",
    "monitored_object",
    "monitored_object_type",
    "constraint_layer",
    "analysis_method",
    "limit_basis",
    "action",
    "storage_power_mw",
    "monitored_value_type",
    "monitored_value_mw",
    "limit_mw",
    "source_resolution_mw",
    "boundary_tolerance_mw",
    "reported_utilization_pct",
    "calculated_utilization_pct",
    "utilization_rounding_consistent",
    "headroom_mw",
    "reported_constraint_value_mw",
    "constraint_value_semantics",
    "normalized_restricted_power_mw",
    "physical_status",
    "status_code",
    "composite_status",
    "flow_direction",
    "action_change_text",
    "evidence_id",
    "pdf_page",
    "printed_page",
    "source_locator",
    "source_conflict",
]

SEASON_LABELS = {"summer_peak": "夏大", "winter_small": "冬小", "normal": "正常方式"}
LAYER_LABELS = {
    "station_transformer_balance": "站内主变负荷约束",
    "near_area_power_flow": "近区潮流断面",
    "load_balance": "主变负荷平衡",
}
METHOD_LABELS = {"load_balance": "负荷平衡校核", "power_flow": "潮流校核"}
COMPOSITE_LABELS = {
    "both_exceeded": "充放均超限",
    "discharge_exceeded": "放电超限",
    "charge_exceeded": "充电超限",
    "at_boundary": "触及边界",
    "within_limit": "双向通过",
}
STATUS_LABELS = {
    "exceeded": "超限",
    "at_boundary": "触及边界",
    "within_limit": "通过，有余量",
}


def first_value(row: dict[str, Any], keys: list[str], default: Any = "") -> Any:
    for key in keys:
        value = row.get(key)
        if value is not None and value != "":
            return value
    return default


def as_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, list):
        return "; ".join(as_text(item) for item in value if as_text(item))
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value).strip()


def parse_decimal(value: Any) -> Decimal | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    text = as_text(value).replace(",", "").replace("，", "")
    text = text.replace("％", "%").replace("MW", "").replace("mw", "").replace("%", "").strip()
    if not text:
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def decimal_text(value: Decimal | None, places: int = 2, trim: bool = True) -> str:
    if value is None:
        return MISSING
    quantized = value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)
    text = format(quantized, "f")
    if trim and "." in text:
        text = text.rstrip("0").rstrip(".")
    return "0" if text in {"", "-0"} else text


def signed_text(value: Decimal, places: int = 2) -> str:
    base = decimal_text(value, places=places)
    if value > 0:
        return f"+{base}"
    return base


def resolution_from_raw(value: Any) -> Decimal:
    number = parse_decimal(value)
    if number is None:
        return Decimal("1")
    exponent = number.as_tuple().exponent
    if not isinstance(exponent, int) or exponent >= 0:
        return Decimal("1")
    return Decimal(1).scaleb(exponent)


def action_name(value: Any) -> str:
    text = as_text(value).lower()
    if any(token in text for token in ["baseline", "base", "基准", "原始", "不考虑储能"]):
        return "baseline"
    if any(token in text for token in ["discharge", "放电", "放出", "放"]):
        return "discharge"
    if any(token in text for token in ["charge", "充电", "充入", "充"]):
        return "charge"
    return ""


def source_field(row: dict[str, Any], names: list[str]) -> tuple[Any, str]:
    for name in names:
        if name in row and row[name] not in (None, ""):
            return row[name], name
    return "", ""


def source_locator(row: dict[str, Any]) -> str:
    value = first_value(row, ["source_locator", "source_anchor", "locator", "source_table", "source_figure"])
    if value:
        return as_text(value)
    source = row.get("source")
    if isinstance(source, dict):
        return as_text(first_value(source, ["table", "figure", "locator", "anchor"]))
    return ""


def evidence_id(row: dict[str, Any]) -> str:
    value = first_value(row, ["evidence_id", "evidence_ids", "page_evidence_id"])
    if isinstance(value, list):
        return as_text(value[0]) if value else ""
    return as_text(value)


def scenario_is_complete(row: dict[str, Any]) -> bool:
    if not row["scenario_id"]:
        return False
    if not (row["year"] or row["season"] or row["operation_mode"]):
        return False
    mode = row["operation_mode"].upper()
    if ("N-1" in mode or "N-2" in mode) and not row["outage_equipment"]:
        return False
    return True


def evidence_is_traceable(row: dict[str, Any]) -> bool:
    return bool(row["evidence_id"] or (row["source_locator"] and (row["pdf_page"] or row["printed_page"] or row["source_file"])))


def units_are_compatible(row: dict[str, Any]) -> bool:
    value_unit = row["value_unit"].lower().replace("兆瓦", "mw")
    limit_unit = row["limit_unit"].lower().replace("兆瓦", "mw")
    if value_unit and limit_unit and value_unit != limit_unit:
        return False
    allowed = {"mw", "mvar", "kv", "a"}
    if value_unit and value_unit not in allowed:
        return False
    if limit_unit and limit_unit not in allowed:
        return False
    return bool(row["monitored_value_type"] and (value_unit == limit_unit or not value_unit or not limit_unit))


def parse_inventory(payload: dict[str, Any], rows: list[dict[str, Any]]) -> tuple[str, list[Any]]:
    inventory = payload.get("scenario_inventory", {})
    if isinstance(inventory, list):
        return ("partial" if rows else "not_assessed"), inventory
    if isinstance(inventory, dict):
        items = inventory.get("items") or inventory.get("scenarios") or []
        declared = as_text(inventory.get("status") or inventory.get("coverage_status"))
        if inventory.get("complete") is True:
            declared = "complete"
        elif inventory.get("complete") is False and not declared:
            declared = "partial"
        if declared not in {"complete", "partial", "not_assessed"}:
            declared = "partial" if rows else "not_assessed"
        return declared, list(items)
    return ("partial" if rows else "not_assessed"), []


def normalize_input_row(row: dict[str, Any], index: int) -> dict[str, Any]:
    scenario_id = as_text(first_value(row, ["scenario_id", "scenario", "case_id"])) or f"scenario-{index:03d}"
    operation_mode = as_text(first_value(row, ["operation_mode", "run_mode", "contingency", "operation"])).replace("正常方式", "normal")
    action = action_name(first_value(row, ["action", "storage_action", "condition"]))

    value_raw, value_key = source_field(
        row,
        ["monitored_value_mw", "monitored_value", "flow_mw", "flow", "station_load_mw", "station_load", "load_mw"],
    )
    limit_raw, limit_key = source_field(row, ["limit_mw", "limit", "capacity_mw", "capacity", "section_capacity_mw"])
    reported_constraint_raw, constraint_key = source_field(
        row,
        ["reported_constraint_value_mw", "constraint_margin_mw", "constraint_value_mw", "constraint_value", "restricted_power_mw"],
    )
    reported_utilization_raw = first_value(row, ["reported_utilization_pct", "utilization_pct", "reported_load_ratio_pct"])
    value_unit = as_text(first_value(row, ["monitored_value_unit", "value_unit", "flow_unit"], "MW")) or "MW"
    limit_unit = as_text(first_value(row, ["limit_unit", "capacity_unit", "section_capacity_unit"], "MW")) or "MW"
    monitored_value_type = as_text(first_value(row, ["monitored_value_type", "value_type", "flow_type"]))
    if not monitored_value_type:
        monitored_value_type = "station_load" if "load" in value_key else "active_power_flow"

    data: dict[str, Any] = {
        "scenario_id": scenario_id,
        "year": as_text(first_value(row, ["year", "planning_year"])),
        "season": as_text(first_value(row, ["season", "load_mode", "season_or_load_mode"])),
        "operation_mode": operation_mode,
        "outage_equipment": as_text(first_value(row, ["outage_equipment", "outage", "checking_equipment"])),
        "monitored_object": as_text(first_value(row, ["monitored_object", "monitored_equipment", "object", "equipment"])),
        "monitored_object_type": as_text(first_value(row, ["monitored_object_type", "object_type", "equipment_type"])),
        "constraint_layer": as_text(first_value(row, ["constraint_layer", "constraint_type", "layer"])),
        "analysis_method": as_text(first_value(row, ["analysis_method", "calculation_method", "method"])),
        "limit_basis": as_text(first_value(row, ["limit_basis", "capacity_basis", "limit_description"])),
        "action": action,
        "storage_power": parse_decimal(first_value(row, ["storage_power_mw", "storage_power", "action_power_mw", "power_mw"])),
        "monitored_value": parse_decimal(value_raw),
        "limit": parse_decimal(limit_raw),
        "monitored_value_type": monitored_value_type,
        "source_resolution_mw": first_value(row, ["source_resolution_mw", "resolution_mw"]),
        "value_raw": value_raw,
        "limit_raw": limit_raw,
        "value_unit": value_unit,
        "limit_unit": limit_unit,
        "reported_utilization": parse_decimal(reported_utilization_raw),
        "reported_utilization_raw": reported_utilization_raw,
        "reported_constraint": parse_decimal(reported_constraint_raw),
        "constraint_key": constraint_key,
        "constraint_value_semantics": as_text(first_value(row, ["constraint_value_semantics", "constraint_semantics"])),
        "flow_direction": as_text(first_value(row, ["flow_direction", "direction", "power_direction"])),
        "evidence_id": evidence_id(row),
        "source_file": as_text(first_value(row, ["source_file", "file", "source_document"])),
        "pdf_page": as_text(first_value(row, ["pdf_page", "source_page", "page", "pdf_page_no"])),
        "printed_page": as_text(first_value(row, ["printed_page", "report_page", "printed_page_no"])),
        "source_locator": source_locator(row),
        "source_conflict": as_text(first_value(row, ["source_conflict", "conflict"])),
    }
    if not data["constraint_value_semantics"]:
        if "restricted" in constraint_key:
            data["constraint_value_semantics"] = "explicit_restricted_power"
        elif "margin" in constraint_key or "constraint" in constraint_key:
            data["constraint_value_semantics"] = "negative_means_restricted"
    if data["action"] == "baseline" and data["storage_power"] is None:
        data["storage_power"] = Decimal("0")
    return data


def row_eligibility(row: dict[str, Any]) -> tuple[bool, list[str]]:
    reasons: list[str] = []
    if not row["limit"] or row["limit"] <= 0:
        reasons.append("missing_or_nonpositive_limit")
    if row["monitored_value"] is None:
        reasons.append("missing_monitored_value")
    if not scenario_is_complete(row):
        reasons.append("incomplete_scenario_identity")
    if not row["action"]:
        reasons.append("missing_action_label")
    if row["action"] != "baseline" and row["storage_power"] is None:
        reasons.append("missing_storage_power")
    if not row["monitored_object"]:
        reasons.append("missing_monitored_object")
    if not row["monitored_object_type"]:
        reasons.append("missing_monitored_object_type")
    if not row["constraint_layer"]:
        reasons.append("missing_constraint_layer")
    if not row["analysis_method"]:
        reasons.append("missing_analysis_method")
    if not units_are_compatible(row):
        reasons.append("incompatible_or_missing_units")
    if not evidence_is_traceable(row):
        reasons.append("missing_evidence_locator")
    return not reasons, reasons


def calculate_row(row: dict[str, Any]) -> None:
    value = row["monitored_value"]
    limit = row["limit"]
    value_res = parse_decimal(row.get("source_resolution_mw")) or resolution_from_raw(row["value_raw"])
    limit_res = resolution_from_raw(row["limit_raw"])
    row["source_resolution"] = max(value_res, limit_res)
    row["boundary_tolerance"] = row["source_resolution"] / Decimal("2")
    row["calculated_utilization"] = abs(value) / limit * Decimal("100")
    row["headroom"] = limit - abs(value)

    if row["headroom"] > row["boundary_tolerance"]:
        row["status_code"] = "within_limit"
    elif abs(row["headroom"]) <= row["boundary_tolerance"]:
        row["status_code"] = "at_boundary"
    else:
        row["status_code"] = "exceeded"
    row["physical_status"] = STATUS_LABELS[row["status_code"]]

    if row["reported_utilization"] is not None:
        raw = as_text(row["reported_utilization_raw"])
        precision = len(raw.split(".", 1)[1].replace("%", "")) if "." in raw else 0
        tolerance = Decimal("0.5") * Decimal(1).scaleb(-precision)
        consistent = abs(row["calculated_utilization"] - row["reported_utilization"]) <= tolerance + Decimal("1e-7")
        row["utilization_rounding_consistent"] = "true" if consistent else "false"
    else:
        row["utilization_rounding_consistent"] = ""

    if row["reported_constraint"] is not None:
        if row["constraint_value_semantics"] == "negative_means_restricted":
            restricted = max(Decimal("0"), -row["reported_constraint"])
        else:
            restricted = max(Decimal("0"), row["reported_constraint"])
    elif row["status_code"] == "exceeded":
        restricted = max(Decimal("0"), -row["headroom"])
    else:
        restricted = Decimal("0")
    row["normalized_restricted_power"] = restricted


def format_action_change(baseline_val: Decimal | None, target_val: Decimal | None) -> tuple[str, str]:
    """Describe baseline -> target flow change, handling sign reversal accurately."""
    if baseline_val is None or target_val is None:
        return "", ""
    b_txt = decimal_text(baseline_val)
    t_txt = decimal_text(target_val)
    net_delta = target_val - baseline_val
    abs_b = abs(baseline_val)
    abs_t = abs(target_val)
    if baseline_val * target_val < 0:
        abs_verb = "增至" if abs_t > abs_b else "降至" if abs_t < abs_b else "维持"
        text = (
            f"潮流反向：由 {b_txt} MW 反向至 {t_txt} MW"
            f"（绝对负载由 {decimal_text(abs_b)} MW {abs_verb} {decimal_text(abs_t)} MW，净变化 {signed_text(net_delta)} MW）"
        )
        return "reversed", text
    verb = "增加至" if abs_t > abs_b else "降至" if abs_t < abs_b else "维持在"
    abs_delta = abs_t - abs_b
    text = f"由 {b_txt} MW {verb} {t_txt} MW（净变化 {signed_text(net_delta)} MW，绝对负载变化 {signed_text(abs_delta)} MW）"
    return "same_direction", text


def composite_status(charge: dict[str, Any] | None, discharge: dict[str, Any] | None) -> str:
    c_st = charge["status_code"] if charge else None
    d_st = discharge["status_code"] if discharge else None
    if c_st == "exceeded" and d_st == "exceeded":
        return "both_exceeded"
    if d_st == "exceeded":
        return "discharge_exceeded"
    if c_st == "exceeded":
        return "charge_exceeded"
    if c_st == "at_boundary" or d_st == "at_boundary":
        return "at_boundary"
    return "within_limit"


def group_key(row: dict[str, Any]) -> tuple[str, ...]:
    return (
        row["scenario_id"],
        row["monitored_object"],
        row["monitored_object_type"],
        row["constraint_layer"],
        row["analysis_method"],
        row["limit_basis"],
        row["monitored_value_type"],
    )


def evaluate_scenarios(eligible_rows: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    groups: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
    for row in eligible_rows:
        groups[group_key(row)].append(row)

    scenarios: list[dict[str, Any]] = []
    comparison_sets: list[dict[str, Any]] = []
    comparison_exclusions: list[dict[str, Any]] = []

    for key, rows in groups.items():
        baseline = next((r for r in rows if r["action"] == "baseline"), None)
        charges = [r for r in rows if r["action"] == "charge"]
        discharges = [r for r in rows if r["action"] == "discharge"]
        charge = charges[0] if charges else None
        discharge = discharges[0] if discharges else None

        if charge and discharge and charge["storage_power"] != discharge["storage_power"]:
            comparison_exclusions.append({"comparison_key": "|".join(key), "reason": "mismatched_charge_discharge_power_magnitudes", "scenario_id": key[0]})
        elif charge and discharge:
            comparison_sets.append({"key": "|".join(key), "scenario_id": key[0], "type": "charge_discharge_pair", "row_count": 2})

        if baseline and (charge or discharge):
            comparison_sets.append({"key": "|".join(key), "scenario_id": key[0], "type": "baseline_action", "row_count": 1 + int(bool(charge)) + int(bool(discharge))})

        comp_status = composite_status(charge, discharge)
        for action_row in rows:
            action_row["composite_status"] = comp_status
            if baseline and action_row["action"] != "baseline":
                flow_dir, change_txt = format_action_change(baseline["monitored_value"], action_row["monitored_value"])
                action_row["flow_direction"] = action_row["flow_direction"] or flow_dir
                action_row["action_change_text"] = change_txt

        def action_metrics(r: dict[str, Any] | None) -> dict[str, Any] | None:
            if not r:
                return None
            return {
                "storage_power_mw": float(r["storage_power"]) if r["storage_power"] is not None else 0.0,
                "monitored_value_mw": float(r["monitored_value"]),
                "limit_mw": float(r["limit"]),
                "utilization_pct": float(decimal_text(r["calculated_utilization"], places=2, trim=False)),
                "headroom_mw": float(decimal_text(r["headroom"], places=2)),
                "restricted_power_mw": float(decimal_text(r["normalized_restricted_power"], places=2)),
                "status": r["status_code"],
                "status_label": r["physical_status"],
                "action_change_text": r.get("action_change_text", ""),
                "flow_direction": r.get("flow_direction", ""),
                "evidence_id": r["evidence_id"],
                "source_locator": r["source_locator"],
            }

        c_metrics = action_metrics(charge)
        d_metrics = action_metrics(discharge)
        b_metrics = action_metrics(baseline)
        worst_restricted = max(
            [m["restricted_power_mw"] for m in (c_metrics, d_metrics) if m is not None] or [0.0]
        )
        max_util = max(
            [m["utilization_pct"] for m in (c_metrics, d_metrics, b_metrics) if m is not None] or [0.0]
        )
        min_headroom = min(
            [m["headroom_mw"] for m in (c_metrics, d_metrics, b_metrics) if m is not None] or [0.0]
        )
        impact_notes: list[str] = []
        if d_metrics and d_metrics["status"] == "exceeded":
            impact_notes.append(
                f"放电工况超限（负载率 {d_metrics['utilization_pct']:.2f}%，余量 {decimal_text(discharge['headroom'])} MW，受限 {decimal_text(discharge['normalized_restricted_power'])} MW），存在满功率送出受阻/限放风险"
            )
        if c_metrics and c_metrics["status"] == "exceeded":
            impact_notes.append(
                f"充电工况超限（负载率 {c_metrics['utilization_pct']:.2f}%，余量 {decimal_text(charge['headroom'])} MW，受限 {decimal_text(charge['normalized_restricted_power'])} MW），存在满功率下网受阻/限充风险"
            )
        if not impact_notes and comp_status == "at_boundary":
            impact_notes.append("充/放工况触及设备或断面热稳边界（余量在分辨率容差内），需关注运行方式变化")
        if not impact_notes:
            impact_notes.append("充、放双向潮流/负荷均在限值内运行")

        rep = rows[0]
        scenarios.append(
            {
                "scenario_id": rep["scenario_id"],
                "year": rep["year"],
                "season": rep["season"],
                "operation_mode": rep["operation_mode"],
                "outage_equipment": rep["outage_equipment"],
                "monitored_object": rep["monitored_object"],
                "monitored_object_type": rep["monitored_object_type"],
                "constraint_layer": rep["constraint_layer"],
                "analysis_method": rep["analysis_method"],
                "limit_mw": float(rep["limit"]),
                "composite_status": comp_status,
                "composite_status_label": COMPOSITE_LABELS[comp_status],
                "restricted_power_mw": worst_restricted,
                "max_utilization_pct": max_util,
                "min_headroom_mw": min_headroom,
                "curtailment_impact": "；".join(impact_notes),
                "baseline": b_metrics,
                "charge": c_metrics,
                "discharge": d_metrics,
            }
        )

    scenarios.sort(key=lambda s: (-s["restricted_power_mw"], -s["max_utilization_pct"], s["scenario_id"]))
    return scenarios, comparison_sets, comparison_exclusions


def normalize_conflicts(payload: dict[str, Any], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    conflicts: list[dict[str, Any]] = []
    raw_conflicts = payload.get("source_conflicts", [])
    if isinstance(raw_conflicts, dict):
        raw_conflicts = [raw_conflicts]
    for conflict in raw_conflicts:
        conflicts.append(dict(conflict) if isinstance(conflict, dict) else {"message": as_text(conflict)})
    for claim in payload.get("narrative_claims", []) or []:
        if isinstance(claim, dict) and (claim.get("conflict") or claim.get("source_conflict")):
            conflicts.append(
                {
                    "conflict_id": claim.get("claim_id", "narrative-conflict"),
                    "message": claim.get("source_conflict") or claim.get("text") or "叙述与表格口径存在冲突。",
                    "source_locator": claim.get("source_locator", ""),
                }
            )
    for row in rows:
        if row["source_conflict"]:
            conflicts.append(
                {
                    "conflict_id": f"row-{row['scenario_id']}",
                    "message": row["source_conflict"],
                    "scenario_id": row["scenario_id"],
                    "source_locator": row["source_locator"],
                }
            )
    unique: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in conflicts:
        key = json.dumps(item, ensure_ascii=False, sort_keys=True)
        if key not in seen:
            unique.append(item)
            seen.add(key)
    return unique


def gate_results(rows: list[dict[str, Any]], comparison_sets: list[dict[str, Any]], exclusions: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    valid = [r for r in rows if r.get("eligible")]
    return {
        "equipment_or_section_limit": {"passed": bool(valid), "eligible_rows": len(valid), "reason": "存在正数限值" if valid else "无正数限值行"},
        "scenario_identity": {"passed": bool(valid) and all(scenario_is_complete(r) for r in valid), "reason": "场景身份字段完整" if valid else "无完整工况"},
        "comparable_operating_points": {"passed": bool(comparison_sets), "comparison_sets": len(comparison_sets), "mismatched_pairs": len(exclusions), "reason": "存在可比较运行点" if comparison_sets else "无合格比较集"},
        "action_labels": {"passed": bool(valid) and all(r["action"] in {"charge", "discharge", "baseline"} for r in valid), "reason": "动作标签清晰" if valid else "无动作标签"},
        "compatible_units": {"passed": bool(valid) and all(units_are_compatible(r) for r in valid), "reason": "监测值与限值单位兼容" if valid else "单位不兼容"},
        "evidence_traceability": {"passed": bool(valid) and all(evidence_is_traceable(r) for r in valid), "reason": "证据可追溯" if valid else "缺少证据定位"},
    }


def build_anchors(scenarios: list[dict[str, Any]]) -> list[dict[str, Any]]:
    anchors: list[dict[str, Any]] = []
    if not scenarios:
        return anchors
    head = scenarios[0]
    sid = head["scenario_id"]
    if head["discharge"] and head["discharge"]["status"] == "exceeded":
        target = head["discharge"]
        prefix = f"{sid}_discharge"
    elif head["charge"] and head["charge"]["status"] == "exceeded":
        target = head["charge"]
        prefix = f"{sid}_charge"
    else:
        candidates = [
            (head["discharge"], f"{sid}_discharge"),
            (head["charge"], f"{sid}_charge"),
            (head["baseline"], f"{sid}_baseline"),
        ]
        valid = [(m, p) for m, p in candidates if m is not None]
        target, prefix = max(valid, key=lambda x: x[0]["utilization_pct"])

    anchors.extend(
        [
            {"key": f"{prefix}_utilization_pct", "value": target["utilization_pct"], "unit": "%", "decimals": 2, "display": f"{target['utilization_pct']:.2f}%", "section_id": "grid_access", "prose": True},
            {"key": f"{prefix}_headroom_mw", "value": target["headroom_mw"], "unit": "MW", "decimals": 2, "display": f"{decimal_text(Decimal(str(target['headroom_mw'])), 2)} MW", "section_id": "grid_access", "prose": True},
        ]
    )
    if target["restricted_power_mw"] > 0:
        anchors.append({"key": f"{prefix}_restricted_power_mw", "value": target["restricted_power_mw"], "unit": "MW", "decimals": 2, "display": f"{decimal_text(Decimal(str(target['restricted_power_mw'])), 2)} MW", "section_id": "grid_access", "prose": True})

    for sc in scenarios:
        for role in ("charge", "discharge"):
            m = sc.get(role)
            if m is None:
                continue
            anchors.append({"key": f"{sc['scenario_id']}_{role}_value_mw", "value": m["monitored_value_mw"], "unit": "MW", "decimals": 2, "display": f"{decimal_text(Decimal(str(m['monitored_value_mw'])), 2)} MW", "section_id": "grid_access", "prose": False})
            anchors.append({"key": f"{sc['scenario_id']}_{role}_util_pct", "value": m["utilization_pct"], "unit": "%", "decimals": 2, "display": f"{m['utilization_pct']:.2f}%", "section_id": "grid_access", "prose": False})
    return anchors


_SEVERITY_RANK = {"both_exceeded": 0, "discharge_exceeded": 1, "charge_exceeded": 2, "at_boundary": 3}


def _sanitize_table_cell(text: Any) -> str:
    cleaned = re.sub(r"\s*[~～]\s*", " - ", str(text or ""))
    return re.sub(r"\s+", " ", cleaned).strip()


def _max_cd_util(sc: dict[str, Any]) -> float:
    vals = [float(sc[k]["utilization_pct"]) for k in ("charge", "discharge") if isinstance(sc.get(k), dict) and sc[k].get("utilization_pct") is not None]
    return max(vals) if vals else float(sc.get("max_utilization_pct") or 0.0)


def render_c1_table(scenarios: list[dict[str, Any]], full_table: bool = False) -> str:
    def fmt_action(m: dict[str, Any] | None) -> str:
        return "未披露" if m is None else f"{decimal_text(Decimal(str(m['monitored_value_mw'])))} MW ({m['utilization_pct']:.2f}%)"

    if len(scenarios) <= 12 or full_table:
        display_rows, rem_cnt = scenarios, 0
    else:
        non_within = sorted(
            (s for s in scenarios if s.get("composite_status") != "within_limit"),
            key=lambda s: (_SEVERITY_RANK.get(s.get("composite_status", ""), 9), -_max_cd_util(s), -float(s.get("restricted_power_mw") or 0.0), s.get("scenario_id", "")),
        )
        within_sorted = sorted((s for s in scenarios if s.get("composite_status") == "within_limit"), key=lambda s: (-_max_cd_util(s), s.get("scenario_id", "")))
        display_rows = non_within + within_sorted[:5]
        rem_cnt = max(0, len(within_sorted) - 5)

    lines = [
        "<!-- engine:c1 -->",
        "| 场景 | 年份/运行方式 | 监测对象 | 基准(MW) | 充电(MW/负载率) | 放电(MW/负载率) | 限值(MW) | 综合状态 | 受限功率(MW) |",
        "| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |",
    ]
    for sc in display_rows:
        season = SEASON_LABELS.get(sc["season"], sc["season"])
        mode = _sanitize_table_cell(f"{sc['year']} {season} {sc['operation_mode']}")
        sid, obj, comp_cn = _sanitize_table_cell(sc["scenario_id"]), _sanitize_table_cell(sc["monitored_object"]), _sanitize_table_cell(sc["composite_status_label"])
        base_txt = f"{decimal_text(Decimal(str(sc['baseline']['monitored_value_mw'])))} MW" if sc["baseline"] else "未披露"
        limit_txt, rest_txt = decimal_text(Decimal(str(sc["limit_mw"]))), decimal_text(Decimal(str(sc["restricted_power_mw"])))
        lines.append(f"| {sid} | {mode} | {obj} | {base_txt} | {fmt_action(sc['charge'])} | {fmt_action(sc['discharge'])} | {limit_txt} | {comp_cn} | {rest_txt} |")
    if rem_cnt > 0:
        lines.append(f"| SUMMARY-PASS | - | 其余 {rem_cnt} 项双向通过工况（全量明细见 c1_results.json） | - | - | - | - | 双向通过 | 0 |")
    lines.append("<!-- /engine -->")
    return "\n".join(lines) + "\n"


def render_summary_md(results: dict[str, Any], table_md: str) -> str:
    summary = results["summary"]
    lines = [
        "# C1 双向接入系统定量核验摘要",
        "",
        f"- 支持性判断：{'支持' if results['support_status'] == 'supported' else '不支持'}（覆盖：{results['coverage_status']}，口径核对：{results['reconciliation_status']}）",
        f"- 评估场景数：{summary['scenario_count']}（超限场景：{summary['exceeded_scenario_count']}，触及边界：{summary['boundary_scenario_count']}）",
        "",
        table_md.rstrip(),
        "",
        "## 逐场景双向校核明细",
        "",
    ]
    for sc in results["scenarios"]:
        lines.append(f"### {sc['scenario_id']}（{sc['composite_status_label']}）")
        lines.append(f"- 约束判断：{sc['curtailment_impact']}")
        for role, label in (("charge", "满充"), ("discharge", "满放")):
            m = sc.get(role)
            if m and m.get("action_change_text"):
                lines.append(f"- {label}相对基准：{m['action_change_text']}")
        lines.append("")
    if results["source_conflicts"]:
        lines.append("## 源表冲突提示")
        for c in results["source_conflicts"]:
            lines.append(f"- {c.get('message', '')} {c.get('source_locator', '')}".strip())
        lines.append("")
    return "\n".join(lines)


def output_csv_row(row: dict[str, Any]) -> dict[str, str]:
    return {
        "scenario_id": row["scenario_id"],
        "year": row["year"],
        "season": row["season"],
        "operation_mode": row["operation_mode"],
        "outage_equipment": row["outage_equipment"],
        "monitored_object": row["monitored_object"],
        "monitored_object_type": row["monitored_object_type"],
        "constraint_layer": row["constraint_layer"],
        "analysis_method": row["analysis_method"],
        "limit_basis": row["limit_basis"],
        "action": row["action"],
        "storage_power_mw": decimal_text(row["storage_power"]),
        "monitored_value_type": row["monitored_value_type"],
        "monitored_value_mw": decimal_text(row["monitored_value"]),
        "limit_mw": decimal_text(row["limit"]),
        "source_resolution_mw": decimal_text(row.get("source_resolution")),
        "boundary_tolerance_mw": decimal_text(row.get("boundary_tolerance")),
        "reported_utilization_pct": decimal_text(row.get("reported_utilization")),
        "calculated_utilization_pct": decimal_text(row.get("calculated_utilization"), places=2, trim=False),
        "utilization_rounding_consistent": row.get("utilization_rounding_consistent", ""),
        "headroom_mw": decimal_text(row.get("headroom")),
        "reported_constraint_value_mw": decimal_text(row.get("reported_constraint")),
        "constraint_value_semantics": row.get("constraint_value_semantics", ""),
        "normalized_restricted_power_mw": decimal_text(row.get("normalized_restricted_power")),
        "physical_status": row.get("physical_status", ""),
        "status_code": row.get("status_code", ""),
        "composite_status": row.get("composite_status", ""),
        "flow_direction": row.get("flow_direction", ""),
        "action_change_text": row.get("action_change_text", ""),
        "evidence_id": row["evidence_id"],
        "pdf_page": row["pdf_page"],
        "printed_page": row["printed_page"],
        "source_locator": row["source_locator"],
        "source_conflict": row["source_conflict"],
    }


def run_c1(facts_path: Path, out_dir: Path, run_dir: Path | None = None, full_table: bool = False) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    if facts_path.exists():
        payload = json.loads(facts_path.read_text(encoding="utf-8"))
    raw_rows = payload.get("scenario_rows") or payload.get("rows") or []
    if not isinstance(raw_rows, list):
        raw_rows = []
    normalized = [normalize_input_row(r, i) for i, r in enumerate(raw_rows, start=1) if isinstance(r, dict)]
    conflicts = normalize_conflicts(payload, normalized)

    excluded_rows: list[dict[str, Any]] = []
    eligible_rows: list[dict[str, Any]] = []
    for idx, row in enumerate(normalized, start=1):
        ok, reasons = row_eligibility(row)
        row["eligible"] = ok
        if not ok:
            excluded_rows.append({"row_index": idx, "scenario_id": row["scenario_id"], "reasons": reasons})
            continue
        calculate_row(row)
        eligible_rows.append(row)

    scenarios, comparison_sets, comparison_exclusions = evaluate_scenarios(eligible_rows)
    declared_coverage, inventory_items = parse_inventory(payload, normalized)
    gates = gate_results(eligible_rows, comparison_sets, comparison_exclusions)
    support_status = "supported" if all(g.get("passed") for g in gates.values()) else "unsupported"
    reconciliation_status = "conflicted" if conflicts else ("clear" if normalized else "not_assessed")

    exceeded_cnt = sum(1 for s in scenarios if s["composite_status"] in {"both_exceeded", "discharge_exceeded", "charge_exceeded"})
    boundary_cnt = sum(1 for s in scenarios if s["composite_status"] == "at_boundary")
    summary = {
        "scenario_count": len(scenarios),
        "eligible_row_count": len(eligible_rows),
        "excluded_row_count": len(excluded_rows),
        "exceeded_scenario_count": exceeded_cnt,
        "boundary_scenario_count": boundary_cnt,
        "worst_scenario_id": scenarios[0]["scenario_id"] if scenarios else "",
        "worst_composite_status": scenarios[0]["composite_status"] if scenarios else "not_assessed",
        "max_restricted_power_mw": scenarios[0]["restricted_power_mw"] if scenarios else 0.0,
    }

    anchors = build_anchors(scenarios)
    src_hash = "sha256:" + hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
    manifest_path = (run_dir / SOURCE_READING_MANIFEST) if run_dir else None
    manifest_h = ("sha256:" + hashlib.sha256(manifest_path.read_bytes()).hexdigest()) if (manifest_path and manifest_path.is_file()) else ""

    results: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "engine": "c1",
        "table_file": "c1.table.md",
        "source_hash": src_hash,
        "source_reading_manifest_hash": manifest_h,
        "support_status": support_status,
        "coverage_status": declared_coverage,
        "reconciliation_status": reconciliation_status,
        "gate_results": gates,
        "scenario_inventory": inventory_items,
        "scenarios": scenarios,
        "summary": summary,
        "anchors": anchors,
        "source_conflicts": conflicts,
        "excluded_rows": excluded_rows + comparison_exclusions,
        "evidence_ids": sorted({r["evidence_id"] for r in eligible_rows if r["evidence_id"]}),
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    table_md = render_c1_table(scenarios, full_table=full_table)
    (out_dir / "c1_results.json").write_text(json.dumps(results, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (out_dir / "c1_scenario_matrix.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=C1_HEADER)
        writer.writeheader()
        writer.writerows(output_csv_row(r) for r in eligible_rows)
    (out_dir / "c1.table.md").write_text(table_md, encoding="utf-8")
    (out_dir / "c1_summary.md").write_text(render_summary_md(results, table_md), encoding="utf-8")
    if out_dir.parent.name == "modules" and (out_dir.parent.parent / "file_manifest.json").is_file():
        try:
            try:
                from scripts import doc_tool
            except ImportError:
                import doc_tool  # type: ignore[no-redef]
            rec_fn = getattr(doc_tool, "record_executed_module", None)
            if callable(rec_fn):
                rec_fn(out_dir.parent.parent, "grid_access", "ready")
        except Exception:
            pass
    return results


def main(argv: list[str] | None = None) -> int:
    _ensure_runtime(())
    parser = argparse.ArgumentParser(description="Bidirectional C1 grid-access evaluator.")
    parser.add_argument("--run", type=Path, help="Run directory containing modules/grid_access/grid_access_facts.json")
    parser.add_argument("--facts", type=Path, help="Direct path to grid_access_facts.json")
    parser.add_argument("--out-dir", type=Path, help="Output directory (defaults to <run>/modules/grid_access or <facts_dir>)")
    parser.add_argument("--full-table", action="store_true", default=False, help="Render all rows in c1.table.md without compact summary")
    args = parser.parse_args(argv)

    if not args.run and not args.facts:
        parser.error("Must specify either --run or --facts")
    facts_path = args.facts if args.facts else (args.run / "modules" / "grid_access" / "grid_access_facts.json")
    if args.out_dir:
        out_dir = args.out_dir
    elif args.run:
        out_dir = args.run / "modules" / "grid_access"
    else:
        out_dir = facts_path.parent

    res = run_c1(facts_path, out_dir, run_dir=args.run, full_table=args.full_table)
    print(json.dumps({"engine": "c1", "support_status": res["support_status"], "worst_composite_status": res["summary"]["worst_composite_status"], "max_restricted_power_mw": res["summary"]["max_restricted_power_mw"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
