#!/usr/bin/env python3
"""Physical SOC-conserving spot price backtest engine for storage projects (v3.5)."""

from __future__ import annotations

import argparse
import csv
import datetime as dt_mod
import json
import math
import re
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np


def _ensure_runtime(required: tuple[str, ...] = ("openpyxl", "xlrd", "numpy", "scipy")) -> None:
    try:
        from scripts import _runtime
    except ImportError:
        try:
            import _runtime  # type: ignore[no-redef]
        except ImportError:
            return
    _runtime.ensure_runtime(required)


SCHEMA_VERSION = "spot_price_backtest.v3.5"
SLOTS_PER_DAY = 96
DT_HOURS = 0.25
CANONICAL_SCENARIO_KEYS = (
    "joint_clearing_upper_bound", "rt_upper_bound", "da_causal_baseline",
    "capture_75pct", "capture_50pct", "capture_25pct", "da_realized_baseline",
    "stress_a_passive_inverted", "stress_b_assessment",
)

DAILY_CSV_HEADER = [
    "date", "node", "soc_start_mwh", "soc_end_mwh", "charge_mwh", "discharge_mwh",
    "charge_windows", "discharge_windows", "realized_revenue_yuan",
    "gross_discharge_revenue_yuan", "inverted_day", "incomplete_day", "solver_mode",
    "chatter_reversals",
]


def _incomplete_row(
    date_str: str, node: str, e_soc: float, raw_p: np.ndarray, chg_p: np.ndarray, dis_p: np.ndarray
) -> dict[str, Any]:
    z = np.zeros(SLOTS_PER_DAY, dtype=float)
    return {
        "date": date_str, "node": node, "soc_start_mwh": round(e_soc, 4), "soc_end_mwh": round(e_soc, 4),
        "charge_mwh": 0.0, "discharge_mwh": 0.0, "charge_windows": "", "discharge_windows": "",
        "realized_revenue_yuan": 0.0, "gross_discharge_revenue_yuan": 0.0,
        "chg_cost_raw_yuan": 0.0, "chg_cost_eff_yuan": 0.0, "dis_rev_raw_yuan": 0.0, "dis_rev_eff_yuan": 0.0,
        "inverted_day": False, "incomplete_day": True, "solver_mode": "carry_unchanged", "chatter_reversals": 0,
        "_raw_prices": raw_p, "_chg_prices": chg_p, "_dis_prices": dis_p,
        "_p_chg": z, "_p_dis": z.copy(), "_soc": np.full(SLOTS_PER_DAY, round(e_soc, 4), dtype=float),
    }


def _normalize_header(text: Any) -> str:
    return re.sub(r"[\s（）()_]+", "", str(text or "")).lower()


def _parse_date(val: Any) -> dt_mod.date | None:
    if isinstance(val, dt_mod.datetime):
        return val.date()
    if isinstance(val, dt_mod.date):
        return val
    if isinstance(val, (int, float)) and val > 20000:
        return (dt_mod.datetime(1899, 12, 30) + dt_mod.timedelta(days=float(val))).date()
    text = str(val or "").strip().replace("T", " ").split(" ")[0].replace("/", "-").replace(".", "-")
    for fmt in ("%Y-%m-%d", "%Y%m%d") if text else ():
        try:
            return dt_mod.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _parse_time_minutes(val: Any) -> tuple[int | None, bool]:
    """Return (minutes_from_midnight, is_2400_literal)."""
    if isinstance(val, (dt_mod.datetime, dt_mod.time)):
        return val.hour * 60 + val.minute, False
    if isinstance(val, (int, float)) and not isinstance(val, bool) and 0 <= float(val) < 1.0001:
        total_min = int(round(float(val) * 1440))
        return (1440, True) if total_min == 1440 else (total_min % 1440, False)
    text = str(val or "").strip()
    if not text:
        return None, False
    if re.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}[T\s]+", text):
        text = re.split(r"[T\s]+", text)[-1]
    m = re.match(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$", text)
    if not m:
        return None, False
    hh, mm = int(m.group(1)), int(m.group(2))
    if hh == 24 and mm == 0:
        return 1440, True
    return (hh * 60 + mm, False) if (0 <= hh <= 23 and 0 <= mm <= 59) else (None, False)


def _parse_float(val: Any) -> float | None:
    if val is None or val == "" or isinstance(val, bool):
        return None
    try:
        num = float(str(val).replace(",", "").strip())
        return num if math.isfinite(num) else None
    except ValueError:
        return None


def _extract_node_from_filename(path: Path) -> str:
    stem = re.sub(r"\(\d+\)$", "", path.stem).strip()
    if "_" in stem:
        parts = [p.strip() for p in stem.split("_") if p.strip()]
        if len(parts) >= 2:
            if not re.fullmatch(r"(?:\d{6,14}|long|wide|da|rt|按日宽表|每日极值统计)", parts[1], re.I):
                return parts[1]
            if not re.fullmatch(r"(?:da|rt|日前|实时|日前电价|实时电价|日前节点电价|实时节点电价)", parts[0], re.I):
                return parts[0]
    cleaned = re.sub(r"^(?:日前|实时)(?:节点)?电价[-_.\s]*", "", stem)
    cleaned = re.sub(r"[-_.\s]*(?:\d{6,14}|LONG|按日宽表)$", "", cleaned, flags=re.I).strip()
    return cleaned or stem


def _detect_columns(headers: list[Any], forced_role: str | None = None) -> dict[str, Any]:
    norm = [_normalize_header(h) for h in headers]
    mapping: dict[str, Any] = {}
    price_words = ("电价", "价格", "price", "均价", "平均")
    for idx, h in enumerate(norm):
        if "node" not in mapping and (any(k in h for k in ("节点名称", "站点名称", "node")) or (any(k in h for k in ("节点", "站点")) and not any(pw in h for pw in price_words))):
            mapping["node"] = idx
        elif "date" not in mapping and any(k in h for k in ("日期", "交易日", "date")):
            mapping["date"] = idx
        elif "time" not in mapping and any(k in h for k in ("时点", "时间", "时段", "time", "slot", "timestamp", "datetime")):
            mapping["time"] = idx
        elif forced_role is None:
            if "da" not in mapping and ("日前" in h or h.startswith("da")):
                mapping["da"] = idx
            elif "rt" not in mapping and ("实时" in h or h.startswith("rt")):
                mapping["rt"] = idx

    skip_meta = {mapping.get("node"), mapping.get("date"), mapping.get("time")}
    def _find_col(keys: tuple[str, ...], excl: tuple[str, ...] = ()) -> int | None:
        return next((i for i, h in enumerate(norm) if i not in skip_meta and any(k in h for k in keys) and not any(e in h for e in excl)), None)

    if forced_role in ("da", "rt"):
        role_keys = ("日前", "da") if forced_role == "da" else ("实时", "rt")
        col = _find_col(role_keys, ("阻塞",))
        if col is None:
            col = _find_col(("节点价格", "实时价格", "节点电价", "出清价格", "出清电价", "电价", "价格", "price"), ("阻塞", "电能量"))
        if col is None:
            col = _find_col(("电价", "价格", "price"))
        if col is not None:
            mapping[forced_role] = col
    elif "rt" not in mapping and "da" not in mapping:
        col = _find_col(("节点电价", "电价", "价格", "price"), ("阻塞", "电能量")) or _find_col(("电价", "价格", "price"))
        if col is not None:
            mapping["single"] = col

    if "time" not in mapping or "date" not in mapping:
        wide_times: list[tuple[int, int, bool]] = []
        for idx, raw_h in enumerate(headers):
            if idx not in {mapping.get("node"), mapping.get("date")} and (isinstance(raw_h, (dt_mod.time, dt_mod.datetime)) or (isinstance(raw_h, str) and ":" in raw_h)):
                t_min, is_2400 = _parse_time_minutes(raw_h)
                if t_min is not None:
                    wide_times.append((idx, t_min, is_2400))
        if len(wide_times) >= 2:
            if "date" not in mapping and "time" in mapping:
                mapping["date"] = mapping.pop("time")
            if "date" in mapping:
                mapping["wide_times"] = wide_times
    return mapping


def _read_raw_tables(input_path: Path) -> list[tuple[str, list[Any], list[tuple[Any, ...]], bool]]:
    suffix = input_path.suffix.lower()
    tables: list[tuple[str, list[Any], list[tuple[Any, ...]], bool]] = []
    if suffix in {".xlsx", ".xlsm"}:
        import openpyxl
        wb = openpyxl.load_workbook(input_path, read_only=True, data_only=True)
        try:
            for name in wb.sheetnames:
                rows_iter = wb[name].iter_rows(values_only=True)
                header = next(rows_iter, None)
                if header:
                    rows = [r for r in rows_iter if r and any(v is not None for v in r)]
                    if rows:
                        tables.append((name, list(header), rows, False))
        finally:
            wb.close()
    elif suffix == ".xls":
        import xlrd
        book = xlrd.open_workbook(str(input_path))
        for sheet in book.sheets():
            if sheet.nrows >= 2:
                tables.append((sheet.name, sheet.row_values(0), [tuple(sheet.row_values(r)) for r in range(1, sheet.nrows)], False))
    elif suffix == ".csv":
        raw_bytes = input_path.read_bytes()
        text = None
        for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
            try:
                text = raw_bytes.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        text = text if text is not None else raw_bytes.decode("utf-8", errors="replace")
        reader = list(csv.reader(text.splitlines()))
        if len(reader) >= 2:
            tables.append((input_path.stem, reader[0], [tuple(r) for r in reader[1:] if any(r)], True))
    else:
        raise ValueError(f"不支持的输入文件格式：{input_path.suffix}")
    return tables


def _is_generic_sheet_name(name: str) -> bool:
    return bool(re.match(r"^(?:sheet\d*|数据|data|实时.*|日前.*|节点电价.*|电价.*|价格.*|prices?|\d{4}[-/]\d{1,2}[-/]\d{1,2})$", name.strip(), re.I))


def _header_unit_hint(header: list[Any], cols: dict[str, Any]) -> str | None:
    indices = [cols[k] for k in ("da", "rt", "single") if k in cols]
    for idx in indices:
        hs = str(header[idx] or "").lower()
        if "元/kwh" in hs or "元/千瓦时" in hs:
            return "yuan_per_kwh"
        if "元/mwh" in hs or "元/兆瓦时" in hs:
            return "yuan_per_mwh"
    return None


def _extract_source_records(
    input_path: Path, forced_role: str | None = None
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, set[dt_mod.date]], dict[str, bool], dict[str, str | None]]:
    tables = _read_raw_tables(input_path)
    if not tables:
        raise ValueError(f"输入文件未解析出任何有效电价表：{input_path.name}")

    records_by_node: dict[str, list[dict[str, Any]]] = defaultdict(list)
    seen_dates_by_node: dict[str, set[dt_mod.date]] = defaultdict(set)
    explicit_flags: dict[str, bool] = {}
    unit_hints: dict[str, str | None] = {}

    for sheet_name, header, rows, is_csv in tables:
        cols = _detect_columns(header, forced_role=forced_role)
        has_wide = "wide_times" in cols
        if not has_wide and "time" not in cols:
            continue
        sheet_hint = _header_unit_hint(header, cols)
        has_node_col = "node" in cols
        use_sheet = (not is_csv) and (not _is_generic_sheet_name(sheet_name))
        default_node = sheet_name if use_sheet else _extract_node_from_filename(input_path)

        for row in rows:
            node_raw = row[cols["node"]] if (has_node_col and cols["node"] < len(row)) else None
            node_name = str(node_raw).strip() if node_raw else default_node
            explicit_flags[node_name] = explicit_flags.get(node_name, False) or bool(node_raw) or use_sheet
            if sheet_hint and node_name not in unit_hints:
                unit_hints[node_name] = sheet_hint

            if has_wide:
                d_val = _parse_date(row[cols["date"]]) if cols["date"] < len(row) else None
                if d_val is None:
                    continue
                seen_dates_by_node[node_name].add(d_val)
                role = forced_role or ("da" if ("日前" in sheet_name + input_path.stem or "DA" in (sheet_name + input_path.stem).upper()) else "rt")
                for c_idx, t_min, is_2400 in cols["wide_times"]:
                    val = _parse_float(row[c_idx]) if c_idx < len(row) else None
                    if val is not None:
                        records_by_node[node_name].append({"date": d_val, "t_min": t_min, "is_2400": is_2400, "da": val if role == "da" else None, "rt": val if role == "rt" else None})
                continue

            if "date" in cols:
                d_val = _parse_date(row[cols["date"]]) if cols["date"] < len(row) else None
                t_min, is_2400 = _parse_time_minutes(row[cols["time"]]) if cols["time"] < len(row) else (None, False)
            else:
                raw_ts = row[cols["time"]] if cols["time"] < len(row) else None
                d_val = _parse_date(raw_ts)
                t_min, is_2400 = _parse_time_minutes(raw_ts)
            if d_val is None or t_min is None:
                continue
            seen_dates_by_node[node_name].add(d_val)

            da_p = _parse_float(row[cols["da"]]) if ("da" in cols and cols["da"] < len(row)) else None
            rt_p = _parse_float(row[cols["rt"]]) if ("rt" in cols and cols["rt"] < len(row)) else None
            if "single" in cols and cols["single"] < len(row):
                sp = _parse_float(row[cols["single"]])
                h_txt = str(header[cols["single"]] or "") + sheet_name + input_path.stem
                if "日前" in h_txt or "DA" in h_txt.upper():
                    da_p = sp
                else:
                    rt_p = sp
            if da_p is not None or rt_p is not None:
                records_by_node[node_name].append({"date": d_val, "t_min": t_min, "is_2400": is_2400, "da": da_p, "rt": rt_p})

    return records_by_node, seen_dates_by_node, explicit_flags, unit_hints


def _records_to_slots(raw_recs: list[dict[str, Any]]) -> tuple[dict[tuple[dt_mod.date, int], tuple[float | None, float | None]], int, bool, bool]:
    has_2400 = any(r["is_2400"] for r in raw_recs)
    has_0000 = any(r["t_min"] == 0 and not r["is_2400"] for r in raw_recs)
    has_0015 = any(r["t_min"] == 15 for r in raw_recs)
    first_date = min(r["date"] for r in raw_recs)
    first_day_times = {r["t_min"] for r in raw_recs if r["date"] == first_date and not r["is_2400"]}
    rollover_0000 = has_0000 and has_0015 and (0 not in first_day_times)
    interval_ending = has_2400 or rollover_0000
    is_hourly = {r["t_min"] % 60 for r in raw_recs} == {0} and len(raw_recs) / max(1, len({r["date"] for r in raw_recs})) <= 25

    slot_map: dict[tuple[dt_mod.date, int], tuple[float | None, float | None]] = {}
    dup_count = 0
    seen_2345_dates: set[dt_mod.date] = set()
    for r in raw_recs:
        d, t_min = r["date"], r["t_min"]
        if is_hourly:
            if interval_ending:
                hour_idx = 23 if r["is_2400"] else ((t_min // 60 - 1) if t_min > 0 else 23)
                actual_date = (d - dt_mod.timedelta(days=1)) if (t_min == 0 and not r["is_2400"] and rollover_0000) else d
            else:
                hour_idx, actual_date = t_min // 60, d
            slots_to_fill = [hour_idx * 4 + k for k in range(4)]
        else:
            if interval_ending:
                if r["is_2400"]:
                    slot_idx, actual_date = 95, d
                elif t_min == 0:
                    if rollover_0000 and d in seen_2345_dates and (d, 95) not in slot_map:
                        slot_idx, actual_date = 95, d
                    elif rollover_0000:
                        slot_idx, actual_date = 95, d - dt_mod.timedelta(days=1)
                    else:
                        slot_idx, actual_date = 0, d
                else:
                    slot_idx, actual_date = t_min // 15 - 1, d
                if t_min == 23 * 60 + 45:
                    seen_2345_dates.add(d)
            else:
                slot_idx, actual_date = t_min // 15, d
            slots_to_fill = [slot_idx]
        for s_idx in slots_to_fill:
            if 0 <= s_idx < SLOTS_PER_DAY:
                key = (actual_date, s_idx)
                dup_count += int(key in slot_map)
                slot_map[key] = (r["da"], r["rt"])
    return slot_map, dup_count, interval_ending, is_hourly


def _resolve_unit_scale(slot_vals: dict[tuple[dt_mod.date, int], tuple[float | None, float | None]], hint: str | None, unit_mode: str) -> tuple[str, float]:
    all_prices = [p for pair in slot_vals.values() for p in pair if p is not None and p != 0.0]
    median_p = float(np.median(np.abs(all_prices))) if all_prices else 0.0
    detected = (hint or ("yuan_per_kwh" if 0 < median_p <= 10.0 else "yuan_per_mwh")) if unit_mode == "auto" else unit_mode
    return detected, (1000.0 if detected == "yuan_per_kwh" else 1.0)


def _select_node(available_nodes: list[str], requested_node: str | None) -> str:
    if not available_nodes:
        raise ValueError("未能从输入文件中识别日期、时点及电价列")
    if requested_node:
        for group in ([n for n in available_nodes if n.lower() == requested_node.lower()], [n for n in available_nodes if requested_node.lower() in n.lower()]):
            if len(group) == 1:
                return group[0]
        raise SystemExit(f"节点匹配失败（--node={requested_node}），可用节点：{', '.join(available_nodes)}")
    if len(available_nodes) > 1:
        raise SystemExit(f"检测到多个节点，请通过 --node 指定其中之一：{', '.join(available_nodes)}")
    return available_nodes[0]


def load_normalized_prices(
    input_path: Path | None,
    requested_node: str | None,
    unit_mode: str,
    da_input_path: Path | None = None,
    rt_input_path: Path | None = None,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    has_single, has_dual = input_path is not None, (da_input_path is not None or rt_input_path is not None)
    if has_single == has_dual:
        raise ValueError("必须二选一指定：--input 单文件，或 --da-input / --rt-input 双文件，不可同时指定或全空")

    slot_map: dict[tuple[dt_mod.date, int], tuple[float | None, float | None]] = {}
    all_seen_dates: set[dt_mod.date] = set()
    dup_count, interval_ending, da_hourly, rt_hourly = 0, False, False, False
    detected_unit, scale_out = "yuan_per_mwh", 1.0

    if has_single and input_path is not None:
        recs_map, seen_map, _, hints = _extract_source_records(input_path, None)
        available_nodes = sorted(recs_map.keys())
        selected_node = _select_node(available_nodes, requested_node)
        raw_slots, dup_count, interval_ending, is_hourly = _records_to_slots(recs_map[selected_node])
        detected_unit, scale_out = _resolve_unit_scale(raw_slots, hints.get(selected_node), unit_mode)
        slot_map = {k: (v[0] * scale_out if v[0] is not None else None, v[1] * scale_out if v[1] is not None else None) for k, v in raw_slots.items()}
        all_seen_dates = seen_map.get(selected_node, set())
        da_hourly = rt_hourly = is_hourly
    else:
        da_recs, da_seen, da_exp, da_hints = _extract_source_records(da_input_path, "da") if da_input_path else ({}, {}, {}, {})
        rt_recs, rt_seen, rt_exp, rt_hints = _extract_source_records(rt_input_path, "rt") if rt_input_path else ({}, {}, {}, {})
        da_nodes, rt_nodes = sorted(da_recs.keys()), sorted(rt_recs.keys())
        if len(da_nodes) == 1 and len(rt_nodes) == 1 and da_nodes[0] != rt_nodes[0] and not requested_node and not da_exp.get(da_nodes[0]) and not rt_exp.get(rt_nodes[0]):
            rt_recs = {da_nodes[0]: rt_recs[rt_nodes[0]]}
            rt_seen = {da_nodes[0]: rt_seen[rt_nodes[0]]}
            rt_hints = {da_nodes[0]: rt_hints.get(rt_nodes[0])}
            rt_nodes = [da_nodes[0]]
        available_nodes = sorted(set(da_nodes) | set(rt_nodes))
        selected_node = _select_node(available_nodes, requested_node)

        side_scaled: dict[str, dict[tuple[dt_mod.date, int], float]] = {"da": {}, "rt": {}}
        for role, r_map, s_map, h_map in (("da", da_recs, da_seen, da_hints), ("rt", rt_recs, rt_seen, rt_hints)):
            if selected_node not in r_map:
                continue
            raw_s, d_cnt, ie_flag, h_flag = _records_to_slots(r_map[selected_node])
            det_u, sc = _resolve_unit_scale(raw_s, h_map.get(selected_node), unit_mode)
            if role == "da" or selected_node not in da_recs:
                detected_unit, scale_out = det_u, sc
            dup_count += d_cnt
            interval_ending = interval_ending or ie_flag
            if role == "da":
                da_hourly = h_flag
            else:
                rt_hourly = h_flag
            idx_r = 0 if role == "da" else 1
            side_scaled[role] = {k: v[idx_r] * sc for k, v in raw_s.items() if v[idx_r] is not None}
            all_seen_dates |= s_map.get(selected_node, set())
        for key in set(side_scaled["da"]) | set(side_scaled["rt"]):
            slot_map[key] = (side_scaled["da"].get(key), side_scaled["rt"].get(key))

    if not slot_map:
        raise ValueError("未能从输入文件中识别有效电价记录")
    all_dates = sorted({d for d, _ in slot_map} | all_seen_dates)
    min_date, max_date = all_dates[0], all_dates[-1]

    days_data: list[dict[str, Any]] = []
    has_da_any = any(v[0] is not None for v in slot_map.values())
    has_rt_any = any(v[1] is not None for v in slot_map.values())
    da_upsampled = bool(da_hourly and has_da_any)
    rt_upsampled = bool(rt_hourly and has_rt_any)

    cur = min_date
    while cur <= max_date:
        da_arr = [slot_map.get((cur, s), (None, None))[0] for s in range(SLOTS_PER_DAY)]
        rt_arr = [slot_map.get((cur, s), (None, None))[1] for s in range(SLOTS_PER_DAY)]
        for has_side, arr, side in ((has_da_any, da_arr, "da"), (has_rt_any, rt_arr, "rt")):
            non_null = [i for i, v in enumerate(arr) if v is not None]
            if has_side and len(non_null) == 24 and all(i % 4 == 0 for i in non_null):
                if side == "da":
                    da_upsampled = True
                else:
                    rt_upsampled = True
                for h in range(24):
                    arr[h * 4 + 1 : h * 4 + 4] = [arr[h * 4]] * 3
        is_complete = (not has_da_any or all(v is not None for v in da_arr)) and (not has_rt_any or all(v is not None for v in rt_arr))
        days_data.append({
            "date": cur.isoformat(),
            "da": np.array([v if v is not None else 0.0 for v in da_arr], dtype=float) if has_da_any else None,
            "rt": np.array([v if v is not None else 0.0 for v in rt_arr], dtype=float) if has_rt_any else None,
            "_da_opt": da_arr if has_da_any else None, "_rt_opt": rt_arr if has_rt_any else None,
            "incomplete": not is_complete,
        })
        cur += dt_mod.timedelta(days=1)

    quality = {
        "node": selected_node, "available_nodes": available_nodes,
        "date_start": min_date.isoformat(), "date_end": max_date.isoformat(),
        "calendar_days": len(days_data), "valid_complete_days": sum(1 for d in days_data if not d["incomplete"]),
        "incomplete_days": [d["date"] for d in days_data if d["incomplete"]], "duplicate_slots_removed": dup_count,
        "has_da": has_da_any, "has_rt": has_rt_any, "interval_ending_normalized": interval_ending,
        "da_upsampled_from_hourly": da_upsampled, "rt_upsampled_from_hourly": rt_upsampled,
        "detected_unit": detected_unit, "unit_scale_to_mwh": scale_out,
    }
    return quality, days_data


def _effective_prices(raw_prices: np.ndarray, params: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    chg_loss, dis_loss = float(params.get("charge_loss_rate", 0.0)), float(params.get("discharge_loss_rate", 0.0))
    return raw_prices * (1.0 + chg_loss) + float(params.get("charge_surcharge", 0.0)), raw_prices * (1.0 - dis_loss) + float(params.get("discharge_adder", 0.0))


def _net_simultaneous(p_chg: np.ndarray, p_dis: np.ndarray, eta_c: float, eta_d: float) -> tuple[np.ndarray, np.ndarray]:
    """SOC-preserving netting of simultaneous charge/discharge slots (strictly respects power/C1/cycle caps)."""
    net_rate = p_chg * eta_c - p_dis / eta_d
    pc_n = np.where(net_rate >= 0.0, np.maximum(0.0, net_rate / eta_c), 0.0)
    pd_n = np.where(net_rate < 0.0, np.maximum(0.0, -net_rate * eta_d), 0.0)
    return pc_n, pd_n


def _solve_day_lp(
    chg_prices: np.ndarray, dis_prices: np.ndarray, e_start: float, p_max: float, e_max: float,
    eta_c: float, eta_d: float, max_daily_cycles: float, c_deg: float, v_term: float, daily_reset: bool,
    force_exact_one_cycle: bool = False, fixed_e_end: float | None = None, force_milp: bool = False,
    no_negative_discharge: bool = True, p_chg_ub: np.ndarray | None = None, p_dis_ub: np.ndarray | None = None,
    lp_fallback: tuple[np.ndarray, np.ndarray] | None = None,
) -> tuple[np.ndarray, np.ndarray, str]:
    try:
        from scipy.optimize import Bounds, LinearConstraint, linprog, milp
    except ImportError:
        return _numpy_dp_fallback(
            chg_prices, dis_prices, e_start, p_max, e_max, eta_c, eta_d, max_daily_cycles, c_deg, v_term,
            daily_reset, force_exact_one_cycle=force_exact_one_cycle, fixed_e_end=fixed_e_end,
            no_negative_discharge=no_negative_discharge, p_chg_ub=p_chg_ub, p_dis_ub=p_dis_ub,
        )

    n = SLOTS_PER_DAY
    tri = np.tril(np.ones((n, n), dtype=float))
    a_soc = np.hstack([tri * (DT_HOURS * eta_c), -tri * (DT_HOURS / eta_d)])
    cyc_row = np.zeros((1, 2 * n), dtype=float)
    cyc_row[0, n:] = DT_HOURS / eta_d
    a_ub = np.vstack([a_soc, -a_soc, cyc_row])
    b_ub = np.concatenate([np.full(n, e_max - e_start), np.full(n, e_start), np.array([max_daily_cycles * e_max])])

    a_eq_rows: list[np.ndarray] = []
    b_eq_vals: list[float] = []
    if fixed_e_end is not None:
        a_eq_rows.append(a_soc[n - 1 : n, :]); b_eq_vals.append(fixed_e_end - e_start)
    elif daily_reset or force_exact_one_cycle:
        a_eq_rows.append(a_soc[n - 1 : n, :]); b_eq_vals.append(-e_start)
    if force_exact_one_cycle:
        a_eq_rows.append(cyc_row); b_eq_vals.append(e_max)
    a_eq = np.vstack(a_eq_rows) if a_eq_rows else None
    b_eq = np.array(b_eq_vals, dtype=float) if b_eq_vals else None

    c_vec = np.concatenate([(chg_prices - v_term * eta_c) * DT_HOURS, (-dis_prices + c_deg + v_term / eta_d) * DT_HOURS])
    if force_exact_one_cycle:
        chg_ub_vec, dis_ub_vec = np.full(n, p_max, dtype=float), np.full(n, p_max, dtype=float)
    else:
        chg_ub_vec = np.minimum(p_max, np.asarray(p_chg_ub, dtype=float)) if p_chg_ub is not None else np.full(n, p_max, dtype=float)
        dis_ub_vec = np.minimum(p_max, np.asarray(p_dis_ub, dtype=float)) if p_dis_ub is not None else (
            np.where(dis_prices <= 0.0, 0.0, p_max) if no_negative_discharge else np.full(n, p_max, dtype=float)
        )
    lp_bounds = np.column_stack([np.zeros(2 * n, dtype=float), np.concatenate([chg_ub_vec, dis_ub_vec])])

    p_chg, p_dis = np.zeros(n), np.zeros(n)
    need_milp = force_milp
    if not force_milp:
        res = linprog(c_vec, A_ub=a_ub, b_ub=b_ub, A_eq=a_eq, b_eq=b_eq, bounds=lp_bounds, method="highs")
        if not res.success:
            return np.zeros(n), np.zeros(n), "highs_lp_infeasible"
        p_chg, p_dis = np.maximum(0.0, res.x[:n]), np.maximum(0.0, res.x[n:])
        need_milp = bool(np.any((p_chg > 1e-6) & (p_dis > 1e-6)))

    if need_milp:
        eye, z_n = np.eye(n, dtype=float), np.zeros((n, n), dtype=float)
        constraints = [
            LinearConstraint(np.hstack([a_soc, z_n]), -e_start, e_max - e_start),
            LinearConstraint(np.hstack([cyc_row, np.zeros((1, n))]), -np.inf, max_daily_cycles * e_max),
            LinearConstraint(np.hstack([eye, z_n, -np.diag(chg_ub_vec)]), -np.inf, 0.0),
            LinearConstraint(np.hstack([z_n, eye, np.diag(dis_ub_vec)]), -np.inf, dis_ub_vec),
        ]
        if fixed_e_end is not None:
            constraints.append(LinearConstraint(np.hstack([a_soc[n - 1 : n, :], np.zeros((1, n))]), fixed_e_end - e_start, fixed_e_end - e_start))
        elif daily_reset or force_exact_one_cycle:
            constraints.append(LinearConstraint(np.hstack([a_soc[n - 1 : n, :], np.zeros((1, n))]), -e_start, -e_start))
        if force_exact_one_cycle:
            constraints.append(LinearConstraint(np.hstack([cyc_row, np.zeros((1, n))]), e_max, e_max))
        ub = np.concatenate([chg_ub_vec, dis_ub_vec, np.ones(n)])
        m_res = milp(c=np.concatenate([c_vec, np.zeros(n)]), integrality=np.concatenate([np.zeros(2 * n), np.ones(n)]), bounds=Bounds(np.zeros(3 * n), ub), constraints=constraints)
        if m_res.success:
            return np.maximum(0.0, m_res.x[:n]), np.maximum(0.0, m_res.x[n : 2 * n]), "highs_milp"
        if lp_fallback is not None:
            src_c, src_d = lp_fallback
        elif force_milp:
            fb = linprog(c_vec, A_ub=a_ub, b_ub=b_ub, A_eq=a_eq, b_eq=b_eq, bounds=lp_bounds, method="highs")
            if not fb.success:
                return np.zeros(n), np.zeros(n), "highs_milp_infeasible"
            src_c, src_d = np.maximum(0.0, fb.x[:n]), np.maximum(0.0, fb.x[n:])
        else:
            src_c, src_d = p_chg, p_dis
        nc, nd = _net_simultaneous(src_c, src_d, eta_c, eta_d)
        return nc, nd, "highs_milp_netted_fallback"
    return p_chg, p_dis, "highs_lp"


def _numpy_dp_fallback(
    chg_prices: np.ndarray, dis_prices: np.ndarray, e_start: float, p_max: float, e_max: float,
    eta_c: float, eta_d: float, max_daily_cycles: float, c_deg: float, v_term: float, daily_reset: bool,
    force_exact_one_cycle: bool = False, fixed_e_end: float | None = None, no_negative_discharge: bool = True,
    p_chg_ub: np.ndarray | None = None, p_dis_ub: np.ndarray | None = None,
) -> tuple[np.ndarray, np.ndarray, str]:
    zeros = np.zeros(SLOTS_PER_DAY, dtype=float)
    if e_max <= 1e-9 or p_max <= 1e-9:
        return zeros, zeros, ("numpy_dp_infeasible" if force_exact_one_cycle else "numpy_dp_fallback")

    eff_cycles = 1.0 if force_exact_one_cycle else max(0.0, float(max_daily_cycles))
    eff_cap_cycles = 1.0 if force_exact_one_cycle else min(eff_cycles, (SLOTS_PER_DAY * p_max * DT_HOURS / eta_d) / e_max)
    n_soc = 40
    slot_min_e = p_max * DT_HOURS * min(eta_c, 1.0 / eta_d)
    if slot_min_e < e_max / n_soc:
        n_soc = min(100, int(math.ceil(e_max / max(slot_min_e, 1e-9))))
    cap_steps = n_soc if force_exact_one_cycle else int(math.floor(eff_cap_cycles * n_soc + 1e-9))
    if not force_exact_one_cycle and (n_soc + 1) * (cap_steps + 1) > 10000:
        n_soc = 20
        cap_steps = int(math.floor(eff_cap_cycles * n_soc + 1e-9))
    if (n_soc + 1) * (cap_steps + 1) > 10000:
        return zeros, zeros, "numpy_dp_cycle_cap_unenforced"

    step_e = e_max / float(n_soc)
    max_chg_k = min(n_soc, int(math.floor(p_max * DT_HOURS * eta_c / step_e + 1e-9)))
    max_dis_k = min(n_soc, int(math.floor(p_max * DT_HOURS / eta_d / step_e + 1e-9)))
    if force_exact_one_cycle and (max_chg_k == 0 or max_dis_k == 0):
        return zeros, zeros, "numpy_dp_infeasible"

    if force_exact_one_cycle:
        chg_ub_vec, dis_ub_vec = np.full(SLOTS_PER_DAY, p_max, dtype=float), np.full(SLOTS_PER_DAY, p_max, dtype=float)
    else:
        chg_ub_vec = np.minimum(p_max, np.asarray(p_chg_ub, dtype=float)) if p_chg_ub is not None else np.full(SLOTS_PER_DAY, p_max, dtype=float)
        dis_ub_vec = np.minimum(p_max, np.asarray(p_dis_ub, dtype=float)) if p_dis_ub is not None else (
            np.where(dis_prices <= 0.0, 0.0, p_max) if no_negative_discharge else np.full(SLOTS_PER_DAY, p_max, dtype=float)
        )

    n_s, n_c = n_soc + 1, cap_steps + 1
    dp = np.full((n_s, n_c), -1e18, dtype=float)
    actions = np.zeros((SLOTS_PER_DAY, n_s, n_c), dtype=np.int16)
    dp[int(round(max(0.0, min(e_max, e_start)) / step_e)), 0] = 0.0
    max_k_dis = min(max_dis_k, cap_steps)

    for t in range(SLOTS_PER_DAY):
        pc_step, pd_step = float(chg_prices[t]) * step_e / eta_c, (float(dis_prices[t]) - c_deg) * step_e * eta_d
        dp_next, act_t = dp.copy(), np.zeros((n_s, n_c), dtype=np.int16)
        c_lim_k = min(max_chg_k, int(math.floor(float(chg_ub_vec[t]) * DT_HOURS * eta_c / step_e + 1e-9)))
        for d in range(1, c_lim_k + 1):
            src, cand = dp[: n_s - d, :], dp[: n_s - d, :] - d * pc_step
            better = (src > -1e17) & (cand > dp_next[d:, :])
            if np.any(better):
                dp_next[d:, :] = np.where(better, cand, dp_next[d:, :])
                act_t[d:, :] = np.where(better, d, act_t[d:, :])
        d_lim_k = min(max_k_dis, int(math.floor(float(dis_ub_vec[t]) * DT_HOURS / eta_d / step_e + 1e-9)))
        for k in range(1, d_lim_k + 1):
            src, cand = dp[k:, : n_c - k], dp[k:, : n_c - k] + k * pd_step
            better = (src > -1e17) & (cand > dp_next[: n_s - k, k:])
            if np.any(better):
                dp_next[: n_s - k, k:] = np.where(better, cand, dp_next[: n_s - k, k:])
                act_t[: n_s - k, k:] = np.where(better, -k, act_t[: n_s - k, k:])
        dp, actions[t] = dp_next, act_t

    if force_exact_one_cycle:
        if dp[0, n_soc] <= -1e17:
            return zeros, zeros, "numpy_dp_infeasible"
        cur_s, cur_c = 0, n_soc
    elif fixed_e_end is not None or daily_reset:
        end_s = int(round(max(0.0, min(e_max, fixed_e_end)) / step_e)) if fixed_e_end is not None else 0
        if float(np.max(dp[end_s, :])) <= -1e17:
            return zeros, zeros, "numpy_dp_infeasible"
        cur_s, cur_c = end_s, int(np.argmax(dp[end_s, :]))
    else:
        scores = dp + (v_term * (np.arange(n_s, dtype=float) * step_e))[:, None]
        flat_idx = int(np.argmax(scores))
        if float(scores.flat[flat_idx]) <= -1e17:
            return zeros, zeros, "numpy_dp_infeasible"
        cur_s, cur_c = divmod(flat_idx, n_c)

    p_chg, p_dis = np.zeros(SLOTS_PER_DAY, dtype=float), np.zeros(SLOTS_PER_DAY, dtype=float)
    for t in range(SLOTS_PER_DAY - 1, -1, -1):
        d = int(actions[t, cur_s, cur_c])
        if d > 0:
            p_chg[t] = (d * step_e) / (DT_HOURS * eta_c); cur_s -= d
        elif d < 0:
            k = -d
            p_dis[t] = (k * step_e * eta_d) / DT_HOURS; cur_s += k; cur_c -= k
    return p_chg, p_dis, "numpy_dp_fallback"


def _slots_to_windows(powers: np.ndarray) -> str:
    active = [i for i, v in enumerate(powers) if v > 1e-4]
    if not active:
        return ""
    ranges: list[tuple[int, int]] = []
    start = prev = active[0]
    for idx in active[1:]:
        if idx == prev + 1:
            prev = idx
        else:
            ranges.append((start, prev)); start = prev = idx
    ranges.append((start, prev))
    fmt = lambda s: f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}"
    return "; ".join(f"{fmt(a)}-{fmt(b + 1)}" for a, b in ranges)


def _count_chatter_reversals(p_chg: np.ndarray, p_dis: np.ndarray, tol: float = 1e-6) -> int:
    """Count rapid back-and-forth chatter oscillations (e.g. chg -> brief dis <= 30m -> chg), ignoring normal valley-peak transitions."""
    states = [1 if (p_chg[t] > tol and p_dis[t] <= tol) else (-1 if (p_dis[t] > tol and p_chg[t] <= tol) else 0) for t in range(len(p_chg))]
    runs: list[tuple[int, int, int]] = []
    i, n = 0, len(states)
    while i < n:
        if states[i] == 0:
            i += 1
            continue
        sgn, j = states[i], i
        while j + 1 < n and states[j + 1] == sgn:
            j += 1
        runs.append((sgn, i, j))
        i = j + 1
    chatter = 0
    for k in range(1, len(runs) - 1):
        prev_s, _, prev_end = runs[k - 1]
        cur_s, cur_start, cur_end = runs[k]
        next_s, next_start, _ = runs[k + 1]
        if prev_s == next_s and cur_s == -prev_s and (cur_end - cur_start + 1) <= 2 and (cur_start - prev_end - 1) <= 1 and (next_start - cur_end - 1) <= 1:
            chatter += 1
    return chatter


def _parse_c1_months(spec: str) -> set[int]:
    s = (spec or "").strip().lower()
    if s == "all":
        return set(range(1, 13))
    parts = [p.strip() for p in s.split(",") if p.strip()]
    if not parts:
        raise ValueError(f"--c1-months 格式无效：{spec!r}（应为 1-12 逗号分隔或 all）")
    out: set[int] = set()
    for p in parts:
        if not p.isdigit() or not (1 <= int(p) <= 12):
            raise ValueError(f"--c1-months 包含非法月份：{p!r}（范围 1-12）")
        out.add(int(p))
    return out


def _parse_c1_hours(spec: str) -> tuple[int, int]:
    m = re.match(r"^\s*(\d{1,2})\s*-\s*(\d{1,2})\s*$", spec or "")
    if not m:
        raise ValueError(f"--c1-hours 格式无效：{spec!r}（应为 H1-H2，如 10-22）")
    h1, h2 = int(m.group(1)), int(m.group(2))
    if not (0 <= h1 < h2 <= 24):
        raise ValueError(f"--c1-hours 区间越界：{spec!r}（需满足 0 <= H1 < H2 <= 24）")
    return h1, h2


def _build_day_power_bounds(
    day_date: str, p_max: float, dis_prices: np.ndarray, no_negative_discharge: bool,
    c1_limits: dict[str, Any] | None, enforce_months: set[int], slot_range: tuple[int, int],
) -> tuple[np.ndarray, np.ndarray]:
    chg_ub = np.full(SLOTS_PER_DAY, p_max, dtype=float)
    dis_ub = np.where(dis_prices <= 0.0, 0.0, p_max) if no_negative_discharge else np.full(SLOTS_PER_DAY, p_max, dtype=float)
    if c1_limits and c1_limits.get("enforced_in_lp") and int(day_date[5:7]) in enforce_months:
        s0, s1 = slot_range
        if c1_limits.get("charge_binding") and c1_limits.get("charge_limit_mw") is not None:
            chg_ub[s0:s1] = np.minimum(chg_ub[s0:s1], float(c1_limits["charge_limit_mw"]))
        if c1_limits.get("discharge_binding") and c1_limits.get("discharge_limit_mw") is not None:
            dis_ub[s0:s1] = np.minimum(dis_ub[s0:s1], float(c1_limits["discharge_limit_mw"]))
    return chg_ub, dis_ub


def _evaluate_day_metrics(
    date_str: str, node: str, e_start: float, p_chg: np.ndarray, p_dis: np.ndarray,
    chg_prices: np.ndarray, dis_prices: np.ndarray, p_max: float, e_max: float,
    eta_c: float, eta_d: float, c_deg: float, mode: str, raw_prices: np.ndarray, params: dict[str, Any],
    raw_chg_prices: np.ndarray | None = None, raw_dis_prices: np.ndarray | None = None,
    mc_arr: np.ndarray | None = None, md_arr: np.ndarray | None = None,
) -> tuple[dict[str, Any], float, int]:
    soc_cur, soc_arr, violations = e_start, np.zeros(SLOTS_PER_DAY, dtype=float), 0
    for t in range(SLOTS_PER_DAY):
        if p_dis[t] * DT_HOURS > soc_cur * eta_d + 1e-5:
            violations += 1
        soc_cur = soc_cur + p_chg[t] * DT_HOURS * eta_c - p_dis[t] * DT_HOURS / eta_d
        if soc_cur < -1e-5 or soc_cur > e_max + 1e-5:
            violations += 1
        soc_arr[t] = max(0.0, min(e_max, soc_cur))
    soc_end = max(0.0, min(e_max, soc_cur))

    r_chg = raw_chg_prices if raw_chg_prices is not None else raw_prices
    r_dis = raw_dis_prices if raw_dis_prices is not None else raw_prices
    chg_mwh, dis_mwh = float(np.sum(p_chg) * DT_HOURS), float(np.sum(p_dis) * DT_HOURS)
    chg_cost_raw = float(np.sum(r_chg * p_chg) * DT_HOURS)
    chg_cost_eff = float(np.sum(chg_prices * p_chg) * DT_HOURS)
    dis_rev_raw = float(np.sum(r_dis * p_dis) * DT_HOURS)
    gross_dis_rev = float(np.sum(dis_prices * p_dis) * DT_HOURS)
    realized_rev = float(np.sum((dis_prices * p_dis - chg_prices * p_chg - c_deg * p_dis) * DT_HOURS))
    rev_cnt = _count_chatter_reversals(p_chg, p_dis)

    row: dict[str, Any] = {
        "date": date_str, "node": node, "soc_start_mwh": round(e_start, 4), "soc_end_mwh": round(soc_end, 4),
        "charge_mwh": round(chg_mwh, 4), "discharge_mwh": round(dis_mwh, 4),
        "charge_windows": _slots_to_windows(p_chg), "discharge_windows": _slots_to_windows(p_dis),
        "realized_revenue_yuan": round(realized_rev, 2), "gross_discharge_revenue_yuan": round(gross_dis_rev, 2),
        "chg_cost_raw_yuan": round(chg_cost_raw, 2), "chg_cost_eff_yuan": round(chg_cost_eff, 2),
        "dis_rev_raw_yuan": round(dis_rev_raw, 2), "dis_rev_eff_yuan": round(gross_dis_rev, 2),
        "inverted_day": (chg_mwh < 1e-6) and (dis_mwh < 1e-6), "incomplete_day": False, "solver_mode": mode,
        "chatter_reversals": rev_cnt, "_raw_prices": raw_prices, "_chg_prices": chg_prices,
        "_dis_prices": dis_prices, "_p_chg": p_chg, "_p_dis": p_dis, "_soc": soc_arr,
    }
    if mc_arr is not None and md_arr is not None:
        row["_mc"] = np.where(p_chg > 1e-6, mc_arr, 0).astype(np.int8)
        row["_md"] = np.where(p_dis > 1e-6, md_arr, 0).astype(np.int8)
    return row, soc_end, violations


def run_series_dispatch(
    days_data: list[dict[str, Any]], price_key: str, node: str, params: dict[str, Any], no_negative_discharge: bool = True,
    c1_limits: dict[str, Any] | None = None, enforce_months: set[int] | None = None, slot_range: tuple[int, int] = (0, SLOTS_PER_DAY),
) -> dict[str, Any]:
    t0 = time.perf_counter()
    p_max, e_max = params["power_mw"], params["energy_mwh"] * params["dod"]
    eta_c, eta_d, c_deg, max_cycles = params["eta_c"], params["eta_d"], params["degradation_cost"], params["max_daily_cycles"]
    daily_reset = params["horizon"] == "daily_reset"
    use_morning_term = (params["horizon"] == "continuous_rolling") and (params["terminal_value"] == "persistent_morning")
    eff_no_neg = False if (not no_negative_discharge or params.get("no_negative_discharge") is False) else True
    enf_months = enforce_months or set()

    e_soc = total_rev = total_gross_dis = 0.0
    milp_days = milp_fail_days = cycle_cap_violations = soc_violations = chatter_total = 0
    dp_fallback_used = cycle_cap_unenforced = False
    schedule: list[dict[str, Any]] = []
    inverted_dates: set[str] = set()
    num_days = len(days_data)

    for idx, day in enumerate(days_data):
        raw_prices = day[price_key]
        chg_prices, dis_prices = _effective_prices(raw_prices, params)
        if day["incomplete"]:
            schedule.append(_incomplete_row(day["date"], node, e_soc, raw_prices, chg_prices, dis_prices))
            continue
        v_term = eta_d * float(np.min(dis_prices[24:36])) if (use_morning_term and idx < num_days - 1) else 0.0
        chg_ub, dis_ub = _build_day_power_bounds(day["date"], p_max, dis_prices, eff_no_neg, c1_limits, enf_months, slot_range)
        p_chg, p_dis, mode = _solve_day_lp(
            chg_prices, dis_prices, e_soc, p_max, e_max, eta_c, eta_d, max_cycles, c_deg, v_term, daily_reset,
            no_negative_discharge=eff_no_neg, p_chg_ub=chg_ub, p_dis_ub=dis_ub,
        )
        if mode == "highs_milp":
            milp_days += 1
        elif mode == "highs_milp_netted_fallback":
            milp_fail_days += 1
        elif mode.startswith("numpy_dp"):
            dp_fallback_used = True
            cycle_cap_unenforced = cycle_cap_unenforced or (mode == "numpy_dp_cycle_cap_unenforced")
        if float(np.sum(p_dis) * DT_HOURS / eta_d) > max_cycles * e_max + 1e-4:
            cycle_cap_violations += 1; cycle_cap_unenforced = True

        row, soc_end, viol = _evaluate_day_metrics(
            day["date"], node, e_soc, p_chg, p_dis, chg_prices, dis_prices, p_max, e_max, eta_c, eta_d, c_deg, mode, raw_prices, params
        )
        soc_violations += viol; chatter_total += row["chatter_reversals"]
        if row["inverted_day"]:
            inverted_dates.add(day["date"])
        total_rev += row["realized_revenue_yuan"]; total_gross_dis += row["gross_discharge_revenue_yuan"]
        schedule.append(row); e_soc = soc_end

    return {
        "total_revenue_yuan": total_rev, "total_gross_discharge_yuan": total_gross_dis,
        "residual_energy_mwh": round(e_soc, 4), "milp_days_count": milp_days, "milp_fail_days": milp_fail_days,
        "soc_violations": soc_violations, "cycle_cap_violations": cycle_cap_violations,
        "chatter_reversals_count": chatter_total, "inverted_days_count": len(inverted_dates),
        "solver": "numpy_dp_fallback" if dp_fallback_used else "scipy_highs",
        "cycle_cap_unenforced": cycle_cap_unenforced, "solve_seconds": round(time.perf_counter() - t0, 4), "schedule": schedule,
    }


def _sparse_soc_blocks(n_slots: int, eta_c: float, eta_d: float) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    t = np.arange(n_slots, dtype=np.int32)
    r = np.concatenate([t, t, t, t[1:]])
    c = np.concatenate([t, n_slots + t, 2 * n_slots + t, 2 * n_slots + t[:-1]])
    d = np.concatenate([np.full(n_slots, -DT_HOURS * eta_c), np.full(n_slots, DT_HOURS / eta_d), np.ones(n_slots), np.full(n_slots - 1, -1.0)])
    return r, c, d


def _disjunctive_cut_blocks(chg_ub: np.ndarray, dis_ub: np.ndarray, row_start: int, n_slots: int) -> tuple[list[np.ndarray], list[np.ndarray], list[np.ndarray], int]:
    active = np.where((chg_ub > 1e-9) & (dis_ub > 1e-9))[0].astype(np.int32)
    if active.size == 0:
        return [], [], [], 0
    rows = np.arange(row_start, row_start + active.size, dtype=np.int32)
    return [rows, rows], [active, n_slots + active], [1.0 / chg_ub[active], 1.0 / dis_ub[active]], int(active.size)


def _dual_day_prices(day: dict[str, Any], params: dict[str, Any]) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    da_raw, rt_raw = day["da"], day["rt"]
    c_da, d_da = _effective_prices(da_raw, params)
    c_rt, d_rt = _effective_prices(rt_raw, params)
    uc, ud = c_da <= c_rt, d_da >= d_rt
    return np.where(uc, c_da, c_rt), np.where(ud, d_da, d_rt), np.where(uc, da_raw, rt_raw), np.where(ud, da_raw, rt_raw), np.where(uc, 1, 2).astype(np.int8), np.where(ud, 1, 2).astype(np.int8)


def _reeval_schedule_on_dual(src_run: dict[str, Any], days_data: list[dict[str, Any]], node: str, params: dict[str, Any]) -> dict[str, Any]:
    p_max, e_max, eta_c, eta_d, c_deg = params["power_mw"], params["energy_mwh"] * params["dod"], params["eta_c"], params["eta_d"], params["degradation_cost"]
    e_soc = total_rev = total_gross_dis = 0.0
    soc_viol = chatter = inv_cnt = da_c = rt_c = da_d = rt_d = 0
    schedule: list[dict[str, Any]] = []
    for idx, day in enumerate(days_data):
        c_d, d_d, r_c, r_d, mc, md = _dual_day_prices(day, params)
        sr = src_run["schedule"][idx]
        if day["incomplete"]:
            schedule.append(_incomplete_row(day["date"], node, e_soc, r_c, c_d, d_d)); continue
        row, e_soc, viol = _evaluate_day_metrics(day["date"], node, e_soc, sr["_p_chg"], sr["_p_dis"], c_d, d_d, p_max, e_max, eta_c, eta_d, c_deg, f"dual_reeval_{sr['solver_mode']}", r_c, params, raw_chg_prices=r_c, raw_dis_prices=r_d, mc_arr=mc, md_arr=md)
        soc_viol += viol; chatter += row["chatter_reversals"]; inv_cnt += int(row["inverted_day"])
        da_c += int(np.sum(row["_mc"] == 1)); rt_c += int(np.sum(row["_mc"] == 2)); da_d += int(np.sum(row["_md"] == 1)); rt_d += int(np.sum(row["_md"] == 2))
        total_rev += row["realized_revenue_yuan"]; total_gross_dis += row["gross_discharge_revenue_yuan"]; schedule.append(row)
    return {
        "total_revenue_yuan": total_rev, "total_gross_discharge_yuan": total_gross_dis, "residual_energy_mwh": round(e_soc, 4),
        "milp_days_count": 0, "milp_fail_days": 0, "soc_violations": soc_viol, "cycle_cap_violations": 0,
        "chatter_reversals_count": chatter, "inverted_days_count": inv_cnt, "solver": "scipy_highs_dual_reeval",
        "cycle_cap_unenforced": False, "solve_seconds": 0.0, "schedule": schedule,
        "da_chg_slots": da_c, "rt_chg_slots": rt_c, "da_dis_slots": da_d, "rt_dis_slots": rt_d,
    }


def _run_full_horizon_lp(
    days_data: list[dict[str, Any]], mode: str, node: str, params: dict[str, Any], no_negative_discharge: bool = True,
    c1_limits: dict[str, Any] | None = None, enforce_months: set[int] | None = None, slot_range: tuple[int, int] = (0, SLOTS_PER_DAY),
) -> dict[str, Any] | None:
    """Shared full-horizon sparse HiGHS LP for RT upper bound and DA+RT dual-market envelope."""
    eff_no_neg = False if (not no_negative_discharge or params.get("no_negative_discharge") is False) else True
    enf_months = enforce_months or set()
    try:
        from scipy import sparse
        from scipy.optimize import linprog
    except ImportError:
        return None if mode == "dual" else run_series_dispatch(days_data, "rt", node, params, no_negative_discharge=eff_no_neg, c1_limits=c1_limits, enforce_months=enf_months, slot_range=slot_range)

    t0 = time.perf_counter()
    p_max, e_max = params["power_mw"], params["energy_mwh"] * params["dod"]
    eta_c, eta_d, c_deg, max_cycles = params["eta_c"], params["eta_d"], params["degradation_cost"], params["max_daily_cycles"]
    daily_reset = params["horizon"] == "daily_reset"
    comp = [i for i, d in enumerate(days_data) if not d["incomplete"]]
    n_comp = len(comp)
    if n_comp == 0:
        return None if mode == "dual" else run_series_dispatch(days_data, "rt", node, params, no_negative_discharge=eff_no_neg, c1_limits=c1_limits, enforce_months=enf_months, slot_range=slot_range)

    n_slots = n_comp * SLOTS_PER_DAY
    day_info = [_dual_day_prices(days_data[i], params) if mode == "dual" else _effective_prices(days_data[i]["rt"], params) for i in comp]
    chg_all, dis_all = np.concatenate([x[0] for x in day_info]), np.concatenate([x[1] for x in day_info])
    c_vec = np.concatenate([chg_all * DT_HOURS, (-dis_all + c_deg) * DT_HOURS, np.zeros(n_slots, dtype=float)])
    eq_r, eq_c, eq_d = _sparse_soc_blocks(n_slots, eta_c, eta_d)
    a_eq, b_eq = sparse.csc_matrix((eq_d, (eq_r, eq_c)), shape=(n_slots, 3 * n_slots)), np.zeros(n_slots, dtype=float)

    ub_pairs = [_build_day_power_bounds(days_data[i]["date"], p_max, day_info[pos][1], eff_no_neg, c1_limits, enf_months, slot_range) for pos, i in enumerate(comp)]
    chg_ub_all, dis_ub_all = np.concatenate([u[0] for u in ub_pairs]), np.concatenate([u[1] for u in ub_pairs])
    t_idx = np.arange(n_slots, dtype=np.int32)
    ub_r, ub_c, ub_d = [np.repeat(np.arange(n_comp, dtype=np.int32), SLOTS_PER_DAY)], [n_slots + t_idx], [np.full(n_slots, DT_HOURS / eta_d)]
    n_cuts = 0
    if mode == "dual":
        cr, cc, cd, n_cuts = _disjunctive_cut_blocks(chg_ub_all, dis_ub_all, n_comp, n_slots)
        ub_r.extend(cr); ub_c.extend(cc); ub_d.extend(cd)
    a_ub = sparse.csc_matrix((np.concatenate(ub_d), (np.concatenate(ub_r), np.concatenate(ub_c))), shape=(n_comp + n_cuts, 3 * n_slots))
    b_ub = np.concatenate([np.full(n_comp, max_cycles * e_max, dtype=float), np.ones(n_cuts, dtype=float)])

    e_ub = np.full(n_slots, e_max, dtype=float)
    if daily_reset:
        e_ub[np.arange(n_comp, dtype=np.int32) * SLOTS_PER_DAY + (SLOTS_PER_DAY - 1)] = 0.0
    res = linprog(c_vec, A_ub=a_ub, b_ub=b_ub, A_eq=a_eq, b_eq=b_eq, bounds=np.column_stack([np.zeros(3 * n_slots), np.concatenate([chg_ub_all, dis_ub_all, e_ub])]), method="highs")
    if not res.success:
        return None if mode == "dual" else run_series_dispatch(days_data, "rt", node, params, no_negative_discharge=eff_no_neg, c1_limits=c1_limits, enforce_months=enf_months, slot_range=slot_range)

    lp_relax_yuan = float(-res.fun)
    p_chg_all, p_dis_all, e_all = np.maximum(0.0, res.x[:n_slots]), np.maximum(0.0, res.x[n_slots : 2 * n_slots]), np.clip(res.x[2 * n_slots :], 0.0, e_max)
    comp_map = {orig_idx: pos for pos, orig_idx in enumerate(comp)}
    e_soc = total_rev = total_gross_dis = 0.0
    milp_days = milp_fail_days = soc_viol = chatter = da_c = rt_c = da_d = rt_d = inv_cnt = 0
    schedule: list[dict[str, Any]] = []

    for orig_idx, day in enumerate(days_data):
        if mode == "dual":
            chg_p, dis_p, r_c, r_d, mc, md = _dual_day_prices(day, params); raw_p = r_c
        else:
            raw_p = day["rt"]; chg_p, dis_p = _effective_prices(raw_p, params); r_c = r_d = raw_p; mc = md = None
        if day["incomplete"]:
            schedule.append(_incomplete_row(day["date"], node, e_soc, raw_p, chg_p, dis_p)); continue
        k = comp_map[orig_idx]
        sl = slice(k * SLOTS_PER_DAY, (k + 1) * SLOTS_PER_DAY)
        pc, pd, smode = p_chg_all[sl].copy(), p_dis_all[sl].copy(), "highs_sparse_lp"
        if np.any((pc > 1e-6) & (pd > 1e-6)):
            pc, pd, smode = _solve_day_lp(chg_p, dis_p, e_soc, p_max, e_max, eta_c, eta_d, max_cycles, c_deg, 0.0, daily_reset, fixed_e_end=0.0 if daily_reset else float(e_all[(k + 1) * SLOTS_PER_DAY - 1]), force_milp=True, no_negative_discharge=eff_no_neg, p_chg_ub=chg_ub_all[sl], p_dis_ub=dis_ub_all[sl], lp_fallback=(pc, pd))
            milp_days += int(smode == "highs_milp"); milp_fail_days += int(smode == "highs_milp_netted_fallback")
        row, e_soc, viol = _evaluate_day_metrics(day["date"], node, e_soc, pc, pd, chg_p, dis_p, p_max, e_max, eta_c, eta_d, c_deg, smode, raw_p, params, raw_chg_prices=r_c, raw_dis_prices=r_d, mc_arr=mc, md_arr=md)
        soc_viol += viol; chatter += row["chatter_reversals"]; inv_cnt += int(row["inverted_day"])
        if mode == "dual":
            da_c += int(np.sum(row["_mc"] == 1)); rt_c += int(np.sum(row["_mc"] == 2)); da_d += int(np.sum(row["_md"] == 1)); rt_d += int(np.sum(row["_md"] == 2))
        total_rev += row["realized_revenue_yuan"]; total_gross_dis += row["gross_discharge_revenue_yuan"]; schedule.append(row)

    out: dict[str, Any] = {
        "total_revenue_yuan": total_rev, "total_gross_discharge_yuan": total_gross_dis, "residual_energy_mwh": round(e_soc, 4),
        "milp_days_count": milp_days, "milp_fail_days": milp_fail_days, "soc_violations": soc_viol, "cycle_cap_violations": 0,
        "chatter_reversals_count": chatter, "inverted_days_count": inv_cnt, "solver": "scipy_highs_sparse",
        "cycle_cap_unenforced": False, "solve_seconds": round(time.perf_counter() - t0, 4), "schedule": schedule, "lp_relaxation_yuan": lp_relax_yuan,
    }
    if mode == "dual":
        out.update({"da_chg_slots": da_c, "rt_chg_slots": rt_c, "da_dis_slots": da_d, "rt_dis_slots": rt_d})
    return out


def run_full_horizon_rt(
    days_data: list[dict[str, Any]], node: str, params: dict[str, Any], no_negative_discharge: bool = True,
    c1_limits: dict[str, Any] | None = None, enforce_months: set[int] | None = None, slot_range: tuple[int, int] = (0, SLOTS_PER_DAY),
) -> dict[str, Any]:
    res = _run_full_horizon_lp(days_data, "rt", node, params, no_negative_discharge=no_negative_discharge, c1_limits=c1_limits, enforce_months=enforce_months, slot_range=slot_range)
    assert res is not None
    return res


def run_full_horizon_dual(
    days_data: list[dict[str, Any]], node: str, params: dict[str, Any], da_run: dict[str, Any], rt_run: dict[str, Any],
    no_negative_discharge: bool = True, c1_limits: dict[str, Any] | None = None,
    enforce_months: set[int] | None = None, slot_range: tuple[int, int] = (0, SLOTS_PER_DAY),
) -> dict[str, Any] | None:
    dual_run = _run_full_horizon_lp(days_data, "dual", node, params, no_negative_discharge=no_negative_discharge, c1_limits=c1_limits, enforce_months=enforce_months, slot_range=slot_range)
    if dual_run is None:
        return None
    lp_relax = float(dual_run["lp_relaxation_yuan"])
    winner = max([dual_run, _reeval_schedule_on_dual(da_run, days_data, node, params), _reeval_schedule_on_dual(rt_run, days_data, node, params)], key=lambda r: float(r["total_revenue_yuan"]))
    winner["lp_relaxation_yuan"] = lp_relax
    winner["gap_pct"] = round(max(0.0, (lp_relax - float(winner["total_revenue_yuan"])) / max(abs(lp_relax), 1e-6) * 100.0), 4)
    return winner


def _solve_two_stage_day_milp(
    c_rt: np.ndarray, d_rt: np.ndarray, a_c: np.ndarray, a_d: np.ndarray, e_start: float, e_end: float,
    e_max: float, eta_c: float, eta_d: float, max_cycles: float, c_deg: float,
    chg_ub: np.ndarray, dis_ub: np.ndarray, dev_cap: float, lp_pc: np.ndarray, lp_pd: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, str]:
    from scipy.optimize import Bounds, LinearConstraint, milp
    n = SLOTS_PER_DAY
    nc, nd = _net_simultaneous(lp_pc, lp_pd, eta_c, eta_d)
    eff_cap = max(dev_cap, float(np.sum(np.abs(nc - a_c) + np.abs(nd - a_d)) * DT_HOURS)) + 1e-6
    tri, eye, z_n = np.tril(np.ones((n, n))), np.eye(n), np.zeros((n, n))
    a_soc = np.hstack([tri * (DT_HOURS * eta_c), -tri * (DT_HOURS / eta_d), np.zeros((n, 5 * n))])
    c_obj = np.concatenate([c_rt * DT_HOURS, (-d_rt + c_deg) * DT_HOURS, np.zeros(5 * n)])
    cyc = np.zeros((1, 7 * n)); cyc[0, n : 2 * n] = DT_HOURS / eta_d
    dev_r = np.zeros((1, 7 * n)); dev_r[0, 2 * n : 6 * n] = DT_HOURS
    cons = [
        LinearConstraint(a_soc, -e_start, e_max - e_start),
        LinearConstraint(a_soc[n - 1 : n, :], e_end - e_start, e_end - e_start),
        LinearConstraint(cyc, -np.inf, max_cycles * e_max + 1e-6),
        LinearConstraint(dev_r, -np.inf, eff_cap),
        LinearConstraint(np.hstack([eye, z_n, -eye, eye, z_n, z_n, z_n]), a_c, a_c),
        LinearConstraint(np.hstack([z_n, eye, z_n, z_n, -eye, eye, z_n]), a_d, a_d),
        LinearConstraint(np.hstack([eye, z_n, z_n, z_n, z_n, z_n, -np.diag(chg_ub)]), -np.inf, 0.0),
        LinearConstraint(np.hstack([z_n, eye, z_n, z_n, z_n, z_n, np.diag(dis_ub)]), -np.inf, dis_ub),
    ]
    dc, dd = np.maximum(chg_ub, a_c), np.maximum(dis_ub, a_d)
    m_res = milp(c=c_obj, integrality=np.concatenate([np.zeros(6 * n), np.ones(n)]), bounds=Bounds(np.zeros(7 * n), np.concatenate([chg_ub, dis_ub, dc, dc, dd, dd, np.ones(n)])), constraints=cons)
    return (np.maximum(0.0, m_res.x[:n]), np.maximum(0.0, m_res.x[n : 2 * n]), "highs_milp") if m_res.success else (nc, nd, "highs_milp_netted_fallback")


def run_two_stage_dual_settlement(
    days_data: list[dict[str, Any]], da_run: dict[str, Any] | None, rt_run: dict[str, Any] | None,
    dual_run: dict[str, Any] | None, params: dict[str, Any], beta0: float, ann_factor: float,
    no_negative_discharge: bool = True, c1_limits: dict[str, Any] | None = None,
    enforce_months: set[int] | None = None, slot_range: tuple[int, int] = (0, SLOTS_PER_DAY),
) -> dict[str, Any]:
    if not (da_run and rt_run and dual_run) or da_run.get("cycle_cap_unenforced") or rt_run.get("cycle_cap_unenforced"):
        return {"status": "N/A", "reason": "缺少日前/实时双侧电价或双市场求解结果，未生成两阶段双结算对照。"}
    try:
        from scipy import sparse
        from scipy.optimize import linprog
    except ImportError:
        return {"status": "N/A", "reason": "缺少 scipy 求解器，无法计算两阶段全周期稀疏 LP 对照。"}

    comp = [i for i, d in enumerate(days_data) if not d["incomplete"]]
    n_comp = len(comp)
    if n_comp == 0:
        return {"status": "N/A", "reason": "无完整交易日，未生成两阶段双结算对照。"}

    p_max, e_max = params["power_mw"], params["energy_mwh"] * params["dod"]
    eta_c, eta_d, c_deg, max_cycles = params["eta_c"], params["eta_d"], params["degradation_cost"], params["max_daily_cycles"]
    chg_loss, dis_loss = float(params.get("charge_loss_rate", 0.0)), float(params.get("discharge_loss_rate", 0.0))
    daily_reset = params["horizon"] == "daily_reset"
    eff_no_neg = False if (not no_negative_discharge or params.get("no_negative_discharge") is False) else True
    enf_months = enforce_months or set()

    n_slots, n_vars = n_comp * SLOTS_PER_DAY, 7 * n_comp * SLOTS_PER_DAY
    a_c_l, a_d_l, c_rt_l, d_rt_l, cu_l, du_l = [], [], [], [], [], []
    b_max_days, k_lock = np.zeros(n_comp, dtype=float), 0.0
    for pos, idx in enumerate(comp):
        da_r, rt_r = days_data[idx]["da"], days_data[idx]["rt"]
        c_rt, d_rt = _effective_prices(rt_r, params)
        a_c, a_d = beta0 * da_run["schedule"][idx]["_p_chg"], beta0 * da_run["schedule"][idx]["_p_dis"]
        k_lock += float(np.sum((da_r - rt_r) * ((1.0 - dis_loss) * a_d - (1.0 + chg_loss) * a_c)) * DT_HOURS)
        b_max_days[pos] = float(np.sum(rt_run["schedule"][idx]["_p_chg"] + rt_run["schedule"][idx]["_p_dis"] + a_c + a_d) * DT_HOURS)
        cu, du = _build_day_power_bounds(days_data[idx]["date"], p_max, d_rt, eff_no_neg, c1_limits, enf_months, slot_range)
        if eff_no_neg:
            du = np.where(d_rt <= 0.0, a_d, du)
        a_c_l.append(a_c); a_d_l.append(a_d); c_rt_l.append(c_rt); d_rt_l.append(d_rt)
        cu_l.append(np.maximum(cu, a_c)); du_l.append(np.maximum(du, a_d))

    a_c_all, a_d_all, c_rt_all, d_rt_all = np.concatenate(a_c_l), np.concatenate(a_d_l), np.concatenate(c_rt_l), np.concatenate(d_rt_l)
    chg_ub_all, dis_ub_all = np.concatenate(cu_l), np.concatenate(du_l)
    c_vec = np.concatenate([c_rt_all * DT_HOURS, (-d_rt_all + c_deg) * DT_HOURS, np.zeros(5 * n_slots)])
    t_idx = np.arange(n_slots, dtype=np.int32)
    sr, sc, sd = _sparse_soc_blocks(n_slots, eta_c, eta_d)
    eq_r = np.concatenate([sr, n_slots + t_idx, n_slots + t_idx, n_slots + t_idx, 2 * n_slots + t_idx, 2 * n_slots + t_idx, 2 * n_slots + t_idx])
    eq_c = np.concatenate([sc, t_idx, 3 * n_slots + t_idx, 4 * n_slots + t_idx, n_slots + t_idx, 5 * n_slots + t_idx, 6 * n_slots + t_idx])
    eq_d = np.concatenate([sd, np.ones(n_slots), -np.ones(n_slots), np.ones(n_slots), np.ones(n_slots), -np.ones(n_slots), np.ones(n_slots)])
    a_eq, b_eq = sparse.csc_matrix((eq_d, (eq_r, eq_c)), shape=(3 * n_slots, n_vars)), np.concatenate([np.zeros(n_slots), a_c_all, a_d_all])

    day_of_t = np.repeat(np.arange(n_comp, dtype=np.int32), SLOTS_PER_DAY)
    ub_r = [day_of_t] + [n_comp + day_of_t] * 4
    ub_c = [n_slots + t_idx, 3 * n_slots + t_idx, 4 * n_slots + t_idx, 5 * n_slots + t_idx, 6 * n_slots + t_idx]
    ub_d = [np.full(n_slots, DT_HOURS / eta_d)] + [np.full(n_slots, DT_HOURS)] * 4
    cr, cc, cd, n_cuts = _disjunctive_cut_blocks(chg_ub_all, dis_ub_all, 2 * n_comp, n_slots)
    ub_r.extend(cr); ub_c.extend(cc); ub_d.extend(cd)
    a_ub = sparse.csc_matrix((np.concatenate(ub_d), (np.concatenate(ub_r), np.concatenate(ub_c))), shape=(2 * n_comp + n_cuts, n_vars))

    e_ub = np.full(n_slots, e_max, dtype=float)
    if daily_reset:
        e_ub[np.arange(n_comp, dtype=np.int32) * SLOTS_PER_DAY + (SLOTS_PER_DAY - 1)] = 0.0
    dc_u, dd_u = np.maximum(chg_ub_all, a_c_all), np.maximum(dis_ub_all, a_d_all)
    bounds = np.column_stack([np.zeros(n_vars), np.concatenate([chg_ub_all, dis_ub_all, e_ub, dc_u, dc_u, dd_u, dd_u])])

    da_b_y, dual_y, rt_y = beta0 * float(da_run["total_revenue_yuan"]), float(dual_run["total_revenue_yuan"]), float(rt_run["total_revenue_yuan"])
    to_w = lambda y: round(y * ann_factor / 10000.0, 2)
    levels, infeas, milp_tot, milp_fail_tot = [], 0, 0, 0
    for alpha in (0.0, 0.25, 0.50, 0.75, 1.0):
        b_ub = np.concatenate([np.full(n_comp, max_cycles * e_max + 1e-6), alpha * b_max_days + (0.0 if alpha == 0.0 else 1e-6), np.ones(n_cuts)])
        res = linprog(c_vec, A_ub=a_ub, b_ub=b_ub, A_eq=a_eq, b_eq=b_eq, bounds=bounds, method="highs")
        if not res.success:
            infeas += 1; tot_2s = float("nan")
        else:
            pc_all, pd_all, e_all = np.maximum(0.0, res.x[:n_slots]), np.maximum(0.0, res.x[n_slots : 2 * n_slots]), np.clip(res.x[2 * n_slots : 3 * n_slots], 0.0, e_max)
            s2_obj, e_s = 0.0, 0.0
            for pos in range(n_comp):
                sl = slice(pos * SLOTS_PER_DAY, (pos + 1) * SLOTS_PER_DAY)
                pc_d, pd_d, e_end = pc_all[sl], pd_all[sl], 0.0 if daily_reset else float(e_all[(pos + 1) * SLOTS_PER_DAY - 1])
                if np.any((pc_d > 1e-6) & (pd_d > 1e-6)):
                    pc_d, pd_d, sm = _solve_two_stage_day_milp(c_rt_l[pos], d_rt_l[pos], a_c_l[pos], a_d_l[pos], e_s, e_end, e_max, eta_c, eta_d, max_cycles, c_deg, cu_l[pos], du_l[pos], alpha * b_max_days[pos], pc_d, pd_d)
                    milp_tot += int(sm == "highs_milp"); milp_fail_tot += int(sm == "highs_milp_netted_fallback")
                s2_obj += float(np.sum(((d_rt_l[pos] - c_deg) * pd_d - c_rt_l[pos] * pc_d) * DT_HOURS)); e_s = e_end
            tot_2s = k_lock + s2_obj
        levels.append({
            "alpha": alpha, "two_stage_sample_yuan": round(tot_2s, 2) if math.isfinite(tot_2s) else None,
            "two_stage_wan": to_w(tot_2s) if math.isfinite(tot_2s) else None,
            "sub_cluster_ref_wan": to_w((1.0 - alpha) * da_b_y + alpha * dual_y),
            "delta_vs_da_wan": round(to_w(tot_2s) - to_w(da_b_y), 2) if math.isfinite(tot_2s) else None,
        })
    return {
        "status": "computed" if infeas == 0 else "partial", "anchor_beta": round(beta0, 4),
        "k_lock_yuan": round(k_lock, 2), "k_lock_wan": to_w(k_lock), "rt_ceiling_wan": to_w(rt_y),
        "rt_plus_k_wan": to_w(rt_y + k_lock), "dual_ceiling_wan": to_w(dual_y),
        "infeasible_days": infeas, "milp_days": milp_tot, "milp_fail_days": milp_fail_tot, "levels": levels,
    }


def _run_stress_a_detail(
    base_run: dict[str, Any], params: dict[str, Any], anchor_beta: float = 1.0, apply_beta: bool = False,
) -> tuple[float, float, bool, str, dict[str, dict[str, Any]], dict[str, Any]]:
    p_max, e_max = params["power_mw"], params["energy_mwh"] * params["dod"]
    eta_c, eta_d, c_deg, frac = params["eta_c"], params["eta_d"], params["degradation_cost"], params["stress_passive_fraction"]
    norm_net = norm_gross = inv_net = inv_gross = 0.0
    tol = max(1e-2, 1e-3 * e_max)
    overrides: dict[str, dict[str, Any]] = {}
    for row in base_run["schedule"]:
        if row["incomplete_day"]:
            continue
        if not row["inverted_day"]:
            norm_net += row["realized_revenue_yuan"]; norm_gross += row["gross_discharge_revenue_yuan"]
            continue
        chg_prices, dis_prices = row["_chg_prices"], row["_dis_prices"]
        p_chg, p_dis, mode = _solve_day_lp(chg_prices, dis_prices, 0.0, p_max, e_max, eta_c, eta_d, 1.0, c_deg, 0.0, True, force_exact_one_cycle=True)
        bat_dis = float(np.sum(p_dis) * DT_HOURS / eta_d)
        if mode.endswith("infeasible") or mode.endswith("unenforced") or abs(bat_dis - e_max) > tol:
            return 0.0, 0.0, False, f"倒挂日（{row['date']}）无法满足被动完整单循环约束（solver={mode}，电池侧放电={bat_dis:.2f} vs 目标={e_max:.2f} MWh）。", {}, {}
        ev_row, _, _ = _evaluate_day_metrics(row["date"], row["node"], 0.0, frac * p_chg, frac * p_dis, chg_prices, dis_prices, p_max, e_max, eta_c, eta_d, c_deg, mode, row["_raw_prices"], params)
        ev_row["inverted_day"] = True
        overrides[row["date"]] = ev_row
        inv_net += frac * float(np.sum((dis_prices * p_dis - chg_prices * p_chg - c_deg * p_dis) * DT_HOURS))
        inv_gross += frac * float(np.sum(dis_prices * p_dis * DT_HOURS))
    eff_b = anchor_beta if apply_beta else 1.0
    scalars = {
        "normal_net_yuan": round(norm_net, 2), "normal_gross_yuan": round(norm_gross, 2),
        "inverted_net_yuan": round(inv_net, 2), "inverted_gross_yuan": round(inv_gross, 2),
        "anchor_beta_applied": bool(apply_beta),
    }
    return eff_b * norm_net + inv_net, eff_b * norm_gross + inv_gross, True, "", overrides, scalars


def compute_stress_a(base_run: dict[str, Any], params: dict[str, Any]) -> tuple[float, float, bool, str]:
    total, gross, valid, reason, _, _ = _run_stress_a_detail(base_run, params)
    return total, gross, valid, reason


def _parse_c1_limits(
    c1_summary_path: Path | None, spot_power_mw: float, enforce_c1_cap: bool = False,
    enforce_months: set[int] | None = None, enforce_hours: str = "",
) -> dict[str, Any]:
    out: dict[str, Any] = {
        "present": False, "charge_binding": False, "discharge_binding": False,
        "charge_limit_mw": None, "discharge_limit_mw": None,
        "enforced_in_lp": False, "enforce_months": [], "enforce_hours": "", "note": "",
    }
    if c1_summary_path is None:
        return out
    data = json.loads(c1_summary_path.read_text(encoding="utf-8"))
    out["present"] = True
    notes: list[str] = []
    for role, status_k, flat_k, label_cn in (
        ("charge", "charge_exceeded", "restricted_charge_mw", "限充"),
        ("discharge", "discharge_exceeded", "restricted_discharge_mw", "限放"),
    ):
        hits: list[tuple[float, str, str]] = []
        for sc in data.get("scenarios", []) or []:
            if not isinstance(sc, dict):
                continue
            node_d = sc.get(role)
            comp = str(sc.get("composite_status") or "")
            if comp in (status_k, "both_exceeded") or (isinstance(node_d, dict) and node_d.get("status") == "exceeded"):
                rest = sc.get(flat_k)
                if rest is None and isinstance(node_d, dict):
                    rest = node_d.get("restricted_power_mw")
                rest = sc.get("restricted_power_mw", 0.0) if rest is None else rest
                if float(rest or 0.0) > 0.0:
                    hits.append((round(max(0.0, spot_power_mw - float(rest)), 4), str(sc.get("scenario_id") or ""), str(sc.get("monitored_object") or "")))
        if hits:
            best = min(hits, key=lambda x: x[0])
            out[f"{role}_binding"] = True
            out[f"{role}_limit_mw"] = best[0]
            notes.append(f"{label_cn} {best[0]:.2f} MW（{best[1]} {best[2]}）")
    enforced = bool(enforce_c1_cap and (out["charge_binding"] or out["discharge_binding"]))
    out["enforced_in_lp"] = enforced
    out["enforce_months"] = sorted(enforce_months or set()) if enforced else []
    out["enforce_hours"] = enforce_hours if enforced else ""
    if notes:
        mode_txt = f"LP硬截断已启用（{','.join(str(m) for m in out['enforce_months'])}月 {out['enforce_hours']}时）" if enforced else "未在LP硬截断（仅看板红线参考）"
        out["note"] = f"C1约束（{mode_txt}）：" + "；".join(notes)
    else:
        out["note"] = "C1接入潮流全部工况在现货容量下双向通过，无额外限值"
    return out


def _compute_be_price(row: dict[str, Any], params: dict[str, Any]) -> float | None:
    chg_mwh = float(row.get("charge_mwh") or 0.0)
    if chg_mwh <= 1e-6 or row.get("incomplete_day"):
        return None
    p_bar_chg = float(np.sum(row["_chg_prices"] * row["_p_chg"]) * DT_HOURS) / chg_mwh
    rte_eff = float(params["eta_c"]) * float(params["eta_d"])
    return round((p_bar_chg / rte_eff + float(params["degradation_cost"]) - float(params["discharge_adder"])) / (1.0 - float(params["discharge_loss_rate"])), 2)


def _trace_day_dict(row: dict[str, Any], params: dict[str, Any], e_max: float, eta_d: float) -> dict[str, Any]:
    out: dict[str, Any] = {
        "inv": bool(row["inverted_day"]), "milp": row["solver_mode"] == "highs_milp",
        "chatter": int(row.get("chatter_reversals", 0)), "rev": round(float(row["realized_revenue_yuan"]), 2),
        "chg_mwh": round(float(row["charge_mwh"]), 2), "dis_mwh": round(float(row["discharge_mwh"]), 2),
        "chg_cost_raw": round(float(row.get("chg_cost_raw_yuan", 0.0)), 2),
        "chg_cost_eff": round(float(row.get("chg_cost_eff_yuan", 0.0)), 2),
        "dis_rev_raw": round(float(row.get("dis_rev_raw_yuan", 0.0)), 2),
        "dis_rev_eff": round(float(row.get("dis_rev_eff_yuan", 0.0)), 2),
        "cyc": round(float(row["discharge_mwh"]) / eta_d / e_max, 2) if e_max > 0 else 0.0,
        "soc0": round(float(row["soc_start_mwh"]), 2), "soc96": round(float(row["soc_end_mwh"]), 2),
        "be_price": _compute_be_price(row, params),
        "pc": [round(float(x), 2) for x in row["_p_chg"]], "pd": [round(float(x), 2) for x in row["_p_dis"]],
        "same_as_base": False,
    }
    if "_mc" in row and "_md" in row:
        out["mc"] = "".join(str(int(x)) for x in row["_mc"])
        out["md"] = "".join(str(int(x)) for x in row["_md"])
    return out


def _build_scenario_trace(
    run_obj: dict[str, Any] | None, days_prices: list[dict[str, Any]], params: dict[str, Any],
    ann_factor: float, na_reason: str, overrides: dict[str, dict[str, Any]] | None = None,
    base_key: str | None = None, scale_normal: float = 1.0,
) -> dict[str, Any]:
    if run_obj is None or run_obj.get("cycle_cap_unenforced"):
        return {"available": False, "reason": na_reason}
    e_max, eta_d, sched = float(params["usable_energy_mwh"]), float(params["eta_d"]), run_obj["schedule"]
    valid_days = max(1, sum(1 for r in sched if not r["incomplete_day"]))
    total_rev = sum_chg = sum_dis = 0.0
    monthly_acc: dict[str, dict[str, Any]] = {}
    days_out: list[dict[str, Any]] = []

    for idx, base_row in enumerate(sched):
        dp = days_prices[idx]
        mb = monthly_acc.setdefault(dp["d"][:7], {"valid_days": 0, "da_sp": [], "rt_sp": [], "chg": 0.0, "dis": 0.0, "rev": 0.0, "inv": 0})
        is_ovr = overrides is not None and base_row["date"] in overrides
        use_row = overrides[base_row["date"]] if is_ovr else base_row
        days_out.append({"same_as_base": True} if (overrides is not None and not is_ovr) else _trace_day_dict(use_row, params, e_max, eta_d))
        if not use_row["incomplete_day"]:
            s_f = 1.0 if is_ovr else scale_normal
            mb["valid_days"] += 1
            if dp["spread_da"] is not None:
                mb["da_sp"].append(dp["spread_da"])
            if dp["spread_rt"] is not None:
                mb["rt_sp"].append(dp["spread_rt"])
            mb["chg"] += s_f * use_row["charge_mwh"]; mb["dis"] += s_f * use_row["discharge_mwh"]
            mb["rev"] += s_f * use_row["realized_revenue_yuan"]; mb["inv"] += int(bool(use_row["inverted_day"]))
            total_rev += s_f * use_row["realized_revenue_yuan"]; sum_chg += s_f * use_row["charge_mwh"]; sum_dis += s_f * use_row["discharge_mwh"]

    monthly_list = [{
        "ym": ym, "valid_days": mb["valid_days"],
        "avg_spread_da": round(float(np.mean(mb["da_sp"])), 2) if mb["da_sp"] else None,
        "avg_spread_rt": round(float(np.mean(mb["rt_sp"])), 2) if mb["rt_sp"] else None,
        "chg_mwh": round(mb["chg"], 1), "dis_mwh": round(mb["dis"], 1),
        "avg_cycles": round((mb["dis"] / eta_d / e_max / mb["valid_days"]) if (e_max > 0 and mb["valid_days"] > 0) else 0.0, 2),
        "rev_wan": round(mb["rev"] / 10000.0, 2), "inverted_days": mb["inv"],
    } for ym, mb in sorted(monthly_acc.items())]

    kpis: dict[str, Any] = {
        "sample_rev_wan": round(total_rev / 10000.0, 2), "annual_rev_wan": round(total_rev * ann_factor / 10000.0, 2),
        "chg_mwh_total": round(sum_chg, 1), "dis_mwh_total": round(sum_dis, 1),
        "realized_rte_pct": round((sum_dis / sum_chg * 100.0) if sum_chg > 1e-6 else 0.0, 2),
        "avg_daily_cycles": round((sum_dis / eta_d / e_max / valid_days) if e_max > 0 else 0.0, 2),
        "residual_energy_mwh": round(float(run_obj["residual_energy_mwh"]) * scale_normal, 2),
        "milp_days": int(run_obj.get("milp_days_count", 0)),
        "milp_fail_days": int(run_obj.get("milp_fail_days", 0)),
    }
    for extra_k in ("da_chg_slots", "rt_chg_slots", "da_dis_slots", "rt_dis_slots", "gap_pct"):
        if extra_k in run_obj:
            kpis[extra_k] = run_obj[extra_k]
    if "lp_relaxation_yuan" in run_obj:
        kpis["lp_relaxation_wan"] = round(float(run_obj["lp_relaxation_yuan"]) * ann_factor / 10000.0, 2)
    out: dict[str, Any] = {"available": True, "reason": "", "kpis": kpis, "monthly": monthly_list, "days": days_out}
    if base_key:
        out["base_key"] = base_key
    return out


def _scale_csv_row(row: dict[str, Any], beta: float) -> dict[str, Any]:
    out = {k: row[k] for k in DAILY_CSV_HEADER}
    if beta == 1.0:
        return out
    for k, dec in (("soc_start_mwh", 4), ("soc_end_mwh", 4), ("charge_mwh", 4), ("discharge_mwh", 4), ("realized_revenue_yuan", 2), ("gross_discharge_revenue_yuan", 2)):
        out[k] = round(float(row[k]) * beta, dec)
    return out


def _build_dashboard_payload(
    summary: dict[str, Any], days_data: list[dict[str, Any]], da_run: dict[str, Any] | None,
    rt_run: dict[str, Any] | None, dual_run: dict[str, Any] | None, anchor_run: dict[str, Any], stress_valid: bool,
    stress_overrides: dict[str, dict[str, Any]], c1_limits: dict[str, Any], ann_factor: float,
    stress_scalars: dict[str, Any], two_stage: dict[str, Any],
) -> dict[str, Any]:
    q, p, s_info = summary["data_quality"], summary["params"], summary["solver_info"]
    days_prices: list[dict[str, Any]] = []
    valid_spreads: list[float] = []
    for idx, day in enumerate(days_data):
        da_opt, rt_opt, inc = day.get("_da_opt"), day.get("_rt_opt"), bool(day["incomplete"])
        sp_da = round(float(np.max(day["da"]) - np.min(day["da"])), 2) if (day["da"] is not None and not inc) else None
        sp_rt = round(float(np.max(day["rt"]) - np.min(day["rt"])), 2) if (day["rt"] is not None and not inc) else None
        cands = [s for s in (sp_da, sp_rt) if s is not None]
        if not inc and cands:
            valid_spreads.append(max(cands))
        vals_chk = [v for arr in (da_opt, rt_opt) if arr is not None for v in arr if v is not None]
        days_prices.append({
            "i": idx, "d": day["date"], "m": int(day["date"][5:7]), "inc": inc,
            "has_neg": any(v < 0.0 for v in vals_chk), "has_zero": any(abs(v) <= 1e-9 for v in vals_chk),
            "spread_da": sp_da, "spread_rt": sp_rt, "high_spread": False,
            "da": [round(float(x), 2) if x is not None else None for x in da_opt] if da_opt is not None else None,
            "rt": [round(float(x), 2) if x is not None else None for x in rt_opt] if rt_opt is not None else None,
        })
    if valid_spreads:
        cutoff = float(np.percentile(valid_spreads, 90))
        for dp in days_prices:
            cands = [s for s in (dp["spread_da"], dp["spread_rt"]) if s is not None]
            dp["high_spread"] = bool(not dp["inc"] and cands and max(cands) >= cutoff - 1e-9)

    simul_viol = sum(
        int(np.sum((r["_p_chg"] > 1e-4) & (r["_p_dis"] > 1e-4)))
        for run in (da_run, rt_run, dual_run) if run is not None
        for r in run["schedule"] if not r["incomplete_day"]
    )
    sc_summary = []
    for k, sc in summary["scenarios"].items():
        note = sc["reason"] if sc["status"] == "N/A" else ("非因果理论上限" if sc.get("non_causal_upper_bound") else "物理SOC守恒") + (f"；期末余能 {sc['residual_energy_mwh']:.2f} MWh（收益计0）" if "residual_energy_mwh" in sc else "")
        item = {
            "key": k, "group": sc.get("group", "adjusted"), "label": sc["label"], "status": sc["status"],
            "sample_revenue_wan": sc.get("sample_revenue_wan"), "annual_revenue_wan": sc.get("annual_revenue_wan"),
            "non_causal_upper_bound": bool(sc.get("non_causal_upper_bound", False)), "note": note,
        }
        for fk in ("lp_relaxation_wan", "gap_pct"):
            if fk in sc:
                item[fk] = sc[fk]
        sc_summary.append(item)

    base_key, sc_map = ("da_causal_baseline" if anchor_run is da_run else "rt_upper_bound"), summary["scenarios"]
    stress_scale = float(p["da_realization_beta_default"]) if (anchor_run is da_run) else 1.0
    return {
        "meta": {
            "node": q["node"], "generated_at": dt_mod.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
            "date_start": q["date_start"], "date_end": q["date_end"], "calendar_days": q["calendar_days"],
            "valid_complete_days": q["valid_complete_days"], "incomplete_days_count": len(q["incomplete_days"]),
            "has_da": q["has_da"], "has_rt": q["has_rt"],
            "da_upsampled": q["da_upsampled_from_hourly"], "rt_upsampled": q["rt_upsampled_from_hourly"],
        },
        "params": {k: p[k] for k in (
            "total_power_mw", "total_energy_mwh", "fm_reserved_mw", "fm_reserved_mwh", "fm_reserved_ratio",
            "power_mw", "energy_mwh", "usable_energy_mwh", "dod", "rte", "eta_c", "eta_d", "annual_days",
            "max_daily_cycles", "degradation_cost", "horizon", "no_negative_discharge",
            "charge_loss_rate", "discharge_loss_rate", "charge_surcharge", "discharge_adder", "fee_mode_label",
            "da_realization_beta_default", "da_realization_beta_source", "beta_min", "beta_max", "beta_step",
            "assessment_rate", "assessment_basis", "stress_passive_fraction",
        )},
        "audit_badges": {
            "simul_viol_pts": simul_viol, "total_pts": q["valid_complete_days"] * SLOTS_PER_DAY,
            "soc_viol_pts": s_info["soc_violations"], "cycle_viol_days": s_info["cycle_cap_violations"],
            "valid_days": q["valid_complete_days"], "solver": s_info["solver"], "milp_days": s_info["milp_days_count"],
            "milp_fail_days": s_info.get("milp_fail_days", 0),
            "chatter_reversals": s_info["chatter_reversals_count"], "cycle_cap_unenforced": s_info["cycle_cap_unenforced"],
        },
        "c1_limits": c1_limits, "stress_scalars": stress_scalars, "two_stage_comparison": two_stage,
        "scenarios_summary": sc_summary, "days_prices": days_prices,
        "scenarios_trace": {
            "da_causal_baseline": _build_scenario_trace(da_run, days_prices, p, ann_factor, sc_map["da_causal_baseline"].get("reason", "")),
            "rt_upper_bound": _build_scenario_trace(rt_run, days_prices, p, ann_factor, sc_map["rt_upper_bound"].get("reason", "")),
            "joint_clearing_upper_bound": _build_scenario_trace(dual_run, days_prices, p, ann_factor, sc_map["joint_clearing_upper_bound"].get("reason", "")),
            "stress_a_passive_inverted": _build_scenario_trace(anchor_run if stress_valid else None, days_prices, p, ann_factor, sc_map["stress_a_passive_inverted"].get("reason", ""), overrides=stress_overrides, base_key=base_key, scale_normal=stress_scale),
        },
    }


def _write_dashboard_html(out_dir: Path, payload: dict[str, Any]) -> Path | None:
    tpl_path = Path(__file__).resolve().parent.parent / "assets" / "spot_dashboard_template.html"
    if not tpl_path.is_file():
        return None
    raw_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html_text = tpl_path.read_text(encoding="utf-8").replace("__DASHBOARD_DATA__", raw_json)
    out_path = out_dir / "spot_audit_dashboard.html"
    out_path.write_text(html_text, encoding="utf-8")
    if out_dir.parent.name == "modules":
        tag = "" if out_dir.name == "spot_backtest" else (out_dir.name[14:] if out_dir.name.startswith("spot_backtest_") else out_dir.name)
        mirror = f"储能现货回测审计看板_{tag}.html" if tag else "储能现货回测审计看板.html"
        (out_dir.parent.parent / mirror).write_text(html_text, encoding="utf-8")
    return out_path


def run_backtest(
    input_path: Path | None = None, out_dir: Path | None = None, node: str | None = None,
    power_mw: float = 100.0, energy_mwh: float = 200.0, rte: float = 0.85,
    eta_c: float | None = None, eta_d: float | None = None, dod: float = 0.90,
    annual_days: float = 330.0, max_daily_cycles: float = 2.0, degradation_cost: float = 0.0,
    horizon: str = "continuous_rolling", terminal_value: str = "persistent_morning", unit: str = "auto",
    stress_passive_fraction: float = 1.0, assessment_rate: float = 0.02, assessment_basis: str = "net_revenue",
    charge_loss_rate: float = 0.0, charge_surcharge: float = 0.0, discharge_adder: float = 0.0,
    discharge_loss_rate: float = 0.0, no_negative_discharge: bool = True,
    da_input_path: Path | None = None, rt_input_path: Path | None = None,
    fm_reserved_mw: float = 0.0, fm_reserved_ratio: float = 0.0,
    c1_summary_path: Path | None = None, emit_dashboard: bool = True,
    enforce_c1_cap: bool = False, c1_months: str = "6,7,8,9", c1_hours: str = "10-22",
    da_realization_beta: float | None = None, compute_two_stage: bool = True,
) -> dict[str, Any]:
    if out_dir is None:
        raise ValueError("必须指定输出目录 out_dir")
    if enforce_c1_cap and c1_summary_path is None:
        raise ValueError("启用 --enforce-c1-cap 时必须同时提供 --c1-summary <c1_results.json>")
    parsed_months = _parse_c1_months(c1_months)
    c1_h1, c1_h2 = _parse_c1_hours(c1_hours)
    c1_slot_range = (c1_h1 * 4, c1_h2 * 4)
    if not (0.0 <= discharge_loss_rate < 0.5):
        raise ValueError(f"--discharge-loss-rate 必须在 [0.0, 0.5) 范围内，当前为 {discharge_loss_rate}")
    if fm_reserved_mw > 0.0 and fm_reserved_ratio > 0.0:
        raise ValueError("禁止同时传入非零的 --fm-reserved-mw 与 --fm-reserved-ratio")
    if not (0.0 <= fm_reserved_mw < power_mw):
        raise ValueError(f"--fm-reserved-mw 必须满足 0 <= fm_reserved_mw < {power_mw}，当前为 {fm_reserved_mw}")
    if not (0.0 <= fm_reserved_ratio < 1.0):
        raise ValueError(f"--fm-reserved-ratio 必须在 [0.0, 1.0) 范围内，当前为 {fm_reserved_ratio}")

    total_power_mw, total_energy_mwh = float(power_mw), float(energy_mwh)
    dur_h = total_energy_mwh / max(total_power_mw, 1e-9)
    if da_realization_beta is None:
        beta0 = 0.85 if dur_h <= 2.5 else 0.90
        beta_src = "auto_2h_85pct" if beta0 == 0.85 else "auto_4h_90pct"
    else:
        beta0 = float(da_realization_beta)
        if not (0.50 <= beta0 <= 1.00):
            raise ValueError(f"--da-realization-beta 必须在 [0.50, 1.00] 范围内，当前为 {beta0}")
        beta_src = "cli_override"

    if fm_reserved_ratio > 0.0:
        reserved_ratio, reserved_mw = float(fm_reserved_ratio), round(total_power_mw * float(fm_reserved_ratio), 4)
    else:
        reserved_mw = float(fm_reserved_mw)
        reserved_ratio = round(reserved_mw / total_power_mw, 6) if total_power_mw > 0 else 0.0
    spot_power_mw = total_power_mw - reserved_mw
    spot_energy_mwh = total_energy_mwh * (spot_power_mw / total_power_mw)
    reserved_mwh = total_energy_mwh - spot_energy_mwh

    if charge_loss_rate == 0.0 and discharge_loss_rate == 0.0 and charge_surcharge == 0.0 and discharge_adder == 0.0:
        fee_mode_label = "裸节点价差口径（未扣充放电双侧输配电价/线损/系统运行费/政府性基金及附加）"
    else:
        fee_mode_label = f"含双侧附加: 充损+{charge_loss_rate:.2%} / 放损-{discharge_loss_rate:.2%} / 充附加{charge_surcharge:+.2f} / 放调整{discharge_adder:+.2f} 元/MWh"

    eta_c_eff = eta_c if eta_c is not None else math.sqrt(rte)
    eta_d_eff = eta_d if eta_d is not None else math.sqrt(rte)
    params = {
        "node": node or "", "total_power_mw": round(total_power_mw, 4), "total_energy_mwh": round(total_energy_mwh, 4),
        "fm_reserved_mw": round(reserved_mw, 4), "fm_reserved_mwh": round(reserved_mwh, 4), "fm_reserved_ratio": reserved_ratio,
        "power_mw": round(spot_power_mw, 4), "energy_mwh": round(spot_energy_mwh, 4), "usable_energy_mwh": round(spot_energy_mwh * dod, 4),
        "rte": rte, "eta_c": round(eta_c_eff, 6), "eta_d": round(eta_d_eff, 6), "dod": dod, "annual_days": annual_days,
        "max_daily_cycles": max_daily_cycles, "degradation_cost": degradation_cost, "horizon": horizon, "terminal_value": terminal_value,
        "stress_passive_fraction": stress_passive_fraction, "assessment_rate": assessment_rate, "assessment_basis": assessment_basis,
        "charge_loss_rate": charge_loss_rate, "discharge_loss_rate": discharge_loss_rate,
        "charge_surcharge": charge_surcharge, "discharge_adder": discharge_adder,
        "fee_mode_label": fee_mode_label, "no_negative_discharge": bool(no_negative_discharge),
        "da_realization_beta_default": round(beta0, 4), "da_realization_beta_source": beta_src,
        "beta_min": 0.50, "beta_max": 1.00, "beta_step": 0.05,
        "stress_formula": "normal_days scaled by beta0 (DA-anchored) or 1.0 (RT-only); inverted_day forced 1-cycle (E_t in [0, E_max], E_95=0) scaled by stress_passive_fraction; Stress B deducts assessment_rate * assessment_basis",
    }

    quality, days_data = load_normalized_prices(input_path, node, unit, da_input_path=da_input_path, rt_input_path=rt_input_path)
    params["node"] = quality["node"]
    c1_limits = _parse_c1_limits(c1_summary_path, spot_power_mw, enforce_c1_cap=enforce_c1_cap, enforce_months=parsed_months, enforce_hours=c1_hours)
    params.update({"c1_cap_enforced": bool(c1_limits["enforced_in_lp"]), "c1_months": c1_limits["enforce_months"], "c1_hours": c1_limits["enforce_hours"]})
    ann_factor = annual_days / max(1, quality["valid_complete_days"])

    da_run = run_series_dispatch(days_data, "da", quality["node"], params, no_negative_discharge=no_negative_discharge, c1_limits=c1_limits, enforce_months=parsed_months, slot_range=c1_slot_range) if quality["has_da"] else None
    rt_run = run_full_horizon_rt(days_data, quality["node"], params, no_negative_discharge=no_negative_discharge, c1_limits=c1_limits, enforce_months=parsed_months, slot_range=c1_slot_range) if quality["has_rt"] else None
    da_unenforced, rt_unenforced = bool(da_run and da_run["cycle_cap_unenforced"]), bool(rt_run and rt_run["cycle_cap_unenforced"])
    dual_run = run_full_horizon_dual(days_data, quality["node"], params, da_run, rt_run, no_negative_discharge=no_negative_discharge, c1_limits=c1_limits, enforce_months=parsed_months, slot_range=c1_slot_range) if (da_run and rt_run and not (da_unenforced or rt_unenforced)) else None
    two_stage = (
        run_two_stage_dual_settlement(days_data, da_run, rt_run, dual_run, params, beta0, ann_factor, no_negative_discharge=no_negative_discharge, c1_limits=c1_limits, enforce_months=parsed_months, slot_range=c1_slot_range)
        if compute_two_stage else {"status": "N/A", "reason": "已通过 --no-two-stage 跳过两阶段对照计算。"}
    )
    to_wan = lambda yuan: round(yuan / 10000.0, 2)
    sc_ok = lambda grp, lbl, ry, nc=False, **kw: {"group": grp, "label": lbl, "status": "computed", "sample_revenue_yuan": round(ry, 2), "sample_revenue_wan": to_wan(ry), "annual_revenue_wan": to_wan(ry * ann_factor), "non_causal_upper_bound": nc, **kw}
    sc_na = lambda grp, lbl, rsn: {"group": grp, "label": lbl, "status": "N/A", "reason": rsn}
    unenforced_reason = "缺少 scipy 且日循环约束超出 NumPy DP 网格范围，未能执行循环上限，结果标为 N/A。"
    dual_na = unenforced_reason if (da_unenforced or rt_unenforced) else ("缺少 scipy 求解器，无法执行双市场包络 MILP 互斥。" if (da_run and rt_run and dual_run is None) else "缺少日前或实时双侧电价，无法计算双市场包络与独立分簇情景。")
    da_na = unenforced_reason if da_unenforced else "输入仅含实时电价（RT-only），缺少日前出清电价，无法计算日前基准。"
    rt_na = unenforced_reason if rt_unenforced else "输入仅含日前电价（DA-only），缺少实时出清电价。"

    r_da = float(da_run["total_revenue_yuan"]) if (da_run and not da_unenforced) else 0.0
    r_da_b = beta0 * r_da
    scenarios: dict[str, dict[str, Any]] = {
        "joint_clearing_upper_bound": sc_ok("ceiling", "出清上限（DA+RT 100%）", float(dual_run["total_revenue_yuan"]), True, residual_energy_mwh=dual_run["residual_energy_mwh"], inverted_days_count=dual_run["inverted_days_count"], lp_relaxation_wan=to_wan(float(dual_run["lp_relaxation_yuan"]) * ann_factor), gap_pct=dual_run["gap_pct"]) if dual_run is not None else sc_na("ceiling", "出清上限（DA+RT 100%）", dual_na),
        "rt_upper_bound": sc_ok("ceiling", "实时出清上限（RT 100%）", float(rt_run["total_revenue_yuan"]), True, residual_energy_mwh=rt_run["residual_energy_mwh"], inverted_days_count=rt_run["inverted_days_count"]) if (rt_run and not rt_unenforced) else sc_na("ceiling", "实时出清上限（RT 100%）", rt_na),
        "da_causal_baseline": sc_ok("ceiling", "日前理想出清（DA* 100%）", r_da, False, residual_energy_mwh=da_run["residual_energy_mwh"], inverted_days_count=da_run["inverted_days_count"]) if (da_run and not da_unenforced) else sc_na("ceiling", "日前理想出清（DA* 100%）", da_na),
    }
    for frac, key, lbl in ((0.75, "capture_75pct", "运营捕获 75%（独立分簇）"), (0.50, "capture_50pct", "运营捕获 50%（独立分簇）"), (0.25, "capture_25pct", "运营捕获 25%（独立分簇）")):
        scenarios[key] = sc_ok("adjusted", lbl, (1.0 - frac) * r_da_b + frac * float(dual_run["total_revenue_yuan"])) if (da_run and dual_run and not da_unenforced) else sc_na("adjusted", lbl, dual_na)
    scenarios["da_realized_baseline"] = sc_ok("adjusted", f"日前实盘基准（日前 × {beta0:.0%}）", r_da_b, False, residual_energy_mwh=round(da_run["residual_energy_mwh"] * beta0, 4), inverted_days_count=da_run["inverted_days_count"], beta=round(beta0, 4)) if (da_run and not da_unenforced) else sc_na("adjusted", f"日前实盘基准（日前 × {beta0:.0%}）", da_na)

    anchor_run = da_run if da_run is not None else rt_run
    assert anchor_run is not None
    basis_cn = "净收益" if assessment_basis == "net_revenue" else "放电毛收入"
    stress_overrides, stress_scalars = {}, {}
    if anchor_run["cycle_cap_unenforced"]:
        stress_valid, stress_na_reason, stress_a_yuan, stress_a_gross = False, unenforced_reason, 0.0, 0.0
    else:
        stress_a_yuan, stress_a_gross, stress_valid, stress_na_reason, stress_overrides, stress_scalars = _run_stress_a_detail(anchor_run, params, anchor_beta=beta0, apply_beta=(da_run is not None))

    sa_lbl = f"压力情景 A（倒挂日被动 {stress_passive_fraction:.0%} 调用）"
    sb_lbl = f"压力情景 B（A 叠加 {assessment_rate:.1%} {basis_cn}考核）"
    if stress_valid:
        basis_val = max(0.0, stress_a_yuan) if assessment_basis == "net_revenue" else max(0.0, stress_a_gross)
        stress_b_yuan = stress_a_yuan - assessment_rate * basis_val
        scenarios["stress_a_passive_inverted"] = sc_ok("stress", sa_lbl, stress_a_yuan, anchor_run is rt_run, inverted_days_count=anchor_run["inverted_days_count"])
        scenarios["stress_b_assessment"] = sc_ok("stress", sb_lbl, stress_b_yuan, anchor_run is rt_run, assessment_rate=assessment_rate, assessment_basis=assessment_basis)
    else:
        scenarios["stress_a_passive_inverted"] = sc_na("stress", sa_lbl, stress_na_reason)
        scenarios["stress_b_assessment"] = sc_na("stress", sb_lbl, f"依赖压力情景 A：{stress_na_reason}")

    solver_info = {
        "solver": anchor_run["solver"], "da_solver": da_run["solver"] if da_run else None,
        "rt_solver": rt_run["solver"] if rt_run else None, "dual_solver": dual_run["solver"] if dual_run else None,
        "rt_solve_seconds": rt_run["solve_seconds"] if rt_run else 0.0,
        "cycle_cap_unenforced": bool(da_unenforced or rt_unenforced),
        "cycle_cap_violations": (da_run["cycle_cap_violations"] if da_run else 0) + (rt_run["cycle_cap_violations"] if rt_run else 0),
        "milp_days_count": (da_run["milp_days_count"] if da_run else 0) + (rt_run["milp_days_count"] if rt_run else 0) + (dual_run["milp_days_count"] if dual_run else 0),
        "milp_fail_days": (da_run.get("milp_fail_days", 0) if da_run else 0) + (rt_run.get("milp_fail_days", 0) if rt_run else 0) + (dual_run.get("milp_fail_days", 0) if dual_run else 0),
        "soc_violations": (da_run["soc_violations"] if da_run else 0) + (rt_run["soc_violations"] if rt_run else 0) + (dual_run["soc_violations"] if dual_run else 0),
        "chatter_reversals_count": anchor_run["chatter_reversals_count"],
        "da_chatter_reversals_count": da_run["chatter_reversals_count"] if da_run else 0,
        "rt_chatter_reversals_count": rt_run["chatter_reversals_count"] if rt_run else 0,
    }

    summary: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION, "engine": "spot_backtest", "table_file": "spot.table.md",
        "params": params, "data_quality": quality, "solver_info": solver_info, "c1_limits": c1_limits,
        "stress_scalars": stress_scalars, "two_stage_comparison": two_stage,
        "scenarios": scenarios, "anchors": build_anchors(scenarios, da_run is not None, quality),
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "backtest_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    csv_scale = beta0 if da_run is not None else 1.0
    with (out_dir / "daily_dispatch_schedule.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=DAILY_CSV_HEADER)
        writer.writeheader()
        for row in anchor_run["schedule"]:
            writer.writerow(_scale_csv_row(row, csv_scale))
    (out_dir / "spot.table.md").write_text(render_spot_table(summary), encoding="utf-8")

    if emit_dashboard:
        payload = _build_dashboard_payload(summary, days_data, da_run, rt_run, dual_run, anchor_run, stress_valid, stress_overrides, c1_limits, ann_factor, stress_scalars, two_stage)
        _write_dashboard_html(out_dir, payload)

    if out_dir.parent.name == "modules" and (out_dir.parent.parent / "file_manifest.json").is_file():
        try:
            try:
                from scripts import doc_tool
            except ImportError:
                import doc_tool  # type: ignore[no-redef]
            rec_fn = getattr(doc_tool, "record_executed_module", None)
            if callable(rec_fn):
                rec_fn(out_dir.parent.parent, "spot_backtest", "ready")
        except Exception:
            pass
    return summary


def build_anchors(scenarios: dict[str, dict[str, Any]], has_da: bool, quality: dict[str, Any]) -> list[dict[str, Any]]:
    anchors: list[dict[str, Any]] = [
        {"key": "valid_complete_days", "value": quality["valid_complete_days"], "unit": "天", "decimals": 0, "display": f"{quality['valid_complete_days']} 天", "section_id": "spot_backtest", "prose": True},
    ]
    headline_keys = {"da_realized_baseline", "stress_b_assessment"} if has_da else {"rt_upper_bound", "stress_b_assessment"}
    for key, sc in scenarios.items():
        if sc.get("status") == "computed":
            anchors.append({"key": f"{key}_annual_revenue_wan", "value": sc["annual_revenue_wan"], "unit": "万元", "decimals": 2, "display": f"{sc['annual_revenue_wan']:.2f} 万元", "section_id": "spot_backtest", "prose": key in headline_keys})
            anchors.append({"key": f"{key}_sample_revenue_wan", "value": sc["sample_revenue_wan"], "unit": "万元", "decimals": 2, "display": f"{sc['sample_revenue_wan']:.2f} 万元", "section_id": "spot_backtest", "prose": False})
    return anchors


def render_spot_table(summary: dict[str, Any]) -> str:
    p, q, s_info = summary["params"], summary["data_quality"], summary["solver_info"]
    fallback_tag = "；NumPy离散DP近似（建议安装scipy）" if s_info["solver"] == "numpy_dp_fallback" else ""
    cap_str = (
        f"全站 {p['total_power_mw']:g} MW / {p['total_energy_mwh']:g} MWh -> 现货 {p['power_mw']:g} MW / {p['energy_mwh']:g} MWh（已扣调频预留 {p['fm_reserved_mw']:g} MW / {p['fm_reserved_mwh']:g} MWh）"
        if p.get("fm_reserved_mw", 0.0) > 0.0 else f"{p['power_mw']:g} MW / {p['energy_mwh']:g} MWh"
    )
    da_up, rt_up = bool(q.get("da_upsampled_from_hourly")), bool(q.get("rt_upsampled_from_hourly"))
    upsample_tag = f"；小时数据扩频(DA={'是' if da_up else '否'}, RT={'是' if rt_up else '否'})" if (da_up or rt_up) else ""
    neg_tag = "禁负电价放电" if p.get("no_negative_discharge", True) else "允许负电价放电"
    beta_tag = f"｜日前实现系数 β₀={p.get('da_realization_beta_default', 0.85):.0%}" if q.get("has_da") else ""
    c1_info = summary.get("c1_limits") or {}
    c1_tag = ""
    if c1_info.get("present"):
        if c1_info.get("enforced_in_lp"):
            m_str = ",".join(str(m) for m in (c1_info.get("enforce_months") or []))
            c_txt = f"{c1_info['charge_limit_mw']:g}" if (c1_info.get("charge_binding") and c1_info.get("charge_limit_mw") is not None) else "不限"
            d_txt = f"{c1_info['discharge_limit_mw']:g}" if (c1_info.get("discharge_binding") and c1_info.get("discharge_limit_mw") is not None) else "不限"
            c1_tag = f"｜C1约束：LP硬截断已启用（月={m_str}，时={c1_info.get('enforce_hours', '')}，充={c_txt}/放={d_txt} MW）"
        else:
            c1_tag = "｜C1约束：未在LP硬截断（仅看板红线参考）"
    lines = [
        "<!-- engine:spot_backtest -->",
        (
            f"节点：{q['node']}｜容量：{cap_str}（DoD {p['dod']:.0%}，RTE {p['rte']:.0%}，年化 {p['annual_days']:.0f} 天，模式 {p['horizon']}{upsample_tag}）"
            f"｜完整交易日：{q['valid_complete_days']} 天{beta_tag}｜求解器：{s_info['solver']}"
            f"（MILP 防同时充放天数：{s_info['milp_days_count']}，反转 {s_info.get('chatter_reversals_count', 0)} 次，{neg_tag}，"
            f"考核 {p['assessment_rate']:.1%} 按 {p['assessment_basis']}{fallback_tag}）｜口径：{p.get('fee_mode_label', '')}{c1_tag}"
        ),
        "",
        "| 情景 | 状态 | 样本净收益(万元) | 年化净收益(万元) | 说明 |",
        "| :--- | :---: | :---: | :---: | :--- |",
    ]
    for sc in summary["scenarios"].values():
        if sc["status"] == "N/A":
            lines.append(f"| {sc['label']} | N/A | - | - | {sc['reason']} |")
        else:
            note = "非因果理论上限" if sc.get("non_causal_upper_bound") else "物理SOC守恒"
            if s_info["solver"] == "numpy_dp_fallback":
                note += "；NumPy离散DP近似"
            if "residual_energy_mwh" in sc:
                note += f"；期末余能 {sc['residual_energy_mwh']:.2f} MWh（收益计0）"
            lines.append(f"| {sc['label']} | 已计算 | {sc['sample_revenue_wan']:.2f} | {sc['annual_revenue_wan']:.2f} | {note} |")
    lines.append("<!-- /engine -->")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    _ensure_runtime(("openpyxl", "xlrd", "numpy", "scipy"))
    parser = argparse.ArgumentParser(description="Physical SOC-conserving spot price backtest engine.")
    add = parser.add_argument
    add("--input", type=Path, default=None); add("--da-input", type=Path, default=None); add("--rt-input", type=Path, default=None)
    add("--out-dir", type=Path, required=True); add("--node", type=str, default=None)
    add("--power-mw", type=float, default=100.0); add("--energy-mwh", type=float, default=200.0); add("--rte", type=float, default=0.85)
    add("--eta-c", type=float, default=None); add("--eta-d", type=float, default=None); add("--dod", type=float, default=0.90)
    add("--annual-days", type=float, default=330.0); add("--max-daily-cycles", type=float, default=2.0); add("--degradation-cost", type=float, default=0.0)
    add("--horizon", choices=["continuous_rolling", "daily_reset"], default="continuous_rolling")
    add("--terminal-value", choices=["persistent_morning", "zero"], default="persistent_morning")
    add("--unit", choices=["auto", "yuan_per_mwh", "yuan_per_kwh"], default="auto")
    add("--stress-passive-fraction", type=float, default=1.0); add("--assessment-rate", type=float, default=0.02)
    add("--assessment-basis", choices=["net_revenue", "gross_revenue"], default="net_revenue")
    add("--charge-loss-rate", type=float, default=0.0); add("--discharge-loss-rate", type=float, default=0.0)
    add("--charge-surcharge", type=float, default=0.0); add("--discharge-adder", type=float, default=0.0)
    add("--allow-negative-discharge", action="store_true", default=False)
    add("--fm-reserved-mw", type=float, default=0.0); add("--fm-reserved-ratio", type=float, default=0.0)
    add("--c1-summary", type=Path, default=None); add("--enforce-c1-cap", action="store_true", default=False)
    add("--c1-months", type=str, default="6,7,8,9"); add("--c1-hours", type=str, default="10-22")
    add("--da-realization-beta", type=float, default=None)
    add("--no-two-stage", dest="compute_two_stage", action="store_false", default=True)
    add("--emit-dashboard", dest="emit_dashboard", action="store_true", default=True)
    add("--no-dashboard", dest="emit_dashboard", action="store_false")
    args = parser.parse_args(argv)

    try:
        res = run_backtest(
            input_path=args.input, out_dir=args.out_dir, node=args.node, power_mw=args.power_mw,
            energy_mwh=args.energy_mwh, rte=args.rte, eta_c=args.eta_c, eta_d=args.eta_d, dod=args.dod,
            annual_days=args.annual_days, max_daily_cycles=args.max_daily_cycles,
            degradation_cost=args.degradation_cost, horizon=args.horizon, terminal_value=args.terminal_value,
            unit=args.unit, stress_passive_fraction=args.stress_passive_fraction,
            assessment_rate=args.assessment_rate, assessment_basis=args.assessment_basis,
            charge_loss_rate=args.charge_loss_rate, charge_surcharge=args.charge_surcharge,
            discharge_adder=args.discharge_adder, discharge_loss_rate=args.discharge_loss_rate,
            no_negative_discharge=not args.allow_negative_discharge,
            da_input_path=args.da_input, rt_input_path=args.rt_input,
            fm_reserved_mw=args.fm_reserved_mw, fm_reserved_ratio=args.fm_reserved_ratio,
            c1_summary_path=args.c1_summary, emit_dashboard=args.emit_dashboard,
            enforce_c1_cap=args.enforce_c1_cap, c1_months=args.c1_months, c1_hours=args.c1_hours,
            da_realization_beta=args.da_realization_beta, compute_two_stage=args.compute_two_stage,
        )
    except ValueError as exc:
        print(f"参数校验失败：{exc}", file=sys.stderr)
        return 2
    print(json.dumps({"engine": "spot_backtest", "node": res["data_quality"]["node"], "valid_complete_days": res["data_quality"]["valid_complete_days"], "solver": res["solver_info"]["solver"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
