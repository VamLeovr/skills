#!/usr/bin/env python3
"""Financial & feasibility Excel workbook fact auditor for lease-project-scan v3."""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any


def _ensure_runtime(required: tuple[str, ...] = ("openpyxl", "xlrd")) -> None:
    try:
        from scripts import _runtime
    except ImportError:
        try:
            import _runtime  # type: ignore[no-redef]
        except ImportError:
            return
    _runtime.ensure_runtime(required)


SCHEMA_VERSION = "workbook_audit.v3"
ERROR_TOKENS = {"#REF!", "#DIV/0!", "#VALUE!", "#NAME?", "#N/A", "#NUM!", "#NULL!"}
UNIT_KEYWORDS = ("MW", "MWh", "kW", "kWh", "兆瓦", "千瓦")
EFF_KEYWORDS = ("效率", "损耗", "耗损", "RTE", "折损", "充放", "衰减", "DOD")
REPLACEMENT_KEYWORDS = ("换电芯", "更换", "电芯替换", "大修", "技改", "电池替换")

LEDGER_HEADER = ["sheet", "cell", "row_label", "formula", "cached_value", "cached_missing", "is_error"]


def _is_error_val(val: Any) -> bool:
    if isinstance(val, str):
        return val.strip().upper() in ERROR_TOKENS
    return False


def _row_label_for(grid: dict[tuple[int, int], Any], row_idx: int, col_idx: int) -> str:
    parts: list[str] = []
    for c in range(1, min(col_idx, 4)):
        v = grid.get((row_idx, c))
        if isinstance(v, str) and v.strip() and not v.strip().startswith("="):
            parts.append(v.strip())
    if not parts and col_idx > 1:
        for c in range(col_idx - 1, 0, -1):
            v = grid.get((row_idx, c))
            if isinstance(v, str) and v.strip() and not v.strip().startswith("="):
                parts.append(v.strip())
                break
    return " | ".join(parts)


def _detect_horizon_years(grid: dict[tuple[int, int], Any], max_row: int, max_col: int) -> tuple[int | None, str]:
    best_len = 0
    best_loc = ""
    # Horizontal integer sequence (e.g. 1..10 or 2025..2034)
    for r in range(1, max_row + 1):
        run: list[tuple[int, int]] = []
        for c in range(1, max_col + 1):
            v = grid.get((r, c))
            if isinstance(v, (int, float)) and not isinstance(v, bool) and float(v).is_integer():
                iv = int(v)
                if not run or iv == run[-1][1] + 1:
                    run.append((c, iv))
                else:
                    if len(run) >= 3 and (run[-1][1] <= 50 or 2020 <= run[0][1] <= 2060):
                        if len(run) > best_len:
                            best_len, best_loc = len(run), f"R{r}"
                    run = [(c, iv)]
            else:
                if len(run) >= 3 and (run[-1][1] <= 50 or 2020 <= run[0][1] <= 2060):
                    if len(run) > best_len:
                        best_len, best_loc = len(run), f"R{r}"
                run = []
        if len(run) >= 3 and (run[-1][1] <= 50 or 2020 <= run[0][1] <= 2060):
            if len(run) > best_len:
                best_len, best_loc = len(run), f"R{r}"

    # Vertical integer sequence (e.g. A26:A35 = 1..10)
    for c in range(1, min(max_col + 1, 5)):
        run_v: list[tuple[int, int]] = []
        for r in range(1, max_row + 1):
            v = grid.get((r, c))
            if isinstance(v, (int, float)) and not isinstance(v, bool) and float(v).is_integer():
                iv = int(v)
                if not run_v or iv == run_v[-1][1] + 1:
                    run_v.append((r, iv))
                else:
                    if len(run_v) >= 3 and (run_v[-1][1] <= 50 or 2020 <= run_v[0][1] <= 2060):
                        if len(run_v) > best_len:
                            best_len, best_loc = len(run_v), f"C{c}"
                    run_v = [(r, iv)]
            else:
                if len(run_v) >= 3 and (run_v[-1][1] <= 50 or 2020 <= run_v[0][1] <= 2060):
                    if len(run_v) > best_len:
                        best_len, best_loc = len(run_v), f"C{c}"
                run_v = []
        if len(run_v) >= 3 and (run_v[-1][1] <= 50 or 2020 <= run_v[0][1] <= 2060):
            if len(run_v) > best_len:
                best_len, best_loc = len(run_v), f"C{c}"

    return (best_len if best_len >= 3 else None), best_loc


def _col_letter(col_idx: int) -> str:
    res = ""
    n = col_idx
    while n > 0:
        n, rem = divmod(n - 1, 26)
        res = chr(65 + rem) + res
    return res


def _audit_openpyxl(input_path: Path) -> dict[str, Any]:
    import openpyxl

    wb_f = openpyxl.load_workbook(input_path, data_only=False)
    wb_v = openpyxl.load_workbook(input_path, data_only=True)
    try:
        sheets_info: list[dict[str, Any]] = []
        hidden_sheets: list[dict[str, Any]] = []
        error_cells: list[dict[str, Any]] = []
        ledger_rows: list[dict[str, Any]] = []
        candidates: list[dict[str, Any]] = []

        total_formulas = 0
        total_missing = 0

        for s_name in wb_f.sheetnames:
            ws_f = wb_f[s_name]
            ws_v = wb_v[s_name]
            state = ws_f.sheet_state
            if state != "visible":
                hidden_sheets.append({"sheet": s_name, "state": state})

            max_r = ws_f.max_row or 0
            max_c = ws_f.max_column or 0
            f_grid: dict[tuple[int, int], Any] = {}
            v_grid: dict[tuple[int, int], Any] = {}
            s_formulas = 0
            s_missing = 0

            for r in range(1, max_r + 1):
                for c in range(1, max_c + 1):
                    fv = ws_f.cell(r, c).value
                    vv = ws_v.cell(r, c).value
                    if fv is not None:
                        f_grid[(r, c)] = fv
                    if vv is not None:
                        v_grid[(r, c)] = vv

                    coord = f"{_col_letter(c)}{r}"
                    err_flag = _is_error_val(vv) or _is_error_val(fv)
                    if err_flag:
                        error_cells.append({"sheet": s_name, "cell": coord, "value": str(vv if _is_error_val(vv) else fv)})

                    if isinstance(fv, str) and fv.startswith("="):
                        s_formulas += 1
                        is_miss = vv is None
                        if is_miss:
                            s_missing += 1
                        ledger_rows.append(
                            {
                                "sheet": s_name,
                                "cell": coord,
                                "row_label": _row_label_for(f_grid, r, c),
                                "formula": fv,
                                "cached_value": "" if vv is None else str(vv),
                                "cached_missing": "true" if is_miss else "false",
                                "is_error": "true" if err_flag else "false",
                            }
                        )

            total_formulas += s_formulas
            total_missing += s_missing
            sheets_info.append(
                {
                    "sheet": s_name,
                    "state": state,
                    "max_row": max_r,
                    "max_col": max_c,
                    "formula_count": s_formulas,
                    "cached_missing_count": s_missing,
                }
            )

            # Candidate 1 & 2: row-level unit_label_candidate and efficiency_chain_candidate
            for r in range(1, max_r + 1):
                row_texts: list[tuple[str, str]] = []
                row_formulas: list[tuple[str, str, Any]] = []
                row_eff_nums: list[tuple[str, float]] = []
                for c in range(1, max_c + 1):
                    fv = f_grid.get((r, c))
                    vv = v_grid.get((r, c))
                    coord = f"{_col_letter(c)}{r}"
                    if isinstance(fv, str):
                        if fv.startswith("="):
                            row_formulas.append((coord, fv, vv))
                        else:
                            row_texts.append((coord, fv))
                    elif isinstance(fv, (int, float)) and not isinstance(fv, bool):
                        if 0.70 <= float(fv) <= 0.999:
                            row_eff_nums.append((coord, float(fv)))

                combined_label = " ".join(t for _, t in row_texts)
                if any(k.lower() in combined_label.lower() for k in UNIT_KEYWORDS) and row_formulas:
                    for coord, formula, cval in row_formulas:
                        if re.search(r"[A-Z]+\d+", formula):
                            candidates.append(
                                {
                                    "candidate_type": "unit_label_candidate",
                                    "status": "candidate",
                                    "sheet": s_name,
                                    "cell": coord,
                                    "label": combined_label[:120],
                                    "formula": formula,
                                    "cached_value": cval,
                                    "note": "含功率/电量单位关键词且存在单元格引用公式，需核对 MW 与 MWh 口径一致性。",
                                }
                            )

                has_eff_kw = any(k.lower() in combined_label.lower() for k in EFF_KEYWORDS)
                has_eff_chain_formula = any(
                    re.search(r"[*/]\s*0?\.[789]\d*|[*/]\s*[A-Z]+\d+", f) for _, f, _ in row_formulas
                )
                if has_eff_kw and (row_eff_nums or row_formulas):
                    candidates.append(
                        {
                            "candidate_type": "efficiency_chain_candidate",
                            "status": "candidate",
                            "sheet": s_name,
                            "cell": row_formulas[0][0] if row_formulas else row_eff_nums[0][0],
                            "label": combined_label[:120],
                            "values_or_formulas": [f for _, f, _ in row_formulas] or [v for _, v in row_eff_nums],
                            "note": "含效率/损耗关键词与 0.70 - 0.99 乘数或连乘公式，需核对是否存在双重折损。",
                        }
                    )
                elif not has_eff_kw and row_formulas and has_eff_chain_formula and any(
                    re.search(r"\*\s*0?\.[789]\d+", f) for _, f, _ in row_formulas
                ):
                    for coord, formula, cval in row_formulas:
                        if re.search(r"\*\s*0?\.[789]\d+", formula):
                            candidates.append(
                                {
                                    "candidate_type": "efficiency_chain_candidate",
                                    "status": "candidate",
                                    "sheet": s_name,
                                    "cell": coord,
                                    "label": combined_label[:120],
                                    "values_or_formulas": [formula],
                                    "note": "公式含 0.70 - 0.99 折算乘数，需核对衰减/效率链口径。",
                                }
                            )

                # Candidate 4: hardcoded_override_candidate (>=3 formulas in horizontal row broken by numeric constant)
                if len(row_formulas) >= 3:
                    formula_cols = [c for c in range(1, max_c + 1) if isinstance(f_grid.get((r, c)), str) and f_grid[(r, c)].startswith("=")]
                    min_fc, max_fc = min(formula_cols), max(formula_cols)
                    for c in range(min_fc + 1, max_fc):
                        val = f_grid.get((r, c))
                        if isinstance(val, (int, float)) and not isinstance(val, bool):
                            candidates.append(
                                {
                                    "candidate_type": "hardcoded_override_candidate",
                                    "status": "candidate",
                                    "sheet": s_name,
                                    "cell": f"{_col_letter(c)}{r}",
                                    "label": combined_label[:120],
                                    "hardcoded_value": val,
                                    "note": "连续横向公式行中出现硬编码数值常量，需核对是否为人工覆盖。",
                                }
                            )

            # Candidate 3: horizon_length_candidate
            horizon_years, h_loc = _detect_horizon_years(v_grid or f_grid, max_r, max_c)
            repl_hits: list[str] = []
            for (r, c), val in f_grid.items():
                if isinstance(val, str) and not val.startswith("="):
                    for kw in REPLACEMENT_KEYWORDS:
                        if kw in val and kw not in repl_hits:
                            repl_hits.append(kw)
            if horizon_years is not None:
                candidates.append(
                    {
                        "candidate_type": "horizon_length_candidate",
                        "status": "candidate",
                        "sheet": s_name,
                        "cell": h_loc,
                        "horizon_years": horizon_years,
                        "battery_replacement_keywords_found": bool(repl_hits),
                        "matched_replacement_keywords": repl_hits,
                        "note": f"检测到 {horizon_years} 年测算序列；{'发现换电芯/大修关键词' if repl_hits else '未发现换电芯/更换关键词，需结合电芯质保期复核'}。",
                    }
                )

        miss_ratio = round(total_missing / total_formulas, 4) if total_formulas > 0 else 0.0
        return {
            "file_format": input_path.suffix.lower().lstrip("."),
            "xls_formula_limitation": False,
            "formula_count": total_formulas,
            "cached_missing_count": total_missing,
            "cached_missing_ratio": miss_ratio,
            "cached_values_missing": (total_formulas > 0 and miss_ratio > 0.20),
            "hidden_sheets": hidden_sheets,
            "error_cells": error_cells,
            "sheets": sheets_info,
            "candidates": candidates,
            "ledger_rows": ledger_rows,
        }
    finally:
        wb_f.close()
        wb_v.close()


def _audit_xls(input_path: Path) -> dict[str, Any]:
    import xlrd

    book = xlrd.open_workbook(str(input_path))
    sheets_info: list[dict[str, Any]] = []
    hidden_sheets: list[dict[str, Any]] = []
    error_cells: list[dict[str, Any]] = []
    candidates: list[dict[str, Any]] = []

    for sheet in book.sheets():
        state = "visible" if sheet.visibility == 0 else "hidden"
        if state != "visible":
            hidden_sheets.append({"sheet": sheet.name, "state": state})
        grid: dict[tuple[int, int], Any] = {}
        for r in range(sheet.nrows):
            for c in range(sheet.ncols):
                ctype = sheet.cell_type(r, c)
                cval = sheet.cell_value(r, c)
                if ctype == xlrd.XL_CELL_ERROR:
                    err_map = getattr(xlrd, "error_text_from_code", {})
                    err_txt = err_map.get(cval, str(cval)) if isinstance(cval, int) else str(cval)
                    error_cells.append({"sheet": sheet.name, "cell": f"{_col_letter(c + 1)}{r + 1}", "value": err_txt})
                elif cval not in ("", None):
                    grid[(r + 1, c + 1)] = cval
        sheets_info.append({"sheet": sheet.name, "state": state, "max_row": sheet.nrows, "max_col": sheet.ncols, "formula_count": 0, "cached_missing_count": 0})
        horizon_years, h_loc = _detect_horizon_years(grid, sheet.nrows, sheet.ncols)
        if horizon_years is not None:
            repl_hits = [kw for (_, _), v in grid.items() if isinstance(v, str) for kw in REPLACEMENT_KEYWORDS if kw in v]
            candidates.append(
                {
                    "candidate_type": "horizon_length_candidate",
                    "status": "candidate",
                    "sheet": sheet.name,
                    "cell": h_loc,
                    "horizon_years": horizon_years,
                    "battery_replacement_keywords_found": bool(repl_hits),
                    "matched_replacement_keywords": sorted(set(repl_hits)),
                    "note": f"检测到 {horizon_years} 年测算序列（.xls 格式无法解析公式）。",
                }
            )

    return {
        "file_format": "xls",
        "xls_formula_limitation": True,
        "xls_limitation_note": ".xls 二进制格式通过 xlrd 读取，无法直接读取公式表达式，仅完成数值、隐藏工作表、错误单元格及测算年限候选审计。",
        "formula_count": 0,
        "cached_missing_count": 0,
        "cached_missing_ratio": 0.0,
        "cached_values_missing": False,
        "hidden_sheets": hidden_sheets,
        "error_cells": error_cells,
        "sheets": sheets_info,
        "candidates": candidates,
        "ledger_rows": [],
    }


def run_audit(input_path: Path, out_dir: Path) -> dict[str, Any]:
    suffix = input_path.suffix.lower()
    if suffix == ".xls":
        raw = _audit_xls(input_path)
    elif suffix in {".xlsx", ".xlsm"}:
        raw = _audit_openpyxl(input_path)
    else:
        raise ValueError(f"不支持的工作簿格式：{input_path.suffix}")

    error_code_counts: dict[str, int] = {}
    for err in raw.get("error_cells", []):
        code = str(err.get("value") or "").strip().upper() or "UNKNOWN"
        error_code_counts[code] = error_code_counts.get(code, 0) + 1

    ledger_rows = raw.pop("ledger_rows", [])
    anchors = [
        {"key": "workbook_formula_count", "value": raw["formula_count"], "unit": "个", "decimals": 0, "display": f"{raw['formula_count']} 个", "section_id": "feasibility", "prose": True},
        {"key": "workbook_cached_missing_count", "value": raw["cached_missing_count"], "unit": "个", "decimals": 0, "display": f"{raw['cached_missing_count']} 个", "section_id": "feasibility", "prose": False},
        {"key": "workbook_candidate_count", "value": len(raw["candidates"]), "unit": "项", "decimals": 0, "display": f"{len(raw['candidates'])} 项", "section_id": "feasibility", "prose": True},
    ]
    horizon_cands = [c["horizon_years"] for c in raw["candidates"] if c["candidate_type"] == "horizon_length_candidate"]
    if horizon_cands:
        max_h = max(horizon_cands)
        anchors.append({"key": "workbook_horizon_years", "value": max_h, "unit": "年", "decimals": 0, "display": f"{max_h} 年", "section_id": "feasibility", "prose": False})

    result = {
        "schema_version": SCHEMA_VERSION,
        "engine": "workbook_audit",
        "table_file": "workbook.table.md",
        "workbook_name": input_path.name,
        "error_code_counts": error_code_counts,
        **raw,
        "anchors": anchors,
    }

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "workbook_audit.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    with (out_dir / "formula_ledger.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=LEDGER_HEADER)
        writer.writeheader()
        writer.writerows(ledger_rows)

    table_md = render_workbook_table(result)
    (out_dir / "workbook.table.md").write_text(table_md, encoding="utf-8")
    (out_dir / "workbook_audit.md").write_text(render_audit_md(result, table_md), encoding="utf-8")

    if out_dir.parent.name == "modules" and (out_dir.parent.parent / "file_manifest.json").is_file():
        try:
            try:
                from scripts import doc_tool
            except ImportError:
                import doc_tool  # type: ignore[no-redef]
            rec_fn = getattr(doc_tool, "record_executed_module", None)
            if callable(rec_fn):
                rec_fn(out_dir.parent.parent, "feasibility", "ready")
        except Exception:
            pass
    return result


def render_workbook_table(result: dict[str, Any]) -> str:
    lines = [
        "<!-- engine:workbook_audit -->",
        "| 工作簿 | 公式数(个) | 缺失缓存值(个) | 隐藏表(个) | 错误单元格(个) | 审计候选项(项) |",
        "| :--- | :---: | :---: | :---: | :---: | :---: |",
        f"| {result['workbook_name']} | {result['formula_count']} | {result['cached_missing_count']} | {len(result['hidden_sheets'])} | {len(result['error_cells'])} | {len(result['candidates'])} |",
        "<!-- /engine -->",
    ]
    return "\n".join(lines) + "\n"


def render_audit_md(result: dict[str, Any], table_md: str) -> str:
    err_counts = result.get("error_code_counts") or {}
    err_detail = "，".join(f"{k} {v} 个" for k, v in err_counts.items()) if err_counts else "无"
    lines = [
        "# 测算工作簿事实审计摘要",
        "",
        f"- 审计对象：`{result['workbook_name']}`（格式：{result['file_format']}）",
        f"- 识别公式数：{result['formula_count']} 个（缺失缓存值：{result['cached_missing_count']} 个，占比 {result['cached_missing_ratio']:.1%}，缓存缺失标记：{result['cached_values_missing']}）",
        f"- 错误单元格：{len(result['error_cells'])} 个（分码统计：{err_detail}）",
        f"- 审计候选项：{len(result['candidates'])} 项（以下均标记为 `candidate` 候选事实，需结合业务文本复核定性）",
        "",
        table_md.rstrip(),
        "",
        "## 候选项清单",
        "",
    ]
    for c in result["candidates"]:
        lines.append(f"- [{c['candidate_type']}] `{c['sheet']}!{c['cell']}`：{c.get('label', '')} — {c['note']}")
    if result.get("xls_formula_limitation"):
        lines.extend(["", f"> 注意：{result['xls_limitation_note']}"])
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    _ensure_runtime(("openpyxl", "xlrd"))
    parser = argparse.ArgumentParser(description="Audit feasibility/financial Excel workbook formulas and candidates.")
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    args = parser.parse_args(argv)

    res = run_audit(args.input, args.out_dir)
    print(json.dumps({"engine": "workbook_audit", "formula_count": res["formula_count"], "cached_values_missing": res["cached_values_missing"], "candidates_count": len(res["candidates"])}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
