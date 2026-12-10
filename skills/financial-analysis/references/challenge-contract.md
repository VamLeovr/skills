# Financial challenge contract

## Challenge sources & dual-channel date gate

Evaluate two independent channels from `creditbundle.json` using exact 10-char ISO date matching (`YYYY-MM-DD`):

- **Channel A (`credit_report`, PBOC enterprise credit)**: fixed to `parent_standalone` scope; prefers same-date standalone period and falls back to same-date consolidated period with `scope_mismatch_note`.
- **Channel B (`bank_ledger`, group bank-credit ledger)**: defaults to `consolidated` scope (row-level `scope` overrides; `subject.scope == "unknown"` disables cross-scope directional escalation).
- **Cross-date Fail-Closed**: any channel whose reporting date differs from the financial statement `as_of` (or has mixed/missing dates) is blocked as `skipped_cross_date` and projected to `unavailable`.

Use same-date comparable facts with product-level matching to challenge:

- loans and bonds (`CH-01`, excluding letters of credit, letters of guarantee and entrusted loans);
- bank acceptance bills (`CH-02`, split out from `notes_payable` when note breakdowns exist);
- guarantees and contingent liabilities (`CH-03`, strictly separating `other_borrower_responsibility` and `guarantee_transaction_responsibility` — never sum them);
- restricted cash and pledged deposit floors (`CH-04`);
- upstream `creditbundle.v1` self-consistency (`CH-05`: derived quotas, total mismatch, duplicate `record_id`).

## Cross-scope directional rules

- Apply directional escalation **only** to `CH-01` and `CH-02` (after excluding entrusted loans):
  - `consolidated financial > standalone credit` without consolidation workpapers → `scope_divergence_observed` (projected as `material_mismatch` with `scope_mismatch_note`);
  - `standalone credit > consolidated financial` beyond materiality → `material_mismatch`.
- For `CH-03` (external guarantees), cross-scope comparisons always record `scope_divergence_observed` because parent guarantees for subsidiaries eliminate on consolidation; only same-scope discrepancies trigger `material_mismatch`.

## Result surface

Internal statuses:

- `match`: source values reconcile; keep in detail records and suppress in prose;
- `material_mismatch`: surface in the mismatch table and the relevant paragraph with `verification_action`, `as_of` and non-empty `source_refs`;
- `unavailable`: record a missing-material, cross-date or subject-mismatch reminder.

Do not turn a mismatch into a fraud or accounting-error conclusion. State the observable difference and the evidence needed to close it.

## Example

```text
财报应付票据：X；同日征信银行承兑汇票余额：Y；差额：Z。
提示：金额存在实质差异，需取得票据台账、背书清单和期末未到期票据明细，核对会计列报与征信余额的对应关系。
```
