import csv
import json
import re
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]

QUANT_EVIDENCE_V2_HEADER = [
    "evidence_id",
    "source_id",
    "source_hash",
    "source_file",
    "source_type",
    "source_anchor",
    "source_sheet",
    "source_row",
    "source_column",
    "province",
    "evidence_domain",
    "evidence_subdomain",
    "metric",
    "metric_label_cn",
    "value_raw",
    "value_num",
    "value_min",
    "value_max",
    "unit",
    "scale_mw",
    "duration_mwh",
    "duration_hours",
    "model_context",
    "evidence_context",
    "assumption",
    "evidence_status",
    "needs_official_confirmation",
    "source_conflict",
    "project_scan_use",
    "report_phrase_hint",
    "confidence",
    "notes",
]

CONTROLLED_VALUES = {
    "source_type": {
        "xls_benchmark",
        "pdf_training",
        "distilled_reference",
        "project_file",
        "official_policy",
        "derived_from_source",
    },
    "evidence_domain": {
        "policy_transition",
        "development_framework",
        "technical_performance",
        "market_signal",
        "province_practice",
        "operator_finance",
        "project_feasibility",
        "official_policy_rule",
    },
    "project_scan_use": {
        "revenue_structure",
        "stale_feasibility_check",
        "policy_scan_direction",
        "technical_sensitivity",
        "operator_due_diligence",
        "node_price_backtest",
        "shared_facility_risk_prompt",
        "multi_source_revenue_comparison",
        "official_policy_calibration",
    },
    "evidence_status": {
        "reference_only",
        "benchmark_model",
        "training_case_model",
        "market_observation",
        "policy_pointer",
        "official_confirmed",
        "project_file_claim",
        "needs_policy_scan_confirmation",
        "needs_project_material_confirmation",
    },
}


def read(relative_path: str) -> str:
    path = SKILL_DIR / relative_path
    if not path.exists():
        raise AssertionError(f"missing required contract file: {relative_path}")
    return path.read_text(encoding="utf-8")


def fenced_block(text: str, heading: str) -> str:
    pattern = rf"## {re.escape(heading)}\n\n```text\n(?P<body>.*?)\n```"
    match = re.search(pattern, text, re.S)
    if not match:
        return ""
    return match.group("body")


class LeaseProjectScanContractDocsTest(unittest.TestCase):
    def test_skill_routes_pv_and_grid_storage_without_builtin_power_bill_dispatch(self):
        skill = read("SKILL.md")

        self.assertIn("commercial_pv", skill)
        self.assertIn("grid_storage", skill)
        self.assertIn("references/grid-storage-contract.md", skill)
        self.assertIn("references/external-power-bill-results.md", skill)
        self.assertIn("external_power_bill", skill)

        forbidden_workflow_phrases = [
            "Power bill " + "workers",
            "power-bill " + "workers",
            "Use `power-bill-" + "router` as the external heavy module",
            "power-bill " + "worker",
            "电费 " + "running",
            "电费模块 " + "running",
            "modules/power_" + "bill/",
        ]
        for phrase in forbidden_workflow_phrases:
            self.assertNotIn(phrase, skill)

    def test_report_contract_keeps_pv_sections_and_points_to_grid_storage_contract(self):
        report_contract = read("references/report-contract.md")
        required = fenced_block(report_contract, "PV Required Sections")

        self.assertEqual(
            [line.strip() for line in required.splitlines() if line.strip()],
            [
                "0. 十分钟 Takeaway",
                "1. 文件读取情况",
                "2. 交易主体与关系",
                "3. 项目资产与建设条件",
                "4. 现金流来源与合同约束",
                "5. 专业模块结果",
                "6. 风险提示与待核验项",
                "7. 补材料清单",
            ],
        )
        self.assertIn("grid-storage-contract.md", report_contract)
        self.assertIn("外部电费结果导入", report_contract)
        self.assertNotIn("电费模块 " + "running", report_contract)
        self.assertNotIn("stopped_by_" + "budget", report_contract)

    def test_grid_storage_contract_has_full_report_and_module_matrix(self):
        grid_contract = read("references/grid-storage-contract.md")
        required = fenced_block(grid_contract, "Required Sections")

        self.assertEqual(
            [line.strip() for line in required.splitlines() if line.strip()],
            [
                "0. 十分钟 Takeaway",
                "1. 文件读取情况",
                "2. 交易主体与关系",
                "3. 项目资产与合规建设条件",
                "4. 可研报告核心提取与时效性校验",
                "5. 接入系统、潮流与断面分析",
                "6. 收益模式与测算复核",
                "7. 运营合同与现金流兜底",
                "8. 省级政策与市场机制扫描",
                "9. 担保、征信与主体实力",
                "10. 风险提示与待核验项",
                "11. 补材料清单",
                "12. 项目级访谈 QA 与补材料清单",
            ],
        )

        for required_text in [
            "feasibility",
            "grid_access",
            "operator",
            "external_power_bill",
            "容量补偿",
            "现货",
            "一次调频",
            "二次调频",
            "15min",
            "兜底承诺的组合敞口",
        ]:
            self.assertIn(required_text, grid_contract)

    def test_floor_rebuild_requires_source_reading_after_ocr_execution(self):
        skill = read("SKILL.md")

        for required_text in [
            "### 4. Mandatory Agent Source Reading",
            "OCR execution is a best-effort reading step",
            "must continue into direct source-file reading",
            "vision_jobs.jsonl all fail",
            "must not write a final technical partial report",
            "source_reading_notes.md",
            "source_reading_manifest.json",
            "source_excerpt_index.jsonl",
            "business_fields_found",
            "business_fields_missing",
            "used_in_sections",
            "filing",
            "feasibility report",
            "grid-access report",
            "grid approval",
            "one-line diagram",
            "operator contract",
            "policy rules",
            "credit reports",
            "XLS/PDF reference materials",
        ]:
            self.assertIn(required_text, skill)

    def test_floor_rebuild_requires_business_extraction_artifacts(self):
        skill = read("SKILL.md")
        grid_contract = read("references/grid-storage-contract.md")
        schemas = read("references/schemas.md")

        for required_text in [
            "### 5. Business Extraction",
            "facts.jsonl",
            "evidence_matrix.csv",
            "risk_register.csv",
            "cashflow_terms.json",
            "revenue_model.json",
            "source_reading_manifest.json",
            "modules/feasibility/feasibility_extract.md",
            "modules/grid_access/grid_access_facts.json",
            "modules/policy/province_benchmark_reference.md",
            "modules/operator/operator_contract_extract.md",
            "modules/credit/credit_summary.md",
            "standard mode required business artifacts",
            "business extraction artifacts are the report skeleton",
            "## source_reading_manifest.json",
        ]:
            self.assertIn(required_text, skill + "\n" + grid_contract + "\n" + schemas)

    def test_grid_storage_contract_requires_floor_quality_fact_sets(self):
        grid_contract = read("references/grid-storage-contract.md")
        prompts = read("references/grid-storage-prompts.md")

        for required_text in [
            "数据类别 | 可研怎么写 | 引用年份/期间 | 现行口径 | 审查结论 | 证据索引",
            "收益项 | 可研测算口径 | 当前政策/市场口径 | 差异 | 处理建议",
            "推荐接入方案",
            "备选方案",
            "近区新能源",
            "N-1/断面",
            "短路/稳定",
            "电能质量",
            "葵潭农场光伏",
            "盘陂",
            "盘竹",
            "100MW/200MWh",
            "4,700",
            "二次调频 3,800",
            "容量电费 900",
            "来源等级",
            "official_current",
            "weak_benchmark",
            "pending_official",
            "第二还款来源",
            "担保能力",
            "运营兜底主体履约能力",
        ]:
            self.assertIn(required_text, grid_contract + "\n" + prompts)

    def test_grid_storage_contract_requires_section_12_and_standard_inputs(self):
        grid_contract = read("references/grid-storage-contract.md")
        required = fenced_block(grid_contract, "Required Sections")
        sections = [line.strip() for line in required.splitlines() if line.strip()]

        self.assertIn("12. 项目级访谈 QA 与补材料清单", sections)
        for required_text in [
            "## Standard Report Inputs",
            "facts.jsonl",
            "evidence_matrix.csv",
            "risk_register.csv",
            "cashflow_terms.json",
            "revenue_model.json",
            "source reading notes",
            "OCR/vision artifacts are reading-permission inputs",
        ]:
            self.assertIn(required_text, grid_contract)

    def test_schemas_model_grid_storage_modules_and_external_power_bill(self):
        schemas = read("references/schemas.md")

        for required_text in [
            '"project_type": {"value": "grid_storage"',
            '"external_power_bill"',
            '"feasibility"',
            '"grid_access"',
            '"operator"',
            "project_asset_conditions.json",
            "revenue_model.json",
            "risk_register.csv",
            "modules/external_power_bill/",
        ]:
            self.assertIn(required_text, schemas)

        self.assertNotIn('"power_' + 'bill": {', schemas)
        self.assertNotIn("modules/power_" + "bill/", schemas)

    def test_skill_requires_layer_aware_read_completeness_gate(self):
        skill = read("SKILL.md")

        for required_text in [
            "Layer-aware Read Completeness Gate",
            "text_layer_success != file_read_complete",
            "file_index.jsonl",
            "read_completeness_matrix.csv",
            "vision_jobs.jsonl",
            "page_evidence_index.csv",
            "text_layer_status",
            "page_image_status",
            "embedded_image_count",
            "mixed_layer_suspicion",
            "critical_doc_class",
            "read_completeness",
            "critical_fields_expected",
            "critical_fields_found",
            "critical_fields_missing",
            "合规文件",
            "接入系统方案",
            "接入批复",
            "接入意见",
            "一次接线图",
            ".wps",
            ".docx",
            ".pdf",
            "详见附件",
            "如下图",
            "取得批复",
        ]:
            self.assertIn(required_text, skill)

        self.assertNotIn(
            "OCR/vision/page-image extraction is a baseline reading capability when a document has no usable text layer",
            skill,
        )

    def test_schemas_include_read_completeness_artifacts_and_statuses(self):
        schemas = read("references/schemas.md")

        for required_text in [
            "## file_index.jsonl",
            "## read_completeness_matrix.csv",
            "## vision_jobs.jsonl",
            "## page_evidence_index.csv",
            "## ocr_capability_registry.json",
            "machine-level cached OCR registry",
            "registry_cache_status",
            "last_full_healthcheck_at",
            "freshness_ttl_days",
            "full_healthcheck_trigger",
            "quick_probe",
            "project_preflight_budget_seconds",
            "120",
            "180",
            "text_layer_status",
            "page_image_status",
            "not_attempted",
            "succeeded",
            "failed",
            "empty",
            "partial",
            "not_required",
            "required",
            "pending",
            "critical_doc_class",
            "compliance_pack",
            "certificate_bundle",
            "grid_access_opinion",
            "credit_report",
            "contract",
            "ordinary",
            "read_completeness",
            "text_only",
            "page_vision_ready",
            "complete",
            "critical_fields_missing",
            "negative_claim_guard",
        ]:
            self.assertIn(required_text, schemas)

    def test_skill_uses_cached_ocr_registry_and_project_preflight_not_full_probe_each_run(self):
        skill = read("SKILL.md")

        for required_text in [
            "ocr-scan",
            "scripts/ocr_healthcheck.py",
            "scripts/ocr_preflight.py",
            "scripts/ocr_execute.py",
            "python3 scripts/ocr_healthcheck.py --mode full",
            "python3 scripts/ocr_healthcheck.py --mode quick",
            "python3 scripts/ocr_preflight.py",
            "python3 scripts/ocr_execute.py",
            "ocr_capability_registry.json",
            "ocr_registry_snapshot.json",
            "quick_probe_result.json",
            "machine-level OCR healthcheck cache",
            "/Users/vamlevord/.codex/ocr/ocr_capability_registry.json",
            "Do not run a full OCR toolkit inventory at the start of every project scan",
            "full healthcheck",
            "quick freshness probe",
            "7 days",
            "30 days",
            "Project-level OCR Preflight",
            "120-180 seconds",
            "file type",
            "page count",
            "text length",
            "embedded image count",
            "hash",
            "critical path/name hits",
            "field gaps",
            "vision_jobs.jsonl",
            "page_evidence_index.csv",
            "run_status.json",
            "processing_log.json",
        ]:
            self.assertIn(required_text, skill)

        schemas = read("references/schemas.md")
        for required_text in [
            "scripts/ocr_healthcheck.py",
            "scripts/ocr_preflight.py",
            "scripts/ocr_execute.py",
            "## run_status.json",
            "## processing_log.json",
            "## page_evidence_index.csv",
            "preflight_signals",
            "shared_facility_signals",
        ]:
            self.assertIn(required_text, schemas)

        forbidden = [
            "开局扫描：pdftotext/textutil/strings",
            "Every project scan must inventory OCR tools",
            "run a full OCR capability inventory for every project",
        ]
        for phrase in forbidden:
            self.assertNotIn(phrase, skill)

    def test_layer_awareness_and_key_page_ocr_point_to_active_plan(self):
        skill = read("SKILL.md")

        for required_text in [
            "Active Stabilization Plan",
            "/Users/vamlevord/.gstack/projects/thoughts/lease-project-scan-stabilization-active-plan-20260614.md",
            "basic Layer Awareness / key-page OCR contract has landed",
            "remaining execution and quality work is tracked in the active plan",
        ]:
            self.assertIn(required_text, skill)

        for stale_text in [
            "Deferred Design Items",
            "remain open design items",
            "Do not treat this version as the final detailed Layer Awareness design",
        ]:
            self.assertNotIn(stale_text, skill)

    def test_grid_storage_contract_blocks_strong_negative_claims_when_image_layer_partial(self):
        grid_contract = read("references/grid-storage-contract.md")

        for required_text in [
            "Layer-aware Read Completeness Gate",
            "read_completeness_matrix.csv",
            "page_evidence_index.csv",
            "Negative-claim guard",
            "未定位共用升压站",
            "未定位共用送出线路",
            "未见接入意见",
            "未见运营兜底条款",
            "read_completeness=complete",
            "图像层/附件页",
            "partial_final",
            "access_image_layer=partial",
            "### 共用升压站/外送线路影响分析",
        ]:
            self.assertIn(required_text, grid_contract)

    def test_grid_access_prompt_consumes_read_completeness_and_page_evidence(self):
        prompts = read("references/grid-storage-prompts.md")

        prompt_section = prompts.split("## grid-access-shared-facility-analysis", 1)[1]
        prompt_section = prompt_section.split("## province-benchmark-xlsx-reference", 1)[0]

        for required_text in [
            "[read_completeness_matrix.csv]",
            "[page_evidence_index.csv]",
            "[vision_jobs.jsonl]",
            "text_layer_status",
            "page_image_status",
            "read_completeness",
            "critical_fields_missing",
            "negative-claim guard",
            "access_image_layer=partial",
            "未定位共用升压站",
            "未定位共用送出线路",
            "已读文本层暂未定位",
            "图像层/附件页尚未完整结构化",
        ]:
            self.assertIn(required_text, prompt_section)

    def test_grid_access_c1_contract_is_documented(self):
        skill = read("SKILL.md")
        analyzers = read("references/analyzers.md")
        prompts = read("references/grid-storage-prompts.md")
        grid_contract = read("references/grid-storage-contract.md")
        schemas = read("references/schemas.md")
        combined = "\n".join([skill, analyzers, prompts, grid_contract, schemas])

        for required_text in [
            "A预分析",
            "C1定量面板",
            "A终分析",
            "B Takeaway",
            "grid_access_c1.py",
            "c1_support_assessment.json",
            "c1_scenario_matrix.csv",
            "c1_summary.md",
            "support_status",
            "coverage_status",
            "reconciliation_status",
            "equipment_or_section_limit",
            "comparable_operating_points",
            "compatible_units",
            "evidence_traceability",
            "materiality",
            "monitored_value_mw",
            "limit_mw",
            "headroom_mw",
            "normalized_restricted_power_mw",
            "negative_means_restricted",
            "highest observed within covered rows",
            "通过，有1MW余量",
            "endpoint_loading_difference_mw",
            "storage_action_swing_mw",
        ]:
            self.assertIn(required_text, combined)

    def test_analyzers_split_pv_and_grid_storage_policy_contracts(self):
        analyzers = read("references/analyzers.md")

        for required_text in [
            "## PV Policy Analyzer",
            "## Grid Storage Policy Analyzer",
            "storage_policy_scan.md",
            "storage_policy_data.json",
            "policy_source_index.csv",
            "## Feasibility Analyzer",
            "## Grid Access Analyzer",
            "## Operator Analyzer",
        ]:
            self.assertIn(required_text, analyzers)

        self.assertNotIn("parallel with contract extraction and power-bill " + "OCR", analyzers)

    def test_agent_metadata_mentions_pv_and_grid_storage(self):
        metadata = read("agents/openai.yaml")

        self.assertIn("PV", metadata)
        self.assertIn("grid storage", metadata)
        self.assertIn("already-unzipped", metadata)

    def test_grid_storage_reference_pack_is_complete_and_traceable(self):
        skill = read("SKILL.md")
        entry = read("references/grid-storage-reference-pack.md")
        domain = read("references/grid-storage-domain-reference.md")
        regional = read("references/grid-storage-regional-practice-reference.md")
        evidence = read("references/grid-storage-quant-evidence.csv")
        data = json.loads(read("references/grid-storage-reference-data.json"))

        for required_path in [
            "grid-storage-reference-pack.md",
            "grid-storage-domain-reference.md",
            "grid-storage-regional-practice-reference.md",
            "grid-storage-quant-evidence.csv",
            "grid-storage-reference-data.json",
            "grid-storage-province-revenue-structure.md",
            "grid-storage-evidence-audit.md",
        ]:
            self.assertIn(required_path, skill)
            self.assertIn(required_path, data["reference_files"])

        for required_text in [
            "SRC-PDF-TRAINING",
            "SRC-XLS-BENCHMARK",
            "SHA-256",
            "a4e7c2bfa5b7b6b0dadd0a385b72e2c7a18c5ffa40c64513a2bdcb9946796a5a",
            "faa59f4fd2ec515b9db8b9f94f774180296cb977ea8ff665f7033c019bf87734",
            "quick_takeaway",
            "standard",
            "deep",
            "弱证据",
            "参考资料提示",
            "多来源收益对照",
            "上海",
        ]:
            self.assertIn(required_text, entry)

        for required_text in [
            "Shared substation and outgoing-line review",
            "Market-subject boundary",
            "Physical deliverability",
            "Floor deduction",
            "储能是否作为独立市场主体参与现货和辅助服务？",
        ]:
            self.assertIn(required_text, domain)

        for province in ["宁夏", "甘肃", "山东", "山西", "蒙西", "广东", "浙江", "上海"]:
            self.assertIn(province, regional)

        rows = list(csv.DictReader(evidence.splitlines()))
        self.assertGreaterEqual(len(rows), 240)
        self.assertEqual(list(rows[0].keys()), QUANT_EVIDENCE_V2_HEADER)
        self.assertIn("needs_policy_scan_confirmation", {row["evidence_status"] for row in rows})
        self.assertIn("reference_only", {row["evidence_status"] for row in rows})
        self.assertIn("山西", data["province_benchmarks"])
        self.assertIn("广东", data["province_benchmarks"])
        self.assertIn("上海", data["uncovered_or_low_coverage"])

    def test_grid_storage_quant_evidence_v2_schema_and_controlled_values(self):
        rows = list(csv.DictReader(read("references/grid-storage-quant-evidence.csv").splitlines()))
        schemas = read("references/schemas.md")

        self.assertGreaterEqual(len(rows), 240)
        self.assertEqual(list(rows[0].keys()), QUANT_EVIDENCE_V2_HEADER)
        self.assertIn("## grid-storage-quant-evidence.csv", schemas)
        for field in QUANT_EVIDENCE_V2_HEADER:
            self.assertIn(field, schemas)

        for row in rows:
            for field, allowed in CONTROLLED_VALUES.items():
                self.assertIn(row[field], allowed, f"{row['evidence_id']} has invalid {field}")
            self.assertIn(row["needs_official_confirmation"], {"true", "false"})
            self.assertIn(row["source_conflict"], {"true", "false"})
            self.assertTrue(row["source_hash"], row["evidence_id"])
            self.assertTrue(row["value_raw"], row["evidence_id"])
            self.assertTrue(row["model_context"], row["evidence_id"])
            self.assertTrue(row["evidence_context"], row["evidence_id"])

    def test_grid_storage_xls_benchmark_rows_are_fully_indexed_and_traceable(self):
        rows = list(csv.DictReader(read("references/grid-storage-quant-evidence.csv").splitlines()))
        xls_rows = [row for row in rows if row["source_type"] == "xls_benchmark"]
        provinces = {row["province"] for row in xls_rows}
        metrics_by_province = {}
        for row in xls_rows:
            metrics_by_province.setdefault(row["province"], set()).add(row["metric"])
            self.assertEqual(row["source_sheet"], "Sheet1")
            self.assertTrue(row["source_row"])
            self.assertTrue(row["source_column"])
            self.assertIn("Sheet1 row", row["source_anchor"])
            self.assertEqual(row["scale_mw"], "100")
            self.assertEqual(row["duration_mwh"], "200")

        for province in ["江西", "蒙东", "蒙西", "辽宁", "黑龙江", "吉林", "河北", "甘肃", "宁夏", "山西", "河南", "广东", "山东", "浙江", "四川", "陕西", "安徽", "福建", "广西"]:
            self.assertIn(province, provinces)
            for metric in [
                "annual_revenue_wan",
                "irr_pct",
                "static_payback_years",
                "capacity_fee_wan",
                "spot_spread_yuan_per_mwh",
                "spot_revenue_wan",
                "primary_frequency_wan",
                "secondary_frequency_wan",
                "peak_shaving_wan",
                "main_revenue_model_text",
            ]:
                self.assertIn(metric, metrics_by_province[province], f"{province} missing {metric}")

        shanxi_annual = [
            row for row in xls_rows
            if row["province"] == "山西" and row["metric"] == "annual_revenue_wan"
        ][0]
        self.assertEqual(shanxi_annual["value_raw"], "4284")
        self.assertEqual(shanxi_annual["value_num"], "4284")
        self.assertEqual(shanxi_annual["source_anchor"], "Sheet1 row 4 column 山西")

    def test_grid_storage_reference_data_contains_multi_source_revenue_comparison(self):
        data = json.loads(read("references/grid-storage-reference-data.json"))
        comparison = data["multi_source_revenue_comparisons"]["山西"]
        source_types = {item["口径类型"] for item in comparison}

        self.assertIn("xls_province_benchmark", source_types)
        self.assertIn("pdf_training_case_model", source_types)

        xls = [item for item in comparison if item["口径类型"] == "xls_province_benchmark"][0]
        pdf = [item for item in comparison if item["口径类型"] == "pdf_training_case_model"][0]
        self.assertEqual(xls["总收益"], "4284 万元/年")
        self.assertEqual(pdf["总收益"], "4978 万元/年")
        self.assertIn("source_conflict", pdf)
        self.assertTrue(pdf["source_conflict"])

        markdown = read("references/grid-storage-province-revenue-structure.md")
        self.assertIn("多来源收益对照", markdown)
        self.assertIn("XLS benchmark", markdown)
        self.assertIn("PDF 山西案例", markdown)

        audit = read("references/grid-storage-evidence-audit.md")
        self.assertIn("XLS 覆盖率", audit)
        self.assertIn("source_conflict", audit)

    def test_grid_storage_prompts_are_fixed_and_wired_into_runtime_contracts(self):
        prompts = read("references/grid-storage-prompts.md")
        skill = read("SKILL.md")
        analyzers = read("references/analyzers.md")

        prompt_names = [
            "province-policy-scan",
            "feasibility-revenue-audit",
            "grid-access-shared-facility-analysis",
            "province-benchmark-xlsx-reference",
            "report-fusion",
        ]

        self.assertIn("references/grid-storage-prompts.md", skill)
        self.assertIn("grid-storage-prompts.md", analyzers)
        for prompt_name in prompt_names:
            self.assertIn(f"## {prompt_name}", prompts)
            self.assertIn(prompt_name, skill)
            self.assertIn(prompt_name, analyzers)

        for required_text in [
            "grid-storage-domain-reference.md",
            "grid-storage-reference-pack.md",
            "grid-storage-quant-evidence.csv",
            "grid-storage-reference-data.json",
            "grid-storage-province-revenue-structure.md",
            "弱证据",
            "官方政策",
            "未检索到",
            "未明确规定",
            "source_conflict",
            "多来源收益对照",
            "保留",
            "折减",
            "剔除",
            "待材料回测",
            "暂无法判断",
        ]:
            self.assertIn(required_text, prompts)

        expected_outputs = [
            "modules/policy/storage_policy_scan.md",
            "modules/policy/storage_policy_data.json",
            "modules/policy/policy_source_index.csv",
            "modules/feasibility/revenue_audit.md",
            "modules/grid_access/shared_facility_impact.csv",
            "modules/grid_access/shared_facility_questions.md",
            "modules/grid_access/c1_support_assessment.json",
            "modules/grid_access/c1_scenario_matrix.csv",
            "modules/grid_access/c1_summary.md",
            "modules/policy/province_benchmark_reference.md",
            "modules/policy/province_benchmark_data.json",
            "modules/policy/province_benchmark_rows.csv",
            "重点核验报告.md",
            "risk_register.csv",
            "revenue_model.json",
        ]
        for output_path in expected_outputs:
            self.assertIn(output_path, prompts)

    def test_layer_awareness_p0_hard_contracts_are_documented(self):
        skill = read("SKILL.md")
        schemas = read("references/schemas.md")
        grid_contract = read("references/grid-storage-contract.md")

        for required_text in [
            "page_candidates.jsonl",
            "Deterministic Page Candidate Decision Table",
            "role_required_first_pages",
            "blocking_field_keyword_hit",
            "toc_target_section",
            "image_dense_required_role",
            "field_gap_expansion",
            "Dedup key",
            "Tie-Break Rules",
            "Page Caps By Mode",
            "route precedence",
            "quicklook_render_plus_apple_vision",
            "blocked_no_route",
            "schema_version",
            "legacy_candidate=true",
            "source_hash",
            "stale",
            "Report Permission Evaluator",
            "scoped_claims_required",
            "positive_claims_only",
            "technical_failure_only",
        ]:
            self.assertIn(required_text, schemas + "\n" + skill + "\n" + grid_contract)

    def test_fixture_inventory_and_golden_outputs_are_documented(self):
        schemas = read("references/schemas.md")

        for required_text in [
            "Fixture Inventory",
            "tests/fixtures/lease_project_scan/layer_awareness",
            "wps_access_text_plus_image",
            "pdf_image_xobject_access",
            "docx_embedded_single_line",
            "land_certificate_images",
            "operator_contract_scan_clause",
            "absence_claim_partial_access",
            "test_page_candidate_dedupe_merges_reasons",
            "test_route_fallback_when_primary_degraded",
            "test_report_permission_blocks_absence_claim_on_partial_access",
            "Golden output",
        ]:
            self.assertIn(required_text, schemas)

    def test_grid_storage_report_fusion_addresses_recent_report_feedback(self):
        prompts = read("references/grid-storage-prompts.md")
        grid_contract = read("references/grid-storage-contract.md")

        for required_text in [
            "Obsidian-compatible heading anchors",
            "`[F-002](#f-002)`",
            "`### F-002`",
            "收益假设处理表主表",
            "收益项 | 文件是否测算 | 文件口径 | 模型处理 | reference",
            "宽表禁止",
            "运营合同相对性",
            "我司租赁债权",
            "运营方追索路径",
            "担保能力",
            "现金流传导链",
            "风险事实 -> 租赁债权影响 -> 可执行核验动作",
        ]:
            self.assertIn(required_text, prompts + "\n" + grid_contract)


if __name__ == "__main__":
    unittest.main()
