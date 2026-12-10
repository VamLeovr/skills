#!/usr/bin/env python3
"""Deterministic unit test suite (T1-T9, >= 42 tests) for financial-analysis Stage 3A."""

from __future__ import annotations

import ast
import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SKILL_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_DIR / "scripts"
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
sys.path.insert(0, str(SCRIPTS_DIR))

from reconcile_catalog import InputValidationError, calc_tol, parse_amount  # noqa: E402
from reconcile_statements import main as cli_main, run_engine  # noqa: E402


def _load(name: str) -> Dict[str, Any]:
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


def _run(bundle: Dict[str, Any], cb: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    report, _ = run_engine(json.dumps(bundle, ensure_ascii=False), json.dumps(cb, ensure_ascii=False) if cb is not None else None)
    return report


def _find_checks(report: Dict[str, Any], cid: str, period: Optional[str] = None) -> List[Dict[str, Any]]:
    return [c for c in report["checks"] if c["check_id"] == cid and (period is None or c["period"] == period)]


class TestT1MfgGroupFull(unittest.TestCase):
    def test_01_full_positive_with_mixed_dates_creditbundle(self) -> None:
        rep = _run(_load("mfg_group_full.json"), _load("creditbundle_mfg_mixed_dates.json"))
        self.assertEqual(rep["summary"]["hard_fails"], 0)
        self.assertEqual(rep["summary"]["upstream_creditbundle_fails"], 0)
        self.assertIn("2025FY_cons", rep["summary"]["periods_with_bs03"])
        self.assertIn("2024FY_cons", rep["summary"]["periods_with_bs03"])
        self.assertIn("2025H1_cons", rep["summary"]["periods_with_bs03"])

    def test_02_restatement_note_and_mixed_credit_dates(self) -> None:
        rep = _run(_load("mfg_group_full.json"), _load("creditbundle_mfg_mixed_dates.json"))
        rf24 = _find_checks(rep, "G2-RF-01", "2024FY_cons")
        self.assertEqual(rf24[0]["status"], "pass_with_restatement_note")
        g5 = _find_checks(rep, "G5-CH-01")
        cr_skip = [c for c in g5 if c["source"] == "credit_report" and c["status"] == "skipped_cross_date"]
        self.assertEqual(len(cr_skip), 1)
        self.assertEqual(cr_skip[0]["diagnostics"]["delta_days"], 34)
        bl_ok = [c for c in g5 if c["source"] == "bank_ledger" and c["status"] == "pass"]
        self.assertEqual(len(bl_ok), 1)
        self.assertIn("信用证", bl_ok[0]["diagnostics"]["excluded_products"])

    def test_03_ebitda_includes_rou_while_capex_excludes_rou(self) -> None:
        rep = _run(_load("mfg_group_full.json"))
        eb = [r for r in rep["ratios"] if r["period_id"] == "2025FY_cons" and r["name"] == "ebitda"][0]
        # tp(37.5M) + ie(6.5M) + depr_fa(12M) + depr_rou(2M) + amort_ia(1M) = 59M
        self.assertEqual(eb["value"], "59000000.00")
        cap = [c for c in _find_checks(rep, "G1-XST-08", "2025FY_cons") if c["diagnostics"].get("sub_key") == "capex_bridge"][0]
        # dLT = (170.5-160)+(15-10)+(12-0) = 27.5M; D&A excl ROU = 12+1 = 13M -> 40.5M
        self.assertEqual(cap["expected"], "40500000.00")

    def test_04_bs06_liquidation_is04b_and_eq_treasury_internal_transfer(self) -> None:
        rep = _run(_load("mfg_group_full.json"))
        bs06 = _find_checks(rep, "G1-BS-06", "2025FY_cons")
        self.assertTrue(all(c["status"] == "pass" for c in bs06))
        is04b = _find_checks(rep, "G1-IS-04b", "2025FY_cons")
        self.assertEqual(is04b[0]["status"], "pass")
        eq02 = _find_checks(rep, "G1-EQ-02", "2025FY_cons")
        self.assertTrue(all(c["status"] == "pass" for c in eq02))


class TestT2ScaleErrorsImpairmentFormatsAndUnmapped(unittest.TestCase):
    def test_05_bs_10x_prepayments_and_subtotal_and_10000x(self) -> None:
        b = _load("mfg_group_full.json")
        b["periods"][3]["statements"]["balance_sheet"]["ending"]["prepayments"] = "100000000.00"
        rep = _run(b)
        c = [x for x in _find_checks(rep, "G1-BS-05", "2025FY_cons") if x["diagnostics"].get("sub_key") == "current_assets_total"][0]
        self.assertEqual(c["status"], "fail")
        self.assertIn("prepayments", c["diagnostics"]["suspected_10x_accounts"])

        b2 = _load("mfg_group_full.json")
        b2["periods"][3]["statements"]["balance_sheet"]["ending"]["current_assets_total"] = "1700000000.00"
        rep2 = _run(b2)
        c2 = [x for x in _find_checks(rep2, "G1-BS-05", "2025FY_cons") if x["diagnostics"].get("sub_key") == "current_assets_total"][0]
        self.assertIn("current_assets_total", c2["diagnostics"]["suspected_10x_accounts"])

        b3 = _load("mfg_group_full.json")
        b3["periods"][3]["statements"]["balance_sheet"]["ending"]["prepayments"] = "1000.00"
        rep3 = _run(b3)
        c3 = [x for x in _find_checks(rep3, "G1-BS-05", "2025FY_cons") if x["diagnostics"].get("sub_key") == "current_assets_total"][0]
        self.assertTrue(any(h["account"] == "prepayments" and h["factor"] == 10000 for h in c3["diagnostics"]["suspected_scale_errors"]))

    def test_06_is_and_cfs_10x_and_negative_outflow_sign(self) -> None:
        b = _load("mfg_group_full.json")
        b["periods"][3]["statements"]["income_statement"]["operating_cost"] = "2200000000.00"
        rep = _run(b)
        c = [x for x in _find_checks(rep, "G1-IS-00", "2025FY_cons") if x["diagnostics"].get("sub_key") == "total_operating_cost"][0]
        self.assertEqual(c["status"], "fail")
        self.assertIn("operating_cost", c["diagnostics"]["suspected_10x_accounts"])

        b2 = _load("mfg_group_full.json")
        b2["periods"][3]["statements"]["cash_flow_statement"]["cash_received_from_sales"] = "3200000000.00"
        rep2 = _run(b2)
        c2 = [x for x in _find_checks(rep2, "G1-CFS-00", "2025FY_cons") if x["diagnostics"].get("sub_key") == "operating_inflow"][0]
        self.assertIn("cash_received_from_sales", c2["diagnostics"]["suspected_10x_accounts"])

        b3 = _load("mfg_group_full.json")
        b3["periods"][3]["statements"]["cash_flow_statement"]["operating_outflow"] = "-276000000.00"
        rep3 = _run(b3)
        c3 = [x for x in _find_checks(rep3, "G1-CFS-01", "2025FY_cons") if x["diagnostics"].get("sub_key") == "operating_net"][0]
        self.assertEqual(c3["status"], "fail")
        self.assertEqual(c3["diagnostics"].get("code"), "suspected_negative_outflow_sign")

    def test_07_impairment_3_sign_inversions(self) -> None:
        for flips, expected_keys in (
            (["credit_impairment_loss"], ["credit_impairment_loss"]),
            (["asset_impairment_loss"], ["asset_impairment_loss"]),
            (["credit_impairment_loss", "asset_impairment_loss"], ["credit_impairment_loss", "asset_impairment_loss"]),
        ):
            b = _load("mfg_group_full.json")
            is_d = b["periods"][3]["statements"]["income_statement"]
            for k in flips:
                is_d[k] = str(-Decimal(is_d[k]))
            rep = _run(b)
            c = _find_checks(rep, "G1-IS-01", "2025FY_cons")[0]
            self.assertEqual(c["status"], "fail")
            self.assertEqual(c["diagnostics"].get("code"), "suspected_impairment_sign_inversion")
            self.assertEqual(c["diagnostics"].get("flipped_keys"), expected_keys)

    def test_08_negative_finance_and_tax_preserved(self) -> None:
        b = _load("spv_no_notes.json")
        b["periods"] = [b["periods"][0]]
        b["periods"][0]["statements"]["income_statement"] = {
            "revenue": "1000.00", "operating_cost": "400.00", "finance_expenses": "-50.00",
            "operating_profit": "650.00", "total_profit": "650.00", "income_tax_expense": "-100.00", "net_profit": "750.00",
        }
        rep = _run(b)
        self.assertEqual(_find_checks(rep, "G1-IS-01")[0]["status"], "pass")
        self.assertEqual(_find_checks(rep, "G1-IS-03")[0]["status"], "pass")

    def test_09_cas_2019_memo_no_double_count_and_duplicate_memo_key(self) -> None:
        b = _load("spv_no_notes.json")
        b["periods"] = [b["periods"][0]]
        bs_e = b["periods"][0]["statements"]["balance_sheet"]["ending"]
        bs_e["other_receivables"] = "1000000.00"
        bs_e["interest_receivable"] = "200000.00"  # redirected to memo, NOT added to CA
        bs_e["current_assets_total"] = "11000000.00"
        bs_e["total_assets"] = "101000000.00"
        bs_e["retained_earnings"] = "1000000.00"
        bs_e["total_equity"] = "21000000.00"
        rep = _run(b)
        self.assertEqual(rep["summary"]["hard_fails"], 0)
        # Duplicate memo key in both ending and memo_items -> exit 1
        b["periods"][0]["statements"]["balance_sheet"]["memo_items"] = {"ending": {"interest_receivable": "200000.00"}}
        with self.assertRaises(InputValidationError) as ctx:
            _run(b)
        self.assertEqual(ctx.exception.code, "duplicate_memo_key")

    def test_10_cas_legacy_6_keys_and_4_format_sign_combinations(self) -> None:
        for fmt in ("cas_2019", "cas_legacy"):
            for sc in ("cas_signed", "positive_expense"):
                b = _load("spv_no_notes.json")
                p = b["periods"][0]
                b["periods"] = [p]
                p["statement_format"] = fmt
                p["sign_convention"] = sc
                if fmt == "cas_legacy":
                    p["statements"].pop("cash_flow_statement", None)
                    p["statements"]["balance_sheet"]["ending"] = {
                        "monetary_funds": "1000.00", "financial_assets_at_fvtpl": "200.00",
                        "notes_and_accounts_receivable": "300.00", "current_assets_total": "1500.00",
                        "available_for_sale_financial_assets": "400.00", "held_to_maturity_investments": "100.00",
                        "non_current_assets_total": "500.00", "total_assets": "2000.00",
                        "financial_liabilities_at_fvtpl": "200.00", "notes_and_accounts_payable": "300.00",
                        "current_liabilities_total": "500.00", "non_current_liabilities_total": "0.00",
                        "total_liabilities": "500.00", "paid_in_capital": "1500.00", "total_equity": "1500.00",
                    }
                imp_v = "-50.00" if sc == "cas_signed" else "50.00"
                tot_cost = "750.00" if fmt == "cas_legacy" else "700.00"
                p["statements"]["income_statement"] = {
                    "total_operating_revenue": "1000.00", "revenue": "1000.00",
                    "total_operating_cost": tot_cost, "operating_cost": "600.00", "admin_expenses": "100.00",
                    "asset_impairment_loss": imp_v, "operating_profit": "250.00",
                    "total_profit": "250.00", "income_tax_expense": "50.00", "net_profit": "200.00",
                }
                rep = _run(b)
                self.assertEqual(rep["summary"]["hard_fails"], 0, f"Failed for {fmt}/{sc}: {rep['checks']}")

    def test_11_is_subtotals_map_6_groups_and_two_tier_unmapped_gate(self) -> None:
        b = _load("spv_no_notes.json")
        p = b["periods"][0]
        b["periods"] = [p]
        p["statements"]["income_statement"] = {
            "subtotals_map": {
                "custom_rev": "total_operating_revenue", "custom_cost": "total_operating_cost",
                "custom_op_add": "operating_profit_add", "custom_op_sub": "operating_profit_sub",
                "custom_no_add": "non_operating_add", "custom_no_sub": "non_operating_sub",
            },
            "total_operating_revenue": "1100.00", "revenue": "1000.00", "custom_rev": "100.00",
            "total_operating_cost": "650.00", "operating_cost": "600.00", "custom_cost": "50.00",
            "custom_op_add": "30.00", "custom_op_sub": "10.00", "operating_profit": "470.00",
            "custom_no_add": "20.00", "custom_no_sub": "5.00", "total_profit": "485.00",
            "income_tax_expense": "85.00", "net_profit": "400.00",
            "unmapped_zero_field": "0.00",
        }
        rep = _run(b)
        self.assertEqual(rep["summary"]["hard_fails"], 0)
        self.assertTrue(any(c["diagnostics"].get("code") == "unmapped_zero_line_item" for c in rep["checks"]))
        p["statements"]["income_statement"]["unmapped_nonzero_field"] = "123.45"
        with self.assertRaises(InputValidationError) as ctx:
            _run(b)
        self.assertEqual(ctx.exception.code, "unmapped_line_item")

    def test_12_memo01_unit_misplacement_warning(self) -> None:
        b = _load("spv_no_notes.json")
        b["periods"] = [b["periods"][0]]
        b["periods"][0]["statements"]["income_statement"] = {
            "revenue": "50000000.00", "operating_cost": "30000000.00",
            "finance_expenses": "10000000.00", "interest_expense": "1000.00",
            "operating_profit": "10000000.00", "total_profit": "10000000.00", "net_profit": "10000000.00",
        }
        rep = _run(b)
        self.assertTrue(any(c["diagnostics"].get("code") == "suspected_unit_misplacement" for c in _find_checks(rep, "G1-MEMO-01")))


class TestT3InterStatementAndColumnSwap(unittest.TestCase):
    def test_13_h1_curr_swapped(self) -> None:
        b = _load("mfg_group_full.json")
        p25 = b["periods"][3]
        p25["statements"]["balance_sheet"]["ending"], p25["statements"]["balance_sheet"]["opening"] = (
            p25["statements"]["balance_sheet"]["opening"], p25["statements"]["balance_sheet"]["ending"]
        )
        rep = _run(b)
        c = _find_checks(rep, "G2-RF-01", "2025FY_cons")[0]
        self.assertEqual(c["status"], "fail")
        self.assertEqual(c["diagnostics"].get("swap_hypothesis"), "H1_curr_swapped")

    def test_14_h2_prev_swapped(self) -> None:
        b = _load("mfg_group_full.json")
        p24 = b["periods"][1]
        p24["statements"]["balance_sheet"]["ending"], p24["statements"]["balance_sheet"]["opening"] = (
            p24["statements"]["balance_sheet"]["opening"], p24["statements"]["balance_sheet"]["ending"]
        )
        # Keep 2025 opening == 2024 original opening (now 2024 ending is swapped, so curr.open != prev.end, curr.open == prev.open if we set it)
        b["periods"][3]["statements"]["balance_sheet"]["opening"] = copy.deepcopy(p24["statements"]["balance_sheet"]["opening"])
        rep = _run(b)
        c = _find_checks(rep, "G2-RF-01", "2025FY_cons")[0]
        self.assertEqual(c["status"], "fail")
        self.assertEqual(c["diagnostics"].get("swap_hypothesis"), "H2_prev_swapped")

    def test_15_is_only_swap_fail_vs_zero_rev_duplicate_warn(self) -> None:
        b = _load("mfg_group_full.json")
        # Copy 2024 IS into 2025 IS (removing EQ matrix so only G2-IS-00 catches it)
        b["periods"][3]["statements"]["income_statement"] = copy.deepcopy(b["periods"][1]["statements"]["income_statement"])
        b["periods"][3]["statements"].pop("equity_changes", None)
        b["periods"][3]["statements"].pop("cash_flow_supplement", None)
        rep = _run(b)
        c = _find_checks(rep, "G2-IS-00", "2025FY_cons")[0]
        self.assertEqual(c["status"], "fail")
        self.assertEqual(c["diagnostics"].get("code"), "suspected_period_column_swap")

        # Zero-revenue 2-year identical loss (-20,000) -> warn only, no hard fail!
        b2 = _load("spv_no_notes.json")
        p1 = copy.deepcopy(b2["periods"][0])
        p1["period_id"], p1["as_of"] = "2024FY_spv", "2024-12-31"
        p1["statements"]["income_statement"] = {"revenue": "0.00", "operating_cost": "0.00", "admin_expenses": "20000.00", "operating_profit": "-20000.00", "total_profit": "-20000.00", "net_profit": "-20000.00"}
        p2 = copy.deepcopy(p1)
        p2["period_id"], p2["as_of"] = "2025FY_spv", "2025-12-31"
        p2["statements"]["balance_sheet"]["opening"] = copy.deepcopy(p1["statements"]["balance_sheet"]["ending"])
        p2["statements"]["cash_flow_statement"]["opening_cash_equivalents"] = "8000000.00"
        p2["statements"]["cash_flow_statement"]["net_increase_in_cash"] = "0.00"
        p2["statements"]["cash_flow_statement"]["ending_cash_equivalents"] = "8000000.00"
        p2["statements"]["cash_flow_statement"]["capex_cash_paid"] = "0.00"
        p2["statements"]["cash_flow_statement"]["investing_outflow"] = "0.00"
        p2["statements"]["cash_flow_statement"]["investing_net"] = "0.00"
        p2["statements"]["cash_flow_statement"]["financing_inflow"] = "0.00"
        p2["statements"]["cash_flow_statement"]["financing_net"] = "0.00"
        b2["periods"] = [p1, p2]
        rep2 = _run(b2)
        self.assertEqual(rep2["summary"]["hard_fails"], 0)
        c2 = _find_checks(rep2, "G2-IS-00", "2025FY_spv")[0]
        self.assertEqual(c2["status"], "warn")
        self.assertEqual(c2["diagnostics"].get("code"), "suspected_is_duplicate_zero_rev")

    def test_16_eq_and_supp_hard_fails(self) -> None:
        b = _load("mfg_group_full.json")
        b["periods"][3]["statements"]["equity_changes"]["matrix"]["movements"]["internal_transfers"]["total_equity"] = "500.00"
        b["periods"][3]["statements"]["equity_changes"]["matrix"]["ending"]["retained_earnings"] = "60000500.00"
        b["periods"][3]["statements"]["cash_flow_supplement"]["ending_cash_only"] = "70000500.00"
        rep = _run(b)
        self.assertTrue(any(c["status"] == "fail" for c in _find_checks(rep, "G1-EQ-02", "2025FY_cons")))
        self.assertTrue(any(c["status"] == "fail" for c in _find_checks(rep, "G1-XST-03", "2025FY_cons")))
        self.assertTrue(any(c["status"] == "fail" for c in _find_checks(rep, "G1-XST-06", "2025FY_cons")))

    def test_17_xst07_and_xst08_soft_warnings(self) -> None:
        b = _load("mfg_group_full.json")
        # Trigger XST-07 warn by lowering cash_received_from_sales and balancing operating_inflow/outflow
        cfs = b["periods"][3]["statements"]["cash_flow_statement"]
        cfs["cash_received_from_sales"] = "200000000.00"
        cfs["operating_inflow"] = "202000000.00"
        cfs["cash_paid_for_goods"] = "110000000.00"
        cfs["operating_outflow"] = "156000000.00"
        # Trigger XST-08 implied rate warn (> 15%)
        b["periods"][3]["statements"]["income_statement"]["interest_expense"] = "30000000.00"
        rep = _run(b)
        self.assertEqual(rep["summary"]["hard_fails"], 0)
        self.assertEqual(_find_checks(rep, "G1-XST-07", "2025FY_cons")[0]["status"], "warn")
        self.assertTrue(any(c["status"] == "warn" and c["diagnostics"].get("sub_key") == "implied_rate" for c in _find_checks(rep, "G1-XST-08", "2025FY_cons")))


class TestT4HoldingZeroRevCasSmall(unittest.TestCase):
    def test_18_cas_small_full_pass_and_not_applicable_clean_gaps(self) -> None:
        rep = _run(_load("holding_zero_rev.json"), _load("creditbundle_holding_same_date.json"))
        self.assertEqual(rep["summary"]["hard_fails"], 0)
        for cid in ("G1-EQ-00", "G1-IS-05", "G1-IS-06", "G1-XST-03", "G1-XST-04", "G1-XST-05", "G1-CFS-00"):
            cs = _find_checks(rep, cid, "2025FY_parent")
            self.assertTrue(cs and all(c["status"] == "not_applicable" for c in cs), f"{cid} expected not_applicable")
        gap_ids = {(g["period"], g["check_id"]) for g in rep["coverage_gaps"]}
        self.assertNotIn(("2025FY_parent", "G1-EQ-01"), gap_ids)

    def test_19_cas_small_03_direct_sum_and_tamper_fails(self) -> None:
        b = _load("holding_zero_rev.json")
        rep = _run(b)
        fin_c = [c for c in _find_checks(rep, "G1-CFS-01", "2025FY_parent") if c["diagnostics"].get("sub_key") == "financing_net"][0]
        self.assertEqual(fin_c["status"], "pass")
        self.assertEqual(fin_c["diagnostics"].get("basis"), "cas_small_direct_items")
        # Tamper one of the two accumulated financing outflow lines -> must fail
        b["periods"][1]["statements"]["cash_flow_statement"]["cash_paid_for_interest_small"] = "200000.00"
        rep2 = _run(b)
        fin_c2 = [c for c in _find_checks(rep2, "G1-CFS-01", "2025FY_parent") if c["diagnostics"].get("sub_key") == "financing_net"][0]
        self.assertEqual(fin_c2["status"], "fail")

    def test_20_negative_net_interest_ebitda_g4_g5_g6_and_ms_debt(self) -> None:
        rep = _run(_load("holding_zero_rev.json"), _load("creditbundle_holding_same_date.json"))
        # Negative net_interest_expense_small (-100k) should NOT warn in G1-MEMO-01
        self.assertFalse(any(c["status"] == "warn" and "interest" in c["check_name"] for c in _find_checks(rep, "G1-MEMO-01", "2025FY_parent")))
        # EBITDA = 1,100,000 + (-100,000) + 300,000 = 1,300,000 with net_interest_basis
        eb = [r for r in rep["ratios"] if r["period_id"] == "2025FY_parent" and r["name"] == "ebitda"][0]
        self.assertEqual(eb["value"], "1300000.00")
        self.assertEqual(eb["basis"], "net_interest_basis")
        # G4 scope_divergence_observed + MS-HOLD-001
        self.assertEqual(_find_checks(rep, "G4-BND-02")[0]["status"], "scope_divergence_observed")
        self.assertTrue(any(s["signal_id"] == "MS-HOLD-001" and s["verdict"] == "material_attention" for s in rep["risk_signals"]))
        # G5 standalone 0 loan -> match; MS-GUA-001 separated
        self.assertEqual([c for c in _find_checks(rep, "G5-CH-01", "2025FY_parent")][0]["status"], "pass")
        gua_s = [s for s in rep["risk_signals"] if s["period_id"] == "2025FY_parent" and s["signal_id"] == "MS-GUA-001"][0]
        self.assertEqual(gua_s["data"]["basis"], "creditbundle_separated")
        self.assertEqual(gua_s["verdict"], "material_attention")  # 80M / 120M = 66.67% > 50%
        # G6 coverage_limited_diff & short_debt==0 -> MS-DEBT-001 pass
        self.assertEqual(_find_checks(rep, "G6-FLOW-01", "2025FY_parent")[0]["status"], "coverage_limited_diff")
        debt_s = [s for s in rep["risk_signals"] if s["period_id"] == "2025FY_parent" and s["signal_id"] == "MS-DEBT-001"][0]
        self.assertEqual(debt_s["verdict"], "pass")


class TestT5SpvNoNotes(unittest.TestCase):
    def test_21_spv_single_item_degrade_and_or001_and_yoy_unavailable(self) -> None:
        b = _load("spv_no_notes.json")
        rep = _run(b)
        self.assertEqual(rep["summary"]["hard_fails"], 0)
        self.assertEqual(_find_checks(rep, "G3-NOTE-00", "2025FY_spv")[0]["status"], "skipped_missing_data")
        self.assertEqual(_find_checks(rep, "G1-XST-01", "2025FY_spv")[0]["status"], "warn")
        self.assertEqual(_find_checks(rep, "G1-XST-02", "2026H1_spv")[0]["status"], "warn")
        or_sig = [s for s in rep["risk_signals"] if s["period_id"] == "2025FY_spv" and s["signal_id"] == "MS-OR-001"][0]
        self.assertEqual(or_sig["verdict"], "material_attention")
        ar_sig = [s for s in rep["risk_signals"] if s["period_id"] == "2026H1_spv" and s["signal_id"] == "MS-AR-001"][0]
        self.assertEqual(ar_sig["verdict"], "unavailable")
        # 10x misentry on single current asset item must fail
        b["periods"][0]["statements"]["balance_sheet"]["ending"]["cash_and_equivalents"] = "100000000.00"
        rep2 = _run(b)
        self.assertTrue(any(c["status"] == "fail" for c in _find_checks(rep2, "G1-BS-05", "2025FY_spv")))


class TestT6BoundariesNotesG4G6(unittest.TestCase):
    def test_22_undeclared_opening_jump_and_fake_restatement_fail(self) -> None:
        b = _load("mfg_group_full.json")
        b["periods"][1]["restatement"]["is_restated"] = False
        self.assertEqual(_find_checks(_run(b), "G2-RF-01", "2024FY_cons")[0]["status"], "fail")
        b["periods"][1]["restatement"]["is_restated"] = True
        b["periods"][1]["restatement"]["source_ref"] = ""
        self.assertEqual(_find_checks(_run(b), "G2-RF-01", "2024FY_cons")[0]["status"], "fail")

    def test_23_xst01_note_check_only_on_ending_never_opening(self) -> None:
        b = _load("mfg_group_full.json")
        # 2025FY opening implied_non_ce = 60M - 53M = 7M; ending note restricted = 10M (> 7M!)
        # If ② wrongly ran on opening, opening would fail (10M > 7M); it MUST NOT fail!
        rep = _run(b)
        x01_open = [c for c in _find_checks(rep, "G1-XST-01", "2025FY_cons") if "opening" in c["check_name"]][0]
        self.assertEqual(x01_open["status"], "warn")

    def test_24_g4_cons_cash_below_parent_warn_vs_strict_fail_and_pic_and_standalone_mi(self) -> None:
        b = _load("mfg_group_full.json")
        # Make parent cash > cons cash (90M > 80M)
        par_bs = b["periods"][4]["statements"]["balance_sheet"]["ending"]
        par_bs["monetary_funds"] = "90000000.00"
        par_bs["current_assets_total"] = "110000000.00"
        par_bs["total_assets"] = "290000000.00"
        par_bs["retained_earnings"] = "105000000.00"
        par_bs["total_equity"] = "200000000.00"
        rep_w = _run(b)
        cb_w = [c for c in _find_checks(rep_w, "G4-BND-01", "2025FY_cons") if "货币资金" in c["check_name"]][0]
        self.assertEqual(cb_w["status"], "warn")
        # Explicitly false both flags -> fail
        b["periods"][3]["group_finance_company"] = False
        b["periods"][3]["cash_pooling"] = False
        rep_f = _run(b)
        cb_f = [c for c in _find_checks(rep_f, "G4-BND-01", "2025FY_cons") if "货币资金" in c["check_name"]][0]
        self.assertEqual(cb_f["status"], "fail")
        # Standalone non-zero minority_interest -> G4-BND-00 fail
        b2 = _load("spv_no_notes.json")
        b2["periods"][0]["statements"]["balance_sheet"]["ending"]["minority_interest"] = "1000.00"
        self.assertEqual(_find_checks(_run(b2), "G4-BND-00", "2025FY_spv")[0]["status"], "fail")

    def test_25_g4_paid_in_capital_mismatch_fail(self) -> None:
        b = _load("mfg_group_full.json")
        b["periods"][4]["statements"]["balance_sheet"]["ending"]["paid_in_capital"] = "70000000.00"
        b["periods"][4]["statements"]["balance_sheet"]["ending"]["retained_earnings"] = "75000000.00"
        rep = _run(b)
        pic = [c for c in _find_checks(rep, "G4-BND-01", "2025FY_cons") if "实收资本" in c["check_name"]][0]
        self.assertEqual(pic["status"], "fail")

    def test_26_xst01_upper_bound_fail_and_general_vs_composition_note(self) -> None:
        b = _load("mfg_group_full.json")
        # CFS ending cash > BS monetary_funds -> fail
        b["periods"][3]["statements"]["cash_flow_statement"]["ending_cash_equivalents"] = "90000000.00"
        self.assertTrue(any(c["status"] == "fail" for c in _find_checks(_run(b), "G1-XST-01", "2025FY_cons")))

        # General note < implied -> warn; composition note < implied -> fail
        b2 = _load("mfg_group_full.json")
        b2["periods"][3]["notes_breakdowns"][0]["components"][1]["amount"] = "5000000.00"
        b2["periods"][3]["notes_breakdowns"][0]["components"][0]["amount"] = "75000000.00"
        self.assertTrue(any(c["status"] == "fail" for c in _find_checks(_run(b2), "G1-XST-01", "2025FY_cons")))
        b2["periods"][3]["notes_breakdowns"][0]["note_scope"] = "general_breakdown"
        self.assertTrue(any(c["status"] == "warn" and c["diagnostics"].get("code") == "unexplained_non_ce_gap" for c in _find_checks(_run(b2), "G1-XST-01", "2025FY_cons")))

    def test_27_g3_negative_deduction_fail_and_top5_only_net_fallback_warn(self) -> None:
        b = _load("mfg_group_full.json")
        b["periods"][3]["notes_breakdowns"][1]["deductions"][0]["amount"] = "-2000000.00"
        rep = _run(b)
        self.assertTrue(any(c["status"] == "fail" and c["diagnostics"].get("code") == "negative_deduction_ambiguity" for c in _find_checks(rep, "G3-NOTE-01", "2025FY_cons")))

        b2 = _load("mfg_group_full.json")
        b2["periods"][3]["notes_breakdowns"][1] = {
            "note_id": "N-TOP5-ONLY", "target_statement": "balance_sheet", "target_account": "accounts_receivable",
            "structure": "top5_only", "top5": [{"label": "客户A", "amount": "41000000.00"}], "source_ref": "附注五(4)",
        }
        rep2 = _run(b2)
        t5 = _find_checks(rep2, "G3-TOP5-01", "2025FY_cons")[0]
        self.assertEqual(t5["status"], "warn")
        self.assertEqual(t5["diagnostics"].get("code"), "top5_compared_against_net_carrying_amount")

    def test_28_g6_unit_conversion_and_complete_confirmed_threshold(self) -> None:
        b = _load("holding_zero_rev.json")
        b["periods"][1]["bank_flow_summary"] = {
            "as_of": "2025-12-31", "unit": "wan_yuan", "accounts_coverage": "complete_confirmed",
            "ending_balance_total": "495.00", "source_ref": "全账户流水",
        }
        rep = _run(b)  # 5,000,000 vs 4,950,000 -> diff 50k <= 1M -> pass
        self.assertEqual(_find_checks(rep, "G6-FLOW-01", "2025FY_parent")[0]["status"], "pass")
        b["periods"][1]["bank_flow_summary"]["ending_balance_total"] = "300.00"  # diff 2M > 1M -> material_mismatch
        self.assertEqual(_find_checks(_run(b), "G6-FLOW-01", "2025FY_parent")[0]["status"], "material_mismatch")


class TestT7CreditBundleG5(unittest.TestCase):
    def test_29_ch03_cross_scope_divergence_vs_same_scope_mismatch(self) -> None:
        b = _load("holding_zero_rev.json")
        cb = _load("creditbundle_holding_same_date.json")
        # Same-scope parent has no external_guarantee_balance -> material_mismatch
        rep = _run(b, cb)
        self.assertEqual(_find_checks(rep, "G5-CH-03", "2025FY_parent")[0]["status"], "material_mismatch")
        # Remove parent period so credit_report cross-matches consolidated -> scope_divergence_observed
        b["periods"] = [b["periods"][0]]
        rep2 = _run(b, cb)
        self.assertEqual(_find_checks(rep2, "G5-CH-03", "2025FY_cons")[0]["status"], "scope_divergence_observed")
        proj = [c for c in rep2["challenge_results"] if c["check_id"] == "G5-CH-03"][0]
        self.assertEqual(proj["status"], "material_mismatch")
        self.assertTrue(proj.get("scope_mismatch_note"))
        self.assertTrue(proj.get("source_refs"))

    def test_30_ch04_deposit_ratio_formats_and_gt100_exit1(self) -> None:
        b = _load("holding_zero_rev.json")
        cb = _load("creditbundle_holding_same_date.json")
        cb["credit_report"]["direct_unsettled"] = [
            {"record_id": "R1", "normalized_fields": {"product": "银行承兑汇票", "balance": "10000000.00", "guarantee_deposit_ratio": "30%"}},
            {"record_id": "R2", "normalized_fields": {"product": "银行承兑汇票", "balance": "10000000.00", "guarantee_deposit_ratio": "30"}},
        ]
        rep = _run(b, cb)
        ch04 = _find_checks(rep, "G5-CH-04", "2025FY_parent")[0]
        # min_dep = 3M + 3M = 6M; parent BS implied_non_ce = 0 -> material_mismatch
        self.assertEqual(ch04["expected"], "6000000.00")
        self.assertEqual(ch04["status"], "material_mismatch")

        cb["credit_report"]["direct_unsettled"][0]["normalized_fields"]["guarantee_deposit_ratio"] = "120"
        with self.assertRaises(InputValidationError) as ctx:
            _run(b, cb)
        self.assertEqual(ctx.exception.code, "invalid_deposit_ratio")

    def test_31_uscc_mismatch_and_invalid_cb_version(self) -> None:
        b = _load("holding_zero_rev.json")
        cb = _load("creditbundle_holding_same_date.json")
        cb["subject"]["uscc"] = "91999999999999999Z"
        rep = _run(b, cb)
        self.assertEqual(_find_checks(rep, "G5-CH-01")[0]["status"], "skipped_subject_mismatch")
        self.assertEqual(rep["challenge_results"][0]["status"], "unavailable")

        cb["bundle_version"] = "creditbundle.v2"
        with self.assertRaises(InputValidationError) as ctx:
            _run(b, cb)
        self.assertEqual(ctx.exception.code, "invalid_creditbundle_version")

    def test_32_ch05_derived_dup_record_and_total_mismatch_upstream_fail(self) -> None:
        b = _load("mfg_group_full.json")
        cb = _load("creditbundle_mfg_mixed_dates.json")
        cb["bank_ledger"]["bank_summary"][0]["credit_quota"]["status"] = "derived"
        cb["summary"]["bank_ledger_used_total"] = "999999999.00"
        cb["credit_report"]["direct_unsettled"].append(copy.deepcopy(cb["credit_report"]["direct_unsettled"][0]))
        rep = _run(b, cb)
        self.assertEqual(rep["summary"]["upstream_creditbundle_fails"], 3)
        self.assertEqual(rep["summary"]["summary_status"], "upstream_creditbundle_fail")
        # G5-CH-05 must NOT project into challenge_results
        self.assertFalse(any(c["check_id"] == "G5-CH-05" for c in rep["challenge_results"]))


class TestT8ToleranceExit1IdempotencyAndStrictGate(unittest.TestCase):
    def test_33_worst_case_half_ulp_tolerance_no_collapse(self) -> None:
        # 16 items in wan_yuan (2 decimals -> eps=50) + 1 item with d=9 tail + 1 subtotal (d=2 -> eps=50)
        cells = [parse_amount("100.00", "wan_yuan", None, f"i{i}") for i in range(15)]
        cells.append(parse_amount("1280.715792589", "wan_yuan", None, "tail"))
        cells.append(parse_amount("2780.72", "wan_yuan", None, "sub"))
        tol = calc_tol(cells)
        self.assertGreaterEqual(tol, Decimal("800.00"))
        # 17 items (16 + subtotal) in wan_yuan d=2 -> 850.00
        cells17 = [parse_amount("10.00", "wan_yuan", None, f"k{i}") for i in range(17)]
        self.assertEqual(calc_tol(cells17), Decimal("850.00"))
        # thousand_yuan d=2 3 operands -> 15.00
        cells3 = [parse_amount("10.00", "thousand_yuan", None, f"t{i}") for i in range(3)]
        self.assertEqual(calc_tol(cells3), Decimal("15.00"))

    def test_34_exit1_error_paths(self) -> None:
        # Bad JSON
        with self.assertRaises(InputValidationError):
            run_engine("{bad json")
        # Unknown unit
        b = _load("spv_no_notes.json"); b["periods"][0]["unit"] = "usd_million"
        with self.assertRaises(InputValidationError) as c1: _run(b)
        self.assertEqual(c1.exception.code, "unknown_unit")
        # Bad amount & bool amount
        b = _load("spv_no_notes.json"); b["periods"][0]["statements"]["balance_sheet"]["ending"]["total_assets"] = "abc"
        with self.assertRaises(InputValidationError) as c2: _run(b)
        self.assertEqual(c2.exception.code, "invalid_number")
        b = _load("spv_no_notes.json"); b["periods"][0]["statements"]["balance_sheet"]["ending"]["total_assets"] = True
        with self.assertRaises(InputValidationError) as c3: _run(b)
        self.assertEqual(c3.exception.code, "invalid_number")
        # Bad date & missing period_type
        b = _load("spv_no_notes.json"); b["periods"][0]["as_of"] = "2025/12/31"
        with self.assertRaises(InputValidationError) as c4: _run(b)
        self.assertEqual(c4.exception.code, "invalid_date")
        b = _load("spv_no_notes.json"); b["periods"][0].pop("period_type")
        with self.assertRaises(InputValidationError) as c5: _run(b)
        self.assertEqual(c5.exception.code, "invalid_period_type")

    def test_35_exit1_duplicate_annual_legacy_root_and_no_bs03(self) -> None:
        # Duplicate annual for same scope+year
        b = _load("spv_no_notes.json")
        p2 = copy.deepcopy(b["periods"][0]); p2["period_id"] = "2025FY_dup"
        b["periods"] = [b["periods"][0], p2]
        with self.assertRaises(InputValidationError) as c1: _run(b)
        self.assertEqual(c1.exception.code, "duplicate_annual_period_for_year")
        # Legacy root statements
        b2 = _load("spv_no_notes.json")
        b2["statements"] = {"balance_sheet": {"total_assets": "100"}}
        b2["periods"] = [{"as_of": "2025-12-31", "period_type": "annual", "audit_status": "audited"}]
        with self.assertRaises(InputValidationError) as c2: _run(b2)
        self.assertEqual(c2.exception.code, "legacy_root_statements_unsupported")
        # No G1-BS-03 executed
        b3 = _load("spv_no_notes.json")
        b3["periods"] = [{"as_of": "2025-12-31", "period_type": "annual", "audit_status": "audited", "statements": {}}]
        with self.assertRaises(InputValidationError) as c3: _run(b3)
        self.assertEqual(c3.exception.code, "no_reconcilable_statements")

    def test_36_enrich_bundle_byte_idempotent_preserves_manual_items(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            bp = Path(td) / "bundle.json"
            data = _load("mfg_group_full.json")
            data["ratios"] = [{"period_id": "2025FY_cons", "name": "manual_ratio", "value": "1.23", "generated_by": "analyst"}]
            data["risk_signals"] = [{"period_id": "2025FY_cons", "signal_id": "MANUAL-1", "rule": "manual", "verdict": "attention", "follow_up": "check"}]
            bp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            rc1 = cli_main(["--bundle", str(bp), "--out-dir", td, "--enrich-bundle"])
            self.assertEqual(rc1, 0)
            snap1 = bp.read_bytes()
            rc2 = cli_main(["--bundle", str(bp), "--enrich-bundle"])
            self.assertEqual(rc2, 0)
            snap2 = bp.read_bytes()
            self.assertEqual(snap1, snap2)
            loaded = json.loads(snap2.decode("utf-8"))
            self.assertTrue(any(r.get("name") == "manual_ratio" for r in loaded["ratios"]))
            self.assertTrue(any(s.get("signal_id") == "MANUAL-1" for s in loaded["risk_signals"]))
            self.assertTrue((Path(td) / "reconciliation_report.json").is_file())
            self.assertTrue((Path(td) / "reconciliation_report.md").is_file())
            self.assertTrue((Path(td) / "reconciliation_checks.csv").is_file())

    def test_37_exit2_still_enriches_and_strict_reconcile_waivers_and_anti_drift(self) -> None:
        val_script = str(SCRIPTS_DIR / "validate_financial_evidence.py")
        with tempfile.TemporaryDirectory() as td:
            bp = Path(td) / "fail_bundle.json"
            data = _load("mfg_group_full.json")
            data["periods"][4]["statements"]["balance_sheet"]["ending"]["paid_in_capital"] = "70000000.00"
            data["periods"][4]["statements"]["balance_sheet"]["ending"]["retained_earnings"] = "75000000.00"
            bp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            rc = cli_main(["--bundle", str(bp), "--enrich-bundle"])
            self.assertEqual(rc, 2)
            enriched = json.loads(bp.read_text(encoding="utf-8"))
            self.assertEqual(enriched["reconciliation"]["hard_fails"], 1)
            # Without waiver -> strict-reconcile fails (exit 1)
            r1 = subprocess.run([sys.executable, val_script, "--strict-reconcile", str(bp)], capture_output=True, text=True)
            self.assertEqual(r1.returncode, 1)
            # With partial/wrong waiver -> still fails
            enriched["reconciliation"]["defect_waivers"] = [{"check_ids": ["WRONG:ID"], "reason": "r", "refs": ["ref"]}]
            bp.write_text(json.dumps(enriched, ensure_ascii=False, indent=2), encoding="utf-8")
            r2 = subprocess.run([sys.executable, val_script, "--strict-reconcile", str(bp)], capture_output=True, text=True)
            self.assertEqual(r2.returncode, 1)
            # With exact covering waiver -> passes (exit 0)
            enriched["reconciliation"]["defect_waivers"] = [{"check_ids": enriched["reconciliation"]["hard_fail_check_ids"], "reason": "审计附注说明反向购买股本差异", "refs": ["审计报告附注五(30)"]}]
            bp.write_text(json.dumps(enriched, ensure_ascii=False, indent=2), encoding="utf-8")
            r3 = subprocess.run([sys.executable, val_script, "--strict-reconcile", str(bp)], capture_output=True, text=True)
            self.assertEqual(r3.returncode, 0, r3.stdout + r3.stderr)
            # Mutate input amount after reconciliation -> input_sha256 drift caught!
            enriched["periods"][0]["statements"]["balance_sheet"]["ending"]["monetary_funds"] = "50000001.00"
            bp.write_text(json.dumps(enriched, ensure_ascii=False, indent=2), encoding="utf-8")
            r4 = subprocess.run([sys.executable, val_script, "--strict-reconcile", str(bp)], capture_output=True, text=True)
            self.assertEqual(r4.returncode, 1)

    def test_38_strict_reconcile_rejects_bool_int_and_upstream_fail_unwaivable(self) -> None:
        val_script = str(SCRIPTS_DIR / "validate_financial_evidence.py")
        with tempfile.TemporaryDirectory() as td:
            bp = Path(td) / "b.json"
            data = _load("spv_no_notes.json")
            bp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            self.assertEqual(cli_main(["--bundle", str(bp), "--enrich-bundle"]), 0)
            obj = json.loads(bp.read_text(encoding="utf-8"))
            # bool pseudo-int rejected
            obj["reconciliation"]["hard_fails"] = False
            bp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
            r1 = subprocess.run([sys.executable, val_script, "--strict-reconcile", str(bp)], capture_output=True, text=True)
            self.assertEqual(r1.returncode, 1)
            # upstream_creditbundle_fails > 0 rejected even with waivers
            obj["reconciliation"]["hard_fails"] = 0
            obj["reconciliation"]["upstream_creditbundle_fails"] = 1
            obj["reconciliation"]["summary_status"] = "upstream_creditbundle_fail"
            obj["reconciliation"]["defect_waivers"] = [{"check_ids": ["creditbundle:G5-CH-05"], "reason": "x", "refs": ["y"]}]
            bp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
            r2 = subprocess.run([sys.executable, val_script, "--strict-reconcile", str(bp)], capture_output=True, text=True)
            self.assertEqual(r2.returncode, 1)

    def test_39_validator_backward_compat_exit2_on_missing_file(self) -> None:
        val_script = str(SCRIPTS_DIR / "validate_financial_evidence.py")
        r = subprocess.run([sys.executable, val_script, "/nonexistent/path/bundle.json"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


class TestT9PrivacySyntaxAndBudgetCompliance(unittest.TestCase):
    def test_40_no_local_abs_paths_or_external_privacy_wordlist_hits(self) -> None:
        forbidden_prefix = "/" + "Users" + "/"
        wordlist_path = os.environ.get("LOCAL_PRIVACY_WORDLIST")
        words: List[str] = []
        if wordlist_path and Path(wordlist_path).is_file():
            words = [w.strip() for w in Path(wordlist_path).read_text(encoding="utf-8").splitlines() if w.strip()]
        for p in SKILL_DIR.rglob("*"):
            if not p.is_file() or "__pycache__" in p.parts or p.suffix in (".pyc",):
                continue
            txt = p.read_text(encoding="utf-8", errors="ignore")
            self.assertNotIn(forbidden_prefix, txt, f"Hardcoded local path found in {p}")
            for w in words:
                self.assertNotIn(w, txt, f"Privacy wordlist term found in {p}")

    def test_41_python39_syntax_stdlib_only_no_math_sqrt_and_dag(self) -> None:
        allowed_stdlib = {
            "__future__", "argparse", "copy", "csv", "dataclasses", "datetime",
            "decimal", "hashlib", "json", "os", "pathlib", "re", "sys", "typing",
        }
        internal = {"reconcile_catalog", "reconcile_credit", "reconcile_render", "reconcile_statements"}
        for py in sorted(SCRIPTS_DIR.glob("*.py")):
            src = py.read_text(encoding="utf-8")
            self.assertIn("from __future__ import annotations", src, f"{py.name} missing future annotations")
            self.assertNotIn("math.sqrt", src, f"{py.name} uses forbidden math.sqrt")
            tree = ast.parse(src, filename=str(py))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        self.assertIn(top, allowed_stdlib | internal, f"{py.name} imports disallowed {top}")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    top = node.module.split(".")[0]
                    self.assertIn(top, allowed_stdlib | internal, f"{py.name} imports disallowed {top}")
                    if py.name == "validate_financial_evidence.py":
                        self.assertNotIn(top, internal, "validate_financial_evidence.py must have zero internal imports")
                    if py.name == "reconcile_catalog.py":
                        self.assertNotIn(top, internal, "reconcile_catalog.py must have zero internal imports")

    def test_42_line_count_budgets(self) -> None:
        budgets = {
            SCRIPTS_DIR / "reconcile_catalog.py": 440,
            SCRIPTS_DIR / "reconcile_statements.py": 880,
            SCRIPTS_DIR / "reconcile_credit.py": 380,
            SCRIPTS_DIR / "reconcile_render.py": 360,
            SCRIPTS_DIR / "validate_financial_evidence.py": 190,
            SKILL_DIR / "SKILL.md": 135,
            SKILL_DIR / "schemas" / "financial-evidence.schema.json": 280,
            SKILL_DIR / "references" / "challenge-contract.md": 60,
            SKILL_DIR / "references" / "reconciliation-engine-contract.md": 300,
        }
        prod_total = 0
        for path, limit in budgets.items():
            cnt = len(path.read_text(encoding="utf-8").splitlines())
            self.assertLessEqual(cnt, limit, f"{path.name} has {cnt} lines (limit {limit})")
            if path.parent == SCRIPTS_DIR:
                prod_total += cnt
        self.assertLessEqual(prod_total, 2250, f"Total production scripts {prod_total} > 2250")


class TestT10P1P2Regressions(unittest.TestCase):
    def test_43_p1_1_ch03_balance_priority_over_contract_amount(self) -> None:
        b = _load("holding_zero_rev.json")
        b["periods"] = [b["periods"][1]]
        b["periods"][0]["contingencies"] = {"external_guarantee_balance": "20000000.00"}
        cb = _load("creditbundle_holding_same_date.json")
        cb["credit_report"]["other_borrower_responsibility"] = [{
            "record_id": "OB-BAL", "source_ref": "credit.pdf#4",
            "normalized_fields": {"balance": "20000000.00", "responsibility_amount": "50000000.00"},
        }]
        cb["credit_report"]["guarantee_transaction_responsibility"] = []
        rep = _run(b, cb)
        ch03 = _find_checks(rep, "G5-CH-03", "2025FY_parent")[0]
        self.assertEqual(ch03["status"], "pass")
        self.assertEqual(ch03["diagnostics"]["other_borrower_responsibility"], "20000000.00")
        self.assertEqual(ch03["diagnostics"]["other_borrower_balance"], "20000000.00")
        self.assertEqual(ch03["diagnostics"]["other_borrower_contract_amount"], "50000000.00")

    def test_44_p1_7_ch03_dual_table_single_nonzero_vs_both_or_zero(self) -> None:
        b = _load("holding_zero_rev.json")
        b["periods"] = [b["periods"][1]]
        b["periods"][0]["contingencies"] = {"external_guarantee_balance": "30000000.00"}
        cb = _load("creditbundle_holding_same_date.json")
        cb["credit_report"]["other_borrower_responsibility"] = []
        rep_ok = _run(b, cb)
        self.assertEqual(_find_checks(rep_ok, "G5-CH-03", "2025FY_parent")[0]["status"], "pass")

        cb_both = copy.deepcopy(cb)
        cb_both["credit_report"]["other_borrower_responsibility"] = [{"record_id": "OB-1", "normalized_fields": {"balance": "30000000.00"}}]
        ch_both = _find_checks(_run(b, cb_both), "G5-CH-03", "2025FY_parent")[0]
        self.assertEqual(ch_both["status"], "material_mismatch")
        self.assertIn("other_borrower=30000000.00", ch_both["notes"])
        self.assertIn("guarantee_tx=30000000.00", ch_both["notes"])

        cb_zero = copy.deepcopy(cb)
        cb_zero["credit_report"]["guarantee_transaction_responsibility"] = []
        ch_zero = _find_checks(_run(b, cb_zero), "G5-CH-03", "2025FY_parent")[0]
        self.assertEqual(ch_zero["status"], "material_mismatch")
        self.assertIn("other_borrower=0.00", ch_zero["notes"])

        b["periods"][0]["contingencies"] = {"no_material_contingency_stated": True}
        self.assertEqual(_find_checks(_run(b, cb_zero), "G5-CH-03", "2025FY_parent")[0]["status"], "pass")

    def test_45_p1_2_channel_b_bidirectional_cross_scope_and_scope_note(self) -> None:
        b = _load("mfg_group_full.json")
        b["periods"] = [b["periods"][4]]  # 2025FY_parent only: loans 30M+40M=70M
        cb = _load("creditbundle_mfg_mixed_dates.json")
        cb["as_of"] = {"credit_report": None, "bank_ledger": "2025-12-31"}
        cb["summary"] = {}
        cb["credit_report"] = {}
        for row in cb["bank_ledger"]["bank_summary"]:
            row["as_of"] = "2025-12-31"
        # Bank ledger (consolidated) loans = 120M > parent financial = 70M -> scope_divergence_observed + note
        rep1 = _run(b, cb)
        ch1 = [c for c in _find_checks(rep1, "G5-CH-01", "2025FY_parent") if c["source"] == "bank_ledger"][0]
        self.assertEqual(ch1["status"], "scope_divergence_observed")
        proj1 = [c for c in rep1["challenge_results"] if c["check_id"] == "G5-CH-01"][0]
        self.assertTrue(proj1.get("scope_mismatch_note"))

        # Parent financial = 150M > bank ledger (consolidated) = 120M -> standalone > cons -> material_mismatch!
        b2 = copy.deepcopy(b)
        par_bs = b2["periods"][0]["statements"]["balance_sheet"]["ending"]
        par_bs["long_term_borrowings"] = "120000000.00"
        par_bs["non_current_liabilities_total"] = "120000000.00"
        par_bs["total_liabilities"] = "170000000.00"
        par_bs["retained_earnings"] = "-15000000.00"
        par_bs["total_equity"] = "80000000.00"
        rep2 = _run(b2, cb)
        ch2 = [c for c in _find_checks(rep2, "G5-CH-01", "2025FY_parent") if c["source"] == "bank_ledger"][0]
        self.assertEqual(ch2["status"], "material_mismatch")

        # Combined used_amount branch (L288) also emits scope_mismatch_note on cons > standalone
        cb_u = copy.deepcopy(cb)
        for row in cb_u["bank_ledger"]["bank_summary"]:
            row.pop("product_balances", None)
        rep3 = _run(b, cb_u)
        ch3 = [c for c in _find_checks(rep3, "G5-CH-01", "2025FY_parent") if c["source"] == "bank_ledger"][0]
        self.assertEqual(ch3["status"], "scope_divergence_observed")
        self.assertTrue(rep3["challenge_results"][0].get("scope_mismatch_note"))

    def test_46_p1_3_channel_b_ba_zero_catches_financial_notes_payable(self) -> None:
        b = _load("mfg_group_full.json")
        b["periods"] = [b["periods"][3]]  # 2025FY_cons has notes_payable = 20M
        cb = _load("creditbundle_mfg_mixed_dates.json")
        cb["as_of"] = {"credit_report": None, "bank_ledger": "2025-12-31"}
        cb["credit_report"] = {}
        cb["bank_ledger"]["bank_summary"] = [{
            "bank_name": "示例银行", "as_of": "2025-12-31",
            "credit_quota": {"value": "200000000.00", "status": "reported"},
            "used_amount": {"value": "118000000.00", "status": "reported"},
            "product_balances": {"流动资金贷款": {"value": "118000000.00", "status": "reported"}},
            "source_ref": "台账.xlsx#1",
        }]
        cb["summary"] = {"bank_ledger_used_total": "118000000.00"}
        rep = _run(b, cb)
        ba_ch = _find_checks(rep, "G5-CH-02", "2025FY_cons")
        self.assertEqual(len(ba_ch), 1)
        self.assertEqual(ba_ch[0]["status"], "material_mismatch")
        self.assertEqual(ba_ch[0]["expected"], "0.00")

    def test_47_p1_4_wan_yuan_ch05_and_g4_loans_calc_tol(self) -> None:
        b = _load("holding_zero_rev.json")
        b["periods"] = [b["periods"][1]]
        cb = {
            "bundle_version": "creditbundle.v1",
            "subject": {"name": "示例控股投资有限公司", "scope": "consolidated", "uscc": "91000000000000003C"},
            "unit_policy": {"canonical_unit": "wan_yuan"},
            "as_of": {"credit_report": None, "bank_ledger": "2025-12-31"},
            "summary": {"bank_ledger_used_total": "1000.03"},
            "bank_ledger": {"bank_summary": [
                {"bank_name": f"Bank{i}", "as_of": "2025-12-31", "used_amount": {"value": "100.00", "status": "reported"}}
                for i in range(10)
            ]},
        }
        # 11 wan_yuan d=2 cells -> tol = 550.00 yuan; 0.03 wan_yuan = 300 yuan <= 550 -> pass!
        rep = _run(b, cb)
        self.assertEqual(rep["summary"]["upstream_creditbundle_fails"], 0)
        cb["summary"]["bank_ledger_used_total"] = "1000.10"  # 1000 yuan > 550 -> upstream_fail
        self.assertEqual(_run(b, cb)["summary"]["upstream_creditbundle_fails"], 1)

        # G4-BND-01 loans lower bound in wan_yuan
        b2 = _load("holding_zero_rev.json")
        b2["unit_policy"]["default_unit"] = "wan_yuan"
        for p in b2["periods"]:
            p["unit"] = "wan_yuan"
            bs = p["statements"]["balance_sheet"]["ending"]
            for k, v in list(bs.items()):
                bs[k] = str(Decimal(v) / Decimal("10000"))
        # Remove CFS/supp from parent to keep test focused on G4 loans
        b2["periods"][0]["statements"]["balance_sheet"]["ending"]["long_term_borrowings"] = "100.00"
        b2["periods"][0]["statements"]["balance_sheet"]["ending"]["non_current_liabilities_total"] = "100.00"
        b2["periods"][0]["statements"]["balance_sheet"]["ending"]["total_liabilities"] = "3100.00"
        b2["periods"][0]["statements"]["balance_sheet"]["ending"]["total_assets"] = "40000.00"
        b2["periods"][0]["statements"]["balance_sheet"]["ending"]["fixed_assets"] = "33000.00"
        b2["periods"][0]["statements"]["balance_sheet"]["ending"]["non_current_assets_total"] = "33000.00"
        b2["periods"][0]["statements"]["balance_sheet"]["ending"]["retained_earnings"] = "26900.00"
        b2["periods"][0]["statements"]["balance_sheet"]["ending"]["equity_attributable_to_parent"] = "35900.00"
        b2["periods"][0]["statements"]["balance_sheet"]["ending"]["total_equity"] = "36900.00"
        par_bs = b2["periods"][1]["statements"]["balance_sheet"]["ending"]
        par_bs["short_term_borrowings"] = "100.01"  # 100 yuan > cons 100.00, within calc_tol=150
        par_bs["current_liabilities_total"] = "600.01"
        par_bs["total_liabilities"] = "600.01"
        par_bs["retained_earnings"] = "1899.99"
        par_bs["total_equity"] = "11899.99"
        rep_g4 = _run(b2)
        self.assertFalse(any("银行借款下界" in c["check_name"] for c in _find_checks(rep_g4, "G4-BND-01")))

    def test_48_p1_5_xst01_note_check_includes_note_rest_cells_eps(self) -> None:
        b = _load("spv_no_notes.json")
        b["periods"] = [b["periods"][0]]
        p = b["periods"][0]
        p["unit"] = "wan_yuan"
        bs = p["statements"]["balance_sheet"]["ending"]
        bs.pop("cash_and_equivalents", None)
        bs["monetary_funds"] = "1000.00"
        bs["current_assets_total"] = "1000.00"
        bs["construction_in_progress"] = "9000.00"
        bs["non_current_assets_total"] = "9000.00"
        bs["total_assets"] = "10000.00"
        bs["other_payables"] = "8000.00"
        bs["current_liabilities_total"] = "8000.00"
        bs["total_liabilities"] = "8000.00"
        bs["paid_in_capital"] = "2000.00"
        bs["total_equity"] = "2000.00"
        cfs = p["statements"]["cash_flow_statement"]
        for k, v in list(cfs.items()):
            cfs[k] = str(Decimal(v) / Decimal("10000"))
        cfs["ending_cash_equivalents"] = "900.00"
        cfs["net_increase_in_cash"] = "900.00"
        # implied_non_ce = 1,000,000; 5 restricted lines in wan_yuan (eps=50 each -> tol_note=350)
        # sum = 100.025 wan_yuan = 1,000,250 -> diff 250 > 100, <= 350 -> pass!
        p["notes_breakdowns"] = [{
            "note_id": "N-CASH-WY", "target_statement": "balance_sheet", "target_account": "monetary_funds",
            "note_scope": "cash_and_equivalents_composition", "unit": "wan_yuan", "source_decimals": 2, "structure": "sum",
            "components": [
                {"label": "活期存款", "amount": "899.975", "category": "bank_deposit"},
                *[
                    {"label": f"受限{i}", "amount": "20.005", "restricted": True, "non_cash_equivalent": True, "category": "restricted_deposit"}
                    for i in range(5)
                ],
            ],
        }]
        rep = _run(b)
        x01 = _find_checks(rep, "G1-XST-01", "2025FY_spv")[0]
        self.assertEqual(x01["status"], "pass")
        self.assertTrue(x01["diagnostics"].get("rounding_tail"))

    def test_49_p1_6_xst08_aligns_opening_ending_d1y_fallback(self) -> None:
        b = _load("mfg_group_full.json")
        p25 = b["periods"][3]
        b["periods"] = [p25]
        # Give opening non_current_liabilities_due_within_1y=10M without memo_open split (d1y_fb_open=True)
        bs_o = p25["statements"]["balance_sheet"]["opening"]
        bs_o["short_term_borrowings"] = "35000000.00"
        bs_o["non_current_liabilities_due_within_1y"] = "10000000.00"
        rep = _run(b)
        # ibd_narrow keeps best ending split: 50 + 8 + 60 = 118M
        ibd_n = [r for r in rep["ratios"] if r["period_id"] == "2025FY_cons" and r["name"] == "ibd_narrow"][0]
        self.assertEqual(ibd_n["value"], "118000000.00")
        # XST-08 debt_cf aligns ending to 50 + 10 + 60 = 120M vs opening 35 + 10 + 55 = 100M -> dd = 20M
        dcf = [c for c in _find_checks(rep, "G1-XST-08", "2025FY_cons") if c["diagnostics"].get("sub_key") == "debt_cf"][0]
        self.assertEqual(dcf["expected"], "20000000.00")
        self.assertTrue(dcf["diagnostics"].get("aligned_d1y_fallback"))
        irt = [c for c in _find_checks(rep, "G1-XST-08", "2025FY_cons") if c["diagnostics"].get("sub_key") == "implied_rate"][0]
        self.assertTrue(irt["diagnostics"].get("aligned_d1y_fallback"))
        # avg_d = (120 + 100) / 2 = 110M -> 6.5M / 110M = 0.0591
        self.assertEqual(irt["diagnostics"]["implied_rate"], "0.0591")

    def test_50_p2_1_hard_fail_check_ids_no_opening_ending_collision(self) -> None:
        b = _load("spv_no_notes.json")
        b["periods"] = [b["periods"][1]]  # 2026H1_spv has both opening and ending
        bs = b["periods"][0]["statements"]["balance_sheet"]
        bs["opening"]["total_assets"] = "99999000.00"
        bs["ending"]["total_assets"] = "109999000.00"
        bs["opening"]["fixed_assets"] = "5000.00"
        bs["ending"]["fixed_assets"] = "5000.00"
        bs["memo_items"] = {
            "opening": {"fixed_assets_cost": "10000.00", "accumulated_depreciation": "2000.00"},
            "ending": {"fixed_assets_cost": "10000.00", "accumulated_depreciation": "2000.00"},
        }
        rep = _run(b)
        hids = rep["summary"]["hard_fail_check_ids"]
        for expected_id in ("2026H1_spv:G1-BS-01", "2026H1_spv:G1-BS-01:opening", "2026H1_spv:G1-BS-03", "2026H1_spv:G1-BS-03:opening", "2026H1_spv:G1-BS-06", "2026H1_spv:G1-BS-06:opening"):
            self.assertIn(expected_id, hids)
        self.assertEqual(len(hids), len(set(hids)))

    def test_51_p2_2_xst03_summary_matrix_conflicts_adj_and_dividends(self) -> None:
        b = _load("mfg_group_full.json")
        p25 = b["periods"][3]
        b["periods"] = [p25]
        eq = p25["statements"]["equity_changes"]
        eq["beginning_adjustment_re"] = "500000.00"  # open.RE - prior.RE == 0 -> conflict!
        eq["beginning_adjustment_oci"] = "200000.00"  # open.OCI - prior.OCI == 0 -> conflict!
        eq["dividends_declared"] = "9000000.00"
        eq["matrix"]["movement_details"] = {
            "profit_distribution": {
                "surplus_reserve_app": {"surplus_reserve": "3000000.00", "retained_earnings": "-3000000.00"},
                "distribution_to_owners": {"retained_earnings": "-8000000.00", "equity_attributable_to_parent": "-8000000.00", "total_equity": "-8000000.00"},
            }
        }
        rep = _run(b)
        sks = {c["diagnostics"].get("sub_key") for c in _find_checks(rep, "G1-XST-03", "2025FY_cons") if c["status"] == "fail"}
        self.assertTrue({"dup_sm_adj_re", "dup_sm_adj_oci", "dup_sm_div"}.issubset(sks))

        # Pure single-dividend profit_distribution row without movement_details
        b2 = _load("mfg_group_full.json")
        p2 = b2["periods"][3]
        b2["periods"] = [p2]
        eq2 = p2["statements"]["equity_changes"]
        eq2["dividends_declared"] = "9000000.00"
        mx2 = eq2["matrix"]
        mx2["movements"]["profit_distribution"] = {
            "retained_earnings": "-8000000.00", "equity_attributable_to_parent": "-8000000.00",
            "minority_interest": "-500000.00", "total_equity": "-8500000.00",
        }
        mx2["ending"]["surplus_reserve"] = "12000000.00"
        mx2["ending"]["retained_earnings"] = "63000000.00"
        p2["statements"]["balance_sheet"]["ending"]["surplus_reserve"] = "12000000.00"
        p2["statements"]["balance_sheet"]["ending"]["retained_earnings"] = "63000000.00"
        rep2 = _run(b2)
        sks2 = {c["diagnostics"].get("sub_key") for c in _find_checks(rep2, "G1-XST-03", "2025FY_cons") if c["status"] == "fail"}
        self.assertIn("dup_sm_div", sks2)

    def test_52_p2_3_g2_rf02_missing_cfs_and_unified_coverage_gaps(self) -> None:
        b = _load("spv_no_notes.json")
        b["periods"][1]["statements"].pop("cash_flow_statement", None)
        cb = {
            "bundle_version": "creditbundle.v1",
            "subject": {"name": "示例电站项目有限公司", "scope": "parent_standalone", "uscc": "91000000000000002B"},
            "unit_policy": {"canonical_unit": "yuan"},
            "as_of": {"credit_report": "2025-12-31", "bank_ledger": None},
            "credit_report": {},
        }
        rep = _run(b, cb)
        rf02 = _find_checks(rep, "G2-RF-02", "2026H1_spv")
        self.assertEqual(rf02[0]["status"], "skipped_missing_data")
        gap_ids = {(g["period"], g["check_id"]) for g in rep["coverage_gaps"]}
        self.assertIn(("2026H1_spv", "G2-RF-02"), gap_ids)
        self.assertIn(("2025FY_spv", "G5-CH-01"), gap_ids)

    def test_53_p2_4_alias_dash_and_validator_null_arrays(self) -> None:
        b = _load("spv_no_notes.json")
        b["periods"] = [b["periods"][0]]
        b["periods"][0]["statements"]["balance_sheet"]["ending"]["monetary_funds"] = "--"
        rep = _run(b)
        self.assertEqual(rep["summary"]["hard_fails"], 0)

        val_script = str(SCRIPTS_DIR / "validate_financial_evidence.py")
        with tempfile.TemporaryDirectory() as td:
            for bad_patch in (
                {"periods": None},
                {"periods": {}},
                {"challenge_results": None},
                {"risk_signals": None},
            ):
                bp = Path(td) / "bad.json"
                data = _load("spv_no_notes.json")
                data.update(bad_patch)
                bp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                for extra in ([], ["--strict-reconcile"]):
                    r = subprocess.run([sys.executable, val_script, *extra, str(bp)], capture_output=True, text=True)
                    self.assertEqual(r.returncode, 1, f"Expected exit 1 for {bad_patch} {extra}, got {r.returncode}: {r.stderr}")
                    self.assertNotIn("TypeError", r.stderr)


if __name__ == "__main__":
    unittest.main()
