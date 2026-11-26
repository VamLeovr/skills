#!/usr/bin/env python3
"""Physical SOC-conserving spot price backtest engine for storage projects (v3.3)."""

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


SCHEMA_VERSION = "spot_price_backtest.v3"
SLOTS_PER_DAY = 96
DT_HOURS = 0.25

DAILY_CSV_HEADER = [
    "date", "node", "soc_start_mwh", "soc_end_mwh", "charge_mwh", "discharge_mwh",
    "charge_windows", "discharge_windows", "realized_revenue_yuan",
    "gross_discharge_revenue_yuan", "inverted_day", "incomplete_day", "solver_mode",
]


def _incomplete_row(
    date_str: str, node: str, e_soc: float, raw_p: np.ndarray, chg_p: np.ndarray, dis_p: np.ndarray
) -> dict[str, Any]:
    return {
        "date": date_str, "node": node, "soc_start_mwh": round(e_soc, 4), "soc_end_mwh": round(e_soc, 4),
        "charge_mwh": 0.0, "discharge_mwh": 0.0, "charge_windows": "", "discharge_windows": "",
        "realized_revenue_yuan": 0.0, "gross_discharge_revenue_yuan": 0.0,
        "inverted_day": False, "incomplete_day": True, "solver_mode": "carry_unchanged",
        "_raw_prices": raw_p, "_chg_prices": chg_p, "_dis_prices": dis_p,
    }


def _normalize_header(text: Any) -> str:
    return re.sub(r"[\s（）()_]+", "", str(text or "")).lower()


def _parse_date(val: Any) -> dt_mod.date | None:
    if isinstance(val, dt_mod.datetime):
        return val.date()
    if isinstance(val, dt_mod.date):
        return val
    if isinstance(val, (int, float)) and val > 20000:
        base = dt_mod.datetime(1899, 12, 30)
        return (base + dt_mod.timedelta(days=float(val))).date()
    text = str(val or "").strip()
    if not text:
        return None
    text = text.split(" ")[0].replace("/", "-").replace(".", "-")
    for fmt in ("%Y-%m-%d", "%Y%m%d"):
        try:
            return dt_mod.datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def _parse_time_minutes(val: Any) -> tuple[int | None, bool]:
    """Return (minutes_from_midnight, is_2400_literal)."""
    if isinstance(val, dt_mod.datetime):
        return val.hour * 60 + val.minute, False
    if isinstance(val, dt_mod.time):
        return val.hour * 60 + val.minute, False
    if isinstance(val, (int, float)) and 0 <= float(val) < 1.0001:
        total_min = int(round(float(val) * 1440))
        if total_min == 1440:
            return 1440, True
        return total_min % 1440, False
    text = str(val or "").strip()
    if not text:
        return None, False
    if " " in text and re.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}\s+", text):
        text = text.split()[-1]
    m = re.match(r"^(\d{1,2}):(\d{2})(?::(\d{2}))?$", text)
    if not m:
        return None, False
    hh, mm = int(m.group(1)), int(m.group(2))
    if hh == 24 and mm == 0:
        return 1440, True
    if 0 <= hh <= 23 and 0 <= mm <= 59:
        return hh * 60 + mm, False
    return None, False


def _parse_float(val: Any) -> float | None:
    if val is None or val == "" or isinstance(val, bool):
        return None
    try:
        num = float(str(val).replace(",", "").strip())
        return num if math.isfinite(num) else None
    except ValueError:
        return None


def _detect_columns(headers: list[Any]) -> dict[str, int]:
    norm = [_normalize_header(h) for h in headers]
    mapping: dict[str, int] = {}
    for idx, h in enumerate(norm):
        if "node" not in mapping and any(k in h for k in ("节点名称", "节点", "站点", "node")):
            mapping["node"] = idx
        elif "date" not in mapping and any(k in h for k in ("日期", "交易日", "date")):
            mapping["date"] = idx
        elif "time" not in mapping and any(k in h for k in ("时点", "时间", "时段", "time", "slot")):
            mapping["time"] = idx
        elif "da" not in mapping and ("日前" in h or h.startswith("da")):
            mapping["da"] = idx
        elif "rt" not in mapping and ("实时" in h or h.startswith("rt")):
            mapping["rt"] = idx
    if "rt" not in mapping and "da" not in mapping:
        for idx, h in enumerate(norm):
            if any(k in h for k in ("节点电价", "电价", "价格", "price")) and "阻塞" not in h and "电能量" not in h:
                mapping["single"] = idx
                break
        if "single" not in mapping:
            for idx, h in enumerate(norm):
                if "电价" in h or "price" in h:
                    mapping["single"] = idx
                    break
    return mapping


def _read_raw_tables(input_path: Path) -> list[tuple[str, list[Any], list[tuple[Any, ...]]]]:
    suffix = input_path.suffix.lower()
    tables: list[tuple[str, list[Any], list[tuple[Any, ...]]]] = []
    if suffix in {".xlsx", ".xlsm"}:
        import openpyxl

        wb = openpyxl.load_workbook(input_path, read_only=True, data_only=True)
        try:
            for name in wb.sheetnames:
                ws = wb[name]
                rows_iter = ws.iter_rows(values_only=True)
                header = next(rows_iter, None)
                if not header:
                    continue
                rows = [r for r in rows_iter if r and any(v is not None for v in r)]
                if rows:
                    tables.append((name, list(header), rows))
        finally:
            wb.close()
    elif suffix == ".xls":
        import xlrd

        book = xlrd.open_workbook(str(input_path))
        for sheet in book.sheets():
            if sheet.nrows < 2:
                continue
            header = sheet.row_values(0)
            rows = [tuple(sheet.row_values(r)) for r in range(1, sheet.nrows)]
            tables.append((sheet.name, header, rows))
    elif suffix == ".csv":
        raw_bytes = input_path.read_bytes()
        text = None
        for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
            try:
                text = raw_bytes.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            text = raw_bytes.decode("utf-8", errors="replace")
        reader = list(csv.reader(text.splitlines()))
        if len(reader) >= 2:
            tables.append((input_path.stem, reader[0], [tuple(r) for r in reader[1:] if any(r)]))
    else:
        raise ValueError(f"不支持的输入文件格式：{input_path.suffix}")
    return tables


def _is_generic_sheet_name(name: str) -> bool:
    return bool(re.match(r"^(sheet\d*|实时.*|日前.*|节点电价.*|\d{4}[-/]\d{1,2}[-/]\d{1,2})$", name.strip(), re.I))


def load_normalized_prices(
    input_path: Path,
    requested_node: str | None,
    unit_mode: str,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    tables = _read_raw_tables(input_path)
    if not tables:
        raise ValueError("输入文件未解析出任何有效电价表")

    records_by_node: dict[str, list[dict[str, Any]]] = defaultdict(list)
    header_unit_hint: str | None = None

    for sheet_name, header, rows in tables:
        cols = _detect_columns(header)
        if "date" not in cols or "time" not in cols:
            continue
        for h in header:
            hs = str(h or "").lower()
            if "元/kwh" in hs or "元/千瓦时" in hs:
                header_unit_hint = "yuan_per_kwh"
            elif "元/mwh" in hs or "元/兆瓦时" in hs:
                header_unit_hint = header_unit_hint or "yuan_per_mwh"

        has_node_col = "node" in cols
        default_node = sheet_name if not _is_generic_sheet_name(sheet_name) else input_path.stem
        for row in rows:
            d_val = _parse_date(row[cols["date"]]) if cols["date"] < len(row) else None
            t_min, is_2400 = _parse_time_minutes(row[cols["time"]]) if cols["time"] < len(row) else (None, False)
            if d_val is None or t_min is None:
                continue
            node_name = str(row[cols["node"]]).strip() if (has_node_col and cols["node"] < len(row) and row[cols["node"]]) else default_node
            da_p = _parse_float(row[cols["da"]]) if ("da" in cols and cols["da"] < len(row)) else None
            rt_p = _parse_float(row[cols["rt"]]) if ("rt" in cols and cols["rt"] < len(row)) else None
            if "single" in cols and cols["single"] < len(row):
                sp = _parse_float(row[cols["single"]])
                h_txt = str(header[cols["single"]] or "") + sheet_name
                if "日前" in h_txt or "DA" in h_txt.upper():
                    da_p = sp
                else:
                    rt_p = sp
            if da_p is None and rt_p is None:
                continue
            records_by_node[node_name].append(
                {
                    "date": d_val,
                    "t_min": t_min,
                    "is_2400": is_2400,
                    "da": da_p,
                    "rt": rt_p,
                }
            )

    available_nodes = sorted(records_by_node.keys())
    if not available_nodes:
        raise ValueError("未能从输入文件中识别日期、时点及电价列")

    if requested_node:
        exact = [n for n in available_nodes if n.lower() == requested_node.lower()]
        if len(exact) == 1:
            selected_node = exact[0]
        else:
            partial = [n for n in available_nodes if requested_node.lower() in n.lower()]
            if len(partial) == 1:
                selected_node = partial[0]
            else:
                raise SystemExit(f"节点匹配失败（--node={requested_node}），可用节点：{', '.join(available_nodes)}")
    elif len(available_nodes) > 1:
        raise SystemExit(f"检测到多个节点，请通过 --node 指定其中之一：{', '.join(available_nodes)}")
    else:
        selected_node = available_nodes[0]

    raw_recs = records_by_node[selected_node]

    # Detect interval-ending vs interval-starting timestamps
    has_2400 = any(r["is_2400"] for r in raw_recs)
    has_0000 = any(r["t_min"] == 0 and not r["is_2400"] for r in raw_recs)
    has_0015 = any(r["t_min"] == 15 for r in raw_recs)
    first_date = min(r["date"] for r in raw_recs)
    first_day_times = {r["t_min"] for r in raw_recs if r["date"] == first_date and not r["is_2400"]}
    rollover_0000 = has_0000 and has_0015 and (0 not in first_day_times)
    interval_ending = has_2400 or rollover_0000

    # Group slots by calendar date; detect hourly (24-pt) vs 15-min (96-pt)
    non_zero_minutes = {r["t_min"] % 60 for r in raw_recs}
    is_hourly = non_zero_minutes == {0} and len(raw_recs) / max(1, len({r["date"] for r in raw_recs})) <= 25

    slot_map: dict[tuple[dt_mod.date, int], tuple[float | None, float | None]] = {}
    dup_count = 0
    seen_2345_dates: set[dt_mod.date] = set()

    for r in raw_recs:
        d = r["date"]
        t_min = r["t_min"]
        if is_hourly:
            if interval_ending:
                hour_idx = 23 if r["is_2400"] else ((t_min // 60 - 1) if t_min > 0 else 23)
                actual_date = (d - dt_mod.timedelta(days=1)) if (t_min == 0 and not r["is_2400"] and rollover_0000) else d
            else:
                hour_idx = t_min // 60
                actual_date = d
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
            if not (0 <= s_idx < SLOTS_PER_DAY):
                continue
            key = (actual_date, s_idx)
            if key in slot_map:
                dup_count += 1
            slot_map[key] = (r["da"], r["rt"])

    all_dates = sorted({d for d, _ in slot_map})
    min_date, max_date = all_dates[0], all_dates[-1]

    # Unit auto-detection and conversion to yuan/MWh
    all_prices = [p for pair in slot_map.values() for p in pair if p is not None and p != 0.0]
    median_p = float(np.median(np.abs(all_prices))) if all_prices else 0.0
    if unit_mode == "auto":
        detected_unit = header_unit_hint or ("yuan_per_kwh" if 0 < median_p <= 10.0 else "yuan_per_mwh")
    else:
        detected_unit = unit_mode
    scale = 1000.0 if detected_unit == "yuan_per_kwh" else 1.0

    days_data: list[dict[str, Any]] = []
    has_da_any = any(v[0] is not None for v in slot_map.values())
    has_rt_any = any(v[1] is not None for v in slot_map.values())
    da_upsampled = False

    cur = min_date
    while cur <= max_date:
        da_arr: list[float | None] = []
        rt_arr: list[float | None] = []
        for s in range(SLOTS_PER_DAY):
            da_v, rt_v = slot_map.get((cur, s), (None, None))
            da_arr.append(da_v * scale if da_v is not None else None)
            rt_arr.append(rt_v * scale if rt_v is not None else None)

        # Handle case where DA is hourly inside a 96-slot RT dataset
        da_non_null = [i for i, v in enumerate(da_arr) if v is not None]
        if has_da_any and len(da_non_null) == 24 and all(i % 4 == 0 for i in da_non_null):
            da_upsampled = True
            for h in range(24):
                v = da_arr[h * 4]
                for k in range(1, 4):
                    da_arr[h * 4 + k] = v

        da_complete = has_da_any and all(v is not None for v in da_arr)
        rt_complete = has_rt_any and all(v is not None for v in rt_arr)
        is_complete = (da_complete if has_da_any else True) and (rt_complete if has_rt_any else True)
        days_data.append(
            {
                "date": cur.isoformat(),
                "da": np.array([v if v is not None else 0.0 for v in da_arr], dtype=float) if has_da_any else None,
                "rt": np.array([v if v is not None else 0.0 for v in rt_arr], dtype=float) if has_rt_any else None,
                "incomplete": not is_complete,
            }
        )
        cur += dt_mod.timedelta(days=1)

    if is_hourly and has_da_any:
        da_upsampled = True

    quality = {
        "node": selected_node,
        "available_nodes": available_nodes,
        "date_start": min_date.isoformat(),
        "date_end": max_date.isoformat(),
        "calendar_days": len(days_data),
        "valid_complete_days": sum(1 for d in days_data if not d["incomplete"]),
        "incomplete_days": [d["date"] for d in days_data if d["incomplete"]],
        "duplicate_slots_removed": dup_count,
        "has_da": has_da_any,
        "has_rt": has_rt_any,
        "interval_ending_normalized": interval_ending,
        "da_upsampled_from_hourly": da_upsampled,
        "detected_unit": detected_unit,
        "unit_scale_to_mwh": scale,
    }
    return quality, days_data


def _effective_prices(
    raw_prices: np.ndarray,
    params: dict[str, Any],
) -> tuple[np.ndarray, np.ndarray]:
    loss_rate = params.get("charge_loss_rate", 0.0)
    chg_surcharge = params.get("charge_surcharge", 0.0)
    dis_adder = params.get("discharge_adder", 0.0)
    return raw_prices * (1.0 + loss_rate) + chg_surcharge, raw_prices + dis_adder


def _solve_day_lp(
    chg_prices: np.ndarray,
    dis_prices: np.ndarray,
    e_start: float,
    p_max: float,
    e_max: float,
    eta_c: float,
    eta_d: float,
    max_daily_cycles: float,
    c_deg: float,
    v_term: float,
    daily_reset: bool,
    force_exact_one_cycle: bool = False,
    fixed_e_end: float | None = None,
    force_milp: bool = False,
) -> tuple[np.ndarray, np.ndarray, str]:
    try:
        from scipy.optimize import Bounds, LinearConstraint, linprog, milp
        has_scipy = True
    except ImportError:
        has_scipy = False

    if not has_scipy:
        return _numpy_dp_fallback(
            chg_prices,
            dis_prices,
            e_start,
            p_max,
            e_max,
            eta_c,
            eta_d,
            max_daily_cycles,
            c_deg,
            v_term,
            daily_reset,
            force_exact_one_cycle=force_exact_one_cycle,
            fixed_e_end=fixed_e_end,
        )

    n = SLOTS_PER_DAY
    tri = np.tril(np.ones((n, n), dtype=float))
    a_soc = np.hstack([tri * (DT_HOURS * eta_c), -tri * (DT_HOURS / eta_d)])
    b_soc_hi = np.full(n, e_max - e_start, dtype=float)
    b_soc_lo = np.full(n, e_start, dtype=float)

    a_ub_rows = [a_soc, -a_soc]
    b_ub_parts = [b_soc_hi, b_soc_lo]

    # Battery-side discharge energy cap: sum(p_dis * dt / eta_d) <= max_daily_cycles * e_max
    cyc_row = np.zeros((1, 2 * n), dtype=float)
    cyc_row[0, n:] = DT_HOURS / eta_d
    a_ub_rows.append(cyc_row)
    b_ub_parts.append(np.array([max_daily_cycles * e_max], dtype=float))

    a_eq_rows: list[np.ndarray] = []
    b_eq_vals: list[float] = []
    if fixed_e_end is not None:
        a_eq_rows.append(a_soc[n - 1 : n, :])
        b_eq_vals.append(fixed_e_end - e_start)
    elif daily_reset or force_exact_one_cycle:
        a_eq_rows.append(a_soc[n - 1 : n, :])
        b_eq_vals.append(-e_start)
    if force_exact_one_cycle:
        a_eq_rows.append(cyc_row)
        b_eq_vals.append(e_max)

    a_ub = np.vstack(a_ub_rows)
    b_ub = np.concatenate(b_ub_parts)
    a_eq = np.vstack(a_eq_rows) if a_eq_rows else None
    b_eq = np.array(b_eq_vals, dtype=float) if b_eq_vals else None

    c_chg = (chg_prices - v_term * eta_c) * DT_HOURS
    c_dis = (-dis_prices + c_deg + v_term / eta_d) * DT_HOURS
    c_vec = np.concatenate([c_chg, c_dis])

    p_chg = np.zeros(n)
    p_dis = np.zeros(n)
    need_milp = force_milp
    if not force_milp:
        res = linprog(c_vec, A_ub=a_ub, b_ub=b_ub, A_eq=a_eq, b_eq=b_eq, bounds=(0.0, p_max), method="highs")
        if not res.success:
            return np.zeros(n), np.zeros(n), "highs_lp_infeasible"
        p_chg = np.maximum(0.0, res.x[:n])
        p_dis = np.maximum(0.0, res.x[n:])
        need_milp = bool(np.any((p_chg > 1e-6) & (p_dis > 1e-6)))

    if need_milp:
        c_milp = np.concatenate([c_vec, np.zeros(n, dtype=float)])
        integrality = np.concatenate([np.zeros(2 * n), np.ones(n)])
        lb = np.zeros(3 * n, dtype=float)
        ub = np.concatenate([np.full(2 * n, p_max), np.ones(n)])

        constraints = [
            LinearConstraint(np.hstack([a_soc, np.zeros((n, n))]), -e_start, e_max - e_start),
            LinearConstraint(np.hstack([cyc_row, np.zeros((1, n))]), -np.inf, max_daily_cycles * e_max),
        ]
        eye = np.eye(n, dtype=float)
        z_n = np.zeros((n, n), dtype=float)
        constraints.append(LinearConstraint(np.hstack([eye, z_n, -p_max * eye]), -np.inf, 0.0))
        constraints.append(LinearConstraint(np.hstack([z_n, eye, p_max * eye]), -np.inf, p_max))
        if fixed_e_end is not None:
            constraints.append(LinearConstraint(np.hstack([a_soc[n - 1 : n, :], np.zeros((1, n))]), fixed_e_end - e_start, fixed_e_end - e_start))
        elif daily_reset or force_exact_one_cycle:
            constraints.append(LinearConstraint(np.hstack([a_soc[n - 1 : n, :], np.zeros((1, n))]), -e_start, -e_start))
        if force_exact_one_cycle:
            constraints.append(LinearConstraint(np.hstack([cyc_row, np.zeros((1, n))]), e_max, e_max))

        m_res = milp(c=c_milp, integrality=integrality, bounds=Bounds(lb, ub), constraints=constraints)
        if m_res.success:
            return np.maximum(0.0, m_res.x[:n]), np.maximum(0.0, m_res.x[n : 2 * n]), "highs_milp"
    return p_chg, p_dis, "highs_lp"


def _numpy_dp_fallback(
    chg_prices: np.ndarray,
    dis_prices: np.ndarray,
    e_start: float,
    p_max: float,
    e_max: float,
    eta_c: float,
    eta_d: float,
    max_daily_cycles: float,
    c_deg: float,
    v_term: float,
    daily_reset: bool,
    force_exact_one_cycle: bool = False,
    fixed_e_end: float | None = None,
) -> tuple[np.ndarray, np.ndarray, str]:
    zeros = np.zeros(SLOTS_PER_DAY, dtype=float)
    if e_max <= 1e-9 or p_max <= 1e-9:
        return zeros, zeros, ("numpy_dp_infeasible" if force_exact_one_cycle else "numpy_dp_fallback")

    eff_cycles = 1.0 if force_exact_one_cycle else max(0.0, float(max_daily_cycles))
    phys_max_cycles = (SLOTS_PER_DAY * p_max * DT_HOURS / eta_d) / e_max
    eff_cap_cycles = 1.0 if force_exact_one_cycle else min(eff_cycles, phys_max_cycles)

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

    n_s, n_c = n_soc + 1, cap_steps + 1
    neg_inf = -1e18
    dp = np.full((n_s, n_c), neg_inf, dtype=float)
    actions = np.zeros((SLOTS_PER_DAY, n_s, n_c), dtype=np.int16)
    start_s = int(round(max(0.0, min(e_max, e_start)) / step_e))
    dp[start_s, 0] = 0.0

    max_k_dis = min(max_dis_k, cap_steps)
    for t in range(SLOTS_PER_DAY):
        pc_step = float(chg_prices[t]) * step_e / eta_c
        pd_step = (float(dis_prices[t]) - c_deg) * step_e * eta_d
        dp_next = dp.copy()
        act_t = np.zeros((n_s, n_c), dtype=np.int16)
        for d in range(1, max_chg_k + 1):
            src = dp[: n_s - d, :]
            cand = src - d * pc_step
            better = (src > -1e17) & (cand > dp_next[d:, :])
            if np.any(better):
                dp_next[d:, :] = np.where(better, cand, dp_next[d:, :])
                act_t[d:, :] = np.where(better, d, act_t[d:, :])
        for k in range(1, max_k_dis + 1):
            src = dp[k:, : n_c - k]
            cand = src + k * pd_step
            better = (src > -1e17) & (cand > dp_next[: n_s - k, k:])
            if np.any(better):
                dp_next[: n_s - k, k:] = np.where(better, cand, dp_next[: n_s - k, k:])
                act_t[: n_s - k, k:] = np.where(better, -k, act_t[: n_s - k, k:])
        dp = dp_next
        actions[t] = act_t

    if force_exact_one_cycle:
        if dp[0, n_soc] <= -1e17:
            return zeros, zeros, "numpy_dp_infeasible"
        cur_s, cur_c = 0, n_soc
    elif fixed_e_end is not None:
        end_s = int(round(max(0.0, min(e_max, fixed_e_end)) / step_e))
        if float(np.max(dp[end_s, :])) <= -1e17:
            return zeros, zeros, "numpy_dp_infeasible"
        cur_s, cur_c = end_s, int(np.argmax(dp[end_s, :]))
    elif daily_reset:
        if float(np.max(dp[0, :])) <= -1e17:
            return zeros, zeros, "numpy_dp_infeasible"
        cur_s, cur_c = 0, int(np.argmax(dp[0, :]))
    else:
        scores = dp + (v_term * (np.arange(n_s, dtype=float) * step_e))[:, None]
        flat_idx = int(np.argmax(scores))
        if float(scores.flat[flat_idx]) <= -1e17:
            return zeros, zeros, "numpy_dp_infeasible"
        cur_s, cur_c = divmod(flat_idx, n_c)

    p_chg = np.zeros(SLOTS_PER_DAY, dtype=float)
    p_dis = np.zeros(SLOTS_PER_DAY, dtype=float)
    for t in range(SLOTS_PER_DAY - 1, -1, -1):
        d = int(actions[t, cur_s, cur_c])
        if d > 0:
            p_chg[t] = (d * step_e) / (DT_HOURS * eta_c)
            cur_s -= d
        elif d < 0:
            k = -d
            p_dis[t] = (k * step_e * eta_d) / DT_HOURS
            cur_s += k
            cur_c -= k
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
            ranges.append((start, prev))
            start = prev = idx
    ranges.append((start, prev))

    def fmt(s: int) -> str:
        m = s * 15
        return f"{m // 60:02d}:{m % 60:02d}"

    return "; ".join(f"{fmt(a)}-{fmt(b + 1)}" for a, b in ranges)


def _evaluate_day_metrics(
    date_str: str,
    node: str,
    e_start: float,
    p_chg: np.ndarray,
    p_dis: np.ndarray,
    chg_prices: np.ndarray,
    dis_prices: np.ndarray,
    p_max: float,
    e_max: float,
    eta_c: float,
    eta_d: float,
    c_deg: float,
    mode: str,
    raw_prices: np.ndarray,
    params: dict[str, Any],
) -> tuple[dict[str, Any], float, int]:
    soc_cur = e_start
    violations = 0
    for t in range(SLOTS_PER_DAY):
        if p_dis[t] * DT_HOURS > soc_cur * eta_d + 1e-5:
            violations += 1
        soc_cur = soc_cur + p_chg[t] * DT_HOURS * eta_c - p_dis[t] * DT_HOURS / eta_d
        if soc_cur < -1e-5 or soc_cur > e_max + 1e-5:
            violations += 1
    soc_end = max(0.0, min(e_max, soc_cur))

    chg_mwh = float(np.sum(p_chg) * DT_HOURS)
    dis_mwh = float(np.sum(p_dis) * DT_HOURS)
    gross_dis_rev = float(np.sum(dis_prices * p_dis) * DT_HOURS)
    realized_rev = float(np.sum((dis_prices * p_dis - chg_prices * p_chg - c_deg * p_dis) * DT_HOURS))

    # Inverted/skipped day: optimal dispatch skipped cycling on this day (zero charge & zero discharge)
    is_inverted = (chg_mwh < 1e-6) and (dis_mwh < 1e-6)

    row = {
        "date": date_str,
        "node": node,
        "soc_start_mwh": round(e_start, 4),
        "soc_end_mwh": round(soc_end, 4),
        "charge_mwh": round(chg_mwh, 4),
        "discharge_mwh": round(dis_mwh, 4),
        "charge_windows": _slots_to_windows(p_chg),
        "discharge_windows": _slots_to_windows(p_dis),
        "realized_revenue_yuan": round(realized_rev, 2),
        "gross_discharge_revenue_yuan": round(gross_dis_rev, 2),
        "inverted_day": is_inverted,
        "incomplete_day": False,
        "solver_mode": mode,
        "_raw_prices": raw_prices,
        "_chg_prices": chg_prices,
        "_dis_prices": dis_prices,
    }
    return row, soc_end, violations


def run_series_dispatch(
    days_data: list[dict[str, Any]],
    price_key: str,
    node: str,
    params: dict[str, Any],
) -> dict[str, Any]:
    t0 = time.perf_counter()
    p_max = params["power_mw"]
    e_max = params["energy_mwh"] * params["dod"]
    eta_c = params["eta_c"]
    eta_d = params["eta_d"]
    c_deg = params["degradation_cost"]
    max_cycles = params["max_daily_cycles"]
    daily_reset = params["horizon"] == "daily_reset"
    use_morning_term = (params["horizon"] == "continuous_rolling") and (params["terminal_value"] == "persistent_morning")

    e_soc = 0.0
    total_rev = 0.0
    total_gross_dis = 0.0
    milp_days = 0
    dp_fallback_used = False
    cycle_cap_unenforced = False
    cycle_cap_violations = 0
    schedule: list[dict[str, Any]] = []
    soc_violations = 0
    inverted_dates: set[str] = set()

    num_days = len(days_data)
    for idx, day in enumerate(days_data):
        raw_prices = day[price_key]
        chg_prices, dis_prices = _effective_prices(raw_prices, params)
        if day["incomplete"]:
            schedule.append(_incomplete_row(day["date"], node, e_soc, raw_prices, chg_prices, dis_prices))
            continue

        v_term = 0.0
        if use_morning_term and idx < num_days - 1:
            v_term = eta_d * float(np.min(dis_prices[24:36]))

        p_chg, p_dis, mode = _solve_day_lp(
            chg_prices, dis_prices, e_soc, p_max, e_max, eta_c, eta_d, max_cycles, c_deg, v_term, daily_reset
        )
        if mode == "highs_milp":
            milp_days += 1
        elif mode.startswith("numpy_dp"):
            dp_fallback_used = True
            if mode == "numpy_dp_cycle_cap_unenforced":
                cycle_cap_unenforced = True

        bat_dis_mwh = float(np.sum(p_dis) * DT_HOURS / eta_d)
        if bat_dis_mwh > max_cycles * e_max + 1e-4:
            cycle_cap_violations += 1
            cycle_cap_unenforced = True

        row, soc_end, viol = _evaluate_day_metrics(
            day["date"], node, e_soc, p_chg, p_dis, chg_prices, dis_prices, p_max, e_max, eta_c, eta_d, c_deg, mode, raw_prices, params
        )
        soc_violations += viol
        if row["inverted_day"]:
            inverted_dates.add(day["date"])
        total_rev += row["realized_revenue_yuan"]
        total_gross_dis += row["gross_discharge_revenue_yuan"]
        schedule.append(row)
        e_soc = soc_end

    return {
        "total_revenue_yuan": total_rev,
        "total_gross_discharge_yuan": total_gross_dis,
        "residual_energy_mwh": round(e_soc, 4),
        "milp_days_count": milp_days,
        "soc_violations": soc_violations,
        "cycle_cap_violations": cycle_cap_violations,
        "inverted_days_count": len(inverted_dates),
        "solver": "numpy_dp_fallback" if dp_fallback_used else "scipy_highs",
        "cycle_cap_unenforced": cycle_cap_unenforced,
        "solve_seconds": round(time.perf_counter() - t0, 4),
        "schedule": schedule,
    }


def run_full_horizon_rt(
    days_data: list[dict[str, Any]],
    node: str,
    params: dict[str, Any],
) -> dict[str, Any]:
    """Single full-horizon sparse HiGHS LP for non-causal RT upper bound."""
    if params["horizon"] == "daily_reset":
        return run_series_dispatch(days_data, "rt", node, params)

    try:
        from scipy import sparse
        from scipy.optimize import linprog
    except ImportError:
        return run_series_dispatch(days_data, "rt", node, params)

    t0 = time.perf_counter()
    p_max = params["power_mw"]
    e_max = params["energy_mwh"] * params["dod"]
    eta_c = params["eta_c"]
    eta_d = params["eta_d"]
    c_deg = params["degradation_cost"]
    max_cycles = params["max_daily_cycles"]

    complete_indices = [i for i, d in enumerate(days_data) if not d["incomplete"]]
    n_comp = len(complete_indices)
    if n_comp == 0:
        return run_series_dispatch(days_data, "rt", node, params)

    n_slots = n_comp * SLOTS_PER_DAY
    chg_all = np.concatenate([_effective_prices(days_data[i]["rt"], params)[0] for i in complete_indices])
    dis_all = np.concatenate([_effective_prices(days_data[i]["rt"], params)[1] for i in complete_indices])

    # Variables: [p_chg (n_slots), p_dis (n_slots), E (n_slots)]
    c_vec = np.concatenate([chg_all * DT_HOURS, (-dis_all + c_deg) * DT_HOURS, np.zeros(n_slots, dtype=float)])

    # Equality: E_t - E_{t-1} - dt*eta_c*p_chg_t + (dt/eta_d)*p_dis_t = 0
    t_idx = np.arange(n_slots, dtype=np.int32)
    eq_rows = np.concatenate([t_idx, t_idx, t_idx, t_idx[1:]])
    eq_cols = np.concatenate([t_idx, n_slots + t_idx, 2 * n_slots + t_idx, 2 * n_slots + t_idx[:-1]])
    eq_data = np.concatenate(
        [
            np.full(n_slots, -DT_HOURS * eta_c),
            np.full(n_slots, DT_HOURS / eta_d),
            np.ones(n_slots),
            np.full(n_slots - 1, -1.0),
        ]
    )
    a_eq = sparse.csc_matrix((eq_data, (eq_rows, eq_cols)), shape=(n_slots, 3 * n_slots))
    b_eq = np.zeros(n_slots, dtype=float)

    # Inequality: per-day battery-side discharge cycle cap
    ub_rows = np.repeat(np.arange(n_comp, dtype=np.int32), SLOTS_PER_DAY)
    ub_cols = n_slots + t_idx
    ub_data = np.full(n_slots, DT_HOURS / eta_d)
    a_ub = sparse.csc_matrix((ub_data, (ub_rows, ub_cols)), shape=(n_comp, 3 * n_slots))
    b_ub = np.full(n_comp, max_cycles * e_max, dtype=float)

    bounds = [(0.0, p_max)] * (2 * n_slots) + [(0.0, e_max)] * n_slots
    res = linprog(c_vec, A_ub=a_ub, b_ub=b_ub, A_eq=a_eq, b_eq=b_eq, bounds=bounds, method="highs")
    if not res.success:
        return run_series_dispatch(days_data, "rt", node, params)

    p_chg_all = np.maximum(0.0, res.x[:n_slots])
    p_dis_all = np.maximum(0.0, res.x[n_slots : 2 * n_slots])
    e_all = np.clip(res.x[2 * n_slots :], 0.0, e_max)

    comp_map = {orig_idx: comp_pos for comp_pos, orig_idx in enumerate(complete_indices)}
    e_soc = 0.0
    total_rev = 0.0
    total_gross_dis = 0.0
    milp_days = 0
    soc_violations = 0
    inverted_dates: set[str] = set()
    schedule: list[dict[str, Any]] = []

    for orig_idx, day in enumerate(days_data):
        raw_prices = day["rt"]
        chg_prices, dis_prices = _effective_prices(raw_prices, params)
        if day["incomplete"]:
            schedule.append(_incomplete_row(day["date"], node, e_soc, raw_prices, chg_prices, dis_prices))
            continue

        k = comp_map[orig_idx]
        sl = slice(k * SLOTS_PER_DAY, (k + 1) * SLOTS_PER_DAY)
        p_chg = p_chg_all[sl].copy()
        p_dis = p_dis_all[sl].copy()
        target_e_end = float(e_all[(k + 1) * SLOTS_PER_DAY - 1])
        mode = "highs_sparse_lp"

        if np.any((p_chg > 1e-6) & (p_dis > 1e-6)):
            p_chg, p_dis, mode = _solve_day_lp(
                chg_prices,
                dis_prices,
                e_soc,
                p_max,
                e_max,
                eta_c,
                eta_d,
                max_cycles,
                c_deg,
                0.0,
                False,
                fixed_e_end=target_e_end,
                force_milp=True,
            )
            if mode == "highs_milp":
                milp_days += 1

        row, soc_end, viol = _evaluate_day_metrics(
            day["date"], node, e_soc, p_chg, p_dis, chg_prices, dis_prices, p_max, e_max, eta_c, eta_d, c_deg, mode, raw_prices, params
        )
        soc_violations += viol
        if row["inverted_day"]:
            inverted_dates.add(day["date"])
        total_rev += row["realized_revenue_yuan"]
        total_gross_dis += row["gross_discharge_revenue_yuan"]
        schedule.append(row)
        e_soc = soc_end

    return {
        "total_revenue_yuan": total_rev,
        "total_gross_discharge_yuan": total_gross_dis,
        "residual_energy_mwh": round(e_soc, 4),
        "milp_days_count": milp_days,
        "soc_violations": soc_violations,
        "cycle_cap_violations": 0,
        "inverted_days_count": len(inverted_dates),
        "solver": "scipy_highs_sparse",
        "cycle_cap_unenforced": False,
        "solve_seconds": round(time.perf_counter() - t0, 4),
        "schedule": schedule,
    }


def compute_stress_a(base_run: dict[str, Any], params: dict[str, Any]) -> tuple[float, float, bool, str]:
    p_max = params["power_mw"]
    e_max = params["energy_mwh"] * params["dod"]
    eta_c = params["eta_c"]
    eta_d = params["eta_d"]
    c_deg = params["degradation_cost"]
    frac = params["stress_passive_fraction"]

    stress_total = 0.0
    stress_gross = 0.0
    tol = max(1e-2, 1e-3 * e_max)
    for row in base_run["schedule"]:
        if row["incomplete_day"]:
            continue
        if not row["inverted_day"]:
            stress_total += row["realized_revenue_yuan"]
            stress_gross += row["gross_discharge_revenue_yuan"]
            continue
        chg_prices = row["_chg_prices"]
        dis_prices = row["_dis_prices"]
        p_chg, p_dis, mode = _solve_day_lp(
            chg_prices, dis_prices, 0.0, p_max, e_max, eta_c, eta_d, 1.0, c_deg, 0.0, True, force_exact_one_cycle=True
        )
        bat_dis = float(np.sum(p_dis) * DT_HOURS / eta_d)
        if mode.endswith("infeasible") or mode.endswith("unenforced") or abs(bat_dis - e_max) > tol:
            return 0.0, 0.0, False, f"倒挂日（{row['date']}）无法满足被动完整单循环约束（solver={mode}，电池侧放电={bat_dis:.2f} vs 目标={e_max:.2f} MWh）。"
        passive_rev = float(np.sum((dis_prices * p_dis - chg_prices * p_chg - c_deg * p_dis) * DT_HOURS))
        passive_gross = float(np.sum(dis_prices * p_dis * DT_HOURS))
        stress_total += frac * passive_rev
        stress_gross += frac * passive_gross
    return stress_total, stress_gross, True, ""


def run_backtest(
    input_path: Path,
    out_dir: Path,
    node: str | None = None,
    power_mw: float = 100.0,
    energy_mwh: float = 200.0,
    rte: float = 0.85,
    eta_c: float | None = None,
    eta_d: float | None = None,
    dod: float = 0.90,
    annual_days: float = 330.0,
    max_daily_cycles: float = 2.0,
    degradation_cost: float = 0.0,
    horizon: str = "continuous_rolling",
    terminal_value: str = "persistent_morning",
    unit: str = "auto",
    stress_passive_fraction: float = 1.0,
    assessment_rate: float = 0.02,
    assessment_basis: str = "net_revenue",
    charge_loss_rate: float = 0.0,
    charge_surcharge: float = 0.0,
    discharge_adder: float = 0.0,
) -> dict[str, Any]:
    eta_c_eff = eta_c if eta_c is not None else math.sqrt(rte)
    eta_d_eff = eta_d if eta_d is not None else math.sqrt(rte)
    params = {
        "node": node or "",
        "power_mw": power_mw,
        "energy_mwh": energy_mwh,
        "usable_energy_mwh": round(energy_mwh * dod, 4),
        "rte": rte,
        "eta_c": round(eta_c_eff, 6),
        "eta_d": round(eta_d_eff, 6),
        "dod": dod,
        "annual_days": annual_days,
        "max_daily_cycles": max_daily_cycles,
        "degradation_cost": degradation_cost,
        "horizon": horizon,
        "terminal_value": terminal_value,
        "stress_passive_fraction": stress_passive_fraction,
        "assessment_rate": assessment_rate,
        "assessment_basis": assessment_basis,
        "charge_loss_rate": charge_loss_rate,
        "charge_surcharge": charge_surcharge,
        "discharge_adder": discharge_adder,
        "stress_formula": "inverted_day: forced chronological 1-cycle (E_t in [0, E_max], E_95=0, sum(p_dis*dt/eta_d)=E_max) scaled by stress_passive_fraction; Stress B deducts assessment_rate * assessment_basis",
    }

    quality, days_data = load_normalized_prices(input_path, node, unit)
    params["node"] = quality["node"]
    valid_days = max(1, quality["valid_complete_days"])
    ann_factor = annual_days / valid_days

    da_run = run_series_dispatch(days_data, "da", quality["node"], params) if quality["has_da"] else None
    rt_run = run_full_horizon_rt(days_data, quality["node"], params) if quality["has_rt"] else None

    def to_wan(yuan: float) -> float:
        return round(yuan / 10000.0, 2)

    da_unenforced = bool(da_run and da_run["cycle_cap_unenforced"])
    rt_unenforced = bool(rt_run and rt_run["cycle_cap_unenforced"])
    unenforced_reason = "缺少 scipy 且日循环约束超出 NumPy DP 网格范围，未能执行循环上限，结果标为 N/A。"

    scenarios: dict[str, dict[str, Any]] = {}
    if da_run is not None and not da_unenforced:
        r_da = da_run["total_revenue_yuan"]
        scenarios["da_causal_baseline"] = {
            "label": "日前可执行基准 (DA Baseline)",
            "status": "computed",
            "sample_revenue_yuan": round(r_da, 2),
            "sample_revenue_wan": to_wan(r_da),
            "annual_revenue_wan": to_wan(r_da * ann_factor),
            "residual_energy_mwh": da_run["residual_energy_mwh"],
            "inverted_days_count": da_run["inverted_days_count"],
            "non_causal_upper_bound": False,
        }
    else:
        scenarios["da_causal_baseline"] = {
            "label": "日前可执行基准 (DA Baseline)",
            "status": "N/A",
            "reason": unenforced_reason if da_unenforced else "输入仅含实时电价（RT-only），缺少日前出清电价，无法计算日前因果基准。",
        }

    if da_run is not None and rt_run is not None and not (da_unenforced or rt_unenforced):
        r_da = da_run["total_revenue_yuan"]
        r_rt = rt_run["total_revenue_yuan"]
        delta_pos = max(0.0, r_rt - r_da)
        for frac, key, label in ((0.25, "capture_25pct", "运营捕获率 25%"), (0.50, "capture_50pct", "运营捕获率 50%")):
            r_cap = r_da + frac * delta_pos
            scenarios[key] = {
                "label": label,
                "status": "computed",
                "sample_revenue_yuan": round(r_cap, 2),
                "sample_revenue_wan": to_wan(r_cap),
                "annual_revenue_wan": to_wan(r_cap * ann_factor),
                "non_causal_upper_bound": False,
            }
    else:
        na_reason = unenforced_reason if (da_unenforced or rt_unenforced) else "缺少日前或实时双侧电价，无法计算跨市场捕获率情景。"
        scenarios["capture_25pct"] = {"label": "运营捕获率 25%", "status": "N/A", "reason": na_reason}
        scenarios["capture_50pct"] = {"label": "运营捕获率 50%", "status": "N/A", "reason": na_reason}

    if rt_run is not None and not rt_unenforced:
        r_rt = rt_run["total_revenue_yuan"]
        scenarios["rt_upper_bound"] = {
            "label": "实时理论上限 (RT Upper Bound)",
            "status": "computed",
            "sample_revenue_yuan": round(r_rt, 2),
            "sample_revenue_wan": to_wan(r_rt),
            "annual_revenue_wan": to_wan(r_rt * ann_factor),
            "residual_energy_mwh": rt_run["residual_energy_mwh"],
            "inverted_days_count": rt_run["inverted_days_count"],
            "non_causal_upper_bound": True,
        }
    else:
        scenarios["rt_upper_bound"] = {
            "label": "实时理论上限 (RT Upper Bound)",
            "status": "N/A",
            "reason": unenforced_reason if rt_unenforced else "输入仅含日前电价（DA-only），缺少实时出清电价。",
        }

    anchor_run = da_run if da_run is not None else rt_run
    assert anchor_run is not None
    basis_cn = "净收益" if assessment_basis == "net_revenue" else "放电毛收入"
    if anchor_run["cycle_cap_unenforced"]:
        stress_valid, stress_na_reason = False, unenforced_reason
        stress_a_yuan, stress_a_gross = 0.0, 0.0
    else:
        stress_a_yuan, stress_a_gross, stress_valid, stress_na_reason = compute_stress_a(anchor_run, params)

    if stress_valid:
        basis_val = max(0.0, stress_a_yuan) if assessment_basis == "net_revenue" else max(0.0, stress_a_gross)
        stress_b_yuan = stress_a_yuan - assessment_rate * basis_val
        scenarios["stress_a_passive_inverted"] = {
            "label": f"压力情景 A（倒挂日被动 {stress_passive_fraction:.0%} 调用）", "status": "computed",
            "sample_revenue_yuan": round(stress_a_yuan, 2), "sample_revenue_wan": to_wan(stress_a_yuan),
            "annual_revenue_wan": to_wan(stress_a_yuan * ann_factor),
            "inverted_days_count": anchor_run["inverted_days_count"], "non_causal_upper_bound": anchor_run is rt_run,
        }
        scenarios["stress_b_assessment"] = {
            "label": f"压力情景 B（A 叠加 {assessment_rate:.1%} {basis_cn}考核）", "status": "computed",
            "sample_revenue_yuan": round(stress_b_yuan, 2), "sample_revenue_wan": to_wan(stress_b_yuan),
            "annual_revenue_wan": to_wan(stress_b_yuan * ann_factor), "assessment_rate": assessment_rate,
            "assessment_basis": assessment_basis, "non_causal_upper_bound": anchor_run is rt_run,
        }
    else:
        scenarios["stress_a_passive_inverted"] = {"label": f"压力情景 A（倒挂日被动 {stress_passive_fraction:.0%} 调用）", "status": "N/A", "reason": stress_na_reason}
        scenarios["stress_b_assessment"] = {"label": f"压力情景 B（A 叠加 {assessment_rate:.1%} {basis_cn}考核）", "status": "N/A", "reason": f"依赖压力情景 A：{stress_na_reason}"}

    solver_info = {
        "solver": anchor_run["solver"],
        "da_solver": da_run["solver"] if da_run else None,
        "rt_solver": rt_run["solver"] if rt_run else None,
        "rt_solve_seconds": rt_run["solve_seconds"] if rt_run else 0.0,
        "cycle_cap_unenforced": bool(da_unenforced or rt_unenforced),
        "cycle_cap_violations": (da_run["cycle_cap_violations"] if da_run else 0) + (rt_run["cycle_cap_violations"] if rt_run else 0),
        "milp_days_count": (da_run["milp_days_count"] if da_run else 0) + (rt_run["milp_days_count"] if rt_run else 0),
        "soc_violations": (da_run["soc_violations"] if da_run else 0) + (rt_run["soc_violations"] if rt_run else 0),
    }

    anchors = build_anchors(scenarios, da_run is not None, quality)
    summary: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "engine": "spot_backtest",
        "table_file": "spot.table.md",
        "params": params,
        "data_quality": quality,
        "solver_info": solver_info,
        "scenarios": scenarios,
        "anchors": anchors,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "backtest_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    with (out_dir / "daily_dispatch_schedule.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=DAILY_CSV_HEADER)
        writer.writeheader()
        for row in anchor_run["schedule"]:
            writer.writerow({k: row[k] for k in DAILY_CSV_HEADER})

    table_md = render_spot_table(summary)
    (out_dir / "spot.table.md").write_text(table_md, encoding="utf-8")
    return summary


def build_anchors(scenarios: dict[str, dict[str, Any]], has_da: bool, quality: dict[str, Any]) -> list[dict[str, Any]]:
    anchors: list[dict[str, Any]] = [
        {"key": "valid_complete_days", "value": quality["valid_complete_days"], "unit": "天", "decimals": 0, "display": f"{quality['valid_complete_days']} 天", "section_id": "spot_backtest", "prose": True},
    ]
    headline_keys = {"da_causal_baseline", "stress_b_assessment"} if has_da else {"rt_upper_bound", "stress_b_assessment"}
    for key, sc in scenarios.items():
        if sc.get("status") != "computed":
            continue
        anchors.append({"key": f"{key}_annual_revenue_wan", "value": sc["annual_revenue_wan"], "unit": "万元", "decimals": 2, "display": f"{sc['annual_revenue_wan']:.2f} 万元", "section_id": "spot_backtest", "prose": key in headline_keys})
        anchors.append({"key": f"{key}_sample_revenue_wan", "value": sc["sample_revenue_wan"], "unit": "万元", "decimals": 2, "display": f"{sc['sample_revenue_wan']:.2f} 万元", "section_id": "spot_backtest", "prose": False})
    return anchors


def render_spot_table(summary: dict[str, Any]) -> str:
    p = summary["params"]
    q = summary["data_quality"]
    s_info = summary["solver_info"]
    fallback_tag = "；NumPy离散DP近似（建议安装scipy）" if s_info["solver"] == "numpy_dp_fallback" else ""
    lines = [
        "<!-- engine:spot_backtest -->",
        f"节点：{q['node']}｜功率/容量：{p['power_mw']:.0f} MW / {p['energy_mwh']:.0f} MWh（DoD {p['dod']:.0%}，RTE {p['rte']:.0%}，年化 {p['annual_days']:.0f} 天，模式 {p['horizon']}）｜完整交易日：{q['valid_complete_days']} 天｜求解器：{s_info['solver']}（MILP 防同时充放天数：{s_info['milp_days_count']}，考核 {p['assessment_rate']:.1%} 按 {p['assessment_basis']}{fallback_tag}）",
        "",
        "| 情景 | 状态 | 样本净收益(万元) | 年化净收益(万元) | 说明 |",
        "| :--- | :---: | :---: | :---: | :--- |",
    ]
    for key, sc in summary["scenarios"].items():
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
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--node", type=str, default=None)
    parser.add_argument("--power-mw", type=float, default=100.0)
    parser.add_argument("--energy-mwh", type=float, default=200.0)
    parser.add_argument("--rte", type=float, default=0.85)
    parser.add_argument("--eta-c", type=float, default=None)
    parser.add_argument("--eta-d", type=float, default=None)
    parser.add_argument("--dod", type=float, default=0.90)
    parser.add_argument("--annual-days", type=float, default=330.0)
    parser.add_argument("--max-daily-cycles", type=float, default=2.0)
    parser.add_argument("--degradation-cost", type=float, default=0.0)
    parser.add_argument("--horizon", choices=["continuous_rolling", "daily_reset"], default="continuous_rolling")
    parser.add_argument("--terminal-value", choices=["persistent_morning", "zero"], default="persistent_morning")
    parser.add_argument("--unit", choices=["auto", "yuan_per_mwh", "yuan_per_kwh"], default="auto")
    parser.add_argument("--stress-passive-fraction", type=float, default=1.0)
    parser.add_argument("--assessment-rate", type=float, default=0.02)
    parser.add_argument("--assessment-basis", choices=["net_revenue", "gross_revenue"], default="net_revenue")
    parser.add_argument("--charge-loss-rate", type=float, default=0.0)
    parser.add_argument("--charge-surcharge", type=float, default=0.0)
    parser.add_argument("--discharge-adder", type=float, default=0.0)
    args = parser.parse_args(argv)

    res = run_backtest(
        input_path=args.input, out_dir=args.out_dir, node=args.node, power_mw=args.power_mw,
        energy_mwh=args.energy_mwh, rte=args.rte, eta_c=args.eta_c, eta_d=args.eta_d, dod=args.dod,
        annual_days=args.annual_days, max_daily_cycles=args.max_daily_cycles,
        degradation_cost=args.degradation_cost, horizon=args.horizon, terminal_value=args.terminal_value,
        unit=args.unit, stress_passive_fraction=args.stress_passive_fraction,
        assessment_rate=args.assessment_rate, assessment_basis=args.assessment_basis,
        charge_loss_rate=args.charge_loss_rate, charge_surcharge=args.charge_surcharge,
        discharge_adder=args.discharge_adder,
    )
    print(json.dumps({"engine": "spot_backtest", "node": res["data_quality"]["node"], "valid_complete_days": res["data_quality"]["valid_complete_days"], "solver": res["solver_info"]["solver"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
