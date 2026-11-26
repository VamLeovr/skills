# Grid Access A/B/C1 Design

## Status

Reviewed and corrected on 2026-08-19 after checking the prior `grill-me` interaction against the source tables in the Bishan Station access-system report.

## Goal

Upgrade the `grid_access` workflow for grid-storage projects so it explains the physical constraint chain in full, derives a compact scenario scorecard for the ten-minute Takeaway, and emits a report-derived quantitative data panel when the access-system materials meet a deterministic C1 threshold.

The design is intended for a financial leasing reviewer. It keeps the project's physical grid facts, engineering inferences, dispatch implications, and revenue interfaces visibly separate. The physical and report-derived conclusions are the primary output; a creditor or cash-flow conclusion is emitted only when the downstream financial inputs are evidenced.

## Scope

This change covers:

- A: a complete physical and reasoning chain from supply area to an evidence-bounded project implication;
- B: a scenario-card summary derived from A for `0. 十分钟 Takeaway`;
- C1: a report-result recalculation submodule with a support gate, quantitative panel, and scoped summary;
- the distinction between project storage power and total flow on a monitored line or transformer;
- the distinction between physical flow status and a report's explicit restricted-power field;
- the distinction between a supply area, an access node, a monitored device, and a transmission section;
- a source-backed section role and storage-action fit assessment;
- the Bishan Station case-test contract and regression assertions.

This change keeps the following boundaries:

- administrative access research remains part of the existing skill contract;
- C1 ends at report-derived recalculation; an independent PSS/E, PSASP, PowerFactory, or equivalent network solve belongs to C2;
- annual dispatch, price, and cash-flow outputs require time-series and settlement evidence;
- price spreads, dispatch calls, revenue, and repayment capacity require market, operating, and financial evidence in addition to a physical section constraint;
- source PDFs remain read-only and existing OCR/report-fusion behavior remains in scope only where the new artifacts must be carried through.

## Review Corrections

The prior discussion had eight material reasoning defects that this design fixes:

1. `C1 medium` was alternately described as a recommendation and as a complete hard/strict result. This design uses `medium` as the selected operational threshold. Its seven gates are mandatory for the declared C1 coverage. Its scope is report-result recalculation within explicit coverage.
2. The source table's action columns were once swapped in the discussion. The source order is preserved: `满功率放电` is followed by `满功率充电`; the Bishan values `1199MW/90%` and `1329MW/100%` therefore belong to discharge and charge respectively.
3. A charge/discharge difference was treated as proof that charge increases loading and discharge reduces it. An equal-magnitude pair supports endpoint ordering. Individual action effects require comparisons with an explicit baseline in the same scenario and monitored object.
4. N-1/N-2 snapshots were allowed to flow too quickly into revenue or creditor conclusions. They are static engineering scenarios. Duration, frequency, dispatch instructions, settlement rules, and financial model inputs remain separate evidence gates.
5. `1329MW / 1330MW` was labelled `触及边界` because the displayed utilization rounded to `100%`. The raw values show `1MW` of headroom. Raw flow and limit determine physical status; a rounded percentage is a display field. The correct result is `通过，有1MW余量` plus a near-limit observation.
6. The `130MW` difference between Bishan's full-charge and full-discharge rows was sometimes phrased as charging adding `130MW`. It is an endpoint difference across a `200MW` storage-action swing. A baseline row is required to attribute an increment to either action separately.
7. The discussion concentrated on section 6.6 and missed a material result in section 4.4.9. Table 4.4-6 shows summer-peak charge margins of `-13MW` in 2027 and `-67MW` in 2030 under the Bishan main-transformer N-1 limit, while the following narrative says charging is restricted only in 2030. Tables 6.6-2 and 6.6-3 record `0MW` restricted power for their own tested near-area contingencies. The revised workflow inventories every material constraint layer, preserves each calculation method and field convention, and raises the table/narrative inconsistency for resolution.
8. Takeaway selection was fixed to one normal, one N-1, and one N-2 card. Decision priority should lead selection: explicit restriction or exceedance, material source conflict, smallest physical headroom, and evidenced operating/revenue impact. Normal/N-1/N-2 remains a visible scenario attribute.

## Approved Architecture

```text
A预分析 *提取事实并建立片区—节点—设备—断面—场景关系*
-> C1定量面板 *检查支持门槛并计算潮流、余量和动作差*
-> A终分析 *把C1数值嵌回完整物理—调度—模型接口链条*
-> B Takeaway *把最关键场景压缩成可读场景卡片*
```

The two-pass A flow prevents circular reasoning: A creates the structured inputs C1 needs, C1 returns derived values, and A then explains what those values mean.

### A: full analysis and reasoning chain

A must preserve six labelled layers:

1. `报告事实`: source-backed facts such as supply area, access node, equipment, section, scenario, capacity, flow, and restricted power.
2. `C1计算`: deterministic calculations such as load ratio, headroom, action difference, and worst-case selection.
3. `工程推导`: paired same-scenario endpoints establish endpoint ordering; explicit baseline comparisons establish individual charge/discharge effects.
4. `运行含义`: the physical operating tendency, such as discharge reducing loading in the tested case. A binding dispatch conclusion requires an operator rule, instruction, or equivalent source.
5. `收益接口`: the parameters that a revenue module may consume, such as scenario-specific available power, restricted power, and required duration/frequency evidence.
6. `项目偿债影响（可选）`: a quantitative impact on the project's own cash-flow repayment source, emitted only when the revenue model has the required evidence. Qualification requires a formula, inputs, result, scenario, and evidence IDs.

A's fixed reasoning chain is:

```text
供电片区与接入节点 *定位项目所在电网结构*
-> 主变、线路和断面 *定位潮流承载边界*
-> 运行场景 *区分年份、季节、正常、N-1和N-2*
-> 潮流与允许容量 *形成设备物理校验*
-> 充放电动作影响 *比较同场景动作结果*
-> 可执行运行边界 *判断某功率在该场景是否通过*
-> 可实现电量与收益参数 *仅在具备时序调度和结算证据时计算*
-> 项目偿债影响 *仅在财务模型输入完整时量化*
```

The section analysis also records the physical role of the monitored section: source-side export, load-side import, local bottleneck, or role unresolved. Storage fit is then expressed as a conditional action tag such as `充电缓解/放电加重`, `放电缓解/充电加重`, `双向影响弱`, or `方向待核`. These tags describe physical compatibility. A market product or revenue stream requires separate rule and settlement evidence.

Constraint layers stay separate:

```text
220kV碧山站主变N-1断面 *站内主变供电边界；表4.4-6采用负荷平衡法与518MW限值*
-> 近区线路/主变N-1、N-2校核 *网架故障后的设备潮流边界；表6.6-2、6.6-3采用潮流计算结果*
-> 项目运行包络 *汇总各层对同一动作和场景的约束，同时保留方法与口径*
```

Values from different layers and methods remain separate comparison sets. A report-wide conclusion requires all material layers to be reconciled.

### C1: report-derived quantitative panel

C1 is a post-processing calculation over structured report results. It consumes an access-system report's disclosed outputs. Raw network cases are C2 inputs.

#### Medium-threshold support gate

`medium` is the selected C1 operating threshold. A C1 result is `supported` for its declared coverage only when at least one selected comparison set satisfies all seven conditions. `support_status` records calculation eligibility, `coverage_status` records scenario-inventory breadth, and `reconciliation_status` records whether material source claims agree. `supported` means the disclosed report results can be recalculated and compared; `conflicted` means a report-wide conclusion awaits resolution.

```text
support_status: supported | unsupported
coverage_status: complete | partial | not_assessed
reconciliation_status: clear | conflicted | not_assessed
```

1. A numerical equipment or section limit exists, such as thermal capacity, transformer capacity, or permitted section flow.
2. The scenario identity is complete: year, season or load mode, normal/N-1/N-2 status, and outage/checking equipment when applicable.
3. The same monitored object in the same scenario has at least two comparable operating points: a matched charge/discharge pair at the same storage-power magnitude, or a baseline plus one labelled action point. A matched pair supports endpoint ordering; a baseline plus one action supports that action's effect relative to baseline.
4. Each power point has an unambiguous storage action label.
5. Flow, limit, and storage power use compatible units; the flow sign/direction convention is recorded when the source provides it.
6. Each numeric value can be traced to a source file, page, table row, figure, or evidence ID.
7. The panel produces both a flow/capacity metric (`headroom` or recalculated `utilization`) and a comparison result (`charge/discharge endpoint delta` or `action/baseline delta`). This materiality gate keeps C1 quantitatively distinct from A's fact extraction.

The report itself may contain additional figures or narrative conclusions. A figure enters C1 only after its relevant numeric fields are structured and traceable.

The `complete comparison set` rule applies to the declared C1 coverage. Missing background fields such as line length or interval count remain A-level gaps. A missing capacity, flow, action label, scenario label, or compatible unit excludes that row from C1. An incomplete scenario inventory produces `coverage_status=partial` and limits extreme claims to `highest observed within covered rows`. `support_status=unsupported` applies when every candidate comparison set fails eligibility or the materiality gate.

#### C1 physical status

For a thermal-flow or station-load row with a common unit and a positive numeric limit, scenario `s`, action `a`, and monitored object `e`:

```text
load_ratio(s,a,e) = abs(monitored_value(s,a,e)) / limit(s,e)
headroom(s,a,e) = limit(s,e) - abs(monitored_value(s,a,e))
source_resolution_mw = max(value_resolution_mw, limit_resolution_mw)
boundary_tolerance_mw = source_resolution_mw / 2
physical_feasible(s,a,e) = headroom(s,a,e) >= -boundary_tolerance_mw
```

Use decimal arithmetic from the source strings. `source_resolution_mw` comes from the displayed precision of the monitored value and limit. The formula applies to comparable MW limits. Voltage, short-circuit, stability, power-quality, and protection checks use their own disclosed criteria and remain separate gates.

Physical status is:

- `通过，有余量`: `headroom > boundary_tolerance_mw`;
- `触及边界`: `abs(headroom) <= boundary_tolerance_mw`;
- `超限`: `headroom < -boundary_tolerance_mw`.

Raw flow and limit values control this classification. A source or recalculated utilization percentage that rounds to `100%` remains a display value. Near-limit observations report the raw headroom and headroom ratio while physical status stays `通过，有余量`. For Bishan, `1329MW < 1330MW` yields `通过，有1MW余量`; the displayed utilization may remain `100%（报告取整）`.

The report's restricted-power field is a separate status:

- `0MW`: the source field records zero restriction for that tested action and scenario;
- `>0MW`: the source field records a positive restriction for that tested action and scenario.

This field reports the source table's tested restriction. `0MW` applies to that action and scenario; untested operating points and dispatch instructions retain unknown status.

Restriction fields preserve source semantics before normalization:

```text
explicit restricted-power field *表6.6-2/6.6-3直接给出各动作受限功率*
-> normalized_restricted_power_mw = reported value

constraint-margin field *表4.4-6注明负值表示受限*
-> normalized_restricted_power_mw = max(0, -constraint_margin_mw)
```

For Bishan table 4.4-6, `-13MW` and `-67MW` normalize to `13MW` and `67MW` of charging restriction for the corresponding rows. The adjacent narrative conflicts with the 2027 row, so the report-level interpretation receives `source_conflict` pending reconciliation.

The scenario-level physical-limit result takes the most adverse reported monitored object. A project action receives `physical_limit_pass_for_reported_set` only when every reported monitored object passes. Voltage, short-circuit, stability, power-quality, protection, and dispatch remain separate technical gates.

#### Endpoint and baseline comparison rules

For the same scenario, monitored object, and equal storage-power magnitude:

```text
abs(monitored_value_charge) > abs(monitored_value_discharge)
-> charge endpoint loading is higher than discharge endpoint loading

abs(monitored_value_charge) < abs(monitored_value_discharge)
-> charge endpoint loading is lower than discharge endpoint loading
```

Use absolute monitored values for thermal loading. Preserve signed flow or diagram arrows separately for geographic direction. A matched pair produces endpoint ordering. Individual action-effect labels use explicit baseline deltas:

```text
charge_vs_baseline_mw
= abs(monitored_value_charge) - abs(monitored_value_baseline)

discharge_vs_baseline_mw
= abs(monitored_value_discharge) - abs(monitored_value_baseline)
```

A single action point produces a physical status. A baseline plus one action produces one action-effect result.

For a matched charge/discharge pair:

```text
endpoint_loading_difference_mw
= abs(monitored_value_charge) - abs(monitored_value_discharge)

storage_action_swing_mw
= charge_power_mw + discharge_power_mw
```

The endpoint difference describes the two tested endpoints. A per-MW sensitivity is optional, explicitly labelled as a two-point average, and stays within the tested range. A network solve or additional points support wider interpolation or extrapolation.

#### C1 outputs

C1 emits three artifacts:

1. `c1_support_assessment.json`: gate results, support, coverage, reconciliation, blockers, and source conflicts.
2. `c1_scenario_matrix.csv`: one row per scenario, monitored object, and storage action, with raw and derived values.
3. `c1_summary.md`: supported scope, observed extremes, physical status, endpoint ordering, baseline-backed action effects, source conflicts, and limitations.

The data-panel columns are:

```text
scenario_id
year
season
operation_mode
outage_equipment
monitored_object
monitored_object_type
constraint_layer
analysis_method
limit_basis
action
storage_power_mw
monitored_value_type
monitored_value_mw
limit_mw
source_resolution_mw
boundary_tolerance_mw
reported_utilization_pct
calculated_utilization_pct
utilization_rounding_consistent
headroom_mw
reported_constraint_value_mw
constraint_value_semantics
normalized_restricted_power_mw
physical_status
flow_direction
comparison_basis
endpoint_loading_difference_mw
storage_action_swing_mw
endpoint_order
charge_vs_baseline_mw
discharge_vs_baseline_mw
action_effect
evidence_id
pdf_page
printed_page
source_locator
source_conflict
```

`storage_power_mw` is a positive magnitude and `action` carries `charge`, `discharge`, or `baseline`. `monitored_value_type` distinguishes `active_power_flow` from `station_load`; `monitored_value_mw` preserves the matching source value. `reported_utilization_pct` preserves the source display; `calculated_utilization_pct` preserves higher precision. The evidence record keeps both `pdf_page` and `printed_page`, plus the source table/figure locator. Constraint values retain their source sign convention and normalize into an action-specific restricted-power field only when the source semantics are explicit.

Annual revenue modeling consumes C1's available-power and restricted-power fields together with traceable duration, frequency, dispatch, settlement, and price evidence. A section price difference becomes a revenue input when the applicable market and settlement rules support that interpretation.

### B: Takeaway scenario cards

B is a presentation compression over A and C1 and shares their physical model.

The Takeaway shows up to three representative scenario cards, ranked by decision value:

1. explicit restricted power, physical exceedance, or exact boundary;
2. a material `source_conflict` that can change the project operating envelope;
3. smallest positive headroom or highest observed utilization;
4. an operating or revenue effect supported by duration, frequency, dispatch, settlement, and price evidence.

Deduplicate cards that describe the same constraint. Every card keeps year, season/load mode, normal/N-1/N-2 label, outage set, constraint layer, and analysis method. A scenario class enters the Takeaway when its result ranks within the three highest decision-value items. Coverage controls wording: `most adverse` requires a complete declared inventory; `highest observed within covered rows` applies to partial coverage. The complete matrix remains in Section 5.

Each card separates:

- project action, e.g. `充电100MW`;
- monitored value type and value, e.g. `active_power_flow: 381MW` or `station_load: 531MW`;
- limit and limit basis, e.g. `断面负载能力: 550MW` or `主变N-1限值: 518MW`;
- load ratio, e.g. `69%`;
- headroom, e.g. `169MW`;
- physical status and report restricted-power status;
- one-sentence engineering implication;
- a quantitative lender implication only when downstream revenue evidence supports it, otherwise a concrete verification item.

Takeaway cards use grouped scenario blocks with two action rows. The full C1 matrix repeats scenario fields on every row for machine readability and evidence linkage.

## Bishan Station Case-Test Contract

The access-system report should produce:

```text
C1 status: supported
threshold: medium
coverage status: partial
reconciliation status: conflicted
coverage: table 4.4-6 station-transformer balance rows plus tables 6.6-2/6.6-3 near-area N-1/N-2 rows
source conflict: open for the 2027 summer-peak charging row in table 4.4-6 versus its following narrative
```

Normal-operation flow figures and the section 4.4.10 typical-day curves remain A-level or separately structured C1 evidence until their numeric points and directions have been extracted with page/figure locators.

Required quantitative checks include:

| Scenario | Action | Monitored value | Limit | Ratio | Headroom |
|---|---|---:|---:|---:|---:|
| 2027 summer peak, 碧山站主变 N-1断面 | baseline | 431MW station load | 518MW | 83.205% calculated | 87MW |
| 2027 summer peak, 碧山站主变 N-1断面 | discharge 100MW | 331MW station load | 518MW | 63.900% calculated | 187MW |
| 2027 summer peak, 碧山站主变 N-1断面 | charge 100MW | 531MW station load | 518MW | 102.510% calculated | -13MW |
| 2030 summer peak, 碧山站主变 N-1断面 | baseline | 485MW station load | 518MW | 93.629% calculated | 33MW |
| 2030 summer peak, 碧山站主变 N-1断面 | discharge 100MW | 385MW station load | 518MW | 74.324% calculated | 133MW |
| 2030 summer peak, 碧山站主变 N-1断面 | charge 100MW | 585MW station load | 518MW | 112.934% calculated | -67MW |
| 2028 summer, N-1, 增城#4主变 | charge 100MW | 1329MW | 1330MW | 100% reported / 99.925% calculated | 1MW |
| 2028 summer, N-1, 增城#4主变 | discharge 100MW | 1199MW | 1330MW | 90% reported / 90.150% calculated | 131MW |
| 2027 summer, N-2, 碧山—沦头单回 | charge 100MW | 381MW | 550MW | 69% reported / 69.273% calculated | 169MW |
| 2030 winter, N-1, 碧山—沦头单回 | charge 100MW | 399MW | 550MW | 73% reported / 72.545% calculated | 151MW |

Source table order must be asserted as `满功率放电` followed by `满功率充电`. The case fixture records table 4.4-6 on PDF pages 76-77 / printed pages 65-66 and tables 6.6-2/6.6-3 on PDF pages 93-94 / printed pages 82-83.

The case test passes when:

- A completes the six-layer reasoning chain;
- C1 passes the medium support gate;
- C1 labels its coverage and avoids project-wide extreme claims when the scenario inventory is partial;
- C1 reports `reconciliation_status=conflicted` while preserving `support_status=supported` for eligible calculations;
- A and C1 keep table 4.4-6's station-transformer balance method separate from tables 6.6-2/6.6-3's near-area power-flow method;
- table 4.4-6's negative-margin convention normalizes `-13MW` and `-67MW` to `13MW` and `67MW` restricted power;
- the 2027 table/narrative inconsistency produces an open `source_conflict` and a concrete clarification request;
- charge and discharge table columns remain correctly aligned;
- endpoint-order conclusions use equal-magnitude matched actions; individual action-effect conclusions use an explicit baseline;
- the `130MW` Bishan comparison is labelled as an endpoint difference across a `200MW` storage-action swing;
- C1 separates project power from equipment flow;
- physical status and restricted power remain separate;
- `1329/1330` produces `通过，有1MW余量` plus a near-limit observation;
- each `0MW` restricted-power field remains scoped to its table 6.6 tested row and coexists with the table 4.4-6 constraint results;
- Takeaway uses readable scenario cards;
- Takeaway ranks the table 4.4-6 restrictions and source conflict ahead of a lower-utilization N-2 row;
- Section 5 retains the full evidence-linked matrix;
- annual revenue deductions and repayment conclusions require duration, frequency, dispatch, settlement, price, and financial-model evidence.

## Alternatives Considered

### A only

Provides a complete reasoning chain. Quantitative comparison and repeatable data extraction remain prose-driven.

### A + B + C1 with one-pass A

Simplifies execution. A's final interpretation lacks the C1 value feedback required for precise boundaries.

### A pre-analysis + C1 panel + A final analysis + B

Recommended and approved. It keeps A as the authoritative reasoning layer, C1 as a deterministic quantitative submodule, and B as a compact presentation layer.

## Boundaries

- Raw-network independent power-flow solving belongs to C2.
- Annual dispatch and cash-flow forecasts belong to downstream time-series and financial modules.
- Administrative-access decision logic stays under the existing skill contract.
- A single N-1 snapshot supports a static engineering-scenario conclusion; annual restriction hours require time-series evidence.
