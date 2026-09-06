# Credit reconciliation rules

## Time gate

Same reporting date is the only hard gate for mutual corroboration. Preserve every source's own report date. A same-date unaudited interim statement is eligible and carries `audit_status: unaudited`.

Different dates produce separate source views and a coverage note. They do not produce a cross-source mismatch conclusion.

## Matching behavior

Normalize currency, units, date formats, bank names and source precision before comparison. A match is silent in narrative output and remains available in the detailed核对表.

Treat rounding tails and display-precision differences as pass-level noise. Surface a mismatch when it changes the risk picture, including:

- one source shows a material balance and the comparable source shows no balance;
- a credit, guarantee or facility category is omitted from a comparable statement or ledger;
- the difference materially changes debt, guarantee, liquidity or facility-utilization interpretation;
- the same source record is missing from a total or appears twice;
- a source total cannot be reconciled to its own detail at a material level.

Every surfaced mismatch includes both values, the difference, source references and a verification action.

## Scope handling

The analysis subject's consolidated scope is the financial-analysis anchor. Credit and bank-ledger scope are retained in metadata and displayed with the result. Scope information explains a mismatch; it does not create an additional hard gate beyond the same reporting date.

## Narrative rule

The narrative mentions only material mismatches linked to a financial judgment. The complete mismatch table remains the audit trail. Matching values stay out of narrative prose.
