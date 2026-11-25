#!/usr/bin/env python3
"""Pure Markdown renderers for lease-project-scan Fusion Context v2.

The functions in this module only inspect a ``FusionContext`` and return
strings/data objects.  They deliberately contain no project-specific facts;
fixtures carry sample project values and the renderer derives all labels from
the loaded context.
"""

from __future__ import annotations

import csv
import io
import json
import re
from collections import OrderedDict
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable, Mapping

try:
    from report_fusion_context import EvidenceRecord, FusionContextResult
except ImportError:  # pragma: no cover - supports direct package-style imports
    from .report_fusion_context import EvidenceRecord, FusionContextResult


@dataclass
class ReportArtifact:
    markdown: str
    evidence_index: list[dict[str, Any]] = field(default_factory=list)
    generated_files: dict[str, str] = field(default_factory=dict)
    diagnostics: list[dict[str, Any]] = field(default_factory=list)


def _unwrap(context: Any) -> Any:
    if isinstance(context, FusionContextResult):
        return context.context
    if hasattr(context, "context") and hasattr(context.context, "domains"):
        return context.context
    return context


def _domains(context: Any) -> Mapping[str, Any]:
    context = _unwrap(context)
    if isinstance(context, Mapping):
        return context.get("domains", {})
    return getattr(context, "domains", {})


def _domain(context: Any, name: str) -> dict[str, Any]:
    value = _domains(context).get(name, {})
    return value if isinstance(value, Mapping) else {}


def _run(context: Any) -> Mapping[str, Any]:
    context = _unwrap(context)
    if isinstance(context, Mapping):
        return context.get("run", {})
    return getattr(context, "run", {})


def _read(context: Any) -> Mapping[str, Any]:
    context = _unwrap(context)
    if isinstance(context, Mapping):
        return context.get("read", {})
    return getattr(context, "read", {})


def _registry(context: Any) -> Any:
    context = _unwrap(context)
    if isinstance(context, Mapping):
        return context.get("evidence", {})
    return getattr(context, "evidence", {})


def _registry_records(context: Any) -> Mapping[str, Any]:
    registry = _registry(context)
    if isinstance(registry, Mapping):
        return registry.get("records", {}) if "records" in registry else registry
    return getattr(registry, "records", {})


def _registry_record(context: Any, evidence_id: str) -> Mapping[str, Any]:
    records = _registry_records(context)
    record = records.get(evidence_id, {})
    if isinstance(record, EvidenceRecord):
        return record.to_dict()
    return record if isinstance(record, Mapping) else {}


def md_cell(value: Any) -> str:
    if isinstance(value, (list, tuple, set)):
        value = "、".join(str(item) for item in value if str(item).strip())
    if isinstance(value, dict):
        value = json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value or "").replace("|", "／").replace("\n", " ").strip()


def ref_link(ref: Any) -> str:
    raw = md_cell(ref)
    if re.fullmatch(r"[FE]-\d{3,}", raw):
        return f"[{raw}](#{raw.lower()})"
    return raw


def ref_links(values: Any) -> str:
    if isinstance(values, str):
        values = [item for item in re.split(r"[;,；，\s]+", values) if item]
    if not isinstance(values, (list, tuple, set)):
        values = [values] if values else []
    links = []
    for value in values:
        link = ref_link(value)
        if link and link not in links:
            links.append(link)
    return "、".join(links)


def _refs(record: Mapping[str, Any]) -> list[str]:
    values: list[str] = []
    for key in (
        "evidence_ids",
        "evidence_id",
        "source_refs",
        "source_ref",
        "reference",
        "references",
        "refs",
        "evidence_ref",
        "evidence_refs",
    ):
        value = record.get(key)
        if isinstance(value, list):
            values.extend(str(item) for item in value)
        elif value:
            values.extend(item for item in re.split(r"[;,；，\s]+", str(value)) if item)
    return [item for item in dict.fromkeys(values) if re.fullmatch(r"[FE]-\d{3,}", item)]


def _cite(context: Any, *records: Any) -> str:
    values: list[str] = []
    for record in records:
        if isinstance(record, Mapping):
            values.extend(_refs(record))
        elif isinstance(record, (list, tuple)):
            for item in record:
                if isinstance(item, Mapping):
                    values.extend(_refs(item))
                elif re.fullmatch(r"[FE]-\d{3,}", str(item)):
                    values.append(str(item))
    return ref_links(list(dict.fromkeys(values)))


def _facts(domain: Mapping[str, Any]) -> list[Mapping[str, Any]]:
    value = domain.get("facts", [])
    return [item for item in value if isinstance(item, Mapping) and not _is_quarantined(item)] if isinstance(value, list) else []


def _is_quarantined(row: Mapping[str, Any]) -> bool:
    return (
        md_cell(row.get("selection_status")).casefold() in {"quarantined", "quarantine"}
        or md_cell(row.get("quarantine")).casefold() in {"true", "1", "yes"}
        or md_cell(row.get("project_match")).casefold() in {"false", "0", "no"}
    )


def _active_rows(value: Any) -> list[Mapping[str, Any]]:
    if not isinstance(value, list):
        return []
    return [row for row in value if isinstance(row, Mapping) and not _is_quarantined(row)]


def _fact_value(facts: Iterable[Mapping[str, Any]], attributes: Iterable[str], default: str = "") -> str:
    attributes = list(attributes)
    matches = []
    for fact in facts:
        attribute = str(fact.get("attribute") or fact.get("predicate") or "")
        raw = fact.get("raw") if isinstance(fact.get("raw"), Mapping) else {}
        claim = str(raw.get("claim") or raw.get("text") or raw.get("description") or "")
        if any(name in attribute or name in claim for name in attributes):
            value = fact.get("value_normalized") or fact.get("value_raw") or fact.get("value")
            if value not in (None, ""):
                matches.append((fact, md_cell(value)))
    if not matches:
        return default
    conflicted = [item for item in matches if md_cell(item[0].get("selection_status")).casefold() == "conflicted"]
    if conflicted:
        values = list(dict.fromkeys(value for _, value in conflicted))
        return f"存在冲突：{'；'.join(values)}；待澄清"
    for fact, value in matches:
        if md_cell(fact.get("selection_status")).casefold() in {"selected", "merged", ""}:
            return value
    return matches[0][1]


def _label_status(value: Any) -> str:
    return {
        "ready": "已形成",
        "partial": "部分形成",
        "missing": "缺失",
        "invalid": "无效",
        "stale": "已过期",
        "not_run": "尚未运行",
    }.get(str(value), str(value or "待核验"))


def _list_text(value: Any) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, (list, tuple, set)):
        return [md_cell(item) for item in value if md_cell(item)]
    raw = str(value)
    try:
        parsed = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        parsed = None
    if isinstance(parsed, list):
        return [md_cell(item) for item in parsed if md_cell(item)]
    return [item.strip() for item in re.split(r"[;,；，]+", raw) if item.strip()]


def _decimal(value: Any) -> Decimal | None:
    if value in (None, "") or isinstance(value, bool):
        return None
    raw = str(value).replace(",", "").replace("，", "")
    raw = raw.replace("兆瓦", "").replace("MW", "").replace("mw", "").replace("%", "").strip()
    try:
        return Decimal(raw)
    except (InvalidOperation, ValueError):
        return None


def _number(value: Any, places: int = 2) -> str:
    number = _decimal(value)
    if number is None:
        return "—"
    if number == number.to_integral():
        return str(number.quantize(Decimal("1")))
    quantized = number.quantize(Decimal(1).scaleb(-places))
    return format(quantized, "f").rstrip("0").rstrip(".")


def _mw(value: Any, signed: bool = False) -> str:
    number = _decimal(value)
    if number is None:
        return "—"
    text = _number(number)
    if signed and number > 0:
        text = "+" + text
    return f"{text}MW"


def _percent(value: Any) -> str:
    number = _decimal(value)
    return "—" if number is None else f"{_number(number, places=3)}%"


def _action(value: Any) -> str:
    raw = str(value or "").casefold()
    if raw in {"baseline", "base", "基准", "原始"} or "基准" in raw:
        return "baseline"
    if raw in {"charge", "充电", "充入"} or "充" in raw:
        return "charge"
    if raw in {"discharge", "放电", "放出"} or "放" in raw:
        return "discharge"
    return raw


def _season_cn(value: Any) -> str:
    return {"summer_peak": "夏大", "winter_small": "冬小", "normal": "正常方式"}.get(str(value), md_cell(value) or "季节待核")


def _layer_cn(value: Any) -> str:
    return {
        "station_transformer_balance": "站内主变负荷约束",
        "near_area_power_flow": "近区潮流断面",
        "load_balance": "主变负荷平衡",
    }.get(str(value), md_cell(value) or "约束层待核")


def _method_cn(value: Any) -> str:
    return {"load_balance": "负荷平衡校核", "power_flow": "潮流校核"}.get(str(value), md_cell(value) or "校核方法待核")


def _scenario_label(row: Mapping[str, Any]) -> str:
    year = md_cell(row.get("year")) or "年份待核"
    return f"{year}年{_season_cn(row.get('season'))}｜{md_cell(row.get('operation_mode')) or '运行方式待核'}｜{md_cell(row.get('monitored_object')) or '监测对象待核'}"


def _scenario_key(row: Mapping[str, Any]) -> tuple[str, ...]:
    # Presentation groups share the scenario/constraint identity across
    # action rows.  Source locator remains in the machine comparison key and
    # is shown per action in the panel.
    return tuple(md_cell(row.get(field)) for field in [
        "scenario_id", "monitored_object", "monitored_object_type", "constraint_layer",
        "analysis_method", "limit_basis", "monitored_value_type",
    ])


def _c1_rows(context: Any) -> list[Mapping[str, Any]]:
    c1 = _domain(context, "grid_access").get("records", {}).get("c1", {})
    rows = c1.get("rows", []) if isinstance(c1, Mapping) else []
    return [row for row in rows if isinstance(row, Mapping)]


def _c1(context: Any) -> Mapping[str, Any]:
    value = _domain(context, "grid_access").get("records", {}).get("c1", {})
    return value if isinstance(value, Mapping) else {}


def _c1_groups(context: Any) -> list[list[Mapping[str, Any]]]:
    grouped: OrderedDict[tuple[str, ...], list[Mapping[str, Any]]] = OrderedDict()
    for row in _c1_rows(context):
        grouped.setdefault(_scenario_key(row), []).append(row)
    return list(grouped.values())


def _action_row(group: Iterable[Mapping[str, Any]], action: str) -> Mapping[str, Any] | None:
    return next((row for row in group if _action(row.get("action")) == action), None)


def _value(row: Mapping[str, Any] | None) -> Decimal | None:
    return _decimal(row.get("monitored_value_mw")) if row else None


def _limit(row: Mapping[str, Any] | None) -> Decimal | None:
    return _decimal(row.get("limit_mw")) if row else None


def _headroom(row: Mapping[str, Any] | None) -> Decimal | None:
    if not row:
        return None
    value = _decimal(row.get("headroom_mw"))
    if value is not None:
        return value
    measured = _value(row)
    limit = _limit(row)
    return limit - abs(measured) if measured is not None and limit is not None else None


def _allowed_charge(group: Iterable[Mapping[str, Any]]) -> Decimal | None:
    baseline = _action_row(group, "baseline")
    charge = _action_row(group, "charge")
    if not baseline or not charge:
        return None
    base = _value(baseline)
    charging = _value(charge)
    limit = _limit(charge)
    power = _decimal(charge.get("storage_power_mw"))
    if base is None or charging is None or limit is None or power is None or power <= 0:
        return None
    delta = abs(charging) - abs(base)
    if delta <= 0:
        return None
    return max(Decimal("0"), (limit - abs(base)) * power / delta)


def _result_text(row: Mapping[str, Any] | None) -> str:
    if not row:
        return "未披露"
    value = _display_mw(row)
    limit = _mw(row.get("limit_mw"))
    reported = row.get("reported_utilization_pct")
    calculated = row.get("calculated_utilization_pct")
    utilization = f"报告{_percent(reported)}/复算{_percent(calculated)}" if reported not in (None, "") else f"复算{_percent(calculated)}"
    headroom = _mw(_headroom(row))
    status = md_cell(row.get("physical_status")) or "物理状态待核"
    return f"{value} / {limit}（{utilization}，余量{headroom}；{status}）"


def _display_mw(row: Mapping[str, Any]) -> str:
    """Display thermal loading by magnitude while retaining direction separately."""

    number = _decimal(row.get("monitored_value_mw"))
    if number is None:
        return "—"
    value_type = md_cell(row.get("monitored_value_type"))
    if value_type in {"station_load", "active_power_flow", "主变负荷", "有功潮流"}:
        number = abs(number)
    return _mw(number)


def _action_header(row: Mapping[str, Any] | None, label: str) -> str:
    if not row:
        return label
    power = _decimal(row.get("storage_power_mw"))
    return f"{label}{_mw(power)}" if power is not None and power > 0 else label


def _action_change(group: list[Mapping[str, Any]]) -> str:
    baseline = _action_row(group, "baseline")
    charge = _action_row(group, "charge")
    discharge = _action_row(group, "discharge")
    parts = []
    if baseline and charge and _value(baseline) is not None and _value(charge) is not None:
        delta = abs(_value(charge)) - abs(_value(baseline))
        parts.append(f"充电使监测值由{_mw(_value(baseline))}升至{_mw(_value(charge))}（变化{_mw(delta, signed=True)}）")
    if baseline and discharge and _value(baseline) is not None and _value(discharge) is not None:
        delta = abs(_value(discharge)) - abs(_value(baseline))
        parts.append(f"放电使监测值由{_mw(_value(baseline))}变为{_mw(_value(discharge))}（变化{_mw(delta, signed=True)}）")
    if not parts and charge and discharge and _value(charge) is not None and _value(discharge) is not None:
        parts.append(f"满充与满放端点相差{_mw(abs(_value(charge)) - abs(_value(discharge)), signed=True)}；该结果保留为端点比较")
    return "；".join(parts) + "。" if parts else "同一场景的可比较动作结果未完整披露。"


def _core_judgment(group: list[Mapping[str, Any]]) -> str:
    charge = _action_row(group, "charge")
    discharge = _action_row(group, "discharge")
    baseline = _action_row(group, "baseline")
    if charge:
        value = _value(charge)
        limit = _limit(charge)
        power = _decimal(charge.get("storage_power_mw"))
        headroom = _headroom(charge)
        if value is not None and limit is not None and abs(value) > limit:
            excess = abs(value) - limit
            allowed = _allowed_charge(group)
            return f"满充{_mw(power)}达到{_mw(value)}，超过允许值{_mw(excess)}；按基准—满充端点估算可充约{_mw(allowed) if allowed is not None else '待补'}。"
        if headroom is not None and headroom <= Decimal("2"):
            return f"满充{_mw(power)}仍在允许值内，仅余{_mw(headroom)}，运行裕度较薄。"
        if value is not None and limit is not None:
            return f"满充{_mw(power)}达到{_mw(value)}，低于允许值{_mw(limit)}，余量{_mw(headroom)}。"
    if charge and discharge and _value(charge) is not None and _value(discharge) is not None:
        return f"满充与满放均在披露限值内；两端点相差{_mw(abs(_value(charge)) - abs(_value(discharge)), signed=True)}，该差额保留为端点比较。"
    if discharge and baseline:
        return f"满放{_action_header(discharge, '')}的同场景变化为{_mw(abs(_value(discharge) or 0) - abs(_value(baseline) or 0), signed=True)}。"
    return "当前场景的动作边界需要补充可比较运行点。"


def _dispatch_text(group: list[Mapping[str, Any]]) -> str:
    representative = group[0]
    charge = _action_row(group, "charge")
    discharge = _action_row(group, "discharge")
    if charge:
        value = _value(charge)
        limit = _limit(charge)
        allowed = _allowed_charge(group)
        if value is not None and limit is not None and abs(value) > limit:
            discharge_text = "；放电端点已披露" if discharge else "；放电端点待补"
            return f"{md_cell(representative.get('year'))}年{_season_cn(representative.get('season'))}{md_cell(representative.get('operation_mode'))}期间，充电指令需按约{_mw(allowed) if allowed is not None else '待补'}执行{discharge_text}。"
        headroom = _headroom(charge)
        if headroom is not None and headroom <= Decimal("2"):
            return f"满充端点只剩{_mw(headroom)}余量，调度计划需要把实时监测值留在允许值以内。"
        return "已披露满充端点在该静态工况内通过；运行功率仍需按实时余量管理。"
    return "动作端点资料未形成完整调度边界。"


def _soc_text(context: Any, group: list[Mapping[str, Any]]) -> str:
    charge = _action_row(group, "charge")
    if not charge:
        return "满充功率未披露，SOC回补边界待补。"
    value = _value(charge)
    limit = _limit(charge)
    allowed = _allowed_charge(group)
    if value is not None and limit is not None and abs(value) > limit:
        return f"该场景满充超过允许值，充电功率需按约{_mw(allowed) if allowed is not None else '待补'}执行；SOC回补需要安排在余量更大的工况。"
    headroom = _headroom(charge)
    if headroom is not None and headroom <= Decimal("2"):
        return f"满充端点余量仅{_mw(headroom)}，SOC回补窗口对实时潮流敏感。"
    return "该静态工况未形成SOC时长扣减；年度可用时长仍需实际调度记录。"


def _cashflow_text(group: list[Mapping[str, Any]]) -> str:
    charge = _action_row(group, "charge")
    if not charge:
        return "充电端点未披露，收益接口待补。"
    value = _value(charge)
    limit = _limit(charge)
    allowed = _allowed_charge(group)
    power = _decimal(charge.get("storage_power_mw"))
    if value is not None and limit is not None and abs(value) > limit:
        restricted = power - allowed if power is not None and allowed is not None else abs(value) - limit
        return f"该场景把额定充电功率的可用值压低约{_mw(restricted)}；收益模型需回填限充小时、少充电量、SOC回补和结算价差。"
    headroom = _headroom(charge)
    if headroom is not None and headroom <= Decimal("2"):
        return f"当前静态值未产生功率扣减，但{_mw(headroom)}余量形成可用率敏感项；收益模型需保留实际限充小时和功率曲线。"
    return "该静态端点未产生功率扣减；年度收益仍需由调度调用、持续时长、价格和结算凭证确认。"


def _c1_status_line(c1: Mapping[str, Any]) -> str:
    if not c1 or not c1.get("present"):
        return "C1状态：尚未运行；当前仅呈现A层接入事实。"
    support = {"supported": "支持", "unsupported": "不支持", "not_assessed": "未评估"}.get(str(c1.get("support_status")), "未评估")
    coverage = {"complete": "完整", "partial": "部分", "not_assessed": "未评估"}.get(str(c1.get("coverage_status")), md_cell(c1.get("coverage_status")) or "未评估")
    recon = {"clear": "一致", "conflicted": "存在冲突", "not_assessed": "未评估"}.get(str(c1.get("reconciliation_status")), "未评估")
    threshold = md_cell(c1.get("assessment", {}).get("threshold") if isinstance(c1.get("assessment"), Mapping) else "") or "medium"
    threshold = {"medium": "中等门槛", "strict": "严格门槛"}.get(threshold, threshold)
    freshness = c1.get("freshness", {}) if isinstance(c1.get("freshness"), Mapping) else {}
    if freshness.get("status") == "stale":
        return f"C1支持性判断：{support}；场景覆盖：{coverage}；表格与正文口径：{recon}；C1新鲜度：已过期。"
    return f"C1支持性判断：{support}；场景覆盖：{coverage}；表格与正文口径：{recon}；采用{threshold}。"


def _c1_rows_allowed(c1: Mapping[str, Any]) -> bool:
    return bool(c1.get("rows")) and c1.get("support_status") == "supported" and (c1.get("freshness", {}).get("fresh", True) if isinstance(c1.get("freshness"), Mapping) else True)


def _access_payload(context: Any) -> Mapping[str, Any]:
    records = _domain(context, "grid_access").get("records", {})
    return records if isinstance(records, Mapping) else {}


def _access_items(context: Any) -> list[Mapping[str, Any]]:
    items = _access_payload(context).get("access_items", [])
    return _active_rows(items)


def _access_value(context: Any, labels: Iterable[str], default: str = "") -> str:
    labels = list(labels)
    for row in _access_items(context):
        item = md_cell(row.get("item") or row.get("项目"))
        if any(label in item for label in labels):
            value = _first(row, ["located_info", "文件定位事实", "value", "details"], "")
            if value not in (None, ""):
                return md_cell(value)
    return default


def _project_party_value(context: Any, roles: Iterable[str], default: str = "") -> str:
    roles = list(roles)
    rows = _domain(context, "parties").get("records", {}).get("parties", [])
    if not isinstance(rows, list):
        return default
    for row in rows:
        role = md_cell(row.get("role"))
        name = md_cell(row.get("name"))
        if name and any(label in role for label in roles):
            return name
    return default


def _project_status_text(context: Any) -> str:
    stage = _stage_label(_run(context).get("report_stage") or "partial_final")
    c1 = _c1(context)
    if c1.get("support_status") == "supported" and c1.get("reconciliation_status") == "conflicted":
        return f"静态接入已复算，业务条件待闭合（{stage}）"
    if stage == "final":
        return "核心业务资料已形成"
    return f"核心事实已形成，局部条件待闭合（{stage}）"


def _stage_label(value: Any) -> str:
    return {
        "preview": "预览",
        "partial_final": "部分结论",
        "final": "核心结论已形成",
    }.get(md_cell(value), md_cell(value) or "部分结论")


def _permission_label(value: Any) -> str:
    return {
        "strong_claims_allowed": "可形成强结论",
        "positive_claims_only": "仅展示已证实事实",
        "scoped_claims_required": "范围性表述",
        "technical_failure_only": "仅展示技术失败与补跑任务",
    }.get(md_cell(value), md_cell(value) or "范围性表述")


def _project_type_label(value: Any) -> str:
    return {
        "grid_storage": "电网侧/共享储能",
        "commercial_storage": "工商业储能",
        "commercial_pv": "工商业光伏",
        "heavy_truck_charging": "重卡充换电",
    }.get(md_cell(value), md_cell(value) or "项目类型待核")


def _transaction_structure(context: Any) -> str:
    rows = _domain(context, "parties").get("records", {}).get("parties", [])
    if not isinstance(rows, list):
        return "主体与责任边界待核"
    groups: OrderedDict[str, list[str]] = OrderedDict()
    for row in rows:
        if not isinstance(row, Mapping):
            continue
        role = md_cell(row.get("role"))
        name = md_cell(row.get("name"))
        if not name:
            continue
        if "承租" in role or "项目公司" in role:
            group = "项目公司/承租人"
        elif any(token in role for token in ["保证", "实控", "股东"]):
            group = "实控人/保证人"
        elif any(token in role for token in ["EPC", "设备", "设计"]):
            group = "EPC/设备/设计"
        elif "运营" in role or "运维" in role:
            group = "运营/运维方"
        else:
            group = role or "其他主体"
        groups.setdefault(group, []).append(name)
    if not groups:
        return "主体与责任边界待核"
    return "；".join(f"{group}：{'、'.join(dict.fromkeys(names))}" for group, names in groups.items())


def _table_value(tables: Any, labels: Iterable[str], value_keys: Iterable[str]) -> str:
    labels = list(labels)
    value_keys = list(value_keys)
    if not isinstance(tables, list):
        return ""
    for table in tables:
        if not isinstance(table, list):
            continue
        for row in table:
            if not isinstance(row, Mapping):
                continue
            key_text = " ".join(md_cell(row.get(key)) for key in ["项目", "指标", "层级", "主题", "数据类别", "数据项"])
            if any(label in key_text for label in labels):
                value = _first(row, value_keys, "")
                if value not in (None, ""):
                    return md_cell(value)
    return ""


def _core_manifest_rows(context: Any) -> list[Mapping[str, Any]]:
    read = _read(context)
    manifest = read.get("source_manifest", {}) if isinstance(read, Mapping) else {}
    if isinstance(manifest, Mapping):
        rows = manifest.get("critical_files") or manifest.get("files") or []
        if isinstance(rows, list) and rows:
            return [row for row in rows if isinstance(row, Mapping)]
    matrix = read.get("completeness_matrix", []) if isinstance(read, Mapping) else []
    grouped: OrderedDict[str, dict[str, Any]] = OrderedDict()
    for row in matrix if isinstance(matrix, list) else []:
        if not isinstance(row, Mapping):
            continue
        doc_class = md_cell(row.get("critical_doc_class"))
        if doc_class in {"", "ordinary"}:
            continue
        source = md_cell(row.get("path") or row.get("file_name"))
        if not source or source in grouped:
            continue
        grouped[source] = {
            "file": source,
            "doc_class": doc_class,
            "read_status": row.get("read_completeness") or "partial",
            "business_fields_found": _list_text(row.get("critical_fields_found")),
            "business_fields_missing": _list_text(row.get("critical_fields_missing")),
            "evidence_ids": _refs(row),
        }
    rows = list(grouped.values())
    if len(rows) <= 24:
        return rows
    aggregated: OrderedDict[str, dict[str, Any]] = OrderedDict()
    for row in rows:
        doc_class = md_cell(row.get("doc_class")) or "critical"
        item = aggregated.setdefault(
            doc_class,
            {
                "file": f"旧运行台账：{doc_class}",
                "doc_class": doc_class,
                "read_status": "complete",
                "business_fields_found": [],
                "business_fields_missing": [],
                "evidence_ids": [],
                "file_count": 0,
            },
        )
        item["file_count"] += 1
        if _core_read_status(row) in {"字段级部分", "未闭合"}:
            item["read_status"] = "partial"
        item["business_fields_found"] = list(dict.fromkeys(item["business_fields_found"] + _list_text(row.get("business_fields_found"))))
        item["business_fields_missing"] = list(dict.fromkeys(item["business_fields_missing"] + _list_text(row.get("business_fields_missing"))))
        item["evidence_ids"] = list(dict.fromkeys(item["evidence_ids"] + _refs(row)))
    return list(aggregated.values())


def _core_read_status(row: Mapping[str, Any]) -> str:
    status = md_cell(row.get("read_status") or row.get("read_completeness") or row.get("status")).casefold()
    if status in {"read", "complete", "succeeded", "success"}:
        return "主体已读"
    if status in {"partial", "text_only", "pending", "required"}:
        return "字段级部分"
    if status in {"failed", "skipped", "blocked", "not_read"}:
        return "未闭合"
    return md_cell(row.get("read_status") or row.get("read_completeness")) or "待核验"


def _core_read_summary(rows: list[Mapping[str, Any]]) -> str:
    counts = {"主体已读": 0, "字段级部分": 0, "未闭合": 0}
    for row in rows:
        status = _core_read_status(row)
        for key in counts:
            if status.startswith(key):
                counts[key] += 1
                break
    return f"核心资料{len(rows)}份：主体已读{counts['主体已读']}份，字段级部分{counts['字段级部分']}份，未闭合{counts['未闭合']}份。"


def _core_blockers(context: Any, limit: int = 3) -> list[str]:
    blockers: list[str] = []
    c1 = _c1(context)
    if c1.get("reconciliation_status") == "conflicted":
        blockers.append("P0：接入表格与正文存在口径冲突，项目级最不利结论需书面澄清")
    for row in _request_rows(context):
        question = md_cell(row.get("business_question") or row.get("question"))
        if question and question not in blockers:
            priority = md_cell(row.get("priority")) or "P1"
            blockers.append(f"{priority}：{question}")
        if len(blockers) >= limit:
            break
    if len(blockers) < limit:
        for name in ["grid_access", "revenue", "operator", "credit", "assets", "feasibility"]:
            for gap in _domain(context, name).get("gaps", []):
                text = md_cell(gap)
                if text and text not in blockers:
                    blockers.append(text)
                if len(blockers) >= limit:
                    break
            if len(blockers) >= limit:
                break
    return blockers[:limit]


def _delivery_conclusion(context: Any) -> str:
    c1 = _c1(context)
    stage = _stage_label(_run(context).get("report_stage") or "partial_final")
    if c1.get("status") == "stale":
        return f"C1结果已过期，当前报告阶段为{stage}；接入数值暂停使用，需按当前资料重跑。"
    if c1.get("support_status") == "supported" and c1.get("reconciliation_status") == "conflicted":
        return f"静态接入边界已复算，当前报告阶段为{stage}；源表冲突保留，项目级最不利、收益和偿债结论等待澄清。"
    if c1.get("support_status") == "supported":
        return f"静态接入边界已复算，当前报告阶段为{stage}；收益和偿债判断继续受持续时长、结算和合同证据约束。"
    return f"当前报告阶段为{stage}；已定位事实进入核验底稿，关键模块结论等待业务资料闭合。"


def _next_actions(context: Any, limit: int = 3) -> list[str]:
    actions: list[str] = []
    c1 = _c1(context)
    if c1.get("reconciliation_status") == "conflicted":
        actions.append("设计院/电网：书面解释源表与正文的受限功率口径")
    elif c1.get("status") == "stale":
        actions.append("接入分析：按当前接入事实和 source_reading_manifest 重跑 C1")
    for row in _request_rows(context):
        question = md_cell(row.get("business_question") or row.get("question"))
        owner = md_cell(row.get("owner_hint"))
        if question:
            priority = md_cell(row.get("priority")) or "P1"
            actions.append(f"{priority} {owner or '责任方'}：{question}")
        if len(actions) >= limit:
            break
    return actions


def _revenue_anchor(context: Any) -> str:
    records = _domain(context, "revenue").get("records", {})
    records = records if isinstance(records, Mapping) else {}
    audit = records.get("audit", {})
    audit = audit if isinstance(audit, Mapping) else {}
    results = audit.get("results", {}) if isinstance(audit.get("results", {}), Mapping) else {}
    baseline = results.get("day_ahead_baseline_annualized_wan")
    assumptions = audit.get("model_assumptions", {}) if isinstance(audit.get("model_assumptions", {}), Mapping) else {}
    capture = assumptions.get("underwriting_capture_rate")
    pieces = []
    if baseline not in (None, ""):
        pieces.append(f"现货日前基准年化{md_cell(baseline)}万元")
    if capture not in (None, ""):
        capture_text = md_cell(capture)
        pieces.append(f"信审捕获率{capture_text if capture_text.endswith('%') else capture_text + '%'}")
    if pieces:
        return "；".join(pieces)
    channels = records.get("model", {}).get("revenue_channels", []) if isinstance(records.get("model", {}), Mapping) else []
    identified = [md_cell(row.get("channel") or row.get("item")) for row in channels if isinstance(row, Mapping) and md_cell(row.get("channel") or row.get("item"))]
    return f"已定位收益项：{'、'.join(identified[:3])}" if identified else "收益金额和结算口径待补"


def _clean_sentence(value: Any) -> str:
    return md_cell(value).rstrip("。；; ")


def _cashflow_floor_summary(value: str) -> str:
    text = md_cell(value)
    if "；债权影响：" in text:
        text = text.split("；债权影响：", 1)[0]
    return text


def _access_evidence_rows(context: Any) -> list[dict[str, Any]]:
    rows = []
    for evidence_id, record in sorted(_registry_records(context).items()):
        record = record.to_dict() if isinstance(record, EvidenceRecord) else record
        text = " ".join(md_cell(record.get(key)) for key in ["source_file", "source_locator", "excerpt"])
        if any(token in text for token in ["接入", "升压", "线路", "断面", "调度", "计量"]):
            rows.append(
                {
                    "item": "页级接入证据",
                    "located_info": text[:180],
                    "risk_meaning": "接入、设备和计量边界需要联动到调度约束与收益兑现。",
                    "evidence_ids": [evidence_id],
                }
            )
    return rows[:5]


def render_section_0(context: Any) -> list[str]:
    project = _domain(context, "project")
    facts = _facts(project)
    records = project.get("records", {}) if isinstance(project.get("records", {}), Mapping) else {}
    name = md_cell(_run(context).get("project_name") or records.get("project_name") or _fact_value(facts, ["项目名称"], "项目"))
    location = _fact_value(facts, ["地点", "地址", "省份", "区域"], "地点待核")
    scale = _fact_value(facts, ["规模", "容量"], "规模待核")
    filing_subject = _project_party_value(context, ["承租人", "项目公司"], "主体待核")
    access_voltage = _access_value(context, ["电压等级", "接入电压"], _fact_value(facts, ["电压等级", "接入方案"], "电压等级待核"))
    project_type = _project_type_label(_run(context).get("project_type") or records.get("project_type"))
    status = _project_status_text(context)
    parties = _domain(context, "parties").get("records", {}).get("parties", [])
    parties = parties if isinstance(parties, list) else []
    party_text = _transaction_structure(context)
    revenue = _domain(context, "revenue").get("records", {})
    model = revenue.get("model", {}) if isinstance(revenue, Mapping) else {}
    channels = model.get("revenue_channels", []) if isinstance(model, Mapping) else []
    channel_text = "、".join(md_cell(row.get("channel") or row.get("item")) for row in channels[:5] if isinstance(row, Mapping) and md_cell(row.get("channel") or row.get("item")))
    if not channel_text:
        channel_text = "收益通道待核"
    operator_facts = _facts(_domain(context, "operator"))
    floor = _cashflow_floor_summary(_fact_value(operator_facts, ["兜底", "保障", "最低收益"], _operator_floor_text(context) or "运营兜底金额待核"))
    costs = model.get("cost_items", []) if isinstance(model, Mapping) else []
    cost_text = "、".join(md_cell(row.get("item") or row.get("name") or row.get("cost")) for row in costs[:4] if isinstance(row, Mapping) and md_cell(row.get("item") or row.get("name") or row.get("cost"))) or "核心成本项待核"
    profile_facts = [
        fact for fact in facts
        if any(token in md_cell(fact.get("attribute")) for token in ["名称", "规模", "地点", "地址", "接入", "线路", "主变"])
    ]
    evidence = _cite(context, profile_facts[:8], parties[:2])
    blockers = _core_blockers(context) or ["当前未识别新增 P0 阻断，仍需按各专业模块状态复核"]
    next_actions = _next_actions(context) or ["按第11节资料清单完成项目级核验"]
    lines = [
        "## 0. 十分钟 Takeaway",
        "",
        f"项目画像：{name}；地点/省份：{location}；规模：{scale}；备案主体：{filing_subject}；接入电压：{access_voltage}；类型：{project_type}；项目状态：{status}。 {evidence}".rstrip(),
        "",
        f"交易结构：{party_text}。",
        "",
        f"现金流：收益通道为{channel_text}；{_revenue_anchor(context)}；运营兜底/收益下限：{floor}；核心成本项：{cost_text}；当前最关键核验点：{_top_gap(context)}。",
        "",
        f"当前交付结论：{_delivery_conclusion(context)}",
        "",
        "关键阻断：" + "；".join(_clean_sentence(item) for item in blockers) + "。",
        "",
        "下一步动作：" + "；".join(_clean_sentence(item) for item in next_actions) + "。",
    ]
    c1 = _c1(context)
    if _c1_rows_allowed(c1):
        lines.extend(_c1_card_lines(context))
    elif c1.get("status") == "stale":
        lines.extend(["", "接入系统场景卡片：C1结果已过期，当前只保留A层事实和重跑请求。"])
    return lines


def _top_gap(context: Any) -> str:
    for name in ["grid_access", "revenue", "operator", "credit", "assets", "feasibility"]:
        gaps = _domain(context, name).get("gaps", [])
        if gaps:
            return md_cell(gaps[0])
    return "逐时调度、结算与偿债口径待用项目材料闭合"


def _c1_card_lines(context: Any) -> list[str]:
    c1 = _c1(context)
    rows = _c1_rows(context)
    candidates = c1.get("takeaway_candidates", []) if isinstance(c1.get("takeaway_candidates"), list) else []
    groups = []
    for candidate in candidates[:3]:
        if not isinstance(candidate, Mapping):
            continue
        wanted = (
            md_cell(candidate.get("scenario_id")),
            md_cell(candidate.get("monitored_object")),
            md_cell(candidate.get("constraint_layer")),
            md_cell(candidate.get("analysis_method")),
        )
        group = [row for row in rows if (
            md_cell(row.get("scenario_id")), md_cell(row.get("monitored_object")), md_cell(row.get("constraint_layer")), md_cell(row.get("analysis_method"))
        ) == wanted]
        if group and group not in groups:
            groups.append(group)
    if not groups:
        groups = _c1_groups(context)[:3]
    lines = ["", "### 接入系统场景卡片", "", _c1_status_line(c1), "", "以下卡片只覆盖已披露且通过支持门槛的场景；部分覆盖或冲突状态保留范围性判断。", ""]
    for index, group in enumerate(groups, 1):
        representative = group[0]
        baseline = _action_row(group, "baseline")
        discharge = _action_row(group, "discharge")
        charge = _action_row(group, "charge")
        lines.extend([
            f"#### 场景卡片{index}｜{_scenario_label(representative)}",
            "",
            "| 读取项 | 本场景结果 |",
            "| :--- | :--- |",
            f"| 监测对象 | {md_cell(representative.get('monitored_object'))}；校核设备：{md_cell(representative.get('outage_equipment')) or '待核'} |",
            f"| 基准工况 | {md_cell(_result_text(baseline))} |",
            f"| 满放 | {md_cell(_result_text(discharge))} |",
            f"| 满充 | {md_cell(_result_text(charge))} |",
            f"| 动作造成的变化 | {md_cell(_action_change(group))} |",
            f"| 充电功率边界 | {md_cell(_charge_boundary(group))} |",
            f"| SOC后果 | {md_cell(_soc_text(context, group))} |",
            f"| 对收益模型的具体影响 | {md_cell(_cashflow_text(group))} |",
            f"| 结论 | {md_cell(_core_judgment(group))} |",
            f"| 证据 | {_cite(context, group)} |",
            "",
        ])
    if c1.get("coverage_status") == "partial":
        lines.extend(["场景覆盖为部分覆盖；场景卡片代表已覆盖行中的高决策价值结果。", ""])
    if c1.get("reconciliation_status") == "conflicted":
        lines.extend(["源表与正文存在冲突；项目级判断保留至澄清完成，收益与偿债采用范围性措辞。", ""])
    return lines


def _charge_boundary(group: list[Mapping[str, Any]]) -> str:
    charge = _action_row(group, "charge")
    if not charge:
        return "满充结果未披露。"
    value = _value(charge)
    limit = _limit(charge)
    power = _decimal(charge.get("storage_power_mw"))
    headroom = _headroom(charge)
    if value is not None and limit is not None and abs(value) > limit:
        allowed = _allowed_charge(group)
        reduction = power - allowed if power is not None and allowed is not None else None
        return f"本场景允许充电功率约{_mw(allowed) if allowed is not None else '待补'}；相对{_mw(power)}满充需减少{_mw(reduction) if reduction is not None else '待补'}。"
    if headroom is not None and headroom <= Decimal("2"):
        return f"披露的{_mw(power)}满充端点通过，但余量仅{_mw(headroom)}；执行功率需要随实时余量调整。"
    return f"披露的{_mw(power)}满充端点通过，当前静态工况余量为{_mw(headroom)}。"


def render_section_1(context: Any) -> list[str]:
    read = _read(context)
    core_files = _core_manifest_rows(context)
    technical_matrix = read.get("completeness_matrix", []) if isinstance(read, Mapping) else []
    technical_matrix = [row for row in technical_matrix if isinstance(row, Mapping)]
    vision_jobs = read.get("vision_jobs", []) if isinstance(read, Mapping) else []
    unfinished_jobs = read.get("unfinished_jobs", []) if isinstance(read, Mapping) else []
    summary = read.get("qa_summary", {}) if isinstance(read, Mapping) else {}
    manifest = read.get("source_manifest", {}) if isinstance(read, Mapping) else {}
    manifest_note = "；本次使用旧运行目录兼容台账，source_reading_manifest 尚未生成" if isinstance(manifest, Mapping) and manifest.get("legacy") else ""
    lines = [
        "## 1. 文件读取情况",
        "",
        f"报告阶段：{_stage_label(_run(context).get('report_stage') or 'partial_final')}；技术台账整体权限：{_permission_label(read.get('permissions', {}).get('global') if isinstance(read.get('permissions'), Mapping) else '')}{manifest_note}。",
        _core_read_summary(core_files),
        f"业务 QA：{summary.get('business_qa_count', 0)} 项；技术读取台账：{len(technical_matrix)} 条文件记录、{len(vision_jobs)} 项视觉任务、{len(unfinished_jobs)} 项未闭合任务；按资料文件去重后：{summary.get('technical_unique_file_count', 0)} 个技术工作项。",
        "",
        "核心资料状态决定业务判断边界；技术台账用于解释覆盖率。客户报告展示资料包级问题，逐页 OCR/视觉任务保留在 vision_jobs.jsonl 和 read_completeness_matrix.csv。",
        "",
        "### 核心资料阅读状态",
        "",
        "| 核心资料 | 阅读结论 | 已确认业务字段 | 待闭合字段 | 对报告的影响 |",
        "| :--- | :--- | :--- | :--- | :--- |",
    ]
    if core_files:
        for row in core_files:
            found = _list_text(row.get("business_fields_found") or row.get("critical_fields_found"))
            missing = _list_text(row.get("business_fields_missing") or row.get("critical_fields_missing"))
            status = _core_read_status(row)
            if status == "主体已读" and not missing:
                impact = "可作为对应章节事实依据"
            elif status == "主体已读":
                impact = "主体事实可用；局部字段进入补件/核验"
            else:
                impact = "相关字段采用范围性表述并进入补件/核验"
            lines.append(
                f"| {md_cell(row.get('file') or row.get('path') or row.get('file_name'))} | {status} | {md_cell(found) or '已形成文本/摘要'} | {md_cell(missing) or '—'} | {impact} {_cite(context, row)} |"
            )
    else:
        lines.append("| - | 核心资料清单待形成 | — | 需补 source_reading_manifest 或可审计的核心文件台账 | 报告范围保持受限 |")
    lines.extend(
        [
            "",
            "### 技术台账说明",
            "",
            f"技术读取记录共 {len(technical_matrix)} 条，未闭合视觉任务 {len(unfinished_jobs)} 项；这些数量描述读取链路的处理状态，不等同于客户补件问题数量。业务问题已按资料包归并为 {summary.get('business_qa_count', 0)} 项。",
        ]
    )
    return lines


def render_section_2(context: Any) -> list[str]:
    domain = _domain(context, "parties")
    parties = domain.get("records", {}).get("parties", [])
    parties = parties if isinstance(parties, list) else []
    lines = ["## 2. 交易主体与关系", "", "| 角色 | 法人或自然人全称 | 备注 |", "| :--- | :--- | :--- |"]
    for row in parties:
        lines.append(f"| {md_cell(row.get('role'))} | {md_cell(row.get('name'))} | {md_cell(row.get('notes'))} {_cite(context, row)} |".rstrip())
    if not parties:
        lines.append(f"| - | 主体记录{_label_status(domain.get('status'))} | {'；'.join(md_cell(item) for item in domain.get('gaps', [])) or '需补主体与责任边界'} |")
    return lines


def render_section_3(context: Any) -> list[str]:
    domain = _domain(context, "assets")
    assets = domain.get("records", {}).get("assets", [])
    assets = _active_rows(assets)
    lines = ["## 3. 项目资产与合规建设条件", "", "| 类别 | 详细介绍 | 备注 |", "| :--- | :--- | :--- |"]
    for row in assets:
        details = row.get("details", {})
        detail_text = md_cell(details) if isinstance(details, Mapping) else md_cell(details)
        refs = _cite(context, row)
        lines.append(f"| {md_cell(row.get('category'))} | {detail_text} | 状态：{md_cell(row.get('status')) or '已定位'}；{refs} |")
    for gap in domain.get("gaps", []):
        gap_text = md_cell(gap)
        if any(token in gap_text for token in ["接网", "计量", "调度", "15分钟", "限充", "限放"]):
            impact = "影响接入边界、调度执行和收益扣减判断。"
        elif any(token in gap_text for token in ["抵押", "质押", "担保", "租赁债权"]):
            impact = "影响增信安排、租赁物权属和债权保障判断。"
        elif any(token in gap_text for token in ["消防", "安评", "环评", "水保", "合规"]):
            impact = "影响建设合规和投产条件判断。"
        else:
            impact = "影响建设条件、资产可交付或租赁物权属判断。"
        lines.append(f"| 待补资料 | {gap_text} | {impact} |")
    if not assets and not domain.get("gaps"):
        lines.append("| - | 资产与合规资料状态待核。 | 需回填备案、接入批复、土地/产权、消防和设备信息。 |")
    return lines


def _feasibility_records(context: Any) -> Mapping[str, Any]:
    records = _domain(context, "feasibility").get("records", {})
    return records if isinstance(records, Mapping) else {}


def _revenue_assumptions(context: Any) -> list[Mapping[str, Any]]:
    records = _feasibility_records(context)
    rows = records.get("revenue_assumptions", [])
    if isinstance(rows, list) and rows:
        return _active_rows(rows)
    audit = records.get("revenue_audit", {})
    if isinstance(audit, Mapping):
        rows = audit.get("revenue_assumptions") or audit.get("rows") or []
        return _active_rows(rows)
    return []


def _normalize_calculated(value: Any) -> str:
    if value is True:
        return "✓"
    if value is False or value is None:
        return "-"
    text = md_cell(value)
    if text in {"✓", "是", "有", "已测算", "测算", "作为主收益"}:
        return "✓"
    return "-" if text in {"", "-", "无", "否"} or "未" in text else "✓"


def _normalize_treatment(value: Any) -> str:
    text = md_cell(value).replace("暂无法判断", "无法判断")
    return text or "无法判断"


def _revenue_row(row: Mapping[str, Any]) -> dict[str, Any]:
    return {
        "item": _first(row, ["item", "收益项", "revenue_item", "channel"], "收益项待核"),
        "calculated": _normalize_calculated(_first(row, ["file_calculated", "文件是否测算", "可研是否测算"])),
        "basis": _first(row, ["file_basis", "file_assumption", "文件口径", "可研测算口径", "basis"]),
        "policy": _first(row, ["current_policy_rule", "现行政策/市场规则", "policy_rule"]),
        "treatment": _normalize_treatment(_first(row, ["model_treatment", "模型处理", "处理建议"])),
        "action": _first(row, ["recalculation_action", "重算方法/核验动作", "核验动作", "verification_action"]),
        "realization_conditions": _first(row, ["realization_conditions", "实现条件"]),
        "sensitivity_variables": _first(row, ["sensitivity_variables", "主要敏感变量"]),
        "difference": _first(row, ["difference", "差异"]),
        "handling": _first(row, ["handling", "处理建议"]),
        "refs": _refs(row),
    }


def _first(row: Mapping[str, Any], names: Iterable[str], default: Any = "") -> Any:
    for name in names:
        value = row.get(name)
        if value not in (None, ""):
            return value
    return default


def _default_recalc(item: str, treatment: str) -> str:
    item = md_cell(item)
    if "现货" in item:
        return "索取过去一年节点/分区15min电价、充放电策略、限充限放记录和结算单后重算。"
    if "二次调频" in item:
        return "请补充二次调频准入材料、调用记录、结算单和运营方策略说明。"
    if "一次调频" in item:
        return "请补充一次调频准入材料、调用记录、结算单和运营方策略说明。"
    if "容量" in item:
        return "按现行容量补偿/容量电费规则、并网容量、可用率和结算周期重算。"
    if "调峰" in item or "保供" in item:
        return "核验现行辅助服务规则、调用记录和结算单后确认处理。"
    if treatment == "剔除":
        return f"从现金流主收益中剔除{item}，并说明替代收益项。"
    return f"补充{item}对应合同、结算单、运营策略和官方规则后复核。"


def _benchmark_rows(context: Any) -> list[Mapping[str, Any]]:
    records = _domain(context, "revenue").get("records", {})
    rows = records.get("benchmark", []) if isinstance(records, Mapping) else []
    return _active_rows(rows)


def render_section_4(context: Any) -> list[str]:
    domain = _domain(context, "feasibility")
    records = _feasibility_records(context)
    facts = _facts(domain)
    extract = str(records.get("extract") or "").strip()
    payload = records.get("payload", {})
    lines = [
        "## 4. 可研报告核心提取与时效性校验",
        "",
        "| 文件全名 | 出具机构 | 版本/日期 | 项目规模 | 总投资 | 证据索引 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    documents = payload.get("documents", []) if isinstance(payload, Mapping) else []
    if not documents and isinstance(payload, Mapping) and any(payload.get(key) for key in ["file", "source_file", "institution", "date", "scale", "total_investment"]):
        documents = [payload]
    for row in _active_rows(documents):
        lines.append(f"| {md_cell(_first(row, ['file', 'source_file', 'file_name']))} | {md_cell(_first(row, ['institution', '出具机构']))} | {md_cell(_first(row, ['version', 'date', '版本/日期']))} | {md_cell(_first(row, ['scale', 'project_scale', '规模']))} | {md_cell(_first(row, ['total_investment', '总投资']))} | {_cite(context, row)} |")
    if not documents:
        tables = records.get("extract_tables", [])
        scale = _fact_value(facts, ["规模", "容量"], _table_value(tables, ["建设规模"], ["口径", "结果", "值"]) or "未在结构化表格单列")
        investment = _fact_value(facts, ["投资"], _table_value(tables, ["静态投资", "动态投资"], ["口径", "结果", "值"]) or "见可研财务结果")
        lines.append(f"| {_run(context).get('project_name', '项目')}可研/收益资料 | 直接阅读摘要已形成 | 报告编制期/见数据时效表 | {scale} | {investment} | {_cite(context, facts)} |")
    lines.extend(["", "| 主题 | 可研表述 | 抽取结论 | 备注 |", "| :--- | :--- | :--- | :--- |"])
    topics = payload.get("key_fields") or payload.get("topics") if isinstance(payload, Mapping) else []
    if isinstance(topics, Mapping):
        topics = [{"topic": key, "statement": value} for key, value in topics.items()]
    if not isinstance(topics, list):
        topics = []
    for row in _active_rows(topics):
        if isinstance(row, Mapping):
            lines.append(f"| {md_cell(_first(row, ['topic', '主题']))} | {md_cell(_first(row, ['statement', '可研表述', 'text']))} | {md_cell(_first(row, ['conclusion', '抽取结论', 'value']))} | {_cite(context, row)} |")
    payload_facts = payload.get("facts") or payload.get("fields") if isinstance(payload, Mapping) else []
    if isinstance(payload_facts, Mapping):
        payload_facts = [{"attribute": key, "value": value} for key, value in payload_facts.items()]
    for row in _active_rows(payload_facts):
        lines.append(f"| {md_cell(_first(row, ['attribute', 'predicate', 'field', '主题']))} | {md_cell(_first(row, ['value_raw', 'value', 'statement', '可研表述']))} | {md_cell(_first(row, ['value_normalized', 'conclusion', '抽取结论']))} | {_cite(context, row)} |")
    extract_tables = records.get("extract_tables", [])
    if isinstance(extract_tables, list):
        for table in extract_tables:
            if not isinstance(table, list):
                continue
            for row in table:
                if not isinstance(row, Mapping):
                    continue
                topic = _first(row, ["项目", "指标", "层级", "主题", "数据类别", "数据项"])
                statement = _first(row, ["口径", "结果", "H1净收益", "值", "可研怎么写", "文件表述"])
                conclusion = _first(row, ["来源", "年化/合计", "信审处理", "引用年份/期间", "现行口径", "审查结论"])
                if topic or statement or conclusion:
                    lines.append(f"| {md_cell(topic) or '可研摘录'} | {md_cell(statement)} | {md_cell(conclusion)} | {_cite(context, row)} |")
    for fact in facts:
        lines.append(f"| {md_cell(fact.get('attribute'))} | {md_cell(fact.get('value_raw'))} | {md_cell(fact.get('value_normalized'))} | {_cite(context, fact)} |")
    if extract:
        lines.extend(["", "可研直接阅读摘录：", "", extract[:5000]])
    vintage = records.get("data_vintage", [])
    vintage = _active_rows(vintage)
    if vintage:
        lines.extend(["", "| 数据类别 | 可研怎么写 | 引用年份/期间 | 现行口径 | 审查结论 | 证据索引 |", "| :--- | :--- | :--- | :--- | :--- | :--- |"])
        for row in vintage:
            lines.append(f"| {md_cell(_first(row, ['data_category', 'data_item', '数据类别', 'category']))} | {md_cell(_first(row, ['file_statement', 'value', '可研怎么写', 'statement']))} | {md_cell(_first(row, ['period', 'vintage', '引用年份/期间', 'year']))} | {md_cell(_first(row, ['current_basis', 'staleness_or_conflict', '现行口径']))} | {md_cell(_first(row, ['review_conclusion', 'judgment', '审查结论', 'conclusion']))} | {_cite(context, row)} |")
    assumptions = _revenue_assumptions(context)
    if assumptions:
        lines.extend(["", "| 收益项 | 可研测算口径 | 当前政策/市场口径 | 差异 | 处理建议 | 证据索引 |", "| :--- | :--- | :--- | :--- | :--- | :--- |"])
        for raw in assumptions:
            row = _revenue_row(raw)
            lines.append(f"| {md_cell(row['item'])} | {md_cell(row['basis'])} | {md_cell(row['policy']) or '待政策模块复核'} | {md_cell(raw.get('difference') or raw.get('差异'))} | {md_cell(raw.get('handling') or raw.get('处理建议') or row['treatment'])} | {_cite(context, raw)} |")
    if not topics and not facts and not extract and not assumptions:
        lines.append("| - | 可研领域状态为缺失。 | 需补可研正文、收益表和引用期间。 |")
    return lines


def render_section_5(context: Any) -> list[str]:
    domain = _domain(context, "grid_access")
    payload = _access_payload(context)
    items = _access_items(context) or _access_evidence_rows(context)
    c1 = _c1(context)
    lines = [
        "## 5. 接入系统、潮流与断面分析",
        "",
        "物理约束（线路、主变、断面限值）",
        "-> 调度约束（限充、限放、AGC上下限、SOC预留）",
        "-> 市场约束（现货出清、辅助服务可交付性）",
        "-> 收益约束（价差、调用小时、考核扣减）",
        "",
        "| 项目 | 已定位信息 | 风控含义 | 证据 |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for row in items:
        lines.append(f"| {md_cell(_first(row, ['item', '项目']))} | {md_cell(_first(row, ['located_info', '文件定位事实', 'value', 'details']))} | {md_cell(_first(row, ['risk_meaning', '可能影响', 'risk']))} | {_cite(context, row)} |")
    if not items:
        lines.append(f"| - | 接入系统领域{_label_status(domain.get('status'))}。 | 接入节点、设备、断面和计量边界需要补结构化事实。 | - |")
    access_image_layer = md_cell(payload.get("access_image_layer"))
    if access_image_layer == "partial":
        lines.extend([
            "",
            "接入图像层状态：已读文本层暂未定位；图像层/附件页尚未完整结构化，需以 OCR/视觉结果复核。",
        ])
    lines.extend(_access_analysis_lines(context))
    shared = payload.get("shared_facilities") or payload.get("shared_facility_items") or []
    shared_signal = _read(context).get("run_status", {}).get("preflight_signals", {}).get("shared_facility_signals", []) if isinstance(_read(context).get("run_status", {}), Mapping) else []
    conclusion = payload.get("shared_facility_conclusion")
    if shared or shared_signal or conclusion:
        lines.extend(["", "### 共用升压站/外送线路影响分析", "", "| 共用事项 | 文件定位事实 | 可能影响 | 当前判断 | 需追问/补材料 | 证据索引 |", "| :--- | :--- | :--- | :--- | :--- | :--- |"])
        rows = shared if isinstance(shared, list) else [shared]
        if not rows and shared_signal:
            rows = [{"item": "共用设施信号", "located_info": "、".join(_list_text(shared_signal)), "judgment": "信号已触发，项目文件证据待核。"}]
        for row in rows:
            if isinstance(row, Mapping):
                lines.append(f"| {md_cell(_first(row, ['item', '事项', 'shared_item'], '共用设施'))} | {md_cell(_first(row, ['located_info', 'file_statement', '文件定位事实', 'fact', 'description']))} | {md_cell(_first(row, ['impact', 'project_specific_impact', '可能影响', 'risk_meaning']))} | {md_cell(_first(row, ['judgment', 'current_judgment', '当前判断', 'status', 'model_treatment']))} | {md_cell(_first(row, ['question', 'questions_or_materials', '需追问/补材料', 'material_request']))} | {_cite(context, row)} |")
        if conclusion:
            lines.append(f"| 综合判断 | {md_cell(conclusion)} | 需要把实际规模、接入电压、计量和运营扣减边界联动核验。 | {md_cell(domain.get('status'))} | 补共用设施协议、一次接线图和计量边界。 | {_cite(context, items)} |")
    if c1.get("present"):
        if c1.get("status") == "stale":
            lines.extend(["", "C1新鲜度：已过期；C1数值不进入正文，A层接入事实和重跑请求继续保留。"])
        elif _c1_rows_allowed(c1):
            lines.extend(_c1_status_lines(c1),)
            lines.extend(_a_layer_lines(context))
            lines.extend(_c1_panel_lines(context))
        else:
            lines.extend(["", _c1_status_line(c1), "", "当前只展示A层接入事实；C1定量结果尚未满足支持门槛。"])
            lines.extend(f"- C1支持缺口：{md_cell(item)}" for item in c1.get("blockers", []) or ["未形成合格比较集"])
    return lines


def _access_analysis_lines(context: Any) -> list[str]:
    payload = _access_payload(context)
    chain = payload.get("analysis_chain") or payload.get("reasoning_layers")
    if isinstance(chain, list) and chain:
        lines = ["", "### A层事实与运行接口", "", "| 分析项 | 当前结论 | 证据 |", "| :--- | :--- | :--- |"]
        for item in chain:
            if isinstance(item, Mapping):
                lines.append(f"| {md_cell(_first(item, ['layer', '分析项']))} | {md_cell(_first(item, ['conclusion', 'text', '当前结论']))} | {_cite(context, item)} |")
        return lines
    return [
        "",
        "### A层事实与运行接口",
        "",
        "| 分析项 | 当前状态 |",
        "| :--- | :--- |",
        f"| 物理对象 | 接入节点、监测设备和断面：{md_cell(payload.get('access_scope') or '待从接入系统资料结构化')}。 |",
        "| 运行边界 | 需要同场景基准、满充、满放潮流和允许限值。 |",
        "| 收益接口 | 需要把场景功率边界连接到逐时调度、SOC和结算数据。 |",
    ]


def _c1_status_lines(c1: Mapping[str, Any]) -> list[str]:
    return ["", _c1_status_line(c1), ""]


def _a_layer_lines(context: Any) -> list[str]:
    rows = _c1_rows(context)
    if not rows:
        return []
    project_power = max((_decimal(row.get("storage_power_mw")) or Decimal("0") for row in rows), default=Decimal("0"))
    lines = [
        "",
        "### A层物理—运行—模型接口分析",
        "",
        f"当前结构化场景的储能动作功率上限为{_mw(project_power)}；以下推理按物理结果、调度边界、SOC窗口和收益模型变量分层展开。",
        "",
    ]
    for index, group in enumerate(_c1_groups(context), 1):
        representative = group[0]
        baseline = _action_row(group, "baseline")
        discharge = _action_row(group, "discharge")
        charge = _action_row(group, "charge")
        lines.extend([
            f"##### 场景{index}｜{_scenario_label(representative)}",
            "",
            "| 分析项 | 本场景结论 |",
            "| :--- | :--- |",
            f"| 报告读数 | 基准：{md_cell(_result_text(baseline))}；满放：{md_cell(_result_text(discharge))}；满充：{md_cell(_result_text(charge))}。 |",
            f"| 动作造成的实际变化 | {md_cell(_action_change(group))} |",
            f"| 设备约束结论 | {md_cell(_core_judgment(group))} |",
            f"| 调度动作 | {md_cell(_dispatch_text(group))} |",
            f"| SOC窗口 | {md_cell(_soc_text(context, group))} |",
            f"| 收益接口 | {md_cell(_cashflow_text(group))} |",
            f"| 证据 | {_cite(context, group)} |",
            "",
        ])
    lines.extend([
        "#### 场景覆盖与排序边界",
        "",
        f"当前覆盖：{md_cell(_c1(context).get('coverage_status'))}；正文与表格口径：{md_cell(_c1(context).get('reconciliation_status'))}。项目级结论范围按已覆盖场景和已披露方法限定。",
        "",
        "#### 4. 调度指令如何进入现金流",
        "",
        "| 物理结果 | 调度安排 | 需要回填的模型字段 | 当前处理 |",
        "| :--- | :--- | :--- | :--- |",
        "| 设备或断面余量收紧 | 按场景执行限充/限放并留出实时误差裕度。 | 场景发生小时、计划/实际功率、SOC初末值、RTE、调度结算和考核扣减。 | 年度收益待逐时数据回填。 |",
        "| 端点比较存在差异 | 保留方法、限值和源表定位，区分基准变化与满充/满放端点差。 | 充放电动作、持续时长、调用频次、结算价格和实际受限功率。 | 静态结果支持工程边界，尚不直接年化。 |",
        "| 关键接入字段缺失 | 补接入意见、一次/二次图、计量和调度协议。 | AGC/AVC、关口计量、限充限放小时和收益接口。 | 纳入P0核验。 |",
    ])
    return lines


def _c1_panel_lines(context: Any) -> list[str]:
    lines = ["", "### C1全量定量面板", "", _c1_status_line(_c1(context)), ""]
    for group in _c1_groups(context):
        representative = group[0]
        actions = {
            "baseline": _action_row(group, "baseline"),
            "discharge": _action_row(group, "discharge"),
            "charge": _action_row(group, "charge"),
        }
        headers = ["定量字段", _action_header(actions["baseline"], "基准工况"), _action_header(actions["discharge"], "满放"), _action_header(actions["charge"], "满充")]
        lines.extend([
            "",
            f"#### {_scenario_label(representative)}",
            "",
            f"校核设备：{md_cell(representative.get('outage_equipment')) or '待核'}；监测对象：{md_cell(representative.get('monitored_object')) or '待核'}；约束层：{_layer_cn(representative.get('constraint_layer'))}；校核方法：{_method_cn(representative.get('analysis_method'))}。",
            "",
            "| " + " | ".join(headers) + " |",
            "| :--- | :--- | :--- | :--- |",
        ])
        fields = ["监测值", "源表符号读数", "允许限值", "利用率", "余量", "受限功率", "相对基准", "端点差", "流向", "物理判断", "动作效果", "限值依据", "比较依据", "受限功率语义", "数据精度/边界误差", "表格/正文冲突", "证据定位"]
        for field_name in fields:
            values = [_c1_panel_value(row, field_name, action) for action, row in actions.items()]
            lines.append("| " + " | ".join([field_name] + [md_cell(value) for value in values]) + " |")
    return lines


def _c1_panel_value(row: Mapping[str, Any] | None, field_name: str, action: str) -> str:
    if not row:
        return "—"
    if field_name == "监测值":
        return _display_mw(row)
    if field_name == "源表符号读数":
        raw = md_cell(row.get("source_signed_value_mw")) or md_cell(row.get("monitored_value_mw"))
        return f"{raw}MW" if raw and not raw.endswith("MW") else raw or "—"
    if field_name == "允许限值":
        return _mw(row.get("limit_mw"))
    if field_name == "利用率":
        reported = row.get("reported_utilization_pct")
        calculated = row.get("calculated_utilization_pct")
        return f"报告{_percent(reported)} / 复算{_percent(calculated)}" if reported not in (None, "") else f"复算{_percent(calculated)}"
    if field_name == "余量":
        return _mw(_headroom(row))
    if field_name == "受限功率":
        value = row.get("normalized_restricted_power_mw")
        source = row.get("reported_constraint_value_mw")
        return _mw(value if value not in (None, "") else source) if value not in (None, "") or source not in (None, "") else "未披露"
    if field_name == "相对基准":
        key = "charge_vs_baseline_mw" if action == "charge" else "discharge_vs_baseline_mw" if action == "discharge" else ""
        return _mw(row.get(key), signed=True) if key else "—"
    if field_name == "端点差":
        return _mw(row.get("endpoint_loading_difference_mw"), signed=True) if action == "charge" else "—"
    if field_name == "流向":
        return md_cell(row.get("flow_direction")) or "—"
    if field_name == "物理判断":
        return md_cell(row.get("physical_status")) or "—"
    if field_name == "动作效果":
        return {
            "charge_increases": "充电使监测值增加", "charge_reduces": "充电使监测值减少", "charge_no_change": "充电无变化",
            "discharge_increases": "放电使监测值增加", "discharge_reduces": "放电使监测值减少", "discharge_no_change": "放电无变化",
            "endpoint_order_only": "仅比较端点",
        }.get(md_cell(row.get("action_effect")), md_cell(row.get("action_effect")) or "—")
    if field_name == "限值依据":
        return md_cell(row.get("limit_basis")) or "—"
    if field_name == "比较依据":
        return {"same_scenario_baseline": "相对同场景基准", "equal_power_charge_discharge_endpoints": "同功率满充/满放端点比较", "none": "未形成动作比较"}.get(md_cell(row.get("comparison_basis")), md_cell(row.get("comparison_basis")) or "—")
    if field_name == "受限功率语义":
        return {"negative_means_restricted": "源表负值按超限功率读取", "explicit_restricted_power": "源表直接披露受限功率"}.get(md_cell(row.get("constraint_value_semantics")), md_cell(row.get("constraint_value_semantics")) or "未说明")
    if field_name == "数据精度/边界误差":
        return f"源表精度{_mw(row.get('source_resolution_mw'))}；边界误差{_mw(row.get('boundary_tolerance_mw'))}"
    if field_name == "表格/正文冲突":
        return md_cell(row.get("source_conflict")) or "—"
    if field_name == "证据定位":
        locator = md_cell(row.get("source_locator")) or "源表待核"
        page = md_cell(row.get("pdf_page"))
        printed = md_cell(row.get("printed_page"))
        pages = "，".join(item for item in [f"PDF第{page}页" if page else "", f"印刷第{printed}页" if printed else ""] if item)
        return f"{locator}（{pages}）" if pages else locator
    return "—"


def render_section_6(context: Any) -> list[str]:
    assumptions = [_revenue_row(row) for row in _revenue_assumptions(context)]
    model = _domain(context, "revenue").get("records", {}).get("model", {})
    model = model if isinstance(model, Mapping) else {}
    if not assumptions:
        assumptions = [_revenue_row(row) for row in _active_rows(model.get("revenue_channels", []))]
    if not assumptions:
        for source in _policy_sources(context):
            channels = _first(source, ["applicable_revenue_channel", "revenue_channel"], "省级政策收益通道")
            if isinstance(channels, list):
                channels = "/".join(md_cell(item) for item in channels)
            title = md_cell(_first(source, ["source_title", "source_label"], "政策来源"))
            summary = md_cell(_first(source, ["summary", "current_rule"], "待补规则摘要"))
            assumptions.append(
                {
                    "item": channels,
                    "calculated": "-",
                    "basis": "项目文件未定位结构化收益测算。",
                    "policy": f"{title}：{summary}",
                    "treatment": "待材料回测",
                    "action": _default_recalc(md_cell(channels), "待材料回测"),
                    "refs": _refs(source),
                }
            )
    for row in assumptions:
        if not md_cell(row.get("policy")):
            policy_rule = _policy_rule_for_item(context, md_cell(row.get("item")))
            if policy_rule:
                row["policy"] = policy_rule
                if row.get("treatment") == "无法判断" and any(token in md_cell(row.get("item")) for token in ["现货", "调频", "容量"]):
                    row["treatment"] = "待材料回测"
    lines = [
        "## 6. 收益模式与测算复核",
        "",
        "| 收益项 | 文件测算值 | 政策依据 | 实现条件 | 主要敏感变量 | 核验结论 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for raw in assumptions:
        lines.append(f"| {md_cell(raw['item'])} | {md_cell(raw['basis']) or '未形成'} | {md_cell(raw['policy']) or '待政策核验'} | {md_cell(raw.get('realization_conditions') or '准入、调用、结算和合同责任需闭合')} | {md_cell(raw.get('sensitivity_variables') or '调用时长、功率、价格、效率和考核')} | {md_cell(raw['treatment'])} {_cite(context, raw)} |")
    if not assumptions:
        lines.append("| - | 项目收益模型状态待核。 | 需补现行政策/市场规则。 | 需补合同和结算条件。 | 需补价格、调用、效率和衰减变量。 | 无法判断。 |")
    benchmarks = _benchmark_rows(context)
    if benchmarks:
        lines.extend(["", "### 6.1 多来源收益对照表（弱证据）", "", "| 参考来源 | 规模口径 | 总收益 | 收益结构 | 对本项目提示 | reference |", "| :--- | :--- | :--- | :--- | :--- | :--- |"])
        for row in benchmarks:
            lines.append(f"| {md_cell(_first(row, ['source_label', 'source']))} | {md_cell(_first(row, ['scale', 'scale_basis']))} | {md_cell(_first(row, ['total_revenue', '总收益']))} | {md_cell(_first(row, ['revenue_structure', '收益结构']))} | {md_cell(_first(row, ['project_hint', '对本项目提示']))} | {_cite(context, row)} |")
    floor_text = _operator_floor_text(context)
    if floor_text:
        lines.extend(["", f"运营兜底/收益下限提示：{floor_text}"])
    lines.extend(["", "### 6.2 收益项复核与模型处理表", "", "| 收益项 | 可研是否测算 | 可研金额/公式 | 现行政策/市场规则 | 模型处理 | 重算方法/核验动作 | reference |", "| :--- | :---: | :--- | :--- | :--- | :--- | :--- |"])
    if assumptions:
        for row in assumptions:
            action = md_cell(row["action"]) or _default_recalc(md_cell(row["item"]), row["treatment"])
            lines.append(f"| {md_cell(row['item'])} | {row['calculated']} | {md_cell(row['basis'])} | {md_cell(row['policy']) or '未定位现行政策/市场规则。'} | {row['treatment']} | {action} | {_cite(context, row)} |")
    else:
        lines.append("| - | - | 未定位结构化收益测算。 | 未定位现行政策/市场规则。 | 无法判断 | 补充可研收益表、运营合同、结算数据和政策检索结果后复核。 | - |")
    cashflow = _domain(context, "revenue").get("records", {}).get("cashflow_terms", {})
    cashflow = cashflow if isinstance(cashflow, Mapping) else {}
    costs = _active_rows(model.get("cost_items", []) or cashflow.get("cost_items", []))
    if isinstance(costs, list) and costs:
        lines.extend(["", "### 6.3 成本项", "", "| 成本项 | 文件测算值 | 合同依据 | 是否进入现金流测算 | 备注 |", "| :--- | :--- | :--- | :--- | :--- |"])
        for row in costs:
            if isinstance(row, Mapping):
                lines.append(f"| {md_cell(_first(row, ['item', 'name', '成本项']))} | {md_cell(_first(row, ['value', 'file_value', '文件测算值']))} | {md_cell(_first(row, ['contract_basis', '合同依据']))} | {md_cell(_first(row, ['in_cashflow', '是否进入现金流测算']))} | {md_cell(_first(row, ['notes', '备注']))} {_cite(context, row)} |")
    return lines


def _operator_floor_text(context: Any) -> str:
    records = _domain(context, "operator").get("records", {})
    records = records if isinstance(records, Mapping) else {}
    extract = str(records.get("contract_extract") or "").strip()
    if extract:
        matches = []
        for sentence in extract.splitlines():
            if not any(token in sentence for token in ["兜底", "保底", "差额补足"]):
                continue
            cells = [cell.strip() for cell in sentence.strip().strip("|").split("|")]
            if len(cells) >= 3:
                if "兜底" in cells[0] or "差额补足" in cells[0]:
                    matches.append(f"合同口径：{cells[1]}；债权影响：{cells[2]}")
                else:
                    matches.append("；".join(cell for cell in cells[:3] if cell))
            else:
                matches.append(sentence.strip(" -*"))
        if matches:
            return "；".join(matches[:3])
    for fact in _facts(_domain(context, "operator")):
        value = md_cell(fact.get("value_normalized") or fact.get("value_raw"))
        if any(token in md_cell(fact.get("attribute")) for token in ["兜底", "保障", "保底"]):
            return f"{md_cell(fact.get('attribute'))}：{value} {_cite(context, fact)}".strip()
    return ""


def _policy_rule_for_item(context: Any, item: str) -> str:
    """Attach the policy source that actually covers a revenue item."""

    normalized_item = md_cell(item)
    for source in _policy_sources(context):
        channels = _first(source, ["applicable_revenue_channel", "revenue_channel"], [])
        if isinstance(channels, str):
            channels = re.split(r"[/／、,，\s]+", channels)
        for channel in channels if isinstance(channels, list) else []:
            channel_text = md_cell(channel)
            if channel_text and (channel_text in normalized_item or normalized_item in channel_text):
                title = md_cell(_first(source, ["source_title", "source_label"], "政策来源"))
                summary = md_cell(_first(source, ["summary", "current_rule"], "待补规则摘要"))
                return f"{title}：{summary}" if summary else title
    return ""


def render_section_7(context: Any) -> list[str]:
    domain = _domain(context, "operator")
    records = domain.get("records", {})
    records = records if isinstance(records, Mapping) else {}
    obligations = records.get("obligations", [])
    obligations = _active_rows(obligations)
    extract = str(records.get("contract_extract") or "").strip()
    strength = str(records.get("strength_scan") or "").strip()
    lines = ["## 7. 运营合同与现金流兜底", "", "| 事项 | 合同约定 | 对现金流的影响 | 证据索引 |", "| :--- | :--- | :--- | :--- |"]
    for row in obligations:
        if isinstance(row, Mapping):
            lines.append(f"| {md_cell(_first(row, ['item', '事项', 'obligation', 'obligation_type']))} | {md_cell(_first(row, ['contract_term', '合同约定', 'term', 'term_or_amount', 'value']))} | {md_cell(_first(row, ['cashflow_impact', 'credit_effect', '对现金流的影响', 'impact']))} | {_cite(context, row)} |")
    for fact in _facts(domain):
        lines.append(f"| {md_cell(fact.get('attribute'))} | {md_cell(fact.get('value_normalized') or fact.get('value_raw'))} | 需要映射到租金支付、收益下限和违约责任。 | {_cite(context, fact)} |")
    if extract:
        lines.extend(["", "运营合同直接阅读摘录：", "", extract[:6000]])
    if strength:
        lines.extend(["", "运营方实力与履约资料：", "", strength[:4000]])
    if not obligations and not extract and not _facts(domain):
        lines.append(f"| - | 运营领域{_label_status(domain.get('status'))}。 | 需确认收益下限、扣减、免责、结算和差额补足路径。 | - |")
    return lines


def _policy_sources(context: Any) -> list[Mapping[str, Any]]:
    records = _domain(context, "policy").get("records", {})
    sources = records.get("sources", []) if isinstance(records, Mapping) else []
    return _active_rows(sources)


def render_section_8(context: Any) -> list[str]:
    records = _domain(context, "policy").get("records", {})
    records = records if isinstance(records, Mapping) else {}
    sources = _policy_sources(context)
    index_rows = records.get("source_index", []) if isinstance(records.get("source_index", []), list) else []
    sources = sources or [row for row in index_rows if isinstance(row, Mapping)]
    if not sources:
        sources = _benchmark_rows(context)
    revenue_assumptions = [_revenue_row(row) for row in _revenue_assumptions(context)]
    lines = [
        "## 8. 省级政策与市场机制扫描",
        "",
        "来源等级：official_current、official_historical、project_file、local_reference_pack、weak_benchmark、pending_official、unverified；当前结论按来源等级和适用项目条件分层。",
        "",
        "| 政策方向 | 现行规则 | 适用项目/收益项 | 文件全称及文号 | 发文机关 | 发布日期 | 官方链接 | reference |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for row in sources:
        channels = _first(row, ["applicable_revenue_channel", "revenue_channel", "收益项"], "省级储能市场机制")
        if isinstance(channels, list):
            channels = "、".join(md_cell(item) for item in channels)
        level = _first(row, ["source_level", "来源等级", "evidence_level"], "official_current" if md_cell(row.get("official_url")) and "待" not in md_cell(row.get("official_url")) else "weak_benchmark")
        rule = _first(row, ["summary", "current_rule", "现行规则/检索结论"], "待补规则摘要")
        lines.append(f"| {md_cell(channels)} | 来源等级：{md_cell(level)}；{md_cell(rule)} | {md_cell(channels)} | {md_cell(_first(row, ['source_title', 'source_label', '文件全称及文号']))} | {md_cell(_first(row, ['issuer', '发文机关']))} | {md_cell(_first(row, ['publish_date', '发布时间', '发布日期']))} | {md_cell(_first(row, ['official_url', '链接/来源'], '本地项目文件'))} | {_cite(context, row)} |")
    if not sources:
        if revenue_assumptions:
            for row in revenue_assumptions:
                lines.append(f"| {md_cell(row['item'])} | 待补官方来源；当前项目/收益审计口径：{md_cell(row['basis'])} | {md_cell(row['item'])} | 待补官方来源 | 待补 | 待补 | 待补 | {_cite(context, row)} |")
        else:
            lines.append("| - | 未形成结构化官方政策来源。 | 现货、辅助服务、容量补偿和并网接入条件待核。 | - | - | - | - | - |")
    official_status = records.get("policy_official_search_status") or records.get("search_status")
    if official_status:
        lines.extend(["", f"官方检索状态：{md_cell(official_status)}。"])
    for gap in _domain(context, "policy").get("gaps", []):
        lines.append(f"- 政策缺口：{md_cell(gap)}")
    return lines


def _credit_rows(context: Any) -> tuple[list[Mapping[str, Any]], list[Mapping[str, Any]]]:
    records = _domain(context, "credit").get("records", {})
    records = records if isinstance(records, Mapping) else {}
    debts = _active_rows(records.get("debt_rows", []))
    guarantees = _active_rows(records.get("guarantee_rows", []))
    facts = _facts(_domain(context, "credit"))
    if not debts:
        json_facts = records.get("facts", {})
        if isinstance(json_facts, Mapping):
            debts = json_facts.get("subjects") or json_facts.get("records") or json_facts.get("debt_rows") or []
            debts = _active_rows(debts)
    if not debts:
        debts = facts
    return debts, guarantees


def render_section_9(context: Any) -> list[str]:
    domain = _domain(context, "credit")
    records = domain.get("records", {}) if isinstance(domain.get("records", {}), Mapping) else {}
    summary = str(records.get("summary") or "").strip()
    debts, guarantees = _credit_rows(context)
    lines = [
        "## 9. 担保、征信与主体实力",
        "",
        "征信结论：",
        "",
        summary[:3000] if summary else "征信与担保领域状态为" + _label_status(domain.get("status")) + "，直接债务、或有负债和保证责任待核。",
        "",
        "| 主体 | 报告类型 | 报告日期 | 直接债务余额 | 或有负债余额 | 逾期/关注 | 备注 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for row in debts:
        if isinstance(row, Mapping):
            lines.append(f"| {md_cell(_first(row, ['subject', '主体', 'name']))} | {md_cell(_first(row, ['report_type', 'debt_type', '报告类型']))} | {md_cell(_first(row, ['report_date', '报告日期']))} | {md_cell(_first(row, ['direct_debt', 'known_balance_or_limit', '直接债务余额']))} | {md_cell(_first(row, ['contingent_debt', 'contingent_balance', '或有负债余额']))} | {md_cell(_first(row, ['overdue_attention', 'overdue_status', '逾期/关注']))} | {md_cell(_first(row, ['notes', '备注']))} {_cite(context, row)} |")
    if not debts:
        lines.append("| - | - | - | - | - | - | 需补主体征信和债务结构化表。 |")
    lines.extend(["", "| 担保主体 | 担保方式 | 担保范围 | 担保金额/上限 | 保证期间 | 触发条件 | 文件来源 | 证据索引 |", "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |"])
    for row in guarantees:
        if isinstance(row, Mapping):
            lines.append(f"| {md_cell(_first(row, ['guarantor', '担保主体', 'subject']))} | {md_cell(_first(row, ['guarantee_type', '担保方式']))} | {md_cell(_first(row, ['scope', 'guaranteed_scope', '担保范围']))} | {md_cell(_first(row, ['amount', 'known_capacity_or_asset', '担保金额/上限']))} | {md_cell(_first(row, ['period', '保证期间']))} | {md_cell(_first(row, ['trigger', 'status', '触发条件']))} | {md_cell(_first(row, ['source_file', '文件来源']))} | {_cite(context, row)} |")
    if not guarantees:
        lines.append("| - | - | - | - | - | - | 待补担保文件 | - |")
    parties = _domain(context, "parties").get("records", {}).get("parties", [])
    repayment_roles = ["承租人", "项目公司", "保证人", "实控人", "股东", "运营方", "兜底"]
    names = "、".join(
        md_cell(row.get("name"))
        for row in parties
        if isinstance(row, Mapping)
        and md_cell(row.get("name"))
        and any(token in md_cell(row.get("role")) for token in repayment_roles)
    ) or "项目公司及担保主体"
    lines.extend(["", f"第二还款来源判断：需分别评估{names}的自身信用、担保主体信用、运营兜底主体履约能力、股东支持、资产抵质押和保证责任可执行性。项目收益短缺向租赁债权传导的路径包括租金支付、收益权/账户安排、保证触发与代偿；当前缺口：{'; '.join(md_cell(item) for item in domain.get('gaps', [])) or '资产负债、或有负债和付款路径需逐项核实'}。"])
    return lines


def _risk_rows(context: Any) -> list[Mapping[str, Any]]:
    rows = _domain(context, "risks").get("records", {}).get("risks", [])
    return _active_rows(rows)


def _conflict_semantic_key(conflict: Mapping[str, Any]) -> tuple[str, ...]:
    message = md_cell(conflict.get("message") or conflict.get("description") or conflict.get("text"))
    locator = md_cell(conflict.get("source_locator") or conflict.get("locator"))
    numbers = tuple(sorted(set(re.findall(r"\d+(?:\.\d+)?", message))))
    scenario = md_cell(conflict.get("scenario_id"))
    if "受限" in message and {"13", "67"}.issubset(set(numbers)):
        return ("c1_charge_conflict", "13", "67")
    for table_name in ["4.4-6", "6.6-2", "6.6-3"]:
        if table_name in locator or table_name in message:
            return ("table_conflict", table_name, *numbers)
    if numbers and locator:
        return ("located_numeric", locator, *numbers)
    if scenario:
        return ("scenario", scenario, locator, message)
    return ("message", locator, message)


def _merged_conflicts(context: Any) -> list[dict[str, Any]]:
    sources: list[Mapping[str, Any]] = []
    sources.extend(row for row in _domain(context, "grid_access").get("conflicts", []) if isinstance(row, Mapping))
    top_context = _unwrap(context)
    if hasattr(top_context, "conflicts"):
        sources.extend(row for row in top_context.conflicts if isinstance(row, Mapping))
    merged: OrderedDict[tuple[str, ...], dict[str, Any]] = OrderedDict()
    for source in sources:
        key = _conflict_semantic_key(source)
        item = dict(source)
        refs = _refs(item)
        if key not in merged:
            merged[key] = item
            if refs:
                merged[key]["evidence_ids"] = refs
            continue
        existing = merged[key]
        existing["evidence_ids"] = list(dict.fromkeys(_refs(existing) + refs))
        for field in ["message", "description", "source_locator", "clarification_request"]:
            if not md_cell(existing.get(field)) and md_cell(item.get(field)):
                existing[field] = item[field]
    return list(merged.values())


def render_section_10(context: Any) -> list[str]:
    rows = _risk_rows(context)
    c1 = _c1(context)
    lines = ["## 10. 风险提示与待核验项", "", "风险事实 -> 租赁债权影响 -> 可执行核验动作", "", "| 序号 | 风险点 | 触发依据 | 影响 | 建议核验动作 | 状态 | 证据 |", "| :---: | :--- | :--- | :--- | :--- | :--- | :--- |"]
    for index, row in enumerate(rows, 1):
        lines.append(f"| {index} | {md_cell(row.get('risk_point'))} | {md_cell(row.get('trigger_basis'))} | {md_cell(row.get('impact'))} | {md_cell(row.get('recommended_action'))} | {md_cell(row.get('status'))} | {_cite(context, row)} |")
    next_number = len(rows) + 1
    if c1.get("status") == "stale":
        lines.append(f"| {next_number} | C1定量结果已过期。 | {_c1_status_line(c1)} | 过期C1不进入收益或偿债结论，接入判断回退到A层。 | 按当前接入事实和 source_reading_manifest 重新运行C1。 | open | {_cite(context, _access_items(context))} |")
        next_number += 1
    for conflict in _merged_conflicts(context):
        if isinstance(conflict, Mapping):
            candidates = conflict.get("candidates", [])
            candidate_text = ""
            if isinstance(candidates, list):
                candidate_parts = [
                    f"{md_cell(item.get('fact_id') or item.get('source') or '来源')}={md_cell(item.get('value'))}"
                    for item in candidates
                    if isinstance(item, Mapping) and md_cell(item.get("value"))
                ]
                if candidate_parts:
                    candidate_text = "；候选：" + "；".join(candidate_parts)
            basis = md_cell(conflict.get("message") or conflict.get("description") or conflict.get("text") or conflict.get("claim_key")) + candidate_text
            action = "补原始文件并完成双方口径协调"
            clarification = conflict.get("clarification_request") or conflict.get("clarification")
            if clarification:
                action = md_cell(clarification)
            lines.append(f"| {next_number} | 源事实存在冲突。 | {basis} | 冲突字段影响项目范围判断，收益/偿债结论保持受限。 | {action}。 | open | {_cite(context, conflict)} |")
            next_number += 1
    access_items = _access_items(context)
    if access_items:
        located = "；".join(
            md_cell(_first(row, ["located_info", "文件定位事实", "value", "details"]))
            for row in access_items[:4]
            if md_cell(_first(row, ["located_info", "文件定位事实", "value", "details"]))
        )
        lines.append(f"| {next_number} | 接入域已定位事实：{located} | 接入资料、调度边界和共用设施责任需要结合源文件闭合。 | 接入约束会传导至项目收益、运营扣减和租赁债权回收。 | 补接入意见、一次/二次图、计量边界和调度/运营协议。 | open | {_cite(context, access_items)} |")
    if not rows and c1.get("status") != "stale":
        lines.append("| - | 风险登记状态待核。 | 当前资料未形成完整风险台账。 | 对租赁债权的影响待补。 | 建立风险登记表并绑定事实与证据。 | open | - |")
    return lines


def _request_rows(context: Any) -> list[Mapping[str, Any]]:
    rows = _domain(context, "qa").get("records", {}).get("rows", [])
    rows = [row for row in rows if isinstance(row, Mapping)] if isinstance(rows, list) else []
    dedup: OrderedDict[str, Mapping[str, Any]] = OrderedDict()
    for row in rows:
        key = md_cell(row.get("request_key")) or "|".join([md_cell(row.get("business_package")), md_cell(row.get("business_question")), md_cell(row.get("source_file"))])
        if key not in dedup:
            dedup[key] = row
    return list(dedup.values())


REQUEST_PACKAGE_LABELS = {
    "access": "接入系统与并网",
    "credit": "征信与担保",
    "entity_certificate": "主体证照",
    "land_property": "土地与产权",
    "project_compliance": "项目合规",
    "entity_compliance": "主体合规",
    "historical_finance": "历史财务",
    "operation_contract": "运营合同",
    "epc_supply": "EPC与供货",
    "site_contract": "场地租赁",
    "other_contract": "其他合同",
    "financial_model": "财务模型",
    "revenue_recheck": "收益复核",
}


REQUEST_IMPACT = {
    "access": "确认接入、计量和调度边界，才能判断可调用功率及收益扣减",
    "credit": "确认直接债务、或有负债和保证范围，才能判断第二还款来源",
    "operation_contract": "确认收益下限、扣减和直接主张权，才能判断运营支持是否可传导至租赁债权",
    "site_contract": "确认建设、转租和权属边界，才能判断租赁物可交付性",
    "financial_model": "确认收益、成本、融资和偿债口径，才能形成可审计现金流",
    "revenue_recheck": "确认15分钟价格、调度和结算数据，才能复核现货收益",
    "epc_supply": "确认建设交付、付款和质保责任，才能判断资产形成风险",
    "land_property": "确认土地权属、用途和期限，才能判断建设及抵押边界",
    "project_compliance": "确认备案、规划和审批对应关系，才能判断项目合规性",
    "entity_certificate": "确认主体证照和有效期，才能核实交易主体",
}


def _request_basis(context: Any, row: Mapping[str, Any]) -> str:
    files = _list_text(row.get("source_files"))
    evidence = _cite(context, row)
    parts = []
    if files:
        parts.append("资料：" + "；".join(files[:2]))
        if len(files) > 2:
            parts.append(f"等{len(files)}份")
    if evidence:
        parts.append("证据：" + evidence)
    trace = []
    for key in ["risk_ids", "gap_ids", "qa_ids", "qa_id"]:
        values = _list_text(row.get(key))
        if values:
            trace.extend(values)
    if trace:
        parts.append("关联：" + "、".join(dict.fromkeys(trace)))
    return "；".join(parts) or "已登记资料缺口"


def _request_expected(row: Mapping[str, Any]) -> str:
    source = md_cell(row.get("source_file")) or "对应资料包"
    owner = md_cell(row.get("owner_hint")) or "责任方"
    priority = md_cell(row.get("priority")) or "P1"
    return f"向{owner}取得/确认：{source}（{priority}）"


def render_section_11(context: Any) -> list[str]:
    rows = _request_rows(context)
    lines = [
        "## 11. 补材料清单",
        "",
        "本节只保留影响当前判断的业务资料请求；逐页 OCR/视觉任务留在技术台账。每项均说明已有依据、影响判断和责任方。",
        "",
        "| 优先级 | 对象/资料包 | 必问问题 | 已有依据 | 影响的判断 | 期望拿到的材料/回答 |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for row in rows:
        package = md_cell(REQUEST_PACKAGE_LABELS.get(md_cell(row.get("business_package")), row.get("business_package") or "资料核验"))
        impact = REQUEST_IMPACT.get(md_cell(row.get("business_package")), "确认关键字段，才能闭合当前项目判断")
        lines.append(
            f"| {md_cell(row.get('priority')) or 'P1'} | {package} | {md_cell(row.get('business_question') or row.get('question'))} | {_request_basis(context, row)} | {impact} | {_request_expected(row)} |"
        )
    if not rows:
        lines.append("| - | - | 当前未形成业务补材料清单。 | — | 当前判断可沿用已形成资料 | — |")
    return lines


def render_section_12(context: Any) -> list[str]:
    rows = _request_rows(context)
    summary = _read(context).get("qa_summary", {})
    access_items = _access_items(context)
    access_note = ""
    if access_items:
        access_note = "已定位接入事实：" + "；".join(
            md_cell(_first(row, ["located_info", "文件定位事实", "value", "details"]))
            for row in access_items[:4]
            if md_cell(_first(row, ["located_info", "文件定位事实", "value", "details"]))
        ) + "。"
    lines = [
        "## 12. 项目级访谈 QA 与补材料清单",
        "",
        f"技术读取记录：{summary.get('technical_raw_record_count', 0)} 条；按资料文件去重后：{summary.get('technical_unique_file_count', 0)} 个技术工作项；跨技术台账重复记录：{summary.get('technical_duplicate_record_count', 0)} 条；合并后业务 QA：{summary.get('business_qa_count', len(rows))} 项。",
        access_note,
        "",
        "| QA ID | 类型 | 文件 | 访谈/补材料问题 | 优先级 | reference |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ]
    for row in rows:
        lines.append(f"| {md_cell(row.get('qa_id'))} | {md_cell(row.get('qa_type_label') or '业务补材料/核验')} | {md_cell(row.get('source_file'))} | {md_cell(row.get('business_question') or row.get('question'))} | {md_cell(row.get('priority'))} | {_cite(context, row)} |")
    if not rows:
        lines.append("| - | - | - | 当前未形成项目级访谈或补材料事项。 | - | - |")
    return lines


def _collect_citations(markdown: str) -> list[str]:
    return sorted(set(re.findall(r"\[([FE]-\d{3,})\]\(#[fe]-\d{3,}\)", markdown)))


def _qa_rows(context: Any) -> list[Mapping[str, Any]]:
    context = _unwrap(context)
    if isinstance(context, Mapping):
        rows = context.get("domains", {}).get("qa", {}).get("records", {}).get("rows", [])
    else:
        rows = getattr(context, "qa", [])
    return [row for row in rows if isinstance(row, Mapping)] if isinstance(rows, list) else []


def _generated_files(context: Any) -> dict[str, str]:
    """Return persistence-ready QA/context payloads without touching disk."""

    context = _unwrap(context)
    rows = _qa_rows(context)
    summary = _read(context).get("qa_summary", {})
    header = [
        "qa_id", "qa_type", "qa_type_label", "business_package", "file_id", "source_file", "source_files",
        "question", "business_question", "blocking_fields", "owner_hint", "priority", "technical_job_count",
        "source_file_count", "reference", "evidence_ids", "risk_ids", "gap_ids", "request_key",
    ]
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=header)
    writer.writeheader()
    for row in rows:
        writer.writerow({key: row.get(key, "") for key in header})
    qa_md = render_section_12(context)
    context_json = {}
    if hasattr(context, "to_dict"):
        context_json = context.to_dict()
    elif isinstance(context, Mapping):
        context_json = context
    return {
        "modules/report_fusion/project_qa_checklist.csv": stream.getvalue(),
        "modules/report_fusion/project_qa_checklist.md": "\n".join(qa_md) + "\n",
        "modules/report_fusion/project_qa_generation_summary.json": json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        "report_fusion_context.json": json.dumps(context_json, ensure_ascii=False, indent=2) + "\n",
    }


def _evidence_index(context: Any, refs: Iterable[str]) -> list[str]:
    lines = ["## 证据索引", ""]
    for evidence_id in sorted(set(refs)):
        record = _registry_record(context, evidence_id)
        excerpt = md_cell(record.get("excerpt") or record.get("source_locator") or "模块或结构化证据")
        source_file = md_cell(record.get("source_file"))
        pages = []
        if record.get("pdf_page"):
            pages.append(f"PDF第{md_cell(record.get('pdf_page'))}页")
        if record.get("printed_page"):
            pages.append(f"印刷第{md_cell(record.get('printed_page'))}页")
        page_text = "，".join(pages)
        location = f"{source_file}，{page_text}，" if source_file or page_text else ""
        lines.extend([f"### {evidence_id}", "", f"{location}{excerpt}", ""])
    return lines


def render_report(context: Any) -> ReportArtifact:
    """Render fixed sections 0-12 from a resolved context."""

    context = _unwrap(context)
    sections = []
    for renderer in [
        render_section_0,
        render_section_1,
        render_section_2,
        render_section_3,
        render_section_4,
        render_section_5,
        render_section_6,
        render_section_7,
        render_section_8,
        render_section_9,
        render_section_10,
        render_section_11,
        render_section_12,
    ]:
        sections.extend(renderer(context))
        sections.extend(["", ""])
    run = _run(context)
    body = f"# {md_cell(run.get('project_name') or '项目')}重点核验报告\n\n"
    body += "\n".join(_status_header(context)) + "\n\n"
    body += "\n".join(sections).rstrip() + "\n"
    refs = _collect_citations(body)
    body += "\n" + "\n".join(_evidence_index(context, refs)).rstrip() + "\n"
    evidence_records = [_registry_record(context, ref) | {"evidence_id": ref} for ref in refs]
    diagnostics = []
    raw_diagnostics = getattr(context, "diagnostics", []) if context is not None else []
    for diagnostic in raw_diagnostics:
        diagnostics.append(diagnostic.to_dict() if hasattr(diagnostic, "to_dict") else dict(diagnostic))
    return ReportArtifact(
        markdown=body,
        evidence_index=evidence_records,
        generated_files=_generated_files(context),
        diagnostics=diagnostics,
    )


def _status_header(context: Any) -> list[str]:
    run = _run(context)
    module_labels = {
        "feasibility": "可研",
        "grid_access": "接入",
        "revenue": "收益",
        "operator": "运营",
        "credit": "征信",
        "policy": "政策",
    }
    module_text = "；".join(
        f"{module_labels[name]}={_label_status(_domain(context, name).get('status'))}"
        for name in module_labels
    )
    coverage = []
    for name in ["feasibility", "grid_access", "operator", "credit", "policy"]:
        domain = _domain(context, name)
        coverage.append(f"{module_labels[name]}:{_label_status(domain.get('status'))}")
    return [
        "> 报告版本：lease_report_fusion.v2",
        f"> 运行模式：{md_cell(run.get('mode') or 'standard')}",
        f"> 报告阶段：{_stage_label(run.get('report_stage') or 'partial_final')}",
        f"> 专业模块：{module_text}",
        f"> 覆盖率：{'；'.join(coverage)}",
        "> 本报告可用于：客户经理重点核验底稿",
    ]


__all__ = [
    "ReportArtifact",
    "md_cell",
    "ref_link",
    "render_report",
    "render_section_0",
    "render_section_1",
    "render_section_2",
    "render_section_3",
    "render_section_4",
    "render_section_5",
    "render_section_6",
    "render_section_7",
    "render_section_8",
    "render_section_9",
    "render_section_10",
    "render_section_11",
    "render_section_12",
]
