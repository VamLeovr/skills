# Grid Access A/B/C1 Design

## Status

Approved through an incremental design review on 2026-08-19.

## Goal

Upgrade the `grid_access` workflow for grid-storage projects so it explains the physical constraint chain in full, derives a compact scenario scorecard for the ten-minute Takeaway, and emits a report-derived quantitative data panel when the access-system materials meet a deterministic C1 threshold.

The design is intended for a financial leasing reviewer. It keeps the project's physical grid facts, engineering inferences, dispatch implications, and revenue interfaces visibly separate.

## Scope

This change covers:

- A: a complete physical and reasoning chain from supply area to creditor conclusion;
- B: a scenario-card summary derived from A for `0. 十分钟 Takeaway`;
- C1: a report-result recalculation submodule with a support gate, quantitative panel, and scoped summary;
- the distinction between project storage power and total flow on a monitored line or transformer;
- the distinction between physical flow status and a report's explicit restricted-power field;
- the Bishan Station case-test contract and regression assertions.

This change keeps the following boundaries:

- administrative access research remains part of the existing skill contract;
- C1 does not replace an independent PSS/E, PSASP, PowerFactory, or equivalent network solve;
- C1 does not create annual dispatch, price, or cash-flow assumptions without time-series and settlement evidence;
- source PDFs remain read-only and existing OCR/report-fusion behavior remains in scope only where the new artifacts must be carried through.

## Approved Architecture

```text
A预分析 *提取事实并建立片区—节点—设备—断面—场景关系*
-> C1定量面板 *检查支持门槛并计算潮流、余量和动作差*
-> A终分析 *把C1数值嵌回完整物理—调度—收益—债权链条*
-> B Takeaway *把最关键场景压缩成可读场景卡片*
```

The two-pass A flow prevents circular reasoning: A creates the structured inputs C1 needs, C1 returns derived values, and A then explains what those values mean.

### A: full analysis and reasoning chain

A must preserve six labelled layers:

1. `报告事实`: source-backed facts such as supply area, access node, equipment, section, scenario, capacity, flow, and restricted power.
2. `C1计算`: deterministic calculations such as load ratio, headroom, action difference, and worst-case selection.
3. `工程推导`: paired same-scenario comparisons that infer whether charging or discharging raises the monitored equipment's loading.
4. `调度含义`: the operating implication, such as allowing discharge during a high-load scenario and scheduling charging in a higher-headroom scenario.
5. `收益接口`: the parameters that a revenue module may consume, such as scenario-specific available power, restricted power, and required duration/frequency evidence.
6. `债权判断`: the impact on the project's own cash-flow repayment source and the concrete verification action.

A's fixed reasoning chain is:

```text
供电片区与接入节点 *定位项目所在电网结构*
-> 主变、线路和断面 *定位潮流承载边界*
-> 运行场景 *区分年份、季节、正常、N-1和N-2*
-> 潮流与允许容量 *形成设备物理校验*
-> 充放电动作影响 *比较同场景动作结果*
-> 可执行运行边界 *判断某功率在该场景是否通过*
-> 可实现电量与收益参数 *需要时序调度和结算证据*
-> 债权判断 *说明还款来源风险和补材料动作*
```

### C1: report-derived quantitative panel

C1 is a post-processing calculation over structured report results. It is supported by an access-system report's disclosed outputs and does not require a raw network case.

#### Medium-threshold support gate

C1 has status `supported` only when A's C1 comparison set satisfies all seven conditions:

1. A numerical equipment or section limit exists, such as thermal capacity, transformer capacity, or permitted section flow.
2. The scenario identity is complete: year, season or load mode, normal/N-1/N-2 status, and outage/checking equipment when applicable.
3. The same monitored equipment in the same scenario has at least two comparable operating points: charge/discharge, or baseline plus charge/discharge.
4. Each power point has an unambiguous storage action label.
5. The comparison set covers at least two operating scenarios.
6. Each numeric value can be traced to a source file, page, table row, figure, or evidence ID.
7. The panel can produce at least two incremental numeric outputs, such as headroom, action difference, load-ratio change, restricted power, or scenario extreme.

The report itself may contain additional figures or narrative conclusions. A figure enters C1 only after its relevant numeric fields are structured and traceable.

The `complete comparison set` rule applies to the rows selected for C1. Missing background fields such as line length or interval count remain A-level gaps. A missing capacity, flow, action label, or scenario label excludes that row from C1; a missing field that could hide the project's worst scenario makes the project-level C1 status `unsupported`.

#### C1 physical status

For scenario `s`, action `a`, and monitored equipment `e`:

```text
physical_feasible(s,a,e) = abs(flow(s,a,e)) <= limit(s,e)
load_ratio(s,a,e) = abs(flow(s,a,e)) / limit(s,e)
headroom(s,a,e) = limit(s,e) - abs(flow(s,a,e))
```

Physical status is:

- `通过，有余量`: actual flow is below the limit;
- `触及边界`: actual flow equals the limit;
- `潮流超限`: actual flow exceeds the limit.

The report's restricted-power field is a separate status:

- `0MW`: the tested report case did not calculate a storage-power reduction;
- `>0MW`: the report case contains an explicit storage-power restriction.

The scenario-level result takes the most adverse monitored equipment. A project action passes a scenario only when every reported monitored equipment passes. Voltage, short-circuit, stability, power-quality, and dispatch fields remain separate technical gates when the report provides them.

#### Action-direction rule

For the same scenario and monitored equipment:

```text
flow_charge > flow_discharge
-> charging increases equipment loading; discharging reduces equipment loading

flow_charge < flow_discharge
-> charging reduces equipment loading; discharging increases equipment loading
```

Use absolute flow for thermal loading. Preserve signed flow or diagram arrows separately for geographic direction. A single action point produces a physical status but no action-direction conclusion.

#### C1 outputs

C1 emits three artifacts:

1. `c1_support_assessment.json`: gate results, coverage, blockers, and support status.
2. `c1_scenario_matrix.csv`: one row per scenario, monitored equipment, and storage action, with raw and derived values.
3. `c1_summary.md`: supported scope, worst cases, physical status, action direction, and limitations.

The data-panel columns are:

```text
scenario_id
year
season
operation_mode
outage_equipment
monitored_equipment
action
storage_power_mw
flow_mw
capacity_mw
utilization_pct
headroom_mw
restricted_power_mw
physical_status
evidence_id
source_page
```

C1 does not turn a static boundary into annual revenue. It passes available-power, restricted-power, duration, and frequency fields to the revenue module when those fields exist.

### B: Takeaway scenario cards

B is a presentation compression over A and C1. It does not create a second physical model.

The Takeaway shows up to three representative scenario cards, selected by operating layer:

1. the most adverse normal-operation scenario;
2. the most adverse N-1 scenario;
3. the most adverse N-2 scenario.

Missing scenario classes are filled by the next most adverse covered scenario. The complete matrix remains in Section 5.

Each card separates:

- project action, e.g. `充电100MW`;
- monitored equipment's total flow, e.g. `381MW`;
- allowed capacity, e.g. `550MW`;
- load ratio, e.g. `69%`;
- equipment headroom, e.g. `169MW`;
- physical status and report restricted-power status;
- one-sentence engineering and lender implication.

Takeaway cards use grouped scenario blocks with two action rows. The full C1 matrix repeats scenario fields on every row for machine readability and evidence linkage.

## Bishan Station Case-Test Contract

The access-system report should produce:

```text
C1 status: supported
threshold: medium
coverage: tabled 2027-2030 summer/winter N-1/N-2 scenarios
```

Required quantitative checks include:

| Scenario | Action | Flow | Capacity | Ratio | Headroom |
|---|---|---:|---:|---:|---:|
| 2028 summer, N-1, 增城#4主变 | charge 100MW | 1329MW | 1330MW | 100% | 1MW |
| 2028 summer, N-1, 增城#4主变 | discharge 100MW | 1199MW | 1330MW | 90% | 131MW |
| 2027 summer, N-2, 碧山—沦头单回 | charge 100MW | 381MW | 550MW | 69% | 169MW |
| 2030 winter, N-1, 碧山—沦头单回 | charge 100MW | 399MW | 550MW | 73% | 151MW |

The case test passes when:

- A completes the six-layer reasoning chain;
- C1 passes the medium support gate;
- charge and discharge table columns remain correctly aligned;
- C1 separates project power from equipment flow;
- physical status and restricted power remain separate;
- Takeaway uses readable scenario cards;
- Section 5 retains the full evidence-linked matrix;
- no annual revenue deduction is invented without duration, frequency, dispatch, and settlement evidence.

## Alternatives Considered

### A only

Provides a complete reasoning chain but leaves quantitative comparison and repeatable data extraction to prose.

### A + B + C1 with one-pass A

Simplifies execution but leaves A's final interpretation unable to consume the C1 values it needs for precise boundaries.

### A pre-analysis + C1 panel + A final analysis + B

Recommended and approved. It keeps A as the authoritative reasoning layer, C1 as a deterministic quantitative submodule, and B as a compact presentation layer.

## Non-goals

- No raw-network independent power-flow solver.
- No automatic annual dispatch or cash-flow forecast.
- No new administrative-access decision logic.
- No universal claim that a single N-1 snapshot predicts annual restriction hours.
