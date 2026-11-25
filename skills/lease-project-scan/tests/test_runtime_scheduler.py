import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
SCHEDULER = SKILL_DIR / "scripts" / "runtime_scheduler.py"


def run_script(script: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(SKILL_DIR),
        text=True,
        capture_output=True,
        check=False,
    )


class RuntimeSchedulerTest(unittest.TestCase):
    def test_scheduler_initializes_module_budgets_and_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"

            result = run_script(SCHEDULER, "--run", str(run_dir), "--mode", "standard", "--init")

            self.assertEqual(result.returncode, 0, result.stderr)
            status = json.loads((run_dir / "run_status.json").read_text(encoding="utf-8"))
            self.assertEqual(status["run_mode"], "standard")
            self.assertEqual(status["runtime_scheduler"]["status"], "initialized")
            modules = status["runtime_scheduler"]["modules"]
            for name in ["preflight", "ocr_execution", "policy", "benchmark", "grid_access_c1", "report_fusion"]:
                self.assertIn(name, modules)
                self.assertIn("budget_seconds", modules[name])
                self.assertEqual(modules[name]["status"], "pending")
            self.assertGreater(status["runtime_scheduler"]["total_budget_seconds"], 0)

    def test_scheduler_records_module_completion_and_budget_exhaustion_partial_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            init = run_script(SCHEDULER, "--run", str(run_dir), "--mode", "standard", "--init")
            self.assertEqual(init.returncode, 0, init.stderr)

            done = run_script(
                SCHEDULER,
                "--run",
                str(run_dir),
                "--module",
                "preflight",
                "--status",
                "completed",
                "--duration-seconds",
                "12.5",
            )
            exhausted = run_script(
                SCHEDULER,
                "--run",
                str(run_dir),
                "--module",
                "policy",
                "--status",
                "skipped_budget",
                "--duration-seconds",
                "181",
                "--partial-reason",
                "policy budget exhausted before official source scan completed",
            )

            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(exhausted.returncode, 0, exhausted.stderr)
            status = json.loads((run_dir / "run_status.json").read_text(encoding="utf-8"))
            self.assertEqual(status["runtime_scheduler"]["modules"]["preflight"]["status"], "completed")
            self.assertEqual(status["runtime_scheduler"]["modules"]["preflight"]["duration_seconds"], 12.5)
            self.assertEqual(status["runtime_scheduler"]["modules"]["policy"]["status"], "skipped_budget")
            self.assertEqual(status["report_stage_recommendation"], "partial_final")
            self.assertIn("policy budget exhausted", status["partial_reasons"][0])
            self.assertEqual(status["runtime_scheduler"]["unfinished_modules"][0]["module"], "policy")


if __name__ == "__main__":
    unittest.main()
