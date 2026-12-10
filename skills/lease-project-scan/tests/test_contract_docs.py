from __future__ import annotations

import re
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
SKILLS_ROOT = SKILL_DIR.parent

DELETED_V2_TOKENS = (
    "ocr_healthcheck.py",
    "ocr_preflight.py",
    "ocr_execute.py",
    "ocr_scheduled_scan.sh",
    "report_fusion.py",
    "report_fusion_context.py",
    "report_fusion_sections.py",
    "runtime_scheduler.py",
    "golden_regression.py",
    "policy_runner.py",
    "benchmark_runner.py",
    "build_grid_storage_reference_data.py",
    "ocr-scan",
    "grid-storage-reference-pack.md",
    "grid-storage-reference-data.json",
    "grid-storage-quant-evidence.csv",
    "grid-storage-regional-practice-reference.md",
    "grid-storage-province-revenue-structure.md",
    "grid-storage-evidence-audit.md",
    "power-bill-adapter.md",
    "analyzers.md",
    "grid-storage-prompts.md",
    "stabilization-active-plan-20260614.md",
    "/Users/vamlevord",
    "/Users/Shared/share",
)

REQUIRED_MAIN_SCRIPTS = (
    "scripts/doc_tool.py",
    "scripts/grid_access_c1.py",
    "scripts/spot_price_backtest.py",
    "scripts/workbook_audit.py",
    "scripts/finalize_obsidian.py",
    "scripts/report_lint.py",
)


def _line_count(path: Path) -> int:
    return len(path.read_text(encoding="utf-8").splitlines())


def _production_files() -> list[Path]:
    files = [SKILL_DIR / "SKILL.md"]
    files.extend(sorted((SKILL_DIR / "references").glob("*.md")))
    files.extend(sorted((SKILL_DIR / "scripts").glob("*.py")))
    files.extend(sorted((SKILL_DIR / "scripts").glob("*.swift")))
    return [p for p in files if p.exists()]


class ContractDocsTest(unittest.TestCase):
    def test_doc_line_budgets(self) -> None:
        self.assertLessEqual(_line_count(SKILL_DIR / "SKILL.md"), 220)
        self.assertLessEqual(_line_count(SKILL_DIR / "references" / "schemas.md"), 180)
        self.assertLessEqual(_line_count(SKILL_DIR / "references" / "official-source-seeds.md"), 60)

    def test_total_production_line_budget(self) -> None:
        prod_files = _production_files()
        counts = {str(p.relative_to(SKILL_DIR)): _line_count(p) for p in prod_files}
        docs_total = sum(v for k, v in counts.items() if k == "SKILL.md" or k.startswith("references/"))
        total = sum(counts.values())
        self.assertLessEqual(docs_total, 1000, f"Docs line count {docs_total} exceeds 1000: {counts}")
        self.assertLessEqual(total, 7700, f"Total production line count {total} exceeds 7700: {counts}")
        self.assertLessEqual(
            counts["scripts/spot_price_backtest.py"],
            1750,
            f"spot_price_backtest.py line count {counts['scripts/spot_price_backtest.py']} exceeds 1750",
        )

    def test_required_scripts_exist_and_referenced_in_skill(self) -> None:
        skill_text = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
        for rel in REQUIRED_MAIN_SCRIPTS:
            self.assertIn(rel, skill_text, f"SKILL.md missing CLI reference to {rel}")
            self.assertTrue((SKILL_DIR / rel).is_file(), f"Missing required script on disk: {rel}")

    def test_markdown_links_resolve(self) -> None:
        md_files = [SKILL_DIR / "SKILL.md", *sorted((SKILL_DIR / "references").glob("*.md"))]
        link_re = re.compile(r"\[[^\]]+\]\(([^)#\s]+)(?:#[^)]+)?\)")
        for md in md_files:
            text = md.read_text(encoding="utf-8")
            for match in link_re.finditer(text):
                target = match.group(1)
                if target.startswith(("http://", "https://", "mailto:")):
                    continue
                resolved = (md.parent / target).resolve()
                self.assertTrue(
                    resolved.exists(),
                    f"Broken link {target} in {md.relative_to(SKILL_DIR)}",
                )

    def test_zero_stale_v2_or_user_paths_in_production(self) -> None:
        targets = _production_files() + [SKILL_DIR / "agents" / "openai.yaml", SKILL_DIR / "TODOS.md"]
        for path in targets:
            if not path.exists():
                continue
            text = path.read_text(encoding="utf-8")
            for token in DELETED_V2_TOKENS:
                self.assertNotIn(
                    token,
                    text,
                    f"Stale token {token!r} found in {path.relative_to(SKILL_DIR)}",
                )

    def test_official_source_seeds_has_no_static_prices(self) -> None:
        seeds = (SKILL_DIR / "references" / "official-source-seeds.md").read_text(encoding="utf-8")
        forbidden_price_re = re.compile(
            r"\d+(?:\.\d+)?\s*(?:元/kWh|元/MWh|元/kW|万元/年|分/千瓦时|元/度)"
        )
        matches = forbidden_price_re.findall(seeds)
        self.assertEqual(
            matches,
            [],
            f"official-source-seeds.md must not embed static price/revenue figures: {matches}",
        )

    def test_openai_yaml_covers_three_technologies(self) -> None:
        yaml_text = (SKILL_DIR / "agents" / "openai.yaml").read_text(encoding="utf-8")
        for required in ("display_name:", "short_description:", "default_prompt:", "PV", "storage", "wind"):
            self.assertIn(required, yaml_text, f"agents/openai.yaml missing {required!r}")

    def test_ocr_scan_retired(self) -> None:
        self.assertFalse(
            (SKILLS_ROOT / "ocr-scan").exists(),
            "Legacy skills/ocr-scan directory must be removed",
        )

    def test_spot_dashboard_template_contract(self) -> None:
        template_path = SKILL_DIR / "assets" / "spot_dashboard_template.html"
        self.assertTrue(template_path.is_file(), f"Missing dashboard template: {template_path}")
        html_text = template_path.read_text(encoding="utf-8")
        self.assertIn("const D = __DASHBOARD_DATA__;", html_text)
        lower_html = html_text.lower()
        for forbidden in ('<script src="http', '<link href="http', "http://", "https://"):
            self.assertNotIn(
                forbidden,
                lower_html,
                f"External CDN/URL token {forbidden!r} found in spot_dashboard_template.html",
            )
        m_price = re.search(r'id="svgPrice"[^>]*viewBox="0 0 \d+ (\d+)"', html_text)
        m_disp = re.search(r'id="svgDispatch"[^>]*viewBox="0 0 \d+ (\d+)"', html_text)
        self.assertIsNotNone(m_price, "Missing viewBox on svgPrice")
        self.assertIsNotNone(m_disp, "Missing viewBox on svgDispatch")
        self.assertGreater(int(m_price.group(1)), int(m_disp.group(1)))
        for required_tok in (
            "日前出清基准", "实时出清上限", "倒挂日被动受罚", "layerPowerBars", "layerSocLine",
            "joint_clearing_upper_bound", "rt_upper_bound", "da_causal_baseline",
            "capture_75pct", "capture_50pct", "capture_25pct", "da_realized_baseline",
            "stress_a_passive_inverted", "stress_b_assessment", "betaSlider", "tsDrawer",
        ):
            self.assertIn(required_tok, html_text, f"Missing v3.5 dashboard token {required_tok!r}")
        for removed_tok in ("MILP纠偏日", "Stress A强调用", "da_exec_beta", "scenarios_summary_8"):
            self.assertNotIn(removed_tok, html_text, f"Legacy or deprecated token {removed_tok!r} must be removed")

    def test_spot_dashboard_ui_spec_contract(self) -> None:
        spec_path = SKILL_DIR / "assets" / "spot-dashboard-ui-spec.md"
        self.assertTrue(spec_path.is_file(), f"Missing UI spec: {spec_path}")
        text = spec_path.read_text(encoding="utf-8")
        for forbidden in ("/Users/vamlevord", "/Users/Shared/share", "~"):
            self.assertNotIn(forbidden, text, f"Forbidden token {forbidden!r} found in spot-dashboard-ui-spec.md")
        for required in ("M1-b", "M2-c", "M3-b", "M4-c", "M5-b", "M6-b", "无上限", "5.3", "5.4"):
            self.assertIn(required, text, f"Missing 4-Tab spec section/token {required!r}")


if __name__ == "__main__":
    unittest.main()
