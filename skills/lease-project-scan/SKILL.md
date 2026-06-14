---
name: lease-project-scan
description: Scan already-unzipped China financial leasing project folders into a Chinese takeaway report and structured evidence pack. Use when the user provides a local project folder, 租赁项目资料, 尽调材料, or asks for 项目结构梳理, 重点核验报告, 十分钟 Takeaway, 承租人/担保/EPC/备案/接入/征信/政策 analysis for commercial PV, distributed PV, 工商业光伏, grid storage, 电网侧独立储能, 共享储能, or 大储 projects.
---

# Lease Project Scan

Produce a Chinese, evidence-linked `重点核验报告.md` from an already-unzipped project folder. Treat source files as read-only. The complete report contracts currently cover `commercial_pv` and `grid_storage`; `commercial_storage` and `heavy_truck_charging` produce an intake note until their contracts are added.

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
  file_index.jsonl
  read_completeness_matrix.csv
  page_text_cache.jsonl
  vision_jobs.jsonl
  page_evidence_index.csv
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
    operator/
    external_power_bill/
    report_fusion/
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

Read the **machine-level OCR healthcheck cache** before OCR planning. The canonical cache path is `/Users/vamlevord/.codex/ocr/ocr_capability_registry.json`; copy the registry snapshot into the run directory as `ocr_capability_registry.json`.

Machine-level OCR healthcheck is executable through `scripts/ocr_healthcheck.py`:

```bash
python3 scripts/ocr_healthcheck.py --write /Users/vamlevord/.codex/ocr/ocr_capability_registry.json
python3 scripts/ocr_healthcheck.py --print-json
```

Do not run a full OCR toolkit inventory at the start of every project scan. A full healthcheck is an independent maintenance action. Run it only when the registry is missing, explicitly requested, older than 30 days, or when a cached OCR route repeatedly fails. During ordinary project scans, perform only a quick freshness probe that should finish within a few seconds: verify that the cached executable paths or environments still exist, record `registry_cache_status`, and keep going. If the registry is older than 7 days but still present, mark `quick_probe=stale_warning` and continue unless the requested OCR route fails.

Apply the **Layer-aware Read Completeness Gate** before project-type classification or professional module dispatch. `text_layer_success != file_read_complete`: text extraction success only proves that the text layer was read. A file is complete only after required text layer, page image layer, embedded image layer, scan pages, and attachment-like pages have reached a terminal state.

Write these reading artifacts:

```text
ocr_capability_registry.json
file_index.jsonl
read_completeness_matrix.csv
read_completeness_matrix.meta.json
page_candidates.jsonl
page_text_cache.jsonl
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

`page_text_cache.jsonl` stores deterministic per-page text probes before OCR execution. `page_candidates.jsonl` is generated by a **Deterministic Page Candidate Decision Table** before `vision_jobs.jsonl`. Candidate sources are fixed: `role_required_first_pages`, `blocking_field_keyword_hit`, `toc_target_section`, `image_dense_required_role`, `attachment_or_figure_page`, `signature_or_stamp_page`, `field_gap_expansion`, and regression signals. The planner uses page text cache, TOC page mapping, image-density signals, neighbor expansion, and second-round field-gap windows. Dedup key is `file_id + page_range + document_role`; Tie-Break Rules are priority, score, document role rank, expansion round, page number, then source path. Page Caps By Mode are `quick_takeaway=30 hard`, `standard=120 hard`, and `deep=300 hard`; skipped candidates stay in `page_candidates.jsonl` with `status=skipped_budget` and `skip_reason=page_candidate_budget_exhausted`.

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

Grid-storage policy and benchmark runtime outputs are executable before report fusion:

```bash
python3 scripts/policy_runner.py --run <run_dir> --province <province>
python3 scripts/benchmark_runner.py --run <run_dir> --province <province>
```

`policy_runner.py` structures official policy search results into `modules/policy/storage_policy_data.json`, `modules/policy/policy_source_index.csv`, and `modules/policy/storage_policy_scan.md`. `benchmark_runner.py` reads `references/grid-storage-quant-evidence.csv` by default and writes `modules/policy/province_benchmark_data.json`, `modules/policy/province_benchmark_rows.csv`, and `modules/policy/province_benchmark_reference.md`. In `standard`, when the same province has XLS benchmark and PDF/蒸馏稿 case-model evidence, report fusion must render the multi-source revenue comparison table.

Runtime budget tracking is executable through `scripts/runtime_scheduler.py`:

```bash
python3 scripts/runtime_scheduler.py --run <run_dir> --mode standard --init
python3 scripts/runtime_scheduler.py --run <run_dir> --module policy --status skipped_budget --duration-seconds 181 --partial-reason "<reason>"
```

`runtime_scheduler.py` records module budgets, durations, unfinished modules, and `partial_reasons` in `run_status.json`. A module ending as `failed`, `partial`, `skipped_budget`, or `blocked_by_missing_input` sets `report_stage_recommendation=partial_final` with a concrete reason.

Deterministic report fusion is executable through `scripts/report_fusion.py` after module outputs are available:

```bash
python3 scripts/report_fusion.py --run <run_dir> --project-name <project_name>
```

`report_fusion.py` writes `重点核验报告.md`, `modules/report_fusion/project_qa_checklist.md`, and `modules/report_fusion/project_qa_checklist.csv`. It enforces report permissions, renders Section 6.2 as the narrow revenue table, writes Section 10 practical leasing-risk rows, and verifies that report citations use Obsidian-compatible heading anchors.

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
heavy_truck_charging
unknown
```

Project-type routing:

- `commercial_pv`: use [references/report-contract.md](references/report-contract.md).
- `grid_storage`: use [references/grid-storage-contract.md](references/grid-storage-contract.md).
- `commercial_storage` or `heavy_truck_charging`: write an intake note with file index status, detected type, province, obvious parties, and skipped module states.
- `unknown`: write an intake note and the evidence behind classification uncertainty.

Classification hints:

| Project type | Markers | Behavior |
|---|---|---|
| `commercial_pv` | 工商业光伏、分布式光伏、EMC、屋顶、自发自用、余电上网 | Full PV report |
| `commercial_storage` | 用户侧储能、负荷曲线、谷充峰放、EMC 分成、厂区负荷 | Intake note |
| `grid_storage` | 电网侧、独立储能、共享储能、储能电站、接入系统报告、现货、调频、容量补偿 | Full grid-storage report |
| `heavy_truck_charging` | 重卡、充电站、换电站、运力合同、下游车辆/运力 | Intake note |

When both user-side and grid-side storage markers appear, route by revenue and grid role: behind-the-meter load management routes to `commercial_storage`; independent market participant, grid-side access, or shared-storage revenue routes to `grid_storage`.

### 3. Dispatch Professional Modules

Write `dispatch_plan.json` immediately after classification. Use shared module state rules from [references/schemas.md](references/schemas.md).

Dispatch by project type:

| Module | PV | Grid storage |
|---|---:|---:|
| `credit` | when credit files exist | when credit or guarantee files exist |
| `policy` | when province confidence is medium+ | when province confidence is medium+ |
| `feasibility` | optional source fact | when feasibility/access/model files exist |
| `grid_access` | optional access fact | when access approval/report/technical studies exist |
| `operator` | optional O&M/operation fact | when operation agreement/performance files exist |
| `external_power_bill` | only when external bill results exist | only when external bill results exist |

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

### 4. Extract Core Facts

Always extract:

- 十分钟 Takeaway: 项目画像、交易结构、现金流
- transaction parties: role, full legal/person name, and source-backed notes
- project assets and construction conditions
- cashflow terms and cost items
- guarantee subjects inferred from folders, credit reports, shareholder/asset materials, and guarantee-material folders

For early project scans, final guarantee contracts and financial lease contracts are usually closing documents. List current judgment gaps, source conflicts, and executable verification points.

### 5. Write Evidence

Use `F-001` and `E-001` style IDs in `facts.jsonl` and `evidence_matrix.csv`. Put evidence indexes near the relevant claim in `重点核验报告.md`, not as a reference dump at the end.

In `quick_takeaway`, source-index material claims only: parties, filing, grid access, EPC/EMC/cashflow terms, guarantee subjects, credit facts, policy facts, and any imported external bill results. In `standard` and `deep`, expand evidence coverage as time allows.

### 6. Compose Main Report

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

- [references/report-contract.md](references/report-contract.md): PV report sections and shared report rules.
- [references/grid-storage-contract.md](references/grid-storage-contract.md): grid-storage report sections, module matrix, and business fields.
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
