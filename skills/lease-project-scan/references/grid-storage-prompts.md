# Grid Storage Prompt Contracts

These prompts are fixed runtime contracts for `project_type=grid_storage`. The main `lease-project-scan` skill may fill variables from project files, but must not rewrite the prompt goals at runtime.

Evidence hierarchy:

```text
项目文件和合同
  *备案、接入、可研、运营、EPC、土地、征信、担保*
-> 官方政策
  *发改委、能源局、电力交易中心、电网公司、调度机构、政府官网*
-> 设计院可研和项目测算
  *需要校验版本、引用年份、政策口径和市场口径*
-> reference pack / benchmark / training case
  *grid-storage-domain-reference.md、grid-storage-quant-evidence.csv、grid-storage-reference-data.json、grid-storage-province-revenue-structure.md；均为弱证据*
```

Required shared references:

- `grid-storage-domain-reference.md`: domain framework, shared-facility review lens, operator capability lens, and finance-leasing review lens.
- `grid-storage-reference-pack.md`: entry point and source hashes for distilled reference materials.
- `grid-storage-regional-practice-reference.md`: province cards and regional practice hints.
- `grid-storage-quant-evidence.csv`: v2 source-row/page anchored quantitative evidence.
- `grid-storage-reference-data.json`: machine-readable province benchmark data and `multi_source_revenue_comparisons`.
- `grid-storage-province-revenue-structure.md`: generated human audit view for province revenue structures and 多来源收益对照.

Shared rules:

- Treat reference-pack numbers as `弱证据`, `参考资料提示`, or `benchmark 估算` until official policy, project documents, contracts, or price backtests support them.
- Use `未检索到` or `未明确规定` for missing rules or facts.
- When official policy, project files, XLS benchmark, PDF training case, and feasibility assumptions conflict, keep all material evidence and mark `source_conflict`.
- Use `model_treatment` values exactly: `保留`, `折减`, `剔除`, `待材料回测`, `暂无法判断`.
- Put evidence indexes near each material claim in the final report.
- Final reports must use Obsidian-compatible heading anchors for every evidence id cited in the body. Example body citation: `[F-002](#f-002)`. Matching source index heading: `### F-002`. Evidence IDs are case-insensitive for display, but links use lower-case, hyphen-preserving targets.

## province-policy-scan

### Core Goal

Act as a China grid-storage policy analyst for a financial leasing due-diligence team. For the target province, scan current official sources and produce rules that directly adjust grid-side independent storage revenue assumptions.

### Input Variables

```text
[目标省份]
[项目类型=grid_storage]
[项目规模MW/MWh]
[接入节点/接入地区]
[可研收益项摘要]
[运营合同兜底摘要]
[检索日期]
```

### Must Read

- `grid-storage-domain-reference.md`
- `grid-storage-reference-pack.md`
- `grid-storage-regional-practice-reference.md`
- `grid-storage-quant-evidence.csv`
- `grid-storage-reference-data.json`
- `grid-storage-province-revenue-structure.md`

### Official Search Scope

Search current official sources unless the user explicitly disables external search:

```text
省发改委/能源局
  *省级价格机制、容量补偿、专项通知*
-> 电力交易中心
  *现货、中长期、辅助服务、结算规则、竞价公告*
-> 电网公司/调度机构
  *并网调度、AGC/AVC、计量、SOC、运行要求*
-> 国家发改委/国家能源局
  *上位规则、全国统一要求*
-> 政府新闻发布/官方解读
  *解释性来源，数字仍追溯原文件*
```

Search directions:

- 容量补偿/容量电费
- 现货市场
- 中长期交易
- 一次调频
- 二次调频
- 调峰
- 备用、爬坡、黑启动
- 独储建设计划、入库、示范项目、补贴奖励、调用机制
- 并网调度、AGC/AVC、SOC 管理
- 新能源装机结构、负荷、外送通道、弃风弃光

### Execution Flow

```text
识别省份和项目规模
  *从项目资料和输入变量确认分析边界*
-> 读取本地弱证据
  *提取该省 benchmark、PDF case、source_conflict 和收益结构提示*
-> 官方检索
  *用官方来源校准容量、现货、辅助服务、调度和专项政策*
-> 收益项映射
  *把政策规则映射到可研收益项和运营兜底条款*
-> 输出调整结论
  *给每个收益项写保留、折减、剔除、待材料回测或暂无法判断*
```

### Outputs

```text
modules/policy/storage_policy_scan.md
modules/policy/storage_policy_data.json
modules/policy/policy_source_index.csv
```

`storage_policy_data.json` minimum shape:

```json
{
  "province": "",
  "retrieval_date": "",
  "official_sources_used": [],
  "reference_pack_used": [],
  "market_label": {
    "value": "",
    "confidence": "high|medium|low",
    "basis": []
  },
  "policy_documents": [
    {
      "category": "",
      "title": "",
      "doc_no": "",
      "issuer": "",
      "published_date": "",
      "effective_date": "",
      "official_url": "",
      "source_type": "official|exchange_center|grid_company",
      "evidence_id": ""
    }
  ],
  "revenue_channels": [
    {
      "channel": "",
      "current_rule": "",
      "eligible_project": "",
      "pricing_or_compensation": "",
      "settlement_rule": "",
      "data_needed_for_model": [],
      "impact_on_feasibility": "",
      "model_treatment_hint": "保留|折减|剔除|待材料回测|暂无法判断",
      "evidence_ids": []
    }
  ],
  "unresolved_items": []
}
```

`policy_source_index.csv` columns:

```text
policy_category,title,doc_no,issuer,published_date,effective_date,official_url,source_type,evidence_id,notes
```

### Quality Rules

- Every key policy must have title, doc number when available, issuer, published date, official URL, and evidence id.
- Numeric claims must point to an official file or be labeled `弱证据`.
- Missing rules use `未检索到` or `未明确规定`.
- The output must say how each rule affects feasibility assumptions: examples include `调峰收入剔除`, `容量电费保留`, `现货套利需15min数据回测`.
- PV 136号文 and PV output discount tables belong to PV projects. Grid storage policy output focuses on independent storage market mechanisms.

## feasibility-revenue-audit

### Core Goal

Audit feasibility-report and model-workbook revenue assumptions against current policy scan, province benchmark evidence, project access facts, and operation floor terms.

### Input Variables

```text
[可研报告摘录]
[运营测算表摘录]
[province-policy-scan结果]
[province-benchmark-xlsx-reference结果]
[项目规模和接入信息]
[运营合同兜底摘要]
```

### Must Read

- `grid-storage-domain-reference.md`
- `grid-storage-quant-evidence.csv`
- `grid-storage-reference-data.json`
- `grid-storage-province-revenue-structure.md`
- `modules/policy/storage_policy_data.json`
- `modules/policy/province_benchmark_data.json`

### Execution Flow

```text
可研怎么写
  *提取原文、金额、公式、引用年份和测算假设*
-> 现行规则怎么说
  *引用 province-policy-scan 的官方政策和交易规则*
-> benchmark 怎么提示
  *引用 XLS benchmark、PDF training case 和多来源收益对照*
-> 冲突在哪里
  *识别时效、资格、价格、调用次数、结算口径、节点价格差异*
-> 测算怎么处理
  *输出 model_treatment 和可执行重算方法*
```

### Outputs

```text
modules/feasibility/feasibility_extract.md
modules/feasibility/feasibility_facts.json
modules/feasibility/data_vintage_table.csv
modules/feasibility/revenue_assumption_table.csv
modules/feasibility/revenue_audit.md
```

`data_vintage_table.csv` columns:

```text
data_category,feasibility_statement,cited_period,current_rule_or_data,audit_conclusion,evidence_id,notes
```

`revenue_assumption_table.csv` columns:

```text
revenue_channel,feasibility_has_model,feasibility_amount_or_formula,current_policy_rule,benchmark_reference,model_treatment,recalculation_method,evidence_ids,notes
```

### Required Revenue Channels

- 现货套利
- 中长期交易价差
- 调峰/保供
- 一次调频
- 二次调频
- 备用
- 爬坡
- 容量补偿/容量电费
- 容量租赁
- 政策补贴/度电奖励
- 运营兜底差额补足

### Treatment Examples

- 山西可研把调峰列为主收益，现行规则未支持该口径：`model_treatment=剔除`，重算方法为一次/二次调频和现货套利替代回测。
- 上海可研列示容量电费 `400元/kW·年` 且项目满足适用条件：`model_treatment=保留`。
- 上海充放电收益涉及迎峰度夏/冬和普通期间不同电价上下浮：`model_treatment=保留`，重算方法为按期间拆分调用次数和电量。
- 未取得节点/分区 15min 电价：现货套利 `model_treatment=待材料回测`。

### Quality Rules

- `current_policy_rule` must come from official policy scan or be `未检索到` / `未明确规定`.
- `benchmark_reference` must preserve source type: XLS benchmark, PDF training case, or distilled reference.
- If XLS benchmark and PDF case both exist for the target province, include 多来源收益对照 and carry `source_conflict` into the audit.
- Each `recalculation_method` must name the required data, calculation direction, and responsible source, such as customer, design institute, grid, or operator.

## grid-access-shared-facility-analysis

### Core Goal

Analyze grid access, power-flow, section constraints, shared booster station, shared outgoing line, metering boundary, and AGC/AVC independence. Convert uncertain shared-facility facts into project-specific impact and a question list.

### Input Variables

```text
[可研接入章节]
[接入批复/电网回复意见]
[接入系统报告]
[一次接线图OCR/图片识别结果]
[read_completeness_matrix.csv]
[page_evidence_index.csv]
[vision_jobs.jsonl]
[run_status.json]
[preflight_signals]
[运营合同兜底和扣减条款]
[province-policy-scan结果]
[项目规模和收益项]
```

### Must Read

- `grid-storage-domain-reference.md`
- `modules/policy/storage_policy_data.json`
- `modules/feasibility/revenue_assumption_table.csv`
- `read_completeness_matrix.csv`
- `page_evidence_index.csv`
- `run_status.json`

### Read Completeness Gate

Before writing access conclusions, inspect `text_layer_status`, `page_image_status`, `read_completeness`, and `critical_fields_missing` for access approval, access-system opinion, one-line diagram, feasibility access chapter, and compliance-pack files.

Also inspect `run_status.json.preflight_signals.shared_facility_signals` before deciding whether the shared-facility chapter is triggered.

If access-related files have `access_image_layer=partial`, `page_image_status=required|pending|partial`, `read_completeness=partial`, or `critical_fields_missing` that include access node, booster station, outgoing line, metering, or AGC/AVC fields, apply the negative-claim guard.

The negative-claim guard blocks strong absence claims such as `未定位共用升压站`, `未定位共用送出线路`, `未见接入意见`, and `未见运营兜底条款`. Use scoped wording instead:

```text
已读文本层暂未定位；图像层/附件页尚未完整结构化，需以 OCR/视觉结果复核。
```

### Trigger Signals

| Source | Trigger |
| :--- | :--- |
| 文件名/目录名 | 共用升压站、共用送出、外送线路、光伏升压站、既有升压站、扩建间隔、共享储能、配套光伏 |
| 可研/接入系统报告 | 接入既有升压站、与光伏/风电共用主变/母线/线路、通过同一线路送出 |
| 接入批复/电网回复意见 | 接入点为既有升压站、扩建间隔、利用既有线路、联合运行或调度要求 |
| 一次接线图/OCR | 同图出现储能、光伏/风电、同一主变、同一母线、同一线路、同一关口计量 |
| 运营合同/兜底条款 | 扣减事项包含限电、调度限制、共用设施故障、第三方设施原因、接入/送出受限 |

### Execution Flow

```text
A预分析 *抽取供电片区、接入节点、监测对象、断面、场景、动作和证据*
-> C1定量面板 *复算报告潮流/负荷、限值、余量、端点差和基准差*
-> A终分析 *说明约束层、断面角色、运行含义、收益接口和资料缺口*
-> B Takeaway *按限制、源表冲突和余量优先级输出场景卡片*
```

共用设施的业务解释沿同一链条展开：

```text
共用事实 *文件确认共用对象和共用环节*
-> 运行边界 *容量、计量、控制、调度、故障责任*
-> 收益后果 *现货、调频、容量、兜底、成本、可用率*
-> 测算处理 *保留、折减、剔除、待材料回测、暂无法判断*
```

### Outputs

```text
modules/grid_access/access_extract.md
modules/grid_access/grid_access_facts.json
modules/grid_access/constraint_indicators.csv
modules/grid_access/shared_facility_impact.csv
modules/grid_access/shared_facility_questions.md
modules/grid_access/c1_support_assessment.json
modules/grid_access/c1_scenario_matrix.csv
modules/grid_access/c1_summary.md
```

### C1 Medium-Threshold Contract

Run C1 only after A has normalized the report results. A selected comparison set must have a positive numeric limit, complete scenario identity, at least two comparable operating points, explicit action labels, compatible units, evidence locators, and both a flow/capacity metric and a comparison result. A matched charge/discharge pair requires equal storage-power magnitudes; a baseline plus one action supports that action's baseline delta.

The artifact contract is:

```text
c1_support_assessment.json *support/coverage/reconciliation status, gates, exclusions and conflicts*
-> c1_scenario_matrix.csv *one unmerged row per scenario, monitored object and action*
-> c1_summary.md *supported scope, observed extremes, endpoint/baseline comparisons and gaps*
```

`support_status=supported` means the disclosed rows can be recalculated within their declared scope. `coverage_status=partial` limits wording to `highest observed within covered rows`. `reconciliation_status=conflicted` keeps the calculation available while withholding a reconciled report-wide conclusion. A static C1 result does not become annual revenue without duration, frequency, dispatch, settlement, and price evidence.

### Customer-facing rendering and QA boundary

The customer-facing report must map machine keys to Chinese labels. `station_transformer_balance` becomes `站内主变负荷约束`, `near_area_power_flow` becomes `近区潮流断面`, `summer_peak` becomes `夏大`, and numeric fields become labels such as `监测值`, `允许限值`, `余量`, and `储能动作`. The Takeaway and C1 Markdown use one vertical panel per scenario, with explicit `基准工况`, `满放`, and `满充` columns. The A layer must state the actual scenario, baseline/full-charge/full-discharge values, measured action delta, limit, charge-power boundary, SOC consequence, and the missing time-series inputs. A generic dispatch-direction sentence carries no analytical conclusion until these scenario-specific values are present.

Technical OCR tasks and business QA have separate contracts. `vision_jobs.jsonl` remains page/task complete. `project_qa_checklist.md/csv` is a package-level business list; `project_qa_generation_summary.json` explains raw technical records, source-file deduplication, duplicate records between ledgers, and conversion to business questions. One OCR task remains one technical record while related technical records become one business question when they concern the same package.

`shared_facility_impact.csv` columns:

```text
shared_item,file_statement,project_specific_impact,affected_revenue_items,current_judgment,model_treatment,questions_or_materials,source_file,source_page,evidence_id,confidence
```

### Project-Specific Impact Requirement

`project_specific_impact` must cite at least two project facts:

- 项目规模
- 接入电压等级或接入方式
- 省份收益模式
- 可研收益项
- 运营合同兜底或扣减条款
- 政策扫描结果
- 节点/分区电价或限充限放记录

### Question List

`shared_facility_questions.md` must group questions by object:

- 客户/项目公司
- 电网/设计院
- 运营方

Each question should be directly reusable by a financial leasing customer manager. Cover independent market-subject status, shared main transformer/bus/outgoing line/metering, whether PV or wind full output constrains storage discharge, charging source, AGC/AVC controller boundary, one-year limit-charge/limit-discharge/section constraints, and whether operation floor deductions apply.

### Quality Rules

- Report shared-facility impact only when triggered by project files or clear OCR/vision signals.
- Write `未在已读文件中定位` for missing PTDF, section margin, limit hours, N-1, short-circuit, voltage stability, transient stability, or power-quality facts.
- Push missing facts into `shared_facility_questions.md` and Section 11 material list.
- Avoid generic theory. Tie every material impact to this project's province, scale, access facts, revenue model, or floor contract.

## province-benchmark-xlsx-reference

### Core Goal

Read v2 quant evidence and derived province data from the benchmark XLS source, extract target-province or comparable-province revenue structure, and provide weak evidence for project-scan revenue interpretation.

### Input Variables

```text
[目标省份]
[项目规模MW/MWh]
[benchmark xlsx路径]
[可研收益拆分]
[policy scan市场标签]
```

Default source:

```text
/Users/Shared/share/大储参考资料/各省独立储能收益汇总表2026.5.17.xls
```

### Must Read

- `grid-storage-quant-evidence.csv`
- `grid-storage-reference-data.json`
- `grid-storage-province-revenue-structure.md`
- `grid-storage-evidence-audit.md`

### Execution Flow

```text
定位目标省份
  *读取 province_benchmarks 和 quant evidence 中的省份记录*
-> 补充可比省份
  *目标省份缺失时选相邻或市场机制相近省份*
-> 提取收益结构
  *年收益、IRR、回收期、容量、现货、一次调频、二次调频、调峰等*
-> 检查多来源
  *同省存在 XLS benchmark 与 PDF training case 时输出多来源收益对照*
-> 写入项目提示
  *说明对本项目可研、政策扫描和运营兜底的提示价值*
```

### Outputs

```text
modules/policy/province_benchmark_reference.md
modules/policy/province_benchmark_data.json
modules/policy/province_benchmark_rows.csv
```

Output table:

```text
省份 | 典型规模 | 年收益水平 | 收益结构 | 主要收益项 | 数据来源/备注 | 置信度 | 对本项目提示
```

### Quality Rules

- benchmark is always `弱证据`.
- In `standard`, include the target province when present. If absent, include comparable provinces and state the comparability reason.
- Do not let benchmark numbers override official policy or project contracts.
- Preserve `source_hash`, `source_anchor`, XLS row/column, and `source_conflict` where available.
- If target province has XLS benchmark plus PDF/蒸馏稿 case model, output a 多来源收益对照 table in `province_benchmark_reference.md`.
- Major differences from feasibility assumptions must be passed to `feasibility-revenue-audit` and `report-fusion`.

## report-fusion

### Core Goal

Fuse deal structure, compliance, feasibility, policy, benchmark, grid access, operator, and credit modules into one Chinese `重点核验报告.md`. The report should be a due-diligence navigation document, not a module dump.

### Input Variables

```text
[deal_structure.json]
[project_asset_conditions.json]
[feasibility outputs]
[policy outputs]
[benchmark outputs]
[grid_access outputs]
[operator outputs]
[credit outputs]
[facts.jsonl]
[evidence_matrix.csv]
```

### Must Read

- `grid-storage-contract.md`
- `schemas.md`
- `grid-storage-prompts.md`
- every completed or partial module output listed in `dispatch_plan.json`

### Execution Flow

```text
读取模块状态
  *确认 completed、partial、blocked、failed、skipped*
-> 合并事实
  *以 facts.jsonl 和 evidence_matrix.csv 作为证据索引*
-> 写收益主线
  *把政策、benchmark、可研、接入、运营兜底统一到收益处理*
-> 写风险和补材料
  *只保留证据触发或具体缺口触发的事项*
-> 输出交付文件
  *后台无继续运行模块，partial_final 只表示结果不完整*
```

### Outputs

```text
重点核验报告.md
run_status.json
risk_register.csv
revenue_model.json
```

### Fusion Rules

- All key conclusions must carry nearby evidence indexes.
- Evidence links must be bidirectional and stable in Obsidian. Any body citation such as `[F-002](#f-002)` or `[E-014](#e-014)` must have exactly one matching evidence heading near the source index entry, for example `### F-002` or `### E-014`. Before delivery, scan the report for every `#f-` and `#e-` target and confirm that the corresponding heading exists. Do not rely on raw HTML anchors for evidence links.
- Policy rules must feed into Section 6 revenue treatment.
- Benchmark and PDF training values must appear as `弱证据`; when both exist for a province, include 多来源收益对照 and show `source_conflict`.
- Shared facilities must feed into revenue treatment, operator floor deductions, risk points, and material requests.
- Credit output must write a conclusion paragraph before tables.
- Risk rows must bind to evidence or a concrete missing material.
- Material requests only include items that change judgment.
- `partial_final` can be used only after every dispatched module has ended with `completed`, `failed`, `blocked_by_classification`, `blocked_by_missing_input`, or `skipped`.

### Required Report Hooks

- Section 4: use `data_vintage_table.csv` to show 可研怎么写、引用年份、现行口径、审查结论.
- Section 5: when `shared_facility_impact.csv` is non-empty, add `### 共用升压站/外送线路影响分析`.
- Section 6: use `revenue_assumption_table.csv` and `province_benchmark_reference.md`.
- Section 6.2: render a narrow `收益假设处理表主表` with columns `收益项 | 文件是否测算 | 文件口径 | 模型处理 | reference`. Use `✓` when the feasibility/report/model has a calculation and `-` when it has no calculation. Use column title `reference`, not `benchmark_reference`. Put long official-rule text, recalculation method, assumptions, and notes in short bullet details below the row. 宽表禁止: do not render all CSV columns into one Markdown table when the result creates unreadable wide columns.
- Section 8: cite official policy sources from `policy_source_index.csv`.
- Section 10: write specific risks with trigger basis, impact, and action. Mandatory practical leasing lenses are 运营合同相对性, 我司租赁债权, 运营方追索路径, 担保能力, 现金流传导链, and shared-facility/dispatch constraints when triggered by evidence. Each material row must follow `风险事实 -> 租赁债权影响 -> 可执行核验动作`.
- Section 11: list missing 15min price data, operating strategy, shared-facility documents, grid studies, or credit files only when they affect judgment.
