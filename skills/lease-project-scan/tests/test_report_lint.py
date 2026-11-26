from __future__ import annotations

import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import report_lint  # noqa: E402


def _valid_header(stage: str = "final", modules: str = "电网接入 ready；消纳电价 ready") -> str:
    return (
        "# 测试储能项目重点核验报告\n\n"
        "> 运行模式：standard\n"
        f"> 报告阶段：{stage}\n"
        f"> 专业模块：{modules}\n"
        "> 覆盖率：项目资料 5/5 份\n\n"
    )


def _valid_body() -> str:
    return (
        "## 0. 十分钟 Takeaway\n\n"
        "项目建设规模 200MW/400MWh，核准投资 60,000 万元。[F-001](#f-001)\n\n"
        "## 1. 风险提示与待核验项\n\n"
        "- R-001：接入条件待确认。[F-001](#f-001)\n\n"
        "## 2. 证据索引\n\n"
        "### F-001\n\n"
        "备案证第 1 页：总投资 60,000 万元。\n"
    )


def _write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def _write_manifest(run_dir: Path, **overrides: object) -> None:
    data: dict[str, object] = {
        "schema_version": "lps_manifest.v3",
        "files": [
            {"source_file": "01_备案证.pdf", "provenance": "source"},
        ],
        "run": {
            "mode": "standard",
            "planned_modules": ["grid_access"],
            "executed_modules": {"grid_access": {"status": "ready"}},
            "skipped_reason": "",
            "coverage": {"unread_low_text_pages": 0},
        },
    }
    data.update(overrides)
    (run_dir / "file_manifest.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def _setup_engine_run(run_dir: Path) -> None:
    mod_dir = run_dir / "modules" / "grid_access"
    mod_dir.mkdir(parents=True, exist_ok=True)
    table_md = (
        "<!-- engine:c1 -->\n"
        "| 场景 | 满放负荷 | 限值 | 负载率 | 余量 |\n"
        "|---|---:|---:|---:|---:|\n"
        "| 2028夏大 | 381 MW | 163 MW | 233.74% | -218 MW |\n"
        "<!-- /engine -->\n"
    )
    (mod_dir / "c1.table.md").write_text(table_md, encoding="utf-8")
    engine_json = {
        "engine": "c1",
        "table_file": "c1.table.md",
        "anchors": [
            {
                "key": "summer_peak_discharge_util_pct",
                "value": 233.742,
                "unit": "%",
                "decimals": 2,
                "display": "233.74%",
                "section_id": "grid_access",
                "prose": True,
            },
            {
                "key": "summer_peak_discharge_headroom_mw",
                "value": -218,
                "unit": "MW",
                "decimals": 0,
                "display": "-218 MW",
                "section_id": "grid_access",
                "prose": True,
            },
            {
                "key": "baseline_mw",
                "value": 163,
                "unit": "MW",
                "decimals": 0,
                "display": "163 MW",
                "section_id": "grid_access",
                "prose": False,
            },
        ],
    }
    (mod_dir / "c1_results.json").write_text(
        json.dumps(engine_json, ensure_ascii=False, indent=2), encoding="utf-8"
    )


class TestReportLint(unittest.TestCase):
    """Unit tests covering HB1-HB6, SW1-SW2, privacy non-blocking, and CLI."""

    def test_hb1_valid_anchors_pass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            report = tmp_path / "report.md"
            report.write_text(
                _valid_header()
                + "## 0. 十分钟 Takeaway\n\n引用 [F-001](#f-001) 与 [E-002](#e-002)。\n\n"
                + "## 1. 风险提示与待核验项\n\n无异常。\n\n"
                + "## 2. 证据索引\n\n"
                + "### F-001\n\n内容。\n\n"
                + "| E-002 | web | https://nea.gov.cn | p.1 | 政策 |\n",
                encoding="utf-8",
            )
            _write_manifest(tmp_path)
            _write_csv(
                tmp_path / "evidence_index.csv",
                ["id", "source_type", "source_file", "locator", "claim", "retrieved_at"],
                [
                    {
                        "id": "F-001",
                        "source_type": "local",
                        "source_file": "01_备案证.pdf",
                        "locator": "p.1",
                        "claim": "备案",
                        "retrieved_at": "",
                    },
                    {
                        "id": "E-002",
                        "source_type": "web",
                        "source_file": "https://nea.gov.cn",
                        "locator": "第1条",
                        "claim": "政策",
                        "retrieved_at": "2026-11-25",
                    },
                ],
            )
            _write_csv(
                tmp_path / "risk_register.csv",
                ["risk_id", "priority", "category", "fact_and_impact", "action", "evidence_ids"],
                [
                    {
                        "risk_id": "R-001",
                        "priority": "P1",
                        "category": "grid",
                        "fact_and_impact": "待复核",
                        "action": "补件",
                        "evidence_ids": "F-001;E-002",
                    }
                ],
            )
            res = report_lint.lint_report(report, run_dir=tmp_path, asset_type="grid_storage")
            self.assertEqual(res["exit_code"], 0)
            self.assertEqual(res["hard_blocks"], [])
            self.assertEqual(res["stats"]["closed_citations"], 2)

    def test_hb1_broken_anchor_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            report = Path(td) / "report.md"
            report.write_text(
                _valid_header() + "## 0. 十分钟 Takeaway\n\n缺失引用 [F-999](#f-999)。\n",
                encoding="utf-8",
            )
            res = report_lint.lint_report(report)
            self.assertEqual(res["exit_code"], 2)
            self.assertTrue(
                any(b["rule_id"] == "HB1" and "F-999" in b["message"] for b in res["hard_blocks"])
            )

    def test_hb1_double_bracket_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            report = Path(td) / "report.md"
            report.write_text(
                _valid_header() + _valid_body().replace("[F-001](#f-001)", "[[F-001]](#f-001)"),
                encoding="utf-8",
            )
            res = report_lint.lint_report(report)
            self.assertEqual(res["exit_code"], 2)
            self.assertTrue(
                any(b["rule_id"] == "HB1" and "双括号" in b["message"] for b in res["hard_blocks"])
            )

    def test_hb1_prior_derived_source_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            report = tmp_path / "report.md"
            report.write_text(_valid_header() + _valid_body(), encoding="utf-8")
            _write_manifest(
                tmp_path,
                files=[
                    {"source_file": "01_备案证.pdf", "provenance": "source"},
                    {"source_file": "PROJECT_HANDOFF_REVIEW.md", "provenance": "prior_derived"},
                ],
            )
            _write_csv(
                tmp_path / "evidence_index.csv",
                ["id", "source_type", "source_file", "locator", "claim", "retrieved_at"],
                [
                    {
                        "id": "F-001",
                        "source_type": "local",
                        "source_file": "PROJECT_HANDOFF_REVIEW.md",
                        "locator": "L10",
                        "claim": "引用旧报告",
                        "retrieved_at": "",
                    }
                ],
            )
            res = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res["exit_code"], 2)
            self.assertTrue(
                any(b["rule_id"] == "HB1" and "prior_derived" in b["message"] for b in res["hard_blocks"])
            )

    def test_hb1_risk_register_bad_separator_blocked(self) -> None:
        for bad_sep in ("F-001,E-002", "F-001、E-002", "F-001，E-002", "F-001/E-002"):
            with self.subTest(bad_sep=bad_sep), tempfile.TemporaryDirectory() as td:
                tmp_path = Path(td)
                report = tmp_path / "report.md"
                report.write_text(_valid_header() + _valid_body(), encoding="utf-8")
                _write_manifest(tmp_path)
                _write_csv(
                    tmp_path / "evidence_index.csv",
                    ["id", "source_type", "source_file", "locator", "claim", "retrieved_at"],
                    [
                        {
                            "id": "F-001",
                            "source_type": "local",
                            "source_file": "01_备案证.pdf",
                            "locator": "p.1",
                            "claim": "a",
                            "retrieved_at": "",
                        },
                        {
                            "id": "E-002",
                            "source_type": "web",
                            "source_file": "https://nea.gov.cn",
                            "locator": "1",
                            "claim": "b",
                            "retrieved_at": "2026-11-25",
                        },
                    ],
                )
                _write_csv(
                    tmp_path / "risk_register.csv",
                    ["risk_id", "priority", "category", "fact_and_impact", "action", "evidence_ids"],
                    [
                        {
                            "risk_id": "R-001",
                            "priority": "P0",
                            "category": "grid",
                            "fact_and_impact": "x",
                            "action": "y",
                            "evidence_ids": bad_sep,
                        }
                    ],
                )
                res = report_lint.lint_report(report, run_dir=tmp_path)
                self.assertEqual(res["exit_code"], 2)
                self.assertTrue(
                    any(b["rule_id"] == "HB1" and "非法分隔符" in b["message"] for b in res["hard_blocks"])
                )

    def test_hb2_final_with_partial_header_or_manifest_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            report = tmp_path / "report.md"
            report.write_text(
                _valid_header(stage="final", modules="电网接入 ready；征信 result=partial") + _valid_body(),
                encoding="utf-8",
            )
            _write_manifest(
                tmp_path,
                run={
                    "mode": "standard",
                    "planned_modules": ["grid_access", "credit"],
                    "executed_modules": {
                        "grid_access": {"status": "ready"},
                        "credit": {"status": "partial"},
                    },
                    "skipped_reason": "",
                    "coverage": {"unread_low_text_pages": 0},
                },
            )
            res = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res["exit_code"], 2)
            hb2 = [b for b in res["hard_blocks"] if b["rule_id"] == "HB2"]
            self.assertGreaterEqual(len(hb2), 2)

    def test_hb2_partial_final_with_partial_module_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            report = tmp_path / "report.md"
            report.write_text(
                _valid_header(stage="partial_final", modules="电网接入 ready；征信 partial") + _valid_body(),
                encoding="utf-8",
            )
            _write_manifest(
                tmp_path,
                run={
                    "mode": "standard",
                    "planned_modules": ["grid_access", "credit"],
                    "executed_modules": {
                        "grid_access": {"status": "ready"},
                        "credit": {"status": "partial"},
                    },
                    "skipped_reason": "",
                    "coverage": {"unread_low_text_pages": 0},
                },
            )
            res = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res["exit_code"], 0)

    def test_hb2_final_with_out_of_scope_single_file_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            report = tmp_path / "report.md"
            report.write_text(
                _valid_header(stage="final", modules="单文件核验 ready") + _valid_body(),
                encoding="utf-8",
            )
            _write_manifest(
                tmp_path,
                run={
                    "mode": "standard",
                    "planned_modules": ["grid_access", "spot_backtest"],
                    "executed_modules": {"grid_access": {"status": "ready"}},
                    "skipped_reason": "out_of_scope_single_file",
                    "coverage": {"unread_low_text_pages": 0},
                },
            )
            res = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res["exit_code"], 0)

    def test_hb3_raw_json_blocked_in_prose_and_table(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            report = Path(td) / "report.md"
            report.write_text(
                _valid_header() + _valid_body() + '\n| 备案证 | {"备案主体": "测试公司"} | 备注 |\n',
                encoding="utf-8",
            )
            res = report_lint.lint_report(report)
            self.assertEqual(res["exit_code"], 2)
            self.assertTrue(any(b["rule_id"] == "HB3" for b in res["hard_blocks"]))

    def test_hb3_json_inside_code_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            report = Path(td) / "report.md"
            report.write_text(
                _valid_header()
                + _valid_body()
                + '\n示例行内代码 `{"a": 1}` 与代码块：\n\n```json\n{"备案主体": "测试公司"}\n```\n',
                encoding="utf-8",
            )
            res = report_lint.lint_report(report)
            self.assertEqual(res["exit_code"], 0)

    def test_hb4_second_h1_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            report = Path(td) / "report.md"
            report.write_text(
                _valid_header() + _valid_body() + "\n# Feasibility Extract\n\n内容。\n",
                encoding="utf-8",
            )
            res = report_lint.lint_report(report)
            self.assertEqual(res["exit_code"], 2)
            self.assertTrue(
                any(
                    b["rule_id"] == "HB4" and "Feasibility Extract" in b["message"]
                    for b in res["hard_blocks"]
                )
            )

    def test_hb4_hash_comment_in_fenced_code_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            report = Path(td) / "report.md"
            report.write_text(
                _valid_header()
                + _valid_body()
                + "\n```python\n# This is a python comment, not an H1 heading\nx = 1\n```\n",
                encoding="utf-8",
            )
            res = report_lint.lint_report(report)
            self.assertEqual(res["exit_code"], 0)

    def test_hb5_corrupted_math_and_prose_tilde_blocked(self) -> None:
        bad_snippets = (
            "$$\x09ext{均值} = 1$$",
            "$\x0crac{1}{2}$",
            "$ext{foo} = 10$",
            "充放电效率在 10~20% 之间。",
            "时间范围 5月1日~10月27日。",
        )
        for bad_snippet in bad_snippets:
            with self.subTest(bad_snippet=bad_snippet), tempfile.TemporaryDirectory() as td:
                report = Path(td) / "report.md"
                report.write_text(
                    _valid_header() + _valid_body() + "\n" + bad_snippet + "\n",
                    encoding="utf-8",
                )
                res = report_lint.lint_report(report)
                self.assertEqual(res["exit_code"], 2)
                self.assertTrue(any(b["rule_id"] == "HB5" for b in res["hard_blocks"]))

    def test_hb5_paths_code_math_and_safe_ranges_pass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            report = Path(td) / "report.md"
            report.write_text(
                _valid_header()
                + _valid_body()
                + "\n路径 `~/Downloads/foo` 与正文 ~/Downloads/bar 以及 URL https://example.com/~user/123 均安全。\n"
                + "行内代码 `10~20%` 与安全区间 10 - 20%、10 至 20% 均安全。\n"
                + "数学公式 $x ~ y$ 与波浪线围栏：\n\n~~~text\n10~20%\n$ext{foo}$\n~~~\n",
                encoding="utf-8",
            )
            res = report_lint.lint_report(report)
            self.assertEqual(res["exit_code"], 0)

    def test_hb6_matching_table_and_prose_anchors_pass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            _setup_engine_run(tmp_path)
            report = tmp_path / "report.md"
            report.write_text(
                _valid_header()
                + _valid_body()
                + "\n## 3. 接入复算\n\n"
                + "满放工况负载率达到 233.74%（余量 -218MW），构成严重超限。\n\n"
                + "<!-- engine:c1 -->\n"
                + "| 场景 | 满放负荷 | 限值 | 负载率 | 余量 |\n"
                + "|---|---:|---:|---:|---:|\n"
                + "| 2028夏大 |   381 MW | 163 MW | 233.74% | -218 MW |\n"
                + "<!-- /engine -->\n",
                encoding="utf-8",
            )
            res = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res["exit_code"], 0)
            self.assertEqual(res["stats"]["engines_checked"], ["c1"])

    def test_hb6_altered_table_digit_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            _setup_engine_run(tmp_path)
            report = tmp_path / "report.md"
            report.write_text(
                _valid_header()
                + _valid_body()
                + "\n满放工况负载率 233.74%，余量 -218 MW。\n\n"
                + "<!-- engine:c1 -->\n"
                + "| 场景 | 满放负荷 | 限值 | 负载率 | 余量 |\n"
                + "|---|---:|---:|---:|---:|\n"
                + "| 2028夏大 | 380 MW | 163 MW | 233.74% | -218 MW |\n"
                + "<!-- /engine -->\n",
                encoding="utf-8",
            )
            res = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res["exit_code"], 2)
            self.assertTrue(
                any(b["rule_id"] == "HB6" and "多重集" in b["message"] for b in res["hard_blocks"])
            )

    def test_hb6_missing_prose_anchor_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            _setup_engine_run(tmp_path)
            report = tmp_path / "report.md"
            report.write_text(
                _valid_header()
                + _valid_body()
                + "\n满放工况负载率 233.74%，但正文中刻意漏掉余量数值。\n\n"
                + "<!-- engine:c1 -->\n"
                + "| 场景 | 满放负荷 | 限值 | 负载率 | 余量 |\n"
                + "|---|---:|---:|---:|---:|\n"
                + "| 2028夏大 | 381 MW | 163 MW | 233.74% | -218 MW |\n"
                + "<!-- /engine -->\n",
                encoding="utf-8",
            )
            res = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res["exit_code"], 2)
            self.assertTrue(
                any(
                    b["rule_id"] == "HB6" and "summer_peak_discharge_headroom_mw" in b["message"]
                    for b in res["hard_blocks"]
                )
            )

    def test_hb6_prose_anchor_comma_and_tolerance_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            mod_dir = tmp_path / "modules" / "spot_backtest"
            mod_dir.mkdir(parents=True, exist_ok=True)
            (mod_dir / "spot.table.md").write_text(
                "<!-- engine:spot_backtest -->\n| 情景 | 收益 |\n|---|---:|\n| 基准 | 3,022.41万元 |\n<!-- /engine -->\n",
                encoding="utf-8",
            )
            (mod_dir / "backtest_summary.json").write_text(
                json.dumps(
                    {
                        "engine": "spot_backtest",
                        "table_file": "spot.table.md",
                        "anchors": [
                            {
                                "key": "annual_rev_wanyuan",
                                "value": 3022.41,
                                "unit": "万元",
                                "decimals": 1,
                                "display": "3,022.4万元",
                                "section_id": "spot_backtest",
                                "prose": True,
                            }
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            report = tmp_path / "report.md"
            report.write_text(
                _valid_header()
                + _valid_body()
                + "\n测算年化净收益为 3,022.4 万元。\n\n"
                + "<!-- engine:spot_backtest -->\n| 情景 | 收益 |\n|---|---:|\n| 基准 | 3022.41万元 |\n<!-- /engine -->\n",
                encoding="utf-8",
            )
            res = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res["exit_code"], 0)

    def test_sw1_unread_negative_claim_warns_with_exit_0(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            _write_manifest(
                tmp_path,
                run={
                    "mode": "standard",
                    "planned_modules": ["grid_access"],
                    "executed_modules": {"grid_access": {"status": "ready"}},
                    "skipped_reason": "",
                    "coverage": {"unread_low_text_pages": 12},
                },
            )
            report = tmp_path / "report.md"
            report.write_text(
                _valid_header() + _valid_body() + "\n项目不存在任何银行抵押担保。\n",
                encoding="utf-8",
            )
            res = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res["exit_code"], 0)
            self.assertTrue(any(w["rule_id"] == "SW1" for w in res["soft_warnings"]))

    def test_sw1_scoped_negative_claim_does_not_warn(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            _write_manifest(
                tmp_path,
                run={
                    "mode": "standard",
                    "planned_modules": ["grid_access"],
                    "executed_modules": {"grid_access": {"status": "ready"}},
                    "skipped_reason": "",
                    "coverage": {"unread_low_text_pages": 12},
                },
            )
            report = tmp_path / "report.md"
            report.write_text(
                _valid_header() + _valid_body() + "\n当前目录已读文本层中未见正式担保合同（部分扫描页未读）。\n",
                encoding="utf-8",
            )
            res = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res["exit_code"], 0)
            self.assertEqual(res["soft_warnings"], [])

    def test_sw2_empty_table_cells_and_placeholder_warn_exit_0(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            report = Path(td) / "report.md"
            report.write_text(
                _valid_header()
                + _valid_body()
                + "\n| 列1 | 列2 | 列3 |\n|---|---|---|\n| 甲 |  |  |\n| 乙 | TBD | 正常 |\n",
                encoding="utf-8",
            )
            res = report_lint.lint_report(report)
            self.assertEqual(res["exit_code"], 0)
            sw2 = [w for w in res["soft_warnings"] if w["rule_id"] == "SW2"]
            self.assertEqual(len(sw2), 2)

    def test_privacy_names_and_bank_accounts_pass_cleanly(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            report = Path(td) / "report.md"
            report.write_text(
                _valid_header()
                + _valid_body()
                + "\n实际控制人张三（身份证号 370785198001011234）名下结算账户 6222021602001234567 已核验。[F-001](#f-001)\n",
                encoding="utf-8",
            )
            res = report_lint.lint_report(report)
            self.assertEqual(res["exit_code"], 0)
            self.assertEqual(res["hard_blocks"], [])
            self.assertEqual(res["soft_warnings"], [])

    def test_cli_writes_out_and_returns_exit_codes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            report = tmp_path / "report.md"
            out_json = tmp_path / "lint_report.json"
            report.write_text(_valid_header() + _valid_body(), encoding="utf-8")
            proc_ok = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "report_lint.py"), "--report", str(report), "--out", str(out_json)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_ok.returncode, 0)
            loaded = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertTrue(loaded["passed"])

            report.write_text(_valid_header() + _valid_body() + "\n# Second H1\n", encoding="utf-8")
            proc_fail = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "report_lint.py"), "--report", str(report), "--out", str(out_json)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc_fail.returncode, 2)
            loaded_fail = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertFalse(loaded_fail["passed"])
            self.assertEqual(loaded_fail["exit_code"], 2)

    def test_hb6_blocks_spot_backtest_with_unenforced_constraints(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            mod_dir = tmp_path / "modules" / "spot_backtest"
            mod_dir.mkdir(parents=True)
            table_md = "<!-- engine:spot_backtest -->\n| 情景 | 状态 |\n|---|---|\n| 实时上限 | 已计算 |\n<!-- /engine -->\n"
            (mod_dir / "spot.table.md").write_text(table_md, encoding="utf-8")
            (mod_dir / "backtest_summary.json").write_text(
                json.dumps(
                    {
                        "engine": "spot_backtest",
                        "table_file": "spot.table.md",
                        "solver_info": {"solver": "numpy_dp_fallback", "cycle_cap_unenforced": True, "soc_violations": 0},
                        "scenarios": {"rt_upper_bound": {"status": "computed", "sample_revenue_yuan": 100.0}},
                        "anchors": [],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            report = tmp_path / "report.md"
            report.write_text(_valid_header() + _valid_body() + "\n" + table_md, encoding="utf-8")
            res = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res["exit_code"], 2)
            hb6 = [i for i in res["hard_blocks"] if i["rule_id"] == "HB6"]
            self.assertTrue(any("未生效或违例约束" in i["message"] for i in hb6))


if __name__ == "__main__":
    unittest.main()
