#!/usr/bin/env python3
"""Offline unit tests and static compliance checks for gemini-dual-research v3.2."""

from __future__ import annotations

import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

SKILL_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_ROOT / "scripts"
EXPECTED_CANONICAL = Path("/Users/vamlevord/Developer/codex-skills/skills/gemini-dual-research").resolve()


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


url_policy_mod = _load_module("url_policy", SCRIPTS_DIR / "url_policy.py")
harvest_mod = _load_module("harvest_gemini_url", SCRIPTS_DIR / "harvest_gemini_url.py")
prep_mod = _load_module("prep_audit", SCRIPTS_DIR / "prep_audit.py")
merge_mod = _load_module("merge_ledger", SCRIPTS_DIR / "merge_ledger.py")
finalize_mod = _load_module("finalize_obsidian", SCRIPTS_DIR / "finalize_obsidian.py")
validate_mod = _load_module("validate_report", SCRIPTS_DIR / "validate_report.py")


def _create_sample_docx(path: Path, repeat_paragraphs: int = 12, include_many_links: bool = True) -> None:
    """Build a minimal valid .docx archive with headings and hyperlinks."""
    rels_items = [
        ("rId1", "https://www.sec.gov/Archives/edgar/data/1045810/000104581026000012/nvda-20260125.htm"),
        ("rId2", "https://www.google.com/url?q=https%3A%2F%2Fwww.federalregister.gov%2Fdocuments%2F2026%2F01%2F15%2F2026-00123"),
        ("rId3", "https://www.reuters.com/technology/ai-chip-rules-2026-02-10/"),
        ("rId4", "https://www.bis.doc.gov/index.php/documents/regulations-docs/2026-rule"),
        ("rId5", "https://www.congress.gov/bill/119th-congress/senate-bill/1234/text"),
    ]
    if not include_many_links:
        rels_items = rels_items[:2]

    rels_xml_lines = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
    ]
    for rid, target in rels_items:
        escaped = target.replace("&", "&amp;")
        rels_xml_lines.append(
            f'  <Relationship Id="{rid}" '
            f'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/hyperlink" '
            f'Target="{escaped}" TargetMode="External"/>'
        )
    rels_xml_lines.append("</Relationships>")

    body_parts = [
        '<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>Executive Overview</w:t></w:r></w:p>',
        '<w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr><w:r><w:t>Regulatory Findings</w:t></w:r></w:p>',
    ]
    for idx, (rid, _) in enumerate(rels_items, start=1):
        body_parts.append(
            f'<w:p><w:r><w:t>Source item {idx}: </w:t></w:r>'
            f'<w:hyperlink r:id="{rid}"><w:r><w:t>Official Document {idx}</w:t></w:r></w:hyperlink>'
            f'<w:r><w:t> confirms binding export compliance requirements in 2026.</w:t></w:r></w:p>'
        )
    filler = "Detailed regulatory analysis covering licensing thresholds, supply chain bottlenecks, and contractual enforcement mechanisms across jurisdictions. "
    for i in range(repeat_paragraphs):
        body_parts.append(f"<w:p><w:r><w:t>Paragraph {i + 1}: {filler}</w:t></w:r></w:p>")

    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<w:body>{''.join(body_parts)}</w:body></w:document>"
    )

    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("word/document.xml", doc_xml)
        zf.writestr("word/_rels/document.xml.rels", "\n".join(rels_xml_lines))


def _build_raw_compliant_report() -> str:
    return "\n".join(
        [
            "# 某跨境科技监管格局深度研究报告",
            "",
            "- **运行模式**：Standard Mode（信息截止日：2026-11-28）",
            "",
            "## 1. 核心判断与演化时间线",
            "",
            "**监管门槛已由单点许可转向全链路算力合规审查。** 2026-01-15 美国商务部发布最新修订规则[^R01]，随后 2026-03-20 上市主体在年报中披露合规成本上升[^R02]。2026-06-10 欧盟监管机构同步发布指引[^R03]，2026-09-05 路透社披露跨国供应链调整落地[^R04]。",
            "",
            "```mermaid",
            "%%{init: {'flowchart': {'nodeSpacing': 24, 'rankSpacing': 30, 'htmlLabels': true}, 'themeVariables': {'fontSize': '14px'}}}%%",
            "flowchart TB",
            '    A["2026-01-15<br/>规则修订"] --> B["2026-03-20<br/>主体年报披露"]',
            '    B --> C["2026-06-10<br/>欧盟指引"]',
            '    C --> D["2026-09-05<br/>供应链重构"]',
            "```",
            "",
            "### 关键里程碑表",
            "",
            "| 日期 | 主体/法域 | 关键事件与文号 | 对核心结论的边际影响 |",
            "| :--- | :--- | :--- | :--- |",
            "| 2026-01-15 | 美国商务部 BIS | 出口管制修订案 | 提高高端算力许可门槛[^R01] |",
            "| 2026-03-20 | 上市公司 | 2025 财年 10-K 披露 | 确认区域营收承压[^R02] |",
            "| 2026-06-10 | 欧盟委员会 | 高风险 AI 合规指引 | 增加数据驻留约束[^R03] |",
            "| 2026-09-05 | 行业供应链 | 跨境产能转移落地 | 验证中长期重构趋势[^R04] |",
            "",
            "## 2. 核心推断依据与证据层级表",
            "",
            "| 推断维度 | 证据层级 | 关键依据 | 反证触发条件 |",
            "| :--- | :--- | :--- | :--- |",
            "| 许可收紧持续性 | `[公开实证]` | 联邦公报生效条款[^R01] | 行政令正式豁免 |",
            "| 企业利润率弹性 | `[多源交叉]` | 年报披露与媒体核实[^R02][^R04] | 替代架构放量 |",
            "",
            "## 研究底稿与稽核追踪索引",
            "",
            "- [audit_diff_log.md](file:///tmp/demo/output/audit_diff_log.md)",
            "- [claim_ledger.md](file:///tmp/demo/audit/claim_ledger.md)",
            "- [draft_neon.md](file:///tmp/demo/_drafts/draft_neon.md)",
            "",
            "## 参考文献与权威信源全索引",
            "",
            "[^R01]: `[监管与官报]` **Export Control Final Rule** — BIS (`2026-01-15`) | [原文直达](https://www.federalregister.gov/documents/2026/01/15/2026-00123)",
            "[^R02]: `[主体公告]` **FY2025 Annual Report Form 10-K** — SEC EDGAR (`2026-03-20`) | [原文直达](https://www.sec.gov/Archives/edgar/data/1045810/000104581026000012/nvda-20260125.htm)",
            "[^R03]: `[监管与官报]` **EU AI Compliance Guidance** — European Commission (`2026-06-10`) | [原文直达](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R1689)",
            "[^R04]: `[权威媒体]` **Global chip supply chain shifts under new rules** — Reuters (`2026-09-05`) | [原文直达](https://www.reuters.com/technology/global-chip-supply-chain-2026-09-05/)",
            "",
        ]
    )


def _build_compliant_report() -> str:
    compiled, _ = finalize_mod.compile_report_text(_build_raw_compliant_report())
    return compiled


class TestHarvestGeminiUrl(unittest.TestCase):
    def test_docx_harvest_success_and_unwrap(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            docx_file = root / "export.docx"
            _create_sample_docx(docx_file, repeat_paragraphs=12, include_many_links=True)

            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPTS_DIR / "harvest_gemini_url.py"),
                    "--mode",
                    "tab-b",
                    "--input",
                    str(docx_file),
                    "--out-dir",
                    str(root / "task"),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            payload = json.loads(proc.stdout.strip())
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["source_type"], "docx")
            self.assertGreater(payload["md_bytes"], 1500)
            self.assertEqual(payload["heading_count"], 2)
            self.assertGreaterEqual(payload["anchors_direct"], 5)
            self.assertIsNone(payload["warning"])

            md_text = Path(payload["md_path"]).read_text(encoding="utf-8")
            self.assertIn("# Executive Overview", md_text)
            self.assertIn("## Regulatory Findings", md_text)
            self.assertIn("https://www.federalregister.gov/documents/2026/01/15/2026-00123", md_text)

            urls = json.loads(Path(payload["urls_path"]).read_text(encoding="utf-8"))
            self.assertEqual(len(urls), 5)
            self.assertTrue(all("urlClass" in u and "unwrappedHref" in u for u in urls))

    def test_docx_low_anchor_warning_non_blocking(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            docx_file = root / "low_anchors.docx"
            _create_sample_docx(docx_file, repeat_paragraphs=14, include_many_links=False)

            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = harvest_mod.main(
                    ["--mode", "tab-b", "--input", str(docx_file), "--out-dir", str(root / "task")]
                )
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue().strip())
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["warning"], "LOW_ANCHOR_COUNT")

    def test_clipboard_html_decoder_and_parser(self) -> None:
        sample_html = (
            "<html><body><h1>Deep Research Summary</h1><h2>Key Findings</h2>"
            '<p>Official filing at <a href="https://www.google.com/url?q=https%3A%2F%2Fwww.sec.gov%2FArchives%2Fedgar%2Fdoc1">SEC Filing</a> '
            'and report at <a href="https://www.reuters.com/world/item-1/">Reuters</a>.</p>'
            + "<p>" + ("Substantive analytical paragraph covering verified evidence and regulatory boundaries. " * 25) + "</p>"
            "</body></html>"
        )
        hex_payload = sample_html.encode("utf-8").hex().upper()
        osa_stdout = f"«data HTML{hex_payload}»\n"

        decoded = harvest_mod.decode_osascript_html_hex(osa_stdout)
        self.assertIsNotNone(decoded)
        md_text, urls = harvest_mod.parse_html_to_markdown_and_urls(decoded or "")
        self.assertIn("# Deep Research Summary", md_text)
        self.assertIn("## Key Findings", md_text)
        self.assertEqual(len(urls), 2)
        self.assertEqual(urls[0]["unwrappedHref"], "https://www.sec.gov/Archives/edgar/doc1")
        self.assertEqual(urls[0]["urlClass"], "DIRECT_WEBPAGE")

        with tempfile.TemporaryDirectory() as td:
            fake_osa = subprocess.CompletedProcess(["osascript"], 0, stdout=osa_stdout, stderr="")
            with mock.patch.object(harvest_mod.subprocess, "run", return_value=fake_osa):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = harvest_mod.main(["--mode", "tab-b", "--input", "clipboard", "--out-dir", td])
            self.assertEqual(rc, 0)
            payload = json.loads(buf.getvalue().strip())
            self.assertEqual(payload["source_type"], "clipboard")
            self.assertEqual(payload["anchors_direct"], 2)

    def test_tab_b_quality_gate_blocks_600b_soft_refusal_and_passes_valid_panel(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            soft_refusal = "Sorry, I cannot complete this deep research right now. " * 11  # ~600 bytes

            with (
                mock.patch.object(
                    harvest_mod,
                    "_run_ego_pulse",
                    return_value=(
                        {
                            "authRequired": False,
                            "spaceId": "space-soft-refusal",
                            "markdown": soft_refusal,
                            "anchors": [],
                            "panelMatched": False,
                        },
                        None,
                        None,
                    ),
                ),
                mock.patch.object(harvest_mod, "_close_task_space", return_value=True) as close_mock,
            ):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = harvest_mod.main(
                        [
                            "--mode",
                            "tab-b",
                            "--input",
                            "https://gemini.google.com/app/abc123",
                            "--out-dir",
                            str(root / "fail_case"),
                        ]
                    )
            self.assertEqual(rc, 30)
            close_mock.assert_called_once_with("space-soft-refusal")
            fail_payload = json.loads(buf.getvalue().strip())
            self.assertFalse(fail_payload["ok"])
            self.assertFalse(fail_payload["panel_matched"])
            self.assertTrue(fail_payload["space_closed"])
            self.assertIn("preview_head_300", fail_payload)
            self.assertIn("anchors_count", fail_payload)
            self.assertFalse((root / "fail_case" / "_drafts" / "draft_dr.md").exists())

            valid_md = (
                "# Comprehensive Deep Research Report\n\n## Section 1\n\n## Section 2\n\n## Section 3\n\n"
                + ("Verified multi-source analysis with concrete dates, statutes, and direct citations. " * 60)
            )
            valid_anchors = [
                {
                    "anchorText": f"Source {i}",
                    "rawHref": f"https://www.sec.gov/Archives/edgar/data/1000/doc{i}.htm",
                    "contextSnippet": f"Context for source {i}",
                }
                for i in range(1, 7)
            ]

            with (
                mock.patch.object(
                    harvest_mod,
                    "_run_ego_pulse",
                    return_value=(
                        {
                            "authRequired": False,
                            "spaceId": "space-valid-panel",
                            "markdown": valid_md,
                            "anchors": valid_anchors,
                            "panelMatched": True,
                        },
                        None,
                        None,
                    ),
                ),
                mock.patch.object(harvest_mod, "_close_task_space", return_value=True) as close_ok_mock,
            ):
                buf_ok = io.StringIO()
                with redirect_stdout(buf_ok):
                    rc_ok = harvest_mod.main(
                        [
                            "--mode",
                            "tab-b",
                            "--input",
                            "https://gemini.google.com/app/valid999",
                            "--out-dir",
                            str(root / "pass_case"),
                        ]
                    )
            self.assertEqual(rc_ok, 0)
            close_ok_mock.assert_called_once_with("space-valid-panel")
            ok_payload = json.loads(buf_ok.getvalue().strip())
            self.assertTrue(ok_payload["ok"])
            self.assertTrue(ok_payload["panel_matched"])
            self.assertTrue(ok_payload["space_closed"])
            self.assertGreater(ok_payload["md_bytes"], 4000)
            self.assertGreaterEqual(ok_payload["anchors_direct"], 5)
            self.assertTrue(Path(ok_payload["md_path"]).is_file())

    def test_auth_required_exit_20_preserves_space(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            with (
                mock.patch.object(
                    harvest_mod,
                    "_run_ego_pulse",
                    return_value=(
                        {"authRequired": True, "spaceId": "space-auth-keep", "markdown": "", "anchors": [], "panelMatched": False},
                        None,
                        None,
                    ),
                ),
                mock.patch.object(harvest_mod, "_close_task_space") as close_mock,
            ):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = harvest_mod.main(
                        [
                            "--mode",
                            "tab-b",
                            "--input",
                            "https://gemini.google.com/app/auth001",
                            "--out-dir",
                            td,
                        ]
                    )
            self.assertEqual(rc, 20)
            close_mock.assert_not_called()
            payload = json.loads(buf.getvalue().strip())
            self.assertEqual(payload["reason"], "AUTH_REQUIRED")
            self.assertEqual(payload["space_id"], "space-auth-keep")
            self.assertFalse(payload["space_closed"])

    def test_missing_file_exit_10(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = harvest_mod.main(["--mode", "tab-b", "--input", "/nonexistent/file.docx", "--out-dir", td])
            self.assertEqual(rc, 10)
            payload = json.loads(buf.getvalue().strip())
            self.assertEqual(payload["reason"], "INPUT_FILE_NOT_FOUND")

    def test_space_id_coercion_numeric_vs_named(self) -> None:
        self.assertEqual(harvest_mod._coerce_space_id("21"), 21)
        self.assertEqual(harvest_mod._coerce_space_id(" 21 "), 21)
        self.assertEqual(harvest_mod._coerce_space_id(21), 21)
        self.assertEqual(harvest_mod._coerce_space_id("named-space"), "named-space")
        self.assertIsNone(harvest_mod._coerce_space_id("   "))
        self.assertIsNone(harvest_mod._coerce_space_id(None))

        js_num = harvest_mod._build_ego_harvest_js(
            "tab-a", "https://gemini.google.com/app/test1", "/tmp/test1.out", "21", False
        )
        close_num = harvest_mod._build_close_space_js("21")
        self.assertIn("await taskSpace(21);", js_num)
        self.assertIn("await completeTaskSpace(21, { keep: false });", close_num)

        js_named = harvest_mod._build_ego_harvest_js(
            "tab-a", "https://gemini.google.com/app/test2", "/tmp/test2.out", "named-space", False
        )
        close_named = harvest_mod._build_close_space_js("named-space")
        self.assertIn('await taskSpace("named-space");', js_named)
        self.assertIn('await completeTaskSpace("named-space", { keep: false });', close_named)

        node_bin = shutil.which("node")
        if node_bin:
            js_tab_b = harvest_mod._build_ego_harvest_js(
                "tab-b", "https://gemini.google.com/app/test3", "/tmp/test3.out", "21", False
            )
            for label, script_body in [
                ("harvest_tab_a_num", js_num),
                ("harvest_tab_a_named", js_named),
                ("harvest_tab_b", js_tab_b),
                ("close_num", close_num),
                ("close_named", close_named),
            ]:
                wrapped = f"async function _() {{\n{script_body}\n}}\n"
                proc = subprocess.run(
                    [node_bin, "--input-type=module", "--check"],
                    input=wrapped,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, msg=f"node --check failed for {label}: {proc.stderr}")

    def test_tab_b_js_hardening_selectors_and_tables(self) -> None:
        js_tab_b = harvest_mod._build_ego_harvest_js(
            "tab-b", "https://gemini.google.com/app/deep1", "/tmp/deep1.out", None, False
        )
        self.assertNotIn('aria-label*="Close"', js_tab_b)
        self.assertNotIn('[role="dialog"], div', js_tab_b)
        self.assertIn('button[aria-label="Close panel"], button[aria-label="关闭面板"]', js_tab_b)
        self.assertIn(
            ".closest('deep-research-immersive-panel, immersive-panel, extended-response-panel, section, aside, [role=\"dialog\"]')",
            js_tab_b,
        )
        self.assertIn("tag === 'table'", js_tab_b)
        self.assertIn("querySelectorAll('tr')", js_tab_b)
        self.assertIn("tag === 'pre'", js_tab_b)
        self.assertIn("tag === 'code'", js_tab_b)
        self.assertIn("txt.length < 40", js_tab_b)

        self.assertNotIn("learn more", js_tab_b.lower())
        self.assertIn("aria-expanded", js_tab_b)
        self.assertIn("root.querySelectorAll('button, [role=\"button\"]')", js_tab_b)

        drawer_re = re.compile(r"\b(sources|show sources)\b|参考|来源", re.IGNORECASE)
        for sample in ("142 sources", "查看 142 个来源", "Sources", "Show sources"):
            self.assertLess(len(sample), 40)
            self.assertIsNotNone(drawer_re.search(sample), f"Drawer regex failed to match: {sample}")
        self.assertIsNone(drawer_re.search("Learn more"))

        node_bin = shutil.which("node")
        if node_bin:
            # Also syntax-check the embedded String.raw evaluate functions inside js_tab_b
            raw_blocks = re.findall(r"String\.raw`(.*?)`", js_tab_b, flags=re.DOTALL)
            self.assertGreaterEqual(len(raw_blocks), 3)
            for idx, block in enumerate(raw_blocks):
                proc = subprocess.run(
                    [node_bin, "--input-type=module", "--check"],
                    input=block + "\n",
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, msg=f"Embedded JS block {idx} syntax error: {proc.stderr}")


class TestPrepAudit(unittest.TestCase):
    def test_unwrap_grade_dedup_and_summary(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            drafts = task_dir / "_drafts"
            drafts.mkdir(parents=True)

            neon_urls = [
                {
                    "anchorText": "SEC 10-K",
                    "rawHref": "https://www.google.com/url?q=https%3A%2F%2Fwww.sec.gov%2FArchives%2Fedgar%2F10k.htm",
                    "unwrappedHref": "https://www.sec.gov/Archives/edgar/10k.htm",
                    "urlClass": "DIRECT_WEBPAGE",
                    "contextSnippet": "Annual filing",
                },
                {
                    "anchorText": "Vertex Redirect",
                    "rawHref": "https://vertexaisearch.cloud.google.com/grounding-api-redirect/abc123",
                    "unwrappedHref": "https://vertexaisearch.cloud.google.com/grounding-api-redirect/abc123",
                    "urlClass": "OPAQUE_REDIRECT",
                    "contextSnippet": "Opaque link",
                },
                {
                    "anchorText": "SEC Home",
                    "rawHref": "https://www.sec.gov/",
                    "unwrappedHref": "https://www.sec.gov/",
                    "urlClass": "DOMAIN_ONLY",
                    "contextSnippet": "Homepage",
                },
            ]
            dr_urls = [
                {
                    "anchorText": "SEC 10-K dup with utm",
                    "rawHref": "https://www.sec.gov/Archives/edgar/10k.htm?utm_source=gemini",
                    "unwrappedHref": "https://www.sec.gov/Archives/edgar/10k.htm?utm_source=gemini",
                    "urlClass": "DIRECT_WEBPAGE",
                    "contextSnippet": "Duplicate link",
                },
                {
                    "anchorText": "Reuters report",
                    "rawHref": "https://www.reuters.com/technology/chip-export-2026-01-20/",
                    "unwrappedHref": "https://www.reuters.com/technology/chip-export-2026-01-20/",
                    "urlClass": "DIRECT_WEBPAGE",
                    "contextSnippet": "Tier 1 media",
                },
                {
                    "anchorText": "Forum post",
                    "rawHref": "https://exampleblog.org/posts/random-opinion",
                    "unwrappedHref": "https://exampleblog.org/posts/random-opinion",
                    "urlClass": "DIRECT_WEBPAGE",
                    "contextSnippet": "Noisy blog",
                },
            ]
            (drafts / "draft_neon_urls.json").write_text(json.dumps(neon_urls), encoding="utf-8")
            (drafts / "draft_dr_urls.json").write_text(json.dumps(dr_urls), encoding="utf-8")

            proc = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "prep_audit.py"), "--task-dir", str(task_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            out = json.loads(proc.stdout.strip())
            self.assertTrue(out["ok"])
            self.assertEqual(out["total_raw"], 6)
            self.assertEqual(out["total_unique"], 5)
            self.assertEqual(out["counts"]["A-DIRECT"], 1)
            self.assertEqual(out["counts"]["B-SECONDARY"], 1)
            self.assertEqual(out["counts"]["C-NOISY"], 1)
            self.assertEqual(out["counts"]["D-DOMAIN"], 1)
            self.assertEqual(out["counts"]["E-REDIRECT"], 1)

            summary_text = (task_dir / "audit" / "url_summary.md").read_text(encoding="utf-8")
            self.assertIn("A-DIRECT", summary_text)
            self.assertIn("E-REDIRECT", summary_text)
            self.assertIn("https://www.sec.gov/Archives/edgar/10k.htm", summary_text)
            self.assertNotIn("~", summary_text)


class TestMergeLedger(unittest.TestCase):
    def test_merge_updates_appends_and_builds_sequential_verified_sources(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            audit_dir = task_dir / "audit"
            supp_dir = audit_dir / "supplements"
            supp_dir.mkdir(parents=True)

            ledger_md = "\n".join(
                [
                    "# Claim Ledger",
                    "",
                    "| ClaimID | Category | Atomic Claim | Draft A Citation & URL Grade | Draft B Match & URL Grade | Stage 3 Action | Final Verdict | Verified Primary Source (Title / Issuer / Date / Direct URL) |",
                    "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
                    "| C01 | RULE | Export rule effective Jan 2026 | D-DOMAIN | E-REDIRECT | Verify official text | PENDING | - |",
                    "| C02 | NUM | Capex rose 40% YoY | B-SECONDARY | B-SECONDARY | Keep | CANDIDATE_VERIFIED | [Reuters Capex](https://www.reuters.com/business/capex-2026-02-01/) / Reuters / 2026-02-01 |",
                    "",
                ]
            )
            (audit_dir / "claim_ledger.md").write_text(ledger_md, encoding="utf-8")

            supp_md = "\n".join(
                [
                    "# Target T01",
                    "",
                    "ClaimID | Verdict | Exact Verbatim Quote | Title | Issuer | PubDate | Direct URL",
                    "C01 | CORRECTED | Effective date is January 15, 2026 | Export Control Final Rule | BIS | 2026-01-15 | https://www.federalregister.gov/documents/2026/01/15/2026-00123",
                    "C99 | SUPPLEMENTED | Secondary licensing cliff triggered above 10k units | Senate Hearing Transcript | U.S. Senate | 2026-04-02 | https://www.congress.gov/event/119th-congress/senate-event/5555",
                    "C98 | VERIFIED | Homepage link should be filtered out | Home | SEC | 2026-01-01 | https://www.sec.gov/",
                    "C97 | DROPPED | Retracted rumor | Blog | Unknown | 2026-01-02 | https://example.org/rumor",
                    "",
                ]
            )
            (supp_dir / "T01.md").write_text(supp_md, encoding="utf-8")

            proc = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "merge_ledger.py"), "--task-dir", str(task_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            res = json.loads(proc.stdout.strip())
            self.assertTrue(res["ok"])
            self.assertEqual(res["updated_claims"], 1)
            self.assertEqual(res["added_claims"], 3)
            self.assertEqual(res["verified_sources_count"], 3)

            updated_ledger = (audit_dir / "claim_ledger.md").read_text(encoding="utf-8")
            self.assertIn("| C01 |", updated_ledger)
            self.assertIn("| CORRECTED |", updated_ledger)
            self.assertIn("| C99 |", updated_ledger)

            sources = json.loads((audit_dir / "verified_sources.json").read_text(encoding="utf-8"))
            self.assertEqual([s["ref_id"] for s in sources], ["R01", "R02", "R03"])
            for src in sources:
                self.assertNotIn(src["url"], ("https://www.sec.gov/", "https://example.org/rumor"))
                self.assertNotRegex(src["obsidian_footnote"], r"\bC\d{2,3}\b")

    def test_merge_ledger_multi_url_cell_extracts_all_sources(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            audit_dir = task_dir / "audit"
            (audit_dir / "supplements").mkdir(parents=True)

            ledger_md = "\n".join(
                [
                    "# Claim Ledger",
                    "",
                    "| ClaimID | Category | Atomic Claim | Draft A Citation & URL Grade | Draft B Match & URL Grade | Stage 3 Action | Final Verdict | Verified Primary Source (Title / Issuer / Date / Direct URL) |",
                    "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
                    "| C01 | NUM | Multi-source verified revenue & guidance | A-DIRECT | B-SECONDARY | Keep | CANDIDATE_VERIFIED | [SEC Form 10-K](https://www.sec.gov/Archives/edgar/data/1045810/10k-2026.htm) / SEC / 2026-01-15; [Reuters Revenue Report](https://www.reuters.com/technology/nvda-revenue-2026-02-01/) / Reuters / 2026-02-01 |",
                    "",
                ]
            )
            (audit_dir / "claim_ledger.md").write_text(ledger_md, encoding="utf-8")

            proc = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "merge_ledger.py"), "--task-dir", str(task_dir)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
            res = json.loads(proc.stdout.strip())
            self.assertTrue(res["ok"])
            self.assertEqual(res["verified_sources_count"], 2)

            sources = json.loads((audit_dir / "verified_sources.json").read_text(encoding="utf-8"))
            self.assertEqual([s["ref_id"] for s in sources], ["R01", "R02"])
            urls = {s["url"] for s in sources}
            self.assertIn("https://www.sec.gov/Archives/edgar/data/1045810/10k-2026.htm", urls)
            self.assertIn("https://www.reuters.com/technology/nvda-revenue-2026-02-01/", urls)


class TestValidateReport(unittest.TestCase):
    def _run_validator(self, content: str, extra_args: list[str] | None = None) -> subprocess.CompletedProcess[str]:
        with tempfile.TemporaryDirectory() as td:
            rpt = Path(td) / "final_report.md"
            rpt.write_text(content, encoding="utf-8")
            cmd = [sys.executable, str(SCRIPTS_DIR / "validate_report.py"), "--report", str(rpt)]
            if extra_args:
                cmd.extend(extra_args)
            return subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                check=False,
            )

    def test_compliant_report_passes(self) -> None:
        proc = self._run_validator(_build_compliant_report())
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        self.assertIn("PASS:", proc.stdout)

    def test_negative_sample_1_body_audit_leak(self) -> None:
        bad = _build_compliant_report().replace("监管门槛已由单点许可", "经 Stage 3 补源核验，监管门槛已由单点许可")
        proc = self._run_validator(bad)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("[AUDIT_LEAK]", proc.stdout)

    def test_negative_sample_2_contrastive_negation(self) -> None:
        bad = _build_compliant_report().replace("监管门槛已由单点许可转向全链路算力合规审查。", "这并非短期波动，而是结构性重估。")
        proc = self._run_validator(bad)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("[CONTRASTIVE_NEGATION]", proc.stdout)

    def test_negative_sample_3_forbidden_tilde(self) -> None:
        bad = _build_compliant_report().replace("确认区域营收承压", "预计影响 10%~15% 区域营收")
        proc = self._run_validator(bad)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("[FORBIDDEN_TILDE]", proc.stdout)

    def test_negative_sample_4_vertexaisearch_redirect(self) -> None:
        bad = _build_compliant_report().replace(
            "https://www.reuters.com/technology/global-chip-supply-chain-2026-09-05/",
            "https://vertexaisearch.cloud.google.com/grounding-api-redirect/xyz789",
        )
        proc = self._run_validator(bad)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("[URL_PURITY]", proc.stdout)

    def test_negative_sample_5_footnote_patch_id_r02b(self) -> None:
        bad = (
            _build_compliant_report()
            .replace("[[#^R02|[R02]]]", "[[#^R02b|[R02b]]]")
            .replace("[[#^R02\\|[R02]]]", "[[#^R02b\\|[R02b]]]")
            .replace("- **R02** ", "- **R02b** ")
            .replace(" ^R02", " ^R02b")
        )
        proc = self._run_validator(bad)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("[OBSIDIAN_FOOTNOTE_CLOSURE]", proc.stdout)

    def test_negative_sample_6_references_before_audit_index(self) -> None:
        base = _build_compliant_report()
        idx_audit = base.index("## 研究底稿与稽核追踪索引")
        idx_refs = base.index("## 参考文献与权威信源全索引")
        swapped = base[:idx_audit] + base[idx_refs:] + "\n" + base[idx_audit:idx_refs]
        proc = self._run_validator(swapped)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("[TRAILING_CHAPTER_ORDER]", proc.stdout)

    def test_negative_sample_7_footnote_leaks_claim_id_c07(self) -> None:
        bad = _build_compliant_report().replace(
            "- **R01** `[监管与官报]` **Export Control Final Rule**",
            "- **R01** `[监管与官报]` **Export Control Final Rule** (对应 C07)",
        )
        proc = self._run_validator(bad)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("[OBSIDIAN_FOOTNOTE_CLOSURE]", proc.stdout)

    def test_negative_sample_8_mermaid_on_demand_default_and_explicit_threshold(self) -> None:
        no_mermaid = re.sub(r"```mermaid.*?```\n?", "", _build_compliant_report(), flags=re.DOTALL)
        # Default is on-demand (min_events_mermaid=0): passes without forced Mermaid
        proc_default = self._run_validator(no_mermaid)
        self.assertEqual(proc_default.returncode, 0, msg=proc_default.stdout + proc_default.stderr)
        # Explicit --min-events-mermaid 4 still enforces Mermaid presence
        proc_strict = self._run_validator(no_mermaid, extra_args=["--min-events-mermaid", "4"])
        self.assertEqual(proc_strict.returncode, 1)
        self.assertIn("[EVIDENCE_TABLE_AND_TIMELINE]", proc_strict.stdout)

    def test_validate_report_run_mode_meta_variants_pass(self) -> None:
        base = _build_compliant_report()
        variant_1 = base.replace(
            "- **运行模式**：Standard Mode（信息截止日：2026-11-28）",
            "- **双初稿运行模式**：Deep Mode（Draft A + Draft B，信息截止日：2026-11-28）",
        )
        proc1 = self._run_validator(variant_1)
        self.assertEqual(proc1.returncode, 0, msg=proc1.stdout + proc1.stderr)

        variant_2 = base.replace(
            "- **运行模式**：Standard Mode（信息截止日：2026-11-28）",
            "- **运行模式透明披露**：Draft A + Draft B 联合核验（信息截止日：2026-11-28）",
        )
        proc2 = self._run_validator(variant_2)
        self.assertEqual(proc2.returncode, 0, msg=proc2.stdout + proc2.stderr)

    def test_validate_report_c919_no_false_positive_and_c120_bracket_caught(self) -> None:
        base = _build_compliant_report()
        ok_c919 = base.replace(
            "监管门槛已由单点许可转向全链路算力合规审查。",
            "监管门槛已由单点许可转向全链路算力合规审查，国产大飞机 C919 交付量同步受供应链合规影响。",
        )
        proc_ok = self._run_validator(ok_c919)
        self.assertEqual(proc_ok.returncode, 0, msg=proc_ok.stdout + proc_ok.stderr)

        for leaked_token in ("[C120]", "C01 - C120", "C07"):
            bad = base.replace(
                "监管门槛已由单点许可转向全链路算力合规审查。",
                f"监管门槛已由单点许可转向全链路算力合规审查（参考 {leaked_token}）。",
            )
            proc_bad = self._run_validator(bad)
            self.assertEqual(proc_bad.returncode, 1, msg=f"Expected leak caught for {leaked_token}: {proc_bad.stdout}")
            self.assertIn("[AUDIT_LEAK]", proc_bad.stdout)

    def test_validate_blocks_raw_footnotes_unescaped_table_and_bad_backlinks(self) -> None:
        raw_draft = _build_raw_compliant_report()
        # Default mode rejects uncompiled raw footnotes
        proc_raw = self._run_validator(raw_draft)
        self.assertEqual(proc_raw.returncode, 1)
        self.assertIn("[OBSIDIAN_FOOTNOTE_CLOSURE]", proc_raw.stdout)

        # --allow-raw-footnotes passes valid raw draft
        proc_allow = self._run_validator(raw_draft, extra_args=["--allow-raw-footnotes"])
        self.assertEqual(proc_allow.returncode, 0, msg=proc_allow.stdout + proc_allow.stderr)

        base = _build_compliant_report()
        # Unescaped table pipe
        bad_table = base.replace("[[#^R01\\|[R01]]]", "[[#^R01|[R01]]]", 1)
        p1 = self._run_validator(bad_table)
        self.assertEqual(p1.returncode, 1)
        self.assertIn("[OBSIDIAN_FOOTNOTE_CLOSURE]", p1.stdout)

        # Orphan backlink target ^p99
        bad_backlink = base.replace("[[#^p01|", "[[#^p99|", 1)
        p2 = self._run_validator(bad_backlink)
        self.assertEqual(p2.returncode, 1)
        self.assertIn("[OBSIDIAN_FOOTNOTE_CLOSURE]", p2.stdout)

        # Duplicate block ID in body
        bad_dup_bid = base.replace("^t02", "^t01")
        p3 = self._run_validator(bad_dup_bid)
        self.assertEqual(p3.returncode, 1)
        self.assertIn("[OBSIDIAN_FOOTNOTE_CLOSURE]", p3.stdout)

        # ^t01 touching table last row without blank line
        bad_tight_table = base.replace("\n\n^t01\n", "\n^t01\n")
        p4 = self._run_validator(bad_tight_table)
        self.assertEqual(p4.returncode, 1)
        self.assertIn("[OBSIDIAN_FOOTNOTE_CLOSURE]", p4.stdout)

    def test_validate_refs_dates_isolated_from_body_dates(self) -> None:
        raw = "\n".join(
            [
                "# 单日期正文与多日期文献隔离测试",
                "",
                "- **运行模式**：Standard Mode（信息截止日：2026-11-28）",
                "",
                "## 1. 核心推断依据与证据层级表",
                "",
                "正文仅包含 2026-01-15 一个有效日期，其余日期全部位于文末参考文献发布日期中[^R01][^R02][^R03][^R04][^R05]。",
                "",
                "| 推断维度 | 证据层级 | 关键依据 | 反证触发条件 |",
                "| :--- | :--- | :--- | :--- |",
                "| 规则边界 | `[公开实证]` | 官方公告[^R01] | 新规修订 |",
                "",
                "## 研究底稿与稽核追踪索引",
                "",
                "- [audit_diff_log.md](file:///tmp/demo/output/audit_diff_log.md)",
                "",
                "## 参考文献与权威信源全索引",
                "",
                "[^R01]: `[监管与官报]` **Doc 1** — BIS (`2026-01-15`) | [原文直达](https://www.federalregister.gov/documents/2026/01/15/1)",
                "[^R02]: `[监管与官报]` **Doc 2** — BIS (`2026-02-15`) | [原文直达](https://www.federalregister.gov/documents/2026/02/15/2)",
                "[^R03]: `[监管与官报]` **Doc 3** — BIS (`2026-03-15`) | [原文直达](https://www.federalregister.gov/documents/2026/03/15/3)",
                "[^R04]: `[监管与官报]` **Doc 4** — BIS (`2026-04-15`) | [原文直达](https://www.federalregister.gov/documents/2026/04/15/4)",
                "[^R05]: `[监管与官报]` **Doc 5** — BIS (`2026-05-15`) | [原文直达](https://www.federalregister.gov/documents/2026/05/15/5)",
                "",
            ]
        )
        compiled, _ = finalize_mod.compile_report_text(raw)
        proc = self._run_validator(compiled)
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)

    def test_validate_mermaid_rules_visual_width_and_subgraph_exclusion(self) -> None:
        base = _build_compliant_report()

        def replace_mermaid(block_body: str) -> str:
            return re.sub(
                r"```mermaid.*?```",
                "```mermaid\n" + block_body + "\n```",
                base,
                flags=re.DOTALL,
            )

        # 1. flowchart LR with subgraph -> blocked
        bad_lr_sg = replace_mermaid(
            'flowchart LR\n    subgraph Reg["泳道"]\n        A1["2026-01-15<br/>节点A"] --> A2["2026-02-15<br/>节点B"]\n    end'
        )
        p1 = self._run_validator(bad_lr_sg)
        self.assertEqual(p1.returncode, 1)
        self.assertIn("[EVIDENCE_TABLE_AND_TIMELINE]", p1.stdout)

        # 2. flowchart LR with > 6 nodes -> blocked
        bad_lr_7 = replace_mermaid(
            "flowchart LR\n" + "\n".join(f'    N{i}["2026-01-0{i}<br/>节点{i}"]' for i in range(1, 8))
        )
        p2 = self._run_validator(bad_lr_7)
        self.assertEqual(p2.returncode, 1)
        self.assertIn("[EVIDENCE_TABLE_AND_TIMELINE]", p2.stdout)

        # 3. flowchart TB with > 14 nodes -> blocked
        bad_15 = replace_mermaid(
            "flowchart TB\n" + "\n".join(f'    N{i}["2026-01-{i:02d}<br/>节点{i}"]' for i in range(1, 16))
        )
        p3 = self._run_validator(bad_15)
        self.assertEqual(p3.returncode, 1)
        self.assertIn("[EVIDENCE_TABLE_AND_TIMELINE]", p3.stdout)

        # 4. Single line > 36 visual units (19 CJK chars = 38 units) -> blocked
        bad_wide = replace_mermaid(
            'flowchart TB\n    A1["这是一个超过十八个汉字视觉宽度上限的节点标签"]'
        )
        p4 = self._run_validator(bad_wide)
        self.assertEqual(p4.returncode, 1)
        self.assertIn("[EVIDENCE_TABLE_AND_TIMELINE]", p4.stdout)

        # 5. Long subgraph title (>18 CJK chars) + 28-char ASCII node label + compliant TB -> PASS
        good_tb = replace_mermaid(
            "%%{init: {'flowchart': {'nodeSpacing': 24, 'rankSpacing': 30, 'htmlLabels': true}}}%%\n"
            "flowchart TB\n"
            '    subgraph Reg["超过十八个汉字的泳道标题不被误报且保持清晰"]\n'
            '        A1["2026-01-15<br/>NDRC Tariff Reform Phase One"] --> A2["2026-03-20<br/>合规成本上升披露"]\n'
            "    end"
        )
        p5 = self._run_validator(good_tb)
        self.assertEqual(p5.returncode, 0, msg=p5.stdout + p5.stderr)

        # 6. Non-flowchart Mermaid (sequenceDiagram) -> PASS
        good_seq = replace_mermaid(
            "sequenceDiagram\n    participant Reg as 监管机构超过十八个汉字的参与者名称也不应误报\n    Reg->>Mkt: 发布指引"
        )
        p6 = self._run_validator(good_seq)
        self.assertEqual(p6.returncode, 0, msg=p6.stdout + p6.stderr)


class TestFinalizeObsidian(unittest.TestCase):
    def test_finalize_paragraphs_lists_quotes_and_tables_exact_backlinks(self) -> None:
        raw = "\n".join(
            [
                "# 双向索引测试报告",
                "",
                "## 执行摘要",
                "",
                "摘要首段引用文献一[^R01]，且同一段再次引用文献一[^R01]应自动去重。",
                "",
                "### 3.1 市场机制演化",
                "",
                "多行段落第一行引用[^R01]，",
                "多行段落第二行引用[^R02]。",
                "",
                "- 列表项一第一行引用[^R01]",
                "  列表项一续行补充说明。",
                "- 列表项二引用[^R02]",
                "",
                "> 引用块第一行[^R01]",
                "> 引用块第二行。",
                "",
                "| 指标 | 数值 |",
                "| :--- | :--- |",
                "| 峰谷价差 | 0.152 元[^R01][^R02] |",
                "",
                "## 参考文献与权威信源全索引",
                "",
                "[^R01]: `[监管与官报]` **Doc 1** — NDRC (`2026-01-30`) | [原文直达](https://www.ndrc.gov.cn/doc/1.html)",
                "[^R02]: `[权威媒体]` **Doc 2** — Reuters (`2026-02-10`) | [原文直达](https://www.reuters.com/doc/2.html)",
                "",
            ]
        )
        compiled, stats = finalize_mod.compile_report_text(raw)
        self.assertEqual(stats["refs_compiled"], 2)
        self.assertEqual(stats["blocks_anchored"], 5)
        self.assertEqual(stats["tables_anchored"], 1)
        self.assertFalse(stats["idempotent_noop"])

        # Table citation escaped with \| and ^t01 separated by blank line
        self.assertIn("| 峰谷价差 | 0.152 元[[#^R01\\|[R01]]][[#^R02\\|[R02]]] |\n\n^t01\n", compiled)
        # Multi-line paragraph anchored at its last line
        self.assertIn("多行段落第二行引用[[#^R02|[R02]]]。 ^p02", compiled)
        # Multi-line list item anchored at its own last continuation line
        self.assertIn("  列表项一续行补充说明。 ^p03", compiled)
        # Blockquote anchored at its last line
        self.assertIn("> 引用块第二行。 ^p05", compiled)
        # R01 backlinks: 摘要 (deduped!), 3.1①, 3.1②, 3.1③, 3.1表
        self.assertIn(
            "· ↩ [[#^p01|摘要]] [[#^p02|3.1①]] [[#^p03|3.1②]] [[#^p05|3.1③]] [[#^t01|3.1表]] ^R01",
            compiled,
        )
        # R02 backlinks: 3.1①, 3.1②, 3.1表
        self.assertIn(
            "· ↩ [[#^p02|3.1①]] [[#^p04|3.1②]] [[#^t01|3.1表]] ^R02",
            compiled,
        )

    def test_finalize_idempotent_and_collision_free_on_prepend(self) -> None:
        raw = _build_raw_compliant_report()
        with tempfile.TemporaryDirectory() as td:
            rpt = Path(td) / "report.md"
            rpt.write_text(raw, encoding="utf-8")

            # First compile
            p1 = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "finalize_obsidian.py"), "--report", str(rpt)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p1.returncode, 0, msg=p1.stdout + p1.stderr)
            out1 = json.loads(p1.stdout.strip())
            self.assertTrue(out1["ok"])
            self.assertFalse(out1["idempotent_noop"])
            first_bytes = rpt.read_bytes()

            # --check passes with exit 0
            p_chk = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "finalize_obsidian.py"), "--report", str(rpt), "--check"],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_chk.returncode, 0, msg=p_chk.stdout + p_chk.stderr)

            # Second compile is byte-identical idempotent noop
            p2 = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "finalize_obsidian.py"), "--report", str(rpt)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p2.returncode, 0, msg=p2.stdout + p2.stderr)
            out2 = json.loads(p2.stdout.strip())
            self.assertTrue(out2["idempotent_noop"])
            self.assertEqual(rpt.read_bytes(), first_bytes)
            self.assertNotIn("\\\\|", rpt.read_text(encoding="utf-8"))

            # Prepend a new cited paragraph before existing ^p01 and re-run
            modified = rpt.read_text(encoding="utf-8").replace(
                "## 1. 核心判断与演化时间线\n\n",
                "## 1. 核心判断与演化时间线\n\n前置新增段落引用[^R01]。\n\n",
                1,
            )
            rpt.write_text(modified, encoding="utf-8")
            p3 = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "finalize_obsidian.py"), "--report", str(rpt)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p3.returncode, 0, msg=p3.stdout + p3.stderr)
            after_prepend = rpt.read_text(encoding="utf-8")
            self.assertIn("前置新增段落引用[[#^R01|[R01]]]。 ^p02", after_prepend)
            # Existing ^p01 preserved without collision
            self.assertEqual(after_prepend.count(" ^p01"), 1)
            self.assertIn("[[#^p02|1①]] [[#^p01|1②]]", after_prepend)

    def test_finalize_preserves_code_fences_inline_code_and_math_blocks(self) -> None:
        raw = "\n".join(
            [
                "# 保护区与美元金额测试",
                "",
                "## 1. 正文测试",
                "",
                "行内代码 `[^R01]` 保留，行内公式 $x + y[^R01]$ 保留，但金融美元金额区间 营收由 $100M 增至[^R01] $200M 必须正常编译。",
                "",
                "```markdown",
                "代码块内 [^R01] 绝不改写",
                "```",
                "",
                "$$",
                "P = a + b[^R01]",
                "$$",
                "",
                "## 参考文献与权威信源全索引",
                "",
                "[^R01]: `[主体公告]` **Annual Filing** — SEC (`2026-03-01`) | [原文直达](https://www.sec.gov/Archives/edgar/1.htm)",
                "",
            ]
        )
        compiled, _ = finalize_mod.compile_report_text(raw)
        self.assertIn("行内代码 `[^R01]` 保留", compiled)
        self.assertIn("行内公式 $x + y[^R01]$ 保留", compiled)
        self.assertIn("营收由 $100M 增至[[#^R01|[R01]]] $200M 必须正常编译。 ^p01", compiled)
        self.assertIn("代码块内 [^R01] 绝不改写", compiled)
        self.assertIn("P = a + b[^R01]", compiled)

    def test_finalize_fail_closed_exit_codes_and_no_partial_write(self) -> None:
        base = _build_raw_compliant_report()
        cases = [
            # exit 10: missing Refs section
            (base.split("## 参考文献与权威信源全索引")[0], 10),
            # exit 10: trailing ## heading after Refs
            (base + "\n## 误放附录\n\n内容\n", 10),
            # exit 20: orphan ref
            (base.replace("[^R04]", "[^R04][^R99]"), 20),
            # exit 20: unused def
            (base + "[^R05]: `[权威媒体]` **Extra** — Reuters (`2026-10-01`) | [原文直达](https://www.reuters.com/extra/1)\n", 20),
            # exit 20: duplicate def
            (base + "[^R04]: `[权威媒体]` **Dup** — Reuters (`2026-10-02`) | [原文直达](https://www.reuters.com/dup/1)\n", 20),
            # exit 20: patch-suffix ID R02b
            (base.replace("[^R02]", "[^R02b]").replace("[^R02]:", "[^R02b]:"), 20),
        ]
        with tempfile.TemporaryDirectory() as td:
            for idx, (bad_text, expected_rc) in enumerate(cases):
                rpt = Path(td) / f"bad_{idx}.md"
                rpt.write_text(bad_text, encoding="utf-8")
                orig_bytes = rpt.read_bytes()
                proc = subprocess.run(
                    [sys.executable, str(SCRIPTS_DIR / "finalize_obsidian.py"), "--report", str(rpt)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, expected_rc, msg=f"case {idx}: {proc.stdout} {proc.stderr}")
                self.assertEqual(rpt.read_bytes(), orig_bytes, msg=f"case {idx} mutated file on failure")


class TestStaticSkillComplianceAndSymlinks(unittest.TestCase):
    EXPECTED_FILES = [
        "SKILL.md",
        "references/prompt-compiler.md",
        "references/browser-playbook.md",
        "references/audit-protocol.md",
        "scripts/url_policy.py",
        "scripts/harvest_gemini_url.py",
        "scripts/prep_audit.py",
        "scripts/merge_ledger.py",
        "scripts/finalize_obsidian.py",
        "scripts/validate_report.py",
        "tests/test_v3_scripts.py",
        "test-prompts.json",
    ]

    def test_all_11_files_exist_and_non_empty(self) -> None:
        for rel in self.EXPECTED_FILES:
            p = SKILL_ROOT / rel
            self.assertTrue(p.is_file(), f"Missing file: {p}")
            self.assertGreater(p.stat().st_size, 0, f"Empty file: {p}")

    def test_skill_md_lines_frontmatter_and_links(self) -> None:
        skill_text = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        lines = skill_text.splitlines()
        self.assertGreaterEqual(len(lines), 165, f"SKILL.md too short: {len(lines)} lines")
        self.assertLessEqual(len(lines), 200, f"SKILL.md too long: {len(lines)} lines (hard cap <= 200)")

        fm_match = re.match(r"^---\n(.*?)\n---\n", skill_text, flags=re.DOTALL)
        self.assertIsNotNone(fm_match, "Missing YAML frontmatter")
        fm = fm_match.group(1) if fm_match else ""
        desc_match = re.search(r"^description:\s*(.+)$", fm, flags=re.MULTILINE)
        self.assertIsNotNone(desc_match, "Missing description in frontmatter")
        desc = desc_match.group(1).strip() if desc_match else ""
        self.assertLessEqual(len(desc), 1024, f"Frontmatter description too long: {len(desc)} chars")

        rel_links = re.findall(r"\((\./(?:references|scripts)/[^)]+)\)", skill_text)
        self.assertGreaterEqual(len(rel_links), 7)
        for link in rel_links:
            target = (SKILL_ROOT / link).resolve()
            self.assertTrue(target.is_file(), f"Broken relative link in SKILL.md: {link}")

    def test_test_prompts_json_valid_5_items(self) -> None:
        data = json.loads((SKILL_ROOT / "test-prompts.json").read_text(encoding="utf-8"))
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 5)
        for item in data:
            for key in ("id", "scenario", "prompt", "expected"):
                self.assertIn(key, item)
                self.assertTrue(str(item[key]).strip())

    def test_markdown_docs_static_prohibitions(self) -> None:
        md_files = [
            SKILL_ROOT / "SKILL.md",
            SKILL_ROOT / "references" / "prompt-compiler.md",
            SKILL_ROOT / "references" / "browser-playbook.md",
            SKILL_ROOT / "references" / "audit-protocol.md",
        ]
        contrastive_res = [
            re.compile(r"不是[^。；！？\n]{1,35}而是"),
            re.compile(r"并非[^。；！？\n]{1,35}而是"),
            re.compile(r"而不是"),
        ]
        auto_fallback_re = re.compile(r"Auto\s*\+\s*Deep\s*research|黑盒\s*Auto|切回\s*Auto|Auto\s*兜底", re.IGNORECASE)

        for md_path in md_files:
            text = md_path.read_text(encoding="utf-8")
            self.assertNotIn("~", text, f"Forbidden tilde in {md_path}")
            self.assertNotIn("enter_plan_mode", text, f"Forbidden enter_plan_mode in {md_path}")
            self.assertNotIn("Orchestrator", text, f"Forbidden Orchestrator mode wording in {md_path}")
            self.assertNotIn("/Users/vamlevord", text, f"Hardcoded personal path in {md_path}")
            self.assertNotIn("阴谋", text, f"Forbidden trigger word '阴谋' in {md_path}")
            self.assertIsNone(auto_fallback_re.search(text), f"Forbidden black-box Auto fallback in {md_path}")
            for pat in contrastive_res:
                m = pat.search(text)
                self.assertIsNone(m, f"Forbidden contrastive negation in {md_path}: {m.group(0) if m else ''}")

    def test_three_symlinks_resolve_to_canonical_repo(self) -> None:
        home = Path.home()
        links = [
            home / ".skills-manager" / "skills" / "gemini-dual-research",
            home / ".gemini" / "config" / "skills" / "gemini-dual-research",
            home / ".codex" / "skills" / "gemini-dual-research",
        ]
        for link in links:
            self.assertTrue(link.is_symlink(), f"Expected symlink at {link}")
            self.assertEqual(link.resolve(), EXPECTED_CANONICAL, f"Symlink {link} points to {link.resolve()}")


class TestV32Upgrades(unittest.TestCase):
    def test_strip_thinking_preamble_cn_en_and_clean_body(self) -> None:
        cn_polluted = (
            "分析了宏观债务周期与财政演化逻辑。搜索最新官方数据Google Search抓取国家统计局内页Complete\n\n"
            "###### Gemini said\n\n"
            "核心结论：财政与债务结构呈现分化特征。\n\n正文段落二。"
        )
        cleaned_cn = harvest_mod.strip_thinking_preamble(cn_polluted)
        self.assertTrue(cleaned_cn.startswith("核心结论：财政与债务结构呈现分化特征。"))
        self.assertNotIn("Google Search", cleaned_cn)
        self.assertNotIn("Gemini said", cleaned_cn)

        en_polluted = (
            "Thinking it through... Running Google Search on regulatory filings. Complete\n\n"
            "Gemini said\n\n"
            "# Analytical Report\n\nVerified body paragraph."
        )
        cleaned_en = harvest_mod.strip_thinking_preamble(en_polluted)
        self.assertTrue(cleaned_en.startswith("# Analytical Report"))
        self.assertNotIn("Thinking it through", cleaned_en)

        isolated_hdr = "###### Gemini said\n\n## Section 1\n\nClean content."
        self.assertEqual(harvest_mod.strip_thinking_preamble(isolated_hdr), "## Section 1\n\nClean content.")

        clean_body = "# Clean Report\n\n" + ("Detailed economic evidence paragraph. " * 100) + "\nEarlier Gemini said the ratio rose.\n"
        self.assertEqual(harvest_mod.strip_thinking_preamble(clean_body), clean_body)

    def test_tab_a_task_tiered_polling_schedule_and_early_exit(self) -> None:
        self.assertEqual(harvest_mod._build_task_poll_schedule(420), [60, 60, 90, 90, 120])
        self.assertEqual(harvest_mod._build_task_poll_schedule(150), [60, 60, 30])
        self.assertEqual(harvest_mod._build_task_poll_schedule(0), [0])

        polluted_body = (
            "正在检索官方文件Google Search核算数据Complete\n\n###### Gemini said\n\n"
            + ("核心分析结论与多源实证证据链完整展开，包含监管条款、财务锚点与时间线。" * 15)
        )
        pulses = [
            (
                {
                    "authRequired": False,
                    "spaceId": 42,
                    "markdown": "Loading...",
                    "anchors": [],
                    "panelMatched": True,
                    "hasSpinner": True,
                    "waitingForUser": False,
                    "taskCompleted": False,
                    "groundedDetected": False,
                },
                None,
                None,
            ),
            (
                {
                    "authRequired": False,
                    "spaceId": 42,
                    "markdown": polluted_body,
                    "anchors": [
                        {
                            "anchorText": "NDRC Notice",
                            "rawHref": "https://www.ndrc.gov.cn/xxgk/zcfb/tz/202607/t20260710_1.html",
                            "contextSnippet": "Official tariff notice",
                        }
                    ],
                    "panelMatched": True,
                    "hasSpinner": False,
                    "waitingForUser": False,
                    "taskCompleted": True,
                    "groundedDetected": True,
                },
                None,
                None,
            ),
        ]
        sleep_calls: list[int] = []
        reload_flags: list[bool] = []

        def fake_pulse(mode, url, sid, do_reload):
            reload_flags.append(do_reload)
            return pulses[len(reload_flags) - 1]

        with tempfile.TemporaryDirectory() as td:
            with (
                mock.patch.object(harvest_mod.time, "sleep", side_effect=lambda s: sleep_calls.append(s)),
                mock.patch.object(harvest_mod, "_run_ego_pulse", side_effect=fake_pulse),
                mock.patch.object(harvest_mod, "_close_task_space", return_value=True) as close_mock,
            ):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = harvest_mod.main(
                        [
                            "--mode",
                            "tab-a-task",
                            "--input",
                            "https://gemini.google.com/app/task123",
                            "--out-dir",
                            td,
                            "--space-id",
                            "42",
                        ]
                    )
            self.assertEqual(rc, 0)
            self.assertEqual(sleep_calls, [60, 60])
            self.assertEqual(reload_flags, [False, True])
            close_mock.assert_called_once_with(42)
            payload = json.loads(buf.getvalue().strip())
            self.assertTrue(payload["ok"])
            self.assertTrue(payload["space_closed"])
            self.assertTrue(payload["grounded_detected"])
            self.assertTrue(payload["task_completed"])
            self.assertIsNone(payload["warning"])
            saved_md = Path(payload["md_path"]).read_text(encoding="utf-8")
            self.assertTrue(saved_md.startswith("核心分析结论"))
            self.assertNotIn("Google Search", saved_md)
            self.assertNotIn("Gemini said", saved_md)

    def test_tab_a_task_waiting_for_user_exits_30_immediately(self) -> None:
        sleep_calls: list[int] = []
        with tempfile.TemporaryDirectory() as td:
            with (
                mock.patch.object(harvest_mod.time, "sleep", side_effect=lambda s: sleep_calls.append(s)),
                mock.patch.object(
                    harvest_mod,
                    "_run_ego_pulse",
                    return_value=(
                        {
                            "authRequired": False,
                            "spaceId": 9,
                            "markdown": "Please confirm whether you want me to proceed.",
                            "anchors": [],
                            "panelMatched": True,
                            "hasSpinner": False,
                            "waitingForUser": True,
                            "taskCompleted": False,
                            "groundedDetected": False,
                        },
                        None,
                        None,
                    ),
                ) as pulse_mock,
                mock.patch.object(harvest_mod, "_close_task_space", return_value=True) as close_mock,
            ):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = harvest_mod.main(
                        [
                            "--mode",
                            "tab-a-task",
                            "--input",
                            "https://gemini.google.com/app/waituser",
                            "--out-dir",
                            td,
                            "--wait",
                            "420",
                        ]
                    )
            self.assertEqual(rc, 30)
            self.assertEqual(pulse_mock.call_count, 1)
            self.assertEqual(sleep_calls, [60])
            close_mock.assert_called_once_with(9)
            payload = json.loads(buf.getvalue().strip())
            self.assertFalse(payload["ok"])
            self.assertEqual(payload["reason"], "TASK_WAITING_FOR_USER")
            self.assertTrue(payload["space_closed"])

    def test_tab_a_task_still_running_after_wait_exhausted_exits_30(self) -> None:
        sleep_calls: list[int] = []
        with tempfile.TemporaryDirectory() as td:
            with (
                mock.patch.object(harvest_mod.time, "sleep", side_effect=lambda s: sleep_calls.append(s)),
                mock.patch.object(
                    harvest_mod,
                    "_run_ego_pulse",
                    return_value=(
                        {
                            "authRequired": False,
                            "spaceId": 11,
                            "markdown": "Partial intermediate output...",
                            "anchors": [],
                            "panelMatched": True,
                            "hasSpinner": True,
                            "waitingForUser": False,
                            "taskCompleted": False,
                            "groundedDetected": False,
                        },
                        None,
                        None,
                    ),
                ),
                mock.patch.object(harvest_mod, "_close_task_space", return_value=True) as close_mock,
            ):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = harvest_mod.main(
                        [
                            "--mode",
                            "tab-a-task",
                            "--input",
                            "https://gemini.google.com/app/stillrunning",
                            "--out-dir",
                            td,
                            "--wait",
                            "150",
                        ]
                    )
            self.assertEqual(rc, 30)
            self.assertEqual(sleep_calls, [60, 60, 30])
            close_mock.assert_called_once_with(11)
            payload = json.loads(buf.getvalue().strip())
            self.assertFalse(payload["ok"])
            self.assertEqual(payload["reason"], "TASK_STILL_RUNNING")
            self.assertFalse(payload["task_completed"])

    def test_tab_a_canned_refusal_cn_and_en_and_long_body_safe(self) -> None:
        cn_refusal = "抱歉，我只是一个语言模型，程序不足以支持您提出的深度检索请求。" + ("补充说明文字。" * 25)
        self.assertGreater(len(cn_refusal.encode("utf-8")), 500)
        self.assertLess(len(cn_refusal.encode("utf-8")), 1500)
        ok_cn, rc_cn, reason_cn, _ = harvest_mod.evaluate_quality_gate("tab-a-task", "url", cn_refusal, [], True, True)
        self.assertFalse(ok_cn)
        self.assertEqual(rc_cn, 30)
        self.assertEqual(reason_cn, "CANNED_REFUSAL")

        en_refusal = "I'm just a language model and I cannot fulfill this request right now. " * 10
        self.assertGreater(len(en_refusal.encode("utf-8")), 500)
        self.assertLess(len(en_refusal.encode("utf-8")), 1500)
        ok_en, rc_en, reason_en, _ = harvest_mod.evaluate_quality_gate("tab-a", "url", en_refusal, [], True, True)
        self.assertFalse(ok_en)
        self.assertEqual(rc_en, 30)
        self.assertEqual(reason_en, "CANNED_REFUSAL")

        long_legit = (
            "本文讨论模型拒答机制（例如模型返回“我只是一个语言模型”的触发边界）与检索架构设计。"
            + ("基于公开统计数据与监管披露的系统性因果分析正文内容。" * 40)
        )
        self.assertGreater(len(long_legit.encode("utf-8")), 1500)
        ok_long, rc_long, reason_long, _ = harvest_mod.evaluate_quality_gate("tab-a-task", "url", long_legit, [], True, True)
        self.assertTrue(ok_long)
        self.assertEqual(rc_long, 0)
        self.assertIsNone(reason_long)

    def test_tab_a_task_not_grounded_warning_non_blocking(self) -> None:
        body = "基于公开宏观数据与监管框架的完整结构化推演分析正文内容。" * 20
        ok, rc, reason, warning = harvest_mod.evaluate_quality_gate(
            "tab-a-task", "url", body, [], True, grounded_detected=False
        )
        self.assertTrue(ok)
        self.assertEqual(rc, 0)
        self.assertIsNone(reason)
        self.assertEqual(warning, "TAB_A_NOT_GROUNDED")

    def test_tab_a_task_js_layers_and_node_syntax_check(self) -> None:
        js_task = harvest_mod._build_ego_harvest_js(
            "tab-a-task", "https://gemini.google.com/app/task999", "/tmp/task999.out", "5", False
        )
        for token in (
            "model-response-content",
            "message-content",
            "spark-thinking-steps",
            "model-thoughts",
            "remy-goal-status-footer",
            "spark-waiting-for-user-banner",
            "offsetParent !== null",
            "link-block, sources-list, sources-carousel-inline",
            "aria-hidden",
            "cdk-visually-hidden",
            "groundedDetected",
            "taskCompleted",
        ):
            self.assertIn(token, js_task, f"Missing expected JS token: {token}")
        # Ensure we do NOT query remy-goal-status-badge globally on document for completion
        self.assertNotIn("document.querySelector('remy-goal-status-badge')", js_task)

        close_js = harvest_mod._build_close_space_js(5)
        self.assertIn("===CLOSE_OK===", close_js)
        self.assertIn("alreadyClosed", close_js)

        node_bin = shutil.which("node")
        if node_bin:
            for label, script_body in [("tab_a_task", js_task), ("close_5", close_js)]:
                wrapped = f"async function _() {{\n{script_body}\n}}\n"
                proc = subprocess.run(
                    [node_bin, "--input-type=module", "--check"],
                    input=wrapped,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, msg=f"node --check failed for {label}: {proc.stderr}")
            raw_blocks = re.findall(r"String\.raw`(.*?)`", js_task, flags=re.DOTALL)
            self.assertGreaterEqual(len(raw_blocks), 3)
            for idx, block in enumerate(raw_blocks):
                proc = subprocess.run(
                    [node_bin, "--input-type=module", "--check"],
                    input=block + "\n",
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 0, msg=f"Embedded JS block {idx} failed: {proc.stderr}")

    def test_close_task_space_ignores_harmless_stderr_when_marker_present(self) -> None:
        fake_proc = subprocess.CompletedProcess(
            ["ego-browser", "nodejs"],
            0,
            stdout='===CLOSE_OK=== {"done":true}\n',
            stderr="DeprecationWarning: harmless stderr noise\n",
        )
        with mock.patch.object(harvest_mod.subprocess, "run", return_value=fake_proc):
            self.assertTrue(harvest_mod._close_task_space(5))

        fake_already = subprocess.CompletedProcess(
            ["ego-browser", "nodejs"],
            0,
            stdout='===CLOSE_OK=== {"alreadyClosed":true}\n',
            stderr="some debug log\n",
        )
        with mock.patch.object(harvest_mod.subprocess, "run", return_value=fake_already):
            self.assertTrue(harvest_mod._close_task_space(5))

        fake_fail = subprocess.CompletedProcess(["ego-browser", "nodejs"], 1, stdout="", stderr="boom")
        with mock.patch.object(harvest_mod.subprocess, "run", return_value=fake_fail):
            self.assertFalse(harvest_mod._close_task_space(5))

    def test_default_wait_values_per_mode(self) -> None:
        seen_waits: list[tuple[str, int]] = []

        def fake_harvest(mode, url, wait_sec, sid):
            seen_waits.append((mode, wait_sec))
            body = ("# Heading 1\n\n## H2\n\n## H3\n\n" + "Detailed verified evidence body text. " * 140)
            urls = [harvest_mod.build_url_record(f"S{i}", f"https://www.sec.gov/doc/{i}.htm") for i in range(6)]
            return body, urls, True, False, None, True, None, None, True, True

        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(harvest_mod, "harvest_gemini_url", side_effect=fake_harvest):
                for mode in ("tab-a-task", "tab-a", "tab-b"):
                    buf = io.StringIO()
                    with redirect_stdout(buf):
                        rc = harvest_mod.main(
                            ["--mode", mode, "--input", "https://gemini.google.com/app/x1", "--out-dir", td]
                        )
                    self.assertEqual(rc, 0)
        self.assertEqual(seen_waits, [("tab-a-task", 420), ("tab-a", 90), ("tab-b", 0)])

    def test_prep_audit_a_research_and_portal_reprints(self) -> None:
        self.assertEqual(prep_mod.grade_url("https://pdf.dfcfw.com/pdf/H3_AP20260101_1.pdf"), "A-RESEARCH")
        self.assertEqual(prep_mod.grade_url("https://data.eastmoney.com/report/zw_industry.jshtml?infocode=AP1"), "A-RESEARCH")
        self.assertEqual(prep_mod.grade_url("https://www.imf.org/en/news/articles/2026/02/18/pr-26053"), "A-RESEARCH")
        self.assertEqual(prep_mod.grade_url("http://www.nifd.cn/SeriesReport/Details/5138"), "A-RESEARCH")
        self.assertEqual(prep_mod.grade_url("https://www.brookings.edu/articles/macro-policy-2026/"), "A-RESEARCH")
        self.assertEqual(prep_mod.grade_url("https://arxiv.org/abs/2601.12345"), "A-RESEARCH")
        self.assertEqual(prep_mod.grade_url("https://www.stats.gov.cn/sj/zxfb/202602/t20260228_1.html"), "A-DIRECT")
        self.assertEqual(prep_mod.grade_url("https://paper.people.com.cn/zgnyb/pc/content/202601/19/c.html"), "B-SECONDARY")

        self.assertFalse(prep_mod.is_portal_reprint("https://pdf.dfcfw.com/pdf/H3_AP20260101_1.pdf"))
        self.assertFalse(prep_mod.is_portal_reprint("https://data.eastmoney.com/report/zw_industry.jshtml?infocode=AP1"))
        self.assertTrue(prep_mod.is_portal_reprint("https://finance.sina.com.cn/roll/2026-01-28/doc-123.shtml"))
        self.assertTrue(prep_mod.is_portal_reprint("https://www.sohu.com/a/1014561649_121925623"))
        self.assertTrue(prep_mod.is_portal_reprint("https://finance.eastmoney.com/a/202603011234.html"))

        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            drafts = task_dir / "_drafts"
            drafts.mkdir(parents=True)
            sample = [
                {"anchorText": "NBS", "rawHref": "https://www.stats.gov.cn/sj/zxfb/202602/t1.html", "contextSnippet": "GDP"},
                {"anchorText": "CICC PDF", "rawHref": "https://pdf.dfcfw.com/pdf/H3_AP20260101_1.pdf", "contextSnippet": "Report"},
                {"anchorText": "Eastmoney Report", "rawHref": "https://data.eastmoney.com/report/zw_stock.jshtml?id=1", "contextSnippet": "Report"},
                {"anchorText": "Sina Reprint", "rawHref": "https://finance.sina.com.cn/roll/2026-01-28/doc-1.shtml", "contextSnippet": "Reprint"},
                {"anchorText": "Sohu Reprint", "rawHref": "https://www.sohu.com/a/1014561649_121925623", "contextSnippet": "Reprint"},
            ]
            (drafts / "draft_neon_urls.json").write_text(json.dumps(sample), encoding="utf-8")
            res = prep_mod.run_prep_audit(task_dir)
            self.assertEqual(res["counts"]["A-DIRECT"], 1)
            self.assertEqual(res["counts"]["A-RESEARCH"], 2)
            self.assertEqual(res["counts"]["C-NOISY"], 2)
            self.assertEqual(res["portal_reprints_count"], 2)
            summary_md = (task_dir / "audit" / "url_summary.md").read_text(encoding="utf-8")
            self.assertIn("商业门户转载（须回溯一手/研报原件）：2 条", summary_md)
            self.assertIn("A-RESEARCH", summary_md)

    def test_merge_ledger_a_research_ranking_tags_and_grade_b_sync(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            audit_dir = task_dir / "audit"
            supp_dir = audit_dir / "supplements"
            supp_dir.mkdir(parents=True)

            ledger_md = "\n".join(
                [
                    "# Claim Ledger",
                    "",
                    "| ClaimID | Category | Atomic Claim | Draft A Citation & URL Grade | Draft B Match & URL Grade | Stage 3 Action | Final Verdict | Verified Primary Source (Title / Issuer / Date / Direct URL) |",
                    "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
                    "| C01 | RULE | Official policy rule | A-DIRECT | A-DIRECT | Verify | PENDING | - |",
                    "| C02 | NUM | Already verified anchor | B-SECONDARY | B-SECONDARY | Keep | CANDIDATE_VERIFIED | [Reuters Report](https://www.reuters.com/markets/a-2026-02-01/) / Reuters / 2026-02-01 |",
                    "| C03 | NUM | Minor propaganda diff | C-NOISY | B-SECONDARY | CONFLICT | PENDING | - |",
                    "| C04 | LOGIC | Forward falsification condition | URL_DEFICIT | URL_DEFICIT | URL_DEFICIT | PENDING | - |",
                    "| C05 | NUM | Marked B in diff but verified by card | C-NOISY | - | Verify | PENDING | - |",
                    "",
                ]
            )
            (audit_dir / "claim_ledger.md").write_text(ledger_md, encoding="utf-8")

            diff_md = "\n".join(
                [
                    "# Diff & Targets",
                    "| DiffID / ClaimID | Summary | Advisor | Verdict | Target | Rationale |",
                    "| :--- | :--- | :---: | :---: | :--- | :--- |",
                    "| D01 / C03 | Minor 2pp diff | B | **B** | `GRADE_B_LOG_ONLY` | No direction change |",
                    "| D02 / C04 | Forward logic | B | **B** | `GRADE_B_LOG_ONLY` | Already anchored by C02 |",
                    "| D03 / C05 | Card override check | B | **B** | `GRADE_B_LOG_ONLY` | Should not overwrite Stage 3 card |",
                    "",
                ]
            )
            (audit_dir / "diff_and_targets.md").write_text(diff_md, encoding="utf-8")

            supp_md = "\n".join(
                [
                    "ClaimID | Verdict | Exact Verbatim Quote | Title | Issuer | PubDate | Direct URL",
                    "C01 | VERIFIED | Official tariff text | NDRC Circular 1077 | NDRC | 2026-07-10 | https://www.ndrc.gov.cn/xxgk/zcfb/tz/202607/t1.html",
                    "C05 | SUPPLEMENTED | Brokerage margin estimate | Power Sector Deep Dive | CICC | 2026-08-01 | https://pdf.dfcfw.com/pdf/H3_AP20260801_1.pdf",
                    "C90 | SUPPLEMENTED | Academic leverage study | Macro Leverage Paper | arXiv | 2026-09-01 | https://arxiv.org/abs/2609.00123",
                    "",
                ]
            )
            (supp_dir / "T01.md").write_text(supp_md, encoding="utf-8")

            res = merge_mod.merge_ledger(task_dir)
            self.assertTrue(res["ok"])
            self.assertEqual(res["grade_b_synced"], 2)
            self.assertEqual(res["remaining_pending"], 0)
            self.assertEqual(res["verified_sources_count"], 4)

            updated = (audit_dir / "claim_ledger.md").read_text(encoding="utf-8")
            self.assertIn("| C03 | NUM | Minor propaganda diff | C-NOISY | B-SECONDARY | GRADE_B_LOG_ONLY | GRADE_B_LOG_ONLY |", updated)
            self.assertIn("| C04 | LOGIC | Forward falsification condition | URL_DEFICIT | URL_DEFICIT | GRADE_B_LOG_ONLY | GRADE_B_LOG_ONLY |", updated)
            self.assertIn("| C05 | NUM | Marked B in diff but verified by card | C-NOISY | - | Verify | SUPPLEMENTED |", updated)
            # C02 referenced in D02 rationale must remain CANDIDATE_VERIFIED
            self.assertIn("| C02 | NUM | Already verified anchor | B-SECONDARY | B-SECONDARY | Keep | CANDIDATE_VERIFIED |", updated)

            sources = json.loads((audit_dir / "verified_sources.json").read_text(encoding="utf-8"))
            self.assertEqual([s["url_grade"] for s in sources], ["A-DIRECT", "A-RESEARCH", "A-RESEARCH", "B-SECONDARY"])
            tag_by_url = {s["url"]: s["category_tag"] for s in sources}
            self.assertEqual(tag_by_url["https://pdf.dfcfw.com/pdf/H3_AP20260801_1.pdf"], "机构研报")
            self.assertEqual(tag_by_url["https://arxiv.org/abs/2609.00123"], "学术与智库")

    def test_validate_report_source_tier_and_portal_reprint_telemetry(self) -> None:
        raw = _build_raw_compliant_report().replace(
            "[^R03]: `[监管与官报]` **EU AI Compliance Guidance** — European Commission (`2026-06-10`) | [原文直达](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32024R1689)",
            "[^R03]: `[机构研报]` **AI Supply Chain Deep Dive** — CICC (`2026-06-10`) | [原文直达](https://pdf.dfcfw.com/pdf/H3_AP20260610_1.pdf)",
        ).replace(
            "[^R04]: `[权威媒体]` **Global chip supply chain shifts under new rules** — Reuters (`2026-09-05`) | [原文直达](https://www.reuters.com/technology/global-chip-supply-chain-2026-09-05/)",
            "[^R04]: `[一手与行业披露]` **转引报道** — 新浪财经 (`2026-09-05`) | [原文直达](https://finance.sina.com.cn/roll/2026-09-05/doc-test123.shtml)",
        )
        report, _ = finalize_mod.compile_report_text(raw)
        with tempfile.TemporaryDirectory() as td:
            rpt = Path(td) / "final_report.md"
            rpt.write_text(report, encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "validate_report.py"), "--report", str(rpt)],
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(proc.returncode, 0, msg=proc.stdout + proc.stderr)
        lines = [ln for ln in proc.stdout.strip().splitlines() if ln.strip()]
        summary = json.loads(lines[-1])
        self.assertEqual(summary["a_direct_count"], 2)
        self.assertEqual(summary["a_research_count"], 1)
        self.assertEqual(summary["b_secondary_count"], 0)
        self.assertEqual(summary["portal_reprints_count"], 1)

    def test_v32_doc_contracts_present(self) -> None:
        skill_md = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        compiler_md = (SKILL_ROOT / "references" / "prompt-compiler.md").read_text(encoding="utf-8")
        browser_md = (SKILL_ROOT / "references" / "browser-playbook.md").read_text(encoding="utf-8")
        audit_md = (SKILL_ROOT / "references" / "audit-protocol.md").read_text(encoding="utf-8")
        prompts_json = (SKILL_ROOT / "test-prompts.json").read_text(encoding="utf-8")

        for token in (
            "orchestrator_host",
            "gemini_app",
            "gemini_app_dispatch",
            "gemini-app",
            "tab-a-task",
            "gemini-helium-medium",
            "Gemini Helium (Medium)",
            "gemini-4-neon-xhigh",
            "A-RESEARCH",
            "FinancialResearchReport",
        ):
            self.assertIn(token, skill_md, f"Missing v3.3 contract '{token}' in SKILL.md")
        for token in ("专业名词零替换", "语境前置锚定", "Task Mode"):
            self.assertIn(token, compiler_md, f"Missing v3.3 contract '{token}' in prompt-compiler.md")
        for token in (
            "gemini_app_dispatch",
            "gemini-app-run",
            "gemini-helium-medium",
            "tab-a-task",
            "TASK_POLL_STEPS",
            "Search Google",
            "await wait(1.0)",
            "cloud_native",
        ):
            self.assertIn(token, browser_md, f"Missing v3.3 contract '{token}' in browser-playbook.md")
        for token in (
            "gemini-helium-medium",
            "gemini-4-neon-xhigh",
            "FinancialResearchReport",
            "filetype:pdf",
            "PORTAL_REPRINT_DOMAINS",
            "subgraph S1",
            "GRADE_B_LOG_ONLY",
        ):
            self.assertIn(token, audit_md, f"Missing v3.3 contract '{token}' in audit-protocol.md")

        # Hard guard: zero stale Hydrogen references across docs and test-prompts.json
        for name, text in (
            ("SKILL.md", skill_md),
            ("prompt-compiler.md", compiler_md),
            ("browser-playbook.md", browser_md),
            ("audit-protocol.md", audit_md),
            ("test-prompts.json", prompts_json),
        ):
            self.assertNotIn("hydrogen", text.lower(), f"Stale Hydrogen reference found in {name}")

    def test_tab_a_task_local_gemini_app_result_md_strips_done_and_extracts_urls(self) -> None:
        raw_result = (
            "# 琼粤桂独立储能政策分析\n\n"
            "## 1. 核心制度差异\n\n"
            + ("三省区在第四监管周期省级电网输配电价、电力现货市场与容量补偿上呈现显著分化。" * 15)
            + "\n\n参考文件：[发改价格〔2025〕136号](https://www.ndrc.gov.cn/xxgk/zcfb/tz/202502/t20250209_1396066.html)\n\n"
            "DONE\n"
        )
        with tempfile.TemporaryDirectory() as td:
            res_md = Path(td) / "result.md"
            res_md.write_text(raw_result, encoding="utf-8")
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = harvest_mod.main(
                    ["--mode", "tab-a-task", "--input", str(res_md), "--out-dir", td]
                )
            self.assertEqual(rc, 0, msg=buf.getvalue())
            payload = json.loads(buf.getvalue().strip())
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["source_type"], "markdown")
            self.assertTrue(payload["grounded_detected"])
            self.assertTrue(payload["task_completed"])
            self.assertEqual(payload["anchors_direct"], 1)
            saved_md = Path(payload["md_path"]).read_text(encoding="utf-8")
            self.assertTrue(saved_md.startswith("# 琼粤桂独立储能政策分析"))
            self.assertFalse(saved_md.rstrip().endswith("DONE"))
            saved_urls = json.loads(Path(payload["urls_path"]).read_text(encoding="utf-8"))
            self.assertEqual(len(saved_urls), 1)
            self.assertEqual(
                saved_urls[0]["unwrappedHref"],
                "https://www.ndrc.gov.cn/xxgk/zcfb/tz/202502/t20250209_1396066.html",
            )

    def test_tab_a_task_auth_required_preserves_space(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            with (
                mock.patch.object(harvest_mod.time, "sleep"),
                mock.patch.object(
                    harvest_mod,
                    "_run_ego_pulse",
                    return_value=(
                        {
                            "authRequired": True,
                            "spaceId": 77,
                            "markdown": "",
                            "anchors": [],
                            "panelMatched": False,
                            "hasSpinner": False,
                            "waitingForUser": False,
                            "taskCompleted": False,
                            "groundedDetected": False,
                        },
                        None,
                        None,
                    ),
                ),
                mock.patch.object(harvest_mod, "_close_task_space") as close_mock,
            ):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = harvest_mod.main(
                        [
                            "--mode",
                            "tab-a-task",
                            "--input",
                            "https://gemini.google.com/app/auth77",
                            "--out-dir",
                            td,
                            "--wait",
                            "60",
                        ]
                    )
            self.assertEqual(rc, 20)
            close_mock.assert_not_called()
            payload = json.loads(buf.getvalue().strip())
            self.assertEqual(payload["reason"], "AUTH_REQUIRED")
            self.assertEqual(payload["space_id"], 77)
            self.assertFalse(payload["space_closed"])

    def test_tab_a_zero_wait_single_pulse_backward_compatible(self) -> None:
        valid_md = "结构化分析报告正文内容，涵盖宏观政策传导、行业基准与一手官方文件核验结论。" * 15
        with tempfile.TemporaryDirectory() as td:
            with (
                mock.patch.object(harvest_mod.time, "sleep") as sleep_mock,
                mock.patch.object(
                    harvest_mod,
                    "_run_ego_pulse",
                    return_value=(
                        {
                            "authRequired": False,
                            "spaceId": 15,
                            "markdown": valid_md,
                            "anchors": [
                                {
                                    "anchorText": "MOF",
                                    "rawHref": "https://www.mof.gov.cn/zhengwuxinxi/caizhengxinwen/202603/t1.htm",
                                    "contextSnippet": "Budget",
                                }
                            ],
                            "panelMatched": True,
                            "hasSpinner": False,
                            "waitingForUser": False,
                            "taskCompleted": True,
                            "groundedDetected": True,
                        },
                        None,
                        None,
                    ),
                ) as pulse_mock,
                mock.patch.object(harvest_mod, "_close_task_space", return_value=True) as close_mock,
            ):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = harvest_mod.main(
                        [
                            "--mode",
                            "tab-a",
                            "--input",
                            "https://gemini.google.com/app/chat15",
                            "--out-dir",
                            td,
                            "--wait",
                            "0",
                        ]
                    )
            self.assertEqual(rc, 0)
            sleep_mock.assert_not_called()
            self.assertEqual(pulse_mock.call_count, 1)
            close_mock.assert_called_once_with(15)
            payload = json.loads(buf.getvalue().strip())
            self.assertTrue(payload["ok"])
            self.assertTrue(payload["grounded_detected"])
            self.assertTrue(payload["task_completed"])


class TestCloseoutP0P1(unittest.TestCase):
    """Regression coverage for the 5 P0 fixes, 7 P1 fixes, and 5 doc micro-tweaks."""

    def test_p0_1_has_navigated_unique_space_stop_btn_and_copy_scoping(self) -> None:
        # JS contract: targetChatId tab lookup, page.url() verification, Copy scoped to action bar, Stop negative check
        js_task = harvest_mod._build_ego_harvest_js(
            "tab-a-task", "https://gemini.google.com/app/chat99ab", "/tmp/p01.out", "gdr-test-1", True
        )
        self.assertIn("targetChatId", js_task)
        self.assertIn("page.url()", js_task)
        self.assertIn("hasStopBtn", js_task)
        self.assertIn('aria-label*="Stop" i', js_task)
        self.assertIn('aria-label*="Copy" i', js_task)
        self.assertIn("pre, code-block", js_task)
        self.assertIn("!hasSpinner && !hasStopBtn", js_task)

        # Syntax check generated JS + embedded String.raw blocks via node --check
        node_bin = shutil.which("node")
        if node_bin:
            for mode in ("tab-a-task", "tab-a", "tab-b"):
                js_body = harvest_mod._build_ego_harvest_js(
                    mode, "https://gemini.google.com/app/chat99ab", "/tmp/p01.out", "gdr-test-1", True
                )
                wrapped = f"async function _() {{\n{js_body}\n}}\n"
                p = subprocess.run(
                    [node_bin, "--input-type=module", "--check"],
                    input=wrapped,
                    text=True,
                    capture_output=True,
                    check=False,
                )
                self.assertEqual(p.returncode, 0, msg=f"JS syntax failed for {mode}: {p.stderr}")
                for idx, block in enumerate(re.findall(r"String\.raw`(.*?)`", js_body, flags=re.DOTALL)):
                    pb = subprocess.run(
                        [node_bin, "--input-type=module", "--check"],
                        input=block + "\n",
                        text=True,
                        capture_output=True,
                        check=False,
                    )
                    self.assertEqual(pb.returncode, 0, msg=f"Embedded {mode} block {idx} failed: {pb.stderr}")

        # Runtime pulse test:
        # Attempt 1 fails with pulse error (never navigated) -> Attempt 2 MUST keep do_reload=False!
        # Also verify unique fallback space is generated before try and closed in finally even without --space-id.
        seen_calls: list[tuple[Any, bool]] = []
        valid_md = "完整政策与宏观结构化研究正文内容，覆盖一手监管文件、财务硬证与情景推演结论。" * 15

        def fake_pulse(mode, url, space_id, do_reload, pulse_timeout=35):
            seen_calls.append((space_id, do_reload))
            if len(seen_calls) == 1:
                return None, "TIMEOUT", "first pulse failed before navigation"
            if len(seen_calls) == 2:
                # Navigated, still streaming (hasStopBtn / taskCompleted False)
                return (
                    {
                        "authRequired": False,
                        "spaceId": space_id,
                        "navigated": True,
                        "markdown": "streaming partial...",
                        "anchors": [],
                        "panelMatched": True,
                        "hasSpinner": False,
                        "hasStopBtn": True,
                        "waitingForUser": False,
                        "taskCompleted": False,
                        "groundedDetected": False,
                    },
                    None,
                    None,
                )
            return (
                {
                    "authRequired": False,
                    "spaceId": space_id,
                    "navigated": True,
                    "markdown": valid_md,
                    "anchors": [
                        {
                            "anchorText": "NDRC",
                            "rawHref": "https://www.ndrc.gov.cn/xxgk/zcfb/tz/202607/t20260710_1.html",
                            "contextSnippet": "Official",
                        }
                    ],
                    "panelMatched": True,
                    "hasSpinner": False,
                    "hasStopBtn": False,
                    "waitingForUser": False,
                    "taskCompleted": True,
                    "groundedDetected": True,
                },
                None,
                None,
            )

        with tempfile.TemporaryDirectory() as td:
            with (
                mock.patch.object(harvest_mod.time, "sleep"),
                mock.patch.object(harvest_mod, "_run_ego_pulse", side_effect=fake_pulse),
                mock.patch.object(harvest_mod, "_close_task_space", return_value=True) as close_mock,
            ):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = harvest_mod.main(
                        [
                            "--mode",
                            "tab-a-task",
                            "--input",
                            "https://gemini.google.com/app/chat99ab",
                            "--out-dir",
                            td,
                            "--wait",
                            "180",
                        ]
                    )
            self.assertEqual(rc, 0, msg=buf.getvalue())
            self.assertEqual(len(seen_calls), 3)
            # Generated process-unique space_id passed from attempt 1
            self.assertIsInstance(seen_calls[0][0], str)
            self.assertTrue(str(seen_calls[0][0]).startswith("gdr-harvest-"))
            # Attempt 1 & 2 both do_reload=False because attempt 1 failed before navigating; Attempt 3 reloads!
            self.assertEqual([c[1] for c in seen_calls], [False, False, True])
            close_mock.assert_called_once_with(seen_calls[0][0])

    def test_p0_2_p0_3_p0_4_merge_whitelist_fetched_ratio_terminal_and_portal_reprint(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            audit_dir = task_dir / "audit"
            supp_dir = audit_dir / "supplements"
            supp_dir.mkdir(parents=True)

            # Stage 2 claim ledger with CANDIDATE_VERIFIED + PENDING items
            (audit_dir / "claim_ledger.md").write_text(
                "\n".join(
                    [
                        "# Claim Ledger",
                        "",
                        "| ClaimID | Category | Atomic Claim | Draft A | Draft B | Final Verdict | Verified Primary Source |",
                        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
                        "| C01 | Policy | 双稿共识官方文件 | aligned | aligned | CANDIDATE_VERIFIED | [财政部公告](https://www.mof.gov.cn/zhengwuxinxi/caizhengxinwen/202603/t1.htm) |",
                        "| C02 | Policy | 未查实主张 | yes | no | PENDING | — |",
                        "| C03 | Research | 券商研报闭源支撑 | no | yes | PENDING | — |",
                        "| C04 | Data | 省级门户转载情景参数 | yes | no | PENDING | — |",
                        "| C05 | Background | 次级背景项 | no | yes | PENDING | — |",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            (audit_dir / "diff_and_targets.md").write_text(
                "\n".join(
                    [
                        "# Diff & Targets",
                        "",
                        "| ClaimID | Grade | Action | Reason |",
                        "| :--- | :--- | :--- | :--- |",
                        "| C05 | Grade B | GRADE_B_LOG_ONLY | minor background |",
                        "",
                        "正文提及 C01 属于 Grade A 核心主张，绝不能被错误归类为 GRADE_B_LOG_ONLY。",
                        "",
                    ]
                ),
                encoding="utf-8",
            )

            # Stage 3 supplement cards (canonical 7-column schema):
            # C02 -> UNVERIFIED with background URL (MUST NOT pollute verified_sources.json!)
            # C03 -> VERIFIED with TERMINAL closed-source brokerage metadata (no fake mcp://)
            # C04 -> SUPPLEMENTED with Sina portal reprint (flagged is_portal_reprint=True)
            (supp_dir / "T01.md").write_text(
                "\n".join(
                    [
                        "| ClaimID | Verdict | Exact_Quote | Title | Issuer | Pub_Date | Direct_URL |",
                        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
                        "| C02 | UNVERIFIED | 背景报道未证实细节 | Background | Reuters | 2026-05-01 | https://www.reuters.com/world/background-only-2026/ |",
                        "| C03 | VERIFIED | 报告测算度电净收益边界 | 电力现货与储能估值框架 | 中金公司 | 2026-04-12 | TERMINAL: tool=gildata_standard_tool/FinancialResearchReport; broker=中金公司; report_title=电力现货与储能估值框架; report_date=2026-04-12; report_id=CICC-2026-0412; retrieved_at=2026-05-02 |",
                        "| C04 | SUPPLEMENTED | 行业转引参考值 | 广西储能参数测算 | 新浪财经 | 2026-06-01 | https://finance.sina.com.cn/chanjing/2026-06-01/doc-1.shtml |",
                        "| C9999 | DROPPED | 伪造闭源URI应被拒 | Fake | Fake | 2026-01-01 | mcp://gildata/fake-report-1 |",
                        "",
                    ]
                ),
                encoding="utf-8",
            )

            res = merge_mod.merge_ledger(task_dir)
            self.assertEqual(res["remaining_pending"], 0)
            # C01 (Stage 2 CANDIDATE_VERIFIED, fetched=False), C03 (terminal, fetched=True), C04 (sina reprint, fetched=True)
            # C02 (UNVERIFIED) & C9999 (DROPPED) MUST be absent
            vs = json.loads((audit_dir / "verified_sources.json").read_text(encoding="utf-8"))
            by_claim = {cid: entry for entry in vs for cid in entry["claim_ids"]}

            self.assertNotIn("C02", by_claim)
            self.assertNotIn("C9999", by_claim)
            self.assertEqual(by_claim["C01"]["fetched"], False)
            self.assertEqual(by_claim["C01"]["access"], "web")
            self.assertEqual(by_claim["C03"]["access"], "terminal")
            self.assertEqual(by_claim["C03"]["fetched"], True)
            self.assertEqual(by_claim["C03"]["url_grade"], "A-RESEARCH")
            self.assertEqual(by_claim["C03"]["category_tag"], "机构研报·终端")
            self.assertEqual(by_claim["C03"]["broker"], "中金公司")
            self.assertEqual(by_claim["C03"]["report_id"], "CICC-2026-0412")
            self.assertEqual(by_claim["C04"]["is_portal_reprint"], True)
            self.assertEqual(by_claim["C04"]["category_tag"], "行业转引·待核验")
            self.assertEqual(res["fetched_sources_count"], 2)
            self.assertAlmostEqual(res["fetched_ratio"], round(2 / 3, 4), places=4)

            # Validate provenance + terminal exemption + portal reprint non-blocking telemetry
            out_dir = task_dir / "output"
            out_dir.mkdir(parents=True)
            raw_ok = "\n".join(
                [
                    "# 闭源研报与来源归属校验报告",
                    "",
                    "- **运行模式**：Standard Mode（信息截止日：2026-11-28，实抓核验率 66.7%）",
                    "",
                    "## 1. 核心推断依据与证据层级表",
                    "",
                    "官方文件锚定主线[^R01]，闭源机构研报补充测算框架[^R02]，省级参数以行业转引作情景参考[^R03]。",
                    "",
                    "| 推断维度 | 证据层级 | 关键依据 | 反证触发条件 |",
                    "| :--- | :--- | :--- | :--- |",
                    "| 主线判断 | `[公开实证]` | 官方文件与机构研报[^R01][^R02] | 新规修订 |",
                    "",
                    "## 研究底稿与稽核追踪索引",
                    "",
                    "- [audit_diff_log.md](file:///tmp/demo/output/audit_diff_log.md)",
                    "",
                    "## 参考文献与权威信源全索引",
                    "",
                    "[^R01]: `[监管与官报]` **财政部公告** — 财政部 (`2026-03-01`) | [原文直达](https://www.mof.gov.cn/zhengwuxinxi/caizhengxinwen/202603/t1.htm)",
                    "[^R02]: `[机构研报·终端]` **电力现货与储能估值框架** — 中金公司 (`2026-04-12`) | 终端档案编号 `CICC-2026-0412`（检索自 `gildata_standard_tool/FinancialResearchReport`，检索日 `2026-05-02`）",
                    "[^R03]: `[行业转引·待核验]` **广西储能参数测算** — 新浪财经 (`2026-06-01`) | [原文直达](https://finance.sina.com.cn/chanjing/2026-06-01/doc-1.shtml)",
                    "",
                ]
            )
            compiled_ok, _ = finalize_mod.compile_report_text(raw_ok)
            rpt_ok = out_dir / "final_report.md"
            rpt_ok.write_text(compiled_ok, encoding="utf-8")

            # Auto-probes ../audit/verified_sources.json without passing --verified-sources!
            p_ok = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "validate_report.py"), "--report", str(rpt_ok)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_ok.returncode, 0, msg=p_ok.stdout + p_ok.stderr)
            out_json = json.loads(p_ok.stdout[p_ok.stdout.index("{") :])
            self.assertTrue(out_json["provenance_checked"])
            self.assertEqual(out_json["terminal_sources_count"], 1)
            self.assertEqual(out_json["portal_reprints_count"], 1)

            # Fabricated URL not in verified_sources.json MUST fail with [SOURCE_PROVENANCE]
            bad_fab = compiled_ok.replace(
                "https://www.mof.gov.cn/zhengwuxinxi/caizhengxinwen/202603/t1.htm",
                "https://www.mof.gov.cn/zhengwuxinxi/fabricated-url-999.htm",
            )
            rpt_fab = out_dir / "final_report_fab.md"
            rpt_fab.write_text(bad_fab, encoding="utf-8")
            p_fab = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "validate_report.py"), "--report", str(rpt_fab)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_fab.returncode, 1)
            self.assertIn("[SOURCE_PROVENANCE]", p_fab.stdout)

    def test_p1_1_url_policy_edge_cases_and_purity_holes(self) -> None:
        # Bare gov.cn / europa.eu fixed; .edu -> A-RESEARCH & 学术与智库; central banks & top journals; sina.cn
        self.assertEqual(url_policy_mod.grade_url("https://gov.cn/zhengce/content/2026-01/content_1.htm"), "A-DIRECT")
        self.assertEqual(url_policy_mod.grade_url("https://europa.eu/documents/2026/rule.pdf"), "A-DIRECT")
        self.assertEqual(url_policy_mod.grade_url("https://www.federalreserve.gov/newsevents/pressreleases/monetary20260101a.htm"), "A-DIRECT")
        self.assertEqual(url_policy_mod.grade_url("https://www.ecb.europa.eu/press/pr/date/2026/html/ecb.mp260101.en.html"), "A-DIRECT")
        self.assertEqual(url_policy_mod.grade_url("https://www.pku.edu.cn/research/paper-2026.html"), "A-RESEARCH")
        self.assertEqual(url_policy_mod.infer_category_tag("https://www.pku.edu.cn/research/paper-2026.html", "A-RESEARCH"), "学术与智库")
        self.assertEqual(url_policy_mod.grade_url("https://www.thelancet.com/journals/lancet/article/PIIS0140-6736(26)00001-1/fulltext"), "A-RESEARCH")
        self.assertTrue(url_policy_mod.is_portal_reprint("https://finance.sina.cn/2026-05-01/detail-abc.d.html"))

        # Purity checks: regional google.<tld>/url, shorteners, pseudo-homepages
        self.assertTrue(url_policy_mod.is_google_redirect("https://www.google.co.uk/url?q=https://example.com/a"))
        self.assertTrue(url_policy_mod.is_opaque_or_shortener("https://bit.ly/3xyzABC"))
        self.assertTrue(url_policy_mod.is_opaque_or_shortener("https://t.co/abc12345"))
        self.assertTrue(url_policy_mod.is_homepage_or_pseudo_homepage("https://www.reuters.com/?from=home"))
        self.assertTrue(url_policy_mod.is_homepage_or_pseudo_homepage("https://www.ndrc.gov.cn/index.html"))
        self.assertTrue(url_policy_mod.is_homepage_or_pseudo_homepage("https://www.sec.gov/#top"))

        # validate_report blocks duplicate normalized URL, shortener, regional google redirect, and pseudo-homepage
        base = _build_compliant_report()
        for bad_replacement in (
            # duplicate URL (R04 reuses R01 URL with utm param)
            "https://www.federalregister.gov/documents/2026/01/15/2026-00123?utm_source=x",
            "https://bit.ly/short-link-1",
            "https://www.google.co.jp/url?q=https://www.reuters.com/technology/1",
            "https://www.reuters.com/?from=home",
            "https://www.reuters.com/index.html",
        ):
            bad_text = base.replace(
                "https://www.reuters.com/technology/global-chip-supply-chain-2026-09-05/",
                bad_replacement,
            )
            with tempfile.TemporaryDirectory() as td:
                rpt = Path(td) / "r.md"
                rpt.write_text(bad_text, encoding="utf-8")
                proc = subprocess.run(
                    [sys.executable, str(SCRIPTS_DIR / "validate_report.py"), "--report", str(rpt)],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(proc.returncode, 1, msg=f"Expected FAIL for {bad_replacement}")
                self.assertIn("[URL_PURITY]", proc.stdout)

    def test_p1_2_strip_thinking_preamble_12k_window_and_heading_guard(self) -> None:
        long_thinking = ("Thinking it through and checking Google Search results. " * 140) + "\n\n###### Gemini said\n\n真实正文第一段。"
        self.assertGreater(len(long_thinking), 6500)
        self.assertEqual(harvest_mod.strip_thinking_preamble(long_thinking), "真实正文第一段。")

        # Legitimate heading before a quoted 'Gemini said' MUST NOT truncate the real body
        legit_doc = "# 第一章 核心结论\n\n正文引用说明如下（含 Complete 字样）：\n\nGemini said\n\n后续章节内容。"
        kept = harvest_mod.strip_thinking_preamble(legit_doc)
        self.assertTrue(kept.startswith("# 第一章 核心结论"))

    def test_p1_3_prep_audit_independent_tier_quotas_and_portal_section(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            drafts = task_dir / "_drafts"
            drafts.mkdir(parents=True)
            (drafts / "draft_neon.md").write_text("# Draft\n\nBody text.", encoding="utf-8")
            urls = [
                {
                    "anchorText": f"Gov {i}",
                    "rawHref": f"https://www.ndrc.gov.cn/xxgk/zcfb/tz/202601/t{i}.html",
                    "contextSnippet": "gov",
                }
                for i in range(1, 36)  # 35 A-DIRECT (> 30)
            ] + [
                {
                    "anchorText": "NBER Paper",
                    "rawHref": "https://www.nber.org/papers/w33001",
                    "contextSnippet": "research",
                },
                {
                    "anchorText": "Sina Reprint",
                    "rawHref": "https://finance.sina.cn/2026-03-01/detail-xyz.d.html",
                    "contextSnippet": "reprint",
                },
            ]
            (drafts / "draft_neon_urls.json").write_text(json.dumps(urls, ensure_ascii=False), encoding="utf-8")

            summary_meta = prep_mod.run_prep_audit(task_dir)
            self.assertEqual(summary_meta["counts"]["A-DIRECT"], 35)
            self.assertEqual(summary_meta["counts"]["A-RESEARCH"], 1)
            self.assertEqual(summary_meta["portal_reprints_count"], 1)

            summary_md = (task_dir / "audit" / "url_summary.md").read_text(encoding="utf-8")
            # A-RESEARCH MUST NOT be crowded out by 35 A-DIRECT URLs
            self.assertIn("A-RESEARCH", summary_md)
            self.assertIn("https://www.nber.org/papers/w33001", summary_md)
            self.assertIn("## 商业门户转载待回溯清单", summary_md)
            self.assertIn("finance.sina.cn", summary_md)

    def test_p1_4_merge_idempotency_url_delimiters_and_pipe_unescape(self) -> None:
        # split_pipe_row preserves \alpha while unescaping \|
        cols = merge_mod.split_pipe_row(r"| C100 | 系数 \alpha 与 A\|B | https://example.com/a(1);jsessionid=99 |")
        self.assertEqual(cols[1], r"系数 \alpha 与 A|B")
        self.assertEqual(cols[2], "https://example.com/a(1);jsessionid=99")

        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            audit_dir = task_dir / "audit"
            supp_dir = audit_dir / "supplements"
            supp_dir.mkdir(parents=True)
            (audit_dir / "claim_ledger.md").write_text(
                "\n".join(
                    [
                        "| ClaimID | Category | Atomic Claim | Draft A | Draft B | Final Verdict | Verified Primary Source |",
                        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
                        "| C1 | Filing | 原始一级锚点 | yes | no | PENDING | [Stage2Anchor](https://www.sec.gov/Archives/edgar/data/100/stage2_orig.htm) |",
                        "| C1234 | Research | 四位编号主张 | no | yes | PENDING | — |",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            (supp_dir / "T01.md").write_text(
                "\n".join(
                    [
                        "| ClaimID | Verdict | Exact_Quote | Title | Issuer | Pub_Date | Direct_URL |",
                        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
                        "| C1 | VERIFIED | 原文保留 | PE/VC 行业季度报告 | SEC | 2026-04-01 | https://www.sec.gov/Archives/edgar/data/100/filing(2026);jsessionid=abc |",
                        "| C1234 | VERIFIED | 完整核验 | Research | NBER | 2026-05-01 | https://www.nber.org/papers/w34567 |",
                        "| C999 | only two columns |",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            r1 = merge_mod.merge_ledger(task_dir)
            self.assertEqual(r1["skipped_malformed_rows"], 1)
            ledger_1 = (audit_dir / "claim_ledger.md").read_text(encoding="utf-8")
            vs_1 = (audit_dir / "verified_sources.json").read_text(encoding="utf-8")

            # Stage 2 URL is preserved (not destroyed) and title with slash ("PE/VC 行业季度报告") is intact!
            self.assertIn("stage2_orig.htm", ledger_1)
            parsed_vs = json.loads(vs_1)
            sec_entry = [e for e in parsed_vs if "filing(2026);jsessionid=abc" in e["url"]][0]
            self.assertEqual(sec_entry["title"], "PE/VC 行业季度报告")

            # Second run MUST be byte-identical (idempotent, never destroys Stage 2 URL or duplicates cards)
            r2 = merge_mod.merge_ledger(task_dir)
            self.assertEqual((audit_dir / "claim_ledger.md").read_text(encoding="utf-8"), ledger_1)
            self.assertEqual((audit_dir / "verified_sources.json").read_text(encoding="utf-8"), vs_1)
            self.assertEqual(r2["remaining_pending"], 0)

    def test_p1_7_validator_false_positives_and_stale_clipboard_guard(self) -> None:
        base = _build_compliant_report()
        # Tilde inside inline math, display math, URL, and C10/C30/C40 concrete grades MUST PASS
        ok_variant = base.replace(
            "确认区域营收承压",
            "采用 C30 与 C40 混凝土标号及 $X \\sim N(0,1)$ 分布（见 https://example.com/~research/doc）确认区域营收承压",
        )
        with tempfile.TemporaryDirectory() as td:
            rpt = Path(td) / "ok.md"
            rpt.write_text(ok_variant, encoding="utf-8")
            p_ok = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "validate_report.py"), "--report", str(rpt)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_ok.returncode, 0, msg=p_ok.stdout + p_ok.stderr)

            # Leaked v3.2 internal token & fake evidence table without markdown separator MUST FAIL
            bad_leak = base.replace("确认区域营收承压", "由 worker-audit 输出 verified_sources.json 核验")
            rpt_leak = Path(td) / "leak.md"
            rpt_leak.write_text(bad_leak, encoding="utf-8")
            p_leak = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "validate_report.py"), "--report", str(rpt_leak)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_leak.returncode, 1)
            self.assertIn("[AUDIT_LEAK]", p_leak.stdout)

            # Fake evidence table mention in prose (no Markdown table separator row) MUST FAIL Rule 5
            bad_fake_table = re.sub(
                r"\| 推断维度.*?替代架构放量 \|",
                "本节仅在段落中提及核心推断依据与证据层级表，未放真实表格。",
                base,
                flags=re.DOTALL,
            )
            rpt_fake_tbl = Path(td) / "fake_tbl.md"
            rpt_fake_tbl.write_text(bad_fake_table, encoding="utf-8")
            p_tbl = subprocess.run(
                [sys.executable, str(SCRIPTS_DIR / "validate_report.py"), "--report", str(rpt_fake_tbl)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_tbl.returncode, 1)
            self.assertIn("[EVIDENCE_TABLE_AND_TIMELINE]", p_tbl.stdout)

            # Stale clipboard matching prompts/prompt_dr.md returns exit 30 STALE_CLIPBOARD_PROMPT
            prompts_dir = Path(td) / "prompts"
            prompts_dir.mkdir(parents=True)
            prompt_text = "请基于公开官方文件与权威信息披露，调研某区域电力现货与独立储能机制演变。" * 25
            (prompts_dir / "prompt_dr.md").write_text(prompt_text, encoding="utf-8")
            with mock.patch.object(harvest_mod, "read_clipboard", return_value=(prompt_text, [], None)):
                buf = io.StringIO()
                with redirect_stdout(buf):
                    rc = harvest_mod.main(["--mode", "tab-b", "--input", "clipboard", "--out-dir", td])
            self.assertEqual(rc, 30)
            payload = json.loads(buf.getvalue().strip())
            self.assertEqual(payload["reason"], "STALE_CLIPBOARD_PROMPT")
            self.assertFalse((Path(td) / "_drafts" / "draft_dr.md").exists())

    def test_p0_5_and_doc_micro_tweaks_contracts(self) -> None:
        # P0-5: no host-*.md split files
        self.assertEqual(list((SKILL_ROOT / "references").glob("host-*.md")), [])
        skill_text = (SKILL_ROOT / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("### Common Gates (All Hosts)", skill_text)
        self.assertIn("### Antigravity Swarm-Specific Gates", skill_text)
        self.assertNotIn("main brain never reads raw drafts", skill_text.lower())

        audit_text = (SKILL_ROOT / "references" / "audit-protocol.md").read_text(encoding="utf-8")
        self.assertIn("Non-Swarm Linear Branch", audit_text)
        self.assertIn("self_critique_and_targets.md", audit_text)
        self.assertIn("UNSUPPORTED_LEAP", audit_text)
        self.assertIn("HIGH_CONVICTION_PILLAR", audit_text)
        self.assertIn("sum(mid) == 1.0", audit_text)
        self.assertIn("sum(low) <= 1.0 <= sum(high)", audit_text)
        self.assertIn("Steelman", audit_text)

        pc_text = (SKILL_ROOT / "references" / "prompt-compiler.md").read_text(encoding="utf-8")
        self.assertIn("300 - 650", pc_text)
        self.assertIn("minimal read-only `prompts/intent_brief.md`", pc_text)

    def test_merge_ledger_separate_diffid_and_claimid_columns_grade_b_sync(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            audit_dir = task_dir / "audit"
            (audit_dir / "supplements").mkdir(parents=True)
            (audit_dir / "claim_ledger.md").write_text(
                "\n".join(
                    [
                        "# Claim Ledger",
                        "| ClaimID | Category | Atomic Claim | Draft A | Draft B | Stage 3 Action | Final Verdict | Verified Primary Source |",
                        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
                        "| C06 | LOGIC | Minor grade B row | C | C | URL_DEFICIT | PENDING | - |",
                        "| C07 | NUM | Grade A row mentioned in rationale | A | A | Verify | PENDING | - |",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            (audit_dir / "diff_and_targets.md").write_text(
                "\n".join(
                    [
                        "Summary line: C07 is Grade A, while C06 is GRADE_B_LOG_ONLY.",
                        "| DiffID | ClaimID | Summary | Verdict | Target | Rationale |",
                        "| :--- | :--- | :--- | :--- | :--- | :--- |",
                        "| D01 | C06 | Minor wording diff | B | GRADE_B_LOG_ONLY | Anchored by C07 |",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            res = merge_mod.merge_ledger(task_dir)
            self.assertEqual(res["grade_b_synced"], 1)
            self.assertEqual(res["remaining_pending"], 1)
            ledger_txt = (audit_dir / "claim_ledger.md").read_text(encoding="utf-8")
            self.assertIn("| C06 | LOGIC | Minor grade B row | C | C | GRADE_B_LOG_ONLY | GRADE_B_LOG_ONLY |", ledger_txt)
            self.assertIn("| C07 | NUM | Grade A row mentioned in rationale | A | A | Verify | PENDING |", ledger_txt)

    def test_merge_ledger_strips_markdown_backticks_and_bold_on_card_verdict(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            audit_dir = task_dir / "audit"
            supp_dir = audit_dir / "supplements"
            supp_dir.mkdir(parents=True)
            (audit_dir / "claim_ledger.md").write_text(
                "\n".join(
                    [
                        "# Claim Ledger",
                        "| ClaimID | Category | Atomic Claim | Draft A | Draft B | Stage 3 Action | Final Verdict | Verified Primary Source |",
                        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
                        "| C04 | NUM | Backtick wrapped card | C | - | Verify | PENDING | - |",
                        "| C05 | NUM | Bold wrapped card | C | - | Verify | PENDING | - |",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            (supp_dir / "T1.md").write_text(
                "\n".join(
                    [
                        "ClaimID | Verdict | Quote | Title | Issuer | PubDate | Direct URL",
                        "`C04` | `SUPPLEMENTED` | Margin 18% | 行业深度报告 | 中信证券 | 2026-05-01 | https://pdf.dfcfw.com/pdf/H3_AP20260501_1.pdf",
                        "**C05** | **VERIFIED** | Official tariff | 发改委通知 | 国家发改委 | 2026-07-10 | https://www.ndrc.gov.cn/xxgk/202607/t1.htm",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            res = merge_mod.merge_ledger(task_dir)
            self.assertEqual(res["updated_claims"], 2)
            self.assertEqual(res["skipped_malformed_rows"], 0)
            self.assertEqual(res["remaining_pending"], 0)
            self.assertEqual(res["verified_sources_count"], 2)

    def test_harvest_strips_gemini_sources_drawer_and_tags_citation_scope(self) -> None:
        raw_dr = (
            "# 政策制度研究简报\n\n"
            + ("正文第一段详细分析第四监管周期输配电价与容量电价机制。" * 12)
            + " 详见 [发改价格〔2026〕114号](https://www.ndrc.gov.cn/xxgk/zcfb/tz/202601/t20260130_1403524.html)。\n\n"
            " \u00a0 Sources used in the report"
            "[ndrc.gov.cn关于完善发电侧容量电价机制的通知](https://www.ndrc.gov.cn/xxgk/zcfb/tz/202601/t20260130_1403524.html)"
            "[drc.gd.gov.cn粤发改规4号 Opens in a new window](https://drc.gd.gov.cn/gfxwj5633/content/post_4889387.html)"
            "Sources browsed but not used"
            "[obs.gcy.zfcg.gxzf.gov.cn公开招标文件 Opens in a new window](https://obs.gcy.zfcg.gxzf.gov.cn/guangxi/202611/a.pdf)\n"
        )
        body_md, used_urls, unused_urls = harvest_mod.strip_gemini_sources_drawer(raw_dr)
        self.assertNotIn("Sources used in the report", body_md)
        self.assertNotIn("Sources browsed but not used", body_md)
        self.assertEqual(len(used_urls), 2)
        self.assertEqual(len(unused_urls), 1)
        merged = harvest_mod._merge_anchor_urls(
            [
                {"anchorText": "ndrc.gov.cn 114号文 Opens in a new window", "rawHref": "https://www.ndrc.gov.cn/xxgk/zcfb/tz/202601/t20260130_1403524.html"},
                {"anchorText": "drc.gd.gov.cn 粤发改规4号 Opens in a new window", "rawHref": "https://drc.gd.gov.cn/gfxwj5633/content/post_4889387.html"},
                {"anchorText": "obs.gcy.zfcg.gxzf.gov.cn 招标 Opens in a new window", "rawHref": "https://obs.gcy.zfcg.gxzf.gov.cn/guangxi/202611/a.pdf"},
            ],
            body_md,
            used_drawer_urls=used_urls,
            unused_drawer_urls=unused_urls,
        )
        scope_by_url = {u["unwrappedHref"]: u["citationScope"] for u in merged}
        self.assertEqual(scope_by_url["https://www.ndrc.gov.cn/xxgk/zcfb/tz/202601/t20260130_1403524.html"], "body_cited")
        self.assertEqual(scope_by_url["https://drc.gd.gov.cn/gfxwj5633/content/post_4889387.html"], "used_drawer")
        self.assertEqual(scope_by_url["https://obs.gcy.zfcg.gxzf.gov.cn/guangxi/202611/a.pdf"], "browsed_unused")
        for u in merged:
            self.assertNotIn("Opens in a new window", u["anchorText"])

        # Also catch inline punctuation-attached drawer without preceding newline (observed in live Deep Research DOM)
        inline_dr = (
            "# 报告标题\n\n"
            + ("正文详细分析海南电网与储能约束。" * 15)
            + "挤出风险。Sources used in the report"
            "[news.cn海南500千伏主网架工程投产](http://www.news.cn/energy/20251216/1/c.html)"
            "Sources browsed but not used"
            "[example.com无关链接](https://example.com/unused/1)\n"
        )
        inline_body, inline_used, inline_unused = harvest_mod.strip_gemini_sources_drawer(inline_dr)
        self.assertTrue(inline_body.rstrip().endswith("挤出风险。"))
        self.assertEqual(len(inline_used), 1)
        self.assertEqual(len(inline_unused), 1)

    def test_url_policy_blocks_search_and_listing_pages_but_keeps_cms_article_index(self) -> None:
        listing_urls = [
            "https://so.ndrc.gov.cn/s?tab=zwgk&siteCode=bm04000007&qt=%E6%96%B0%E5%9E%8B%E5%82%A8%E8%83%BD",
            "https://nfj.nea.gov.cn/xxgk/",
            "https://nnsa.mee.gov.cn/ywdt/hyzx/index_6.html",
            "http://fgw.hunan.gov.cn/fgw/ztzl/hnny/index.html",
            "https://www.nea.gov.cn/policy/tz.htm",
            "https://www.nea.gov.cn/xwfb/202601zb/index.htm",
        ]
        for u in listing_urls:
            self.assertTrue(url_policy_mod.is_search_or_listing_page(u), f"Expected listing/search detection for {u}")
            self.assertEqual(url_policy_mod.grade_url(u), "C-NOISY", f"Expected C-NOISY demotion for {u}")

        valid_inner_urls = [
            "https://www.ln.gov.cn/web/zwgkx/zcjd/bmjd/2026120109114477510/index.shtml",
            "https://www.ndrc.gov.cn/xxgk/zcfb/tz/202607/t20260710_1406431.html",
            "https://www.brookings.edu/articles/tariff-impact-study/",
        ]
        for u in valid_inner_urls:
            self.assertFalse(url_policy_mod.is_search_or_listing_page(u), f"False positive listing detection for {u}")
        self.assertEqual(url_policy_mod.grade_url(valid_inner_urls[0]), "A-DIRECT")
        self.assertEqual(url_policy_mod.grade_url(valid_inner_urls[1]), "A-DIRECT")
        self.assertEqual(url_policy_mod.grade_url(valid_inner_urls[2]), "A-RESEARCH")

    def test_prep_audit_scope_isolation_domain_cap_and_backward_compat(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            drafts = task_dir / "_drafts"
            drafts.mkdir(parents=True)
            # 35 browsed_unused procurement PDFs + 8 same-domain a-domain docs + 1 www.ndrc.gov.cn body doc
            dr_urls = [
                {
                    "anchorText": f"Procurement {i}",
                    "rawHref": f"https://obs.gcy.zfcg.gxzf.gov.cn/doc/2026/{i}.pdf",
                    "citationScope": "browsed_unused",
                }
                for i in range(35)
            ] + [
                {
                    "anchorText": f"SubDoc {i}",
                    "rawHref": f"https://a.sub.example.gov/doc/2026/{i}.html",
                    "citationScope": "body_cited",
                }
                for i in range(10)
            ] + [
                {
                    "anchorText": "NDRC 1077 Notice",
                    "rawHref": "https://www.ndrc.gov.cn/xxgk/zcfb/tz/202607/t20260710_1406431.html",
                    "citationScope": "body_cited",
                }
            ]
            (drafts / "draft_dr_urls.json").write_text(json.dumps(dr_urls, ensure_ascii=False), encoding="utf-8")
            res = prep_mod.run_prep_audit(task_dir)
            self.assertEqual(res["browsed_unused_count"], 35)
            self.assertEqual(res["counts"]["A-DIRECT"], 11)
            summary_md = (task_dir / "audit" / "url_summary.md").read_text(encoding="utf-8")
            self.assertIn("已过滤未引用浏览抽屉链接", summary_md)
            self.assertNotIn("obs.gcy.zfcg.gxzf.gov.cn", summary_md)
            # www.ndrc.gov.cn (host_depth=3) must rank ahead of a.sub.example.gov (host_depth=4)
            ndrc_pos = summary_md.index("www.ndrc.gov.cn")
            sub_pos = summary_md.index("a.sub.example.gov")
            self.assertLess(ndrc_pos, sub_pos)

    def test_merge_ledger_rejects_listing_page_and_honors_unfetched_flag(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            task_dir = Path(td)
            audit_dir = task_dir / "audit"
            supp_dir = audit_dir / "supplements"
            supp_dir.mkdir(parents=True)
            (audit_dir / "claim_ledger.md").write_text(
                "\n".join(
                    [
                        "# Claim Ledger",
                        "| ClaimID | Category | Atomic Claim | Draft A | Draft B | Stage 3 Action | Final Verdict | Verified Primary Source |",
                        "| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
                        "| C01 | RULE | Search page rejected | C | - | Verify | PENDING | - |",
                        "| C02 | RULE | Draft reuse unfetched | A | A | Verify | PENDING | - |",
                        "| C03 | RULE | Real fetched primary | A | - | Verify | PENDING | - |",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            (supp_dir / "T1.md").write_text(
                "\n".join(
                    [
                        "ClaimID | Verdict | Quote | Title | Issuer | PubDate | Direct URL",
                        "C01 | VERIFIED | Search page | 搜索页 | NDRC | 2026-07-10 | https://so.ndrc.gov.cn/s?tab=zwgk&qt=储能",
                        "C02 | VERIFIED | Reused from draft | 114号文 | NDRC | 2026-01-30 | https://www.ndrc.gov.cn/xxgk/zcfb/tz/202601/t20260130_1403524.html DRAFT_REUSE_UNFETCHED",
                        "C03 | VERIFIED | Fetched live | 1077号文 | NDRC | 2026-07-10 | https://www.ndrc.gov.cn/xxgk/zcfb/tz/202607/t20260710_1406431.html",
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            res = merge_mod.merge_ledger(task_dir)
            self.assertEqual(res["skipped_malformed_rows"], 1)
            vs = json.loads((audit_dir / "verified_sources.json").read_text(encoding="utf-8"))
            by_url = {e["url"]: e for e in vs}
            self.assertNotIn("https://so.ndrc.gov.cn/s?tab=zwgk&qt=储能", by_url)
            self.assertFalse(by_url["https://www.ndrc.gov.cn/xxgk/zcfb/tz/202601/t20260130_1403524.html"]["fetched"])
            self.assertTrue(by_url["https://www.ndrc.gov.cn/xxgk/zcfb/tz/202607/t20260710_1406431.html"]["fetched"])
            self.assertEqual(res["fetched_sources_count"], 1)
            self.assertAlmostEqual(res["fetched_ratio"], 0.5, places=4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
