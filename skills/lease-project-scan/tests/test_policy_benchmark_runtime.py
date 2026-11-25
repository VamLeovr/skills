import csv
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
POLICY_RUNNER = SKILL_DIR / "scripts" / "policy_runner.py"
BENCHMARK_RUNNER = SKILL_DIR / "scripts" / "benchmark_runner.py"
REPORT_FUSION = SKILL_DIR / "scripts" / "report_fusion.py"
REPORT_FUSION_TESTS = SKILL_DIR / "tests" / "test_report_fusion_runtime.py"
spec = importlib.util.spec_from_file_location("lease_project_report_fusion_tests", REPORT_FUSION_TESTS)
report_fusion_tests = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(report_fusion_tests)
write_minimal_run_artifacts = report_fusion_tests.write_minimal_run_artifacts
write_source_reading_manifest = report_fusion_tests.write_source_reading_manifest


def run_script(script: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(SKILL_DIR),
        text=True,
        capture_output=True,
        check=False,
    )


def load_csv(path: Path) -> list[dict]:
    return list(csv.DictReader(path.read_text(encoding="utf-8").splitlines()))


class PolicyBenchmarkRuntimeTest(unittest.TestCase):
    def test_policy_runner_structures_official_policy_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            policy_dir = run_dir / "modules" / "policy"
            policy_dir.mkdir(parents=True)
            (policy_dir / "policy_search_results.json").write_text(
                json.dumps(
                    {
                        "results": [
                            {
                                "title": "山西省电力市场规则体系（V16.0）",
                                "issuer": "山西电力交易中心",
                                "date": "2026-05-31",
                                "url": "https://pmos.sx.sgcc.com.cn/rules/v16",
                                "applicable_revenue_channel": ["现货套利", "一次调频", "二次调频"],
                                "summary": "独立储能参与现货和辅助服务市场的交易规则。",
                                "official": True,
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            result = run_script(POLICY_RUNNER, "--run", str(run_dir), "--province", "山西")

            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads((policy_dir / "storage_policy_data.json").read_text(encoding="utf-8"))
            self.assertEqual(data["province"], "山西")
            self.assertEqual(data["sources"][0]["source_title"], "山西省电力市场规则体系（V16.0）")
            self.assertEqual(data["sources"][0]["issuer"], "山西电力交易中心")
            self.assertEqual(data["sources"][0]["publish_date"], "2026-05-31")
            self.assertEqual(data["sources"][0]["official_url"], "https://pmos.sx.sgcc.com.cn/rules/v16")
            self.assertIn("二次调频", data["sources"][0]["applicable_revenue_channel"])
            source_rows = load_csv(policy_dir / "policy_source_index.csv")
            self.assertEqual(source_rows[0]["source_title"], "山西省电力市场规则体系（V16.0）")
            self.assertEqual(source_rows[0]["official_url"], "https://pmos.sx.sgcc.com.cn/rules/v16")

    def test_benchmark_runner_writes_same_province_multi_source_comparison(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            run_dir = tmp_path / "run"
            evidence_csv = tmp_path / "grid-storage-quant-evidence.csv"
            evidence_csv.write_text(
                "\n".join(
                    [
                        "evidence_id,source_file,source_type,source_anchor,province,evidence_domain,evidence_subdomain,metric,metric_label_cn,value_raw,unit,scale_mw,duration_mwh,model_context,evidence_context,project_scan_use,confidence",
                        "GS-XLS-SX-001,各省独立储能收益汇总表2026.5.17.xls,xls_benchmark,Sheet1 row 2,山西,province_practice,revenue_structure,total_revenue,总收益,4284,万元/年,100,200,xls_province_benchmark_100mw_200mwh,现货套利、一次调频、二次调频,multi_source_revenue_comparison,high",
                        "GS-PDF-SX-001,大储培训课件.pdf,pdf_training,p.45,山西,province_practice,case_model,total_revenue,总收益,4978,万元/年,100,200,pdf_training_case_model,现货套利1788万、一次调频367万、二次调频2194万、容量补偿600万,multi_source_revenue_comparison,medium",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            result = run_script(
                BENCHMARK_RUNNER,
                "--run",
                str(run_dir),
                "--province",
                "山西",
                "--evidence-csv",
                str(evidence_csv),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            policy_dir = run_dir / "modules" / "policy"
            data = json.loads((policy_dir / "province_benchmark_data.json").read_text(encoding="utf-8"))
            self.assertEqual(data["province"], "山西")
            self.assertTrue(data["same_province_xls_pdf_hit"])
            self.assertEqual(len(data["multi_source_revenue_comparison"]), 2)
            self.assertEqual(data["multi_source_revenue_comparison"][0]["source_label"], "XLS benchmark")
            self.assertEqual(data["multi_source_revenue_comparison"][1]["source_label"], "PDF case model")
            md = (policy_dir / "province_benchmark_reference.md").read_text(encoding="utf-8")
            self.assertIn("多来源收益对照表", md)
            self.assertIn("4284", md)
            self.assertIn("4978", md)
            rows = load_csv(policy_dir / "province_benchmark_rows.csv")
            self.assertEqual(len(rows), 2)

    def test_report_fusion_renders_benchmark_comparison_without_mouth_type_column(self):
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
                        "same_province_xls_pdf_hit": True,
                        "multi_source_revenue_comparison": [
                            {
                                "source_label": "XLS benchmark",
                                "scale": "100MW/200MWh",
                                "total_revenue": "4284 万元/年",
                                "revenue_structure": "现货套利、一次调频、二次调频",
                                "project_hint": "作为山西100/200项目弱证据对照。",
                                "reference": "E-001",
                            },
                            {
                                "source_label": "PDF case model",
                                "scale": "100MW/200MWh",
                                "total_revenue": "4978 万元/年",
                                "revenue_structure": "现货套利1788万、一次调频367万、二次调频2194万、容量补偿600万",
                                "project_hint": "提示可研收入结构需拆到具体收益项。",
                                "reference": "E-002",
                            },
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            result = run_script(REPORT_FUSION, "--run", str(run_dir), "--project-name", "山西娄烦储实")

            self.assertEqual(result.returncode, 0, result.stderr)
            report = (run_dir / "重点核验报告.md").read_text(encoding="utf-8")
            self.assertIn("### 6.1 多来源收益对照表（弱证据）", report)
            self.assertIn("参考来源 | 规模口径 | 总收益 | 收益结构 | 对本项目提示 | reference", report)
            self.assertIn("XLS benchmark", report)
            self.assertIn("PDF case model", report)
            self.assertNotIn("口径类型", report)


if __name__ == "__main__":
    unittest.main()
