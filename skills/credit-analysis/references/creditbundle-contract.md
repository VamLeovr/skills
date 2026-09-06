# creditbundle v1 contract

`creditbundle.json` is the machine interface between `credit-analysis` and `financial-analysis`. It stores normalized facts plus source provenance. It does not embed the full PDF text or the full workbook.

## Root shape

```yaml
bundle_version: creditbundle.v1
subject:
  legal_name: string
  uscc: string|null
  scope: single_entity|group|unknown
as_of:
  credit_report: ISO date or datetime|null
  bank_ledger: ISO date or datetime|null
unit_policy:
  source_unit: string
  canonical_unit: string
  amount_precision: string
direct_unsettled: []
credit_facilities: []
other_borrower_responsibility: []
guarantee_transaction_responsibility: []
bank_ledger:
  bank_summary: []
  raw_rows: []
summary: {}
material_mismatches: []
coverage_gaps: []
source_manifest: []
```

## Fact record

Each material fact includes:

```yaml
record_id: CR-DIRECT-0001
raw_fields: {}
normalized_fields: {}
value_status: reported|derived|blank|not_disclosed
source_ref:
  file: string
  page: integer|null
  sheet: string|null
  cells: string|null
  row_id: string|null
  note: string|null
as_of: ISO date or datetime|null
audit_status: audited|unaudited|reported|unknown
confidence: high|medium|low
```

Sensitive account and agreement identifiers are omitted from deliverables. `record_id` is the stable internal identifier.

## Bank summary record

```yaml
bank_name: string
bank_name_raw: [string]
credit_quota:
  value: decimal string|null
  status: reported|blank|not_disclosed
used_amount:
  value: decimal string|null
  status: reported|derived|blank|not_disclosed
available_amount:
  value: decimal string|null
  status: derived|blank|not_applicable
utilization:
  value: decimal string|null
  status: derived|blank|not_applicable
product_balances: {}
product_quotas: {}
subject_raw: [string]
as_of: ISO date or datetime|null
source_refs: []
```

`credit_quota` is populated only from an explicit source field labelled `综合授信额度` or an equivalent explicit total-quota label. Product quota and balance fields never backfill it.

`used_amount` uses an explicit source total balance when present. Component balances are summed only when the source lacks an explicit total balance. The source label and derivation status remain visible.

## Responsibility records

Keep these fields distinct:

- `responsibility_amount`: the reported obligation amount;
- `borrowing_amount_or_credit_limit`: the underlying borrowing amount or facility amount;
- `guarantee_amount`: guarantee amount for guarantee transactions;
- `balance`: current outstanding balance;
- `account_count`: number of accounts in a grouped disclosure;
- `overdue_total`, `overdue_principal`;
- `classification`.

Do not collapse responsibility amount, guarantee amount and balance into one number.

## Material mismatch record

```yaml
mismatch_id: MM-0001
metric: bank_guarantee_balance
financial_value: decimal string|null
credit_value: decimal string|null
ledger_value: decimal string|null
difference: decimal string|null
as_of: ISO date
status: material_mismatch
why_material: string
source_refs: []
verification_action: string
```

Matching facts do not need a mismatch record. Missing same-date source data belongs in `coverage_gaps`.
