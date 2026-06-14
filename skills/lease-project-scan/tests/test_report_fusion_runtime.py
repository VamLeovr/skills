import csv
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
REPORT_FUSION = SKILL_DIR / "scripts" / "report_fusion.py"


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


class ReportFusionRuntimeTest(unittest.TestCase):
    def test_report_fusion_emits_report_qa_and_resolvable_obsidian_anchors(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            write_minimal_run_artifacts(run_dir)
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
            self.assertIn("### 6.2 收益假设处理表", report)
            self.assertIn("收益项 | 文件是否测算 | 文件口径 | 模型处理 | reference", report)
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
            self.assertTrue(any(row["qa_type"] == "ocr_gap" for row in qa_rows))

    def test_report_fusion_normalizes_revenue_table_columns_and_legacy_wording(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir()
            write_minimal_run_artifacts(run_dir)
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
            self.assertIn("| 二次调频 | - | 可研未列示二次调频测算。 | 无法判断 | [E-002](#e-002) |", report)
            self.assertNotIn("benchmark_reference", report)
            self.assertNotIn("model_treatment", report)
            self.assertNotIn("暂无法判断", report)


if __name__ == "__main__":
    unittest.main()
