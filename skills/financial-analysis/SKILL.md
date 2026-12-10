---
name: financial-analysis
description: Write evidence-traceable financial analysis from consolidated statements and audit notes, with same-date credit and bank-ledger challenges when comparable evidence exists.
metadata:
  short-description: 合并财报、审计附注、现金流与同日征信授信差异核验
---

# Financial Analysis

Use this skill for a Chinese financial-analysis chapter or report based on an analysis subject's consolidated financial statements, audit report notes, same-date interim statements, PBOC credit evidence and group bank-credit ledgers.

## Evidence hierarchy

Use three peer evidence streams:

1. `FinancialStatementBundle`: consolidated balance sheet, income statement, cash-flow statement, equity statement and audit notes for `[分析主体]`;
2. `CreditReportBundle`: structured PBOC credit-report facts;
3. `GroupCreditLedgerBundle`: structured bank-credit ledger facts aggregated at the analysis subject's consolidated scope.

The financial statements and audit notes drive the main narrative. Credit and bank-ledger bundles act as potential challenge sources. They support the narrative when same-date values match and create a verification prompt when material differences appear.

## Intake gate

Required for the main financial analysis:

- consolidated financial statements;
- audit report and financial-statement notes;
- period labels, units, currency and consolidation scope.

Optional for the financial-only path and required for the challenge path:

- PBOC credit report or `creditbundle.json`;
- group bank-credit ledger or the bank-credit section of `creditbundle.json`.

When credit material is missing, complete the financial analysis and list `反驳核验待接入`. When statements or audit notes are missing, produce a material-gap and request list before making strong financial conclusions.

## Preflight risk scan

Run the local `minesweeper` method before drafting. Resolve it from the runtime skill or the cold repository at `~/.skills-manager/skills/minesweeper/SKILL.md` when needed. Apply the A-share rules only where their data model fits; for private or project companies use the adapted checks in [references/minesweeper-adapter.md](references/minesweeper-adapter.md).

Record risk signals before prose drafting. Prioritize every flagged account in the note-level analysis and keep the signal, source value, threshold and note evidence traceable.

## Deterministic reconciliation gate

Before drafting prose, execute the deterministic reconciliation pipeline in [references/reconciliation-engine-contract.md](references/reconciliation-engine-contract.md):

1. Extract structured statements, notes, contingencies and optional bank flows into `financial-evidence.json` (`financial-evidence.v1`).
2. Run `python3 scripts/reconcile_statements.py --bundle <financial-evidence.json> [--creditbundle <creditbundle.json>] --out-dir <out_dir> --enrich-bundle`.
3. If exit code is `2`, distinguish financial `hard_fails` from `upstream_creditbundle_fails` before drafting: verify source statements or fix the upstream `creditbundle.json` first. Only when a financial `hard_fail` is confirmed as an original audited-report defect may you record item-by-item `reconciliation.defect_waivers[]` covering every entry in `hard_fail_check_ids[]` and disclose it prominently at the top of the report. `upstream_creditbundle_fails` cannot be waived.
4. Run `python3 scripts/validate_financial_evidence.py --strict-reconcile <financial-evidence.json>` and confirm exit code `0` before writing the four narrative chapters.

## Period and date rule

The latest complete audited year carries the main trend narrative. A same-date unaudited interim statement can participate in reconciliation and current-state analysis, with its audit status shown in the text.

Same reporting date is the sole time gate for mutual corroboration. Cross-date credit, ledger and financial data remain separate source views and do not create a reconciliation conclusion.

## Analysis scope

Analyze the union of these account sets:

- latest-period asset or liability accounts exceeding 10% of the relevant total;
- cash, restricted cash, trading financial assets and debt investments;
- accounts receivable, accounts payable, other receivables and other payables;
- short-term borrowings, long-term borrowings and long-term payables;
- revenue, operating cost, period expenses and the full net-profit bridge, including other income, asset disposal gains/losses, credit impairment, asset impairment, investment gains, fair-value gains and tax effects;
- the five largest latest-period accounts by balance;
- accounts with abnormal year-on-year movement.

Every selected account needs: amount, share, period movement, note-level business cause, cash-flow linkage, accounting implication and credit relevance.

## Three-statement and ratio analysis

Calculate and describe, where data supports it:

- current ratio, quick ratio and cash ratio;
- debt-to-assets, debt maturity structure and interest-bearing debt;
- receivables and inventory turnover;
- gross margin, operating margin, net margin and ROE where applicable;
- operating cash flow/net profit, sales cash/revenue, free cash flow and cash-flow coverage;
- financing inflow/outflow, debt repayment, financial expense and borrowing-source structure;
- other ratios appropriate to the entity's business model.

The narrative explains the causal chain behind abnormal ratios. It traces numerator and denominator changes to note-level facts such as customer settlement, inventory category, supplier or project payment, borrowing type, bill acceptance, guarantee, tax balance, construction project or investment disposition.

Cash-flow analysis must cover opening cash, net change and ending cash first, then operating, investing and financing flows with detailed line items. Reconcile cash flow with balance-sheet cash, debt movement, financial expenses, notes and same-date credit evidence.

## Challenge output

Same-date comparable data is checked at account, product, entity and total level. Matching items remain in detailed 核对记录 and stay out of the narrative. Material mismatches appear in:

1. a `财务-征信/授信差异表` with source values, difference, source references and verification action;
2. the relevant financial-analysis paragraph when the mismatch affects debt, guarantee, facility utilization, liquidity or statement completeness.

Use `match`, `material_mismatch` and `unavailable` internally. `material_mismatch` means a source discrepancy that changes the risk picture; it remains a verification issue until evidence closes it.

## Numeric and writing rules

- Preserve source currency, units and period definitions before calculating.
- Convert output amounts to 亿元 with two decimals; use 万元 for non-zero amounts that would display as `0.00亿元`.
- Cite concrete note facts for causal claims.
- Use paragraph-led prose for the final financial analysis. Tables may support the analysis; the main narrative carries the judgment.
- State positive conclusions with evidence and state material gaps as actionable verification items.

Read [references/financial-analysis-contract.md](references/financial-analysis-contract.md), [references/challenge-contract.md](references/challenge-contract.md), [references/minesweeper-adapter.md](references/minesweeper-adapter.md), and [references/reconciliation-engine-contract.md](references/reconciliation-engine-contract.md) before drafting.
