# Financial challenge contract

## Challenge sources

Use same-date `creditbundle.json` facts to challenge:

- borrowings and other interest-bearing debt;
- notes payable, bank acceptance and credit-letter balances;
- guarantees and contingent liabilities;
- restricted cash, pledged deposits and liquidity;
- financial expenses and borrowing structure;
- completeness of debt and guarantee disclosure.

Use the bank-ledger block to challenge group-level facility totals, used balances and product composition.

## Result surface

Internal statuses:

- `match`: source values reconcile; keep in detail records and suppress in prose;
- `material_mismatch`: surface in the mismatch table and the relevant paragraph;
- `unavailable`: record a missing-material reminder.

Do not turn a mismatch into a fraud or accounting-error conclusion. State the observable difference and the evidence needed to close it.

## Example

```text
财报应付票据：X；同日征信银行承兑汇票余额：Y；差额：Z。
提示：金额存在实质差异，需取得票据台账、背书清单和期末未到期票据明细，核对会计列报与征信余额的对应关系。
```
