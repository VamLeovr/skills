# Deep Mode Independent Review Checklist

When `mode=deep`, spawn **one** independent read-only review subagent after completing the draft `重点核验报告.md`, `evidence_index.csv`, and `risk_register.csv`. The reviewer checks the 6 dimensions below against raw source files and deterministic engine outputs, returns structured defects, and the main agent revises and re-runs `report_lint.py` until `exit 0`.

## 1. Physical Constraint Direction & Recalculation
- Verify `grid_access_c1.py` covered **both** full-charge (`满充`) and full-discharge (`满放`) scenarios; confirm no early return skipped a discharge overload (e.g. `discharge_exceeded`).
- Verify flow reversal (`baseline * target < 0`) uses `"潮流反向：由 X MW 反向至 -Y MW（绝对负载变化...）"`, never `"升至 -Y MW"`.
- Verify `spot_price_backtest.py` preserves SOC continuity across days (unless `daily_reset` was explicitly requested for reconciliation), enforces `0 <= E_t <= E_max`, and has zero simultaneous charge/discharge slots (`milp_days_count` verified on negative-price days).
- Verify static engineering scenarios or `rt_upper_bound` (`non_causal_upper_bound=true`) are never presented as bankable annual revenue baselines.

## 2. Multi-Version CapEx Bridge & Workbook Audit Candidates
- Confirm all investment versions (备案 / 核准 / 可研 / 接入报告 / 测算工作簿) appear in one side-by-side CapEx bridge table with unit-cost (`元/W` or `元/kWh`) reconciliation.
- Check every `workbook_audit.json` candidate (`unit_label_candidate`, `efficiency_chain_candidate`, `horizon_length_candidate`, `hardcoded_override_candidate`, `cached_values_missing`) against actual cell formulas: verify MW vs MWh denominator mismatches, efficiency double-counting (e.g. `0.93 * 0.86`), and projection horizon vs battery replacement capex.

## 3. Financial, Credit & Bank-Statement Cross-Table Boundaries
- Confirm consolidated (`合并报表`), standalone (`单体报表`), and corporate credit (`法人征信`) debt balances are decomposed by entity scope; if consolidation elimination sheets or subsidiary debt lists are absent, verify differences are labeled `不同报表范围下的已观察差异` without unsubstantiated attribution.
- Confirm provided bank-statement ending balances vs book cash (`账面货币资金`) use `coverage-limited` reconciliation (listing exact bank accounts and cut-off dates covered), without subjective inference of cash anomalies.
- Confirm guarantors (secondary repayment source) were **not** routed to `dd-research`, and all guarantor checklist items + credit/contingent liability splits are complete.

## 4. Contract Dates & Legal Boundaries
- Cross-check land-grant / resource-fee contract payment deadlines, installment interest clauses, and late-payment liquidated-damage clauses against actual non-tax receipts (`非税收入票据` issue date vs treasury deposit date `入库日`).
- Distinguish tax-clearance certificates (`完税证明`) from land-grant treasury deposit dates; verify real-estate title certificates (`不动产权证`) are used only as current ownership evidence and never to waive historical late-payment risk.
- For operator floor agreements, verify contract privity (`合同相对性`), lessor direct-claim path, and deduction carve-outs (curtailment, shared-facility outage, policy change).

## 5. Evidence Provenance & Policy Freshness
- Confirm zero `prior_derived` files (e.g. `PROJECT_HANDOFF*.md`, prior `_takeaway/` files) appear in `evidence_index.csv` or report `[F-xxx]`/`[E-xxx]` citations.
- Confirm zero secondary WeChat/promotional articles (`公众号`/`推介稿`) replace official market rules or project-level price backtests; any retained secondary reference is explicitly tagged `弱证据`.
- Confirm every cited official policy carries full title, doc number, issuer, URL, and `retrieved_at` (or `policy_unverified` when offline/skipped).

## 6. Numeric Fidelity & Linter Gate
- Confirm all executed engine `.table.md` files are embedded verbatim inside `<!-- engine:<name> -->...<!-- /engine -->`.
- Confirm prose figures match engine `anchors[]` (`prose: true`) and `evidence_index.csv` / `risk_register.csv` formatting is clean (`;` separator).
- Confirm `python3 scripts/report_lint.py --report <run_dir>/重点核验报告.md --run <run_dir>` exits `0` with zero hard blocks.
