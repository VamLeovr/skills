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

import finalize_obsidian  # noqa: E402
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
            res = report_lint.lint_report(report, run_dir=tmp_path, asset_type="auto")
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

    @staticmethod
    def _full_grid_storage_h2_sections() -> list[str]:
        return [
            "## 0. 十分钟 Takeaway",
            "## 1. 文件读取情况",
            "## 2. 交易主体与关系",
            "## 3. 项目资产与合规建设条件",
            "## 4. 可研报告核心提取与时效性校验",
            "## 5. 接入系统、潮流与断面分析（含 C1 双向校核）",
            "## 6. 收益模式、工作簿审计与现货回测复核",
            "## 7. 运营合同与现金流兜底",
            "## 8. 省级政策与市场机制扫描",
            "## 9. 担保、征信与主体实力",
            "## 10. 风险提示与待核验项",
            "## 11. 补材料清单",
            "## 12. 项目级访谈 QA",
            "## 证据索引",
        ]

    def test_hb4_grid_storage_sections_standard_vs_quick_and_full(self) -> None:
        sections = self._full_grid_storage_h2_sections()
        missing_4_12 = [s for s in sections if "可研" not in s and "访谈" not in s]
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            report = tmp_path / "report.md"
            report.write_text(_valid_header() + "\n\n".join(missing_4_12) + "\n", encoding="utf-8")
            _write_manifest(tmp_path)
            res_std = report_lint.lint_report(report, run_dir=tmp_path, asset_type="grid_storage")
            self.assertEqual(res_std["exit_code"], 2)
            hb4_msgs = [b["message"] for b in res_std["hard_blocks"] if b["rule_id"] == "HB4"]
            self.assertTrue(any("可研核验" in m for m in hb4_msgs))
            self.assertTrue(any("访谈QA" in m for m in hb4_msgs))

            _write_manifest(
                tmp_path,
                run={"mode": "quick_takeaway", "planned_modules": [], "executed_modules": {}, "skipped_reason": "", "coverage": {"unread_low_text_pages": 0}},
            )
            res_qt = report_lint.lint_report(report, run_dir=tmp_path, asset_type="grid_storage")
            self.assertEqual(res_qt["exit_code"], 0)
            self.assertEqual(res_qt["hard_blocks"], [])
            sw_sec = [w["message"] for w in res_qt["soft_warnings"] if w["rule_id"] == "SW-SECTION"]
            self.assertEqual(len(sw_sec), 2)

            report.write_text(_valid_header() + "\n\n".join(sections) + "\n", encoding="utf-8")
            _write_manifest(tmp_path)
            res_ok = report_lint.lint_report(report, run_dir=tmp_path, asset_type="grid_storage")
            self.assertEqual(res_ok["exit_code"], 0)
            self.assertEqual(res_ok["hard_blocks"], [])

    def test_hb5_engine_block_cjk_tilde_and_prose_range_tilde_blocked(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            mod_dir = tmp_path / "modules" / "grid_access"
            mod_dir.mkdir(parents=True)
            bad_table = "<!-- engine:c1 -->\n| 场景 | 线路 | 负载 |\n|---|---|---:|\n| S1 | 甲~乙单回 | 100 |\n<!-- /engine -->\n"
            (mod_dir / "c1.table.md").write_text(bad_table, encoding="utf-8")
            (mod_dir / "c1_results.json").write_text(
                json.dumps({"engine": "c1", "table_file": "c1.table.md", "anchors": []}, ensure_ascii=False),
                encoding="utf-8",
            )
            report = tmp_path / "report.md"
            report.write_text(
                _valid_header() + _valid_body() + "\n建设期为 2026~2027 年。\n\n" + bad_table,
                encoding="utf-8",
            )
            res = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res["exit_code"], 2)
            hb5 = [b for b in res["hard_blocks"] if b["rule_id"] == "HB5"]
            self.assertEqual(len(hb5), 2)

            safe_table = bad_table.replace("甲~乙单回", "甲 - 乙单回")
            (mod_dir / "c1.table.md").write_text(safe_table, encoding="utf-8")
            report.write_text(
                _valid_header()
                + _valid_body()
                + "\n建设期 2026 - 2027 年；代码 `甲~乙单回`、路径 ~/docs/a 与 https://example.com/~u 安全。\n"
                + "```text\n甲~乙单回\n2026~2027\n```\n"
                + safe_table,
                encoding="utf-8",
            )
            res_ok = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res_ok["exit_code"], 0)

    def test_hb2_partial_final_forged_ready_and_all_ready_soft_warning(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            report = tmp_path / "report.md"
            report.write_text(
                _valid_header(stage="partial_final", modules="grid_access(ready); spot_backtest(ready)") + _valid_body(),
                encoding="utf-8",
            )
            _write_manifest(
                tmp_path,
                run={"mode": "standard", "planned_modules": ["grid_access", "spot_backtest"], "executed_modules": {"grid_access": {"status": "ready"}}, "skipped_reason": "", "coverage": {"unread_low_text_pages": 0}},
            )
            res_bad = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res_bad["exit_code"], 2)
            hb2_msgs = [b["message"] for b in res_bad["hard_blocks"] if b["rule_id"] == "HB2"]
            self.assertTrue(any("spot_backtest" in m for m in hb2_msgs))

            _write_manifest(
                tmp_path,
                run={
                    "mode": "standard",
                    "planned_modules": ["grid_access", "spot_backtest"],
                    "executed_modules": {"grid_access": {"status": "ready"}, "spot_backtest": {"status": "ready"}},
                    "skipped_reason": "",
                    "coverage": {"unread_low_text_pages": 0},
                },
            )
            res_warn = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res_warn["exit_code"], 0)
            self.assertEqual(res_warn["hard_blocks"], [])
            self.assertTrue(any(w["rule_id"] == "SW-STAGE" for w in res_warn["soft_warnings"]))

    def test_sw3_stale_relative_date_and_id_prefix_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            run_a = Path(td) / "run_a"
            run_a.mkdir()
            report_a = run_a / "report.md"
            report_a.write_text(
                _valid_header()
                + "## 0. 十分钟 Takeaway\n\n距 2026-09-01 仅剩数月，距 2027-02-01 还有两个月。[E-001](#e-001)\n\n"
                + "## 1. 风险提示与待核验项\n\n无。\n\n"
                + "## 2. 证据索引\n\n### E-001\n\n本地材料。\n",
                encoding="utf-8",
            )
            _write_csv(
                run_a / "evidence_index.csv",
                ["id", "source_type", "source_file", "locator", "claim", "retrieved_at"],
                [
                    {"id": "E-001", "source_type": "local", "source_file": "a.pdf", "locator": "p.1", "claim": "c", "retrieved_at": ""},
                    {"id": "F-002", "source_type": "web", "source_file": "https://nea.gov.cn", "locator": "1", "claim": "c", "retrieved_at": "2026-11-26"},
                    {"id": "F-003", "source_type": "engine", "source_file": "c1.json", "locator": "1", "claim": "c", "retrieved_at": ""},
                ],
            )
            res_a = report_lint.lint_report(report_a, run_dir=run_a)
            self.assertEqual(res_a["exit_code"], 0)
            sw3_a = [w for w in res_a["soft_warnings"] if w["rule_id"] == "SW3"]
            stale_a = [w for w in sw3_a if w["rule_name"] == "stale_relative_date_claim"]
            prefix_a = [w for w in sw3_a if w["rule_name"] == "evidence_id_prefix_mismatch"]
            self.assertEqual(len(stale_a), 1)
            self.assertIn("2026-09-01", stale_a[0]["message"])
            self.assertEqual(len(prefix_a), 3)

            run_b = Path(td) / "test_project_20261126"
            run_b.mkdir()
            report_b = run_b / "report.md"
            report_b.write_text(
                _valid_header() + _valid_body() + "\n距离2026年10月15日不足一月。\n",
                encoding="utf-8",
            )
            res_b = report_lint.lint_report(report_b, run_dir=run_b)
            self.assertEqual(res_b["exit_code"], 0)
            sw3_b = [w for w in res_b["soft_warnings"] if w["rule_id"] == "SW3"]
            self.assertEqual(len(sw3_b), 1)
            self.assertIn("2026-11-26", sw3_b[0]["message"])

    def test_hb6_multi_dir_spot_backtest_variants(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            main_dir = tmp_path / "modules" / "spot_backtest"
            base_dir = tmp_path / "modules" / "spot_backtest_baseline"
            main_dir.mkdir(parents=True, exist_ok=True)
            base_dir.mkdir(parents=True, exist_ok=True)

            main_tbl = "| 情景 | 年化净收益(万元) |\n|---|---:|\n| DA基准 | 1000.00 |\n"
            base_tbl = "| 情景 | 年化净收益(万元) |\n|---|---:|\n| DA基准 | 1250.00 |\n"
            (main_dir / "spot.table.md").write_text(f"<!-- engine:spot_backtest -->\n{main_tbl}<!-- /engine -->\n", encoding="utf-8")
            (base_dir / "spot.table.md").write_text(f"<!-- engine:spot_backtest -->\n{base_tbl}<!-- /engine -->\n", encoding="utf-8")
            (main_dir / "backtest_summary.json").write_text(json.dumps({
                "engine": "spot_backtest", "table_file": "spot.table.md",
                "anchors": [{"key": "da_annual", "value": 1000.00, "unit": "万元", "decimals": 2, "display": "1000.00 万元", "prose": True}],
            }, ensure_ascii=False), encoding="utf-8")
            (base_dir / "backtest_summary.json").write_text(json.dumps({
                "engine": "spot_backtest", "table_file": "spot.table.md",
                "anchors": [{"key": "da_annual", "value": 1250.00, "unit": "万元", "decimals": 2, "display": "1250.00 万元", "prose": True}],
            }, ensure_ascii=False), encoding="utf-8")

            report = tmp_path / "report.md"
            # 1) Only primary block embedded -> passes without HB6 false failure on auxiliary baseline dir
            report.write_text(
                _valid_header() + _valid_body() + "\n主测算年化净收益 1000.00 万元。\n\n"
                + f"<!-- engine:spot_backtest -->\n{main_tbl}<!-- /engine -->\n",
                encoding="utf-8",
            )
            res1 = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertTrue(res1["passed"])
            self.assertEqual(res1["exit_code"], 0)
            self.assertEqual(res1["hard_block_count"], 0)
            self.assertEqual(res1["stats"]["engines_checked"], ["spot_backtest"])

            # 2) Both primary and :baseline variant blocks embedded and matching -> passes
            report.write_text(
                _valid_header() + _valid_body() + "\n主测算年化净收益 1000.00 万元。\n\n"
                + f"<!-- engine:spot_backtest -->\n{main_tbl}<!-- /engine -->\n\n"
                + f"<!-- engine:spot_backtest:baseline -->\n{base_tbl}<!-- /engine -->\n",
                encoding="utf-8",
            )
            res2 = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertTrue(res2["passed"])
            self.assertEqual(res2["exit_code"], 0)
            self.assertIn("spot_backtest:baseline", res2["stats"]["engines_checked"])

            # 3) Tamper digit inside :baseline variant block -> triggers HB6 multiset hard block
            bad_base_tbl = base_tbl.replace("1250.00", "1251.00")
            report.write_text(
                _valid_header() + _valid_body() + "\n主测算年化净收益 1000.00 万元。\n\n"
                + f"<!-- engine:spot_backtest -->\n{main_tbl}<!-- /engine -->\n\n"
                + f"<!-- engine:spot_backtest:baseline -->\n{bad_base_tbl}<!-- /engine -->\n",
                encoding="utf-8",
            )
            res3 = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res3["exit_code"], 2)
            self.assertTrue(any(b["rule_id"] == "HB6" and "多重集" in b["message"] for b in res3["hard_blocks"]))

    def test_finalize_obsidian_and_lint_roundtrip(self) -> None:
        draft_md = (
            "# Obsidian 测试储能项目重点核验报告\n\n"
            "> [!info] 核验状态与覆盖边界\n"
            "> - **运行模式**：standard\n"
            "> - **报告阶段**：final\n"
            "> - **专业模块**：电网接入 ready\n"
            "> - **覆盖率**：文件 2/2 份可读；PDF 低文本/扫描页已读 0/0 页\n\n"
            "## 0. 十分钟 Takeaway\n\n"
            "* **项目画像**：已取得备案[^F-001][E-001](#e-001)。\n\n"
            "| 序号 | 事实 | 证据 |\n"
            "|---|---|---|\n"
            "| 1 | 建设 200MW/400MWh | [^F-001][E-001](#e-001) |\n\n"
            "## 1. 风险提示与待核验项\n\n"
            "政策需关注[^E-001]。\n\n"
            "## 证据索引\n\n"
            "| 编号 | 来源类型 | 来源文件 / 官方链接 | 定位 | 核心证据摘要 | 检索 / 核验日期 |\n"
            "|---|---|---|---|---|---|\n"
            "| F-001 | local | `01_备案证.pdf` | p.1 | 建设 200MW/400MWh | 2026-12-09 |\n"
            "| E-001 | web | https://nea.gov.cn/p.html | 第1条 | 政策口径 | 2026-12-09 |\n"
        )
        compiled, stats = finalize_obsidian.compile_report_text(draft_md)
        self.assertEqual(stats["refs_compiled"], 2)
        self.assertEqual(stats["blocks_anchored"], 2)
        self.assertEqual(stats["tables_anchored"], 1)
        self.assertIn("[[#^F-001|[F-001]]] [[#^E-001|[E-001]]]。 ^p01", compiled)
        self.assertIn("[[#^F-001\\|[F-001]]] [[#^E-001\\|[E-001]]]", compiled)
        self.assertIn("\n\n^t01\n\n", compiled)
        self.assertIn("- **F-001** ", compiled)
        self.assertIn("· ↩ [[#^p01|0]] [[#^t01|0表]] ^F-001", compiled)
        self.assertIn("· ↩ [[#^p01|0]] [[#^t01|0表]] [[#^p02|1]] ^E-001", compiled)

        compiled_again, stats2 = finalize_obsidian.compile_report_text(compiled)
        self.assertTrue(stats2["idempotent_noop"])
        self.assertEqual(compiled_again, compiled)

        with tempfile.TemporaryDirectory() as td:
            tmp_path = Path(td)
            report = tmp_path / "重点核验报告.md"
            report.write_text(compiled, encoding="utf-8")
            _write_manifest(tmp_path)
            _write_csv(
                tmp_path / "evidence_index.csv",
                ["id", "source_type", "source_file", "locator", "claim", "retrieved_at"],
                [
                    {"id": "F-001", "source_type": "local", "source_file": "01_备案证.pdf", "locator": "p.1", "claim": "备案", "retrieved_at": ""},
                    {"id": "E-001", "source_type": "web", "source_file": "https://nea.gov.cn/p.html", "locator": "第1条", "claim": "政策", "retrieved_at": "2026-12-09"},
                ],
            )
            res = report_lint.lint_report(report, run_dir=tmp_path)
            self.assertEqual(res["exit_code"], 0, res)
            self.assertEqual(res["hard_blocks"], [])
            self.assertEqual(res["stats"]["anchors_cited"], 2)
            self.assertEqual(res["stats"]["closed_citations"], 5)

    def test_hb1_obsidian_violations_blocked(self) -> None:
        base_ok = (
            _valid_header()
            + "## 0. 十分钟 Takeaway\n\n"
            + "引用 [[#^F-001|[F-001]]]。 ^p01\n\n"
            + "| 列 | 引用 |\n|---|---|\n| 行 | [[#^F-001\\|[F-001]]] |\n\n^t01\n\n"
            + "## 1. 风险提示与待核验项\n\n无异常。\n\n"
            + "## 证据索引\n\n"
            + "- **F-001** `local` · `备案.pdf` — 备案内容 · ↩ [[#^p01|0]] [[#^t01|0表]] ^F-001\n"
        )
        cases = [
            ("table_unescaped_pipe", base_ok.replace("[[#^F-001\\|[F-001]]]", "[[#^F-001|[F-001]]]"), "缺少竖线转义"),
            ("prose_escaped_pipe", base_ok.replace("引用 [[#^F-001|[F-001]]]", "引用 [[#^F-001\\|[F-001]]]"), "误用了表格竖线转义"),
            ("table_anchor_no_blank", base_ok.replace("\n\n^t01\n\n", "\n^t01\n\n"), "缺少空行"),
            ("broken_backlink", base_ok.replace("[[#^p01|0]]", "[[#^p99|0]]"), "不存在的正文块锚点"),
            ("raw_footnote_left", base_ok.replace("引用 [[#^F-001|[F-001]]]。 ^p01", "引用 [^F-001]。"), "未编译的草稿脚注"),
            ("missing_def_anchor", base_ok.replace(" ^F-001\n", "\n"), "末尾缺少块锚点"),
        ]
        with tempfile.TemporaryDirectory() as td:
            for name, content, expected_msg in cases:
                report = Path(td) / f"{name}.md"
                report.write_text(content, encoding="utf-8")
                res = report_lint.lint_report(report)
                self.assertEqual(res["exit_code"], 2, f"{name} should fail: {res}")
                self.assertTrue(
                    any(b["rule_id"] == "HB1" and expected_msg in b["message"] for b in res["hard_blocks"]),
                    f"{name} missing expected HB1 ({expected_msg}): {res['hard_blocks']}",
                )


if __name__ == "__main__":
    unittest.main()
