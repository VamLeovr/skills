# Schemas

## Module Status Values

Dispatch states:

```text
ready_to_dispatch
completed
blocked_by_classification
blocked_by_missing_input
skipped
failed
```

Result statuses:

```text
ready
partial
blocked_by_classification
blocked_by_missing_input
failed
skipped
```

## Read Completeness Values

`text_layer_status` values:

```text
not_attempted
succeeded
failed
empty
partial
```

`page_image_status` values:

```text
not_required
required
pending
succeeded
failed
partial
```

`critical_doc_class` values:

```text
compliance_pack
certificate_bundle
grid_access_opinion
credit_report
contract
model
ordinary
```

`read_completeness` values:

```text
text_only
page_vision_ready
complete
partial
failed
```

## file_index.jsonl

One file per line. Minimum shape:

```json
{
  "file_id": "FILE-001",
  "path": "",
  "file_name": "",
  "extension": ".wps",
  "parent_folder": "",
  "size_bytes": 0,
  "modified_at": "",
  "page_count": 0,
  "embedded_image_count": 0,
  "text_layer_status": "succeeded",
  "page_image_status": "required",
  "mixed_layer_suspicion": true,
  "critical_doc_class": "grid_access_opinion",
  "read_completeness": "partial",
  "critical_fields_expected": ["接入点", "升压站", "送出线路"],
  "critical_fields_found": ["接入批复文号"],
  "critical_fields_missing": ["升压站", "送出线路"],
  "negative_claim_guard": true,
  "report_permission": "scoped_claims_required",
  "notes": ""
}
```

Field rules:

| Field | Rule |
|---|---|
| `text_layer_status` | Use controlled value above; text success never upgrades the whole file to complete by itself. |
| `page_image_status` | Use `required` or `pending` when trigger rules require OCR/vision/page-image extraction. |
| `mixed_layer_suspicion` | `true` when file type, path, text hints, or missing critical fields suggest embedded images or scan pages. |
| `critical_doc_class` | Use the closest controlled value; access approvals and access-system opinions use `grid_access_opinion`. |
| `read_completeness` | `complete` only when all required layers for the document class have reached terminal success. |
| `critical_fields_missing` | Concrete missing fields, not generic OCR language. |
| `negative_claim_guard` | `true` blocks strong absence claims from report fusion and module prompts. |
| `report_permission` | Report Permission Evaluator output: `strong_claims_allowed`, `positive_claims_only`, `scoped_claims_required`, or `technical_failure_only`. |

## read_completeness_matrix.csv

Columns:

```text
file_id,file_name,path,critical_doc_class,text_layer_status,page_image_status,embedded_image_count,page_count,mixed_layer_suspicion,read_completeness,critical_fields_expected,critical_fields_found,critical_fields_missing,negative_claim_guard,required_by_modules,report_permission,notes
```

The matrix is the gate that professional modules consume before writing conclusions. If `read_completeness=partial` or `negative_claim_guard=true`, module outputs must avoid strong absence claims and must carry the affected fields into partial status or material requests.

Sidecar meta file:

```text
read_completeness_matrix.meta.json
```

Minimum shape:

```json
{
  "artifact_name": "read_completeness_matrix.csv",
  "schema_version": "1.0",
  "generated_at": "",
  "source_hash": "sha256:...",
  "generator": "ocr_preflight.py"
}
```

## page_text_cache.jsonl

Generated before `page_candidates.jsonl`. It records deterministic per-page text probes used by the key-page planner.

Minimum shape:

```json
{
  "file_id": "FILE-001",
  "source_file": "接入系统方案的意见.wps",
  "file_name": "接入系统方案的意见.wps",
  "document_role": "grid_access_opinion",
  "page_no": 12,
  "page_text_length": 86,
  "page_text_excerpt": "接入系统方案 项目接入静游智慧光伏升压站。",
  "critical_fields_found": ["升压站"],
  "detected_entities": ["静游智慧光伏升压站"],
  "source_hash": "sha256:...",
  "text_layer_status": "succeeded"
}
```

The cache is not a substitute for OCR. It gives `page_candidates.jsonl` deterministic inputs for TOC mapping, neighbor expansion, field-gap windows, and image-density routing.

## page_candidates.jsonl

Generated before `vision_jobs.jsonl`. It records why a page or page range is selected.

Minimum shape:

```json
{
  "candidate_id": "PC-001",
  "file_id": "FILE-001",
  "source_file": "接入系统方案的意见.wps",
  "document_role": "grid_access_opinion",
  "page_no": 1,
  "page_range": "1-3",
  "candidate_reason": ["role_required_first_pages", "blocking_field_keyword_hit", "field_gap_expansion"],
  "target_fields": ["接入点", "升压站", "送出线路"],
  "priority": "P0",
  "score": 18,
  "route_hint": "quicklook_render_plus_apple_vision",
  "fallback_routes": ["document_vision", "model_vision"],
  "route_decision_reason": ["content_type:wps_mixed_layer"],
  "content_type": "wps_mixed_layer",
  "budget_class": "standard_p0",
  "expansion_rule": "neighbors_then_attachment",
  "expansion_round": 1,
  "image_density_score": 0.0,
  "blocking_fields": ["升压站", "送出线路"],
  "status": "queued",
  "skip_reason": "",
  "legacy_candidate": false
}
```

Deterministic Page Candidate Decision Table:

| Rule | Contract |
| :--- | :--- |
| Candidate source order | `role_required_first_pages`, `blocking_field_keyword_hit`, `toc_target_section`, `image_dense_required_role`, `attachment_or_figure_page`, `signature_or_stamp_page`, `field_gap_expansion`, `regression_signal`. |
| Inputs | `page_text_cache.jsonl`, file role, missing critical fields, TOC targets, image-density score, route registry. |
| Expansion | Round 0 uses role-required first pages; round 1 uses TOC target pages with neighbor expansion; round 2 uses field-gap windows when blocking fields remain unresolved. |
| Dedup key | `file_id + page_range + document_role`; merge reasons and keep highest score/priority. |
| Tie-Break Rules | priority, score, document role rank, expansion round, page number, source path. |
| Page Caps By Mode | `quick_takeaway` hard cap 30, `standard` hard cap 120, `deep` hard cap 300. |
| Budget skips | Keep skipped candidates in `page_candidates.jsonl` with `status=skipped_budget` and `skip_reason=page_candidate_budget_exhausted`; do not emit `vision_jobs` for skipped candidates. |
| Legacy compatibility | When `page_candidates.jsonl` is absent, promote old `vision_jobs.jsonl` rows with `legacy_candidate=true`. |

## vision_jobs.jsonl

One OCR/vision/page-image job per line. Minimum shape:

```json
{
  "job_id": "VISION-001",
  "file_id": "FILE-001",
  "source_file": "",
  "page_range": "1-32",
  "trigger": "grid_access_opinion",
  "priority": "P0",
  "status": "pending",
  "expected_fields": ["接入点", "升压站", "送出线路"],
  "page_candidates": ["PC-001"],
  "content_type": "wps_mixed_layer",
  "document_role": "grid_access_opinion",
  "route_hint": "quicklook_render_plus_apple_vision",
  "fallback_routes": ["document_vision", "model_vision"],
  "route_decision_reason": ["content_type:wps_mixed_layer"],
  "business_question": "确认接入升压站和送出线路",
  "blocking_fields": ["升压站", "送出线路"],
  "completion_rule": "all_blocking_fields_found_or_routes_exhausted",
  "result_pointer": "",
  "error": ""
}
```

Route precedence:

| content_type | document_role | primary route | fallbacks |
| :--- | :--- | :--- | :--- |
| `wps_mixed_layer` | `grid_access_opinion` | `quicklook_render_plus_apple_vision` | `document_vision`, `model_vision` |
| `clear_certificate_image` | `certificate_bundle` | `apple_vision` | `document_vision`, `model_vision` |
| `scanned_credit_report` | `credit_report` | `apple_vision` | `document_vision`, `model_vision` |
| `single_line_diagram` | `grid_access_opinion` | `model_vision` | `document_vision`, `apple_vision` |
| unavailable routes | any | `blocked_no_route` | write QA and processing log |

## modules/report_fusion/project_qa_checklist.csv

Generated by `scripts/report_fusion.py` in standard/deep grid-storage runs. It is the broad project QA pool for material requests, interview questions, OCR gaps, policy gaps, account-control checks, and operation-confirmation questions.

Columns:

```text
qa_id,qa_type,file_id,source_file,question,blocking_fields,owner_hint,priority,reference
```

Controlled `qa_type` values:

```text
ocr_gap
unfinished_vision_job
policy_gap
material_request
interview_question
account_control_check
operation_confirmation
```

The Markdown companion `modules/report_fusion/project_qa_checklist.md` must contain the same rows in human-readable form and link back to evidence anchors when a reference exists.

## modules/policy/storage_policy_data.json

Generated by `scripts/policy_runner.py` after official policy search results are available.

Minimum shape:

```json
{
  "province": "山西",
  "source_count": 1,
  "sources": [
    {
      "source_id": "POL-001",
      "source_title": "山西省电力市场规则体系（V16.0）",
      "issuer": "山西电力交易中心",
      "publish_date": "2026-05-31",
      "official_url": "https://...",
      "applicable_revenue_channel": ["现货套利", "一次调频", "二次调频"],
      "summary": "独立储能参与现货和辅助服务市场的交易规则。",
      "is_official": true
    }
  ]
}
```

`modules/policy/policy_source_index.csv` must contain source title, issuer, date, official URL, and applicable revenue channels for report citation and stale-policy review.

## modules/policy/province_benchmark_data.json

Generated by `scripts/benchmark_runner.py` from `grid-storage-quant-evidence.csv`.

Minimum shape:

```json
{
  "province": "山西",
  "same_province_xls_pdf_hit": true,
  "multi_source_revenue_comparison": [
    {
      "source_label": "XLS benchmark",
      "scale": "100MW/200MWh",
      "total_revenue": "4284 万元/年",
      "revenue_structure": "现货套利、一次调频、二次调频",
      "project_hint": "作为山西同省收益结构弱证据，需用项目文件、官方政策和15min价格校准。",
      "reference": "E-001"
    }
  ]
}
```

When `same_province_xls_pdf_hit=true`, `report_fusion.py` must render `### 6.1 多来源收益对照表（弱证据）` with the narrow columns `参考来源 | 规模口径 | 总收益 | 收益结构 | 对本项目提示 | reference`.

## run_status.json runtime_scheduler

Generated and updated by `scripts/runtime_scheduler.py`.

Minimum shape:

```json
{
  "run_mode": "standard",
  "report_stage_recommendation": "partial_final",
  "partial_reasons": ["policy budget exhausted before official source scan completed"],
  "runtime_scheduler": {
    "status": "partial",
    "mode": "standard",
    "total_budget_seconds": 780,
    "modules": {
      "preflight": {
        "budget_seconds": 180,
        "duration_seconds": 12.5,
        "status": "completed",
        "partial_reason": ""
      },
      "policy": {
        "budget_seconds": 180,
        "duration_seconds": 181.0,
        "status": "skipped_budget",
        "partial_reason": "policy budget exhausted before official source scan completed"
      }
    },
    "unfinished_modules": [
      {
        "module": "policy",
        "status": "skipped_budget",
        "partial_reason": "policy budget exhausted before official source scan completed"
      }
    ]
  }
}
```

Report fusion should surface `partial_reasons` when a module budget ends before its required output is available.

Schema version / compatibility:

| Missing field | Default |
| :--- | :--- |
| `schema_version` | `legacy_v0` |
| `document_role` | infer from path, else `unknown` |
| `layer_requirements` | text required, image/embedded unknown |
| `source_hash` | recompute, or `missing_source` |
| `report_permission` | recompute through Report Permission Evaluator |

Stale artifact triggers: source hash changed, schema major version changed, route capability degraded, document-role classifier changed, or page candidate recipe changed.

## Report Permission Evaluator

The evaluator derives report writing permission from `read_completeness_matrix.csv`, `page_evidence_index.csv`, and `negative_claim_guard`.

Values:

```text
strong_claims_allowed
positive_claims_only
scoped_claims_required
technical_failure_only
```

Rules:

| Permission | Meaning |
| :--- | :--- |
| `strong_claims_allowed` | Positive facts and strong absence claims are allowed. |
| `positive_claims_only` | Only evidence-backed positive facts are allowed. |
| `scoped_claims_required` | Use scoped wording and create QA rows for blocking fields. |
| `technical_failure_only` | Write technical failure/material request only. |

## Fixture Inventory

Path:

```text
tests/fixtures/lease_project_scan/layer_awareness
```

Golden output fixtures:

| Fixture | Golden output |
| :--- | :--- |
| `wps_access_text_plus_image` | `test_page_candidate_dedupe_merges_reasons` expects P0 access candidate with merged reasons. |
| `pdf_image_xobject_access` | PDF image layer produces required page candidates. |
| `docx_embedded_single_line` | `test_route_precedence_single_line_uses_model_vision` expects model vision. |
| `land_certificate_images` | Certificate images produce Apple Vision route and certificate evidence. |
| `operator_contract_scan_clause` | Contract floor/deduction pages merge into one range. |
| `absence_claim_partial_access` | `test_report_permission_blocks_absence_claim_on_partial_access` expects `scoped_claims_required`. |
| `route_degraded_registry` | `test_route_fallback_when_primary_degraded` expects fallback route. |

Golden output snippets must cover `page_candidates.jsonl`, `vision_jobs.jsonl`, and report permission rows.

## page_evidence_index.csv

Columns:

```text
page_evidence_id,file_id,file_name,page_no,layer_type,extraction_method,locator_text,ocr_text_excerpt,detected_entities,critical_fields_found,confidence,producer
```

`layer_type` values include `text_layer`, `page_image`, `embedded_image`, `scan_page`, and `attachment_page`. Use this file to support evidence IDs that come from image-layer or mixed-layer reading.

## ocr_capability_registry.json

The machine-level cached OCR registry is maintained outside ordinary project scans and copied into each run directory as `ocr_capability_registry.json`. The canonical source path is `/Users/vamlevord/.codex/ocr/ocr_capability_registry.json`.

The registry is produced by:

```bash
python3 scripts/ocr_healthcheck.py --write /Users/vamlevord/.codex/ocr/ocr_capability_registry.json
```

Project scans consume the registry through:

```bash
python3 scripts/ocr_preflight.py --project <project_folder> --out <run_dir> --mode standard
python3 scripts/ocr_execute.py --project <project_folder> --run <run_dir> --mode standard
```

Minimum shape:

```json
{
  "registry_schema_version": 1,
  "registry_cache_status": "fresh",
  "created_at": "2026-06-11T00:00:00Z",
  "last_full_healthcheck_at": "2026-06-11T00:00:00Z",
  "freshness_ttl_days": 30,
  "warning_after_days": 7,
  "full_healthcheck_trigger": [
    "missing_registry",
    "explicit_user_request",
    "older_than_30_days",
    "repeated_route_failure",
    "tool_path_or_environment_changed"
  ],
  "quick_probe": {
    "attempted": true,
    "duration_seconds": 3,
    "status": "passed",
    "checked_routes": ["apple_vision", "document_vision", "python_rapidocr"]
  },
  "project_preflight_budget_seconds": {
    "quick_takeaway": 60,
    "standard_min": 120,
    "standard_max": 180,
    "deep": 300
  },
  "routes": {
    "apple_vision": {
      "available": true,
      "command_or_entrypoint": "",
      "best_for": ["images", "rendered_pdf_pages"],
      "relative_speed": "fast",
      "last_probe_status": "passed",
      "failure_reason": ""
    },
    "document_vision": {
      "available": true,
      "command_or_entrypoint": "",
      "best_for": ["complex_pages", "mixed_layer_documents"],
      "relative_speed": "medium",
      "last_probe_status": "passed",
      "failure_reason": ""
    },
    "python_rapidocr": {
      "available": false,
      "command_or_entrypoint": "",
      "best_for": ["tables", "screenshots"],
      "relative_speed": "medium",
      "last_probe_status": "failed",
      "failure_reason": "environment_missing_package"
    },
    "model_vision": {
      "available": true,
      "command_or_entrypoint": "multimodal model",
      "best_for": ["critical_pages", "small_page_sets"],
      "relative_speed": "medium",
      "last_probe_status": "available",
      "failure_reason": ""
    }
  }
}
```

Field rules:

| Field | Rule |
|---|---|
| `registry_cache_status` | Use `fresh`, `stale_warning`, `missing`, `probe_failed`, or `route_degraded`. |
| `last_full_healthcheck_at` | Timestamp of the last full machine-level OCR toolkit inventory. |
| `freshness_ttl_days` | Default full-refresh age threshold; ordinary scans should treat 30 days as the full healthcheck threshold. |
| `full_healthcheck_trigger` | Concrete reasons that permit a full OCR toolkit inventory. |
| `quick_probe` | Lightweight project-start check of cached route availability; it should take only a few seconds. |
| `project_preflight_budget_seconds` | Project-level OCR Preflight budget. `standard` uses 120 to 180 seconds. |
| `routes` | OCR and vision routes discovered by the cached healthcheck, such as Apple Vision, document-vision, Python OCR environments, PDF/page rendering, and model vision. |

## run_status.json

Produced by `scripts/ocr_preflight.py` and updated by `scripts/ocr_execute.py`. Minimum shape:

```json
{
  "run_mode": "standard",
  "report_stage_recommendation": "partial_final",
  "registry_snapshot_path": "ocr_capability_registry.json",
  "registry_cache_status": "fresh",
  "quick_probe": {
    "attempted": true,
    "duration_seconds": 0,
    "status": "passed",
    "checked_routes": [],
    "degraded_routes": []
  },
  "project_preflight": {
    "status": "completed",
    "started_at": "",
    "ended_at": "",
    "duration_seconds": 0,
    "budget_seconds": 180,
    "files_indexed": 0,
    "vision_jobs": 0,
    "partial_files": 0
  },
  "ocr_execution": {
    "status": "completed",
    "started_at": "",
    "ended_at": "",
    "duration_seconds": 0,
    "jobs_total": 0,
    "jobs_completed": 0,
    "jobs_failed": 0
  },
  "unfinished_jobs": [],
  "preflight_signals": {
    "shared_facility_signals": [],
    "negative_claim_guard_files": []
  }
}
```

Field rules:

| Field | Rule |
|---|---|
| `report_stage_recommendation` | Use `partial_final` when critical files still have pending OCR/vision jobs or negative-claim guards. |
| `registry_cache_status` | Mirrors the copied registry after quick probe. |
| `unfinished_jobs` | Copy unfinished OCR/vision jobs from `vision_jobs.jsonl` for report-stage gating. |
| `preflight_signals.shared_facility_signals` | Candidate shared booster station or outgoing-line signals from file names, text layer, OCR, or page evidence. |
| `ocr_execution` | `scripts/ocr_execute.py` records job totals, completed jobs, failed jobs, duration, and partial/completed status. |

## processing_log.json

Produced by `scripts/ocr_preflight.py` and appended by `scripts/ocr_execute.py`. Minimum shape:

```json
{
  "events": [
    {
      "ts": "",
      "event": "preflight_started",
      "project": "",
      "mode": "standard",
      "registry": "",
      "registry_cache_status": "fresh"
    },
    {
      "ts": "",
      "event": "preflight_completed",
      "duration_seconds": 0,
      "files_indexed": 0,
      "vision_jobs": 0,
      "partial_files": 0
    }
  ]
}
```

Use `processing_log.json` for technical fallback events and route failures. Customer-facing reports should use field-level gaps from `read_completeness_matrix.csv` and `run_status.json`.

## Negative-claim guard

Report fusion and module analyzers must check `read_completeness_matrix.csv` before writing absence claims. Strong claims such as `未定位共用升压站`, `未定位共用送出线路`, `未见接入意见`, `未见运营兜底条款`, or `未见产权文件` require `read_completeness=complete` for the relevant critical document class. When the relevant image layer is partial, use scoped wording and carry the missing field into `critical_fields_missing`.

## dispatch_plan.json

Minimum shape:

```json
{
  "run_mode": "standard",
  "report_stage": "partial_final",
  "created_at": "2026-06-10T10:00:00Z",
  "preview_deadline_at": "2026-06-10T10:10:00Z",
  "turn_lifecycle": "all dispatched modules must be completed, failed, blocked, or skipped before final user response",
  "modules": {
    "credit": {
      "dispatch_state": "ready_to_dispatch",
      "result_status": "partial",
      "deadline_minutes": 8,
      "source_files": [],
      "expected_outputs": [
        "modules/credit/credit_summary.md",
        "modules/credit/credit_debt_table.csv",
        "modules/credit/credit_guarantee_table.csv"
      ],
      "blockers": []
    },
    "policy": {
      "dispatch_state": "ready_to_dispatch",
      "result_status": "partial",
      "deadline_minutes": 8,
      "province": "山西",
      "project_type": "grid_storage",
      "expected_outputs": [
        "modules/policy/storage_policy_scan.md",
        "modules/policy/storage_policy_data.json",
        "modules/policy/policy_source_index.csv"
      ],
      "blockers": []
    },
    "feasibility": {
      "dispatch_state": "ready_to_dispatch",
      "result_status": "partial",
      "source_files": [],
      "expected_outputs": [
        "modules/feasibility/feasibility_extract.md",
        "modules/feasibility/feasibility_facts.json",
        "modules/feasibility/data_vintage_table.csv",
        "modules/feasibility/revenue_assumption_table.csv"
      ],
      "blockers": []
    },
    "grid_access": {
      "dispatch_state": "ready_to_dispatch",
      "result_status": "partial",
      "source_files": [],
      "expected_outputs": [
        "modules/grid_access/access_extract.md",
        "modules/grid_access/grid_access_facts.json",
        "modules/grid_access/constraint_indicators.csv"
      ],
      "blockers": []
    },
    "operator": {
      "dispatch_state": "ready_to_dispatch",
      "result_status": "partial",
      "source_files": [],
      "expected_outputs": [
        "modules/operator/operator_contract_extract.md",
        "modules/operator/operator_strength_scan.md",
        "modules/operator/operator_obligation_table.csv"
      ],
      "blockers": []
    },
    "external_power_bill": {
      "dispatch_state": "skipped",
      "result_status": "skipped",
      "source_path": "",
      "expected_outputs": [
        "modules/external_power_bill/imported_summary.md",
        "modules/external_power_bill/source_pointer.json"
      ],
      "blockers": ["no external bill result directory detected"]
    }
  }
}
```

## module_candidates.json

Minimum shape:

```json
{
  "project_type": {"value": "grid_storage", "confidence": "high", "evidence": ["可研报告.pdf p.1"]},
  "province": {"value": "山西", "confidence": "high", "evidence": ["项目地址"]},
  "document_roles": {
    "filing": [],
    "grid_access": [],
    "feasibility": [],
    "operator": [],
    "credit": [],
    "policy_local_reference": [],
    "external_power_bill": []
  },
  "credit": {"dispatch_state": "ready_to_dispatch", "result_status": "partial", "subjects": [], "blockers": []},
  "policy": {"dispatch_state": "ready_to_dispatch", "result_status": "partial", "province": "山西", "project_type": "grid_storage", "blockers": []},
  "feasibility": {"dispatch_state": "ready_to_dispatch", "result_status": "partial", "source_files": [], "blockers": []},
  "grid_access": {"dispatch_state": "ready_to_dispatch", "result_status": "partial", "source_files": [], "blockers": []},
  "operator": {"dispatch_state": "ready_to_dispatch", "result_status": "partial", "source_files": [], "blockers": []},
  "external_power_bill": {"dispatch_state": "skipped", "result_status": "skipped", "source_files": [], "blockers": ["no external results detected"]}
}
```

Confidence values: `high`, `medium`, `low`.

## facts.jsonl

One fact per line:

```json
{
  "fact_id": "F-001",
  "category": "project_fact",
  "subject": "项目",
  "predicate": "建设规模",
  "value": "100MW/200MWh",
  "unit": "",
  "source_class": "source_document",
  "evidence_locator": "可研报告.pdf p.10",
  "confidence": "high",
  "conflict_group": "",
  "producer": "feasibility"
}
```

## evidence_matrix.csv

Columns:

```text
evidence_id,fact_id,report_section,claim_text,source_file,source_page,source_class,locator_text,confidence,producer,conflict_group
```

## grid-storage-quant-evidence.csv

The grid-storage quantitative evidence table is the v2 weak-evidence index for XLS benchmark rows, PDF training-case figures, distilled-reference facts, official-policy facts, project-file claims, and derived calculations.

Columns:

```text
evidence_id,source_id,source_hash,source_file,source_type,source_anchor,source_sheet,source_row,source_column,province,evidence_domain,evidence_subdomain,metric,metric_label_cn,value_raw,value_num,value_min,value_max,unit,scale_mw,duration_mwh,duration_hours,model_context,evidence_context,assumption,evidence_status,needs_official_confirmation,source_conflict,project_scan_use,report_phrase_hint,confidence,notes
```

Field rules:

| Field | Rule |
|---|---|
| `evidence_id` | Stable evidence row id. |
| `source_id` | Stable source id such as `SRC-XLS-BENCHMARK` or `SRC-PDF-TRAINING`. |
| `source_hash` | SHA-256 hash of the original source file used for stale detection. |
| `source_file` | Original source file path or source file name. |
| `source_type` | Controlled value from `source_type`. |
| `source_anchor` | Human-readable source locator, for example PDF page or XLS sheet/row/column. |
| `source_sheet` | XLS sheet name; blank for non-XLS sources. |
| `source_row` | XLS source row; blank for non-XLS sources. |
| `source_column` | XLS source column; blank for non-XLS sources. |
| `province` | Province or regional market name. |
| `evidence_domain` | Controlled value from `evidence_domain`. |
| `evidence_subdomain` | Controlled value from `evidence_subdomain`. |
| `metric` | Stable English machine metric name. |
| `metric_label_cn` | Chinese metric label for report drafting and audit views. |
| `value_raw` | Original value string from the source. |
| `value_num` | Parsed single numeric value when available. |
| `value_min` | Parsed lower bound when the source gives a range. |
| `value_max` | Parsed upper bound when the source gives a range. |
| `unit` | Unit copied or normalized from the source. |
| `scale_mw` | Project power scale when the source has a scale assumption. |
| `duration_mwh` | Project energy scale when the source has an energy assumption. |
| `duration_hours` | Duration derived from MW/MWh or source text when available. |
| `model_context` | Model口径, such as province benchmark, PDF training case, market signal, or project-file model. |
| `evidence_context` | Use context, such as revenue comparison, stale feasibility check, or node price backtest direction. |
| `assumption` | Source assumptions such as efficiency, cycles, EPC cost, tax basis, or guarantee boundary. |
| `evidence_status` | Controlled value from `evidence_status`. |
| `needs_official_confirmation` | `true` or `false`; true for weak evidence requiring official policy or project-file calibration. |
| `source_conflict` | `true` or `false`; true when same province/metric has multiple source口径 values. |
| `project_scan_use` | Controlled value from `project_scan_use`. |
| `report_phrase_hint` | Short report phrase template for the project scan output. |
| `confidence` | `low`, `medium`, or `high`. |
| `notes` | Maintenance notes, extraction caveats, or conflict explanation. |

Controlled values:

```text
source_type:
xls_benchmark
pdf_training
distilled_reference
project_file
official_policy
derived_from_source

evidence_domain:
policy_transition
development_framework
technical_performance
market_signal
province_practice
operator_finance
project_feasibility
official_policy_rule

evidence_subdomain:
province_benchmark_revenue_model
training_case_revenue_model
spot_arbitrage
spot_spread
negative_price
primary_frequency
secondary_frequency
peak_shaving
reserve_or_other_auxiliary
capacity_fee
capacity_compensation
capacity_leasing
subsidy
project_return
revenue_model_text
node_price_backtest
grid_connection
shared_booster_or_export_line
equipment_performance
operator_guarantee
financial_lease_review

project_scan_use:
revenue_structure
stale_feasibility_check
policy_scan_direction
technical_sensitivity
operator_due_diligence
node_price_backtest
shared_facility_risk_prompt
multi_source_revenue_comparison
official_policy_calibration

evidence_status:
reference_only
benchmark_model
training_case_model
market_observation
policy_pointer
official_confirmed
project_file_claim
needs_policy_scan_confirmation
needs_project_material_confirmation
```

Source traceability requirements:

- XLS-derived rows preserve `source_sheet`, `source_row`, `source_column`, `source_anchor`, `source_hash`, and raw cell value in `value_raw`.
- PDF-derived rows preserve PDF page anchors in `source_anchor` and original numeric wording in `value_raw`.
- Generated `grid-storage-reference-data.json` and `grid-storage-province-revenue-structure.md` derive from this CSV, so report-time province views have a single evidence source of record.
- When XLS benchmark and PDF case-model values both exist for the queried province, keep both rows, mark conflicting rows with `source_conflict=true`, and render a multi-source revenue comparison table in `standard` and `deep` modes.

## deal_structure.json

```json
{
  "parties": [
    {
      "role": "项目公司/承租人",
      "name": "",
      "type": "法人",
      "confidence": "high",
      "fact_ids": [],
      "notes": ""
    }
  ],
  "conflicts": []
}
```

## project_asset_conditions.json

```json
{
  "project_type": "grid_storage",
  "project_name": "",
  "assets": [
    {
      "category": "备案证",
      "source_file": "",
      "details": {},
      "fact_ids": [],
      "evidence_ids": [],
      "status": "located"
    }
  ],
  "missing_or_unlocated": []
}
```

## cashflow_terms.json

PV-oriented cashflow file:

```json
{
  "operating_model": "自发自用、余电上网",
  "pricing_terms": [],
  "cost_items": [],
  "rent_terms": [],
  "verification_points": []
}
```

For ordinary EMC-backed C&I PV, `operating_model` is a normalized field for data files. The main report discusses it only when it is all-export or otherwise unusual.

## revenue_model.json

```json
{
  "project_type": "grid_storage",
  "province": "",
  "revenue_channels": [
    {
      "channel": "现货套利",
      "file_assumption": "",
      "current_policy_basis": "",
      "realization_conditions": [],
      "sensitivity_variables": [],
      "fact_ids": [],
      "evidence_ids": [],
      "status": "ready"
    }
  ],
  "cost_items": [],
  "unresolved_items": []
}
```

## risk_register.csv

Columns:

```text
risk_id,category,risk_point,trigger_basis,impact,recommended_action,fact_ids,evidence_ids,status
```

Each risk row must have `evidence_ids` or a concrete `trigger_basis` explaining the missing source.
