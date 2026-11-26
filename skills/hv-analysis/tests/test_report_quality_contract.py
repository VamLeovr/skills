import unittest
import importlib.util
import sys
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
MD_TO_PDF = SKILL_DIR / "scripts" / "md_to_pdf.py"
REPORT_LINT = SKILL_DIR / "scripts" / "report_lint.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


def load_report_lint():
    spec = importlib.util.spec_from_file_location("report_lint", REPORT_LINT)
    module = importlib.util.module_from_spec(spec)
    sys.modules["report_lint"] = module
    spec.loader.exec_module(module)
    return module


class PdfCssContractTest(unittest.TestCase):
    def _script_text(self) -> str:
        return MD_TO_PDF.read_text(encoding="utf-8")

    def test_pdf_css_styles_heuristic_cards(self):
        text = self._script_text()

        required_selectors = [
            ".heuristic-card",
            ".heuristic-label",
            ".heuristic-body",
            ".heuristic-judgment",
            ".heuristic-market",
            ".heuristic-counter",
            ".heuristic-practical",
        ]

        missing = [selector for selector in required_selectors if selector not in text]
        self.assertEqual([], missing)

    def test_pdf_css_styles_term_cross_references(self):
        text = self._script_text()

        required_selectors = [
            ".term-xref",
            ".term-xref sup",
        ]

        missing = [selector for selector in required_selectors if selector not in text]
        self.assertEqual([], missing)


class ReportLintContractTest(unittest.TestCase):
    def test_report_lint_rejects_known_bad_cpo_patterns(self):
        report_lint = load_report_lint()

        errors = report_lint.lint_text(
            (FIXTURES / "bad_cpo_quality.md").read_text(encoding="utf-8"),
            required_terms=["SerDes", "DSP", "EML/硅光光芯片"],
        )
        joined = "\n".join(errors)

        self.assertIn("HVQ001", joined)
        self.assertIn("HVH001", joined)
        self.assertIn("HVT001", joined)
        self.assertIn("HVR001", joined)

    def test_report_lint_accepts_good_cpo_quality_contract(self):
        report_lint = load_report_lint()

        errors = report_lint.lint_text(
            (FIXTURES / "good_cpo_quality.md").read_text(encoding="utf-8"),
            required_terms=["SerDes", "DSP", "EML/硅光光芯片"],
        )

        self.assertEqual([], errors)


if __name__ == "__main__":
    unittest.main()
