import csv
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
REPORT_FUSION = SKILL_DIR / "scripts" / "report_fusion.py"
C1_SCRIPT = SKILL_DIR / "scripts" / "grid_access_c1.py"
GOLDEN_REGRESSION = SKILL_DIR / "scripts" / "golden_regression.py"


def load_report_fusion_module():
    spec = importlib.util.spec_from_file_location("lease_project_report_fusion", REPORT_FUSION)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def load_golden_regression_module():
    spec = importlib.util.spec_from_file_location("lease_project_golden_regression", GOLDEN_REGRESSION)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def run_script(script: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(SKILL_DIR),
        text=True,
        capture_output=True,
        check=False,
    )


def write_csv(path: Path, header: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=header)
        writer.writeheader()
        writer.writerows(rows)


def write_minimal_run_artifacts(run_dir: Path) -> None:
    write_csv(
        run_dir / "read_completeness_matrix.csv",
        [
            "file_id",
            "file_name",
            "path",
            "critical_doc_class",
            "text_layer_status",
            "page_image_status",
            "embedded_image_count",
            "page_count",
            "mixed_layer_suspicion",
            "read_completeness",
            "critical_fields_expected",
            "critical_fields_found",
            "critical_fields_missing",
            "negative_claim_guard",
            "required_by_modules",
            "report_permission",
            "notes",
        ],
        [
            {
                "file_id": "FILE-001",
                "file_name": "接入系统方案的意见.wps",
                "path": "接入系统资料/接入系统方案的意见.wps",
                "critical_doc_class": "grid_access_opinion",
                "text_layer_status": "succeeded",
                "page_image_status": "pending",
                "embedded_image_count": "1",
                "page_count": "14",
                "mixed_layer_suspicion": "True",
                "read_completeness": "partial",
                "critical_fields_expected": json.dumps(["接入点", "升压站", "送出线路"], ensure_ascii=False),
                "critical_fields_found": json.dumps(["接入批复文号"], ensure_ascii=False),
                "critical_fields_missing": json.dumps(["升压站", "送出线路"], ensure_ascii=False),
                "negative_claim_guard": "True",
                "required_by_modules": json.dumps(["grid_access"], ensure_ascii=False),
                "report_permission": "scoped_claims_required",
                "notes": "",
            }
        ],
    )
    write_csv(
        run_dir / "page_evidence_index.csv",
        [
            "page_evidence_id",
            "file_id",
            "file_name",
            "page_no",
            "layer_type",
            "extraction_method",
            "locator_text",
            "ocr_text_excerpt",
            "detected_entities",
            "critical_fields_found",
            "confidence",
            "producer",
        ],
        [
            {
                "page_evidence_id": "PE-001",
                "file_id": "FILE-001",
                "file_name": "接入系统方案的意见.wps",
                "page_no": "1",
                "layer_type": "text_layer",
                "extraction_method": "preflight_text_probe",
                "locator_text": "接入系统方案意见",
                "ocr_text_excerpt": "国网山西省电力公司晋电发展〔2025〕1015号。",
                "detected_entities": json.dumps(["晋电发展〔2025〕1015号"], ensure_ascii=False),
                "critical_fields_found": json.dumps(["接入批复文号"], ensure_ascii=False),
                "confidence": "medium",
                "producer": "ocr_preflight",
            }
        ],
    )
    (run_dir / "run_status.json").write_text(
        json.dumps(
            {
                "run_mode": "standard",
                "report_stage_recommendation": "partial_final",
                "report_permissions": [
                    {
                        "file_id": "FILE-001",
                        "document_role": "grid_access_opinion",
                        "permission": "scoped_claims_required",
                        "blocking_fields": ["升压站", "送出线路"],
                        "qa_required": True,
                    }
                ],
                "unfinished_jobs": [
                    {
                        "job_id": "VISION-001",
                        "file_id": "FILE-001",
                        "source_file": "接入系统资料/接入系统方案的意见.wps",
                        "page_range": "11-13",
                        "status": "pending",
                        "blocking_fields": ["升压站", "送出线路"],
                    }
                ],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def write_source_reading_manifest(run_dir: Path) -> None:
    (run_dir / "source_reading_manifest.json").write_text(
        json.dumps(
            {
                "project_type": "grid_storage",
                "critical_files": [
                    {
                        "doc_class": "grid_access",
                        "file": "接入系统方案的意见.wps",
                        "read_method": "text_layer_parser",
                        "read_status": "partial",
                        "excerpts_count": 1,
                        "business_fields_found": ["接入批复文号"],
                        "business_fields_missing": ["升压站", "送出线路"],
                        "used_in_sections": ["5", "12"],
                    }
                ],
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


class ReportFusionRuntimeTest(unittest.TestCase):
    def test_report_fusion_prioritizes_unfinished_vision_qa_by_business_blocking_role(self):
        module = load_report_fusion_module()
        matrix_rows = [
            {
                "file_id": "FILE-ACCESS",
                "critical_doc_class": "grid_access_opinion",
                "critical_fields_missing": json.dumps(["升压站", "送出线路"], ensure_ascii=False),
                "report_permission": "scoped_claims_required",
            },
            {
                "file_id": "FILE-ORDINARY",
                "critical_doc_class": "ordinary",
                "critical_fields_missing": json.dumps(["营业期限"], ensure_ascii=False),
                "report_permission": "scoped_claims_required",
            },
        ]
        run_status = {
            "unfinished_jobs": [
                {
                    "job_id": "VISION-ACCESS",
                    "file_id": "FILE-ACCESS",
                    "source_file": "接入系统资料/接入意见扫描件.pdf",
                    "page_range": "1-2",
                    "status": "failed",
                    "blocking_fields": ["升压站", "送出线路"],
                },
                {
                    "job_id": "VISION-ORDINARY",
                    "file_id": "FILE-ORDINARY",
                    "source_file": "营业执照扫描件.pdf",
                    "page_range": "1",
                    "status": "failed",
                    "blocking_fields": ["营业期限"],
                },
            ]
        }

        qa_rows = module.qa_rows_from_runtime(Path("/unused"), matrix_rows, run_status)

        by_file_id = {row["file_id"]: row for row in qa_rows}
        self.assertEqual(by_file_id["FILE-ACCESS"]["priority"], "P0")
        self.assertEqual(by_file_id["FILE-ACCESS"]["qa_type_label"], "业务补材料/核验")
        self.assertNotIn("FILE-ORDINARY", by_file_id)

    def test_report_fusion_emits_report_qa_and_resolvable_obsidian_anchors(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            write_minimal_run_artifacts(run_dir)
            write_source_reading_manifest(run_dir)
            (run_dir / "modules" / "feasibility").mkdir(parents=True)
            (run_dir / "modules" / "feasibility" / "revenue_audit.json").write_text(
                json.dumps(
                    {
                        "revenue_assumptions": [
                            {
                                "item": "现货套利",
                                "file_calculated": True,
                                "file_basis": "可研按调峰补偿测算1200万元/年。",
                                "model_treatment": "剔除调峰，改用节点15min价差回测。",
                                "reference": "F-001",
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            write_csv(
                run_dir / "risk_register.csv",
                ["risk_fact", "lease_debt_impact", "action", "reference"],
                [
                    {
                        "risk_fact": "运营合同为两方结构，未见我司作为运营合同相对方。",
                        "lease_debt_impact": "我司直接债权仍指向承租人租金，运营方兜底兑现路径需另行确认。",
                        "action": "核验运营合同、收费权质押通知、账户监管安排和担保主体资产。",
                        "reference": "F-001",
                    }
                ],
            )

            result = run_script(REPORT_FUSION, "--run", str(run_dir), "--project-name", "山西娄烦储实")

            self.assertEqual(result.returncode, 0, result.stderr)
            report_path = run_dir / "重点核验报告.md"
            qa_md = run_dir / "modules" / "report_fusion" / "project_qa_checklist.md"
            qa_csv = run_dir / "modules" / "report_fusion" / "project_qa_checklist.csv"
            self.assertTrue(report_path.exists())
            self.assertTrue(qa_md.exists())
            self.assertTrue(qa_csv.exists())

            report = report_path.read_text(encoding="utf-8")
            self.assertIn("## 6. 收益模式与测算复核", report)
            self.assertIn("### 6.2 收益项复核与模型处理表", report)
            self.assertIn("收益项 | 可研是否测算 | 可研金额/公式 | 现行政策/市场规则 | 模型处理 | 重算方法/核验动作 | reference", report)
            self.assertIn("运营合同为两方结构", report)
            self.assertIn("风险事实 -> 租赁债权影响 -> 可执行核验动作", report)
            self.assertIn("[F-001](#f-001)", report)
            self.assertIn("### F-001", report)
            cited = set(re.findall(r"\[([FE]-\d{3})\]\(#[fe]-\d{3}\)", report))
            headings = set(re.findall(r"^### ([FE]-\d{3})$", report, re.M))
            self.assertTrue(cited)
            self.assertTrue(cited.issubset(headings))

            qa_text = qa_md.read_text(encoding="utf-8")
            self.assertIn("升压站", qa_text)
            self.assertIn("送出线路", qa_text)
            self.assertIn("接入系统资料/接入系统方案的意见.wps", qa_text)
            qa_rows = list(csv.DictReader(qa_csv.read_text(encoding="utf-8").splitlines()))
            self.assertTrue(any(row["qa_type_label"] == "业务补材料/核验" for row in qa_rows))
            self.assertTrue((run_dir / "modules" / "report_fusion" / "project_qa_generation_summary.json").exists())

    def test_report_fusion_normalizes_revenue_table_columns_and_legacy_wording(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            write_minimal_run_artifacts(run_dir)
            write_source_reading_manifest(run_dir)
            (run_dir / "modules" / "feasibility").mkdir(parents=True)
            (run_dir / "modules" / "feasibility" / "revenue_audit.json").write_text(
                json.dumps(
                    {
                        "revenue_assumptions": [
                            {
                                "收益项": "二次调频",
                                "可研是否测算": "未测算",
                                "文件口径": "可研未列示二次调频测算。",
                                "model_treatment": "暂无法判断",
                                "benchmark_reference": "E-002",
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            result = run_script(REPORT_FUSION, "--run", str(run_dir), "--project-name", "山西娄烦储实")

            self.assertEqual(result.returncode, 0, result.stderr)
            report = (run_dir / "重点核验报告.md").read_text(encoding="utf-8")
            self.assertIn("| 二次调频 | - | 可研未列示二次调频测算。 | 未定位现行政策/市场规则。 | 无法判断 | 请补充二次调频准入材料、调用记录、结算单和运营方策略说明。 | [E-002](#e-002) |", report)
            self.assertNotIn("benchmark_reference", report)
            self.assertNotIn("暂无法判断", report)

    def test_report_fusion_blocks_customer_report_when_only_ocr_artifacts_exist(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            write_csv(
                run_dir / "read_completeness_matrix.csv",
                [
                    "file_id",
                    "file_name",
                    "path",
                    "critical_doc_class",
                    "text_layer_status",
                    "page_image_status",
                    "embedded_image_count",
                    "page_count",
                    "mixed_layer_suspicion",
                    "read_completeness",
                    "critical_fields_expected",
                    "critical_fields_found",
                    "critical_fields_missing",
                    "negative_claim_guard",
                    "required_by_modules",
                    "report_permission",
                    "notes",
                ],
                [
                    {
                        "file_id": "FILE-FEASIBILITY",
                        "file_name": "20260226 惠来储能站可研报告（30亩）合稿 V10.pdf",
                        "path": "5、项目资料/1、20260226 惠来储能站可研报告（30亩）合稿 V10.pdf",
                        "critical_doc_class": "feasibility_report",
                        "text_layer_status": "succeeded",
                        "page_image_status": "failed",
                        "embedded_image_count": "1",
                        "page_count": "289",
                        "mixed_layer_suspicion": "True",
                        "read_completeness": "partial",
                        "critical_fields_expected": json.dumps(["收益项", "金额", "公式", "引用期间"], ensure_ascii=False),
                        "critical_fields_found": "[]",
                        "critical_fields_missing": json.dumps(["收益项", "金额", "公式", "引用期间"], ensure_ascii=False),
                        "negative_claim_guard": "True",
                        "required_by_modules": json.dumps(["feasibility"], ensure_ascii=False),
                        "report_permission": "scoped_claims_required",
                        "notes": "",
                    },
                    {
                        "file_id": "FILE-POLICY",
                        "file_name": "广东省能源局关于做好我省2025年度第二批新型储能电站项目建设论证及并网接入有关工作的函(1).pdf",
                        "path": "5、项目资料/接入/4、广东省能源局关于做好我省2025年度第二批新型储能电站项目建设论证及并网接入有关工作的函(1).pdf",
                        "critical_doc_class": "grid_access_opinion",
                        "text_layer_status": "succeeded",
                        "page_image_status": "failed",
                        "embedded_image_count": "1",
                        "page_count": "5",
                        "mixed_layer_suspicion": "True",
                        "read_completeness": "partial",
                        "critical_fields_expected": json.dumps(["文件名称", "发文主体", "时间", "项目名称"], ensure_ascii=False),
                        "critical_fields_found": "[]",
                        "critical_fields_missing": json.dumps(["文件名称", "发文主体", "时间", "项目名称"], ensure_ascii=False),
                        "negative_claim_guard": "True",
                        "required_by_modules": json.dumps(["policy", "grid_access"], ensure_ascii=False),
                        "report_permission": "scoped_claims_required",
                        "notes": "",
                    },
                ],
            )
            write_csv(
                run_dir / "page_evidence_index.csv",
                [
                    "page_evidence_id",
                    "file_id",
                    "file_name",
                    "page_no",
                    "layer_type",
                    "extraction_method",
                    "locator_text",
                    "ocr_text_excerpt",
                    "detected_entities",
                    "critical_fields_found",
                    "confidence",
                    "producer",
                ],
                [],
            )
            (run_dir / "run_status.json").write_text(
                json.dumps(
                    {
                        "report_stage_recommendation": "partial_final",
                        "ocr_execution": {
                            "jobs_total": 2,
                            "jobs_completed": 0,
                            "jobs_failed": 2,
                            "duration_seconds": 1.2,
                        },
                        "unfinished_jobs": [],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            result = run_script(REPORT_FUSION, "--run", str(run_dir), "--project-name", "蔚能惠来")

            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertFalse((run_dir / "重点核验报告.md").exists())
            blocked = json.loads((run_dir / "report_fusion_blocked.json").read_text(encoding="utf-8"))
            self.assertEqual(blocked["status"], "blocked_missing_business_inputs")
            self.assertIn("facts.jsonl", blocked["required_next_inputs"])
            self.assertIn("evidence_matrix.csv", blocked["required_next_inputs"])
            self.assertIn("revenue_model.json", blocked["required_next_inputs"])
            self.assertIn("agent source reading", blocked["next_step"])

    def test_report_fusion_blocks_when_business_artifacts_exist_without_source_reading_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            write_minimal_run_artifacts(run_dir)
            (run_dir / "facts.jsonl").write_text(
                json.dumps({"fact_id": "FCT-001", "text": "已定位运营合同保底。"}, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            write_csv(
                run_dir / "evidence_matrix.csv",
                ["evidence_id", "source_file", "claim", "reference"],
                [
                    {
                        "evidence_id": "F-001",
                        "source_file": "运营合同.docx",
                        "claim": "年保障基准值5,500万元。",
                        "reference": "F-001",
                    }
                ],
            )
            (run_dir / "revenue_model.json").write_text(
                json.dumps({"revenue_items": ["运营兜底差额补足"]}, ensure_ascii=False),
                encoding="utf-8",
            )

            result = run_script(REPORT_FUSION, "--run", str(run_dir), "--project-name", "蔚能惠来")

            self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
            self.assertFalse((run_dir / "重点核验报告.md").exists())
            blocked = json.loads((run_dir / "report_fusion_blocked.json").read_text(encoding="utf-8"))
            self.assertEqual(blocked["status"], "blocked_missing_business_inputs")
            self.assertIn("source_reading_manifest.json", blocked["required_next_inputs"])
            self.assertIn("agent source reading", blocked["next_step"])

    def test_report_fusion_maps_policy_and_benchmark_into_revenue_review_contract(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            write_minimal_run_artifacts(run_dir)
            write_source_reading_manifest(run_dir)

            feasibility_dir = run_dir / "modules" / "feasibility"
            feasibility_dir.mkdir(parents=True)
            (feasibility_dir / "revenue_audit.json").write_text(
                json.dumps(
                    {
                        "revenue_assumptions": [
                            {
                                "item": "调峰/保供",
                                "file_calculated": True,
                                "file_basis": "可研按调峰补偿测算780万元/年。",
                                "current_policy_rule": "山西现行市场规则未将调峰列为独立储能主要结算收益。",
                                "model_treatment": "剔除",
                                "recalculation_action": "从现金流主收益中剔除调峰收入，改由现货套利、一次调频、二次调频和容量补偿重算。",
                                "reference": "E-001",
                            },
                            {
                                "item": "现货套利",
                                "file_calculated": False,
                                "file_basis": "可研未提供节点15min价差回测。",
                                "reference": "E-002",
                            },
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            policy_dir = run_dir / "modules" / "policy"
            policy_dir.mkdir(parents=True)
            (policy_dir / "storage_policy_data.json").write_text(
                json.dumps(
                    {
                        "province": "山西",
                        "sources": [
                            {
                                "source_title": "山西省电力市场规则体系（V16.0）",
                                "issuer": "山西电力交易中心",
                                "publish_date": "2026-05-31",
                                "official_url": "https://pmos.sx.sgcc.com.cn/rules/v16",
                                "applicable_revenue_channel": ["现货套利", "一次调频", "二次调频"],
                                "summary": "独立储能参与现货和辅助服务市场，收益测算应以现货价差和辅助服务结算为核心。",
                            }
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (policy_dir / "province_benchmark_data.json").write_text(
                json.dumps(
                    {
                        "province": "山西",
                        "same_province_xls_pdf_hit": True,
                        "multi_source_revenue_comparison": [
                            {
                                "source_label": "XLS benchmark",
                                "scale": "100MW/200MWh",
                                "total_revenue": "4284 万元/年",
                                "revenue_structure": "现货套利、一次调频、二次调频",
                                "project_hint": "山西同省弱证据显示主收益应围绕现货和调频拆分。",
                                "reference": "E-002",
                            }
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            result = run_script(REPORT_FUSION, "--run", str(run_dir), "--project-name", "长治协鑫")

            self.assertEqual(result.returncode, 0, result.stderr)
            report = (run_dir / "重点核验报告.md").read_text(encoding="utf-8")
            self.assertIn("### 6.2 收益项复核与模型处理表", report)
            self.assertIn("收益项 | 可研是否测算 | 可研金额/公式 | 现行政策/市场规则 | 模型处理 | 重算方法/核验动作 | reference", report)
            self.assertIn("| 调峰/保供 | ✓ | 可研按调峰补偿测算780万元/年。 | 山西现行市场规则未将调峰列为独立储能主要结算收益。 | 剔除 | 从现金流主收益中剔除调峰收入，改由现货套利、一次调频、二次调频和容量补偿重算。 | [E-001](#e-001) |", report)
            self.assertIn("| 现货套利 | - | 可研未提供节点15min价差回测。 | 山西省电力市场规则体系（V16.0）：独立储能参与现货和辅助服务市场，收益测算应以现货价差和辅助服务结算为核心。 | 待材料回测 | 索取过去一年节点/分区15min电价、充放电策略、限充限放记录和结算单后重算。 | [E-002](#e-002) |", report)
            self.assertIn("XLS benchmark", report)

    def test_report_fusion_renders_available_benchmark_rows_even_without_xls_pdf_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            write_minimal_run_artifacts(run_dir)
            write_source_reading_manifest(run_dir)
            policy_dir = run_dir / "modules" / "policy"
            policy_dir.mkdir(parents=True)
            (policy_dir / "province_benchmark_data.json").write_text(
                json.dumps(
                    {
                        "province": "山西",
                        "same_province_xls_pdf_hit": False,
                        "multi_source_revenue_comparison": [
                            {
                                "source_label": "PDF case model",
                                "scale": "100MW/200MWh",
                                "total_revenue": "367 万元/年",
                                "revenue_structure": "二次调频",
                                "project_hint": "作为同省弱证据，仍需项目文件和官方政策校准。",
                                "reference": "E-001",
                            }
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            result = run_script(REPORT_FUSION, "--run", str(run_dir), "--project-name", "潇河")

            self.assertEqual(result.returncode, 0, result.stderr)
            report = (run_dir / "重点核验报告.md").read_text(encoding="utf-8")
            self.assertIn("### 6.1 多来源收益对照表（弱证据）", report)
            self.assertIn("PDF case model", report)
            self.assertIn("[E-001](#e-001)", report)

    def test_report_fusion_uses_policy_sources_as_revenue_fallback_references(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            write_minimal_run_artifacts(run_dir)
            write_source_reading_manifest(run_dir)
            policy_dir = run_dir / "modules" / "policy"
            policy_dir.mkdir(parents=True)
            (policy_dir / "storage_policy_data.json").write_text(
                json.dumps(
                    {
                        "province": "广东",
                        "sources": [
                            {
                                "source_title": "广东省新型储能参与电力市场交易实施方案",
                                "issuer": "广东省能源局",
                                "publish_date": "2026-03-20",
                                "official_url": "https://drc.gd.gov.cn/storage-market",
                                "applicable_revenue_channel": ["现货套利", "容量补偿"],
                                "summary": "新型储能可按市场规则参与现货、电能量和容量相关机制。",
                            },
                            {
                                "source_title": "南方区域电力辅助服务市场交易规则",
                                "issuer": "南方能源监管局",
                                "publish_date": "2026-02-10",
                                "official_url": "https://nfj.nea.gov.cn/market/rules",
                                "applicable_revenue_channel": ["一次调频", "二次调频"],
                                "summary": "储能参与辅助服务需满足准入、调用、考核和结算要求。",
                            },
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            result = run_script(REPORT_FUSION, "--run", str(run_dir), "--project-name", "蔚能惠来")

            self.assertEqual(result.returncode, 0, result.stderr)
            report = (run_dir / "重点核验报告.md").read_text(encoding="utf-8")
            self.assertIn("| 现货套利/容量补偿 | - | 项目文件未定位结构化收益测算。 | 广东省新型储能参与电力市场交易实施方案", report)
            self.assertIn("| 一次调频/二次调频 | - | 项目文件未定位结构化收益测算。 | 南方区域电力辅助服务市场交易规则", report)
            self.assertIn("[E-001](#e-001)", report)
            self.assertIn("[E-002](#e-002)", report)

    def test_report_fusion_derives_policy_gap_rows_from_revenue_assumptions(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            write_minimal_run_artifacts(run_dir)
            write_source_reading_manifest(run_dir)
            feasibility_dir = run_dir / "modules" / "feasibility"
            feasibility_dir.mkdir(parents=True)
            (feasibility_dir / "revenue_audit.json").write_text(
                json.dumps(
                    {
                        "revenue_assumptions": [
                            {
                                "item": "二次调频辅助服务",
                                "file_calculated": True,
                                "file_basis": "项目收益核心需重点核验二次调频准入、里程、性能系数和调用概率。",
                                "model_treatment": "保留但按当地二次调频细则重算。",
                                "reference": "F-001",
                            },
                            {
                                "item": "容量补偿/容量电价",
                                "file_calculated": False,
                                "file_basis": "资料需结合国家新型储能价格机制和地方执行口径判断。",
                                "model_treatment": "无法判断。",
                                "reference": "F-001",
                            },
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            policy_dir = run_dir / "modules" / "policy"
            policy_dir.mkdir(parents=True)
            (policy_dir / "storage_policy_data.json").write_text(
                json.dumps({"province": "山西", "source_count": 0, "sources": []}, ensure_ascii=False),
                encoding="utf-8",
            )

            result = run_script(REPORT_FUSION, "--run", str(run_dir), "--project-name", "潇河")

            self.assertEqual(result.returncode, 0, result.stderr)
            report = (run_dir / "重点核验报告.md").read_text(encoding="utf-8")
            section_8 = report.split("## 8. 省级政策与市场机制扫描", 1)[1].split("## 10.", 1)[0]
            self.assertIn("待补官方来源", section_8)
            self.assertIn("二次调频辅助服务", section_8)
            self.assertIn("容量补偿/容量电价", section_8)
            self.assertGreaterEqual(section_8.count("[F-001](#f-001)"), 2)

    def test_report_fusion_renders_access_and_policy_contract_sections_from_module_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            write_minimal_run_artifacts(run_dir)
            write_source_reading_manifest(run_dir)

            grid_access_dir = run_dir / "modules" / "grid_access"
            grid_access_dir.mkdir(parents=True)
            (grid_access_dir / "grid_access_facts.json").write_text(
                json.dumps(
                    {
                        "access_items": [
                            {
                                "item": "接入节点",
                                "located_info": "拟接入屯留站220kV侧。",
                                "risk_meaning": "接入节点决定现货出清节点和辅助服务可交付边界。",
                                "reference": "F-001",
                            },
                            {
                                "item": "共用升压站/送出线路",
                                "located_info": "项目经屯留协鑫220kV升压站接入，送出工程另行核准。",
                                "risk_meaning": "共用设施故障、检修或权属边界会影响放电能力和运营兜底扣减。",
                                "reference": "F-001",
                            },
                        ],
                        "shared_facility_conclusion": "已触发共用升压站和送出工程核验，需补共用设施使用协议、一次接线图和计量边界。",
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            policy_dir = run_dir / "modules" / "policy"
            policy_dir.mkdir(parents=True)
            (policy_dir / "storage_policy_data.json").write_text(
                json.dumps(
                    {
                        "province": "山西",
                        "sources": [
                            {
                                "source_id": "POL-001",
                                "source_title": "山西省电力市场规则体系（V16.0）",
                                "issuer": "山西电力交易中心",
                                "publish_date": "2026-05-31",
                                "official_url": "https://pmos.sx.sgcc.com.cn/rules/v16",
                                "applicable_revenue_channel": ["现货套利", "一次调频", "二次调频"],
                                "summary": "独立储能参与现货和辅助服务市场的交易规则。",
                            }
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            result = run_script(REPORT_FUSION, "--run", str(run_dir), "--project-name", "长治协鑫")

            self.assertEqual(result.returncode, 0, result.stderr)
            report = (run_dir / "重点核验报告.md").read_text(encoding="utf-8")
            self.assertIn("## 5. 接入系统、潮流与断面分析", report)
            self.assertIn("物理约束（线路、主变、断面限值）", report)
            self.assertIn("调度约束（限充、限放、AGC上下限、SOC预留）", report)
            self.assertIn("市场约束（现货出清、辅助服务可交付性）", report)
            self.assertIn("收益约束（价差、调用小时、考核扣减）", report)
            self.assertIn("| 项目 | 已定位信息 | 风控含义 | 证据 |", report)
            self.assertIn("拟接入屯留站220kV侧", report)
            self.assertIn("共用设施故障、检修或权属边界", report)
            self.assertIn("共用设施使用协议、一次接线图和计量边界", report)
            self.assertIn("## 8. 省级政策与市场机制扫描", report)
            self.assertIn("| 政策方向 | 现行规则 | 适用项目/收益项 | 文件全称及文号 | 发文机关 | 发布日期 | 官方链接 | reference |", report)
            self.assertIn("山西省电力市场规则体系（V16.0）", report)
            self.assertIn("山西电力交易中心", report)
            self.assertIn("https://pmos.sx.sgcc.com.cn/rules/v16", report)
            self.assertIn("[E-001](#e-001)", report)
            self.assertIn("### E-001", report)

    def test_report_fusion_renders_project_level_interview_qa_section(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            write_minimal_run_artifacts(run_dir)
            write_source_reading_manifest(run_dir)
            write_csv(
                run_dir / "risk_register.csv",
                ["risk_fact", "lease_debt_impact", "action", "reference"],
                [
                    {
                        "risk_fact": "接入系统图像层未闭合。",
                        "lease_debt_impact": "接入边界影响收益兑现和租赁债权现金流。",
                        "action": "访谈电网和业主，补接入意见、一次图和计量边界。",
                        "reference": "F-001",
                    }
                ],
            )

            result = run_script(REPORT_FUSION, "--run", str(run_dir), "--project-name", "广西兴业储能")

            self.assertEqual(result.returncode, 0, result.stderr)
            report = (run_dir / "重点核验报告.md").read_text(encoding="utf-8")
            self.assertIn("## 12. 项目级访谈 QA 与补材料清单", report)
            self.assertIn("| QA ID | 类型 | 文件 | 访谈/补材料问题 | 优先级 | reference |", report)
            self.assertIn("QA-001", report)
            self.assertIn("接入系统方案的意见.wps", report)
            self.assertIn("升压站", report)
            self.assertIn("送出线路", report)

    def test_report_fusion_runtime_with_business_inputs_passes_golden_quality_gate(self):
        golden = load_golden_regression_module()
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            write_minimal_run_artifacts(run_dir)
            write_source_reading_manifest(run_dir)
            write_csv(
                run_dir / "page_evidence_index.csv",
                [
                    "page_evidence_id",
                    "file_id",
                    "file_name",
                    "page_no",
                    "layer_type",
                    "extraction_method",
                    "locator_text",
                    "ocr_text_excerpt",
                    "detected_entities",
                    "critical_fields_found",
                    "confidence",
                    "producer",
                ],
                [
                    {
                        "page_evidence_id": "PE-001",
                        "file_id": "FILE-001",
                        "file_name": "潇河接入系统报告（一次）.pdf",
                        "page_no": "12",
                        "layer_type": "page_image",
                        "extraction_method": "apple_vision",
                        "locator_text": "接入新西殿500kV变电站，线路π接辛庄。",
                        "ocr_text_excerpt": "潇河项目接入新西殿500kV变电站，送出线路π接辛庄，需核验断面、N-1、调度和关口计量安排。",
                        "detected_entities": json.dumps(["新西殿500kV变电站", "送出线路π接辛庄"], ensure_ascii=False),
                        "critical_fields_found": json.dumps(["接入点", "送出线路", "电压等级"], ensure_ascii=False),
                        "confidence": "medium",
                        "producer": "ocr_execute",
                    },
                    {
                        "page_evidence_id": "PE-002",
                        "file_id": "FILE-001",
                        "file_name": "潇河接入系统消纳分析报告.pdf",
                        "page_no": "18",
                        "layer_type": "page_image",
                        "extraction_method": "document_vision",
                        "locator_text": "断面约束和调度运行校核。",
                        "ocr_text_excerpt": "接入系统消纳分析提示断面约束、N-1 校核、调度运行和关口计量需联动收益测算复核。",
                        "detected_entities": json.dumps(["断面约束", "N-1 校核", "关口计量"], ensure_ascii=False),
                        "critical_fields_found": json.dumps(["断面", "调度", "关口计量"], ensure_ascii=False),
                        "confidence": "medium",
                        "producer": "ocr_execute",
                    },
                ],
            )
            policy_dir = run_dir / "modules" / "policy"
            policy_dir.mkdir(parents=True)
            (policy_dir / "storage_policy_data.json").write_text(
                json.dumps(
                    {
                        "province": "山西",
                        "sources": [
                            {
                                "source_title": "山西省电力市场规则体系（V16.0）",
                                "issuer": "山西电力交易中心",
                                "publish_date": "2026-05-31",
                                "official_url": "https://pmos.sx.sgcc.com.cn/rules/v16",
                                "applicable_revenue_channel": ["现货套利", "一次调频"],
                                "summary": "独立储能参与现货和辅助服务市场，收益测算应以现货价差和辅助服务结算为核心。",
                            },
                            {
                                "source_title": "山西独立储能参与电力市场交易实施细则",
                                "issuer": "山西省能源局",
                                "publish_date": "2026-01-15",
                                "official_url": "https://nyj.shanxi.gov.cn/storage-market",
                                "applicable_revenue_channel": ["二次调频", "容量补偿"],
                                "summary": "独立储能按并网容量、可用率和调用记录参与辅助服务和容量类收益结算。",
                            },
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (policy_dir / "province_benchmark_data.json").write_text(
                json.dumps(
                    {
                        "province": "山西",
                        "same_province_xls_pdf_hit": True,
                        "multi_source_revenue_comparison": [
                            {
                                "source_label": "XLS benchmark",
                                "scale": "100MW/200MWh",
                                "total_revenue": "4284 万元/年",
                                "revenue_structure": "现货套利、一次调频、二次调频",
                                "project_hint": "同省弱证据提示收益主线应围绕现货和调频。",
                                "reference": "E-001",
                            },
                            {
                                "source_label": "PDF case model",
                                "scale": "100MW/200MWh",
                                "total_revenue": "4978 万元/年",
                                "revenue_structure": "现货套利、容量补偿、辅助服务",
                                "project_hint": "PDF 案例与 XLS benchmark 存在 source_conflict，应保留冲突并回测。",
                                "reference": "E-002",
                            },
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            result = run_script(REPORT_FUSION, "--run", str(run_dir), "--project-name", "潇河")

            self.assertEqual(result.returncode, 0, result.stderr)
            verdict = golden.evaluate_case("fallback", run_dir / "重点核验报告.md", run_dir / "run_status.json")

        self.assertEqual(verdict["status"], "passed", json.dumps(verdict, ensure_ascii=False, indent=2))

    def test_report_fusion_renders_c1_takeaway_cards_and_full_matrix(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            write_minimal_run_artifacts(run_dir)
            write_source_reading_manifest(run_dir)
            grid_access_dir = run_dir / "modules" / "grid_access"
            grid_access_dir.mkdir(parents=True, exist_ok=True)
            (grid_access_dir / "grid_access_facts.json").write_text(
                json.dumps(
                    {
                        "access_items": [
                            {
                                "item": "接入节点",
                                "located_info": "项目接入220kV碧山站。",
                                "risk_meaning": "接入节点决定运行边界和收益兑现。",
                                "reference": "F-001",
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            assessment = {
                "schema_version": "grid_access_c1.v1",
                "support_status": "supported",
                "coverage_status": "partial",
                "reconciliation_status": "conflicted",
                "threshold": "medium",
                "blockers": [],
                "source_conflicts": [{"message": "表4.4-6与正文受限口径待核对", "source_locator": "表4.4-6"}],
                "takeaway_candidates": [
                    {
                        "scenario_id": "2027-summer-n2-bishan-luntou",
                        "monitored_object": "碧山—沦头单回",
                        "constraint_layer": "near_area_power_flow",
                    }
                ],
            }
            (grid_access_dir / "c1_support_assessment.json").write_text(
                json.dumps(assessment, ensure_ascii=False), encoding="utf-8"
            )
            headers = [
                "scenario_id", "year", "season", "operation_mode", "outage_equipment", "monitored_object",
                "monitored_object_type", "constraint_layer", "analysis_method", "limit_basis", "action",
                "storage_power_mw", "monitored_value_type", "monitored_value_mw", "limit_mw",
                "source_resolution_mw", "boundary_tolerance_mw", "reported_utilization_pct",
                "calculated_utilization_pct", "utilization_rounding_consistent", "headroom_mw",
                "reported_constraint_value_mw", "constraint_value_semantics", "normalized_restricted_power_mw",
                "physical_status", "flow_direction", "comparison_basis", "endpoint_loading_difference_mw",
                "storage_action_swing_mw", "endpoint_order", "charge_vs_baseline_mw", "discharge_vs_baseline_mw",
                "action_effect", "evidence_id", "pdf_page", "printed_page", "source_locator", "source_conflict",
            ]
            write_csv(
                grid_access_dir / "c1_scenario_matrix.csv",
                headers,
                [
                    {
                        "scenario_id": "2027-summer-n2-bishan-luntou",
                        "year": "2027",
                        "season": "summer_peak",
                        "operation_mode": "N-2",
                        "outage_equipment": "增城—碧山双回",
                        "monitored_object": "碧山—沦头单回",
                        "monitored_object_type": "line",
                        "constraint_layer": "near_area_power_flow",
                        "analysis_method": "power_flow",
                        "limit_basis": "断面负载能力",
                        "action": "charge",
                        "storage_power_mw": "100",
                        "monitored_value_type": "active_power_flow",
                        "monitored_value_mw": "381",
                        "limit_mw": "550",
                        "source_resolution_mw": "1",
                        "boundary_tolerance_mw": "0.5",
                        "reported_utilization_pct": "69",
                        "calculated_utilization_pct": "69.272727",
                        "utilization_rounding_consistent": "true",
                        "headroom_mw": "169",
                        "reported_constraint_value_mw": "0",
                        "constraint_value_semantics": "explicit_restricted_power",
                        "normalized_restricted_power_mw": "0",
                        "physical_status": "通过，有余量",
                        "comparison_basis": "equal_power_charge_discharge_endpoints",
                        "endpoint_loading_difference_mw": "106",
                        "storage_action_swing_mw": "200",
                        "endpoint_order": "charge_endpoint_higher",
                        "action_effect": "endpoint_order_only",
                        "evidence_id": "F-001",
                        "pdf_page": "93",
                        "printed_page": "82",
                        "source_locator": "表6.6-2",
                        "source_conflict": "",
                    }
                ],
            )
            (grid_access_dir / "c1_summary.md").write_text("# C1\n", encoding="utf-8")

            result = run_script(REPORT_FUSION, "--run", str(run_dir), "--project-name", "斯拓恩碧山站")

            self.assertEqual(result.returncode, 0, result.stderr)
            report = (run_dir / "重点核验报告.md").read_text(encoding="utf-8")
            self.assertIn("### 接入系统场景卡片", report)
            self.assertIn("C1支持性判断：支持；场景覆盖：部分；表格与正文口径：存在冲突；采用中等门槛。", report)
            self.assertIn("| 项目 | 已定位信息 | 风控含义 | 证据 |", report)
            self.assertIn("381MW", report)
            self.assertIn("381MW / 550MW", report)
            self.assertIn("169MW", report)
            self.assertIn("### C1全量定量面板", report)
            self.assertIn("监测值", report)
            self.assertIn("储能动作", report)
            self.assertIn("证据定位", report)
            self.assertIn("93", report)
            self.assertIn("表4.4-6与正文受限口径待核对", report)
            self.assertNotIn("station_transformer_balance", report)
            self.assertNotIn("summer_peak", report)

    def test_report_fusion_fuses_bishan_source_anchored_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            write_minimal_run_artifacts(run_dir)
            write_source_reading_manifest(run_dir)
            grid_access_dir = run_dir / "modules" / "grid_access"
            grid_access_dir.mkdir(parents=True, exist_ok=True)
            fixture = SKILL_DIR / "tests" / "fixtures" / "grid_access_bishan_facts.json"
            (grid_access_dir / "grid_access_facts.json").write_text(fixture.read_text(encoding="utf-8"), encoding="utf-8")

            c1_result = run_script(C1_SCRIPT, "--run", str(run_dir))
            self.assertEqual(c1_result.returncode, 0, c1_result.stderr)
            fusion_result = run_script(REPORT_FUSION, "--run", str(run_dir), "--project-name", "斯拓恩碧山站")

            self.assertEqual(fusion_result.returncode, 0, fusion_result.stderr)
            report = (run_dir / "重点核验报告.md").read_text(encoding="utf-8")
            self.assertIn("C1支持性判断：支持；场景覆盖：部分；表格与正文口径：存在冲突；采用中等门槛。", report)
            self.assertIn("1329MW", report)
            self.assertIn("1MW", report)
            self.assertIn("381MW / 550MW", report)
            self.assertIn("169MW", report)
            self.assertIn("13MW", report)
            self.assertIn("67MW", report)
            self.assertIn("431MW / 518MW", report)
            self.assertIn("585MW / 518MW", report)
            self.assertIn("约87MW", report)
            self.assertIn("约33MW", report)
            self.assertIn("充电指令需按约33MW执行", report)
            self.assertIn("SOC回补", report)
            self.assertIn("#### 4. 调度指令如何进入现金流", report)
            self.assertIn("表6.6-2", report)
            self.assertIn("表6.6-3", report)
            self.assertNotIn("station_transformer_balance", report)
            self.assertNotIn("near_area_power_flow", report)
            self.assertNotIn("monitored_value_mw", report)
            self.assertNotIn("storage_power_mw", report)


if __name__ == "__main__":
    unittest.main()
