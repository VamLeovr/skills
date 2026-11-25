import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]


class RuntimeIntegrityTest(unittest.TestCase):
    def test_required_runtime_files_are_present(self):
        required_paths = [
            "scripts/benchmark_runner.py",
            "scripts/grid_access_c1.py",
            "scripts/policy_runner.py",
            "scripts/report_fusion.py",
            "scripts/runtime_scheduler.py",
            "tests/test_policy_benchmark_runtime.py",
            "tests/test_grid_access_c1_runtime.py",
            "tests/test_report_fusion_runtime.py",
            "tests/test_runtime_scheduler.py",
        ]

        missing_paths = [
            relative_path
            for relative_path in required_paths
            if not (SKILL_DIR / relative_path).exists()
        ]

        self.assertEqual(missing_paths, [])

    def test_ocr_scan_tiny_skill_wraps_shared_healthcheck_module(self):
        skill_dir = SKILL_DIR.parent / "ocr-scan"
        skill_file = skill_dir / "SKILL.md"

        self.assertTrue(skill_file.exists())
        skill = skill_file.read_text(encoding="utf-8")
        for required_text in [
            "ocr-scan",
            "scripts/ocr_healthcheck.py",
            "--mode full",
            "--mode quick",
            "/Users/vamlevord/.codex/ocr/ocr_capability_registry.json",
            "healthcheck-latest.md",
        ]:
            self.assertIn(required_text, skill)

    def test_scheduled_scan_script_reuses_full_healthcheck_entrypoint(self):
        script = SKILL_DIR / "scripts" / "ocr_scheduled_scan.sh"

        self.assertTrue(script.exists())
        text = script.read_text(encoding="utf-8")
        for required_text in [
            "ocr_healthcheck.py",
            "--mode full",
            "--write",
            "ocr_capability_registry.json",
            "--history-dir",
            "healthcheck-history",
            "--latest-report",
            "healthcheck-latest.md",
            "--print-json",
        ]:
            self.assertIn(required_text, text)


if __name__ == "__main__":
    unittest.main()
