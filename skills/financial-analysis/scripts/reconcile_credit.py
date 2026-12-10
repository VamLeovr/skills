#!/usr/bin/env python3
"""G5 creditbundle.v1 dual-channel reconciliation, USCC gate, and challenge_results projection."""

from __future__ import annotations

import datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Sequence, Tuple

from reconcile_catalog import (
    InputValidationError,
    ZERO,
    calc_tol,
    classify_credit_product,
    fmt_dec,
    parse_amount,
    parse_iso_date,
    unpack_bank_summary_row,
    unpack_credit_record,
)


def _mk_check(
    pid: str, scope: str, cid: str, name: str, formula: str,
    actual: Optional[Decimal], expected: Optional[Decimal], tol: Optional[Decimal],
    status: str, source: str, notes: str = "", diag: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    diff = (actual - expected) if (actual is not None and expected is not None) else None
    return {
        "period": pid, "scope": scope, "group": "G5", "check_id": cid, "check_name": name,
        "formula": formula, "actual": fmt_dec(actual), "expected": fmt_dec(expected),
        "difference": fmt_dec(diff), "tolerance": fmt_dec(tol), "status": status,
        "source": source, "notes": notes, "diagnostics": diag or {},
    }


def _dedupe_refs(refs: Sequence[Optional[str]], fallback: str) -> List[str]:
    out = list(dict.fromkeys(r for r in refs if r))
    if fallback not in out:
        out.append(fallback)
    return out


def _is_material(fin: Decimal, ext: Decimal, abs_tol: Decimal, rel_tol: Decimal, zero_tol: Decimal) -> bool:
    if abs(fin - ext) > max(abs_tol, rel_tol * max(abs(fin), abs(ext))):
        return True
    return (fin == ZERO and abs(ext) > zero_tol) or (ext == ZERO and abs(fin) > zero_tol)


def _project_challenge(
    chk: Dict[str, Any], as_of: str, source_refs: List[str],
    action: str = "", scope_note: Optional[str] = None,
) -> Dict[str, Any]:
    st = chk["status"]
    proj = "match" if st == "pass" else ("material_mismatch" if st in ("material_mismatch", "scope_divergence_observed") else "unavailable")
    entry: Dict[str, Any] = {
        "check_id": chk["check_id"], "period_id": chk["period"], "item": chk["check_name"],
        "as_of": as_of, "status": proj, "financial_value": chk["actual"],
        "external_value": chk["expected"], "difference": chk["difference"],
        "source_refs": source_refs, "notes": chk["notes"], "generated_by": "reconcile_statements",
    }
    if proj == "material_mismatch":
        entry["verification_action"] = action or "请取得同期明细台账、对账单及会计底稿核实差异成因。"
    if scope_note:
        entry["scope_mismatch_note"] = scope_note
    return entry


def _check_upstream_ch05(cb: Dict[str, Any], unit: str) -> List[Dict[str, Any]]:
    checks: List[Dict[str, Any]] = []
    bl = cb.get("bank_ledger") if isinstance(cb.get("bank_ledger"), dict) else {}
    rows = [unpack_bank_summary_row(r, unit, f"creditbundle.bank_ledger.bank_summary[{i}]") for i, r in enumerate(bl.get("bank_summary") or []) if isinstance(r, dict)]
    derived = [r["bank"] or f"row_{i}" for i, r in enumerate(rows) if r["quota_derived"]]
    if derived:
        checks.append(_mk_check("creditbundle", "upstream", "G5-CH-05", "上游授信台账禁止派生额度", "credit_quota.status != 'derived'", None, None, None, "upstream_fail", "creditbundle.v1", f"检测到派生授信额度: {', '.join(derived)}", {"code": "derived_credit_quota", "banks": derived}))

    summary = cb.get("summary") if isinstance(cb.get("summary"), dict) else {}
    tkey = next((k for k in ("bank_ledger_used_total", "total_used_amount", "used_amount_total") if summary.get(k) is not None), None)
    if tkey is not None and rows:
        rep = parse_amount(summary[tkey], unit, None, f"creditbundle.summary.{tkey}")
        rsum = sum((r["used_amount"] for r in rows if r["used_amount"] is not None), ZERO)
        tol = calc_tol([r["used_amount_cell"] for r in rows if r["used_amount_cell"] is not None] + [rep])
        if rep is not None and abs(rsum - rep.value) > tol:
            checks.append(_mk_check("creditbundle", "upstream", "G5-CH-05", "上游授信已用总额自洽核验", f"sum(used_amount) == summary.{tkey}", rsum, rep.value, tol, "upstream_fail", "creditbundle.v1", "授信台账分项已用之和与 summary 总额不一致", {"code": "bank_ledger_total_mismatch"}))

    cr = cb.get("credit_report") if isinstance(cb.get("credit_report"), dict) else {}
    for arr_name in ("direct_unsettled", "other_borrower_responsibility", "guarantee_transaction_responsibility"):
        seen: set[str] = set()
        dups: List[str] = []
        for item in (cr.get(arr_name) if isinstance(cr.get(arr_name), list) else []):
            if not isinstance(item, dict):
                continue
            nf = item.get("normalized_fields") if isinstance(item.get("normalized_fields"), dict) else {}
            rid = item.get("record_id") or nf.get("record_id")
            if isinstance(rid, str) and rid.strip():
                if rid in seen and rid not in dups:
                    dups.append(rid)
                seen.add(rid)
        if dups:
            checks.append(_mk_check("creditbundle", "upstream", "G5-CH-05", f"上游征信 {arr_name} 重复 record_id", "unique(record_id)", None, None, None, "upstream_fail", "creditbundle.v1", f"{arr_name} 存在重复 record_id: {', '.join(dups)}", {"code": "duplicate_record_id", "array": arr_name, "record_ids": dups}))

    if not checks:
        checks.append(_mk_check("creditbundle", "upstream", "G5-CH-05", "上游 creditbundle 自洽复核", "source-faithful & unique record_id", None, None, None, "pass", "creditbundle.v1", "上游 creditbundle 自洽核验通过"))
    return checks


def run_g5_credit_checks(
    fin_subject: Dict[str, Any], periods_ctx: List[Dict[str, Any]], cb: Dict[str, Any],
    abs_tol: Decimal, rel_tol: Decimal, zero_tol: Decimal,
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Dict[str, Optional[Decimal]]]]:
    if cb.get("bundle_version") != "creditbundle.v1":
        raise InputValidationError("invalid_creditbundle_version", f"Expected creditbundle.v1, got {cb.get('bundle_version')!r}", "creditbundle.bundle_version")
    up = cb.get("unit_policy") if isinstance(cb.get("unit_policy"), dict) else {}
    unit = str(up.get("canonical_unit") or up.get("source_unit") or "yuan")
    checks: List[Dict[str, Any]] = _check_upstream_ch05(cb, unit)
    challenges: List[Dict[str, Any]] = []
    same_date_guarantees: Dict[str, Dict[str, Optional[Decimal]]] = {}

    fin_uscc = fin_subject.get("uscc").strip() if isinstance(fin_subject.get("uscc"), str) else ""
    cb_subj = cb.get("subject") if isinstance(cb.get("subject"), dict) else {}
    cb_uscc = cb_subj.get("uscc").strip() if isinstance(cb_subj.get("uscc"), str) else ""
    if fin_uscc and cb_uscc and fin_uscc != cb_uscc:
        ref_p = periods_ctx[-1] if periods_ctx else {"period_id": "unknown", "as_of": "", "scope": "consolidated"}
        chk = _mk_check(ref_p["period_id"], ref_p["scope"], "G5-CH-01", "主体 USCC 一致性闸门", "fin.uscc == cb.uscc", None, None, None, "skipped_subject_mismatch", "creditbundle.v1", f"财报 USCC({fin_uscc}) 与 creditbundle USCC({cb_uscc}) 不一致")
        checks.append(chk)
        challenges.append(_project_challenge(chk, ref_p["as_of"], _dedupe_refs([], f"financial-evidence:{ref_p['period_id']}:G5-CH-01")))
        return checks, challenges, same_date_guarantees

    as_of_b = cb.get("as_of") if isinstance(cb.get("as_of"), dict) else {}
    cr_date = parse_iso_date(as_of_b["credit_report"], "creditbundle.as_of.credit_report") if as_of_b.get("credit_report") else None
    bl = cb.get("bank_ledger") if isinstance(cb.get("bank_ledger"), dict) else {}
    bl_rows = [unpack_bank_summary_row(r, unit, f"creditbundle.bank_ledger.bank_summary[{i}]") for i, r in enumerate(bl.get("bank_summary") or []) if isinstance(r, dict)]
    bl_mixed = False
    if as_of_b.get("bank_ledger"):
        bl_date: Optional[datetime.date] = parse_iso_date(as_of_b["bank_ledger"], "creditbundle.as_of.bank_ledger")
    else:
        rdates = sorted({r["as_of"] for r in bl_rows if r["as_of"]})
        bl_date = parse_iso_date(rdates[0], "bank_summary[].as_of") if len(rdates) == 1 else None
        bl_mixed = len(rdates) >= 2

    cb_scope_unknown = str(cb_subj.get("scope") or "").strip().lower() == "unknown"
    latest_p = max(periods_ctx, key=lambda p: p["as_of_date"]) if periods_ctx else None

    def find_period(td: datetime.date, pref: str) -> Tuple[Optional[Dict[str, Any]], bool]:
        sd = [p for p in periods_ctx if p["as_of_date"] == td]
        if not sd:
            return None, False
        for p in sd:
            if p["scope"] == pref:
                return p, False
        return sd[0], True

    def add_pair(
        p: Dict[str, Any], cid: str, name: str, formula: str, fin_v: Decimal, ext_v: Decimal,
        src: str, refs: Sequence[Optional[str]], fb_ref: str, action: str,
        ext_scope: str, allow_dir: bool, note_ok: str, note_mis: str,
        scope_note: Optional[str] = None, diag: Optional[Dict[str, Any]] = None,
    ) -> None:
        cross_scope = p["scope"] != ext_scope
        mat = _is_material(fin_v, ext_v, abs_tol, rel_tol, zero_tol)
        if not mat:
            st, note = "pass", note_ok
        elif cross_scope and allow_dir:
            if p["scope"] == "consolidated" and ext_scope == "parent_standalone":
                cons_val, standalone_val = fin_v, ext_v
            elif p["scope"] == "parent_standalone" and ext_scope == "consolidated":
                cons_val, standalone_val = ext_v, fin_v
            else:
                cons_val = standalone_val = None
            if cons_val is not None and standalone_val is not None and cons_val > standalone_val and not p["consolidation_workpaper_provided"]:
                st, note = "scope_divergence_observed", "合并口径高于单体数据且缺合并抵销底稿，属不同合并范围下的已观察差异"
            else:
                st, note = "material_mismatch", note_mis
        else:
            st, note = "material_mismatch", note_mis
        chk = _mk_check(p["period_id"], p["scope"], cid, name, formula, fin_v, ext_v, abs_tol, st, src, note, diag)
        checks.append(chk)
        challenges.append(_project_challenge(chk, p["as_of"], _dedupe_refs(refs, fb_ref), action, scope_note if st == "scope_divergence_observed" else None))

    # ---- Channel A: credit_report (fixed parent_standalone) ----
    cr = cb.get("credit_report") if isinstance(cb.get("credit_report"), dict) else {}
    if cr_date is not None:
        tp, is_cross = find_period(cr_date, "parent_standalone")
        if tp is None:
            delta = (cr_date - latest_p["as_of_date"]).days if latest_p else None
            pid = latest_p["period_id"] if latest_p else "unknown"
            chk = _mk_check(pid, latest_p["scope"] if latest_p else "consolidated", "G5-CH-01", "通道A 征信报告日期核验（跨日阻断）", "credit_report.as_of == financial.as_of", None, None, None, "skipped_cross_date", "credit_report", f"征信日 {cr_date.isoformat()} 跨日(delta_days={delta})，阻断强勾", {"delta_days": delta, "credit_report_as_of": cr_date.isoformat()})
            checks.append(chk)
            challenges.append(_project_challenge(chk, cr_date.isoformat(), _dedupe_refs([], f"financial-evidence:{pid}:G5-CH-01")))
        else:
            pid, p_as_of = tp["period_id"], tp["as_of"]
            sc_note = "通道A人行征信为单一法人(parent_standalone)口径，与合并财报跨口径比对" if is_cross else None
            has_du = isinstance(cr.get("direct_unsettled"), list)
            if not has_du:
                chk = _mk_check(pid, tp["scope"], "G5-CH-01", "通道A 有息负债核对（征信贷款）", "fin_narrow_debt == cr_loans", None, None, abs_tol, "skipped_missing_data", "credit_report", "credit_report.direct_unsettled 缺失")
                checks.append(chk)
                challenges.append(_project_challenge(chk, p_as_of, _dedupe_refs([], f"financial-evidence:{pid}:G5-CH-01")))
            else:
                du_recs = [u for i, r in enumerate(cr["direct_unsettled"]) for u in [unpack_credit_record(r, unit, f"credit_report.direct_unsettled[{i}]")] if u is not None]
                loan_sum = ba_sum = min_dep = ZERO
                has_dep = False
                excluded: List[str] = []
                refs_l: List[Optional[str]] = []
                refs_b: List[Optional[str]] = []
                for rec in du_recs:
                    bal = rec["balance"]
                    if bal is None:
                        continue
                    if rec["deposit_ratio"] is not None:
                        min_dep += bal * rec["deposit_ratio"]
                        has_dep = True
                    cat = classify_credit_product(rec["product"])
                    if cat == "excluded":
                        excluded.append(rec["product"] or "excluded")
                    elif cat == "bank_acceptance":
                        ba_sum += bal; refs_b.append(rec["source_ref"])
                    else:
                        loan_sum += bal; refs_l.append(rec["source_ref"])
                if tp["metrics"]["fin_narrow_debt"] is not None:
                    add_pair(tp, "G5-CH-01", "通道A 有息负债核对（征信贷款）", "fin_narrow_debt == cr_loans", tp["metrics"]["fin_narrow_debt"], loan_sum, "credit_report", refs_l, f"financial-evidence:{pid}:fin_narrow_debt", "核对逐笔借款合同、一年内到期非流动负债及征信未结清贷款明细", "parent_standalone", True, "同日征信贷款与财报窄口径有息负债一致", "同日财报窄口径有息负债与征信贷款存在实质差异", sc_note, {"excluded_products": excluded})
                if tp["metrics"]["bank_acceptance"] is not None:
                    add_pair(tp, "G5-CH-02", "通道A 银行承兑汇票核对", "fin_bank_acceptance == cr_bank_acceptance", tp["metrics"]["bank_acceptance"], ba_sum, "credit_report", refs_b, f"financial-evidence:{pid}:notes_payable", "取得票据台账、商承/银承拆分明细及期末未到期票据清单核对", "parent_standalone", True, "同日应付票据(银承)与征信银承一致", "同日财报应付票据与征信银承余额存在实质差异", sc_note)
                if has_dep and min_dep > ZERO:
                    fin_r = tp["metrics"]["note_restricted_and_non_ce"]
                    basis = "货币资金附注受限余额"
                    if fin_r is None:
                        fin_r = tp["metrics"]["implied_non_ce"]
                        basis = "隐含非现金等价物上限（受限资金上界）"
                    if fin_r is not None:
                        sf = min_dep - fin_r
                        st_d = "material_mismatch" if (sf > abs_tol and sf > rel_tol * min_dep) else "pass"
                        chk_d = _mk_check(pid, tp["scope"], "G5-CH-04", "通道A 受限保证金下限核对", "fin_restricted >= sum(bal * ratio)", fin_r, min_dep, abs_tol, st_d, "credit_report", f"财报口径：{basis}")
                        checks.append(chk_d)
                        challenges.append(_project_challenge(chk_d, p_as_of, _dedupe_refs(refs_l + refs_b, f"financial-evidence:{pid}:monetary_funds"), "核查全部银行保证金账户、质押定期存单与货币资金受限附注完整性"))

            # CH-03 External guarantees (strictly separated; balance-first, never summed)
            ob_recs = [u for i, r in enumerate(cr["other_borrower_responsibility"]) for u in [unpack_credit_record(r, unit, f"credit_report.other_borrower[{i}]")] if u is not None] if isinstance(cr.get("other_borrower_responsibility"), list) else None
            gt_recs = [u for i, r in enumerate(cr["guarantee_transaction_responsibility"]) for u in [unpack_credit_record(r, unit, f"credit_report.guarantee_tx[{i}]")] if u is not None] if isinstance(cr.get("guarantee_transaction_responsibility"), list) else None
            sum_f = lambda recs, fk: (sum((r[fk] for r in recs if r[fk] is not None), ZERO) if any(r[fk] is not None for r in recs) else None) if recs is not None else None
            ob_sum = sum(((r["balance"] if r["balance"] is not None else (r["responsibility_amount"] or ZERO)) for r in ob_recs), ZERO) if ob_recs is not None else None
            gt_sum = sum(((r["balance"] if r["balance"] is not None else (r["guarantee_amount"] or ZERO)) for r in gt_recs), ZERO) if gt_recs is not None else None
            same_date_guarantees[pid] = {"other_borrower": ob_sum, "guarantee_tx": gt_sum}
            if ob_sum is not None or gt_sum is not None:
                cont = tp["contingencies"]
                fin_g = ZERO if (cont["external_guarantee_balance"] is None and cont["no_material_contingency_stated"]) else cont["external_guarantee_balance"]
                non_null = [v for v in (ob_sum, gt_sum) if v is not None]
                nonzero_ext = [v for v in non_null if v > zero_tol]
                max_ext = max(non_null, default=ZERO)
                g_refs = [r["source_ref"] for r in (ob_recs or []) + (gt_recs or [])]
                sep_txt = f"other_borrower={fmt_dec(ob_sum) or 'N/A'}, guarantee_tx={fmt_dec(gt_sum) or 'N/A'}"
                if fin_g is None or fin_g <= ZERO:
                    if max_ext > zero_tol:
                        st_g = "scope_divergence_observed" if is_cross else "material_mismatch"
                        note_g = f"财报未披露或零对外担保，同日征信存在分列担保责任（{sep_txt}）"
                    else:
                        st_g, note_g = "pass", f"同日财报或有负债与征信分列担保责任均无显著余额（{sep_txt}）"
                elif len(nonzero_ext) == 1 and not _is_material(fin_g, nonzero_ext[0], abs_tol, rel_tol, zero_tol):
                    st_g, note_g = "pass", f"同日财报对外担保与征信唯一非零担保类一致，另一类为零或空（{sep_txt}）"
                elif fin_g <= zero_tol and not nonzero_ext:
                    st_g, note_g = "pass", f"同日财报对外担保与征信分列担保均低于零值显著性阈值（{sep_txt}）"
                elif is_cross:
                    st_g, note_g = "scope_divergence_observed", f"跨口径(单体征信 vs 合并财报)对外担保差异（{sep_txt}），母公司对子公司担保在合并报表自然抵销"
                else:
                    st_g, note_g = "material_mismatch", f"同口径财报或有事项与同日征信分列担保责任存在实质差异或两类均显著非零（{sep_txt}）"
                g_diag = {
                    "other_borrower_responsibility": fmt_dec(ob_sum),
                    "guarantee_transaction_responsibility": fmt_dec(gt_sum),
                    "other_borrower_balance": fmt_dec(sum_f(ob_recs, "balance")),
                    "other_borrower_contract_amount": fmt_dec(sum_f(ob_recs, "responsibility_amount")),
                    "guarantee_tx_balance": fmt_dec(sum_f(gt_recs, "balance")),
                    "guarantee_tx_contract_amount": fmt_dec(sum_f(gt_recs, "guarantee_amount")),
                }
                chk_g = _mk_check(pid, tp["scope"], "G5-CH-03", "通道A 对外担保与或有负债核对（两类分列）", "contingencies vs other_borrower / guarantee_tx", fin_g, max_ext, abs_tol, st_g, "credit_report", note_g, g_diag)
                checks.append(chk_g)
                challenges.append(_project_challenge(chk_g, p_as_of, _dedupe_refs(g_refs, f"financial-evidence:{pid}:contingencies"), "核实全部对外担保台账，区分集团内与集团外担保", sc_note if st_g == "scope_divergence_observed" else None))

    # ---- Channel B: bank_ledger (default consolidated) ----
    if bl_rows or as_of_b.get("bank_ledger"):
        if bl_date is None:
            pid = latest_p["period_id"] if latest_p else "unknown"
            chk = _mk_check(pid, latest_p["scope"] if latest_p else "consolidated", "G5-CH-01", "通道B 授信台账日期核验", "bank_ledger.as_of == financial.as_of", None, None, None, "skipped_cross_date", "bank_ledger", "授信台账多日期混杂，阻断核对" if bl_mixed else "授信台账缺日期，阻断核对", {"code": "mixed_bank_ledger_dates" if bl_mixed else "missing_bank_ledger_date"})
            checks.append(chk)
            challenges.append(_project_challenge(chk, str(as_of_b.get("bank_ledger") or ""), _dedupe_refs([], f"financial-evidence:{pid}:G5-CH-01")))
        else:
            grouped: Dict[str, List[Dict[str, Any]]] = {}
            for r in bl_rows:
                grouped.setdefault(r["scope"] or "consolidated", []).append(r)
            for sc, grp_rows in grouped.items():
                tp, is_cross = find_period(bl_date, sc)
                if tp is None:
                    delta = (bl_date - latest_p["as_of_date"]).days if latest_p else None
                    pid = latest_p["period_id"] if latest_p else "unknown"
                    chk = _mk_check(pid, sc, "G5-CH-01", "通道B 授信台账日期核验（跨日阻断）", "bank_ledger.as_of == financial.as_of", None, None, None, "skipped_cross_date", "bank_ledger", f"授信台账日 {bl_date.isoformat()} 跨日(delta_days={delta})", {"delta_days": delta})
                    checks.append(chk)
                    challenges.append(_project_challenge(chk, bl_date.isoformat(), _dedupe_refs([], f"financial-evidence:{pid}:G5-CH-01")))
                    continue
                pid, refs = tp["period_id"], [r["source_ref"] for r in grp_rows]
                b_sc_note = f"通道B银行授信台账({sc})与财报({tp['scope']})跨口径比对" if is_cross else None
                if any(r["product_balances"] for r in grp_rows):
                    loan_sum = ba_sum = ZERO
                    excl_b: List[str] = []
                    for r in grp_rows:
                        for pk, pv in r["product_balances"].items():
                            cat = classify_credit_product(pk)
                            if cat == "excluded":
                                excl_b.append(pk)
                            elif cat == "bank_acceptance":
                                ba_sum += pv
                            else:
                                loan_sum += pv
                    if tp["metrics"]["fin_narrow_debt"] is not None:
                        add_pair(tp, "G5-CH-01", "通道B 银行授信台账核对（分产品贷款）", "fin_narrow_debt == bank_ledger_loans", tp["metrics"]["fin_narrow_debt"], loan_sum, "bank_ledger", refs, f"financial-evidence:{pid}:fin_narrow_debt", "逐行核对集团授信台账贷款余额与合并借款", sc, not cb_scope_unknown, "按 product_balances 分产品对标窄口径有息负债一致", "分产品贷款余额与财报窄口径有息负债存在实质差异", b_sc_note, {"excluded_products": excl_b, "scope_unknown_no_directional_rule": cb_scope_unknown})
                    if tp["metrics"]["bank_acceptance"] is not None:
                        add_pair(tp, "G5-CH-02", "通道B 银行授信台账核对（银承）", "fin_bank_acceptance == bank_ledger_ba", tp["metrics"]["bank_acceptance"], ba_sum, "bank_ledger", refs, f"financial-evidence:{pid}:notes_payable", "核对授信台账银承余额与财报应付票据明细", sc, not cb_scope_unknown, "按 product_balances 银承对标应付票据一致", "授信台账银承余额与财报应付票据存在实质差异", b_sc_note)
                else:
                    used_sum = sum((r["used_amount"] for r in grp_rows if r["used_amount"] is not None), ZERO)
                    if tp["metrics"]["fin_broad_ibd"] is not None:
                        add_pair(tp, "G5-CH-01", "通道B 银行授信台账核对（综合已用）", "fin_broad_ibd == sum(used_amount)", tp["metrics"]["fin_broad_ibd"], used_sum, "bank_ledger", refs, f"financial-evidence:{pid}:fin_broad_ibd", "获取授信台账分产品明细以区分贷款、银承与表外信用证/保函", sc, not cb_scope_unknown, "综合已用额度对标宽口径有息负债一致(includes_off_bs_products)", "授信综合已用额度与宽口径有息负债存在实质差异(includes_off_bs_products)", b_sc_note, {"includes_off_bs_products": True})
    return checks, challenges, same_date_guarantees
