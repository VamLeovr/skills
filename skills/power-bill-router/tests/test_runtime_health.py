from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "runtime_health.py"


def load_module():
    spec = importlib.util.spec_from_file_location("runtime_health", SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module from {SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class RuntimeHealthTest(unittest.TestCase):
    def test_required_dependencies_are_listed(self) -> None:
        module = load_module()

        self.assertEqual(
            ("PIL", "rapidocr_onnxruntime", "pypdfium2"),
            module.REQUIRED_DEPENDENCIES,
        )

    def test_check_runtime_dependencies_reports_all_modules(self) -> None:
        module = load_module()

        result = module.check_runtime_dependencies()

        self.assertEqual(
            set(module.REQUIRED_DEPENDENCIES),
            set(result.keys()),
        )
        self.assertTrue(all(isinstance(value, bool) for value in result.values()))


if __name__ == "__main__":
    unittest.main()
