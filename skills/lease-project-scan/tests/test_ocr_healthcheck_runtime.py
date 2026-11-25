import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
HEALTHCHECK = SKILL_DIR / "scripts" / "ocr_healthcheck.py"


def load_healthcheck_module():
    spec = importlib.util.spec_from_file_location("lease_project_ocr_healthcheck", HEALTHCHECK)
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


class OcrHealthcheckRuntimeTest(unittest.TestCase):
    def test_full_healthcheck_marks_document_vision_unavailable_when_cli_smoke_fails(self):
        module = load_healthcheck_module()
        with tempfile.TemporaryDirectory() as tmp:
            docvision = Path(tmp) / "document-vision"
            cli = docvision / "scripts" / "run_document_vision_foundation.py"
            cli.parent.mkdir(parents=True)
            cli.write_text(
                "import sys\nsys.stderr.write(\"ModuleNotFoundError: No module named 'numpy'\\n\")\nsys.exit(1)\n",
                encoding="utf-8",
            )

            registry = module.build_registry(mode="full", document_vision_dir=docvision)

        route = registry["routes"]["document_vision"]
        self.assertFalse(route["available"])
        self.assertEqual(route["last_probe_status"], "failed")
        self.assertEqual(route["failure_reason"], "dependency_missing:numpy")
        self.assertEqual(route["command_or_entrypoint"], str(cli))

    def test_model_vision_requires_explicit_adapter_declaration(self):
        module = load_healthcheck_module()

        registry = module.build_registry(mode="full", model_vision_entrypoint="")

        route = registry["routes"]["model_vision"]
        self.assertFalse(route["available"])
        self.assertEqual(route["last_probe_status"], "unconfigured")
        self.assertEqual(route["failure_reason"], "model_vision_unconfigured")
        self.assertEqual(route["command_or_entrypoint"], "")

    def test_cli_full_mode_writes_registry_history_and_latest_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            registry_path = tmp_path / "ocr_capability_registry.json"
            history_dir = tmp_path / "healthcheck-history"
            latest_report = tmp_path / "healthcheck-latest.md"

            result = run_script(
                HEALTHCHECK,
                "--mode",
                "full",
                "--write",
                str(registry_path),
                "--history-dir",
                str(history_dir),
                "--latest-report",
                str(latest_report),
                "--print-json",
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(registry_path.exists())
            self.assertTrue(latest_report.exists())
            self.assertTrue(list(history_dir.glob("*.json")))

            registry = json.loads(registry_path.read_text(encoding="utf-8"))
            latest = latest_report.read_text(encoding="utf-8")
            self.assertEqual(registry["registry_schema_version"], 1)
            self.assertIn("quick_available", registry["routes"]["document_vision"])
            self.assertIn("# OCR 本地能力巡检", latest)
            self.assertIn("## 对 lease-project-scan 的影响", latest)

    def test_cli_quick_mode_reports_stale_or_missing_registry(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            missing_registry = tmp_path / "missing_registry.json"

            result = run_script(
                HEALTHCHECK,
                "--mode",
                "quick",
                "--registry",
                str(missing_registry),
                "--print-json",
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            payload = json.loads(result.stdout)
            self.assertEqual(payload["quick_probe"]["status"], "missing_registry")
            self.assertEqual(payload["registry_cache_status"], "missing")


if __name__ == "__main__":
    unittest.main()
