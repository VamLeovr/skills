import importlib.util
import sys
import unittest
from pathlib import Path
from unittest import mock


SKILL_DIR = Path(__file__).resolve().parents[1]
MD_TO_PDF = SKILL_DIR / "scripts" / "md_to_pdf.py"
PDF_PIPELINE_DIR = SKILL_DIR / "scripts" / "pdf_pipeline"


def load_md_to_pdf():
    spec = importlib.util.spec_from_file_location("md_to_pdf_rollback", MD_TO_PDF)
    module = importlib.util.module_from_spec(spec)
    sys.modules["md_to_pdf_rollback"] = module
    spec.loader.exec_module(module)
    return module


class PdfPipelineRollbackTest(unittest.TestCase):
    def script_text(self):
        return MD_TO_PDF.read_text(encoding="utf-8")

    def test_formal_pipeline_imports_and_publish_helpers_are_removed(self):
        text = self.script_text()

        forbidden = [
            "pdf_pipeline",
            "detect_renderers_module",
            "verify_pdf_module",
            "render_with_latex_module",
            "render_with_libreoffice_module",
            "render_with_pages_module",
            "render_pdf_with_pipeline",
            "publish_final_pdf",
            "正式 PDF",
            "Formal PDF",
        ]

        missing = [token for token in forbidden if token in text]
        self.assertEqual([], missing)

    def test_legacy_export_path_is_active(self):
        text = self.script_text()

        required = [
            "from weasyprint import HTML",
            "HTML(string=html",
            "browser_export_pdf(html_path, args.output)",
            "PDF 导出失败",
            "WeasyPrint 导出失败",
        ]

        missing = [token for token in required if token not in text]
        self.assertEqual([], missing)

    def test_pipeline_directory_is_removed(self):
        self.assertFalse(PDF_PIPELINE_DIR.exists())

    def test_md_to_html_uses_pandoc_when_markdown_package_missing(self):
        module = load_md_to_pdf()

        fake_html = "<h1>标题</h1><p>正文</p>"
        with mock.patch.object(module, "markdown", None):
            with mock.patch.object(module.subprocess, "run") as run:
                run.return_value = mock.Mock(returncode=0, stdout=fake_html, stderr="")
                html = module.md_to_html("# 标题\n\n正文", title="横纵分析报告", meta_line="", author="鸡毛大人")

        self.assertIn("正文", html)
        self.assertIn("标题", html)

    def test_strip_yaml_frontmatter_removes_leading_yaml_block(self):
        module = load_md_to_pdf()

        md = "---\ntitle: 测试\n---\n\n# 正文标题\n\n正文"

        self.assertEqual("# 正文标题\n\n正文", module.strip_yaml_frontmatter(md))

    def test_strip_yaml_frontmatter_leaves_plain_markdown_unchanged(self):
        module = load_md_to_pdf()

        md = "# 正文标题\n\n正文"

        self.assertEqual(md, module.strip_yaml_frontmatter(md))


if __name__ == "__main__":
    unittest.main()
