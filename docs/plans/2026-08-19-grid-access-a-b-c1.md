# Grid Access A/B/C1 Implementation Plan

**Goal:** Implement the approved A/B/C1 grid-access design for `lease-project-scan`, including a complete A reasoning chain, a report-derived C1 quantitative data panel, and a clear B scenario-card summary in the grid-storage Takeaway.

**Design:** [2026-08-19-grid-access-a-b-c1-design.md](./2026-08-19-grid-access-a-b-c1-design.md)

**Primary skill:** `/Users/vamlevord/Developer/codex-skills/skills/lease-project-scan/`

**Source boundary:** Project source files remain read-only. C1 consumes structured evidence from access-system materials and reports its coverage explicitly.

**Review basis:** This plan incorporates the 2026-08-19 correction review of the prior `grill-me` interaction and the verified column order and values in Bishan access-system report tables 6.6-2 and 6.6-3.

## Implementation Constraints

- Preserve all existing dirty-worktree changes and limit edits to the approved lease-project-scan files plus the two plan documents.
- Keep administrative access research in the existing contract.
- Assign independent network solving to C2 and annual revenue simulation to downstream time-series and financial modules.
- Preserve the existing runtime artifact schema/version and source-hash compatibility rules.
- Use source-page and evidence IDs for every C1 raw value.
- Preserve source table headers and column order before mapping values to actions.
- Use raw flow and limit values for physical status; preserve reported rounded utilization separately.
- Preserve constraint layer, calculation method, limit basis, and source-native sign semantics.
- Run table-to-narrative and cross-section consistency checks before report-level conclusions.
- Scope every extreme, dispatch, revenue, and repayment statement to the evidence that supports it.
- Keep CSV rows unmerged and repeat scenario fields for machine processing; use grouped blocks only in the Markdown Takeaway presentation.

## Task 1: Extend the Skill Contract With A/B/C1 Responsibilities

**Files:**

- Modify: `skills/lease-project-scan/SKILL.md`
- Modify: `skills/lease-project-scan/references/analyzers.md`
- Modify: `skills/lease-project-scan/references/grid-storage-prompts.md`

### Steps

1. Add the approved execution flow:

   ```text
   A预分析 *提取事实并建立片区、节点、设备、断面和场景关系*
   -> C1定量面板 *检查门槛并计算余量、端点差和基准差*
   -> A终分析 *解释物理边界、运行含义、证据缺口和模型接口*
   -> B Takeaway *压缩为覆盖范围清晰的场景卡片*
   ```

2. Define A's six labelled conclusion layers:

   - 报告事实;
   - C1计算;
   - 工程推导;
   - 运行含义;
   - 收益接口;
   - 项目偿债影响（可选）.

3. Define the C1 medium-threshold support gate, comparison-set eligibility, materiality gate, and separate `support_status`/`coverage_status`/`reconciliation_status` semantics.

4. Define the two-layer C1 result status:

   - physical limit status: `通过，有余量`, `触及边界`, `超限`;
   - report restricted-power status: `0MW` or `>0MW`.

5. Define endpoint ordering using absolute thermal loading for the same scenario, monitored object, and equal storage-power magnitude. Define individual action effects through baseline comparisons.

6. Define supply area, access node, monitored equipment, and transmission section as distinct objects. Add evidence-backed section-role and storage-action-fit tags.

7. Define separate comparison sets for station-transformer balance analysis and near-area power-flow analysis. Add `source_conflict` handling for table/narrative or cross-section inconsistencies.

8. Define B as a presentation compression over A and C1, with up to three coverage-aware, decision-ranked scenario cards and full Section 5 coverage. Ranking priority is explicit restriction/exceedance/boundary, material source conflict, smallest headroom/highest utilization, then evidenced operating or revenue effect.

9. Define C1 output behavior:

   - `supported + complete`: allow extremes across the declared inventory;
   - `supported + partial`: publish scoped rows and say `highest observed within covered rows`;
   - `unsupported`: preserve A's facts and material requests; the customer-facing report shows the support reason in place of a C1 calculation panel.

### Checks

```bash
rg -n "A预分析|C1|C1计算|工程推导|运行含义|收益接口|项目偿债影响|coverage_status|触及边界" \
  skills/lease-project-scan/SKILL.md \
  skills/lease-project-scan/references/analyzers.md \
  skills/lease-project-scan/references/grid-storage-prompts.md
```

## Task 2: Add C1 Artifacts and Schemas

**Files:**

- Modify: `skills/lease-project-scan/SKILL.md`
- Modify: `skills/lease-project-scan/references/grid-storage-contract.md`
- Modify: `skills/lease-project-scan/references/schemas.md`

### Steps

1. Add C1 artifacts under `modules/grid_access/`:

   ```text
   c1_support_assessment.json
   c1_scenario_matrix.csv
   c1_summary.md
   ```

2. Define `c1_support_assessment.json` fields:

   ```text
   schema_version
   source_hash
   support_status
   coverage_status
   reconciliation_status
   threshold
   gate_results
   comparison_set
   scenario_inventory
   coverage
   blockers
   excluded_rows
   source_conflicts
   evidence_ids
   ```

3. Define `c1_scenario_matrix.csv` fields:

   ```text
   scenario_id,year,season,operation_mode,outage_equipment,
   monitored_object,monitored_object_type,constraint_layer,analysis_method,limit_basis,
   action,storage_power_mw,monitored_value_type,monitored_value_mw,limit_mw,
   source_resolution_mw,boundary_tolerance_mw,reported_utilization_pct,
   calculated_utilization_pct,utilization_rounding_consistent,headroom_mw,
   reported_constraint_value_mw,constraint_value_semantics,
   normalized_restricted_power_mw,physical_status,flow_direction,comparison_basis,
   endpoint_loading_difference_mw,storage_action_swing_mw,endpoint_order,
   charge_vs_baseline_mw,discharge_vs_baseline_mw,action_effect,
   evidence_id,pdf_page,printed_page,source_locator,source_conflict
   ```

   Controlled statuses:

   ```text
   support_status: supported | unsupported
   coverage_status: complete | partial | not_assessed
   reconciliation_status: clear | conflicted | not_assessed
   ```

4. Define raw-versus-derived field semantics and formulas:

   ```text
   calculated_utilization_pct = abs(monitored_value_mw) / limit_mw * 100
   headroom_mw = limit_mw - abs(monitored_value_mw)
   source_resolution_mw = max(value_resolution_mw, limit_resolution_mw)
   boundary_tolerance_mw = source_resolution_mw / 2
   endpoint_loading_difference_mw =
     abs(monitored_value_charge_mw) - abs(monitored_value_discharge_mw)
   storage_action_swing_mw = charge_power_mw + discharge_power_mw
   charge_vs_baseline_mw =
     abs(monitored_value_charge_mw) - abs(monitored_value_baseline_mw)
   discharge_vs_baseline_mw =
     abs(monitored_value_discharge_mw) - abs(monitored_value_baseline_mw)
   normalized_restricted_power_mw = max(0, -constraint_margin_mw)
     when constraint_value_semantics = negative_means_restricted
   ```

5. Define field semantics:

   - `storage_power_mw` is a positive magnitude; `action` carries direction;
   - `monitored_value_type` distinguishes `active_power_flow` from `station_load`;
   - `monitored_object_type` distinguishes station, transformer, line, and section objects;
   - source numeric strings are parsed with `Decimal` and retain displayed resolution;
   - `limit_mw` must be positive;
   - reported and recalculated utilization remain separate;
   - `utilization_rounding_consistent` checks whether the reported percentage agrees with recalculation at the reported display precision;
   - endpoint difference applies to equal-magnitude paired actions and describes the full action swing;
   - baseline delta and charge/discharge endpoint delta use distinct `comparison_basis` values;
   - explicit restricted-power values and signed constraint margins use distinct source semantics;
   - normalization occurs only after the source convention is captured;
   - source locators preserve table/figure, PDF page, and printed page.

6. Add compatibility defaults for old runs that lack C1 artifacts. Old runs remain readable with `c1_status=not_run`; the customer-facing report shows A output and the C1 run status.

7. Add report-permission behavior: incomplete critical access pages keep C1 scoped or unavailable according to the existing permission evaluator.

### Checks

```bash
python -m pytest skills/lease-project-scan/tests/test_contract_docs.py -q
```

## Task 3: Implement C1 Deterministic Calculation

**Files:**

- Add: `skills/lease-project-scan/scripts/grid_access_c1.py`

### Steps

1. Define A's normalized input under `grid_access_facts.json`: `scenario_inventory`, `scenario_rows`, source-native headers, calculation method, constraint layer, limit basis, narrative claims, and evidence locators. A remains responsible for source extraction and page-level evidence alignment.

2. Implement `grid_access_c1.py --run <run_dir>` as a deterministic post-processor. It reads normalized A input and writes C1 artifacts under `modules/grid_access/`. PDF extraction remains in A; customer-report rendering remains in fusion.

3. Build a report-wide constraint inventory before selecting C1 rows. Inventory station/transformer balance tables, near-area power-flow tables, normal-operation figures, N-1/N-2 results, and narrative conclusions. Record excluded items and reasons.

4. Build C1 comparison sets only from rows with complete scenario, action, monitored value, value type, limit, compatible unit, method, layer, and evidence fields. Keep distinct constraint layers and analysis methods in separate sets. Pair charge/discharge rows only when their storage-power magnitudes match; pair an action with baseline under a separate comparison basis.

5. Evaluate all seven medium-threshold gates and calculate `support_status`, `coverage_status`, and `reconciliation_status` separately.

6. Write `c1_support_assessment.json` with gate evidence, declared scope, scenario inventory, coverage, exclusions, blockers, and source conflicts.

7. Parse numeric source strings with `Decimal`. Calculate reported/recalculated utilization, headroom, boundary tolerance from source resolution, physical-limit status, and action-specific restricted-power status for each row. Raw monitored values and limits control physical status. Preserve explicit restricted-power fields and signed constraint margins under separate semantics before normalization.

8. Compare the absolute monitored values of eligible pairs. Record endpoint loading difference, total storage-action swing, comparison basis, and endpoint order. Compute charge/discharge action effects only from explicit same-scenario baselines.

9. Select the highest-utilization monitored object for each scenario. Rank Takeaway candidates across constraint layers by explicit restriction/exceedance/boundary, material source conflict, smallest headroom/highest utilization, and evidenced operating/revenue impact. Use `most adverse` only when the declared candidate inventory is complete; otherwise use `highest observed within covered rows`.

10. Compare table values with their adjacent narrative and compare report-level claims across material constraint layers. Write unresolved discrepancies to `source_conflict` and generate a clarification request.

11. Write `c1_scenario_matrix.csv` and `c1_summary.md` with PDF page, printed page, and table/figure source locators.

12. Generate scoped C1 output for `supported + partial`. Write the support assessment for `unsupported`; report fusion renders the support reason and A output.

### Unit cases

- one complete charge/discharge pair can pass the medium gate with `coverage_status=partial`;
- baseline plus one action point passes the comparison-point rule and yields that action's baseline delta;
- one action point alone fails the gate;
- mismatched charge/discharge power magnitudes fail pair eligibility;
- incompatible flow and limit units fail row eligibility;
- zero or negative limit fails row eligibility;
- missing limit excludes the row and can fail comparison-set support;
- headroom within half the source resolution produces `触及边界`;
- headroom below negative boundary tolerance produces `超限`;
- `1329/1330` produces `通过，有1MW余量` even when reported utilization is rounded to `100%`;
- reported utilization and recalculated utilization both survive the output;
- reported `100%` for `1329/1330` passes the rounding-consistency check at whole-percent display precision;
- a reported percentage outside its display rounding interval creates `source_conflict`;
- restricted power greater than zero is recorded separately;
- restricted power `0MW` stays scoped to the tested action and scenario;
- a signed constraint margin of `-13MW` normalizes to `13MW` restricted power under `negative_means_restricted`;
- explicit `0MW` restricted power and signed constraint margins stay in separate source-semantic fields;
- a station-transformer balance row and a near-area power-flow row stay in separate analysis-method groups;
- table 4.4-6's 2027 `-13MW` result versus its following narrative creates `source_conflict`;
- absolute charge value greater than absolute discharge value yields `charge_endpoint_higher` for an equal-magnitude pair;
- individual `charge_increases` or `discharge_reduces` labels require same-scenario baseline deltas;
- `1199MW` and `1329MW` form a `130MW` endpoint difference across a `200MW` storage-action swing;
- signed flow uses absolute magnitude for thermal loading;
- a partially inventoried class emits `highest observed within covered rows`;
- old runs lacking C1 artifacts remain compatible.

## Task 4: Refine the Grid-Storage Report Contract

**Files:**

- Modify: `skills/lease-project-scan/references/grid-storage-contract.md`
- Modify: `skills/lease-project-scan/scripts/report_fusion.py`

### Steps

1. Rewrite Section 0 Takeaway guidance to use grouped scenario cards.

2. Add the visible distinction between:

   - project storage power;
   - monitored value type (`active_power_flow` or `station_load`);
   - monitored value;
   - limit and limit basis;
   - utilization;
   - headroom.

3. Rewrite Section 5 to show:

   - A's physical and reasoning chain;
   - supply area, access node, monitored equipment, and section as distinct layers;
   - C1 support, coverage, reconciliation status, and exact scope;
   - full unmerged C1 matrix;
   - formulas and source links;
   - section role and storage-action fit, with evidence or `方向待核`;
   - constraint layer, analysis method, limit basis, and source field convention;
   - table/narrative and cross-section consistency findings;
   - engineering operating implications, dispatch evidence, and revenue interfaces as separate layers;
   - concrete missing-data requests.

4. Keep the Takeaway concise: up to three decision-ranked scenario cards, one overall conclusion, and the highest-value verification items. Preserve normal/N-1/N-2 as scenario labels rather than selection quotas.

5. Keep normal/N-1/N-2 context visible and distinguish:

   - `通过，有余量`;
   - near-limit observation with raw headroom;
   - `触及边界` based on raw equality;
   - `超限`;
   - report field `受限功率 >0MW`.

6. Preserve the source's reported utilization and show the recalculated utilization when rounding changes interpretation.

7. Label static N-1/N-2 results as engineering scenarios. Quantitative revenue and repayment conclusions require duration, frequency, dispatch, settlement, price, and financial-model evidence.

8. Surface unresolved `source_conflict` items in the Takeaway verification list whenever they can change the project operating envelope.

9. Add optional C1 artifact loading to `report_fusion.py`. Fusion renders the C1 panel only for `support_status=supported`, preserves A output for every C1 status, and carries `coverage_status`, `reconciliation_status`, and `source_conflict` into Section 0 and Section 5.

10. Keep calculation ownership in `grid_access_c1.py`; fusion reads and formats completed artifacts.

### Checks

```bash
rg -n "项目动作|设备实际潮流|允许容量|设备余量|coverage_status|场景卡片|近边界|触及边界|受限功率" \
  skills/lease-project-scan/references/grid-storage-contract.md
```

## Task 5: Add Contract and Runtime Regression Tests

**Files:**

- Modify: `skills/lease-project-scan/tests/test_contract_docs.py`
- Add: `skills/lease-project-scan/tests/test_grid_access_c1_runtime.py`
- Modify: `skills/lease-project-scan/tests/test_report_fusion_runtime.py`
- Modify: `skills/lease-project-scan/tests/test_runtime_integrity.py`

### Required assertions

1. The skill contract contains A/B/C1 roles and the two-pass execution order.
2. The seven medium-threshold gates, materiality rule, and separate support/coverage/reconciliation statuses are present.
3. The C1 artifacts and their schemas are documented.
4. Takeaway and Section 5 have distinct output contracts.
5. The approved sample fixture renders `381MW/69%` together with limit and headroom context.
6. The C1 table keeps `storage_power_mw` separate from `monitored_value_mw` and preserves `monitored_value_type`.
7. Decimal source values, positive limit, compatible unit, and source-resolution tolerance control physical status; `1329/1330` is `通过，有1MW余量` and rounded `100%` remains a separate source display.
8. A boundary result within source-resolution tolerance is distinct from both small positive headroom and a restricted-power result.
9. Equal-power pairing, baseline pairing, endpoint ordering, and action-effect semantics are enforced.
10. `supported + partial` produces scoped output; `unsupported` produces a reason and preserves A output.
11. Evidence IDs, table/figure locators, PDF pages, and printed pages survive fusion.
12. Project-wide `most adverse` language requires a complete declared scenario inventory.
13. Constraint layers and analysis methods remain distinct through fusion.
14. A table/narrative inconsistency blocks a reconciled report-level conclusion and produces a clarification request.
15. Takeaway ranks explicit restriction and material conflict ahead of a lower-utilization scenario selected only for contingency-class symmetry.

## Task 6: Run the Bishan Station Case Test

**Inputs:**

- `/Users/vamlevord/Downloads/【斯拓恩（广州）新能源有限公司】/6、斯拓恩碧山站新型储能电站项目接入系统报告.pdf`
- `/Users/vamlevord/Downloads/【斯拓恩（广州）新能源有限公司】/5、斯拓恩碧山站新型储能电站项目可行性研究报告.pdf`

**Output:** use a timestamped temporary case-test directory first; keep source files read-only.

### Required checks

1. Access report C1 has `support_status=supported`, `coverage_status=partial`, and `reconciliation_status=conflicted` at the medium threshold for eligible rows in table 4.4-6 and tables 6.6-2/6.6-3. Normal-operation figures and section 4.4.10 curves remain outside C1 coverage until separately structured.
2. The normalized A input records the source column order `满功率放电` followed by `满功率充电` before mapping values.
3. The panel reproduces:

   - 2027 summer peak, station-transformer N-1 balance: baseline/discharge/charge loads `431/331/531MW`, limit `518MW`, charge margin `-13MW`, normalized restriction `13MW`;
   - 2030 summer peak, station-transformer N-1 balance: baseline/discharge/charge loads `485/385/585MW`, limit `518MW`, charge margin `-67MW`, normalized restriction `67MW`;
   - 2028 summer N-1: charge `1329/1330`, discharge `1199/1330`;
   - 2027 summer N-2: charge `381/550`, discharge `275/550`;
   - 2030 winter N-1: charge `399/550`, discharge `294/550`.

4. The case records table 4.4-6 at PDF pages 76-77 / printed pages 65-66 and tables 6.6-2/6.6-3 at PDF pages 93-94 / printed pages 82-83.
5. The table 4.4-6 2027 `-13MW` value versus the adjacent narrative's “仅在2030年受限67MW” produces an open `source_conflict` and clarification request.
6. The `0MW` fields in tables 6.6-2/6.6-3 remain scoped to their respective near-area contingency rows; table 4.4-6's station-transformer result remains a parallel constraint layer.
7. The Takeaway cards clearly state constraint layer, analysis method, project action, equipment/section flow or load, allowed limit, utilization, and headroom.
8. The `1329/1330` row reports `1MW` headroom and preserves both the reported `100%` and recalculated `99.925%` utilization.
9. Table 4.4-6 uses its baseline rows to attribute `+100MW` to charge and `-100MW` to discharge for the 2027 and 2030 summer-peak station-load comparisons.
10. The `1199MW` and `1329MW` comparison reports a `130MW` endpoint difference across a `200MW` storage-action swing. It stays an endpoint-order result until a corresponding baseline is structured.
11. A explains the physical chain, section role, action fit, and conclusion layer for each material statement.
12. The report records absent duration, frequency, dispatch, settlement, price, annual revenue, and repayment inputs as explicit evidence gaps.
13. The Takeaway prioritizes the table 4.4-6 restriction/source-conflict card and the `1329/1330` near-boundary card ahead of the `381/550` N-2 row.

## Task 7: Validate, Refresh Runtime Link, and Prepare Review

### Steps

1. Run the skill validator against the repo-managed skill.
2. Run focused contract and C1 tests.
3. Run the existing lease-project-scan regression suite relevant to grid-storage and report fusion.
4. Refresh `/Users/vamlevord/.codex/skills/lease-project-scan` to the repo-managed skill if the link is stale.
5. Inspect the final diff, separating task changes from pre-existing user changes.
6. Prepare a review note for sol xhigh containing:

   - design document path;
   - implementation plan path;
   - files changed;
   - test commands and results;
   - Bishan case-test evidence and any residual gaps.

## Acceptance Criteria

- The design document and this implementation plan are present and internally consistent.
- A, B, and C1 have distinct contracts and the approved execution order.
- C1 emits a deterministic, evidence-linked data panel only when the medium eligibility and materiality gates are met.
- C1 publishes support, coverage, and reconciliation as separate statuses and scopes all extreme claims accordingly.
- C1 separates physical status from report restricted-power status.
- C1 preserves source-native restriction semantics and normalizes negative margins only under an explicit convention.
- Constraint layers and calculation methods remain distinct in data, narrative, and Takeaway output.
- Material table/narrative inconsistencies surface as `source_conflict` with a clarification request.
- Raw values control physical status; rounded utilization remains separately visible.
- Charge/discharge endpoint differences state the storage-action swing; individual action effects come from same-scenario baselines.
- Takeaway cards expose project action, monitored value, limit, utilization, and headroom in separate fields.
- Section 5 retains full calculation detail and evidence traceability.
- The Bishan case test reproduces the approved numerical values and preserves the source charge/discharge column order.
- Static engineering scenarios reach revenue and repayment outputs only through evidenced duration, frequency, dispatch, settlement, price, and financial-model inputs.
- Existing grid-storage, OCR, report-fusion, and PV regression tests remain green or any unrelated failures are explicitly isolated.
