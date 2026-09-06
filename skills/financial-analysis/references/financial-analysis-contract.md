# Financial analysis contract

## Inputs

Accept:

- consolidated BS, IS, CFS and equity statements;
- audit report and note pages;
- same-date unaudited interim statements;
- optional `creditbundle.json`;
- optional risk-signal output from the minesweeper preflight.

## Modes

```text
financial_only
financial_pending_credit
financial_credit_fused
```

`financial_only` completes the financial narrative. `financial_pending_credit` includes a missing-material reminder. `financial_credit_fused` runs the same-date challenge pass and adds only material mismatch prompts.

## Main output

Use paragraph-led Chinese prose with four core chapters:

1. 资产结构分析;
2. 资本结构及偿债分析;
3. 盈利能力分析;
4. 现金流量分析.

Add a short `财务-征信/授信差异提示` section when material mismatches exist. The detail table remains a supporting artifact.

## Period selection

- Latest complete audited year: primary trend baseline.
- Same-date interim statement: current-state and reconciliation evidence.
- Older periods: trend context.
- Cross-date credit or ledger facts: separate latest-status context.

## Traceability

Every strong causal sentence links to a statement line, audit-note section/page, or same-date creditbundle source reference. The report separates reported facts, calculations, source-backed interpretations and verification requests.
