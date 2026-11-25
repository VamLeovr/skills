---
name: lease-project-scan
description: Scan already-unzipped China financial leasing project folders into a Chinese takeaway report and structured evidence pack. Use when the user provides a local project folder, 租赁项目资料, 尽调材料, or asks for 项目结构梳理, 重点核验报告, 十分钟 Takeaway, 承租人/担保/EPC/备案/接入/征信/政策 analysis for commercial PV, distributed PV, 工商业光伏, grid storage, 电网侧独立储能, 共享储能, 大储, or onshore/offshore wind projects.
---

# Lease Project Scan

Produce a Chinese, evidence-linked `重点核验报告.md` from an already-unzipped project folder. Treat source files as read-only. The complete report contracts cover `commercial_pv`, `grid_storage`, and `wind_power` (onshore centralized wind is the implemented subtype); `commercial_storage` and `heavy_truck_charging` produce an intake note until their contracts are added.

## Inputs And Outputs

- Resolve 共享盘/share paths as `/Users/Shared/share`.
- Create outputs under the input folder by default: `_takeaway/YYYYMMDD-HHMM/`.
- Use a unique timestamped run directory; append `-02`, `-03` for same-minute reruns.
- Do not modify, move, rename, or delete source files.

Output tree:

```text
_takeaway/YYYYMMDD-HHMM/
  重点核验报告.md
  run_status.json
  dispatch_plan.json
  module_candidates.json
  processing_log.json
  ocr_capability_registry.json
  ocr_registry_snapshot.json
  quick_probe_result.json
  file_index.jsonl
  read_completeness_matrix.csv
  vision_jobs.jsonl
  page_evidence_index.csv
  source_reading_notes.md
  source_reading_manifest.json
  source_excerpt_index.jsonl
  evidence_matrix.csv
  facts.jsonl
  deal_structure.json
  project_asset_conditions.json
  cashflow_terms.json
  revenue_model.json
  risk_register.csv
  modules/
    credit/
    policy/
    feasibility/
    grid_access/
      c1_support_assessment.json
      c1_scenario_matrix.csv
      c1_summary.md
    operator/
    external_power_bill/
    report_fusion/
      project_qa_checklist.md
      project_qa_checklist.csv
      project_qa_generation_summary.json
```

Create module directories only when the module is dispatched or an external result is imported.

## Run Modes

Choose the run mode from the request and folder complexity. Do not ask the user to choose during ordinary scans.

| Mode | Trigger | Delivery target | Output expectation |
|---|---|---:|---|
| `quick_takeaway` | User asks 十分钟/快扫/先看/preview | 10 minutes | Core report with finished fast modules and explicit partial states |
| `standard` | Default | First usable report by 10 minutes, then one final update inside the active turn | Full contract sections with completed modules merged |
| `deep` | User asks 跑完/完整复核/深度, or prior run has conflicts | No preview deadline | Expanded evidence, conflict review, and complete module attempts |

No module should remain running after the assistant sends the final user response. Before final response, every dispatched module must be `completed`, `failed`, `blocked_by_classification`, `blocked_by_missing_input`, or `skipped`. A result can be `ready`, `partial`, `failed`, `blocked_by_classification`, `blocked_by_missing_input`, or `skipped`.

## Workflow

### 1. Build File Index

Recursively index file names, paths, extensions, parent-folder semantics, sizes, modified times, rough page/image counts, and obvious duplicate or mixed-project candidates.

Read the **machine-level OCR healthcheck cache** before OCR planning. The canonical cache path is `/Users/vamlevord/.codex/ocr/ocr_capability_registry.json`; copy the registry snapshot into the run directory as `ocr_capability_registry.json` and `ocr_registry_snapshot.json`, then write the run-local quick probe to `quick_probe_result.json`.

Machine-level OCR healthcheck is executable through `ocr-scan` or directly through `scripts/ocr_healthcheck.py`:

```bash
python3 scripts/ocr_healthcheck.py --mode full --write /Users/vamlevord/.codex/ocr/ocr_capability_registry.json
python3 scripts/ocr_healthcheck.py --mode quick --registry /Users/vamlevord/.codex/ocr/ocr_capability_registry.json --print-json
```

Scheduled drift checks should use the same full healthcheck path:

```bash
scripts/ocr_scheduled_scan.sh /Users/vamlevord/.codex/ocr/ocr_capability_registry.json
```

Do not run a full OCR toolkit inventory at the start of every project scan. A full healthcheck is an independent maintenance action. Run it only when the registry is missing, explicitly requested, older than 30 days, or when a cached OCR route repeatedly fails. During ordinary project scans, perform only a quick freshness probe that should finish within a few seconds: verify that the cached executable paths or environments still exist, record `registry_cache_status`, and keep going. If the registry is older than 7 days but still present, mark `quick_probe=stale_warning` and continue unless the requested OCR route fails.

Apply the **Layer-aware Read Completeness Gate** before project-type classification or professional module dispatch. `text_layer_success != file_read_complete`: text extraction success only proves that the text layer was read. A file is complete only after required text layer, page image layer, embedded image layer, scan pages, and attachment-like pages have reached a terminal state.

Write these reading artifacts:

```text
ocr_capability_registry.json
ocr_registry_snapshot.json
quick_probe_result.json
file_index.jsonl
read_completeness_matrix.csv
read_completeness_matrix.meta.json
page_candidates.jsonl
vision_jobs.jsonl
page_evidence_index.csv
```

Each `file_index.jsonl` record must include:

```text
text_layer_status
page_image_status
embedded_image_count
page_count
mixed_layer_suspicion
critical_doc_class
read_completeness
critical_fields_expected
critical_fields_found
critical_fields_missing
report_permission
```

`page_candidates.jsonl` is generated by a **Deterministic Page Candidate Decision Table** before `vision_jobs.jsonl`. Candidate sources are fixed: `role_required_first_pages`, `blocking_field_keyword_hit`, `toc_target_section`, `image_dense_required_role`, `attachment_or_figure_page`, `signature_or_stamp_page`, `field_gap_expansion`, and regression signals. Dedup key is `file_id + page_no + normalized_target_fields`; Tie-Break Rules are priority, score, source rank, blocking field count, document role rank, page number, then source path. Page Caps By Mode are `quick_takeaway=30 hard`, `standard=120 hard`, and `deep=runtime-driven`.

Route selection uses route precedence from the cached registry. WPS mixed-layer access files default to `quicklook_render_plus_apple_vision` with `document_vision` and `model_vision` fallback. Certificate images default to Apple Vision, single-line diagrams default to model vision, and unavailable routes are recorded as `blocked_no_route`.

Schema compatibility is conservative. Artifacts carry `schema_version` and `source_hash`; missing old fields are mapped to safe defaults, old `vision_jobs.jsonl` rows become `legacy_candidate=true`, and stale artifacts are regenerated when source hash, schema major version, route capability, document-role classifier, or page-candidate recipe changes.

Run the Report Permission Evaluator before report fusion. Permission values are `strong_claims_allowed`, `positive_claims_only`, `scoped_claims_required`, and `technical_failure_only`.

Project-level OCR Preflight runs for every project. In `standard`, budget 120-180 seconds before module dispatch to classify file type, page count, text length, embedded image count, hash, critical path/name hits, and field gaps. The preflight does not complete all OCR work; it produces the structured queue and guards that decide which documents must be read through cached local OCR, Apple Vision, document-vision, Python OCR environments, model vision, or page rendering routes.

Project-level OCR Preflight is executable through `scripts/ocr_preflight.py`:

```bash
python3 scripts/ocr_preflight.py --project <project_folder> --out <run_dir> --mode standard
python3 scripts/ocr_preflight.py --project <project_folder> --out <run_dir> --mode quick_takeaway --registry /Users/vamlevord/.codex/ocr/ocr_capability_registry.json
```

Queued OCR/vision/page-image jobs are executable through `scripts/ocr_execute.py` after preflight:

```bash
python3 scripts/ocr_execute.py --project <project_folder> --run <run_dir> --mode standard
```

`ocr_execute.py` consumes `vision_jobs.jsonl`, writes image-layer or route-failure rows into `page_evidence_index.csv`, updates `read_completeness_matrix.csv`, refreshes `run_status.json`, and appends execution events to `processing_log.json`. Completed jobs may unlock `strong_claims_allowed`; failed jobs keep scoped report permissions and unfinished-job visibility.

Mandatory OCR/vision/page-image triggers apply even when the text layer succeeds:

- File path or name contains: 合规文件、资料清单、备案、接入、批复、意见、复函、审查、选址、用地、土地、不动产、环评、水保、节能、林草、稳评、消防、安评、征信、担保、资产、产权、证照、附件、扫描件、盖章.
- Grid-storage files or folders contain: 接入系统方案、接入批复、接入意见、一次接线图、升压站、外送线路、送出线路、汇集站、AGC、AVC.
- File extension is `.wps`, `.doc`, `.docx`, `.pdf`, or an image format, and the document class is compliance, certificate, access, credit, contract, guarantee, land, or project approval.
- Text layer contains phrases such as `详见附件`, `如下图`, `见附图`, `取得批复`, `已取得意见`, or `扫描件`, while expected detailed fields remain missing.
- Page count is greater than one and the extracted text is summary-like, table-of-contents-like, or materially shorter than expected for the file role.

Mode-specific image-layer budgets:

| Mode | OCR/vision rule |
|---|---|
| `quick_takeaway` | Critical document classes must run OCR/vision on the most relevant pages and produce explicit partial states when unfinished. |
| `standard` | Critical document classes must complete OCR/vision/page-image extraction before strong conclusions are written. |
| `deep` | Candidate pages and conflicted fields must be traced back to page evidence and resolved where feasible. |

Negative-claim guard: claims such as `未定位接入意见`, `未定位共用升压站`, `未定位共用送出线路`, `未见运营兜底条款`, or `未见产权文件` require the relevant `critical_doc_class` to have `read_completeness=complete`. If the image layer is partial, write a scoped conclusion such as `已读文本层暂未定位；图像层/附件页尚未完整结构化，需以 OCR/视觉结果复核`.

Record technical fallback events in `processing_log.json`. Record OCR/vision work items in `vision_jobs.jsonl`, including source file, page range, trigger, priority, status, and result pointer.

Record OCR runtime state in `run_status.json` and `processing_log.json`: registry snapshot path, `registry_cache_status`, quick freshness probe result, preflight start/end time, preflight budget, selected OCR route per job, and unfinished job reason. A budget overrun produces `partial_final` only with concrete unfinished jobs in `vision_jobs.jsonl`.

In the main report, Section 1 only lists files that remain unreadable after text extraction plus OCR/vision/page-image attempts, suspected duplicates, and suspected mixed-project files, all with full file names. Customer-facing reports must treat OCR and vision as built-in reading steps. If OCR/vision was attempted and a module still lacks structured fields, report the concrete missing fields or module result state, for example `征信债务余额表未形成`, `土地租金/期限未结构化`, or `完整附件名单需核对`.

### Active Stabilization Plan

The basic Layer Awareness / key-page OCR contract has landed. It defines the runtime artifacts, OCR cache boundary, preflight budget, deterministic page candidates, route precedence, report permission evaluator, and negative-claim guard.

The remaining execution and quality work is tracked in the active plan:

```text
/Users/vamlevord/.gstack/projects/thoughts/lease-project-scan-stabilization-active-plan-20260614.md
```

Implementation agents should read the active plan first. Use this `SKILL.md` as the runtime contract and use the active plan for the current execution delta, ordering, tests, and acceptance criteria.

### 2. Detect Project Type

Write `module_candidates.json` before professional module dispatch. Classify:

```text
commercial_pv
commercial_storage
grid_storage
wind_power
heavy_truck_charging
unknown
```

Project-type routing:

- `commercial_pv`: use [references/report-contract.md](references/report-contract.md).
- `grid_storage`: use [references/grid-storage-contract.md](references/grid-storage-contract.md).
- `wind_power`: use [references/wind-project-contract.md](references/wind-project-contract.md); set `wind_subtype` to `onshore_centralized`, `onshore_distributed`, or `offshore`. `onshore_centralized` has a complete report contract. For other subtypes, retain shared credit/policy/cashflow sections and mark subtype-specific coverage partial until a complete contract exists.
- `commercial_storage` or `heavy_truck_charging`: write an intake note with file index status, detected type, province, obvious parties, and skipped module states.
- `unknown`: write an intake note and the evidence behind classification uncertainty.

Classification hints:

| Project type | Markers | Behavior |
|---|---|---|
| `commercial_pv` | 工商业光伏、分布式光伏、EMC、屋顶、自发自用、余电上网 | Full PV report |
| `commercial_storage` | 用户侧储能、负荷曲线、谷充峰放、EMC 分成、厂区负荷 | Intake note |
| `grid_storage` | 电网侧、独立储能、共享储能、储能电站、接入系统报告、现货、调频、容量补偿 | Full grid-storage report |
| `wind_power` | 风电场、陆上风电、海上风电、风机、风电项目、风电场核准 | Full wind report; distinguish onshore/offshore and centralized/distributed subtypes |
| `heavy_truck_charging` | 重卡、充电站、换电站、运力合同、下游车辆/运力 | Intake note |

When both user-side and grid-side storage markers appear, route by revenue and grid role: behind-the-meter load management routes to `commercial_storage`; independent market participant, grid-side access, or shared-storage revenue routes to `grid_storage`.

### 3. Dispatch Professional Modules

Write `dispatch_plan.json` immediately after classification. Use shared module state rules from [references/schemas.md](references/schemas.md).

Dispatch by project type:

| Module | PV | Grid storage | Wind |
|---|---:|---:|---:|
| `credit` | when credit files exist | when credit or guarantee files exist | when company, shareholder, credit, or guarantee files exist |
| `policy` | when province confidence is medium+ | when province confidence is medium+ | when province confidence is medium+; include current 136 implementation and annual mechanism auction rules |
| `feasibility` | optional source fact | when feasibility/access/model files exist | when resource, feasibility, approval, engineering, construction, or financial-model files exist |
| `grid_access` | optional access fact | when access approval/report/technical studies exist | when access reply, system design, single-line diagram, sending-line, dispatch, or grid-acceptance files exist |
| `operator` | optional O&M/operation fact | when operation agreement/performance files exist | when O&M, availability, power forecasting, dispatch, or market-trading arrangements exist |
| `external_power_bill` | only when external bill results exist | only when external bill results exist | only when external bill results exist |

For `wind_power`, a grid-access reply proves the stated design was reviewed at that date and stage. It does not establish final construction acceptance, current available transfer capacity, annual dispatch, or node-specific market price. Read the full wind contract before drawing those conclusions.

The current report-fusion runtime has no wind-specific renderer. For `wind_power`, the executing agent writes the business artifacts under the wind contract and manually composes `重点核验报告.md` with fact/evidence links; do not route the case through PV or grid-storage section assumptions.

Project scan does not start bill OCR or call `power-bill-router`. If the user provides existing bill-result files, import them through [references/external-power-bill-results.md](references/external-power-bill-results.md). Keep bill-result source, coverage, and import status visible in the report section that uses the data.

For `grid_storage`, use the distilled grid-storage reference pack as a weak support layer:

- `quick_takeaway`: read [references/grid-storage-reference-pack.md](references/grid-storage-reference-pack.md) and [references/grid-storage-domain-reference.md](references/grid-storage-domain-reference.md) for quick framing.
- `standard`: read the reference-pack entry file, province card, v2 quantitative evidence table, province revenue structure view, and machine-readable data before writing the policy/revenue sections; still run current official policy search. When the same province has XLS benchmark plus PDF/蒸馏稿 case model, output a multi-source revenue comparison table.
- `deep`: trace conflicted assumptions back to the original PDF page, XLS row/column, or distilled-reference anchor through [references/grid-storage-quant-evidence.csv](references/grid-storage-quant-evidence.csv).
- Reference-pack numbers must be labeled as `弱证据`, `参考资料提示`, or `benchmark 估算` until official policy, project documents, contracts, or price backtests support them.

For `grid_storage`, use fixed prompt contracts from [references/grid-storage-prompts.md](references/grid-storage-prompts.md):

- `province-policy-scan`: policy module official-source scan.
- `feasibility-revenue-audit`: feasibility and revenue assumption audit.
- `grid-access-shared-facility-analysis`: shared booster station/outgoing-line and grid-access impact analysis.
- `province-benchmark-xlsx-reference`: benchmark and multi-source revenue comparison reference.
- `report-fusion`: final report merge and evidence-linked writing.

### Grid Access A/B/C1 Execution

For `grid_storage`, the access analysis follows this contract:

```text
A预分析 *从源文件抽取供电片区、接入节点、监测对象、断面、场景和证据定位*
-> C1定量面板 *对报告已披露结果做支持性判断、Decimal复算和同场景比较*
-> A终分析 *把物理事实、C1计算、运行含义、收益接口和可选偿债影响分层表达*
-> B Takeaway *按限制、冲突和余量优先级压缩为场景卡片*
```

`C1` is a report-result recalculation layer. It consumes `modules/grid_access/grid_access_facts.json` and writes `c1_support_assessment.json`, `c1_scenario_matrix.csv`, and `c1_summary.md`. It does not parse source PDFs, solve an independent network case, or create annual revenue assumptions. The C1 support, coverage, and reconciliation statuses remain separate.

User-facing Markdown has a display contract: Chinese labels and concrete scenario conclusions are required. Internal keys such as `station_transformer_balance`, `near_area_power_flow`, `summer_peak`, `monitored_value_mw`, and `storage_power_mw` remain in JSON/CSV evidence artifacts and are mapped to `站内主变负荷约束`, `近区潮流断面`, `夏大`, `监测值`, and `储能动作` in the Takeaway, A layer, and C1 panel. The Takeaway uses one vertical card per scenario. Each card lists the monitoring object, baseline, full discharge, full charge, action-induced change, charge-power boundary, SOC consequence, revenue-model impact, concrete judgment, and evidence. The C1 Markdown panel uses one vertical quantitative panel per scenario with columns for `基准工况`, `满放`, and `满充`; every row names a Chinese quantitative field such as `监测值`, `允许限值`, `利用率`, `余量`, `受限功率`, `物理判断`, `比较依据`, and `证据定位`. The A layer must render baseline/full-charge/full-discharge values, limit/headroom, action deltas, the resulting charge-power boundary, SOC consequence, and the exact missing data for annual revenue treatment. A generic direction statement receives no analytical weight until it is tied to a named scenario, measured values, a limit, and a resulting action boundary.

Technical OCR/page tasks and customer QA are separate outputs. The complete technical queue stays in `read_completeness_matrix.csv` and `vision_jobs.jsonl`. These two technical ledgers describe the same reading chain at different stages: the matrix records file-level gaps and vision jobs record page/route work. Report fusion first reports raw technical records, then deduplicates by source file, then groups business-critical files into package-level questions. It writes `modules/report_fusion/project_qa_generation_summary.json` with raw records, unique technical work items, duplicate ledger records, business candidate files, and business QA count. The customer report must explain this conversion so a figure such as `298` remains a technical-ledger count rather than appearing as 298 customer questions.

### 4. Mandatory Agent Source Reading

OCR execution is a best-effort reading step. After `ocr_execute.py`, every scan must continue into direct source-file reading before business extraction or report composition.

This rule applies even when `vision_jobs.jsonl all fail`: the agent must not write a final technical partial report from OCR status alone. Use available text-layer, office/XML, PDF text, spreadsheet, and source-file extraction to read business documents directly, then scope only the fields blocked by incomplete image layers.

For `grid_storage`, read the source files that exist in the folder, including filing, feasibility report, grid-access report, grid approval, one-line diagram, operator contract, policy rules, credit reports, and XLS/PDF reference materials. Record source reading notes in `processing_log.json` or module notes when a file is skipped, unreadable, duplicated, or outside the project.

Write the source-reading ledger before business extraction:

```text
source_reading_notes.md
source_reading_manifest.json
source_excerpt_index.jsonl
```

`source_reading_manifest.json` records every critical source file with `doc_class`, `file`, `read_method`, `read_status`, `excerpts_count`, `business_fields_found`, `business_fields_missing`, and `used_in_sections`. In `standard` and `deep`, the manifest is a report-fusion hard gate: OCR/preflight artifacts plus scattered module outputs are not enough to produce a customer-facing report.

For `grid_storage` standard mode, the agent must read the available filing/备案, feasibility report, grid-access report, grid approval, one-line diagram, operator contract, policy rules, credit reports, shareholder/guarantee materials, and XLS/PDF reference materials. Minimum reference files are `grid-storage-reference-data.json`, `grid-storage-quant-evidence.csv`, `grid-storage-province-revenue-structure.md`, and `grid-storage-evidence-audit.md`.

### 5. Business Extraction

Always extract:

- 十分钟 Takeaway: 项目画像、交易结构、现金流
- transaction parties: role, full legal/person name, and source-backed notes
- project assets and construction conditions
- cashflow terms and cost items
- guarantee subjects inferred from folders, credit reports, shareholder/asset materials, and guarantee-material folders

For early project scans, final guarantee contracts and financial lease contracts are usually closing documents. List current judgment gaps, source conflicts, and executable verification points.

In `standard` and `deep`, write the standard mode required business artifacts before report fusion:

```text
facts.jsonl
evidence_matrix.csv
risk_register.csv
cashflow_terms.json
revenue_model.json
source_reading_manifest.json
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

These business extraction artifacts are the report skeleton. OCR/vision artifacts control reading permissions and scoped wording; business artifacts carry the project facts, evidence links, cashflow terms, revenue treatment, and risk actions used by the final report.

### 6. Write Evidence

Use `F-001` and `E-001` style IDs in `facts.jsonl` and `evidence_matrix.csv`. Put evidence indexes near the relevant claim in `重点核验报告.md`, not as a reference dump at the end.

In `quick_takeaway`, source-index material claims only: parties, filing, grid access, EPC/EMC/cashflow terms, guarantee subjects, credit facts, policy facts, and any imported external bill results. In `standard` and `deep`, expand evidence coverage as time allows.

### 7. Compose Main Report

Write one report path only:

```text
重点核验报告.md
```

Status header:

```markdown
> 运行模式：quick_takeaway | standard | deep
> 报告阶段：preview | partial_final | final
> 专业模块：征信 dispatch=completed/result=ready；政策 dispatch=completed/result=partial；外部电费 dispatch=skipped/result=skipped
> 覆盖率：征信 3/3 份；政策 1/1 省份；外部电费 未提供
> 本报告可用于：客户经理重点核验底稿
```

Use `partial_final` when the assistant turn is complete and one or more professional module results are `partial`, `failed`, or blocked.

## References

Report fusion v2 is implemented as a versioned context seam:

```text
load_fusion_context(run_dir, project_name) -> FusionContextResult
render_report(context) -> ReportArtifact
```

`report_fusion_context.py` performs source adaptation, canonical fact and
evidence resolution, risk normalization, claim-policy propagation, and C1
freshness checks. `report_fusion_sections.py` renders pure sections 0-12;
`report_fusion.py` keeps CLI compatibility and writes the report/QA artifacts.
Stale C1 rows stay available for diagnostics and the report falls back to
fresh A-layer facts with a rerun request.

- [references/report-contract.md](references/report-contract.md): PV report sections and shared report rules.
- [references/grid-storage-contract.md](references/grid-storage-contract.md): grid-storage report sections, module matrix, and business fields.
- [references/wind-project-contract.md](references/wind-project-contract.md): wind development stage gates, land/environmental documents, access-node analysis, curtailment, and 136 mechanism/market-revenue treatment.
- [references/grid-storage-reference-pack.md](references/grid-storage-reference-pack.md): entry point for distilled grid-storage weak-evidence references from `/Users/Shared/share/大储参考资料`.
- [references/grid-storage-domain-reference.md](references/grid-storage-domain-reference.md): grid-storage development framework, site/node/equipment/revenue/operator review lens.
- [references/grid-storage-regional-practice-reference.md](references/grid-storage-regional-practice-reference.md): province cards and revenue-practice benchmarks.
- [references/grid-storage-quant-evidence.csv](references/grid-storage-quant-evidence.csv): page/row-anchored quantitative evidence table.
- [references/grid-storage-province-revenue-structure.md](references/grid-storage-province-revenue-structure.md): generated province revenue-structure view and multi-source comparison tables.
- [references/grid-storage-evidence-audit.md](references/grid-storage-evidence-audit.md): generated audit view for XLS/PDF coverage, conflicts, and extraction quality.
- [references/grid-storage-reference-data.json](references/grid-storage-reference-data.json): machine-readable province benchmark data.
- [references/grid-storage-prompts.md](references/grid-storage-prompts.md): fixed grid-storage prompt contracts for policy, feasibility, grid access, benchmark, and report fusion.
- [references/schemas.md](references/schemas.md): JSON/CSV schemas and module status details.
- [references/analyzers.md](references/analyzers.md): credit, PV policy, grid-storage policy, feasibility, grid access, and operator analyzer contracts.
- [references/external-power-bill-results.md](references/external-power-bill-results.md): optional import of external electricity-bill outputs.
- [references/power-bill-adapter.md](references/power-bill-adapter.md): historical boundary note for bill-module separation.
