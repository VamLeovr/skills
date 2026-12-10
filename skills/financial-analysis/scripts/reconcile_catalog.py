#!/usr/bin/env python3
"""Canonical catalogs, strict Decimal/date parsers, tolerance, credit unpackers and diagnostics."""

from __future__ import annotations

import datetime
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

ENGINE_VERSION = "reconcile-statements.v1"
ZERO, ONE, HALF, HUNDRED, MIN_TOL = Decimal("0"), Decimal("1"), Decimal("0.5"), Decimal("100"), Decimal("1.00")
NULL_TOKENS = {"", "--", "—", "-", "n/a", "null", "none"}

UNIT_FACTORS: Dict[str, Decimal] = {
    **{k: Decimal("1") for k in ("yuan", "元", "cny", "rmb", "cny_yuan", "rmb_yuan")},
    **{k: Decimal("1000") for k in ("thousand_yuan", "千元", "cny_thousand", "rmb_thousand")},
    **{k: Decimal("10000") for k in ("wan_yuan", "万元", "cny_wan", "rmb_wan", "wan")},
    **{k: Decimal("100000000") for k in ("yi_yuan", "亿元", "cny_yi", "rmb_yi", "yi")},
}
COARSE_UNITS = {"yi_yuan", "亿元", "cny_yi", "rmb_yi", "yi"}
SCOPE_ALIASES = {
    "consolidated": "consolidated", "group": "consolidated",
    "parent_standalone": "parent_standalone", "single_entity": "parent_standalone",
    "standalone": "parent_standalone", "parent": "parent_standalone",
}
BS_GROUPS = {"current_assets_total", "non_current_assets_total", "current_liabilities_total", "non_current_liabilities_total", "equity_attributable_to_parent", "total_equity", "memo"}
IS_GROUPS = {"total_operating_revenue", "total_operating_cost", "operating_profit_add", "operating_profit_sub", "non_operating_add", "non_operating_sub", "memo"}
CFS_GROUPS = {"operating_inflow", "operating_outflow", "investing_inflow", "investing_outflow", "financing_inflow", "financing_outflow", "memo"}
BS_CONTROL_KEYS = {"partial_extraction", "partial_reason", "subtotals_map", "memo_items", "is_basis"}
IS_CONTROL_KEYS = {"subtotals_map", "is_basis"}
CFS_CONTROL_KEYS = {"partial_extraction", "partial_reason", "subtotals_map"}
BS_TOTAL_KEYS = {
    "current_assets_total", "non_current_assets_total", "total_assets",
    "current_liabilities_total", "non_current_liabilities_total", "total_liabilities",
    "equity_attributable_to_parent", "minority_interest", "total_equity", "total_liabilities_and_equity",
}
CAS_2019_BS_MEMO_KEYS = {
    "interest_receivable", "dividends_receivable", "interest_payable", "dividends_payable",
    "engineering_materials", "fixed_assets_liquidation", "special_payables",
    "data_resources_inventories", "data_resources_intangible_assets", "data_resources_development_expenditure",
}
BS_MEMO_ALL_KEYS = CAS_2019_BS_MEMO_KEYS | {
    "fixed_assets_cost", "accumulated_depreciation", "fixed_assets_net_value", "fixed_assets_impairment",
    "non_bs_cash_equivalents", "non_current_liabilities_due_within_1y_debt", "financing_long_term_payables",
}

FIN_BS_CA = ("fin_settlement_provisions", "fin_lendings_to_banks", "fin_loans_and_advances_current")
FIN_BS_NCA = ("fin_loans_and_advances",)
FIN_BS_CL = ("fin_deposits_from_banks_and_customers", "fin_placements_from_banks", "fin_financial_assets_sold_for_repurchase")
FIN_IS_REV = ("fin_interest_income", "fin_fee_and_commission_income")
FIN_IS_COST = ("fin_interest_expense", "fin_fee_and_commission_expense")
FIN_CFS_OP_IN = ("fin_net_increase_customer_deposits", "fin_cash_received_interest_and_fees")
FIN_CFS_OP_OUT = ("fin_net_increase_customer_loans", "fin_cash_paid_interest_and_fees")

BS_CA_BASE = (
    "monetary_funds", "trading_financial_assets", "derivative_financial_assets", "notes_receivable",
    "accounts_receivable", "receivables_financing", "prepayments", "other_receivables",
    "buying_back_the_sale_of_financial_assets", "inventories", "consumable_biological_assets",
    "contract_assets", "held_for_sale_assets", "non_current_assets_due_within_1y", "prepaid_expenses", "other_current_assets",
)
BS_NCA_BASE = (
    "debt_investments", "other_debt_investments", "long_term_receivables", "long_term_equity_investments",
    "other_equity_instrument_investments", "other_non_current_financial_assets", "investment_properties", "fixed_assets",
    "construction_in_progress", "productive_biological_assets", "oil_and_gas_assets", "right_of_use_assets",
    "intangible_assets", "development_expenditure", "goodwill", "long_term_deferred_expenses", "deferred_tax_assets", "other_non_current_assets",
)
BS_CL_BASE = (
    "short_term_borrowings", "trading_financial_liabilities", "derivative_financial_liabilities", "notes_payable",
    "accounts_payable", "advances_from_customers", "contract_liabilities", "employee_benefits_payable", "taxes_payable",
    "other_payables", "held_for_sale_liabilities", "non_current_liabilities_due_within_1y", "accrued_expenses",
    "deferred_income_current", "short_term_bonds_payable", "other_current_liabilities",
)
BS_NCL_BASE = (
    "long_term_borrowings", "bonds_payable", "lease_liabilities", "long_term_payables",
    "long_term_employee_benefits_payable", "estimated_liabilities", "deferred_income", "deferred_tax_liabilities", "other_non_current_liabilities",
)
BS_EQ_PARENT = (
    "paid_in_capital", "other_equity_instruments", "capital_reserve", "less_treasury_stock", "treasury_stock_signed",
    "other_comprehensive_income", "special_reserve", "surplus_reserve", "general_risk_reserve", "retained_earnings",
    "foreign_currency_translation_diff", "unconfirmed_investment_losses",
)

IS_ALL_KEYS: Set[str] = {
    "total_operating_revenue", "revenue", "main_operating_revenue", "other_operating_revenue", *FIN_IS_REV,
    "total_operating_cost", "operating_cost", "main_operating_cost", "other_operating_cost", *FIN_IS_COST,
    "taxes_and_surcharges", "selling_expenses", "admin_expenses", "rd_expenses", "finance_expenses",
    "interest_expense", "interest_income", "net_interest_expense_small", "inv_income_associates", "amortized_cost_derecognition_gain",
    "other_income", "investment_income", "net_exposure_hedging_gain", "exchange_gain", "fv_change_gain",
    "credit_impairment_loss", "asset_impairment_loss", "asset_disposal_gain", "operating_profit",
    "non_operating_income", "non_operating_expenses", "total_profit", "income_tax_expense", "net_profit",
    "net_profit_continuing", "net_profit_discontinued", "net_profit_attributable_to_parent", "minority_profit",
    "oci_net_of_tax", "oci_attributable_to_parent", "oci_attributable_to_minority", "oci_not_reclassified_to_pl",
    "oci_reclassified_to_pl", "total_comprehensive_income", "total_ci_attributable_to_parent", "total_ci_attributable_to_minority",
}

CFS_ITEM_GROUPS: Dict[str, Tuple[str, ...]] = {
    "operating_inflow": ("cash_received_from_sales", "tax_refunds_received", "other_operating_inflow", *FIN_CFS_OP_IN),
    "operating_outflow": ("cash_paid_for_goods", "cash_paid_to_employees", "taxes_paid", "other_operating_outflow", *FIN_CFS_OP_OUT),
    "investing_inflow": ("cash_from_investment_recovery", "cash_from_investment_income", "cash_from_asset_disposal", "cash_from_subsidiary_disposal", "other_investing_inflow"),
    "investing_outflow": ("capex_cash_paid", "cash_paid_for_investments", "cash_paid_for_subsidiaries", "other_investing_outflow"),
    "financing_inflow": ("cash_from_equity_financing", "cash_from_borrowings", "cash_from_bonds_issued", "other_financing_inflow"),
    "financing_outflow": ("cash_paid_for_debt_repayment", "cash_paid_for_dividends_and_interest", "cash_paid_for_interest_small", "cash_paid_for_profit_distribution_small", "other_financing_outflow"),
}
CFS_ALL_KEYS: Set[str] = set().union(*CFS_ITEM_GROUPS.values()) | {
    "operating_inflow", "operating_outflow", "operating_net", "investing_inflow", "investing_outflow", "investing_net",
    "financing_inflow", "financing_outflow", "financing_net", "subsidiary_minority_investment_cash",
    "subsidiary_minority_dividends_cash", "fx_effect", "net_increase_in_cash", "opening_cash_equivalents", "ending_cash_equivalents",
}
EQ_MOVEMENT_ROWS = ("total_comprehensive_income", "owner_contributions_and_reductions", "profit_distribution", "internal_transfers", "special_reserve_net", "other_adjustments")
EQ_ADJ_ROWS = ("policy_change", "error_correction", "ucc_combination", "other")
SUPP_STANDARD_ADJ_KEYS: Set[str] = {
    "asset_impairment_provision", "credit_impairment_provision", "depreciation_fixed_assets", "depreciation_rou",
    "depreciation_oil_bio_ip", "depreciation_fixed_and_rou", "amortization_intangible", "amortization_lt_deferred",
    "disposal_loss_lt_assets", "retirement_loss_fixed_assets", "fv_change_loss", "finance_expenses_adj", "investment_loss",
    "deferred_tax_assets_decrease", "deferred_tax_liabilities_increase", "inventory_decrease",
    "operating_receivables_decrease", "operating_payables_increase", "share_based_payment", "other_adjustments",
}


class InputValidationError(Exception):
    def __init__(self, code: str, message: str, path: str = "$") -> None:
        super().__init__(f"[{code}] {path}: {message}")
        self.code, self.message, self.path = code, message, path


@dataclass(frozen=True)
class AmountCell:
    value: Decimal
    eps: Decimal
    raw_decimals: int
    unit_factor: Decimal


def is_strict_int(val: Any) -> bool:
    return isinstance(val, int) and not isinstance(val, bool)


def get_bs_group_items(statement_format: str) -> Dict[str, Tuple[str, ...]]:
    ca, nca, cl, ncl = list(BS_CA_BASE), list(BS_NCA_BASE), list(BS_CL_BASE), list(BS_NCL_BASE)
    if statement_format in ("cas_2019", "cas_legacy"):
        ca.extend(FIN_BS_CA); nca.extend(FIN_BS_NCA); cl.extend(FIN_BS_CL)
    if statement_format == "cas_legacy":
        ca.extend(("financial_assets_at_fvtpl", "notes_and_accounts_receivable", "interest_receivable", "dividends_receivable"))
        nca.extend(("available_for_sale_financial_assets", "held_to_maturity_investments", "engineering_materials", "fixed_assets_liquidation"))
        cl.extend(("financial_liabilities_at_fvtpl", "notes_and_accounts_payable", "interest_payable", "dividends_payable"))
        ncl.append("special_payables")
    elif statement_format == "cas_small":
        ca.extend(("short_term_investments", "interest_receivable", "dividends_receivable"))
        nca.extend(("long_term_bond_investments", "engineering_materials", "fixed_assets_liquidation"))
        cl.extend(("profits_payable", "interest_payable"))
        ncl.append("special_payables")
    return {
        "current_assets_total": tuple(ca), "non_current_assets_total": tuple(nca),
        "current_liabilities_total": tuple(cl), "non_current_liabilities_total": tuple(ncl),
        "equity_attributable_to_parent": BS_EQ_PARENT,
    }


def resolve_unit_factor(unit: Optional[str], path: str = "$") -> Tuple[str, Decimal]:
    key = (unit or "yuan").strip().lower()
    if key not in UNIT_FACTORS:
        raise InputValidationError("unknown_unit", f"Unsupported unit '{unit}'", path)
    return key, UNIT_FACTORS[key]


def normalize_scope(scope: Optional[str], fallback: str = "consolidated", path: str = "$") -> str:
    raw = (scope or fallback or "consolidated").strip().lower()
    if raw not in SCOPE_ALIASES:
        raise InputValidationError("invalid_scope", f"Unsupported scope '{scope}'", path)
    return SCOPE_ALIASES[raw]


def parse_iso_date(val: Any, path: str) -> datetime.date:
    if not isinstance(val, str) or len(val.strip()) < 10:
        raise InputValidationError("invalid_date", f"Expected YYYY-MM-DD date, got {val!r}", path)
    try:
        return datetime.date.fromisoformat(val.strip()[:10])
    except ValueError as exc:
        raise InputValidationError("invalid_date", f"Invalid ISO date {val!r}", path) from exc


def resolve_period_id(period: Dict[str, Any], default_scope: str) -> str:
    pid = period.get("period_id")
    if isinstance(pid, str) and pid.strip():
        return pid.strip()
    as_of = str(period.get("as_of") or "").strip()[:10]
    raw_scope = str(period.get("scope") or default_scope or "consolidated").strip().lower()
    return f"{as_of}_{SCOPE_ALIASES.get(raw_scope, raw_scope)}"


def parse_decimal_raw(val: Any, path: str) -> Optional[Decimal]:
    if val is None:
        return None
    if isinstance(val, bool):
        raise InputValidationError("invalid_number", f"Boolean is not a valid amount: {val!r}", path)
    if isinstance(val, Decimal):
        dec = val
    elif isinstance(val, int):
        dec = Decimal(val)
    elif isinstance(val, float):
        dec = Decimal(str(val))
    elif isinstance(val, str):
        s = val.strip()
        if s.lower() in NULL_TOKENS:
            return None
        s = s.replace(",", "").replace("，", "").replace("－", "-").replace("−", "-")
        if (s.startswith("(") and s.endswith(")")) or (s.startswith("（") and s.endswith("）")):
            s = "-" + s[1:-1].strip()
        try:
            dec = Decimal(s)
        except InvalidOperation as exc:
            raise InputValidationError("invalid_number", f"Invalid numeric string {val!r}", path) from exc
    else:
        raise InputValidationError("invalid_number", f"Unsupported numeric type {type(val).__name__}", path)
    if not dec.is_finite():
        raise InputValidationError("invalid_number", f"Non-finite number {val!r}", path)
    return dec


def parse_amount(val: Any, unit: Optional[str], source_decimals: Optional[int], path: str) -> Optional[AmountCell]:
    raw_dec = parse_decimal_raw(val, path)
    if raw_dec is None:
        return None
    _, factor = resolve_unit_factor(unit, path)
    exp = raw_dec.as_tuple().exponent
    lit_dec = max(0, -exp) if isinstance(exp, int) else 0
    if source_decimals is not None:
        if not is_strict_int(source_decimals) or source_decimals < 0:
            raise InputValidationError("invalid_source_decimals", f"Invalid source_decimals {source_decimals!r}", path)
        d_i = source_decimals
    else:
        d_i = lit_dec
    return AmountCell(value=raw_dec * factor, eps=HALF * (Decimal("10") ** (-d_i)) * factor, raw_decimals=d_i, unit_factor=factor)


def calc_tol(cells: Iterable[Optional[AmountCell]]) -> Decimal:
    total = sum((c.eps for c in cells if c is not None), ZERO)
    return total if total > MIN_TOL else MIN_TOL


def pair_tol(a: Optional[AmountCell], b: Optional[AmountCell]) -> Decimal:
    return calc_tol((a, b))


def fmt_dec(val: Optional[Decimal], places: Optional[int] = 2) -> Optional[str]:
    if val is None:
        return None
    if places is not None:
        return format(val.quantize(Decimal("10") ** (-places)), "f")
    s = format(val, "f")
    return (s.rstrip("0").rstrip(".") if "." in s else s) or "0"


def parse_subtotals_map(raw_map: Any, allowed_groups: Set[str], path: str) -> Dict[str, Tuple[str, int]]:
    if not raw_map:
        return {}
    if not isinstance(raw_map, dict):
        raise InputValidationError("invalid_subtotals_map", "subtotals_map must be an object", path)
    out: Dict[str, Tuple[str, int]] = {}
    for key, spec in raw_map.items():
        if isinstance(spec, str):
            grp, sign = spec, 1
        elif isinstance(spec, dict) and isinstance(spec.get("group"), str):
            grp, sign = spec["group"], spec.get("sign", 1)
            if not is_strict_int(sign) or sign not in (1, -1):
                raise InputValidationError("invalid_subtotals_map", f"sign must be 1 or -1 for {key}", f"{path}.{key}")
        else:
            raise InputValidationError("invalid_subtotals_map", f"Invalid entry for {key}", f"{path}.{key}")
        if grp not in allowed_groups:
            raise InputValidationError("invalid_subtotals_map", f"Invalid group '{grp}' for {key}", f"{path}.{key}")
        out[key] = (grp, sign)
    return out


def locate_scale_errors(
    signed_items: Sequence[Tuple[str, Decimal]], subtotal_name: str, subtotal_val: Decimal, diff: Decimal, abs_tol: Decimal,
) -> Tuple[List[Dict[str, Any]], List[str]]:
    candidates = list(signed_items) + [(subtotal_name, -subtotal_val)]
    hits: List[Dict[str, Any]] = []
    hits_10x: List[str] = []
    for k in (Decimal("10"), Decimal("100"), Decimal("1000"), Decimal("10000")):
        for acct, v in candidates:
            if v == ZERO:
                continue
            for direction, cond, inf in (
                ("enlarged", abs(diff - ((k - ONE) * v) / k) <= abs_tol, v / k),
                ("shrunk", abs(diff + (k - ONE) * v) <= abs_tol, v * k),
            ):
                if cond:
                    hits.append({"account": acct, "factor": int(k), "direction": direction, "recorded_value": fmt_dec(abs(v)), "inferred_value": fmt_dec(abs(inf))})
                    if k == Decimal("10") and acct not in hits_10x:
                        hits_10x.append(acct)
    return hits, hits_10x


def diagnose_column_swap(
    prev_bs_end: Dict[str, AmountCell], prev_bs_open: Dict[str, AmountCell],
    curr_bs_end: Dict[str, AmountCell], curr_bs_open: Dict[str, AmountCell],
    prev_cfs: Dict[str, AmountCell], curr_cfs: Dict[str, AmountCell],
) -> Optional[Dict[str, Any]]:
    anchors = ("total_assets", "total_equity", "monetary_funds")
    hyps = (
        ("H1_curr_swapped", curr_bs_end, prev_bs_end, "ending_cash_equivalents", "ending_cash_equivalents"),
        ("H2_prev_swapped", curr_bs_open, prev_bs_open, "opening_cash_equivalents", "opening_cash_equivalents"),
        ("H3_both_swapped", curr_bs_end, prev_bs_open, "ending_cash_equivalents", "opening_cash_equivalents"),
    )
    for hyp_name, c_bs, p_bs, ck, pk in hyps:
        matched: Dict[str, str] = {}
        shared = [a for a in anchors if a in c_bs and a in p_bs]
        for a in shared:
            if abs(c_bs[a].value - p_bs[a].value) <= pair_tol(c_bs[a], p_bs[a]):
                matched[a] = fmt_dec(c_bs[a].value) or "0.00"
        bs_hit = bool(shared) and len(matched) == len(shared)
        cfs_hit = ck in curr_cfs and pk in prev_cfs and abs(curr_cfs[ck].value - prev_cfs[pk].value) <= pair_tol(curr_cfs[ck], prev_cfs[pk])
        if cfs_hit:
            matched[f"cfs.{ck}"] = fmt_dec(curr_cfs[ck].value) or "0.00"
        if bs_hit or cfs_hit:
            return {"code": "suspected_period_column_swap", "swap_hypothesis": hyp_name, "matched_anchors": matched}
    return None


def format_source_ref(ref: Any) -> Optional[str]:
    if isinstance(ref, str) and ref.strip():
        return ref.strip()
    if isinstance(ref, dict):
        f, p = ref.get("file") or ref.get("source") or ref.get("document"), ref.get("page") or ref.get("sheet") or ref.get("location")
        return f"{f}#{p}" if (f and p is not None) else (str(f) if f else None)
    return None


def parse_deposit_ratio(val: Any, path: str) -> Optional[Decimal]:
    if val is None:
        return None
    is_pct = isinstance(val, str) and "%" in val
    dec = parse_decimal_raw(val.replace("%", "") if isinstance(val, str) else val, path)
    if dec is None:
        return None
    if dec < ZERO or dec > HUNDRED:
        raise InputValidationError("invalid_deposit_ratio", f"Deposit ratio out of [0, 100]: {val!r}", path)
    return (dec / HUNDRED) if (is_pct or dec > ONE) else dec


def _val_stat(raw: Any) -> Tuple[Any, Optional[str]]:
    return (raw.get("value"), raw.get("status")) if (isinstance(raw, dict) and ("value" in raw or "status" in raw)) else (raw, None)


def unpack_credit_record(rec: Dict[str, Any], unit: str, path: str) -> Optional[Dict[str, Any]]:
    if not isinstance(rec, dict):
        return None
    nf = rec.get("normalized_fields") if isinstance(rec.get("normalized_fields"), dict) else {}
    if (nf.get("value_status") or rec.get("value_status")) in ("blank", "not_disclosed"):
        return None
    pick = lambda keys: next((d[k] for d in (nf, rec) for k in keys if k in d and d[k] is not None), None)
    bal = parse_amount(pick(("balance", "outstanding_balance", "remaining_balance")), unit, None, f"{path}.balance")
    resp = parse_amount(pick(("responsibility_amount",)), unit, None, f"{path}.responsibility_amount")
    gua = parse_amount(pick(("guarantee_amount",)), unit, None, f"{path}.guarantee_amount")
    return {
        "record_id": rec.get("record_id") or nf.get("record_id"),
        "product": str(pick(("product", "credit_product", "business_type")) or ""),
        "balance": bal.value if bal else None,
        "responsibility_amount": resp.value if resp else None,
        "guarantee_amount": gua.value if gua else None,
        "deposit_ratio": parse_deposit_ratio(pick(("guarantee_deposit_ratio", "deposit_ratio", "margin_ratio")), f"{path}.deposit_ratio"),
        "source_ref": format_source_ref(rec.get("source_ref") or nf.get("source_ref")),
    }


def unpack_bank_summary_row(row: Dict[str, Any], unit: str, path: str) -> Dict[str, Any]:
    uv, us = _val_stat(row.get("used_amount"))
    uc = parse_amount(uv, unit, None, f"{path}.used_amount") if us not in ("blank", "not_disclosed") else None
    _, qs = _val_stat(row.get("credit_quota"))
    products: Dict[str, Decimal] = {}
    if isinstance(row.get("product_balances"), dict):
        for k, v in row["product_balances"].items():
            pv, ps = _val_stat(v)
            if ps not in ("blank", "not_disclosed"):
                pc = parse_amount(pv, unit, None, f"{path}.product_balances.{k}")
                if pc is not None:
                    products[str(k)] = pc.value
    rs = row.get("scope")
    return {
        "bank": str(row.get("bank_name") or row.get("bank") or ""),
        "as_of": str(row.get("as_of") or "").strip()[:10] or None,
        "scope": SCOPE_ALIASES.get(rs.strip().lower()) if isinstance(rs, str) else None,
        "used_amount": uc.value if uc else None,
        "used_amount_cell": uc,
        "quota_derived": qs == "derived",
        "product_balances": products,
        "source_ref": format_source_ref(row.get("source_ref")),
    }


def classify_credit_product(name: str) -> str:
    low = (name or "").strip().lower()
    if any(t in low for t in ("信用证", "保函", "委托贷款", "letter_of_credit", "letter_of_guarantee", "entrusted_loan", "l/c", "l/g")):
        return "excluded"
    if any(t in low for t in ("银承", "银行承兑", "承兑汇票", "bank_acceptance", "acceptance_bill")):
        return "bank_acceptance"
    return "loan"
