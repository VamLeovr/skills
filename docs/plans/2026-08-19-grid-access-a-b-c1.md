# Grid Access A/B/C1 Implementation Plan

**Goal:** Implement the approved A/B/C1 grid-access design for `lease-project-scan`, including a complete A reasoning chain, a report-derived C1 quantitative data panel, and a clear B scenario-card summary in the grid-storage Takeaway.

**Design:** [2026-08-19-grid-access-a-b-c1-design.md](./2026-08-19-grid-access-a-b-c1-design.md)

**Primary skill:** `/Users/vamlevord/Developer/codex-skills/skills/lease-project-scan/`

**Source boundary:** Project source files remain read-only. C1 consumes structured evidence from access-system materials and reports its coverage explicitly.

## Implementation Constraints

- Preserve all existing dirty-worktree changes and limit edits to the approved lease-project-scan files plus the two plan documents.
- Keep administrative access research in the existing contract.
- Keep C1 separate from independent network solving and annual revenue simulation.
- Preserve the existing runtime artifact schema/version and source-hash compatibility rules.
- Use source-page and evidence IDs for every C1 raw value.
- Keep CSV rows unmerged and repeat scenario fields for machine processing; use grouped blocks only in the Markdown Takeaway presentation.

## Task 1: Extend the Skill Contract With A/B/C1 Responsibilities

**Files:**

- Modify: `skills/lease-project-scan/SKILL.md`
- Modify: `skills/lease-project-scan/references/analyzers.md`
- Modify: `skills/lease-project-scan/references/grid-storage-prompts.md`

### Steps

1. Add the approved execution flow:

   ```text
   A预分析 -> C1定量面板 -> A终分析 -> B Takeaway
   ```

2. Define A's six labelled conclusion layers:

   - 报告事实;
   - C1计算;
   - 工程推导;
   - 调度含义;
   - 收益接口;
   - 债权判断.

3. Define the C1 medium-threshold support gate and the complete-comparison-set rule.

4. Define the two-layer C1 result status:

   - physical flow status: `通过，有余量`, `触及边界`, `潮流超限`;
   - report restricted-power status: `0MW` or `>0MW`.

5. Define the action-direction comparison using same-scenario, same-equipment charge/discharge values.

6. Define B as a presentation compression over A and C1, with three representative scenario cards and full Section 5 coverage.

7. Define the no-output behavior when C1 is unsupported: preserve A's facts and material requests; omit C1 summary/table from customer-facing report.

### Checks

```bash
rg -n "A预分析|C1|C1计算|工程推导|调度含义|收益接口|债权判断|完整比较集|触及边界" \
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
   status
   threshold
   gate_results
   comparison_set
   coverage
   blockers
   evidence_ids
   ```

3. Define `c1_scenario_matrix.csv` fields:

   ```text
   scenario_id,year,season,operation_mode,outage_equipment,
   monitored_equipment,action,storage_power_mw,flow_mw,capacity_mw,
   utilization_pct,headroom_mw,restricted_power_mw,physical_status,
   evidence_id,source_page
   ```

4. Define raw-versus-derived field semantics and formulas:

   ```text
   utilization_pct = abs(flow_mw) / capacity_mw * 100
   headroom_mw = capacity_mw - abs(flow_mw)
   ```

5. Add compatibility defaults for old runs that lack C1 artifacts. Old runs should remain readable with `c1_status=not_run` and no customer-facing C1 section.

6. Add report-permission behavior: incomplete critical access pages keep C1 scoped or unavailable according to the existing permission evaluator.

### Checks

```bash
python -m pytest skills/lease-project-scan/tests/test_contract_docs.py -q
```

## Task 3: Implement C1 Extraction and Calculation

**Files:**

- Create or modify the grid-access runtime helper selected by the existing report-fusion architecture.
- Modify: `skills/lease-project-scan/scripts/report_fusion.py` when fusion is the correct runtime seam.
- Add: `skills/lease-project-scan/tests/test_c1_runtime.py`

### Steps

1. Consume A's normalized access facts and constraint indicators.

2. Build the C1 comparison set only from rows with complete scenario, action, flow, and capacity fields.

3. Evaluate all seven medium-threshold gates.

4. Write `c1_support_assessment.json` with the gate evidence and coverage.

5. Calculate utilization, headroom, physical status, and restricted-power status for each row.

6. Compare same-scenario, same-equipment charge/discharge rows and record action direction as a derived field or summary note.

7. Select the worst monitored equipment for each scenario.

8. Write `c1_scenario_matrix.csv` and `c1_summary.md` with source pointers.

9. Generate no C1 customer-facing output when the comparison set fails the support gate or a missing row could hide the worst case.

### Unit cases

- complete charge/discharge pair passes the medium gate;
- baseline plus one action point passes the comparison-point rule;
- one action point alone fails the gate;
- missing capacity excludes the row and can fail project-level support;
- `flow == capacity` produces `触及边界`;
- `flow > capacity` produces `潮流超限`;
- restricted power greater than zero is recorded separately;
- charge flow greater than discharge flow yields `charging increases loading`;
- signed flow uses absolute magnitude for thermal loading;
- old runs without C1 artifacts remain compatible.

## Task 4: Refine the Grid-Storage Report Contract

**Files:**

- Modify: `skills/lease-project-scan/references/grid-storage-contract.md`

### Steps

1. Rewrite Section 0 Takeaway guidance to use grouped scenario cards.

2. Add the visible distinction between:

   - project storage power;
   - monitored equipment total flow;
   - allowed capacity;
   - utilization;
   - equipment headroom.

3. Rewrite Section 5 to show:

   - A's physical and reasoning chain;
   - C1 support status and scope;
   - full unmerged C1 matrix;
   - formulas and source links;
   - dispatch and revenue interfaces;
   - concrete missing-data requests.

4. Keep the Takeaway concise: three scenario cards, one overall conclusion, and the highest-value verification items.

5. Keep normal/N-1/N-2 context visible and distinguish `触及边界` from `受限功率 >0MW`.

### Checks

```bash
rg -n "项目动作|设备实际潮流|允许容量|设备余量|C1支持性判断|场景卡片|触及边界|受限功率" \
  skills/lease-project-scan/references/grid-storage-contract.md
```

## Task 5: Add Contract and Runtime Regression Tests

**Files:**

- Modify: `skills/lease-project-scan/tests/test_contract_docs.py`
- Create or modify: `skills/lease-project-scan/tests/test_c1_runtime.py`
- Modify: `skills/lease-project-scan/tests/test_report_fusion_runtime.py` when Section 0/5 fusion is covered there

### Required assertions

1. The skill contract contains A/B/C1 roles and the two-pass execution order.
2. The seven medium-threshold gates are present.
3. The C1 artifacts and their schemas are documented.
4. Takeaway and Section 5 have distinct output contracts.
5. The string `381MW/69%` is never emitted without capacity and headroom context in the approved sample fixture.
6. The C1 table keeps `storage_power_mw` separate from `flow_mw`.
7. A boundary result (`1329/1330`) is distinct from a restricted-power result.
8. Unsupported C1 produces a scoped reason and preserves A output.
9. Evidence IDs and source pages survive fusion.

## Task 6: Run the Bishan Station Case Test

**Inputs:**

- `/Users/vamlevord/Downloads/【斯拓恩（广州）新能源有限公司】/6、斯拓恩碧山站新型储能电站项目接入系统报告.pdf`
- `/Users/vamlevord/Downloads/【斯拓恩（广州）新能源有限公司】/5、斯拓恩碧山站新型储能电站项目可行性研究报告.pdf`

**Output:** use a timestamped temporary case-test directory first; keep source files read-only.

### Required checks

1. Access report C1 status is `supported` at the medium threshold.
2. Charge/discharge column alignment matches the source table.
3. The panel reproduces:

   - 2028 summer N-1: charge `1329/1330`, discharge `1199/1330`;
   - 2027 summer N-2: charge `381/550`, discharge `275/550`;
   - 2030 winter N-1: charge `399/550`, discharge `294/550`.

4. The Takeaway cards clearly state project action, equipment flow, allowed capacity, utilization, and headroom.
5. A explains the physical chain and labels every conclusion layer.
6. The report leaves duration, frequency, dispatch, and annual revenue effects as explicit evidence gaps when the sources do not provide them.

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
- C1 emits a deterministic, evidence-linked data panel only when the medium threshold is met.
- C1 separates physical status from report restricted-power status.
- Takeaway cards are readable without interpreting a compressed `flow/rate` cell.
- Section 5 retains full calculation detail and evidence traceability.
- The Bishan case test reproduces the approved numerical values and does not swap charge/discharge columns.
- Existing grid-storage, OCR, report-fusion, and PV regression tests remain green or any unrelated failures are explicitly isolated.
