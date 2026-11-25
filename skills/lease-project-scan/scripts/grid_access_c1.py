#!/usr/bin/env python3
"""Deterministic C1 post-processor for report-derived grid-access results.

The A layer owns source extraction and evidence alignment.  This module only
consumes normalized rows from ``modules/grid_access/grid_access_facts.json``
and writes the three C1 artifacts described by the grid-access contract.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any


SCHEMA_VERSION = "grid_access_c1.v1"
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
    "flow_direction",
    "comparison_basis",
    "endpoint_loading_difference_mw",
    "storage_action_swing_mw",
    "endpoint_order",
    "charge_vs_baseline_mw",
    "discharge_vs_baseline_mw",
    "action_effect",
    "evidence_id",
    "pdf_page",
    "printed_page",
    "source_locator",
    "source_conflict",
]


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
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return None
    text = as_text(value).replace(",", "").replace("，", "")
    text = text.replace("％", "%").replace("MW", "").replace("mw", "")
    text = text.replace("%", "").strip()
    if not text:
        return None
    try:
        return Decimal(text)
    except InvalidOperation:
        return None


def decimal_text(value: Decimal | None, places: int = 6) -> str:
    if value is None:
        return MISSING
    quantized = value.quantize(Decimal(1).scaleb(-places))
    text = format(quantized, "f").rstrip("0").rstrip(".")
    return "0" if text in {"", "-0"} else text


def resolution_from_raw(value: Any) -> Decimal:
    number = parse_decimal(value)
    if number is None:
        return Decimal("1")
    exponent = number.as_tuple().exponent
    if exponent >= 0:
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


def action_label(action: str) -> str:
    return {"charge": "充电", "discharge": "放电", "baseline": "基准"}.get(action, action)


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
        table = first_value(source, ["table", "figure", "locator", "anchor"])
        return as_text(table)
    return ""


def evidence_id(row: dict[str, Any]) -> str:
    value = first_value(row, ["evidence_id", "evidence_ids", "page_evidence_id"])
    if isinstance(value, list):
        return as_text(value[0]) if value else ""
    return as_text(value)


def page_value(row: dict[str, Any], names: list[str]) -> str:
    value = first_value(row, names)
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
    if value_unit and value_unit not in {"mw", "mvar", "kv", "a"}:
        return False
    if limit_unit and limit_unit not in {"mw", "mvar", "kv", "a"}:
        return False
    return bool(row["monitored_value_type"] and (value_unit == limit_unit or not value_unit or not limit_unit))


def parse_inventory(payload: dict[str, Any], rows: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    inventory = payload.get("scenario_inventory", {})
    if isinstance(inventory, list):
        declared = "partial"
        items = inventory
    elif isinstance(inventory, dict):
        items = inventory.get("items") or inventory.get("scenarios") or []
        declared = as_text(inventory.get("status") or inventory.get("coverage_status"))
        complete = inventory.get("complete")
        if complete is True:
            declared = "complete"
        elif complete is False and not declared:
            declared = "partial"
    else:
        items = []
        declared = ""
    declared = declared if declared in {"complete", "partial", "not_assessed"} else ""
    if not rows:
        return "not_assessed", items
    if not declared:
        declared = "partial"
    return declared, items


def normalize_input_row(row: dict[str, Any], index: int) -> dict[str, Any]:
    scenario_id = as_text(first_value(row, ["scenario_id", "scenario", "case_id"])) or f"scenario-{index:03d}"
    operation_mode = as_text(first_value(row, ["operation_mode", "run_mode", "contingency", "operation"])).replace("正常方式", "normal")
    action_raw = first_value(row, ["action", "storage_action", "condition"])
    action = action_name(action_raw)

    value_raw, value_key = source_field(
        row,
        [
            "monitored_value_mw",
            "monitored_value",
            "flow_mw",
            "flow",
            "station_load_mw",
            "station_load",
            "load_mw",
        ],
    )
    limit_raw, limit_key = source_field(row, ["limit_mw", "limit", "capacity_mw", "capacity", "section_capacity_mw"])
    reported_constraint_raw, constraint_key = source_field(
        row,
        [
            "reported_constraint_value_mw",
            "constraint_margin_mw",
            "constraint_value_mw",
            "constraint_value",
            "restricted_power_mw",
        ],
    )
    reported_utilization_raw = first_value(row, ["reported_utilization_pct", "utilization_pct", "reported_load_ratio_pct"])
    value_unit = as_text(first_value(row, ["monitored_value_unit", "value_unit", "flow_unit"], "MW")) or "MW"
    limit_unit = as_text(first_value(row, ["limit_unit", "capacity_unit", "section_capacity_unit"], "MW")) or "MW"
    monitored_value_type = as_text(first_value(row, ["monitored_value_type", "value_type", "flow_type"]))
    if not monitored_value_type:
        monitored_value_type = "station_load" if "load" in value_key else "active_power_flow"
    if value_key.endswith("_mw") or limit_key.endswith("_mw"):
        value_unit = value_unit or "MW"
        limit_unit = limit_unit or "MW"

    row_data: dict[str, Any] = {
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
        "reported_constraint_raw": reported_constraint_raw,
        "constraint_key": constraint_key,
        "constraint_value_semantics": as_text(first_value(row, ["constraint_value_semantics", "constraint_semantics"])),
        "flow_direction": as_text(first_value(row, ["flow_direction", "direction", "power_direction"])),
        "evidence_id": evidence_id(row),
        "source_file": as_text(first_value(row, ["source_file", "file", "source_document"])),
        "pdf_page": page_value(row, ["pdf_page", "source_page", "page", "pdf_page_no"]),
        "printed_page": page_value(row, ["printed_page", "report_page", "printed_page_no"]),
        "source_locator": source_locator(row),
        "source_conflict": as_text(first_value(row, ["source_conflict", "conflict"])),
    }
    if not row_data["constraint_value_semantics"]:
        if "restricted" in constraint_key:
            row_data["constraint_value_semantics"] = "explicit_restricted_power"
        elif "margin" in constraint_key or "constraint" in constraint_key:
            row_data["constraint_value_semantics"] = "negative_means_restricted"
    if row_data["action"] == "baseline" and row_data["storage_power"] is None:
        row_data["storage_power"] = Decimal("0")
    return row_data


def output_row(row: dict[str, Any]) -> dict[str, str]:
    value = row["monitored_value"]
    limit = row["limit"]
    headroom = row.get("headroom")
    calculated_utilization = row.get("calculated_utilization")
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
        "monitored_value_mw": decimal_text(value),
        "limit_mw": decimal_text(limit),
        "source_resolution_mw": decimal_text(row.get("source_resolution")),
        "boundary_tolerance_mw": decimal_text(row.get("boundary_tolerance")),
        "reported_utilization_pct": decimal_text(row.get("reported_utilization")),
        "calculated_utilization_pct": decimal_text(calculated_utilization),
        "utilization_rounding_consistent": row.get("utilization_rounding_consistent", ""),
        "headroom_mw": decimal_text(headroom),
        "reported_constraint_value_mw": decimal_text(row.get("reported_constraint")),
        "constraint_value_semantics": row.get("constraint_value_semantics", ""),
        "normalized_restricted_power_mw": decimal_text(row.get("normalized_restricted_power")),
        "physical_status": row.get("physical_status", ""),
        "flow_direction": row.get("flow_direction", ""),
        "comparison_basis": row.get("comparison_basis", "none"),
        "endpoint_loading_difference_mw": decimal_text(row.get("endpoint_loading_difference")),
        "storage_action_swing_mw": decimal_text(row.get("storage_action_swing")),
        "endpoint_order": row.get("endpoint_order", ""),
        "charge_vs_baseline_mw": decimal_text(row.get("charge_vs_baseline")),
        "discharge_vs_baseline_mw": decimal_text(row.get("discharge_vs_baseline")),
        "action_effect": row.get("action_effect", ""),
        "evidence_id": row["evidence_id"],
        "pdf_page": row["pdf_page"],
        "printed_page": row["printed_page"],
        "source_locator": row["source_locator"],
        "source_conflict": row["source_conflict"],
    }


def group_key(row: dict[str, Any]) -> tuple[str, ...]:
    return (
        row["scenario_id"],
        row["monitored_object"],
        row["monitored_object_type"],
        row["constraint_layer"],
        row["analysis_method"],
        row["limit_basis"],
        row["monitored_value_type"],
        row["source_locator"],
    )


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
    value_resolution = parse_decimal(row.get("source_resolution_mw"))
    if value_resolution is None:
        value_resolution = resolution_from_raw(row["value_raw"])
    limit_resolution = resolution_from_raw(row["limit_raw"])
    row["source_resolution"] = max(value_resolution, limit_resolution)
    row["boundary_tolerance"] = row["source_resolution"] / Decimal("2")
    row["calculated_utilization"] = abs(value) / limit * Decimal("100")
    row["headroom"] = limit - abs(value)
    if row["headroom"] > row["boundary_tolerance"]:
        row["physical_status"] = "通过，有余量"
    elif abs(row["headroom"]) <= row["boundary_tolerance"]:
        row["physical_status"] = "触及边界"
    else:
        row["physical_status"] = "超限"

    if row["reported_utilization"] is not None:
        raw = as_text(row["reported_utilization_raw"])
        precision = 0
        if "." in raw:
            precision = len(raw.split(".", 1)[1].replace("%", ""))
        tolerance = Decimal("0.5") * Decimal(1).scaleb(-precision)
        row["utilization_rounding_consistent"] = "true" if abs(row["calculated_utilization"] - row["reported_utilization"]) <= tolerance + Decimal("0.0000001") else "false"
    else:
        row["utilization_rounding_consistent"] = ""

    if row["reported_constraint"] is not None:
        if row["constraint_value_semantics"] == "negative_means_restricted":
            row["normalized_restricted_power"] = max(Decimal("0"), -row["reported_constraint"])
        else:
            row["normalized_restricted_power"] = max(Decimal("0"), row["reported_constraint"])
    else:
        row["normalized_restricted_power"] = None


def compare_rows(groups: dict[tuple[str, ...], list[dict[str, Any]]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    comparison_sets: list[dict[str, Any]] = []
    comparison_exclusions: list[dict[str, Any]] = []
    for key, rows in groups.items():
        charges = [row for row in rows if row["action"] == "charge"]
        discharges = [row for row in rows if row["action"] == "discharge"]
        baselines = [row for row in rows if row["action"] == "baseline"]
        matched_pair = None
        for charge in charges:
            for discharge in discharges:
                if charge["storage_power"] == discharge["storage_power"]:
                    matched_pair = (charge, discharge)
                    break
            if matched_pair:
                break
        if charges and discharges and matched_pair is None:
            comparison_exclusions.append(
                {
                    "comparison_key": "|".join(key),
                    "reason": "mismatched_charge_discharge_power_magnitudes",
                    "scenario_id": key[0],
                }
            )
        if matched_pair:
            charge, discharge = matched_pair
            difference = abs(charge["monitored_value"]) - abs(discharge["monitored_value"])
            swing = charge["storage_power"] + discharge["storage_power"]
            order = "equal_endpoints"
            if difference > 0:
                order = "charge_endpoint_higher"
            elif difference < 0:
                order = "discharge_endpoint_higher"
            for row in [charge, discharge]:
                row["comparison_basis"] = "equal_power_charge_discharge_endpoints"
                row["endpoint_loading_difference"] = difference
                row["storage_action_swing"] = swing
                row["endpoint_order"] = order
                row["action_effect"] = "endpoint_order_only"
            comparison_sets.append(
                {
                    "key": "|".join(key),
                    "scenario_id": key[0],
                    "type": "charge_discharge_pair",
                    "row_count": 2,
                    "storage_power_mw": decimal_text(charge["storage_power"]),
                }
            )
        baseline_comparisons = []
        for action_row in charges + discharges:
            if not baselines:
                continue
            baseline = baselines[0]
            delta = abs(action_row["monitored_value"]) - abs(baseline["monitored_value"])
            action_row["comparison_basis"] = "same_scenario_baseline"
            if action_row["action"] == "charge":
                action_row["charge_vs_baseline"] = delta
                effect_prefix = "charge"
            else:
                action_row["discharge_vs_baseline"] = delta
                effect_prefix = "discharge"
            action_row["action_effect"] = f"{effect_prefix}_increases" if delta > 0 else f"{effect_prefix}_reduces" if delta < 0 else f"{effect_prefix}_no_change"
            baseline_comparisons.append(action_row)
        if baseline_comparisons:
            comparison_sets.append(
                {
                    "key": "|".join(key),
                    "scenario_id": key[0],
                    "type": "baseline_action",
                    "row_count": len(baseline_comparisons) + 1,
                    "actions": [row["action"] for row in baseline_comparisons],
                }
            )
    return comparison_sets, comparison_exclusions


def normalize_conflicts(payload: dict[str, Any], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    conflicts: list[dict[str, Any]] = []
    raw_conflicts = payload.get("source_conflicts", [])
    if isinstance(raw_conflicts, dict):
        raw_conflicts = [raw_conflicts]
    for conflict in raw_conflicts:
        if isinstance(conflict, dict):
            conflicts.append(dict(conflict))
        else:
            conflicts.append({"message": as_text(conflict)})
    for claim in payload.get("narrative_claims", []) or []:
        if not isinstance(claim, dict):
            continue
        if claim.get("conflict") or claim.get("source_conflict"):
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
    for conflict in conflicts:
        key = json.dumps(conflict, ensure_ascii=False, sort_keys=True)
        if key not in seen:
            unique.append(conflict)
            seen.add(key)
    return unique


def source_hash(payload: dict[str, Any]) -> str:
    """Hash the current normalized access payload used to produce C1."""

    encoded = json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def manifest_hash(run_dir: Path) -> str:
    path = run_dir / SOURCE_READING_MANIFEST
    if not path.exists() or not path.is_file():
        return ""
    try:
        return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return ""


def rank_candidates(rows: list[dict[str, Any]], coverage_status: str) -> list[dict[str, Any]]:
    scored = []
    for row in rows:
        restricted = row.get("normalized_restricted_power") or Decimal("0")
        status = row.get("physical_status", "")
        headroom = row.get("headroom")
        utilization = row.get("calculated_utilization") or Decimal("0")
        score = Decimal("0")
        if restricted > 0:
            score += Decimal("100000") + restricted
        if status == "超限":
            score += Decimal("90000")
        elif status == "触及边界":
            score += Decimal("80000")
        elif headroom is not None and headroom <= Decimal("2"):
            score += Decimal("70000") - headroom
        if row["source_conflict"]:
            score += Decimal("60000")
        score += utilization
        scored.append((score, row))
    scored.sort(key=lambda item: (-item[0], item[1]["scenario_id"], item[1]["action"]))
    selected: list[dict[str, Any]] = []
    seen: set[tuple[str, ...]] = set()
    for _, row in scored:
        key = (
            row["scenario_id"],
            row["monitored_object"],
            row["constraint_layer"],
            row["analysis_method"],
            row["limit_basis"],
            row["monitored_value_type"],
            row["source_locator"],
        )
        if key in seen:
            continue
        seen.add(key)
        item = output_row(row)
        item["selection_wording"] = "most adverse" if coverage_status == "complete" else "highest observed within covered rows"
        selected.append(item)
        if len(selected) >= 3:
            break
    return selected


def gate_results(rows: list[dict[str, Any]], comparison_sets: list[dict[str, Any]], exclusions: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    valid_rows = [row for row in rows if row.get("eligible")]
    return {
        "equipment_or_section_limit": {
            "passed": bool(valid_rows),
            "eligible_rows": len(valid_rows),
            "reason": "至少一行存在正数限值" if valid_rows else "没有可用的正数限值行",
        },
        "scenario_identity": {
            "passed": bool(valid_rows) and all(scenario_is_complete(row) for row in valid_rows),
            "reason": "入选行具备年份/季节/运行方式及故障设备信息" if valid_rows else "没有完整工况行",
        },
        "comparable_operating_points": {
            "passed": bool(comparison_sets),
            "comparison_sets": len(comparison_sets),
            "mismatched_pairs": len(exclusions),
            "reason": "至少一个同工况比较集具备匹配端点或基准+动作" if comparison_sets else "没有合格比较集",
        },
        "action_labels": {
            "passed": bool(valid_rows) and all(row["action"] in {"charge", "discharge", "baseline"} for row in valid_rows),
            "reason": "动作可以明确区分充电、放电和基准工况" if valid_rows else "没有可用动作行",
        },
        "compatible_units": {
            "passed": bool(valid_rows) and all(units_are_compatible(row) for row in valid_rows),
            "reason": "监测值与限值单位兼容" if valid_rows else "没有单位兼容的行",
        },
        "evidence_traceability": {
            "passed": bool(valid_rows) and all(evidence_is_traceable(row) for row in valid_rows),
            "reason": "每个入选数值具备 evidence_id 或页码+定位" if valid_rows else "没有可追溯数值行",
        },
        "materiality": {
            "passed": bool(comparison_sets) and any(row.get("headroom") is not None and row.get("calculated_utilization") is not None for row in valid_rows),
            "reason": "同时形成流量/容量指标与比较结果" if comparison_sets else "缺少比较结果或流量/容量指标",
        },
    }


def summary_markdown(assessment: dict[str, Any], rows: list[dict[str, str]]) -> str:
    season_labels = {"summer_peak": "夏大", "winter_small": "冬小", "normal": "正常方式"}
    layer_labels = {
        "station_transformer_balance": "站内主变负荷约束",
        "near_area_power_flow": "近区潮流断面",
        "load_balance": "主变负荷平衡",
    }
    method_labels = {"load_balance": "负荷平衡校核", "power_flow": "潮流校核"}
    value_type_labels = {"station_load": "主变负荷", "active_power_flow": "有功潮流"}
    gate_labels = {
        "equipment_or_section_limit": "设备/断面允许值",
        "scenario_identity": "场景身份",
        "comparable_operating_points": "可比较运行点",
        "action_labels": "动作标签",
        "compatible_units": "单位兼容",
        "evidence_traceability": "证据可追溯",
        "materiality": "定量比较有效性",
    }
    lines = [
        "# C1 接入系统定量面板",
        "",
        f"- 支持性判断：{'支持' if assessment['support_status'] == 'supported' else '不支持'}",
        f"- 场景覆盖：{'完整' if assessment['coverage_status'] == 'complete' else '部分' if assessment['coverage_status'] == 'partial' else '未评估'}",
        f"- 表格与正文口径：{'存在冲突' if assessment['reconciliation_status'] == 'conflicted' else '一致' if assessment['reconciliation_status'] == 'clear' else '未评估'}",
        f"- 采用门槛：{'中等门槛' if assessment['threshold'] == 'medium' else assessment['threshold']}",
        "",
        "C1面板只使用接入系统报告已经披露的数值结果，输出动作功率、监测潮流/负荷、允许限值、余量和同场景比较。静态工况结果用于确定工程边界；年度收益需要另接持续时长、调用频次、调度、结算和价格数据。",
        "",
        "## 支持性门槛",
        "",
        "| 门槛 | 结果 | 说明 |",
        "| :--- | :---: | :--- |",
    ]
    for name, result in assessment["gate_results"].items():
        lines.append(f"| {gate_labels.get(name, name)} | {'通过' if result.get('passed') else '未通过'} | {result.get('reason', '')} |")
    lines.extend(["", "## 观察到的高价值场景", ""])
    grouped: dict[tuple[str, str, str, str], list[dict[str, str]]] = defaultdict(list)
    for row in rows[:20]:
        grouped[(row["scenario_id"], row["monitored_object"], row["constraint_layer"], row["analysis_method"])].append(row)

    def short_number(value: Any) -> str:
        number = parse_decimal(value)
        return decimal_text(number, places=2) if number is not None else as_text(value)

    def result_text(row: dict[str, str] | None) -> str:
        if not row:
            return "未披露"
        utilization = f"报告{short_number(row['reported_utilization_pct'])}%/复算{short_number(row['calculated_utilization_pct'])}%" if row.get("reported_utilization_pct") else f"复算{short_number(row['calculated_utilization_pct'])}%"
        restriction = row.get("normalized_restricted_power_mw")
        restriction_text = f"受限{short_number(restriction)}MW" if restriction and restriction not in {"0", "0.0"} else "未形成受限功率"
        return f"{short_number(row['monitored_value_mw'])}MW / {short_number(row['limit_mw'])}MW（{utilization}，余量{short_number(row['headroom_mw'])}MW；{row['physical_status']}；{restriction_text}）"

    def row_for(group: list[dict[str, str]], action: str) -> dict[str, str] | None:
        return next((item for item in group if item.get("action") == action), None)

    for group in grouped.values():
        representative = group[0]
        baseline = row_for(group, "baseline")
        discharge = row_for(group, "discharge")
        charge = row_for(group, "charge")
        scenario = f"{representative['year']}年{season_labels.get(representative['season'], representative['season'])}｜{representative['operation_mode']}｜{representative['monitored_object']}"
        action_labels = []
        for label, row in (("基准工况", baseline), ("满放", discharge), ("满充", charge)):
            if row:
                power = row.get("storage_power_mw")
                action_labels.append(f"{label}{short_number(power)}MW" if power not in {"", "0", "0.0"} else label)
        evidence = "、".join(dict.fromkeys(row.get("evidence_id") or row.get("source_locator", "") for row in group))
        change_parts = []
        if charge and charge.get("charge_vs_baseline_mw") not in {None, ""}:
            change_parts.append(f"充电相对基准增加{short_number(charge['charge_vs_baseline_mw'])}MW")
        if discharge and discharge.get("discharge_vs_baseline_mw") not in {None, ""}:
            discharge_delta = parse_decimal(discharge["discharge_vs_baseline_mw"])
            change_parts.append(f"放电相对基准减少{short_number(abs(discharge_delta) if discharge_delta is not None else discharge['discharge_vs_baseline_mw'])}MW")
        if not change_parts and charge and discharge and charge.get("endpoint_loading_difference_mw") not in {None, ""}:
            change_parts.append(f"满充比满放高{short_number(charge['endpoint_loading_difference_mw'])}MW")
        change_text = "；".join(change_parts) if change_parts else "未形成"
        lines.extend(
            [
                f"### {scenario}",
                "",
                f"约束层：{layer_labels.get(representative['constraint_layer'], representative['constraint_layer'])}；校核方法：{method_labels.get(representative['analysis_method'], representative['analysis_method'])}；监测值类型：{value_type_labels.get(representative['monitored_value_type'], representative['monitored_value_type'])}。",
                f"储能动作：{'、'.join(action_labels) or '未披露'}。",
                "",
                "| 读取项 | 本场景结果 |",
                "| :--- | :--- |",
                f"| 基准工况 | {result_text(baseline)} |",
                f"| 满放 | {result_text(discharge)} |",
                f"| 满充 | {result_text(charge)} |",
                f"| 动作造成的变化 | {change_text}。 |",
                f"| 证据定位 | {evidence} |",
                "",
            ]
        )
    if assessment["source_conflicts"]:
        lines.extend(["", "## 待协调的源表冲突", ""])
        for conflict in assessment["source_conflicts"]:
            lines.append(f"- {conflict.get('message', '')} {conflict.get('source_locator', '')}".strip())
    if assessment["clarification_requests"]:
        lines.extend(["", "## 澄清请求", ""])
        lines.extend(f"- {item}" for item in assessment["clarification_requests"])
    if assessment["support_status"] == "unsupported":
        lines.extend(["", "## C1 未支持原因", "", *[f"- {item}" for item in assessment["blockers"]]])
    return "\n".join(lines) + "\n"


def run_c1(run_dir: Path) -> dict[str, Any]:
    facts_path = run_dir / "modules" / "grid_access" / "grid_access_facts.json"
    payload: dict[str, Any] = {}
    if facts_path.exists():
        try:
            payload = json.loads(facts_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            payload = {}
    raw_rows = payload.get("scenario_rows") or payload.get("rows") or []
    if not isinstance(raw_rows, list):
        raw_rows = []
    normalized = [normalize_input_row(row, index) for index, row in enumerate(raw_rows, start=1) if isinstance(row, dict)]
    conflicts = normalize_conflicts(payload, normalized)
    excluded_rows: list[dict[str, Any]] = []
    eligible_rows: list[dict[str, Any]] = []
    for index, row in enumerate(normalized, start=1):
        eligible, reasons = row_eligibility(row)
        row["eligible"] = eligible
        if not eligible:
            excluded_rows.append({"row_index": index, "scenario_id": row["scenario_id"], "reasons": reasons})
            continue
        calculate_row(row)
        eligible_rows.append(row)
    groups: dict[tuple[str, ...], list[dict[str, Any]]] = defaultdict(list)
    for row in eligible_rows:
        groups[group_key(row)].append(row)
    comparison_sets, comparison_exclusions = compare_rows(groups)
    declared_coverage, inventory_items = parse_inventory(payload, normalized)
    gates = gate_results(eligible_rows, comparison_sets, comparison_exclusions)
    support_status = "supported" if all(item.get("passed") for item in gates.values()) else "unsupported"
    blockers: list[str] = []
    if support_status == "unsupported":
        blockers.extend(name for name, result in gates.items() if not result.get("passed"))
        if not blockers:
            blockers.append("no_valid_comparison_set")
    output_rows = [output_row(row) for row in eligible_rows]
    candidates = rank_candidates(eligible_rows, declared_coverage)
    evidence_ids = sorted({row["evidence_id"] for row in eligible_rows if row["evidence_id"]})
    clarification_requests = []
    for conflict in conflicts:
        message = conflict.get("message") or "核对接入系统报告表格与相邻叙述的口径。"
        clarification_requests.append(f"核对源表冲突：{message}")
    coverage = {
        "declared_status": declared_coverage,
        "scenario_count": len({row["scenario_id"] for row in normalized}),
        "eligible_row_count": len(output_rows),
        "excluded_row_count": len(excluded_rows),
        "inventory_item_count": len(inventory_items),
        "claim_scope": "most adverse" if declared_coverage == "complete" else "highest observed within covered rows",
    }
    assessment = {
        "schema_version": SCHEMA_VERSION,
        "source_hash": source_hash(payload),
        "source_reading_manifest_hash": manifest_hash(run_dir),
        "support_status": support_status,
        "coverage_status": declared_coverage,
        "reconciliation_status": "conflicted" if conflicts else "clear" if normalized else "not_assessed",
        "threshold": "medium",
        "source_native_headers": payload.get("source_native_headers", []),
        "source_native_fields": payload.get("source_native_fields", {}),
        "gate_results": gates,
        "comparison_set": comparison_sets,
        "scenario_inventory": inventory_items,
        "coverage": coverage,
        "blockers": blockers,
        "excluded_rows": excluded_rows + comparison_exclusions,
        "source_conflicts": conflicts,
        "evidence_ids": evidence_ids,
        "clarification_requests": clarification_requests,
        "takeaway_candidates": candidates,
    }
    output_dir = run_dir / "modules" / "grid_access"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "c1_support_assessment.json").write_text(json.dumps(assessment, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (output_dir / "c1_scenario_matrix.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=C1_HEADER)
        writer.writeheader()
        writer.writerows(output_rows)
    (output_dir / "c1_summary.md").write_text(summary_markdown(assessment, output_rows), encoding="utf-8")
    return assessment


def main() -> int:
    parser = argparse.ArgumentParser(description="Build C1 quantitative artifacts from normalized grid-access facts.")
    parser.add_argument("--run", type=Path, required=True)
    args = parser.parse_args()
    assessment = run_c1(args.run)
    print(json.dumps({key: assessment[key] for key in ["support_status", "coverage_status", "reconciliation_status", "threshold"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
