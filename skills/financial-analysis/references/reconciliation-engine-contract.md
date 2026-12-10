# Deterministic Financial Reconciliation Engine Contract (`reconcile-statements.v1`)

## 1. Runtime & Precision Rules
- Python 3.9+ standard library only (`from __future__ import annotations`, zero third-party packages, no `match/case`, no runtime `X | Y`).
- Full `decimal.Decimal` arithmetic via `json.loads(..., parse_float=Decimal)`; zero binary `float` or `math.sqrt` in calculations.
- Unit normalization to `CNY_YUAN`: `yuan`/`元`/`cny`/`rmb`/`cny_yuan`/`rmb_yuan` (`1`), `thousand_yuan`/`千元`/`cny_thousand`/`rmb_thousand` (`1000`), `wan_yuan`/`万元`/`cny_wan`/`rmb_wan`/`wan` (`10000`), `yi_yuan`/`亿元`/`cny_yi`/`rmb_yi`/`yi` (`100000000`, emits `coarse_source_unit` warn).
- Worst-case half-ULP tolerance across all non-null operands including target subtotal:
  - Per operand: `d_i = source_decimals` (nearest explicit) else literal decimals before unit scaling; `eps_i = Decimal("0.5") * (Decimal("10") ** (-d_i)) * unit_factor_i`.
  - Formula tolerance: `abs_tol = max(Decimal("1.00"), sum(eps_i))`; pair tolerance: `pair_tol = max(Decimal("1.00"), eps_a + eps_b)`.
- Challenge materiality defaults (CLI overridable): `challenge_abs_tol = 1000000.00`, `challenge_rel_tol = 0.02`, `zero_vs_nonzero_tol = 500000.00`.

## 2. Formats, Sign Conventions & Unmapped-Key Gate
- `accounting_standard`: `cas_general` (default) | `cas_small_enterprise`.
- `statement_format`: `cas_2019` (default for `cas_general`) | `cas_legacy` | `cas_small` (required for `cas_small_enterprise`; mismatch exits `1`).
- `sign_convention`: `cas_signed` (default, impairment losses negative) | `positive_expense` (impairment losses positive). `finance_expenses` and `income_tax_expense` always preserve source sign.
- Two-tier unmapped-key gate (excluding control keys and `subtotals_map` entries):
  - `None` or `Decimal("0")` → `warn` (`unmapped_zero_line_item`), non-blocking.
  - Non-zero → exit `1` (`unmapped_line_item`) with JSON path.
- `monetary_funds` is canonical cash key; `cash_and_equivalents` is accepted alias (both present → exit `1` `duplicate_alias_key`).
- `cas_2019` memo items (`interest_receivable`, `dividends_receivable`, `interest_payable`, `dividends_payable`, `engineering_materials`, `fixed_assets_liquidation`, `special_payables`, `data_resources_*`) are excluded from BS subtotal sums; appearing in both BS main side and `memo_items[side]` exits `1` (`duplicate_memo_key`).
- `cas_legacy` adds `financial_assets_at_fvtpl`, `financial_liabilities_at_fvtpl`, `available_for_sale_financial_assets`, `held_to_maturity_investments`, `notes_and_accounts_receivable`, `notes_and_accounts_payable`, plus independent `interest/dividends_receivable/payable`, `engineering_materials`, `fixed_assets_liquidation`, `special_payables`.
- `cas_small` adds `short_term_investments`, `long_term_bond_investments`, `profits_payable`, `fixed_assets_book_value` (alias for `fixed_assets`), `net_interest_expense_small` (legal negative), `cash_paid_for_interest_small` + `cash_paid_for_profit_distribution_small` (summed into financing outflow).
- Group finance-company 16 high-frequency keys: `fin_settlement_provisions`, `fin_lendings_to_banks`, `fin_loans_and_advances_current`, `fin_loans_and_advances`, `fin_deposits_from_banks_and_customers`, `fin_placements_from_banks`, `fin_financial_assets_sold_for_repurchase`, `fin_interest_income`, `fin_fee_and_commission_income`, `fin_interest_expense`, `fin_fee_and_commission_expense`, `exchange_gain`, `fin_net_increase_customer_deposits`, `fin_cash_received_interest_and_fees`, `fin_net_increase_customer_loans`, `fin_cash_paid_interest_and_fees`.

## 3. Seven Reconciliation Modules (G1–G7)
- **G1-A (Intra-statement)**:
  - `G1-BS-01..06`: Asset/liability/equity equations, `BS-05` 5-group line-item rollups (+ `10^k` locator), `BS-06` fixed assets net (`cas_2019` adds `fixed_assets_liquidation`).
  - `G1-IS-00..06` + `G1-IS-04b`: Decoupled `imp_expense` (`cas_2019` outside `total_operating_cost`, `cas_legacy` inside), full IS `subtotals_map` 6 groups, 3-way impairment sign-inversion diagnosis, continuing/discontinued NP, OCI & TCI (`cas_small` → `not_applicable`).
  - `G1-CFS-00..03`: 6-group cash rollups (`cas_small` direct-sum fallback in `G1-CFS-01` when subtotals absent, accumulating dual financing outflow lines), net increase & cash rollforward.
  - `G1-EQ-00..02`: `prior_year_end + beginning_adjustments == opening`, `opening + movements == ending` (+ `movement_details`), horizontal totals with signed `-v` for `less_treasury_stock` and `internal_transfers.total_equity == 0`.
  - `G1-MEMO-01`: CFS & `cas_2019` BS memo physical upper bounds (`fail`), IS interest sign & `10^k` unit-misplacement (`warn`).
- **G1-B (Inter-statement, `G1-XST-01..08`)**:
  - `G1-XST-01`: BS cash + `non_bs_cash_equivalents` vs CFS cash (`ending` and `opening` run bounds/implied ratio; note check ② runs **only** for `side == "ending"`).
  - `G1-XST-02/04/05`: RE / OCI / Minority bridges (`fail` with `matrix`, `warn` with summary-only or missing EQ).
  - `G1-XST-03`: EQ↔BS & EQ↔IS iron triangle (`fail` when `matrix` present).
  - `G1-XST-06`: CFS indirect supplement (`ending_cash_only`/`ending_equivalents_only` + level consistency, `fail`).
  - `G1-XST-07/08`: Revenue-cash-AR triangle and debt/CAPEX (excluding `depreciation_rou`)/implied-rate soft checks (`warn`).
- **G2 (Cross-period & column-swap)**: `G2-RF-01/02` prior-year annual anchor + 4-condition restatement gate; `G2-RF-00` H1/H2/H3 column-swap diagnostics; `G2-IS-00` de-collinearized IS swap check (requires non-zero `revenue` or `operating_cost` match + `>= 3` lines for `fail`; zero-rev duplicate → `warn`).
- **G3 (Notes)**: `G3-NOTE-01` sum/net-after-allowance (negative deduction → `fail`), `G3-TOP5-01` (`main_net_fallback` → `warn`).
- **G4 (Consolidated vs parent)**: `G4-BND-00` standalone `minority_interest != 0` → `fail`; `G4-BND-01` `paid_in_capital` mismatch → `fail`, `cons_cash < parent_cash` → `warn` (`fail` only when `group_finance_company=false && cash_pooling=false`); `G4-BND-02` `scope_divergence_observed` & `MS-HOLD-001`.
- **G5 (`creditbundle.v1`)**: `bundle_version` check (exit `1`), USCC mismatch → `skipped_subject_mismatch`, dual-channel independent date gating (`credit_report` standalone, `bank_ledger` consolidated), product split (`CH-01..04`), `CH-05` upstream self-consistency (`upstream_fail`, non-waivable).
- **G6 (Bank flows)**: Same-date `bank_flow_summary`, `bank_deposit` note priority, `partial` → `coverage_limited_diff`, `complete_confirmed` → materiality threshold.
- **G7 (Ratios & signals)**: 17 deterministic ratios + 8 `MS-*` signals tagged `generated_by: "reconcile_statements"`.

## 4. `checks[]` → `challenge_results[]` Projection
| G5 Check Status | Projected `status` | Required Fields |
| :--- | :---: | :--- |
| `pass` | `match` | `as_of`, `source_refs`, `generated_by` |
| `material_mismatch` | `material_mismatch` | `as_of`, `source_refs`, `verification_action`, `generated_by` |
| `scope_divergence_observed` | `material_mismatch` | `as_of`, `source_refs`, `scope_mismatch_note`, `verification_action`, `generated_by` |
| `skipped_cross_date` / `skipped_missing_data` / `skipped_subject_mismatch` | `unavailable` | `as_of`, `source_refs`, `notes`, `generated_by` |
| `G5-CH-05` (`upstream_fail`) / `G6` | Not projected | Kept in `checks[]` and `reconciliation.upstream_creditbundle_fails` |

## 5. Statuses, CSV Columns, Exit Codes & `--strict-reconcile`
- Summary status priority: `hard_fail` → `upstream_creditbundle_fail` → `pass_with_warnings` → `pass_with_coverage_gaps` → `pass`.
- CSV (`reconciliation_checks.csv`, UTF-8 BOM): `period,scope,group,check_id,check_name,formula,actual,expected,difference,tolerance,status,source,notes`.
- Exit codes:
  - `reconcile_statements.py`: `0` (no hard/upstream fails), `1` (input/schema/parse/unmapped/no-BS03/legacy-root error), `2` (`hard_fails >= 1` or `upstream_creditbundle_fails >= 1`; `--enrich-bundle` still writes back).
  - `validate_financial_evidence.py`: `0` (valid), `1` (contract or `--strict-reconcile` failed), `2` (file read / JSON parse error, preserved for backward compatibility).
- `--strict-reconcile` verifies strict integers (rejecting `bool`), `input_sha256` drift check, `periods_with_bs03` full coverage, `upstream_creditbundle_fails == 0`, and full `defect_waivers[]` coverage of `hard_fail_check_ids[]`.
