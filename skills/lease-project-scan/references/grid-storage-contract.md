# Grid Storage Report Contract

Use this contract when `project_type=grid_storage`.

## Evidence Link Contract

Every material claim in the report should cite nearby evidence. Evidence IDs use display form `F-001` and `E-001`. Report files are read in Obsidian, so evidence targets must use Obsidian-compatible heading anchors.

Required format:

```markdown
项目接入静游智慧光伏升压站。[F-002](#f-002)

### F-002

接入系统方案意见，文件名、页码、关键摘录。
```

Before delivery, verify that every body citation such as `[F-002](#f-002)` or `[E-014](#e-014)` has a matching evidence heading such as `### F-002` or `### E-014` in the evidence index. Broken anchors are delivery-blocking defects. Do not rely on raw HTML anchors for evidence links because Obsidian may not resolve them consistently.

## Required Sections

```text
0. 十分钟 Takeaway
1. 文件读取情况
2. 交易主体与关系
3. 项目资产与合规建设条件
4. 可研报告核心提取与时效性校验
5. 接入系统、潮流与断面分析
6. 收益模式与测算复核
7. 运营合同与现金流兜底
8. 省级政策与市场机制扫描
9. 担保、征信与主体实力
10. 风险提示与待核验项
11. 补材料清单
12. 项目级访谈 QA 与补材料清单
```

## Standard Report Inputs

For `standard` and `deep`, consume these business artifacts before report fusion:

```text
facts.jsonl
evidence_matrix.csv
risk_register.csv
cashflow_terms.json
revenue_model.json
source_reading_notes.md
source_reading_manifest.json
source_excerpt_index.jsonl
modules/feasibility/feasibility_extract.md
modules/feasibility/data_vintage_table.csv
modules/feasibility/revenue_assumption_table.csv
modules/grid_access/grid_access_facts.json
modules/grid_access/constraint_indicators.csv
modules/grid_access/shared_facility_impact.csv
modules/grid_access/c1_support_assessment.json
modules/grid_access/c1_scenario_matrix.csv
modules/grid_access/c1_summary.md
modules/policy/province_benchmark_reference.md
modules/policy/storage_policy_data.json
modules/policy/policy_source_index.csv
modules/operator/operator_contract_extract.md
modules/operator/operator_obligation_table.csv
modules/credit/credit_summary.md
```

The business extraction artifacts are the report skeleton. OCR/vision artifacts are reading-permission inputs: use `file_index.jsonl`, `read_completeness_matrix.csv`, `vision_jobs.jsonl`, `page_evidence_index.csv`, and `run_status.json.report_permissions` to scope claims, then use the business artifacts to write project facts, revenue treatment, risk actions, and QA.

For compatibility with older instructions, `source_reading_notes.md` is also referred to as source reading notes.

## 0. 十分钟 Takeaway

Fixed three lines:

```text
项目画像：项目名称、地点、规模 MW/MWh、备案主体、接入电压等级、项目状态。
交易结构：项目公司/承租人、控股股东/担保人、EPC、设备供货方、运营方、运营兜底主体。
现金流：主要收益来源、运营兜底金额或收益下限、核心成本项、当前最关键核验点。
```

When C1 artifacts exist, append up to three decision-ranked scenario cards under the fixed lines. Render each card as a vertical key-value panel. Each card presents the monitoring object, baseline, `满放` and `满充` results in the readable form `实际监测值 / 允许限值`, then states the action-induced change, charge-power boundary, SOC consequence, revenue-model impact, concrete engineering judgment, and evidence. The card may be backed by multiple unmerged C1 rows. Cards rank explicit restriction/exceedance/boundary, material source conflict, smallest headroom/highest utilization, and evidenced operating or revenue effects. Partial coverage uses `highest observed within covered rows` internally and writes `场景覆盖为部分覆盖` in the customer-facing report; complete coverage permits `most adverse`.

The Takeaway card is a presentation layer over A and C1. It contains the decision implication and the next verification item. Static engineering scenarios do not become annual revenue or repayment conclusions without duration, frequency, dispatch, settlement, price, and financial-model evidence.

The v2 Takeaway also carries three business-control lines after the fixed profile, structure, and cashflow lines: `当前交付结论`, `关键阻断`, and `下一步动作`. These lines make the report usable in an approval discussion by naming the current conclusion, the highest-priority blockers, the responsible party, and the immediate verification action before the detailed C1 cards.

## 1. 文件读取情况

Only list files still unreadable after text extraction plus OCR/vision/page-image attempts, suspected duplicates, and suspected mixed-project files. Give full file names and reasons. Technical OCR fallback details stay in `processing_log.json`; customer-facing reports name missing structured fields or evidence gaps, not OCR as a customer action.

Apply the **Layer-aware Read Completeness Gate** from the main skill before writing this section. The report must use `read_completeness_matrix.csv` and `page_evidence_index.csv` to distinguish text-layer success from full-file completion.

Keep the customer-facing reading summary separate from the technical queue. Show the core source-reading manifest as one row per critical source package with `主体已读`、`字段级部分` or `未闭合`, confirmed business fields, remaining fields, and impact on the report. Summarize matrix and vision-job counts in a separate technical-ledger note; do not expand every technical partial record into the customer-facing table.

Also consume `page_candidates.jsonl`, `vision_jobs.jsonl`, and `run_status.json.report_permissions`. Candidate selection follows the Deterministic Page Candidate Decision Table: `role_required_first_pages`, `blocking_field_keyword_hit`, `toc_target_section`, `image_dense_required_role`, `field_gap_expansion`, Dedup key, Tie-Break Rules, and Page Caps By Mode. OCR route precedence must preserve `quicklook_render_plus_apple_vision`, `document_vision`, `model_vision`, `blocked_no_route`, `schema_version`, `source_hash`, `legacy_candidate=true`, and stale artifact handling from `references/schemas.md`.

The **Report Permission Evaluator** controls wording. Use `strong_claims_allowed`, `positive_claims_only`, `scoped_claims_required`, or `technical_failure_only` exactly as emitted by the runtime artifacts.

For `grid_storage`, these document classes are critical: 合规文件包、备案/纳规材料、接入批复/电网回复意见、接入系统方案意见、一次接线图、可研报告、运营合同、土地/产权材料、征信/担保材料. If any critical file has `page_image_status=required|pending|partial` or `read_completeness=partial`, the status header must use `partial_final` unless the affected module result is otherwise scoped as incomplete.

Do not list ordinary text-layer fallback events in the customer-facing section. If a critical field remains missing after attempted reading, name the missing structured field, such as `接入系统意见中的升压站/送出线路字段未闭合`, `运营兜底扣减事项未结构化`, or `土地权利人字段未闭合`.

### Negative-claim guard

Strong absence claims require the relevant document class to have `read_completeness=complete`. This applies to claims including `未定位共用升压站`, `未定位共用送出线路`, `未见接入意见`, `未见运营兜底条款`, and `未见产权文件`.

When the access image layer is incomplete, mark the internal state as `access_image_layer=partial` and use scoped wording:

```text
已读文本层暂未定位；图像层/附件页尚未完整结构化，需以 OCR/视觉结果复核。
```

## 2. 交易主体与关系

Use table columns:

```text
角色 | 法人或自然人全称 | 备注
```

Roles to consider: 项目公司/承租人、控股股东、实际控制人、保证人、EPC、设备供货方、运营方、运营兜底主体、土地权利人/出租方、项目备案主体、电网接入相对方.

## 3. 项目资产与合规建设条件

Use table columns:

```text
类别 | 详细介绍 | 备注
```

Required categories and fields:

| 类别 | 必抽字段 |
| :--- | :--- |
| 备案证 | 项目名称、备案主体、备案编号、备案时间、建设地点、建设规模、总投资 |
| 纳规/入库/建设计划 | 文件名称、发文机关、项目名称、纳入规模、批次、有效期限 |
| 接入批复/电网回复意见 | 发文主体、接入容量、电压等级、接入点、线路长度、批复时间、有效期、前置条件 |
| 可研 | 出具机构、版本日期、建设规模、技术路线、总投资、收益模式、引用数据年份 |
| 接入系统报告 | 一次/二次/通信/消纳/电能质量报告名称、出具机构、日期、核心结论 |
| 土地/场地 | 证号、权利人、坐落、用途、面积、期限、取得方式、抵押或限制 |
| 自然资源/规划 | 文件名称、主管机关、用地性质、规划条件、限制条件 |
| 消防/安评/环评/水保 | 文件名称、主管机关、结论、缺口 |
| EPC/建设文件 | EPC 方、合同金额、建设范围、工期、付款节点、设备范围 |
| 设备文件 | 电芯、PCS、EMS、变压器、消防系统、质保条款、性能指标 |

Split multiple certificates, land parcels, replies, or access reports into separate rows.

## 4. 可研报告核心提取与时效性校验

This section comes from `feasibility`.

Table 1:

```text
文件全名 | 出具机构 | 版本/日期 | 项目规模 | 总投资 | 证据索引
```

Table 2:

```text
主题 | 可研表述 | 抽取结论 | 备注
```

Themes: 站址与建设条件、接入节点、接入方式、线路长度、技术路线、MW/MWh、充放电时长、设备构成、消防、并网系统、建设周期、投资构成、收益模式和测算口径.

Table 3:

```text
数据类别 | 可研怎么写 | 引用年份/期间 | 现行口径 | 审查结论 | 证据索引
```

Data categories: 新能源装机、负荷、电力供需、现货价格、调频/调峰政策、容量补偿、调度调用、设备价格.

Table 4:

```text
收益项 | 可研测算口径 | 当前政策/市场口径 | 差异 | 处理建议
```

Typical checks: historical 调峰 as main revenue in 山西, province-average spread in place of node or zone price, stale 2023/2024 data in a 2025 report, and outdated capacity compensation assumptions.

For the 惠来/广东 floor regression, Section 4 must preserve the key feasibility facts when present: 中国能源建设集团广东省电力设计研究院有限公司, 200MW/400MWh, 接入 220kV 陂美站, 新建线路约 0.5km, 葵潭农场光伏, 调频、调峰、租赁、电能量交易, and the need to compare feasibility assumptions against 广东 benchmark, 南方调频细则, and 运营合同保底.

## 5. 接入系统、潮流与断面分析

This section comes from `grid_access`.

This section must consume `read_completeness_matrix.csv` and `page_evidence_index.csv` together with access reports and OCR/vision evidence. If access approval, access-system opinion, or one-line diagram files are `partial`, the section must not write strong absence claims about shared booster stations, shared outgoing lines, metering boundaries, or AGC/AVC independence.

Also consume `run_status.json.preflight_signals.shared_facility_signals`. These signals are early triggers from `scripts/ocr_preflight.py`; treat them as candidates that require project-file evidence before final wording, and use them to decide whether the shared-facility table and question list should appear.

Core table:

```text
项目 | 已定位信息 | 风控含义 | 证据索引
```

Items: 接入电压等级、批复接入方案、推荐接入方案、备选方案、近区新能源、升压站/主变/接线方式、接入节点、接入线路长度、接入方式、关键断面、典型运行方式、N-1/断面、N-1 校核、短路/稳定、短路电流、电压稳定、暂态稳定、电能质量、AGC/AVC 接入、调度接入、计量关口、限充/限放/限 AGC 情景.

Use this interpretation path:

```text
物理约束
  *线路、主变、母线、电压、短路容量、稳定极限*
-> 调度约束
  *限充、限放、AGC上下限、SOC预留、检修方式*
-> 市场约束
  *现货安全约束出清、辅助服务安全校核、备用可交付性*
-> 收益约束
  *价差、出清功率、调用小时、调频里程、考核成本*
```

If PTDF、断面裕度、限充限放小时、节点电价 are absent, write `未在已读文件中定位` and add the corresponding material request.

### A/B/C1 access-analysis contract

The access workflow follows:

```text
A预分析 *形成供电片区—接入节点—监测对象—断面—场景—证据的结构化事实*
-> C1定量面板 *检查 medium 门槛并复算报告披露的潮流/负荷、限值、余量和比较差*
-> A终分析 *分开报告事实、C1计算、工程推导、运行含义、收益接口和可选偿债影响*
-> B Takeaway *将高决策价值约束压缩成场景卡片*
```

`C1` is supported within declared coverage when a selected comparison set satisfies all seven medium gates: positive limit, complete scenario identity, comparable operating points, explicit action labels, compatible units, traceable evidence, and material flow/capacity plus comparison outputs. `support_status`, `coverage_status`, and `reconciliation_status` answer three separate questions: whether rows can be recalculated, how broad the scenario inventory is, and whether material source claims agree.

The customer-facing Markdown layer maps machine fields to Chinese labels. It must keep internal keys such as `station_transformer_balance`, `near_area_power_flow`, `summer_peak`, `monitored_value_mw`, and `storage_power_mw` inside structured artifacts only. The Takeaway and Section 5 use labels such as `站内主变负荷约束`, `近区潮流断面`, `夏大`, `监测值`, and `储能动作`. The C1 Markdown panel uses one vertical panel per scenario, with action columns named `基准工况`, `满放`, and `满充`; a wide row-per-action table remains available in CSV for machine use.

### C1 artifacts and physical status

The normalized A input is `modules/grid_access/grid_access_facts.json` with `scenario_inventory`, `scenario_rows`, source-native fields, evidence locators, narrative claims, and source conflicts. The C1 post-processor writes:

```text
c1_support_assessment.json *support/coverage/reconciliation status, gates, exclusions and conflicts*
-> c1_scenario_matrix.csv *one unmerged row per scenario, monitored object and storage action*
-> c1_summary.md *supported scope, observed extremes, endpoint/baseline comparisons and gaps*
```

For thermal-flow or station-load rows with a positive comparable MW limit:

```text
calculated_utilization_pct = abs(monitored_value_mw) / limit_mw * 100 *复算利用率*
headroom_mw = limit_mw - abs(monitored_value_mw) *物理余量*
```

The source display and recalculated utilization remain separate. `1329MW/1330MW` is `通过，有1MW余量` with a rounded source display of `100%`. `触及边界` uses raw equality within half the displayed source resolution; `超限` uses negative headroom beyond that tolerance. Report restricted power remains action- and scenario-specific. A signed negative constraint margin is normalized only when the source semantics explicitly state that negative means restricted.

Endpoint ordering compares equal-magnitude charge/discharge actions on the same scenario and monitored object. Individual charge or discharge effects use a same-scenario baseline. The endpoint difference includes the tested storage-action swing and does not become a per-action increment or annual revenue assumption.

Section 5 must preserve the full C1 data in a readable vertical scenario panel and retain the row-level matrix in `c1_scenario_matrix.csv` with source table/figure locator, PDF page, printed page, constraint layer, analysis method, source semantics, and source conflicts. The A layer must include a scenario reasoning block with baseline, full discharge, full charge, relative changes, limit/headroom, and a concrete conclusion for every supported scenario. It must then explain how the measured change alters the executable charge/discharge boundary, how that boundary changes the SOC recovery window, and which exact time-series fields enter annualization. It also records section role, storage-action fit, operating evidence, revenue interfaces, and missing duration/frequency/dispatch/settlement/price inputs.

If `grid_access.shared_facilities` is non-empty, or if OCR/vision/page evidence contains shared-facility signals, add:

```markdown
### 共用升压站/外送线路影响分析
```

Shared-facility signals include shared booster station, shared main transformer, shared busbar, shared outgoing line, shared metering gateway, shared control system, 光伏升压站, 既有升压站, 汇集站, or access wording showing that the project connects through another project facility.

For the 惠来/广东 floor regression, the shared-facility and power-flow gate must preserve these access facts when present: 广电办函〔2026〕61号, 220kV 陂美站, 新建 1 回 220kV 线路, 陂美站扩建 1 个 220kV 出线间隔, 方案 1 新建线路约 0.5km, 方案 2 接入滨海站约 22.6km, 方案 3 解口 220kV 陂美-栗源光伏线路约 2x1.5km, 近区新能源, 葵潭农场光伏, 盘陂线 N-1, 盘竹线 N-1, 103%-108% 过载风险, 短路/稳定, and 电能质量.

The shared-facility analysis must use table columns:

```text
共用事项 | 文件定位事实 | 可能影响 | 当前判断 | 需追问/补材料 | 证据索引
```

`可能影响` must cite this project's actual facts, such as project scale, access voltage, province revenue model, feasibility revenue items, operation floor deductions, policy scan result, node/zone price evidence, or limit-charge/limit-discharge history.

## 6. 收益模式与测算复核

Integrate feasibility, operating reports, model workbooks, policy scan, and operator contract.

Revenue table:

```text
收益项 | 文件测算值 | 政策依据 | 实现条件 | 主要敏感变量 | 核验结论
```

Revenue items: 现货套利、中长期交易价差、调峰/保供、一次调频、二次调频、备用、爬坡、容量补偿/容量电费、容量租赁、政策补贴/奖励、运营兜底差额补足.

### 6.1 多来源收益对照表

Use `modules/policy/province_benchmark_reference.md`, `modules/policy/province_benchmark_data.json`, and `grid-storage-reference-data.json`.

Required columns:

```text
参考来源 | 规模口径 | 总收益 | 收益结构 | 对本项目提示
```

For 广东/惠来, preserve available floor facts from Quant Evidence V2 and reference pack: 100MW/200MWh, 4,700 万元/年, 二次调频 3,800 万, 容量电费 900 万, 100 元/kW·年, 200 元/kW·年, 南方调频细则, and 运营合同 5,500 万元/年保障基准.

Cost table:

```text
成本项 | 文件测算值 | 合同依据 | 是否进入现金流测算 | 备注
```

Cost items: 充电成本、交易服务费、偏差考核、运维费、保险、税费、土地租金、并网/接入改造、电池衰减和更换、运营服务费、性能考核扣减.

### 6.2 收益假设处理表

Use `revenue_assumption_table.csv`, but render it as a readable narrow table in the main report.

收益假设处理表主表:

```text
收益项 | 文件是否测算 | 文件口径 | 模型处理 | reference
```

Formatting rules:

- `文件是否测算`: use `✓` for calculated assumptions and `-` for missing assumptions.
- `模型处理`: use only `保留`, `折减`, `剔除`, `待材料回测`, `暂无法判断`; in customer-facing report, write `无法判断` when the underlying module used `暂无法判断`.
- `reference`: preserve the short evidence pointer, such as `[F-021](#f-021)` or `XLS benchmark / PDF case`.
- Put long official policy rules, recalculation method, required data, and notes below the main table as compact bullets grouped by revenue item.
- 宽表禁止: do not render `current_policy_rule`, `benchmark_reference`, `recalculation_method`, `evidence_ids`, and `notes` as separate Markdown columns in the main report when they create unreadable column widths.

## 7. 运营合同与现金流兜底

This section comes from `operator`.

Contract table:

```text
事项 | 合同约定 | 对现金流的影响 | 证据索引
```

Items: 合作期限、运营方、运营兜底主体、兜底金额、兜底计算周期、差额补足公式、运营费用、结算周期、数据确认方式、扣减事项、付款路径、违约责任、解除条件、是否覆盖政策变化、限电、调度限制、设备故障.

Operator strength table:

```text
维度 | 文件内资料 | 公开检索结果 | 判断
```

Dimensions: 已运营项目规模、同类项目收益样本、调频/现货策略能力、调度和交易团队、运维资质、历史履约情况、存量兜底承诺规模、母公司或股东支持.

If the operator gives floor commitments to multiple projects, flag 兜底承诺的组合敞口, cashflow pressure transmission, and single-project event impact on overall performance capacity.

## 8. 省级政策与市场机制扫描

This section comes from `policy`. In `standard` and `deep`, run current official-source search unless the user disables external search. Local research packs are hints only.

Use source layering in the main policy table:

```text
政策方向 | 现行规则/检索结论 | 适用项目/收益项 | 文件全称及文号 | 发文机关 | 发布时间 | 链接/来源 | 来源等级 | 证据索引
```

`来源等级` values:

```text
official_current
official_historical
project_file
local_reference_pack
weak_benchmark
pending_official
unverified
```

If official web/search is unavailable, write `policy_official_search_status=blocked_or_partial` in the module output and mark official-current conclusions as partial. Project files can support project applicability; they do not replace current official market rules. Weak benchmark values must be labeled `weak_benchmark`.

Before writing this section for `grid_storage`, consult the distilled reference pack:

| Mode | Reference-pack action |
| :--- | :--- |
| `quick_takeaway` | Use `grid-storage-reference-pack.md` and `grid-storage-domain-reference.md` to frame the province's likely revenue channels and obvious gaps. |
| `standard` | Use the province card, v2 `grid-storage-quant-evidence.csv`, `grid-storage-reference-data.json`, and `grid-storage-province-revenue-structure.md`; cite any benchmark as `参考资料提示` or `弱证据`; run official policy search to calibrate it; when the same province has XLS benchmark plus PDF/蒸馏稿 case model, output a multi-source revenue comparison table. |
| `deep` | For conflicts between feasibility, official policy, and reference-pack numbers, trace to the PDF page, XLS row/column, or distilled-reference anchor and classify the feasibility assumption as `保留/剔除/折减/需回测`. |

If the province is absent from the reference pack, write that the pack has no reusable province benchmark and rely on current official policy, project materials, contracts, and price data.

Policy scan directions:

| 方向 | 需定位内容 |
| :--- | :--- |
| 容量补偿/容量电费 | 补偿对象、补偿标准、执行期限、准入条件、结算主体 |
| 现货市场 | 日前/日内/实时规则、储能主体身份、充放电报价、结算周期、偏差考核 |
| 中长期交易 | 储能参与方式、合约限制、偏差责任 |
| 辅助服务 | 一次调频、二次调频、调峰、备用、爬坡、黑启动等规则和价格机制 |
| 独储专项政策 | 建设计划、入库、示范项目、补贴奖励、调用机制 |
| 并网调度 | AGC/AVC、并网测试、调度协议、SOC 管理要求 |
| 新能源装机结构 | 风光装机、负荷特征、外送通道、弃风弃光、调峰压力 |
| 省级收益模式 | 调频主导、调峰/现货主导、混合型、市场尚早，以及证据置信度 |

Each key policy must show full title, document number, issuer, publish date, and official link. Missing rules use `未检索到` or `未明确规定`.

For 惠来/广东, Section 8 should distinguish 南方区域调频辅助服务市场交易实施细则（2025年版）, 广东容量电价/电费补偿正式文件状态, 现货优先出清/报量报价变化, 广东省 2025 年第二批新型储能建设计划, and 广电办函〔2026〕61号 by source layer.

## 9. 担保、征信与主体实力

Use existing credit analyzer logic and add an enterprise summary:

```text
主体 | 报告类型 | 报告日期 | 直接债务余额 | 或有负债余额 | 逾期/关注 | 备注
```

Write a short credit conclusion before tables. Separate direct debt from contingent liabilities.

Guarantee arrangement table:

```text
担保主体 | 担保方式 | 担保范围 | 担保金额/上限 | 保证期间 | 触发条件 | 文件来源 | 证据索引
```

Derive proposed guarantors from folder names, shareholder materials, credit reports, asset materials, guarantee folders, and credit-approval materials.

After the credit and guarantee tables, write a 第二还款来源判断 covering 项目公司自身信用, 担保主体信用, 运营兜底主体履约能力, 股东支持或资产抵质押, and 需补资料. Do not stop at an OCR or pdftotext table: the section must explain 担保能力, guarantee enforceability, operating floor support, and how a revenue shortfall transmits to the leasing debt.

For 惠来/广东, preserve these credit-analysis points when present: 蔚能（惠来）征信干净但项目公司自身信用弱, 蔚蓝（揭阳）作为担保资料主体需要资产负债和完整征信判断, 远景能源是运营兜底主体, and 远景担保责任 must be distinguished from operation-service breach liability. Request 远景征信、存量保底承诺清单、历史赔付记录 when missing.

## 10. 风险提示与待核验项

Use table columns:

```text
序号 | 风险点 | 触发依据 | 影响 | 建议核验动作
```

Risk categories: 可研数据时效、收益测算口径、接入节点和断面、调频/现货政策适用、运营兜底履约能力、土地和规划合规、设备性能和质保、交易主体信用和或有负债、缺少 15min 节点电价数据、缺少运营策略或收益回测.

This section must be practical for a financial leasing approval discussion. Each material risk should follow:

```text
风险事实 -> 租赁债权影响 -> 可执行核验动作
```

Mandatory practical lenses:

- 运营合同相对性: identify whether the operation agreement is two-party or multi-party, whether the leasing company is a contract party or beneficiary, and whether the floor commitment can be enforced directly by the leasing company.
- 我司租赁债权: explain how project revenue shortfall transmits to lessee rent payment, debt service coverage, account control, or repayment waterfall.
- 运营方追索路径: distinguish claims against lessee, operator, guarantor, EPC, equipment supplier, and shared-facility owner; identify missing direct-payment, assignment, third-party beneficiary, guarantee, or commitment-letter arrangements.
- 担保能力: analyze guarantor credit, assets, liquidity, debt balance, contingent liabilities, pledge/mortgage availability, and enforceability limits.
- 现金流传导链: connect policy revenue, dispatch call, node price, operation floor, deduction clauses, lessee rent, guarantee activation, and collection route.
- 共用升压站/外送线路: when triggered, analyze capacity constraints, metering boundary, fault responsibility, dispatch independence, and whether operation-floor deductions apply.

Examples of risk wording:

```text
运营合同为承租人与运营方两方结构，已读文件未显示我司成为运营合同当事人、受益人或直接收款权人。[F-031](#f-031)
租赁债权影响：运营方兜底承诺对项目公司收益有支持作用，但我司对运营方的直接追索路径需要通过补充承诺函、收益权转让、监管账户或三方协议闭合。
核验动作：要求运营方向我司出具兜底差额补足承诺/确认函，明确触发条件、付款路径、扣减事项、争议解决和我司直接主张权。
```

```text
担保主体征信显示直接债务和或有负债较高，且当前资料未形成可执行抵质押资产清单。[F-041](#f-041)
租赁债权影响：项目收益低于测算或运营兜底迟延时，保证人代偿能力和代偿速度会成为租金回收的第二还款来源约束。
核验动作：补充保证人资产负债、主要资产权属、抵质押状态、对外担保清单和银行流水；必要时增加资产抵质押或实控人连带责任。
```

## 11. 补材料清单

Only list materials that affect current judgment:

The customer-facing table uses `优先级 | 对象/资料包 | 必问问题 | 已有依据 | 影响的判断 | 期望拿到的材料/回答`. Keep the stable `request_key` and full source-file list in the CSV/context artifacts; use the package label and a short evidence-backed basis in Markdown.

- 接入节点过去 1 年 15min 级别节点/分区电价数据。
- 运营方策略说明和历史回测。
- 接入系统审查意见、典型方式潮流计算、断面灵敏度、限充限放测算。
- 一次/二次调频测试或准入材料。
- 运维业绩、存量项目兜底承诺清单。
- 土地、自然资源、消防、环评/安评等缺口材料。
- 企业征信或个人征信结构化解析所需可读文件。

## 12. 项目级访谈 QA 与补材料清单

Write interview questions as project-specific QA, grouped by counterparty when possible. Each question must connect a located fact or evidence gap to a decision need.

Keep the technical reading queue and the customer-facing QA list separate. `read_completeness_matrix.csv` retains file-level gaps and `vision_jobs.jsonl` retains page/route tasks. Report fusion writes `modules/report_fusion/project_qa_generation_summary.json` and a business-facing `project_qa_checklist.md/csv`; the latter merges multiple fields from one file and groups related files into a business package. The summary and report disclose four numbers where available: raw technical records, unique technical work items after source-file deduplication, duplicate records across the two ledgers, and business QA count. This makes the reason for a large technical figure auditable without presenting it as a customer-question count.

Required groups:

- 业主/项目公司: 项目状态、备案/纳规、土地/产权、建设计划、融资租赁还款来源。
- 电网/接入单位: 接入节点、共用升压站/送出线路、计量关口、AGC/AVC、断面约束、限充限放。
- 运营方: 运营兜底金额、差额补足公式、扣减/免责、调度策略、历史回测、存量兜底承诺。
- 政策/交易侧: 现货、辅助服务、容量补偿、中长期交易、节点或分区电价数据。
- 担保/征信侧: 直接债务、或有负债、资产抵质押、保证责任范围、付款路径。

Use table columns:

```text
对象 | 必问问题 | 已有依据 | 影响的判断 | 期望拿到的材料/回答
```

## Grid Storage Dispatch Matrix

| Module | Dispatch threshold | Expected outputs | Report section | Ready result means |
| :--- | :--- | :--- | :--- | :--- |
| `credit` | Found personal/corporate credit reports or guarantee/repayment responsibility materials | `credit_summary.md`, debt/guarantee CSVs | 9 | Debt and contingent liability totals can be quoted |
| `policy` | `project_type=grid_storage`, province confidence medium+ | `storage_policy_scan.md`, `storage_policy_data.json`, `policy_source_index.csv` | 8 | Current official-source rules and unresolved items are stated |
| `feasibility` | Found feasibility report, operation analysis report, access report, or model workbook | `feasibility_extract.md`, `data_vintage_table.csv`, `revenue_assumption_table.csv` | 4, 6 | Key feasibility assumptions and data vintage are extracted |
| `grid_access` | Found access approval, access system report, consumption analysis, power quality report, or feasibility access chapter | `access_extract.md`, `grid_access_facts.json`, `constraint_indicators.csv` | 5 | Access node, grid constraints, and missing technical indicators are stated |
| `operator` | Found operation agreement, entrusted operation agreement, operator intro, operation performance, or operation analysis report | `operator_contract_extract.md`, `operator_strength_scan.md`, `operator_obligation_table.csv` | 7 | Floor obligation, fee, settlement, deductions, and operator evidence are stated |
| `external_power_bill` | User provides external bill result directory or existing result files are detected | `imported_summary.md`, `source_pointer.json` | optional note | Imported result source and coverage are stated |

## Report fusion v2 runtime seam

The report layer loads a versioned context before rendering:

```text
load_fusion_context(run_dir, project_name) -> FusionContextResult
render_report(context) -> ReportArtifact
```

`report_fusion_context.py` owns legacy adapters, canonical fact resolution,
source priority, conflict/quarantine state, claim permission, evidence
registration, and C1 freshness. `report_fusion_sections.py` is a pure
renderer for sections 0-12. `report_fusion.py` remains the CLI and persistence
boundary for `--run` and `--project-name`.

The C1 status tuple remains separate across support, coverage,
reconciliation, and freshness. Supported rows with partial coverage or source
conflicts can appear at row level with both candidates and a clarification
request. Project-level adverse, revenue, and repayment conclusions require a
fresh, complete, reconciled comparison set. Every body, risk, and QA citation
resolves through the canonical evidence registry; module-local IDs remain
aliases.
