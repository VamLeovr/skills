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

`scripts/report_fusion.py` is the deterministic runner for this contract. It must emit `重点核验报告.md`, `modules/report_fusion/project_qa_checklist.md`, and `modules/report_fusion/project_qa_checklist.csv`, and it must keep Section 6.2, Section 10, QA links, report permissions, and evidence anchors stable.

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
```

## 0. 十分钟 Takeaway

Fixed three lines:

```text
项目画像：项目名称、地点、规模 MW/MWh、备案主体、接入电压等级、项目状态。
交易结构：项目公司/承租人、控股股东/担保人、EPC、设备供货方、运营方、运营兜底主体。
现金流：主要收益来源、运营兜底金额或收益下限、核心成本项、当前最关键核验点。
```

## 1. 文件读取情况

Only list files still unreadable after text extraction plus OCR/vision/page-image attempts, suspected duplicates, and suspected mixed-project files. Give full file names and reasons. Technical OCR fallback details stay in `processing_log.json`; customer-facing reports name missing structured fields or evidence gaps, not OCR as a customer action.

Apply the **Layer-aware Read Completeness Gate** from the main skill before writing this section. The report must use `read_completeness_matrix.csv` and `page_evidence_index.csv` to distinguish text-layer success from full-file completion.

Also consume `page_text_cache.jsonl`, `page_candidates.jsonl`, `vision_jobs.jsonl`, and `run_status.json.report_permissions`. Candidate selection follows the Deterministic Page Candidate Decision Table: `role_required_first_pages`, `blocking_field_keyword_hit`, `toc_target_section`, `image_dense_required_role`, `field_gap_expansion`, page-cache inputs, TOC neighbor expansion, second-round field-gap windows, Dedup key, Tie-Break Rules, Page Caps By Mode, and `skipped_budget` records. OCR route precedence must preserve `quicklook_render_plus_apple_vision`, `document_vision`, `model_vision`, `blocked_no_route`, `schema_version`, `source_hash`, `legacy_candidate=true`, and stale artifact handling from `references/schemas.md`.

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
数据类别 | 可研引用年份/期间 | 当前审查日期 | 时效判断 | 对项目判断的影响
```

Data categories: 新能源装机、负荷、电力供需、现货价格、调频/调峰政策、容量补偿、调度调用、设备价格.

Table 4:

```text
收益项 | 可研测算口径 | 当前政策/市场口径 | 差异 | 处理建议
```

Typical checks: historical 调峰 as main revenue in 山西, province-average spread in place of node or zone price, stale 2023/2024 data in a 2025 report, and outdated capacity compensation assumptions.

## 5. 接入系统、潮流与断面分析

This section comes from `grid_access`.

This section must consume `read_completeness_matrix.csv` and `page_evidence_index.csv` together with access reports and OCR/vision evidence. If access approval, access-system opinion, or one-line diagram files are `partial`, the section must not write strong absence claims about shared booster stations, shared outgoing lines, metering boundaries, or AGC/AVC independence.

Also consume `run_status.json.preflight_signals.shared_facility_signals`. These signals are early triggers from `scripts/ocr_preflight.py`; treat them as candidates that require project-file evidence before final wording, and use them to decide whether the shared-facility table and question list should appear.

Core table:

```text
项目 | 已定位信息 | 风控含义 | 证据索引
```

Items: 接入电压等级、接入节点、接入线路长度、接入方式、关键断面、典型运行方式、N-1 校核、短路电流、电压稳定、暂态稳定、电能质量、AGC/AVC 接入、限充/限放/限 AGC 情景.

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

If `grid_access.shared_facilities` is non-empty, or if OCR/vision/page evidence contains shared-facility signals, add:

```markdown
### 共用升压站/外送线路影响分析
```

Shared-facility signals include shared booster station, shared main transformer, shared busbar, shared outgoing line, shared metering gateway, shared control system, 光伏升压站, 既有升压站, 汇集站, or access wording showing that the project connects through another project facility.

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

Runtime outputs must include `modules/policy/storage_policy_data.json` and `modules/policy/policy_source_index.csv` when official policy scan results are available. `modules/policy/province_benchmark_data.json` is the runtime source for the multi-source revenue comparison table, and `same_province_xls_pdf_hit=true` makes the table mandatory in Section 6.1.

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

- 接入节点过去 1 年 15min 级别节点/分区电价数据。
- 运营方策略说明和历史回测。
- 接入系统审查意见、典型方式潮流计算、断面灵敏度、限充限放测算。
- 一次/二次调频测试或准入材料。
- 运维业绩、存量项目兜底承诺清单。
- 土地、自然资源、消防、环评/安评等缺口材料。
- 企业征信或个人征信结构化解析所需可读文件。

## Grid Storage Dispatch Matrix

| Module | Dispatch threshold | Expected outputs | Report section | Ready result means |
| :--- | :--- | :--- | :--- | :--- |
| `credit` | Found personal/corporate credit reports or guarantee/repayment responsibility materials | `credit_summary.md`, debt/guarantee CSVs | 9 | Debt and contingent liability totals can be quoted |
| `policy` | `project_type=grid_storage`, province confidence medium+ | `storage_policy_scan.md`, `storage_policy_data.json`, `policy_source_index.csv` | 8 | Current official-source rules and unresolved items are stated |
| `feasibility` | Found feasibility report, operation analysis report, access report, or model workbook | `feasibility_extract.md`, `data_vintage_table.csv`, `revenue_assumption_table.csv` | 4, 6 | Key feasibility assumptions and data vintage are extracted |
| `grid_access` | Found access approval, access system report, consumption analysis, power quality report, or feasibility access chapter | `access_extract.md`, `grid_access_facts.json`, `constraint_indicators.csv` | 5 | Access node, grid constraints, and missing technical indicators are stated |
| `operator` | Found operation agreement, entrusted operation agreement, operator intro, operation performance, or operation analysis report | `operator_contract_extract.md`, `operator_strength_scan.md`, `operator_obligation_table.csv` | 7 | Floor obligation, fee, settlement, deductions, and operator evidence are stated |
| `external_power_bill` | User provides external bill result directory or existing result files are detected | `imported_summary.md`, `source_pointer.json` | optional note | Imported result source and coverage are stated |
