#!/usr/bin/env python3
"""Deterministic financial statement reconciliation engine (G1-G7) and CLI entrypoint."""

from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from reconcile_catalog import (
    BS_CONTROL_KEYS, BS_GROUPS, BS_TOTAL_KEYS, CAS_2019_BS_MEMO_KEYS, CFS_ALL_KEYS, CFS_CONTROL_KEYS, CFS_GROUPS,
    CFS_ITEM_GROUPS, COARSE_UNITS, ENGINE_VERSION, EQ_ADJ_ROWS, EQ_MOVEMENT_ROWS, FIN_IS_COST, FIN_IS_REV, HUNDRED,
    IS_ALL_KEYS, IS_CONTROL_KEYS, IS_GROUPS, ONE, SUPP_STANDARD_ADJ_KEYS, ZERO, AmountCell, InputValidationError,
    calc_tol, diagnose_column_swap, fmt_dec, get_bs_group_items, locate_scale_errors, normalize_scope, pair_tol,
    parse_amount, parse_decimal_raw, parse_iso_date, parse_subtotals_map, resolve_period_id, resolve_unit_factor,
)
from reconcile_credit import run_g5_credit_checks
from reconcile_render import build_summary, enrich_bundle_atomic, write_outputs

DEFAULT_ABS_TOL, DEFAULT_REL_TOL, DEFAULT_ZERO_TOL = Decimal("1000000.00"), Decimal("0.02"), Decimal("500000.00")
TEN_M, FIFTY_M = Decimal("10000000"), Decimal("50000000")

_val = lambda m, k: m[k].value if k in m else None
_z = lambda m, k: m[k].value if k in m else ZERO


def _mk(
    pid: str, scope: str, grp: str, cid: str, name: str, formula: str,
    actual: Optional[Decimal], expected: Optional[Decimal], tol: Optional[Decimal],
    status: str, source: str, notes: str = "", diag: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    diff = (actual - expected) if (actual is not None and expected is not None) else None
    d = dict(diag or {})
    if status == "pass" and diff is not None and abs(diff) > ZERO and tol is not None and abs(diff) <= tol:
        d["rounding_tail"] = True
    return {"period": pid, "scope": scope, "group": grp, "check_id": cid, "check_name": name, "formula": formula, "actual": fmt_dec(actual), "expected": fmt_dec(expected), "difference": fmt_dec(diff), "tolerance": fmt_dec(tol), "status": status, "source": source, "notes": notes, "diagnostics": d}


def _eq(
    checks: List[Dict[str, Any]], pid: str, scope: str, grp: str, cid: str, name: str,
    formula: str, actual: Decimal, expected: Decimal, cells: Sequence[Optional[AmountCell]],
    source: str, notes: str = "", fail_status: str = "fail", diag: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    tol = calc_tol(cells)
    chk = _mk(pid, scope, grp, cid, name, formula, actual, expected, tol, "pass" if abs(actual - expected) <= tol else fail_status, source, notes, diag)
    checks.append(chk)
    return chk


def _parse_map(
    raw: Any, unit: str, sdec: Optional[int], path: str, allowed: Set[str],
    sub_map: Dict[str, Tuple[str, int]], aliases: Dict[str, str], ctrl: Set[str],
    checks: List[Dict[str, Any]], pid: str, scope: str, memo_redir: Optional[Set[str]] = None,
) -> Tuple[Dict[str, AmountCell], Dict[str, AmountCell]]:
    if not isinstance(raw, dict): return {}, {}
    out, redir = {}, {}
    for k, v in raw.items():
        if k in ctrl: continue
        c = parse_amount(v, unit, sdec, f"{path}.{k}")
        if k in aliases:
            canon = aliases[k]
            if canon in raw and parse_decimal_raw(raw[canon], f"{path}.{canon}") is not None and c is not None:
                raise InputValidationError("duplicate_alias_key", f"Both '{k}' and '{canon}' present", f"{path}.{k}")
            if c is not None: out[canon] = c
            continue
        if memo_redir and k in memo_redir:
            if c is not None: redir[k] = c
            continue
        if k not in allowed and k not in sub_map:
            if c is None or c.value == ZERO:
                checks.append(_mk(pid, scope, "G1-A", "G1-MAP-00", f"未映射零值行项({k})", "mapped_key", ZERO if c else None, ZERO, None, "warn", path, f"未映射键 {path}.{k} 为空或零", {"code": "unmapped_zero_line_item", "path": f"{path}.{k}"}))
                continue
            raise InputValidationError("unmapped_line_item", f"Non-zero unmapped key '{k}'={c.value}; add to subtotals_map", f"{path}.{k}")
        if c is not None: out[k] = c
    return out, redir


def _parse_period(
    idx: int, raw_p: Dict[str, Any], def_scope: str, def_unit: str, def_dec: Optional[int],
    checks: List[Dict[str, Any]], gaps: List[Dict[str, Any]],
) -> Dict[str, Any]:
    bp = f"periods[{idx}]"
    as_of_d = parse_iso_date(raw_p.get("as_of"), f"{bp}.as_of")
    ptype = raw_p.get("period_type")
    if ptype not in ("annual", "interim"):
        raise InputValidationError("invalid_period_type", f"Invalid period_type {ptype!r}", f"{bp}.period_type")
    scope, pid = normalize_scope(raw_p.get("scope"), def_scope, f"{bp}.scope"), resolve_period_id(raw_p, def_scope)
    if ptype == "annual" and (as_of_d.month != 12 or as_of_d.day != 31):
        checks.append(_mk(pid, scope, "G2", "G2-FY-00", "非自然年结转日提示", "as_of == 12-31", None, None, None, "warn", bp, f"年报基准日 {as_of_d.isoformat()} 非 12-31", {"code": "non_calendar_fiscal_year_end"}))

    acct_std = raw_p.get("accounting_standard") or "cas_general"
    stmt_fmt = raw_p.get("statement_format") or ("cas_small" if acct_std == "cas_small_enterprise" else "cas_2019")
    sign_conv, is_basis = raw_p.get("sign_convention") or "cas_signed", raw_p.get("is_basis") or "ytd"
    for code, val, allowed, f in (("invalid_accounting_standard", acct_std, ("cas_general", "cas_small_enterprise"), "accounting_standard"), ("invalid_statement_format", stmt_fmt, ("cas_2019", "cas_legacy", "cas_small"), "statement_format"), ("invalid_sign_convention", sign_conv, ("cas_signed", "positive_expense"), "sign_convention"), ("invalid_is_basis", is_basis, ("ytd", "single_quarter"), "is_basis")):
        if val not in allowed: raise InputValidationError(code, f"Unsupported {val!r}", f"{bp}.{f}")
    if (acct_std == "cas_small_enterprise") != (stmt_fmt == "cas_small"):
        raise InputValidationError("format_standard_conflict", f"{acct_std} conflicts with {stmt_fmt}", f"{bp}.statement_format")

    unit = raw_p.get("unit") or def_unit or "yuan"
    ukey, _ = resolve_unit_factor(unit, f"{bp}.unit")
    if ukey in COARSE_UNITS:
        checks.append(_mk(pid, scope, "G1-A", "G1-UNIT-00", "粗粒度单位告警", "unit != yi_yuan", None, None, None, "warn", bp, f"原始单位为 {unit}，容差较大", {"code": "coarse_source_unit"}))
    sdec = raw_p.get("source_decimals") if raw_p.get("source_decimals") is not None else def_dec
    est_vat = parse_decimal_raw(raw_p.get("est_vat_rate"), f"{bp}.est_vat_rate")
    est_vat = Decimal("0.13") if est_vat is None else est_vat

    stmts = raw_p.get("statements") if isinstance(raw_p.get("statements"), dict) else {}
    gdict = lambda k: stmts[k] if isinstance(stmts.get(k), dict) else {}
    bs_r, is_r, cfs_r, supp_r, eq_r = gdict("balance_sheet"), gdict("income_statement"), gdict("cash_flow_statement"), gdict("cash_flow_supplement"), gdict("equity_changes")

    bs_part, cfs_part = bool(bs_r.get("partial_extraction")), bool(cfs_r.get("partial_extraction"))
    for flg, obj, cid_g, nm in ((bs_part, bs_r, "G1-BS-05", "balance_sheet"), (cfs_part, cfs_r, "G1-CFS-00", "cash_flow_statement")):
        if flg:
            if not (isinstance(obj.get("partial_reason"), str) and obj["partial_reason"].strip()):
                raise InputValidationError("missing_partial_reason", f"{nm}.partial_extraction requires partial_reason", f"{bp}.statements.{nm}.partial_reason")
            gaps.append({"period": pid, "check_id": cid_g, "reason": f"partial_extraction: {obj['partial_reason']}"})

    bs_sm = parse_subtotals_map(bs_r.get("subtotals_map"), BS_GROUPS, f"{bp}.bs.subtotals_map")
    is_sm = parse_subtotals_map(is_r.get("subtotals_map"), IS_GROUPS, f"{bp}.is.subtotals_map")
    cfs_sm = parse_subtotals_map(cfs_r.get("subtotals_map"), CFS_GROUPS, f"{bp}.cfs.subtotals_map")

    bs_allowed = set(BS_TOTAL_KEYS).union(*get_bs_group_items(stmt_fmt).values())
    bs_aliases = {"cash_and_equivalents": "monetary_funds", **({"fixed_assets_book_value": "fixed_assets"} if stmt_fmt == "cas_small" else {})}
    m_redir = CAS_2019_BS_MEMO_KEYS if stmt_fmt == "cas_2019" else None
    bs_end, r_end = _parse_map(bs_r.get("ending"), unit, sdec, f"{bp}.statements.balance_sheet.ending", bs_allowed, bs_sm, bs_aliases, BS_CONTROL_KEYS, checks, pid, scope, m_redir)
    bs_open, r_open = _parse_map(bs_r.get("opening"), unit, sdec, f"{bp}.statements.balance_sheet.opening", bs_allowed, bs_sm, bs_aliases, BS_CONTROL_KEYS, checks, pid, scope, m_redir)

    raw_memo = bs_r.get("memo_items") if isinstance(bs_r.get("memo_items"), dict) else {}
    m_end_r, m_open_r = (raw_memo.get("ending") or {}, raw_memo.get("opening") or {}) if ("ending" in raw_memo or "opening" in raw_memo) else (raw_memo, {})
    memo_end, memo_open = {}, {}
    for sn, mr, rd, tgt in (("ending", m_end_r, r_end, memo_end), ("opening", m_open_r, r_open, memo_open)):
        if isinstance(mr, dict):
            for k, v in mr.items():
                c = parse_amount(v, unit, sdec, f"{bp}.bs.memo_items.{sn}.{k}")
                if c is not None:
                    if k in rd: raise InputValidationError("duplicate_memo_key", f"cas_2019 memo key '{k}' in both BS.{sn} and memo_items.{sn}", f"{bp}.bs.memo_items.{sn}.{k}")
                    tgt[k] = c
        tgt.update(rd)

    is_c, _ = _parse_map(is_r, unit, sdec, f"{bp}.statements.income_statement", IS_ALL_KEYS, is_sm, {}, IS_CONTROL_KEYS, checks, pid, scope)
    cfs_c, _ = _parse_map(cfs_r, unit, sdec, f"{bp}.statements.cash_flow_statement", CFS_ALL_KEYS, cfs_sm, {}, CFS_CONTROL_KEYS, checks, pid, scope)

    supp_c, supp_adj = {}, {}
    if supp_r:
        for bk in ("ending_cash_equivalents", "opening_cash_equivalents"):
            if supp_r.get(bk) is not None: raise InputValidationError("ambiguous_supplement_cash_key", f"Forbidden key '{bk}'", f"{bp}.cfs_supp.{bk}")
        for k, v in supp_r.items():
            if k == "adjustments" and isinstance(v, dict):
                supp_adj = {ak: ac for ak, av in v.items() for ac in [parse_amount(av, unit, sdec, f"{bp}.cfs_supp.adjustments.{ak}")] if ac is not None}
            elif k != "adjustments":
                c = parse_amount(v, unit, sdec, f"{bp}.cfs_supp.{k}")
                if c is not None: supp_c[{"ending_cash": "ending_cash_only", "opening_cash": "opening_cash_only"}.get(k, k)] = c
        if "depreciation_fixed_and_rou" in supp_adj and ("depreciation_fixed_assets" in supp_adj or "depreciation_rou" in supp_adj):
            raise InputValidationError("duplicate_depreciation_key", "depreciation_fixed_and_rou conflicts with split keys", f"{bp}.cfs_supp.adjustments")

    eq_matrix, eq_sum = None, {}
    if eq_r:
        eq_sum = {k: c for k, v in eq_r.items() if k != "matrix" for c in [parse_amount(v, unit, sdec, f"{bp}.eq.{k}")] if c is not None}
        if isinstance(eq_r.get("matrix"), dict) and eq_r["matrix"]:
            mx = eq_r["matrix"]
            prow = lambda d, pth: {ck: cc for ck, cv in (d.items() if isinstance(d, dict) else []) for cc in [parse_amount(cv, unit, sdec, f"{pth}.{ck}")] if cc is not None}
            mov_r = mx.get("movements") if isinstance(mx.get("movements"), dict) else {}
            for mrow in mov_r:
                if mrow not in EQ_MOVEMENT_ROWS: raise InputValidationError("unmapped_movement_row", f"Unknown movement row '{mrow}'", f"{bp}.eq.matrix.movements.{mrow}")
            adj_r = mx.get("beginning_adjustments") if isinstance(mx.get("beginning_adjustments"), dict) else {}
            det_r = mx.get("movement_details") if isinstance(mx.get("movement_details"), dict) else {}
            eq_matrix = {
                "prior_year_end": prow(mx.get("prior_year_end"), f"{bp}.eq.prior") if mx.get("prior_year_end") else None,
                "beginning_adjustments": {ak: prow(adj_r[ak], f"{bp}.eq.adj.{ak}") for ak in EQ_ADJ_ROWS if isinstance(adj_r.get(ak), dict)},
                "opening": prow(mx.get("opening"), f"{bp}.eq.open"),
                "movements": {mr: prow(mov_r[mr], f"{bp}.eq.mov.{mr}") for mr in EQ_MOVEMENT_ROWS if isinstance(mov_r.get(mr), dict)},
                "movement_details": {pk: {dk: prow(dv, f"{bp}.eq.det.{pk}.{dk}") for dk, dv in pv.items() if isinstance(dv, dict)} for pk, pv in det_r.items() if isinstance(pv, dict)},
                "ending": prow(mx.get("ending"), f"{bp}.eq.end"),
            }

    notes: List[Dict[str, Any]] = []
    for ni, nr in enumerate(raw_p.get("notes_breakdowns") or []):
        if not isinstance(nr, dict): continue
        nu, nd, npth = nr.get("unit") or unit, nr.get("source_decimals") if nr.get("source_decimals") is not None else sdec, f"{bp}.notes_breakdowns[{ni}]"
        pitems = lambda arr, ap: [{"label": str(it.get("label") or ""), "amount": parse_amount(it.get("amount"), nu, nd, f"{ap}[{ii}].amount"), "restricted": bool(it.get("restricted")), "non_cash_equivalent": bool(it.get("non_cash_equivalent")), "category": it.get("category"), "share_pct": parse_decimal_raw(it.get("share_pct"), f"{ap}[{ii}].share_pct")} for ii, it in enumerate(arr or []) if isinstance(it, dict)]
        notes.append({"note_id": str(nr.get("note_id") or f"NOTE-{ni}"), "target_statement": nr.get("target_statement"), "target_account": "monetary_funds" if nr.get("target_account") == "cash_and_equivalents" else nr.get("target_account"), "note_scope": nr.get("note_scope") or "general_breakdown", "structure": nr.get("structure") or "sum", "gross_balance": parse_amount(nr.get("gross_balance"), nu, nd, f"{npth}.gross_balance"), "components": pitems(nr.get("components"), f"{npth}.components"), "deductions": pitems(nr.get("deductions"), f"{npth}.deductions"), "top5": pitems(nr.get("top5"), f"{npth}.top5"), "source_ref": nr.get("source_ref") or f"note:{nr.get('note_id')}"})

    cr = raw_p.get("contingencies") if isinstance(raw_p.get("contingencies"), dict) else {}
    egc = parse_amount(cr.get("external_guarantee_balance"), unit, sdec, f"{bp}.contingencies.external_guarantee_balance")
    bf_r = raw_p.get("bank_flow_summary") if isinstance(raw_p.get("bank_flow_summary"), dict) else None
    bf = {"as_of": str(bf_r.get("as_of") or "").strip()[:10], "accounts_coverage": bf_r.get("accounts_coverage") or "unknown", "ending_balance_total": parse_amount(bf_r.get("ending_balance_total"), bf_r.get("unit") or unit, None, f"{bp}.bank_flow_summary.ending_balance_total"), "source_ref": bf_r.get("source_ref") or "bank_flow_summary"} if bf_r else None
    return {
        "period_id": pid, "as_of": as_of_d.isoformat(), "as_of_date": as_of_d, "period_type": ptype, "scope": scope,
        "accounting_standard": acct_std, "statement_format": stmt_fmt, "sign_convention": sign_conv, "is_basis": is_basis,
        "est_vat_rate": est_vat, "consolidation_workpaper_provided": bool(raw_p.get("consolidation_workpaper_provided")),
        "group_finance_company": raw_p.get("group_finance_company"), "cash_pooling": raw_p.get("cash_pooling"),
        "restatement": raw_p.get("restatement") if isinstance(raw_p.get("restatement"), dict) else {},
        "bs_partial": bs_part, "cfs_partial": cfs_part, "bs_end": bs_end, "bs_open": bs_open,
        "memo_end": memo_end, "memo_open": memo_open, "bs_sub_map": bs_sm, "is_sub_map": is_sm, "cfs_sub_map": cfs_sm,
        "is": is_c, "cfs": cfs_c, "supp": supp_c, "supp_adj": supp_adj, "eq_matrix": eq_matrix, "eq_summary": eq_sum,
        "notes": notes, "contingencies": {"external_guarantee_balance": egc.value if egc else None, "no_material_contingency_stated": bool(cr.get("no_material_contingency_stated"))},
        "bank_flow": bf, "bs_open_ok": False, "bs03_executed": False, "metrics": {},
    }


def _compute_metrics(p: Dict[str, Any]) -> None:
    bs, memo, is_m, cfs = p["bs_end"], p["memo_end"], p["is"], p["cfs"]
    note_rest = note_rest_scope = note_bank = note_ba = note_d1y = note_fltp = None
    note_rest_cells: List[AmountCell] = []
    for n in p["notes"]:
        ta, comps = n["target_account"], [c for c in n["components"] if c["amount"] is not None]
        if ta == "monetary_funds":
            rc = [c["amount"] for c in comps if c["restricted"] or c["non_cash_equivalent"] or c["category"] in ("restricted_deposit", "accrued_interest")]
            if rc or n["note_scope"] == "cash_and_equivalents_composition":
                note_rest_cells.extend(rc)
                note_rest = (note_rest or ZERO) + sum((c.value for c in rc), ZERO)
                note_rest_scope = "cash_and_equivalents_composition" if n["note_scope"] == "cash_and_equivalents_composition" else (note_rest_scope or n["note_scope"])
            bv = [c["amount"].value for c in comps if c["category"] == "bank_deposit"]
            if bv: note_bank = (note_bank or ZERO) + sum(bv, ZERO)
        elif ta == "notes_payable":
            v = [c["amount"].value for c in comps if c["category"] == "bank_acceptance"]
            if v: note_ba = sum(v, ZERO)
        elif ta == "non_current_liabilities_due_within_1y":
            v = [c["amount"].value for c in comps if c["category"] == "debt_due_within_1y"]
            if v: note_d1y = sum(v, ZERO)
        elif ta == "long_term_payables":
            v = [c["amount"].value for c in comps if c["category"] == "financing_payable"]
            if v: note_fltp = sum(v, ZERO)

    def side_debt(sbs: Dict[str, AmountCell], sm: Dict[str, AmountCell], use_n: bool, force_fb: bool = False) -> Tuple[Optional[Decimal], Optional[Decimal], Optional[Decimal], bool]:
        if not sbs: return None, None, None, False
        d1y = None if force_fb else (note_d1y if (use_n and note_d1y is not None) else _val(sm, "non_current_liabilities_due_within_1y_debt"))
        fb = d1y is None and "non_current_liabilities_due_within_1y" in sbs
        if fb: d1y = sbs["non_current_liabilities_due_within_1y"].value
        fltp = note_fltp if (use_n and note_fltp is not None) else (_val(sm, "financing_long_term_payables") or ZERO)
        sd = _z(sbs, "short_term_borrowings") + (d1y or ZERO) + _z(sbs, "short_term_bonds_payable")
        narrow = sd + _z(sbs, "long_term_borrowings") + _z(sbs, "bonds_payable")
        return sd, narrow, narrow + _z(sbs, "notes_payable") + _z(sbs, "lease_liabilities") + fltp, fb

    sd, narrow_e, broad_e, d1y_fb = side_debt(bs, memo, True)
    _, narrow_o, _, d1y_fb_open = side_debt(p["bs_open"], p["memo_open"], False)
    d1y_aligned = (not d1y_fb) and d1y_fb_open and ("non_current_liabilities_due_within_1y" in bs)
    narrow_aligned_e = side_debt(bs, memo, True, force_fb=True)[1] if d1y_aligned else narrow_e
    rev_b = _val(is_m, "total_operating_revenue")
    if rev_b is None:
        rev_b = (is_m["revenue"].value + sum((_z(is_m, k) for k in FIN_IS_REV), ZERO)) if "revenue" in is_m else ((_z(is_m, "main_operating_revenue") + _z(is_m, "other_operating_revenue")) if ("main_operating_revenue" in is_m or "other_operating_revenue" in is_m) else None)
    op_c = _val(is_m, "operating_cost") if "operating_cost" in is_m else ((_z(is_m, "main_operating_cost") + _z(is_m, "other_operating_cost")) if ("main_operating_cost" in is_m or "other_operating_cost" in is_m) else None)
    p["metrics"] = {
        "note_restricted_and_non_ce": note_rest, "note_rest_scope": note_rest_scope, "note_rest_cells": note_rest_cells,
        "note_bank_deposit": note_bank, "bank_acceptance": note_ba if note_ba is not None else _val(bs, "notes_payable"),
        "short_debt": sd, "fin_narrow_debt": narrow_e, "fin_narrow_debt_open": narrow_o,
        "fin_narrow_debt_aligned_end": narrow_aligned_e, "d1y_aligned_fallback": d1y_aligned,
        "fin_broad_ibd": broad_e, "d1y_fallback": d1y_fb, "rev_base": rev_b, "op_cost": op_c,
        "implied_non_ce": (bs["monetary_funds"].value + _z(memo, "non_bs_cash_equivalents") - cfs["ending_cash_equivalents"].value) if ("monetary_funds" in bs and "ending_cash_equivalents" in cfs) else None,
    }


def _rollup_check(
    checks: List[Dict[str, Any]], pid: str, scope: str, cid: str, name: str, tkey: str,
    sitems: List[Tuple[str, Decimal]], cells: List[AmountCell], tcell: AmountCell, src: str, sub_key: str,
) -> None:
    asum, tol = sum((v for _, v in sitems), ZERO), calc_tol(cells + [tcell])
    diff, diag = asum - tcell.value, {"sub_key": sub_key}
    if abs(diff) > tol:
        h, h10 = locate_scale_errors(sitems, tkey, tcell.value, diff, tol)
        if h: diag["suspected_scale_errors"] = h
        if h10: diag["suspected_10x_accounts"] = h10
    checks.append(_mk(pid, scope, "G1-A", cid, name, f"sum(items) == {tkey}", asum, tcell.value, tol, "pass" if abs(diff) <= tol else "fail", src, "明细子项加总与合计行不平" if abs(diff) > tol else "", diag))


def _run_g1a(p: Dict[str, Any], checks: List[Dict[str, Any]]) -> None:
    pid, scope, fmt, sc = p["period_id"], p["scope"], p["statement_format"], p["sign_convention"]
    bs_groups = get_bs_group_items(fmt)

    for sn, bs, memo in (("ending", p["bs_end"], p["memo_end"]), ("opening", p["bs_open"], p["memo_open"])):
        if not bs: continue
        sfx = "" if sn == "ending" else "(期初)"
        sn_diag = {"sub_key": "opening"} if sn == "opening" else None
        for cid, nm, k1, k2, kt in (("G1-BS-01", "资产总计平衡", "current_assets_total", "non_current_assets_total", "total_assets"), ("G1-BS-02", "负债合计平衡", "current_liabilities_total", "non_current_liabilities_total", "total_liabilities"), ("G1-BS-03", "会计恒等式", "total_liabilities", "total_equity", "total_assets")):
            if k1 in bs and k2 in bs and kt in bs:
                c = _eq(checks, pid, scope, "G1-A", cid, f"{nm}{sfx}", f"{k1}+{k2}=={kt}", bs[k1].value + bs[k2].value, bs[kt].value, [bs[k1], bs[k2], bs[kt]], f"BS.{sn}", diag=sn_diag)
                if cid == "G1-BS-03":
                    if sn == "ending": p["bs03_executed"] = True
                    else: p["bs_open_ok"] = c["status"] == "pass"
                    if "total_liabilities_and_equity" in bs:
                        _eq(checks, pid, scope, "G1-A", "G1-BS-03", f"负债和权益总计{sfx}", "tle == total_assets", bs["total_liabilities_and_equity"].value, bs["total_assets"].value, [bs["total_liabilities_and_equity"], bs["total_assets"]], f"BS.{sn}", diag={"sub_key": f"tle_{sn}"})
            elif sn == "ending" and cid == "G1-BS-01":
                checks.append(_mk(pid, scope, "G1-A", cid, nm, f"{k1}+{k2}=={kt}", None, None, None, "skipped_missing_data", "BS.ending", "missing BS asset totals"))
        if sn == "ending":
            if scope == "parent_standalone": checks.append(_mk(pid, scope, "G1-A", "G1-BS-04", "所有者权益结构", "parent+mi==te", None, None, None, "not_applicable", "BS.ending", "单体不适用"))
            elif all(k in bs for k in ("total_equity", "equity_attributable_to_parent", "minority_interest")):
                _eq(checks, pid, scope, "G1-A", "G1-BS-04", "所有者权益结构", "equity_parent+minority==total_equity", bs["equity_attributable_to_parent"].value + bs["minority_interest"].value, bs["total_equity"].value, [bs["equity_attributable_to_parent"], bs["minority_interest"], bs["total_equity"]], "BS.ending")
        if fmt == "cas_2019" and _z(bs, "foreign_currency_translation_diff") != ZERO and _z(bs, "other_comprehensive_income") != ZERO:
            checks.append(_mk(pid, scope, "G1-A", "G1-BS-05", f"外币折算差额与OCI并存{sfx}", "cas_2019 OCI overlap", _val(bs, "foreign_currency_translation_diff"), ZERO, None, "warn", f"BS.{sn}", "确认未重复列示外币折算差额"))
        if not p["bs_partial"]:
            for gkey, ikeys in bs_groups.items():
                tkey = "total_equity" if (gkey == "equity_attributable_to_parent" and (scope == "parent_standalone" or ("equity_attributable_to_parent" not in bs and _z(bs, "minority_interest") == ZERO))) else gkey
                if tkey not in bs: continue
                sitems = [(ik, -abs(bs[ik].value) if ik in ("less_treasury_stock", "unconfirmed_investment_losses") else bs[ik].value) for ik in ikeys if ik in bs] + [(ck, bs[ck].value * cs) for ck, (cg, cs) in p["bs_sub_map"].items() if ck in bs and (cg == gkey or (cg == "total_equity" and tkey == "total_equity" and gkey == "equity_attributable_to_parent"))]
                if not sitems:
                    if sn == "ending": checks.append(_mk(pid, scope, "G1-A", "G1-BS-05", f"子项加总({tkey})", f"sum=={tkey}", None, bs[tkey].value, None, "skipped_missing_data", f"BS.{sn}", "缺明细子项"))
                    continue
                _rollup_check(checks, pid, scope, "G1-BS-05", f"子项加总({tkey}){sfx}", tkey, sitems, [bs[k] for k, _ in sitems], bs[tkey], f"BS.{sn}", tkey if sn == "ending" else f"{tkey}_opening")
        if "fixed_assets_cost" in memo and "fixed_assets" in bs:
            cost, depr, imp, liq = memo["fixed_assets_cost"], memo.get("accumulated_depreciation"), memo.get("fixed_assets_impairment"), (memo.get("fixed_assets_liquidation") if fmt == "cas_2019" else None)
            _eq(checks, pid, scope, "G1-A", "G1-BS-06", f"固定资产净额{sfx}", "cost-|depr|-|imp|+liq==fixed_assets", cost.value - (abs(depr.value) if depr else ZERO) - (abs(imp.value) if imp else ZERO) + (liq.value if liq else ZERO), bs["fixed_assets"].value, [cost, depr, imp, liq, bs["fixed_assets"]], f"BS.{sn}", diag=sn_diag)
            if "fixed_assets_net_value" in memo:
                _eq(checks, pid, scope, "G1-A", "G1-BS-06", f"固定资产净值{sfx}", "cost-|depr|==net_value", cost.value - (abs(depr.value) if depr else ZERO), memo["fixed_assets_net_value"].value, [cost, depr, memo["fixed_assets_net_value"]], f"BS.{sn}", diag={"sub_key": f"fa_nv_{sn}"})

    # ---- Income Statement ----
    is_m = p["is"]
    if is_m:
        is_sm = p["is_sub_map"]
        ci_c, ai_c = is_m.get("credit_impairment_loss"), is_m.get("asset_impairment_loss")
        imp_exp = -((ci_c.value if ci_c else ZERO) + (ai_c.value if ai_c else ZERO)) if sc == "cas_signed" else ((ci_c.value if ci_c else ZERO) + (ai_c.value if ai_c else ZERO))
        rk_src = ("revenue",) if "revenue" in is_m else ("main_operating_revenue", "other_operating_revenue")
        rev_p = [(k, is_m[k].value) for k in (*rk_src, *FIN_IS_REV) if k in is_m] + [(ck, is_m[ck].value * cs) for ck, (cg, cs) in is_sm.items() if cg == "total_operating_revenue" and ck in is_m]
        ck_src = ("operating_cost",) if "operating_cost" in is_m else ("main_operating_cost", "other_operating_cost")
        cost_p = [(k, is_m[k].value) for k in (*ck_src, *FIN_IS_COST, "taxes_and_surcharges", "selling_expenses", "admin_expenses", "finance_expenses") if k in is_m]
        if fmt == "cas_2019" and "rd_expenses" in is_m: cost_p.append(("rd_expenses", is_m["rd_expenses"].value))
        if fmt == "cas_legacy": cost_p.extend([(k, -is_m[k].value if sc == "cas_signed" else is_m[k].value) for k in ("credit_impairment_loss", "asset_impairment_loss") if k in is_m])
        cost_p.extend([(ck, is_m[ck].value * cs) for ck, (cg, cs) in is_sm.items() if cg == "total_operating_cost" and ck in is_m])
        for tk, nm, pairs in (("total_operating_revenue", "营业总收入小计", rev_p), ("total_operating_cost", "营业总成本小计", cost_p)):
            if tk in is_m:
                if pairs: _rollup_check(checks, pid, scope, "G1-IS-00", nm, tk, pairs, [is_m[k] for k, _ in pairs], is_m[tk], "IS", tk)
                else: checks.append(_mk(pid, scope, "G1-A", "G1-IS-00", nm, f"sum=={tk}", None, is_m[tk].value, None, "skipped_missing_data", "IS", "缺明细子项"))
        use_tot = "total_operating_revenue" in is_m and "total_operating_cost" in is_m
        rev_b = is_m["total_operating_revenue"].value if use_tot else (sum((v for _, v in rev_p), ZERO) if rev_p else None)
        cost_b = is_m["total_operating_cost"].value if use_tot else (sum((v for _, v in cost_p), ZERO) if cost_p else ZERO)
        if rev_b is not None and "operating_profit" in is_m:
            op_cells: List[Optional[AmountCell]] = ([is_m["total_operating_revenue"], is_m["total_operating_cost"]] if use_tot else [is_m[k] for k, _ in rev_p + cost_p]) + [is_m["operating_profit"]]
            op_adj = sum((is_m[ck].value * cs * (1 if cg == "operating_profit_add" else -1) for ck, (cg, cs) in is_sm.items() if ck in is_m and cg in ("operating_profit_add", "operating_profit_sub")), ZERO)
            op_cells.extend([is_m[ck] for ck, (cg, _) in is_sm.items() if ck in is_m and cg in ("operating_profit_add", "operating_profit_sub")])
            if fmt == "cas_small":
                exp_op = rev_b - cost_b + _z(is_m, "investment_income") + op_adj; op_cells.append(is_m.get("investment_income"))
            else:
                add_ks = ("other_income", "investment_income", "net_exposure_hedging_gain", "exchange_gain", "fv_change_gain", "asset_disposal_gain")
                op_cells.extend([is_m.get(k) for k in add_ks] + ([ci_c, ai_c] if fmt == "cas_2019" else []))
                exp_op = rev_b - cost_b + sum((_z(is_m, k) for k in add_ks), ZERO) - (imp_exp if fmt == "cas_2019" else ZERO) + op_adj
            tol, act_op, diag_op = calc_tol(op_cells), is_m["operating_profit"].value, {}
            if abs(exp_op - act_op) > tol and fmt != "cas_small" and (ci_c or ai_c):
                civ, aiv = (ci_c.value if ci_c else ZERO), (ai_c.value if ai_c else ZERO)
                for fc, fa, fks in ((True, False, ["credit_impairment_loss"]), (False, True, ["asset_impairment_loss"]), (True, True, ["credit_impairment_loss", "asset_impairment_loss"])):
                    alt = -((-civ if fc else civ) + (-aiv if fa else aiv)) if sc == "cas_signed" else ((-civ if fc else civ) + (-aiv if fa else aiv))
                    if abs((exp_op - (alt - imp_exp) if (fmt == "cas_2019" or not use_tot) else exp_op) - act_op) <= tol:
                        diag_op = {"code": "suspected_impairment_sign_inversion", "flipped_keys": fks, "hint": "检查 sign_convention 与减值符号"}; break
            checks.append(_mk(pid, scope, "G1-A", "G1-IS-01", "营业利润桥接", "rev-cost+other==operating_profit", exp_op, act_op, tol, "pass" if abs(exp_op - act_op) <= tol else "fail", "IS", diag_op.get("hint", ""), diag_op))
        if "operating_profit" in is_m and "total_profit" in is_m:
            no_adj = sum((is_m[ck].value * cs * (1 if cg == "non_operating_add" else -1) for ck, (cg, cs) in is_sm.items() if ck in is_m and cg in ("non_operating_add", "non_operating_sub")), ZERO)
            _eq(checks, pid, scope, "G1-A", "G1-IS-02", "利润总额勾稽", "op+non_op_inc-non_op_exp==tp", is_m["operating_profit"].value + _z(is_m, "non_operating_income") - _z(is_m, "non_operating_expenses") + no_adj, is_m["total_profit"].value, [is_m["operating_profit"], is_m.get("non_operating_income"), is_m.get("non_operating_expenses"), is_m["total_profit"]] + [is_m[ck] for ck, (cg, _) in is_sm.items() if ck in is_m and cg in ("non_operating_add", "non_operating_sub")], "IS")
        if "total_profit" in is_m and "net_profit" in is_m:
            _eq(checks, pid, scope, "G1-A", "G1-IS-03", "净利润勾稽", "tp-tax==np", is_m["total_profit"].value - _z(is_m, "income_tax_expense"), is_m["net_profit"].value, [is_m["total_profit"], is_m.get("income_tax_expense"), is_m["net_profit"]], "IS")
        if scope == "parent_standalone": checks.append(_mk(pid, scope, "G1-A", "G1-IS-04", "净利润归属拆分", "parent+mi==np", None, None, None, "not_applicable", "IS", "单体不适用"))
        elif all(k in is_m for k in ("net_profit", "net_profit_attributable_to_parent", "minority_profit")):
            _eq(checks, pid, scope, "G1-A", "G1-IS-04", "净利润归属拆分", "np_parent+mi==np", is_m["net_profit_attributable_to_parent"].value + is_m["minority_profit"].value, is_m["net_profit"].value, [is_m["net_profit_attributable_to_parent"], is_m["minority_profit"], is_m["net_profit"]], "IS")
        if all(k in is_m for k in ("net_profit", "net_profit_continuing", "net_profit_discontinued")):
            _eq(checks, pid, scope, "G1-A", "G1-IS-04b", "持续/终止经营净利润", "cont+disc==np", is_m["net_profit_continuing"].value + is_m["net_profit_discontinued"].value, is_m["net_profit"].value, [is_m["net_profit_continuing"], is_m["net_profit_discontinued"], is_m["net_profit"]], "IS")
        if fmt == "cas_small":
            for cid, nm in (("G1-IS-05", "OCI拆分"), ("G1-IS-06", "综合收益总额")): checks.append(_mk(pid, scope, "G1-A", cid, nm, "cas_small", None, None, None, "not_applicable", "IS", "小企业不适用"))
        else:
            if all(k in is_m for k in ("oci_net_of_tax", "oci_attributable_to_parent", "oci_attributable_to_minority")):
                _eq(checks, pid, scope, "G1-A", "G1-IS-05", "OCI归属拆分", "oci_p+oci_m==oci", is_m["oci_attributable_to_parent"].value + is_m["oci_attributable_to_minority"].value, is_m["oci_net_of_tax"].value, [is_m["oci_attributable_to_parent"], is_m["oci_attributable_to_minority"], is_m["oci_net_of_tax"]], "IS")
            if all(k in is_m for k in ("oci_not_reclassified_to_pl", "oci_reclassified_to_pl")):
                ot = is_m.get("oci_attributable_to_parent") if scope == "consolidated" else is_m.get("oci_net_of_tax")
                if ot: _eq(checks, pid, scope, "G1-A", "G1-IS-05", "OCI重分类构成", "not_rc+rc==oci", is_m["oci_not_reclassified_to_pl"].value + is_m["oci_reclassified_to_pl"].value, ot.value, [is_m["oci_not_reclassified_to_pl"], is_m["oci_reclassified_to_pl"], ot], "IS", diag={"sub_key": "oci_reclass"})
            if "total_comprehensive_income" in is_m and "net_profit" in is_m:
                _eq(checks, pid, scope, "G1-A", "G1-IS-06", "综合收益总额", "np+oci==tci", is_m["net_profit"].value + _z(is_m, "oci_net_of_tax"), is_m["total_comprehensive_income"].value, [is_m["net_profit"], is_m.get("oci_net_of_tax"), is_m["total_comprehensive_income"]], "IS")
                if scope == "consolidated":
                    for sk, nm, k1, k2, kt in (("tci_split", "综合收益拆分", "total_ci_attributable_to_parent", "total_ci_attributable_to_minority", "total_comprehensive_income"), ("tci_parent", "归母综合收益", "net_profit_attributable_to_parent", "oci_attributable_to_parent", "total_ci_attributable_to_parent"), ("tci_minority", "少数股东综合收益", "minority_profit", "oci_attributable_to_minority", "total_ci_attributable_to_minority")):
                        if k1 in is_m and kt in is_m and (sk != "tci_split" or k2 in is_m):
                            _eq(checks, pid, scope, "G1-A", "G1-IS-06", nm, f"{k1}+{k2}=={kt}", is_m[k1].value + _z(is_m, k2), is_m[kt].value, [is_m[k1], is_m.get(k2), is_m[kt]], "IS", diag={"sub_key": sk})

    # ---- Cash Flow Statement ----
    cfs = p["cfs"]
    if cfs:
        cfs_sm = p["cfs_sub_map"]
        grp_items = lambda g: [(k, cfs[k].value) for k in CFS_ITEM_GROUPS[g] if k in cfs] + [(ck, cfs[ck].value * cs) for ck, (cg, cs) in cfs_sm.items() if cg == g and ck in cfs]
        if not p["cfs_partial"]:
            if fmt == "cas_small" and not any(g in cfs for g in CFS_ITEM_GROUPS):
                checks.append(_mk(pid, scope, "G1-A", "G1-CFS-00", "现金流小计", "cas_small", None, None, None, "not_applicable", "CFS", "会小企03表无小计行"))
            else:
                for g in CFS_ITEM_GROUPS:
                    if g in cfs and grp_items(g):
                        ps = grp_items(g); _rollup_check(checks, pid, scope, "G1-CFS-00", f"现金流子项加总({g})", g, ps, [cfs[k] for k, _ in ps], cfs[g], "CFS", g)
        for sec, ik, ok_k, nk in (("经营", "operating_inflow", "operating_outflow", "operating_net"), ("投资", "investing_inflow", "investing_outflow", "investing_net"), ("筹资", "financing_inflow", "financing_outflow", "financing_net")):
            if nk not in cfs: continue
            if ik in cfs and ok_k in cfs:
                iv, ov, nv, tol, diag = cfs[ik].value, cfs[ok_k].value, cfs[nk].value, calc_tol([cfs[ik], cfs[ok_k], cfs[nk]]), {"sub_key": nk}
            elif fmt == "cas_small":
                ip, op = grp_items(ik), grp_items(ok_k)
                if not (ip or op): checks.append(_mk(pid, scope, "G1-A", "G1-CFS-01", f"{sec}净额", f"{ik}-{ok_k}=={nk}", None, cfs[nk].value, None, "skipped_missing_data", "CFS", "缺明细")); continue
                iv, ov, nv, tol, diag = sum((v for _, v in ip), ZERO), sum((v for _, v in op), ZERO), cfs[nk].value, calc_tol([cfs[k] for k, _ in ip + op] + [cfs[nk]]), {"sub_key": nk, "basis": "cas_small_direct_items"}
            else:
                checks.append(_mk(pid, scope, "G1-A", "G1-CFS-01", f"{sec}净额", f"{ik}-{ok_k}=={nk}", None, cfs[nk].value, None, "skipped_missing_data", "CFS", "缺小计行")); continue
            ok = abs((iv - ov) - nv) <= tol
            if not ok and abs((iv + ov) - nv) <= tol: diag["code"] = "suspected_negative_outflow_sign"
            checks.append(_mk(pid, scope, "G1-A", "G1-CFS-01", f"{sec}现金流净额", f"{ik}-{ok_k}=={nk}", iv - ov, nv, tol, "pass" if ok else "fail", "CFS", "", diag))
        if all(k in cfs for k in ("operating_net", "investing_net", "financing_net", "net_increase_in_cash")):
            _eq(checks, pid, scope, "G1-A", "G1-CFS-02", "现金净增加额", "op+inv+fin+fx==net_inc", cfs["operating_net"].value + cfs["investing_net"].value + cfs["financing_net"].value + _z(cfs, "fx_effect"), cfs["net_increase_in_cash"].value, [cfs["operating_net"], cfs["investing_net"], cfs["financing_net"], cfs.get("fx_effect"), cfs["net_increase_in_cash"]], "CFS")
        if all(k in cfs for k in ("opening_cash_equivalents", "net_increase_in_cash", "ending_cash_equivalents")):
            _eq(checks, pid, scope, "G1-A", "G1-CFS-03", "期末现金及等价物", "open+net_inc==end", cfs["opening_cash_equivalents"].value + cfs["net_increase_in_cash"].value, cfs["ending_cash_equivalents"].value, [cfs["opening_cash_equivalents"], cfs["net_increase_in_cash"], cfs["ending_cash_equivalents"]], "CFS")

    # ---- Equity Changes Matrix (G1-EQ-00/01/02) ----
    if fmt == "cas_small":
        for cid, nm in (("G1-EQ-00", "权益年初调节"), ("G1-EQ-01", "权益纵向列"), ("G1-EQ-02", "权益横向行")): checks.append(_mk(pid, scope, "G1-A", cid, nm, "cas_small", None, None, None, "not_applicable", "EQ", "小企业不适用"))
    elif p["eq_matrix"] is not None:
        mx = p["eq_matrix"]
        if mx["prior_year_end"]:
            for col in sorted(set(mx["prior_year_end"]) | set(mx["opening"])):
                if col in mx["opening"]:
                    pc, acs = mx["prior_year_end"].get(col), [r[col] for r in mx["beginning_adjustments"].values() if col in r]
                    _eq(checks, pid, scope, "G1-A", "G1-EQ-00", f"权益年初调节({col})", "prior+adj==open", (pc.value if pc else ZERO) + sum((c.value for c in acs), ZERO), mx["opening"][col].value, [pc, mx["opening"][col], *acs], "EQ.matrix", diag={"sub_key": col})
        for col in sorted(set(mx["opening"]) | set(mx["ending"])):
            if col in mx["ending"]:
                oc, mcs = mx["opening"].get(col), [r[col] for r in mx["movements"].values() if col in r]
                _eq(checks, pid, scope, "G1-A", "G1-EQ-01", f"权益纵向列({col})", "open+mov==end", (oc.value if oc else ZERO) + sum((c.value for c in mcs), ZERO), mx["ending"][col].value, [oc, mx["ending"][col], *mcs], "EQ.matrix", diag={"sub_key": col})
        for pr, dets in mx["movement_details"].items():
            for col, tc in mx["movements"].get(pr, {}).items():
                dcs = [dr[col] for dr in dets.values() if col in dr]
                if dcs: _eq(checks, pid, scope, "G1-A", "G1-EQ-01", f"权益二级明细({pr}.{col})", "sum(det)==mov", sum((c.value for c in dcs), ZERO), tc.value, [*dcs, tc], "EQ.matrix", diag={"sub_key": f"det_{pr}_{col}"})
        pcols = set(bs_groups["equity_attributable_to_parent"])
        nrows = ([("prior_year_end", mx["prior_year_end"])] if mx["prior_year_end"] else []) + [(f"adj.{k}", r) for k, r in mx["beginning_adjustments"].items()] + [("opening", mx["opening"])] + [(f"mov.{k}", r) for k, r in mx["movements"].items()] + [("ending", mx["ending"])]
        for rn, row in nrows:
            pcs = [row[c] for c in row if c in pcols]
            psum = sum(((-row[c].value if c == "less_treasury_stock" else row[c].value) for c in row if c in pcols), ZERO)
            if scope == "consolidated":
                if "equity_attributable_to_parent" in row and pcs:
                    _eq(checks, pid, scope, "G1-A", "G1-EQ-02", f"权益横向归母({rn})", "sum==equity_parent", psum, row["equity_attributable_to_parent"].value, pcs + [row["equity_attributable_to_parent"]], "EQ.matrix", diag={"sub_key": f"{rn}_parent"})
                if "equity_attributable_to_parent" in row and "total_equity" in row:
                    _eq(checks, pid, scope, "G1-A", "G1-EQ-02", f"权益横向总计({rn})", "parent+mi==te", row["equity_attributable_to_parent"].value + _z(row, "minority_interest"), row["total_equity"].value, [row["equity_attributable_to_parent"], row.get("minority_interest"), row["total_equity"]], "EQ.matrix", diag={"sub_key": f"{rn}_total"})
            elif "total_equity" in row and pcs:
                _eq(checks, pid, scope, "G1-A", "G1-EQ-02", f"单体权益横向总计({rn})", "sum==te", psum, row["total_equity"].value, pcs + [row["total_equity"]], "EQ.matrix", diag={"sub_key": f"{rn}_total"})
        it = mx["movements"].get("internal_transfers", {})
        if "total_equity" in it: _eq(checks, pid, scope, "G1-A", "G1-EQ-02", "内部结转净额为0", "internal_transfers.te==0", it["total_equity"].value, ZERO, [it["total_equity"]], "EQ.matrix", diag={"sub_key": "internal_transfers_total"})
        if scope == "consolidated" and "equity_attributable_to_parent" in it: _eq(checks, pid, scope, "G1-A", "G1-EQ-02", "归母内部结转净额为0", "internal_transfers.ep==0", it["equity_attributable_to_parent"].value, ZERO, [it["equity_attributable_to_parent"]], "EQ.matrix", diag={"sub_key": "internal_transfers_parent"})
    else:
        checks.append(_mk(pid, scope, "G1-A", "G1-EQ-01", "权益变动表矩阵", "equity_changes.matrix", None, None, None, "skipped_missing_data", "EQ", "missing equity_changes.matrix"))

    # ---- G1-MEMO-01 ----
    for ak, bk, sk in (("subsidiary_minority_investment_cash", "cash_from_equity_financing", "cfs_min_inv"), ("subsidiary_minority_dividends_cash", "cash_paid_for_dividends_and_interest", "cfs_min_div")):
        if ak in cfs and bk in cfs:
            tol = pair_tol(cfs[ak], cfs[bk])
            checks.append(_mk(pid, scope, "G1-A", "G1-MEMO-01", f"CFS其中项({ak})", f"{ak}<={bk}", cfs[ak].value, cfs[bk].value, tol, "pass" if cfs[ak].value <= cfs[bk].value + tol else "fail", "CFS", "", {"sub_key": sk}))
    if fmt == "cas_2019":
        for sn, bs, memo in (("ending", p["bs_end"], p["memo_end"]), ("opening", p["bs_open"], p["memo_open"])):
            for mks, pk, sk in ((("interest_receivable", "dividends_receivable"), "other_receivables", "or"), (("interest_payable", "dividends_payable"), "other_payables", "op"), (("engineering_materials",), "construction_in_progress", "cip"), (("special_payables",), "long_term_payables", "ltp"), (("data_resources_inventories",), "inventories", "dri"), (("data_resources_intangible_assets",), "intangible_assets", "dria"), (("data_resources_development_expenditure",), "development_expenditure", "drd")):
                mcs = [memo[k] for k in mks if k in memo]
                if mcs and pk in bs:
                    ms, pc, tol = sum((c.value for c in mcs), ZERO), bs[pk], calc_tol(mcs + [bs[pk]])
                    checks.append(_mk(pid, scope, "G1-A", "G1-MEMO-01", f"BS其中项({pk})", f"sum<={pk}", ms, pc.value, tol, "pass" if ms <= pc.value + tol else "fail", f"BS.{sn}", "", {"sub_key": f"{sk}_{sn}"}))
    if is_m:
        if fmt != "cas_small":
            for ik in ("interest_expense", "interest_income"):
                if ik in is_m and is_m[ik].value < ZERO: checks.append(_mk(pid, scope, "G1-A", "G1-MEMO-01", f"利息其中项符号({ik})", f"{ik}>=0", is_m[ik].value, ZERO, None, "warn", "IS", "一般准则应非负", {"sub_key": ik}))
        if "finance_expenses" in is_m:
            fe = is_m["finance_expenses"].value
            ni = _val(is_m, "net_interest_expense_small") if fmt == "cas_small" else ((_z(is_m, "interest_expense") - _z(is_m, "interest_income")) if ("interest_expense" in is_m or "interest_income" in is_m) else None)
            if ni is not None:
                if abs(fe - ni) > max(TEN_M, Decimal("0.5") * abs(fe)): checks.append(_mk(pid, scope, "G1-A", "G1-MEMO-01", "财务费用与利息净额差异", "|fe-ni|", fe, ni, None, "warn", "IS", "核查汇兑损益或手续费"))
                if ni != ZERO and abs(fe) >= Decimal("100000"):
                    r = abs(fe / ni)
                    if any((k * Decimal("0.95") <= r <= k * Decimal("1.05")) or ((ONE / k) * Decimal("0.95") <= r <= (ONE / k) * Decimal("1.05")) for k in (Decimal("10"), Decimal("100"), Decimal("1000"), Decimal("10000"))):
                        checks.append(_mk(pid, scope, "G1-A", "G1-MEMO-01", "财务费用单位错位嫌疑", "fe/ni!=10^k", fe, ni, None, "warn", "IS", f"比例{fmt_dec(r)}疑似10^k错位", {"code": "suspected_unit_misplacement"}))


def _run_g1b(p: Dict[str, Any], checks: List[Dict[str, Any]]) -> None:
    pid, scope, fmt, ib = p["period_id"], p["scope"], p["statement_format"], p["is_basis"]
    bs_e, bs_o, is_m, cfs, mx = p["bs_end"], p["bs_open"], p["is"], p["cfs"], p["eq_matrix"]

    # G1-XST-01 (② strictly side == "ending")
    for sn, bs, memo, ck in (("ending", bs_e, p["memo_end"], "ending_cash_equivalents"), ("opening", bs_o, p["memo_open"], "opening_cash_equivalents")):
        if "monetary_funds" not in bs or ck not in cfs: continue
        mf_c, nb_c, cf_c = bs["monetary_funds"], memo.get("non_bs_cash_equivalents"), cfs[ck]
        imp, tol, sk = mf_c.value + (nb_c.value if nb_c else ZERO) - cf_c.value, calc_tol([mf_c, nb_c, cf_c]), f"xst01_{sn}"
        if imp < -tol: checks.append(_mk(pid, scope, "G1-B", "G1-XST-01", f"现金物理上界({sn})", "BS.mf+non_bs>=CFS", imp, ZERO, tol, "fail", f"BS.{sn}/CFS", "现金等价物突破上限", {"sub_key": sk}))
        elif sn == "ending" and p["metrics"]["note_restricted_and_non_ce"] is not None:
            nr, tol_note = p["metrics"]["note_restricted_and_non_ce"], calc_tol([mf_c, nb_c, cf_c, *p["metrics"]["note_rest_cells"]])
            if nr > imp + tol_note: checks.append(_mk(pid, scope, "G1-B", "G1-XST-01", "期末受限附注上界", "note<=implied", nr, imp, tol_note, "fail", "BS/CFS/Notes", "受限附注超上限", {"sub_key": sk}))
            elif nr < imp - tol_note:
                st = "fail" if p["metrics"]["note_rest_scope"] == "cash_and_equivalents_composition" else "warn"
                checks.append(_mk(pid, scope, "G1-B", "G1-XST-01", "期末非等价物附注核对", "note==implied", nr, imp, tol_note, st, "BS/CFS/Notes", "核查定存或应计利息", {"code": "composition_note_mismatch" if st == "fail" else "unexplained_non_ce_gap", "sub_key": sk}))
            else: checks.append(_mk(pid, scope, "G1-B", "G1-XST-01", "期末货币资金与附注闭合", "note==implied", nr, imp, tol_note, "pass", "BS/CFS/Notes"))
        elif imp > tol: checks.append(_mk(pid, scope, "G1-B", "G1-XST-01", f"隐含非现金等价物({sn})", "BS.mf-CFS", imp, ZERO, tol, "warn", f"BS.{sn}/CFS", "受限资金上界", {"implied_restricted_ratio": fmt_dec(imp / mf_c.value, 4) if mf_c.value > ZERO else None}))
        else: checks.append(_mk(pid, scope, "G1-B", "G1-XST-01", f"货币资金与现金流一致({sn})", "BS.mf==CFS", imp, ZERO, tol, "pass", f"BS.{sn}/CFS"))

    # G1-XST-02 Retained Earnings
    if mx and "retained_earnings" in bs_e and "retained_earnings" in mx["opening"]:
        mcs = [r["retained_earnings"] for r in mx["movements"].values() if "retained_earnings" in r]
        _eq(checks, pid, scope, "G1-B", "G1-XST-02", "未分配利润桥(矩阵)", "open.RE+mov.RE==end.RE", mx["opening"]["retained_earnings"].value + sum((c.value for c in mcs), ZERO), bs_e["retained_earnings"].value, [mx["opening"]["retained_earnings"], bs_e["retained_earnings"], *mcs], "BS/EQ")
    elif ib == "single_quarter": checks.append(_mk(pid, scope, "G1-B", "G1-XST-02", "未分配利润桥", "single_quarter", None, None, None, "skipped_missing_data", "BS/IS", "single_quarter_is_basis"))
    else:
        npk = "net_profit_attributable_to_parent" if scope == "consolidated" else "net_profit"
        if "retained_earnings" in bs_e and "retained_earnings" in bs_o and npk in is_m:
            eqs, nks = p["eq_summary"], ("surplus_reserve_appropriation", "general_risk_reserve_appropriation", "dividends_declared", "other_equity_instrument_distribution", "stock_dividend_to_capital")
            for nk in nks:
                if nk in eqs and eqs[nk].value < ZERO: checks.append(_mk(pid, scope, "G1-B", "G1-XST-02", f"摘要非负项告警({nk})", f"{nk}>=0", eqs[nk].value, ZERO, None, "warn", "EQ.summary", "按-abs处理"))
            exp_re = bs_o["retained_earnings"].value + _z(eqs, "beginning_adjustment_re") + is_m[npk].value - sum((abs(_z(eqs, k)) for k in nks), ZERO) + abs(_z(eqs, "surplus_reserve_loss_offset")) + _z(eqs, "oci_reclass_to_retained_earnings") + _z(eqs, "other_retained_earnings_adj")
            tol, diff = calc_tol([bs_o["retained_earnings"], bs_e["retained_earnings"], is_m[npk], *eqs.values()]), exp_re - bs_e["retained_earnings"].value
            no_in = not any(k in eqs for k in ("surplus_reserve_loss_offset", "oci_reclass_to_retained_earnings", "other_retained_earnings_adj", "beginning_adjustment_re"))
            diag = {"code": "suspected_period_column_swap_or_missing_adj"} if (abs(diff) > tol and no_in and ((bs_e["retained_earnings"].value - bs_o["retained_earnings"].value) + max(ZERO, _z(bs_e, "surplus_reserve") - _z(bs_o, "surplus_reserve")) > is_m[npk].value + tol)) else {}
            checks.append(_mk(pid, scope, "G1-B", "G1-XST-02", "未分配利润桥(摘要/无矩阵)", "open.RE+NP-dist==end.RE", exp_re, bs_e["retained_earnings"].value, tol, "pass" if abs(diff) <= tol else "warn", "BS/IS/EQ", "", diag))
        else:
            checks.append(_mk(pid, scope, "G1-B", "G1-XST-02", "未分配利润桥", "RE bridge", None, None, None, "skipped_missing_data", "BS/IS", "missing RE or NP"))

    # G1-XST-03 Iron Triangle
    if fmt == "cas_small": checks.append(_mk(pid, scope, "G1-B", "G1-XST-03", "四表铁三角", "cas_small", None, None, None, "not_applicable", "EQ/BS/IS", "小企业不适用"))
    elif mx is not None:
        for col, ec in mx["ending"].items():
            if col in bs_e: _eq(checks, pid, scope, "G1-B", "G1-XST-03", f"权益期末对BS({col})", "EQ.end==BS.end", ec.value, bs_e[col].value, [ec, bs_e[col]], "EQ/BS", diag={"sub_key": f"end_{col}"})
        for col, oc in bs_o.items():
            eo, ep = mx["opening"].get(col), (mx["prior_year_end"].get(col) if mx["prior_year_end"] else None)
            if eo is None and ep is None: continue
            oko, okp = (eo is not None and abs(oc.value - eo.value) <= pair_tol(oc, eo)), (ep is not None and abs(oc.value - ep.value) <= pair_tol(oc, ep))
            ref = eo or ep
            checks.append(_mk(pid, scope, "G1-B", "G1-XST-03", f"BS期初对权益({col})", "BS.open in {EQ.open,prior}", oc.value, ref.value, pair_tol(oc, ref), "pass" if (oko or okp) else "fail", "EQ/BS", "", {"bs_opening_basis": "opening" if oko else "prior_year_end"} if (oko or okp) else {"sub_key": f"open_{col}"}))
        tci = mx["movements"].get("total_comprehensive_income", {})
        if tci and is_m:
            re_k, oci_k = ("net_profit_attributable_to_parent", "oci_attributable_to_parent") if scope == "consolidated" else ("net_profit", "oci_net_of_tax")
            for tc_k, is_k, sk in (("retained_earnings", re_k, "tci_re"), ("other_comprehensive_income", oci_k, "tci_oci"), ("total_equity", "total_comprehensive_income", "tci_tot")):
                if tc_k in tci and is_k in is_m: _eq(checks, pid, scope, "G1-B", "G1-XST-03", f"TCI对IS({tc_k})", f"TCI.{tc_k}==IS.{is_k}", tci[tc_k].value, is_m[is_k].value, [tci[tc_k], is_m[is_k]], "EQ/IS", diag={"sub_key": sk})
            if scope == "consolidated" and "minority_interest" in tci:
                if "total_ci_attributable_to_minority" in is_m: _eq(checks, pid, scope, "G1-B", "G1-XST-03", "TCI少数股东对IS", "TCI.MI==IS.tci_mi", tci["minority_interest"].value, is_m["total_ci_attributable_to_minority"].value, [tci["minority_interest"], is_m["total_ci_attributable_to_minority"]], "EQ/IS", diag={"sub_key": "tci_mi"})
                elif "minority_profit" in is_m: _eq(checks, pid, scope, "G1-B", "G1-XST-03", "TCI少数股东对IS", "TCI.MI==mi_np+mi_oci", tci["minority_interest"].value, is_m["minority_profit"].value + _z(is_m, "oci_attributable_to_minority"), [tci["minority_interest"], is_m["minority_profit"], is_m.get("oci_attributable_to_minority")], "EQ/IS", diag={"sub_key": "tci_mi"})
        eqs, dup_add = p["eq_summary"], lambda nm, fml, a, b, t, sk: checks.append(_mk(pid, scope, "G1-B", "G1-XST-03", nm, fml, a, b, t, "fail", "EQ", "形态A与矩阵矛盾", {"code": "duplicate_summary_matrix_mismatch", "sub_key": sk}))
        if eqs.get("surplus_reserve_appropriation") and mx["movements"].get("profit_distribution", {}).get("surplus_reserve"):
            s_c, m_c = eqs["surplus_reserve_appropriation"], mx["movements"]["profit_distribution"]["surplus_reserve"]
            if abs(abs(s_c.value) - m_c.value) > pair_tol(s_c, m_c): dup_add("权益摘要与矩阵矛盾", "summary==matrix", abs(s_c.value), m_c.value, pair_tol(s_c, m_c), "dup_sm")
        for ek, col, sk in (("beginning_adjustment_re", "retained_earnings", "dup_sm_adj_re"), ("beginning_adjustment_oci", "other_comprehensive_income", "dup_sm_adj_oci")):
            if ek in eqs and mx["prior_year_end"] and col in mx["opening"] and col in mx["prior_year_end"]:
                s_c, o_c, p_c = eqs[ek], mx["opening"][col], mx["prior_year_end"][col]
                mv, mtol = o_c.value - p_c.value, calc_tol([s_c, o_c, p_c])
                if abs(s_c.value - mv) > mtol: dup_add(f"权益摘要与矩阵矛盾({ek})", f"summary.{ek}==open-prior", s_c.value, mv, mtol, sk)
        if "dividends_declared" in eqs:
            s_c, det_pd, pd_r = eqs["dividends_declared"], mx["movement_details"].get("profit_distribution", {}), mx["movements"].get("profit_distribution", {})
            exc_t, pure_k = ("stock", "surplus", "risk", "perpetual", "equity_instrument", "盈余", "风险", "转增", "永续", "其他权益工具"), ("surplus_reserve", "general_risk_reserve", "paid_in_capital", "other_equity_instruments")
            d_rows = [dv["retained_earnings"] for dk, dv in det_pd.items() if "retained_earnings" in dv and any(t in dk.lower() for t in ("dividend", "owner", "shareholder", "对所有者", "对股东", "分红", "股利", "分配利润")) and not any(t in dk.lower() for t in exc_t)]
            if not d_rows and len(det_pd) == 1:
                ok, ov = next(iter(det_pd.items()))
                if "retained_earnings" in ov and not any(t in ok.lower() for t in exc_t) and all(_z(ov, k) == ZERO for k in pure_k): d_rows = [ov["retained_earnings"]]
            elif not d_rows and not det_pd and "retained_earnings" in pd_r and all(_z(pd_r, k) == ZERO for k in (*pure_k, "capital_reserve")) and not any(_z(eqs, k) != ZERO for k in ("surplus_reserve_appropriation", "general_risk_reserve_appropriation", "other_equity_instrument_distribution", "stock_dividend_to_capital")): d_rows = [pd_r["retained_earnings"]]
            if d_rows:
                m_div, dtol = sum((abs(c.value) for c in d_rows), ZERO), calc_tol([s_c, *d_rows])
                if abs(abs(s_c.value) - m_div) > dtol: dup_add("权益摘要与矩阵矛盾(分红)", "summary.div==matrix.div", abs(s_c.value), m_div, dtol, "dup_sm_div")
    else:
        checks.append(_mk(pid, scope, "G1-B", "G1-XST-03", "四表铁三角", "EQ<->BS&IS", None, None, None, "skipped_missing_data", "EQ/BS/IS", "missing equity_changes.matrix"))

    # G1-XST-04 OCI & G1-XST-05 Minority
    if fmt == "cas_small":
        for cid, nm in (("G1-XST-04", "OCI桥"), ("G1-XST-05", "少数股东权益桥")): checks.append(_mk(pid, scope, "G1-B", cid, nm, "cas_small", None, None, None, "not_applicable", "BS/IS/EQ", "小企业不适用"))
    else:
        if mx and "other_comprehensive_income" in bs_e and "other_comprehensive_income" in mx["opening"]:
            mcs = [r["other_comprehensive_income"] for r in mx["movements"].values() if "other_comprehensive_income" in r]
            _eq(checks, pid, scope, "G1-B", "G1-XST-04", "OCI桥(矩阵)", "open.OCI+mov.OCI==end.OCI", mx["opening"]["other_comprehensive_income"].value + sum((c.value for c in mcs), ZERO), bs_e["other_comprehensive_income"].value, [mx["opening"]["other_comprehensive_income"], bs_e["other_comprehensive_income"], *mcs], "BS/EQ")
        elif ib == "ytd" and "other_comprehensive_income" in bs_e and "other_comprehensive_income" in bs_o:
            ok = "oci_attributable_to_parent" if scope == "consolidated" else "oci_net_of_tax"
            if ok in is_m:
                eqs = p["eq_summary"]
                _eq(checks, pid, scope, "G1-B", "G1-XST-04", "OCI桥(无矩阵)", "open.OCI+IS.OCI-rc==end.OCI", bs_o["other_comprehensive_income"].value + _z(eqs, "beginning_adjustment_oci") + is_m[ok].value - _z(eqs, "oci_reclass_to_retained_earnings"), bs_e["other_comprehensive_income"].value, [bs_o["other_comprehensive_income"], bs_e["other_comprehensive_income"], is_m[ok], eqs.get("beginning_adjustment_oci"), eqs.get("oci_reclass_to_retained_earnings")], "BS/IS", fail_status="warn")
        if scope == "parent_standalone": checks.append(_mk(pid, scope, "G1-B", "G1-XST-05", "少数股东权益桥", "standalone", None, None, None, "not_applicable", "BS/IS/EQ", "单体不适用"))
        elif mx and "minority_interest" in bs_e and "minority_interest" in mx["opening"]:
            mcs = [r["minority_interest"] for r in mx["movements"].values() if "minority_interest" in r]
            _eq(checks, pid, scope, "G1-B", "G1-XST-05", "少数股东权益桥(矩阵)", "open.MI+mov.MI==end.MI", mx["opening"]["minority_interest"].value + sum((c.value for c in mcs), ZERO), bs_e["minority_interest"].value, [mx["opening"]["minority_interest"], bs_e["minority_interest"], *mcs], "BS/EQ")
        elif ib == "ytd" and "minority_interest" in bs_e and "minority_interest" in bs_o and "minority_profit" in is_m:
            eqs = p["eq_summary"]
            _eq(checks, pid, scope, "G1-B", "G1-XST-05", "少数股东权益桥(无矩阵)", "open.MI+mi_np+mi_oci+cap-div==end.MI", bs_o["minority_interest"].value + is_m["minority_profit"].value + _z(is_m, "oci_attributable_to_minority") + _z(eqs, "minority_capital_change") - abs(_z(eqs, "minority_dividends")), bs_e["minority_interest"].value, [bs_o["minority_interest"], bs_e["minority_interest"], is_m["minority_profit"], is_m.get("oci_attributable_to_minority"), eqs.get("minority_capital_change"), eqs.get("minority_dividends")], "BS/IS", "核查少数股东增减资、分红及并购", fail_status="warn")

    # G1-XST-06 CFS Supplement
    supp, adj = p["supp"], p["supp_adj"]
    if supp or adj:
        extra = sorted(set(adj) - SUPP_STANDARD_ADJ_KEYS)
        if "net_profit" in supp and "net_profit" in is_m: _eq(checks, pid, scope, "G1-B", "G1-XST-06", "补充资料净利润对IS", "supp.np==IS.np", supp["net_profit"].value, is_m["net_profit"].value, [supp["net_profit"], is_m["net_profit"]], "CFS_supp/IS", diag={"sub_key": "supp_np"})
        if "net_profit" in supp and "operating_net" in cfs:
            _eq(checks, pid, scope, "G1-B", "G1-XST-06", "间接法经营现金流", "supp.np+sum(adj)==CFS.op", supp["net_profit"].value + sum((c.value for c in adj.values()), ZERO), cfs["operating_net"].value, [supp["net_profit"], cfs["operating_net"], *adj.values()], "CFS_supp/CFS", diag={"sub_key": "supp_ocf", "extra_adjustment_keys": extra})
            if "operating_net_indirect" in supp: _eq(checks, pid, scope, "G1-B", "G1-XST-06", "间接法小计一致", "supp.ocf_ind==CFS.op", supp["operating_net_indirect"].value, cfs["operating_net"].value, [supp["operating_net_indirect"], cfs["operating_net"]], "CFS_supp/CFS", diag={"sub_key": "supp_ocf_ind"})
        if "ending_cash_only" in supp and "opening_cash_only" in supp:
            ee, eo = supp.get("ending_equivalents_only"), supp.get("opening_equivalents_only")
            ns = (supp["ending_cash_only"].value - supp["opening_cash_only"].value) + ((ee.value if ee else ZERO) - (eo.value if eo else ZERO))
            if "net_increase_in_cash" in cfs: _eq(checks, pid, scope, "G1-B", "G1-XST-06", "补充资料净变动对CFS", "dCash+dEq==CFS.net_inc", ns, cfs["net_increase_in_cash"].value, [supp["ending_cash_only"], supp["opening_cash_only"], ee, eo, cfs["net_increase_in_cash"]], "CFS_supp/CFS", diag={"sub_key": "supp_net_inc"})
            if "net_increase_in_cash_supplement" in supp: _eq(checks, pid, scope, "G1-B", "G1-XST-06", "补充资料净变动小计", "calc==supp.net_inc", ns, supp["net_increase_in_cash_supplement"].value, [supp["ending_cash_only"], supp["opening_cash_only"], ee, eo, supp["net_increase_in_cash_supplement"]], "CFS_supp", diag={"sub_key": "supp_net_inc_sub"})
            for sk, ck, eq_c, cfs_k in (("supp_end_lvl", "ending_cash_only", ee, "ending_cash_equivalents"), ("supp_open_lvl", "opening_cash_only", eo, "opening_cash_equivalents")):
                if cfs_k in cfs: _eq(checks, pid, scope, "G1-B", "G1-XST-06", f"补充资料现金水平({sk})", f"{ck}+eq==CFS.{cfs_k}", supp[ck].value + (eq_c.value if eq_c else ZERO), cfs[cfs_k].value, [supp[ck], eq_c, cfs[cfs_k]], "CFS_supp/CFS", diag={"sub_key": sk})
    else:
        checks.append(_mk(pid, scope, "G1-B", "G1-XST-06", "现金流补充资料", "cash_flow_supplement", None, None, None, "skipped_missing_data", "CFS_supp", "missing cash_flow_supplement"))

    # G1-XST-07 & G1-XST-08 (warn only)
    rev_b = p["metrics"]["rev_base"]
    if ib == "ytd" and rev_b and rev_b > ZERO and "cash_received_from_sales" in cfs and bs_o:
        dar = sum((_z(bs_e, k) - _z(bs_o, k) for k in ("notes_receivable", "accounts_receivable", "receivables_financing", "contract_assets")), ZERO)
        dadv = sum((_z(bs_e, k) - _z(bs_o, k) for k in ("advances_from_customers", "contract_liabilities")), ZERO)
        lo, hi, act = rev_b - dar + dadv, rev_b * (ONE + p["est_vat_rate"]) - dar + dadv, cfs["cash_received_from_sales"].value
        gv, th = ((lo - act) if act < lo else ((act - hi) if act > hi else ZERO)), max(Decimal("0.05") * rev_b, DEFAULT_ABS_TOL)
        checks.append(_mk(pid, scope, "G1-B", "G1-XST-07", "收入-收现-应收/合同负债三角", "rev*(1..1+vat)-dAR+dADV~=cash", act, lo, th, "warn" if gv > th else "pass", "IS/BS/CFS", "核查票据背书、坏账核销或出口免税" if gv > th else "", {"expected_high": fmt_dec(hi)}))
    d_end, d_open, ad1y = p["metrics"]["fin_narrow_debt_aligned_end"], p["metrics"]["fin_narrow_debt_open"], p["metrics"]["d1y_aligned_fallback"]
    ad1y_d = {"aligned_d1y_fallback": True} if ad1y else {}
    if ("cash_from_borrowings" in cfs or "cash_paid_for_debt_repayment" in cfs) and d_end is not None and d_open is not None:
        ncf, dd = _z(cfs, "cash_from_borrowings") + _z(cfs, "cash_from_bonds_issued") - _z(cfs, "cash_paid_for_debt_repayment"), d_end - d_open
        th = max(Decimal("0.15") * max(abs(ncf), abs(dd)), FIFTY_M)
        checks.append(_mk(pid, scope, "G1-B", "G1-XST-08", "债务现金流桥", "net_debt_cf~=d_narrow_debt", ncf, dd, th, "warn" if abs(ncf - dd) > th else "pass", "CFS/BS", "核查债务重组/重分类" if abs(ncf - dd) > th else "", {"sub_key": "debt_cf", **ad1y_d}))
    if "capex_cash_paid" in cfs and bs_o:
        dlt = sum((_z(bs_e, k) - _z(bs_o, k) for k in ("fixed_assets", "construction_in_progress", "intangible_assets", "long_term_deferred_expenses")), ZERO)
        da = (_z(adj, "depreciation_fixed_assets") if "depreciation_fixed_assets" in adj else _z(adj, "depreciation_fixed_and_rou")) + _z(adj, "amortization_intangible") + _z(adj, "amortization_lt_deferred")
        rn = "rou_depreciation_not_separated" if ("depreciation_fixed_assets" not in adj and "depreciation_fixed_and_rou" in adj) else ""
        base_c, cap_v = dlt + da, cfs["capex_cash_paid"].value
        th = max(Decimal("0.20") * max(abs(base_c), abs(cap_v)), FIFTY_M)
        checks.append(_mk(pid, scope, "G1-B", "G1-XST-08", "CAPEX与长期资产桥(剔除ROU)", "capex~=dLT+D&A_excl_ROU", cap_v, base_c, th, "warn" if abs(cap_v - base_c) > th else "pass", "CFS/BS/CFS_supp", rn or ("核查应付工程款或票据支付" if abs(cap_v - base_c) > th else ""), {"sub_key": "capex_bridge"}))
    if p["period_type"] == "annual" and d_end is not None and d_open is not None:
        ie, avg_d = (_val(is_m, "net_interest_expense_small") if fmt == "cas_small" else _val(is_m, "interest_expense")), (d_end + d_open) / Decimal("2")
        if ie is not None and ie > ZERO and avg_d > TEN_M:
            rt = ie / avg_d
            checks.append(_mk(pid, scope, "G1-B", "G1-XST-08", "隐含平均融资利率", "int_exp/avg_debt in [0.5%,15%]", rt, None, None, "warn" if (rt < Decimal("0.005") or rt > Decimal("0.15")) else "pass", "IS/BS", "含租赁利息或资本化利息时可能自然偏离" + (" (net_interest_basis)" if fmt == "cas_small" else ""), {"sub_key": "implied_rate", "implied_rate": fmt_dec(rt, 4), **ad1y_d}))


def _run_g2(periods: List[Dict[str, Any]], checks: List[Dict[str, Any]]) -> None:
    by_sc: Dict[str, List[Dict[str, Any]]] = {}
    for p in periods: by_sc.setdefault(p["scope"], []).append(p)
    for scope, plist in by_sc.items():
        ann: Dict[int, Dict[str, Any]] = {}
        for p in plist:
            if p["period_type"] == "annual":
                yr = p["as_of_date"].year
                if yr in ann: raise InputValidationError("duplicate_annual_period_for_year", f"Duplicate annual for {scope}/{yr}", p["period_id"])
                ann[yr] = p
        for curr in plist:
            prev = ann.get(curr["as_of_date"].year - 1)
            if not prev: continue
            pid, rest = curr["period_id"], curr["restatement"]
            r_ok = bool(rest.get("is_restated")) and bool(str(rest.get("reason") or "").strip()) and bool(str(rest.get("source_ref") or "").strip())
            aff = set(rest.get("affected_accounts") or [])
            shared = sorted(set(prev["bs_end"]) & set(curr["bs_open"]))
            diffs = {k: fmt_dec(curr["bs_open"][k].value - prev["bs_end"][k].value) or "0.00" for k in shared if abs(curr["bs_open"][k].value - prev["bs_end"][k].value) > pair_tol(curr["bs_open"][k], prev["bs_end"][k])}
            if shared:
                if not diffs: checks.append(_mk(pid, scope, "G2", "G2-RF-01", "跨期BS期初衔接", f"{pid}.open=={prev['period_id']}.end", ZERO, ZERO, None, "pass", "BS"))
                elif r_ok and set(diffs).issubset(aff) and curr["bs_open_ok"]: checks.append(_mk(pid, scope, "G2", "G2-RF-01", "跨期BS期初衔接(追溯)", "restated", None, None, None, "pass_with_restatement_note", "BS", f"{rest.get('reason')} ({rest.get('source_ref')})", {"adjustments": diffs}))
                else:
                    sw = diagnose_column_swap(prev["bs_end"], prev["bs_open"], curr["bs_end"], curr["bs_open"], prev["cfs"], curr["cfs"]) or {}
                    checks.append(_mk(pid, scope, "G2", "G2-RF-01", "跨期BS期初衔接", f"{pid}.open=={prev['period_id']}.end", None, None, None, "fail", "BS", f"未声明期初跳变: {', '.join(sorted(diffs))}", {**sw, "diff_accounts": diffs}))
            if "opening_cash_equivalents" in curr["cfs"] and "ending_cash_equivalents" in prev["cfs"]:
                a, b = curr["cfs"]["opening_cash_equivalents"], prev["cfs"]["ending_cash_equivalents"]
                tol = pair_tol(a, b)
                if abs(a.value - b.value) <= tol: checks.append(_mk(pid, scope, "G2", "G2-RF-02", "跨期CFS期初现金衔接", "curr.open==prev.end", a.value, b.value, tol, "pass", "CFS"))
                elif r_ok and "opening_cash_equivalents" in aff and curr["bs_open_ok"]: checks.append(_mk(pid, scope, "G2", "G2-RF-02", "跨期CFS期初现金衔接(追溯)", "restated", a.value, b.value, tol, "pass_with_restatement_note", "CFS", str(rest.get("reason"))))
                else:
                    sw = diagnose_column_swap(prev["bs_end"], prev["bs_open"], curr["bs_end"], curr["bs_open"], prev["cfs"], curr["cfs"]) or {}
                    checks.append(_mk(pid, scope, "G2", "G2-RF-02", "跨期CFS期初现金衔接", "curr.open==prev.end", a.value, b.value, tol, "fail", "CFS", "CFS期初现金不衔接", sw))
            else:
                checks.append(_mk(pid, scope, "G2", "G2-RF-02", "跨期CFS期初现金衔接", "curr.open==prev.end", None, None, None, "skipped_missing_data", "CFS", "缺跨期CFS期初或期末现金"))
            if curr["period_type"] == "annual" and curr["is"] and prev["is"]:
                nz_eq = lambda v1, c1, v2, c2: (v1 is not None and v2 is not None and v1 != ZERO and v2 != ZERO and abs(v1 - v2) <= pair_tol(c1, c2))
                cr_v, pr_v, cc_v, pc_v = curr["metrics"]["rev_base"], prev["metrics"]["rev_base"], curr["metrics"]["op_cost"], prev["metrics"]["op_cost"]
                crc, prc = curr["is"].get("total_operating_revenue") or curr["is"].get("revenue"), prev["is"].get("total_operating_revenue") or prev["is"].get("revenue")
                ccc, pcc = curr["is"].get("operating_cost"), prev["is"].get("operating_cost")
                lines = [("rev_base", cr_v, crc, pr_v, prc), ("op_cost", cc_v, ccc, pc_v, pcc)] + [(k, _val(curr["is"], k), curr["is"].get(k), _val(prev["is"], k), prev["is"].get(k)) for k in ("selling_expenses", "admin_expenses", "operating_profit", "total_profit", "net_profit")]
                eqs = [nm for nm, v1, c1, v2, c2 in lines if nz_eq(v1, c1, v2, c2)]
                if (nz_eq(cr_v, crc, pr_v, prc) or nz_eq(cc_v, ccc, pc_v, pcc)) and len(eqs) >= 3:
                    checks.append(_mk(pid, scope, "G2", "G2-IS-00", "利润表列头倒置/复制检测", "adjacent annual IS distinct", None, None, None, "fail", "IS", f"相邻年报IS存在{len(eqs)}项非零雷同", {"code": "suspected_period_column_swap", "matched_lines": eqs}))
                elif cr_v == ZERO and pr_v == ZERO and (cc_v in (None, ZERO)) and (pc_v in (None, ZERO)) and all(k in eqs for k in ("operating_profit", "total_profit", "net_profit")):
                    checks.append(_mk(pid, scope, "G2", "G2-IS-00", "零营收利润表同额告警", "zero-rev duplicate IS", None, None, None, "warn", "IS", "双期零营收且利润三项雷同", {"code": "suspected_is_duplicate_zero_rev", "matched_lines": ["operating_profit", "total_profit", "net_profit"]}))


def _run_g3(p: Dict[str, Any], checks: List[Dict[str, Any]]) -> None:
    pid, scope = p["period_id"], p["scope"]
    if not p["notes"]:
        checks.append(_mk(pid, scope, "G3", "G3-NOTE-00", "附注明细覆盖检查", "notes non-empty", None, None, None, "skipped_missing_data", "Notes", "no notes_breakdowns")); return
    for n in p["notes"]:
        nid, st, ta, ts = n["note_id"], n["structure"], n["target_account"], n["target_statement"]
        tc = (p["bs_end"] if ts == "balance_sheet" else (p["is"] if ts == "income_statement" else p["cfs"])).get(ta)
        ccs, dcs = [c["amount"] for c in n["components"] if c["amount"] is not None], [d["amount"] for d in n["deductions"] if d["amount"] is not None]
        csum = sum((c.value for c in ccs), ZERO)
        if st != "top5_only":
            if st in ("net_after_allowance", "net_after_reclass") and any(d.value < ZERO for d in dcs):
                checks.append(_mk(pid, scope, "G3", "G3-NOTE-01", f"附注扣减符号({nid})", "deductions>=0", None, ZERO, None, "fail", n["source_ref"], "deductions存在负值", {"code": "negative_deduction_ambiguity", "sub_key": nid}))
            elif tc and ccs:
                _eq(checks, pid, scope, "G3", "G3-NOTE-01", f"附注对主表({nid}:{ta})", f"note({st})=={ta}", csum if st == "sum" else (csum - sum((d.value for d in dcs), ZERO)), tc.value, ccs + dcs + [tc], n["source_ref"], diag={"sub_key": nid})
        if n["top5"]:
            t5 = [t["amount"] for t in n["top5"] if t["amount"] is not None]
            t5s = sum((c.value for c in t5), ZERO)
            bc, basis = (n["gross_balance"], "gross_balance") if n["gross_balance"] else ((AmountCell(csum, sum((c.eps for c in ccs), ZERO), 2, ONE), "components_sum") if (st != "top5_only" and ccs) else ((tc, "main_net_fallback") if tc else (None, "none")))
            if bc and t5:
                tol = calc_tol(t5 + [bc])
                if t5s > bc.value + tol:
                    fst = "warn" if basis == "main_net_fallback" else "fail"
                    checks.append(_mk(pid, scope, "G3", "G3-TOP5-01", f"前五大上界({nid})", f"sum(top5)<={basis}", t5s, bc.value, tol, fst, n["source_ref"], "前五大合计数高于基准", {"code": "top5_compared_against_net_carrying_amount" if fst == "warn" else "top5_exceeds_gross_balance", "sub_key": nid}))
                else: checks.append(_mk(pid, scope, "G3", "G3-TOP5-01", f"前五大上界({nid})", f"sum(top5)<={basis}", t5s, bc.value, tol, "pass", n["source_ref"], "", {"basis": basis}))
                pcts = [t["share_pct"] for t in n["top5"] if t["share_pct"] is not None]
                if pcts and bc.value > ZERO and (sum(pcts, ZERO) > Decimal("100.05") or any(t["amount"] and t["share_pct"] is not None and abs(t["share_pct"] - t["amount"].value / bc.value * HUNDRED) > Decimal("0.50") for t in n["top5"])):
                    checks.append(_mk(pid, scope, "G3", "G3-TOP5-01", f"前五大占比({nid})", "share_pct一致", sum(pcts, ZERO), HUNDRED, Decimal("0.50"), "warn", n["source_ref"], "前五大占比合计超100.05%或偏差超0.50pct"))


def _run_g4(periods: List[Dict[str, Any]], checks: List[Dict[str, Any]], signals: List[Dict[str, Any]], abs_tol: Decimal) -> List[Dict[str, Any]]:
    for p in periods:
        if p["scope"] == "parent_standalone":
            for sn, bs in (("ending", p["bs_end"]), ("opening", p["bs_open"])):
                if "minority_interest" in bs and abs(bs["minority_interest"].value) > calc_tol([bs["minority_interest"]]):
                    checks.append(_mk(p["period_id"], p["scope"], "G4", "G4-BND-00", f"单体少数股东权益({sn})", "standalone.MI==0", bs["minority_interest"].value, ZERO, calc_tol([bs["minority_interest"]]), "fail", f"BS.{sn}", "单体存在非零少数股东权益", {"code": "standalone_has_minority_interest", "sub_key": sn}))
    by_d: Dict[str, Dict[str, Dict[str, Any]]] = {}
    for p in periods: by_d.setdefault(p["as_of"], {})[p["scope"]] = p
    rows: List[Dict[str, Any]] = []
    for as_of, pair in sorted(by_d.items()):
        if "consolidated" not in pair or "parent_standalone" not in pair: continue
        cons, par = pair["consolidated"], pair["parent_standalone"]
        pid = cons["period_id"]
        if "paid_in_capital" in cons["bs_end"] and "paid_in_capital" in par["bs_end"]:
            _eq(checks, pid, "consolidated", "G4", "G4-BND-01", "合并与单体实收资本", "cons.pic==parent.pic", cons["bs_end"]["paid_in_capital"].value, par["bs_end"]["paid_in_capital"].value, [cons["bs_end"]["paid_in_capital"], par["bs_end"]["paid_in_capital"]], "BS.cons/parent", diag={"sub_key": "paid_in_capital"})
        if "monetary_funds" in cons["bs_end"] and "monetary_funds" in par["bs_end"]:
            cm, pm = cons["bs_end"]["monetary_funds"], par["bs_end"]["monetary_funds"]
            tol = pair_tol(cm, pm)
            if cm.value < pm.value - tol:
                sf = cons["group_finance_company"] is False and cons["cash_pooling"] is False
                checks.append(_mk(pid, "consolidated", "G4", "G4-BND-01", "合并与单体货币资金边界", "cons.mf>=parent.mf", cm.value, pm.value, tol, "fail" if sf else "warn", "BS.cons/parent", "合并货币资金低于母公司，核查财务公司存款抵销或现金池", {"code": "cons_cash_below_parent", "sub_key": "cash_boundary"}))
            else: checks.append(_mk(pid, "consolidated", "G4", "G4-BND-01", "合并与单体货币资金边界", "cons.mf>=parent.mf", cm.value, pm.value, tol, "pass", "BS.cons/parent"))
        cl, pl = _z(cons["bs_end"], "short_term_borrowings") + _z(cons["bs_end"], "long_term_borrowings"), _z(par["bs_end"], "short_term_borrowings") + _z(par["bs_end"], "long_term_borrowings")
        ltol = calc_tol([cons["bs_end"].get(k) for k in ("short_term_borrowings", "long_term_borrowings")] + [par["bs_end"].get(k) for k in ("short_term_borrowings", "long_term_borrowings")])
        if cl < pl - ltol: checks.append(_mk(pid, "consolidated", "G4", "G4-BND-01", "合并与单体银行借款下界", "cons.loans>=parent.loans", cl, pl, ltol, "warn", "BS.cons/parent", "核查集团内委托贷款抵销"))
        cr, pr, cibd, pibd = cons["metrics"]["rev_base"], par["metrics"]["rev_base"], cons["metrics"]["fin_broad_ibd"], par["metrics"]["fin_broad_ibd"]
        cc, pc, pta = _val(cons["bs_end"], "monetary_funds"), _val(par["bs_end"], "monetary_funds"), _val(par["bs_end"], "total_assets")
        hr = ((_z(par["bs_end"], "long_term_equity_investments") + _z(par["bs_end"], "other_receivables")) / pta) if (pta and pta > ZERO) else None
        rows.append({"as_of": as_of, "consolidated_period_id": cons["period_id"], "parent_period_id": par["period_id"], "parent_revenue_share": fmt_dec(pr / cr, 4) if (pr is not None and cr and cr > ZERO) else None, "parent_net_profit": fmt_dec(_val(par["is"], "net_profit")), "cons_net_profit": fmt_dec(_val(cons["is"], "net_profit")), "parent_cash_share": fmt_dec(pc / cc, 4) if (pc is not None and cc and cc > ZERO) else None, "parent_ibd": fmt_dec(pibd), "cons_ibd": fmt_dec(cibd), "cons_minus_parent_ibd": fmt_dec(cibd - pibd) if (cibd is not None and pibd is not None) else None, "parent_ibd_share": fmt_dec(pibd / cibd, 4) if (pibd is not None and cibd and cibd > ZERO) else None, "parent_holding_asset_ratio": fmt_dec(hr, 4)})
        if pr == ZERO and cr and cr > ZERO:
            signals.append({"period_id": par["period_id"], "signal_id": "MS-HOLD-001", "rule": "parent_zero_revenue_holding", "verdict": "material_attention", "data": {"parent_revenue": "0.00", "consolidated_revenue": fmt_dec(cr), "parent_holding_asset_ratio": fmt_dec(hr, 4)}, "trigger": "母公司单体零营收而合并有营收", "source_refs": [f"financial-evidence:{par['period_id']}:IS", f"financial-evidence:{cons['period_id']}:IS"], "follow_up": "核实母公司偿债来源及子公司分红能力", "generated_by": "reconcile_statements"})
        if cibd is not None and pibd is not None and abs(cibd - pibd) > abs_tol:
            st, note = ("pass", "已提供合并抵销工作底稿，差额按底稿归因") if cons["consolidation_workpaper_provided"] else ("scope_divergence_observed", "合并口径有息负债与母公司单体存在显著差额，系不同报表合并范围下的已观察差异；因缺失合并抵销工作底稿及下属子公司逐笔借款清单，具体业务与会计成因待核实，严禁在无底稿支撑时直接断言全部由子公司承担。")
            checks.append(_mk(pid, "consolidated", "G4", "G4-BND-02", "合并与单体有息负债差额", "cons_ibd-parent_ibd", cibd, pibd, abs_tol, st, "BS.cons/parent", note))
    return rows


def _run_g6(p: Dict[str, Any], checks: List[Dict[str, Any]], abs_tol: Decimal, rel_tol: Decimal) -> None:
    bf = p["bank_flow"]
    if not bf or bf["ending_balance_total"] is None: return
    pid, scope = p["period_id"], p["scope"]
    if bf["as_of"] != p["as_of"]:
        checks.append(_mk(pid, scope, "G6", "G6-FLOW-01", "银行流水对账(跨日阻断)", "bf.as_of==p.as_of", None, None, None, "skipped_cross_date", bf["source_ref"], "跨日阻断")); return
    fv, basis = (p["metrics"]["note_bank_deposit"], "bank_deposit_note_basis") if p["metrics"]["note_bank_deposit"] is not None else (_val(p["bs_end"], "monetary_funds"), "monetary_funds_gross_basis")
    if fv is None: return
    bv = bf["ending_balance_total"].value
    if bf["accounts_coverage"] != "complete_confirmed":
        checks.append(_mk(pid, scope, "G6", "G6-FLOW-01", "银行流水对账(部分覆盖)", f"fin({basis}) vs flow", fv, bv, abs_tol, "coverage_limited_diff", bf["source_ref"], "需补人行已开立账户清单、全部询证函及余额调节表", {"basis": basis}))
    else:
        th = max(abs_tol, rel_tol * max(abs(fv), abs(bv)))
        checks.append(_mk(pid, scope, "G6", "G6-FLOW-01", "银行流水对账(全账户确认)", f"fin({basis})==flow", fv, bv, th, "material_mismatch" if abs(fv - bv) > th else "pass", bf["source_ref"], "", {"basis": basis}))


def _run_g7(periods: List[Dict[str, Any]], ratios: List[Dict[str, Any]], signals: List[Dict[str, Any]], sd_gua: Dict[str, Dict[str, Optional[Decimal]]]) -> None:
    add_r = lambda pid, nm, v, pl=4, bs="": ratios.append({"period_id": pid, "name": nm, "value": fmt_dec(v, pl) if v is not None else None, "status": "computed" if v is not None else "not_applicable", "basis": bs, "generated_by": "reconcile_statements"})
    add_s = lambda pid, sid, rl, vd, dt, tr, ref, fu: signals.append({"period_id": pid, "signal_id": sid, "rule": rl, "verdict": vd, "data": dt, "trigger": tr, "source_refs": [ref], "follow_up": fu, "generated_by": "reconcile_statements"})
    by_yoy = {(p["scope"], p["period_type"], p["as_of_date"].year, p["as_of_date"].month, p["as_of_date"].day): p for p in periods}

    for p in periods:
        pid, scope, fmt = p["period_id"], p["scope"], p["statement_format"]
        bs_e, bs_o, is_m, cfs, adj, m = p["bs_end"], p["bs_open"], p["is"], p["cfs"], p["supp_adj"], p["metrics"]
        ca, cl, ta, tl, te, mf, inv = _val(bs_e, "current_assets_total"), _val(bs_e, "current_liabilities_total"), _val(bs_e, "total_assets"), _val(bs_e, "total_liabilities"), _val(bs_e, "total_equity"), _val(bs_e, "monetary_funds"), _val(bs_e, "inventories")
        rev_b, op_c, op_p, tp, np_v, ocf, capex, sc = m["rev_base"], m["op_cost"], _val(is_m, "operating_profit"), _val(is_m, "total_profit"), _val(is_m, "net_profit"), _val(cfs, "operating_net"), _val(cfs, "capex_cash_paid"), _val(cfs, "cash_received_from_sales")
        sd, broad = m["short_debt"], m["fin_broad_ibd"]
        uc = (mf - m["note_restricted_and_non_ce"]) if (mf is not None and m["note_restricted_and_non_ce"] is not None) else _val(cfs, "ending_cash_equivalents")
        cb = "gross_cash_basis" if (uc is None and mf is not None) else ""
        uc = mf if cb else uc
        c2sd = (uc / sd) if (uc is not None and sd and sd > ZERO) else None
        add_r(pid, "current_ratio", ca / cl if (ca is not None and cl and cl > ZERO) else None)
        add_r(pid, "quick_ratio", (ca - (inv or ZERO)) / cl if (ca is not None and cl and cl > ZERO) else None, bs="inventories_missing_as_0" if inv is None else "")
        add_r(pid, "cash_ratio", mf / cl if (mf is not None and cl and cl > ZERO) else None)
        add_r(pid, "debt_to_assets", tl / ta if (tl is not None and ta and ta > ZERO) else None)
        add_r(pid, "ibd_narrow", m["fin_narrow_debt"], 2, "includes_lease_due_within_1y_if_any" if m["d1y_fallback"] else "")
        add_r(pid, "ibd_broad", broad, 2)
        add_r(pid, "short_term_debt_share", sd / broad if (sd is not None and broad and broad > ZERO) else None)
        add_r(pid, "cash_to_short_debt", c2sd, bs=cb)
        add_r(pid, "gross_margin", (rev_b - op_c) / rev_b if (rev_b and rev_b > ZERO and op_c is not None) else None)
        add_r(pid, "operating_margin", op_p / rev_b if (rev_b and rev_b > ZERO and op_p is not None) else None)
        add_r(pid, "net_margin", np_v / rev_b if (rev_b and rev_b > ZERO and np_v is not None) else None)
        en = _val(is_m, "net_profit_attributable_to_parent") if scope == "consolidated" else np_v
        ee, eo = (_val(bs_e, "equity_attributable_to_parent"), _val(bs_o, "equity_attributable_to_parent")) if scope == "consolidated" else (te, _val(bs_o, "total_equity"))
        ed = ((ee + eo) / Decimal("2")) if (ee is not None and eo is not None) else ee
        rb = [b for b, cond in (("ending_equity_basis", ee is not None and eo is None), ("interim_unannualized", p["period_type"] == "interim"), ("includes_perpetual_instruments", _z(bs_e, "other_equity_instruments") > ZERO)) if cond]
        add_r(pid, "roe", en / ed if (en is not None and ed and ed > ZERO) else None, bs=",".join(rb))
        ocf_np, sc_rev = (ocf / np_v if (ocf is not None and np_v and np_v > ZERO) else None), (sc / rev_b if (sc is not None and rev_b and rev_b > ZERO) else None)
        add_r(pid, "ocf_to_net_profit", ocf_np)
        add_r(pid, "sales_cash_to_revenue", sc_rev)
        add_r(pid, "free_cash_flow", ocf - capex if (ocf is not None and capex is not None) else None, 2)
        ie = _val(is_m, "net_interest_expense_small") if fmt == "cas_small" else _val(is_m, "interest_expense")
        add_r(pid, "interest_coverage", (tp + ie) / ie if (tp is not None and ie is not None and ie > ZERO) else None, bs="net_interest_basis,excl_capitalized_interest" if fmt == "cas_small" else "excl_capitalized_interest")
        daks = ("depreciation_fixed_assets", "depreciation_rou", "depreciation_fixed_and_rou", "depreciation_oil_bio_ip", "amortization_intangible", "amortization_lt_deferred")
        add_r(pid, "ebitda", (tp + ie + sum((adj[k].value for k in daks if k in adj), ZERO)) if (tp is not None and ie is not None and any(k in adj for k in daks)) else None, 2, "net_interest_basis" if fmt == "cas_small" else "")

        add_s(pid, "MS-CF-001", "sales_cash_to_revenue", "unavailable" if sc_rev is None else ("material_attention" if sc_rev < Decimal("0.60") else ("attention" if sc_rev < Decimal("0.80") else "pass")), {"ratio": fmt_dec(sc_rev, 4)}, f"收现比 {fmt_dec(sc_rev, 4)}", f"financial-evidence:{pid}:CFS", "核查应收账龄、票据背书与收入真实性")
        add_s(pid, "MS-CF-002", "ocf_to_net_profit", "unavailable" if ocf_np is None else ("material_attention" if ocf_np < ZERO else ("attention" if ocf_np < Decimal("0.50") else "pass")), {"ratio": fmt_dec(ocf_np, 4)}, f"净现比 {fmt_dec(ocf_np, 4)}", f"financial-evidence:{pid}:CFS", "核查存货、应收占用及非现金损益")
        rb_v, r_tag = (m["note_restricted_and_non_ce"], "note_restricted") if m["note_restricted_and_non_ce"] is not None else ((max(ZERO, m["implied_non_ce"]), "implied_upper_bound") if m["implied_non_ce"] is not None else (None, ""))
        rc_r = (rb_v / mf) if (rb_v is not None and mf and mf > ZERO) else None
        add_s(pid, "MS-CASH-001", "restricted_cash_ratio", "unavailable" if rc_r is None else ("material_attention" if rc_r > Decimal("0.50") else ("attention" if rc_r > Decimal("0.30") else "pass")), {"ratio": fmt_dec(rc_r, 4), "basis": r_tag}, f"受限资金占比 {fmt_dec(rc_r, 4)}", f"financial-evidence:{pid}:BS", "核查受限资金用途与保证金比例")
        if sd == ZERO: add_s(pid, "MS-DEBT-001", "cash_to_short_debt", "pass", {"short_debt": "0.00"}, "无短期有息负债", f"financial-evidence:{pid}:BS", "关注长期债务到期分布")
        else: add_s(pid, "MS-DEBT-001", "cash_to_short_debt", "unavailable" if c2sd is None else ("material_attention" if c2sd < ONE else ("attention" if c2sd < Decimal("1.5") else "pass")), {"ratio": fmt_dec(c2sd, 4), "basis": cb}, f"现金短债比 {fmt_dec(c2sd, 4)}", f"financial-evidence:{pid}:BS", "核查短期续贷与可用授信")
        d = p["as_of_date"]
        py = by_yoy.get((scope, p["period_type"], d.year - 1, d.month, d.day))
        ac, ap, rp = _val(bs_e, "accounts_receivable"), (_val(py["bs_end"], "accounts_receivable") if py else None), (py["metrics"]["rev_base"] if py else None)
        if py and ac is not None and ap and ap > ZERO and rev_b is not None and rp and rp > ZERO and ta and ta > ZERO:
            ay, ry, ata = (ac - ap) / ap, (rev_b - rp) / rp, ac / ta
            add_s(pid, "MS-AR-001", "receivables_growth", "material_attention" if (ay - ry > Decimal("0.20") and ata > Decimal("0.10")) else "pass", {"ar_yoy": fmt_dec(ay, 4), "rev_yoy": fmt_dec(ry, 4), "ar_to_assets": fmt_dec(ata, 4), "broad_ar": fmt_dec(ac + _z(bs_e, "notes_receivable") + _z(bs_e, "contract_assets"))}, f"AR增速 {fmt_dec(ay, 4)} vs 营收增速 {fmt_dec(ry, 4)}", f"financial-evidence:{pid}:BS", "核查信用政策、前五大账龄及期后回款")
        else: add_s(pid, "MS-AR-001", "receivables_growth", "unavailable", {}, "缺严格同比期或分母<=0", f"financial-evidence:{pid}:BS", "补齐上年同期报表")
        if ta and ta > ZERO and ("other_receivables" in bs_e or "other_payables" in bs_e):
            orr, opr = _z(bs_e, "other_receivables") / ta, _z(bs_e, "other_payables") / ta
            mxr = max(orr, opr)
            add_s(pid, "MS-OR-001", "other_receivables_or_payables_concentration", "material_attention" if mxr > Decimal("0.25") else ("attention" if mxr > Decimal("0.10") else "pass"), {"other_receivables_to_ta": fmt_dec(orr, 4), "other_payables_to_ta": fmt_dec(opr, 4)}, f"其他应收/应付占比最大 {fmt_dec(mxr, 4)}", f"financial-evidence:{pid}:BS", "穿透核查关联方资金拆借与往来对象")
        else: add_s(pid, "MS-OR-001", "other_receivables_or_payables_concentration", "unavailable", {}, "缺总资产或往来科目", f"financial-evidence:{pid}:BS", "补齐往来科目")
        fg = p["contingencies"]["external_guarantee_balance"]
        if te and te > ZERO and fg is not None:
            gr = fg / te
            add_s(pid, "MS-GUA-001", "external_guarantee_to_equity", "material_attention" if gr > Decimal("0.50") else ("attention" if gr > Decimal("0.20") else "pass"), {"guarantee_to_equity": fmt_dec(gr, 4), "basis": "financial_contingencies"}, f"对外担保/净资产 {fmt_dec(gr, 4)}", f"financial-evidence:{pid}:contingencies", "核查被担保方资质与反担保措施")
        elif te and te > ZERO and pid in sd_gua and any(v is not None for v in sd_gua[pid].values()):
            ob, gt = sd_gua[pid]["other_borrower"], sd_gua[pid]["guarantee_tx"]
            obr, gtr = (ob / te if ob is not None else None), (gt / te if gt is not None else None)
            mxg = max(x for x in (obr, gtr) if x is not None)
            add_s(pid, "MS-GUA-001", "external_guarantee_to_equity", "material_attention" if mxg > Decimal("0.50") else ("attention" if mxg > Decimal("0.20") else "pass"), {"other_borrower_to_equity": fmt_dec(obr, 4), "guarantee_tx_to_equity": fmt_dec(gtr, 4), "basis": "creditbundle_separated"}, f"征信分列担保占净资产最大 {fmt_dec(mxg, 4)}", f"financial-evidence:{pid}:G5-CH-03", "核查两类征信担保明细")
        else: add_s(pid, "MS-GUA-001", "external_guarantee_to_equity", "unavailable", {}, "未披露担保或净资产<=0", f"financial-evidence:{pid}:contingencies", "获取对外担保清单及同期征信")


def run_engine(raw_text: str, cb_text: Optional[str] = None, abs_tol: Decimal = DEFAULT_ABS_TOL, rel_tol: Decimal = DEFAULT_REL_TOL, zero_tol: Decimal = DEFAULT_ZERO_TOL) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    try: calc_tree, raw_tree = json.loads(raw_text, parse_float=Decimal), json.loads(raw_text)
    except Exception as exc: raise InputValidationError("invalid_json", f"Cannot parse JSON: {exc}", "$") from exc
    if not isinstance(calc_tree, dict) or calc_tree.get("bundle_version") != "financial-evidence.v1":
        raise InputValidationError("invalid_bundle_version", "bundle_version must be financial-evidence.v1", "$.bundle_version")
    subj = calc_tree.get("subject")
    if not isinstance(subj, dict) or not subj.get("name") or not subj.get("scope"):
        raise InputValidationError("invalid_subject", "subject.name and subject.scope required", "$.subject")
    def_sc = normalize_scope(subj.get("scope"), "consolidated", "$.subject.scope")
    up = calc_tree.get("unit_policy") if isinstance(calc_tree.get("unit_policy"), dict) else {}
    def_u, def_d, r_periods = str(up.get("default_unit") or "yuan"), up.get("source_decimals"), calc_tree.get("periods")
    if not isinstance(r_periods, list): raise InputValidationError("invalid_periods", "periods must be a list", "$.periods")
    checks, gaps, ratios, signals, challenges, periods, seen = [], [], [], [], [], [], set()
    for i, rp in enumerate(r_periods):
        if not isinstance(rp, dict): raise InputValidationError("invalid_period", "period must be object", f"periods[{i}]")
        p = _parse_period(i, rp, def_sc, def_u, def_d, checks, gaps)
        if p["period_id"] in seen: raise InputValidationError("duplicate_period_id", f"Duplicate period_id '{p['period_id']}'", f"periods[{i}].period_id")
        seen.add(p["period_id"]); _compute_metrics(p); periods.append(p)
    if calc_tree.get("statements") and not any(p["bs_end"] or p["is"] or p["cfs"] for p in periods):
        raise InputValidationError("legacy_root_statements_unsupported", "Migrate root statements into periods[].statements", "$.statements")
    for p in periods:
        _run_g1a(p, checks); _run_g1b(p, checks); _run_g3(p, checks); _run_g6(p, checks, abs_tol, rel_tol)
    bs03 = [p["period_id"] for p in periods if p["bs03_executed"]]
    if not bs03: raise InputValidationError("no_reconcilable_statements", "No period executed G1-BS-03", "$.periods")
    _run_g2(periods, checks)
    cvp = _run_g4(periods, checks, signals, abs_tol)
    sd_gua: Dict[str, Dict[str, Optional[Decimal]]] = {}
    if cb_text is not None:
        try: cb_tree = json.loads(cb_text, parse_float=Decimal)
        except Exception as exc: raise InputValidationError("invalid_creditbundle_json", f"Cannot parse creditbundle: {exc}", "creditbundle") from exc
        if not isinstance(cb_tree, dict): raise InputValidationError("invalid_creditbundle_json", "creditbundle must be object", "creditbundle")
        g5c, g5ch, sd_gua = run_g5_credit_checks(subj, periods, cb_tree, abs_tol, rel_tol, zero_tol)
        checks.extend(g5c); challenges.extend(g5ch)
    seen_gaps = {(g["period"], g["check_id"]) for g in gaps}
    for c in checks:
        if c["status"] == "skipped_missing_data" and (c["period"], c["check_id"]) not in seen_gaps:
            seen_gaps.add((c["period"], c["check_id"])); gaps.append({"period": c["period"], "check_id": c["check_id"], "reason": c["notes"] or c["check_name"]})
    _run_g7(periods, ratios, signals, sd_gua)
    summary = build_summary(checks, gaps, any(p["bs_partial"] or p["cfs_partial"] for p in periods), bs03)
    return {"engine_version": ENGINE_VERSION, "summary": summary, "checks": checks, "consolidated_vs_parent": cvp, "challenge_results": challenges, "ratios": ratios, "risk_signals": signals, "coverage_gaps": gaps}, raw_tree


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Deterministic financial statement reconciliation engine")
    ap.add_argument("--bundle", type=Path, required=True); ap.add_argument("--creditbundle", type=Path, default=None)
    ap.add_argument("--out-dir", type=Path, default=None); ap.add_argument("--enrich-bundle", action="store_true")
    ap.add_argument("--challenge-abs-tol", type=str, default=str(DEFAULT_ABS_TOL)); ap.add_argument("--challenge-rel-tol", type=str, default=str(DEFAULT_REL_TOL)); ap.add_argument("--zero-mismatch-tol", type=str, default=str(DEFAULT_ZERO_TOL))
    args = ap.parse_args(argv)
    try:
        if not args.bundle.is_file(): raise InputValidationError("file_not_found", f"Bundle not found: {args.bundle}", "--bundle")
        if args.creditbundle is not None and not args.creditbundle.is_file(): raise InputValidationError("file_not_found", f"Creditbundle not found: {args.creditbundle}", "--creditbundle")
        report, raw_tree = run_engine(args.bundle.read_text(encoding="utf-8"), args.creditbundle.read_text(encoding="utf-8") if args.creditbundle is not None else None, parse_decimal_raw(args.challenge_abs_tol, "--challenge-abs-tol") or DEFAULT_ABS_TOL, parse_decimal_raw(args.challenge_rel_tol, "--challenge-rel-tol") or DEFAULT_REL_TOL, parse_decimal_raw(args.zero_mismatch_tol, "--zero-mismatch-tol") or DEFAULT_ZERO_TOL)
    except InputValidationError as exc: print(f"INPUT ERROR: {exc}", file=sys.stderr); return 1
    if args.out_dir is not None: write_outputs(args.out_dir, report)
    if args.enrich_bundle: enrich_bundle_atomic(args.bundle, raw_tree, report)
    s = report["summary"]
    print(f"reconciliation complete: status={s['summary_status']} executed={s['executed_checks']} hard_fails={s['hard_fails']} upstream_fails={s['upstream_creditbundle_fails']}")
    return 2 if (s["hard_fails"] > 0 or s["upstream_creditbundle_fails"] > 0) else 0


if __name__ == "__main__":
    sys.exit(main())
