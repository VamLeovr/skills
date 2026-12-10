# Stage 3A External Read-Only Smoke Acceptance Template

This template records anonymized verification checklists for external read-only smoke runs.
Never hardcode real entity names, USCCs, or local absolute paths in this file or in repository fixtures.

## Environment Setup
```bash
export LOCAL_SMOKE_ROOT="<path-to-read-only-project-archive>"
mkdir -p /tmp/fa_stage3a_smoke
```

## Prototype A: Multi-Period Manufacturing Group + Column Swap + Same-Date Ledger + Cross-Date Credit
- [ ] Positive run: multi-year audited + interim statements, negative finance/tax items, OCI and declared restatement pass (`exit 0`).
- [ ] Same-date group bank ledger matches by product split (`G5-CH-01`/`G5-CH-02`); cross-date PBOC credit report triggers `skipped_cross_date` with exact `delta_days`.
- [ ] Negative test A (column swap): swapped columns with intra-statement balance trigger `G2-RF-00` (`H1_curr_swapped`) and `G2-IS-00` (`suspected_period_column_swap`, `exit 2`).
- [ ] Negative test B (10x misentry): 10x inflated prepayments/contract liabilities trigger `G1-BS-05` `fail` (`exit 2`) and pinpoint the exact accounts in `suspected_10x_accounts`.

## Prototype B: No-Notes Single-Line-Item SPV
- [ ] Missing notes gracefully degrade (`G3-NOTE-00` `skipped_missing_data` in `coverage_gaps`).
- [ ] Single-line-item `G1-BS-05` executes and catches 10x misentry (`exit 2`).
- [ ] `MS-OR-001` flags high `other_payables / total_assets` concentration (`material_attention`).

## Prototype C: Asset-Light Holding Platform + `cas_small` Standalone + Partial Bank Flow
- [ ] `cas_small` standalone passes including会小企 03 表 direct-sum `G1-CFS-01` (dual financing outflow accumulated).
- [ ] Zero-revenue standalone produces zero division-by-zero crashes and triggers `MS-HOLD-001`.
- [ ] Consolidated vs parent IBD gap outputs `scope_divergence_observed`.
- [ ] Partial bank flow outputs `coverage_limited_diff`.

## Mandatory Cleanup
```bash
rm -rf /tmp/fa_stage3a_smoke
```
