# Minesweeper adapter for private and project companies

Use the local `minesweeper` checklist as a preflight risk scan. For non-listed companies, run the rules that can be supported by supplied statements and notes, and mark A-share-only fields as unavailable.

## Core checks

- audit opinion and report-period integrity;
- revenue, margin and profit-source changes;
- operating cash flow versus net profit;
- sales cash versus revenue;
- free cash flow versus capital expenditure;
- receivables growth, ageing and allowance;
- inventory composition, write-down and turnover;
- construction-in-progress to fixed-asset transfer;
- other receivables/payables and related-party balances;
- debt, notes, guarantees and financial-expense consistency;
- three-statement balance and cash reconciliation;
- material abnormal year-on-year movements.

## Output

Store each signal with:

```yaml
signal_id: MS-AR-001
rule: receivables_growth
verdict: pass|attention|material_attention|unavailable
data: {}
trigger: string
source_refs: []
follow_up: string
```

The preflight identifies where the analyst must drill into audit notes. It does not replace the financial analysis or create a conclusion without source evidence.
