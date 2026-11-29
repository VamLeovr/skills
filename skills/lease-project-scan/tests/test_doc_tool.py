from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = SKILL_DIR / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import doc_tool  # noqa: E402


def _make_pdf_bytes(page_texts: list[str]) -> bytes:
    """Build a minimal valid multi-page PDF with ASCII Helvetica text."""
    objects: list[bytes] = []

    def add_obj(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    catalog_id = add_obj(b"")
    pages_id = add_obj(b"")
    font_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids: list[int] = []
    for text in page_texts:
        esc = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = ("BT /F1 14 Tf 50 500 Td (%s) Tj ET\n" % esc).encode("latin-1")
        cid = add_obj(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
        pid = add_obj(
            b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 595 842] "
            b"/Resources << /Font << /F1 %d 0 R >> >> /Contents %d 0 R >>"
            % (pages_id, font_id, cid)
        )
        page_ids.append(pid)
    kids = " ".join("%d 0 R" % pid for pid in page_ids).encode("ascii")
    objects[pages_id - 1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, len(page_ids))
    objects[catalog_id - 1] = b"<< /Type /Catalog /Pages %d 0 R >>" % pages_id

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for idx, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out.extend(b"%d 0 obj\n%s\nendobj\n" % (idx, body))
    xref_pos = len(out)
    out.extend(b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1))
    for off in offsets[1:]:
        out.extend(b"%010d 00000 n \n" % off)
    out.extend(b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objects) + 1, catalog_id, xref_pos))
    return bytes(out)


class TestDocToolV34(unittest.TestCase):
    def test_category_dirs_with_multi_pillars_not_multi_project(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "single_proj"
            cat_files = {
                "1、承租人--测试主体": ["营业执照.txt", "EPC合同.txt", "财务报表.txt"],
                "2、担保人 测试丙": ["征信报告.txt", "协议.txt"],
                "3、担保人--测试乙": ["章程.txt", "融资协议.txt"],
                "4、EPC：测试总包": ["合同.txt", "可研测算.txt"],
                "6、项目资料": ["备案证.txt", "接入批复.txt", "可研报告.txt"],
            }
            for folder, files in cat_files.items():
                p = root / folder
                p.mkdir(parents=True)
                for fname in files:
                    (p / fname).write_text("stub", encoding="utf-8")

            m, _ = doc_tool.run_probe(root, out_dir=Path(td) / "out_single")
            self.assertFalse(m["multi_project_detected"])
            self.assertEqual(m["subprojects"], [])

            # Non-category subprojects with >=2 pillars (even without MW in folder name) must still trigger
            multi_root = Path(td) / "multi_proj"
            for sub, files in (
                ("北区电站", ["备案证.txt", "接入报告.txt"]),
                ("南区电站", ["核准批复.txt", "可研报告.txt"]),
            ):
                sp = multi_root / sub
                sp.mkdir(parents=True)
                for fname in files:
                    (sp / fname).write_text("stub", encoding="utf-8")
            m2, _ = doc_tool.run_probe(multi_root, out_dir=Path(td) / "out_multi")
            self.assertTrue(m2["multi_project_detected"])
            self.assertEqual(m2["subprojects"], ["北区电站", "南区电站"])

    def test_prior_derived_patterns_and_zero_false_positives(self) -> None:
        derived_names = [
            "普通业务尽职调查报告.docx",
            "测试项目尽职调查报告_v2.pdf",
            "项目调查报告（精简版）.docx",
            "评审会汇报.docx",
            "某项目评审会汇报.pptx",
            "项目核验报告.md",
            "财务核验结果.xlsx",
            "设备清单_造价整理.xlsx",
            "升压站造价整理.xls",
        ]
        source_names = [
            "可行性研究报告.pdf",
            "设备材料清册.pdf",
            "接入系统报告.pdf",
            "EPC合同.pdf",
            "审计报告.pdf",
            "征信报告.pdf",
            "政府批复.pdf",
            "2025年度电力市场年报.pdf",
            "主接线设计图纸.pdf",
        ]
        for name in derived_names:
            self.assertEqual(doc_tool.classify_provenance(name), "prior_derived", name)
        for name in source_names:
            self.assertEqual(doc_tool.classify_provenance(name), "source", name)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "prov_proj"
            root.mkdir()
            for name in derived_names + source_names:
                (root / name).write_text("stub", encoding="utf-8")
            m, _ = doc_tool.run_probe(root, out_dir=Path(td) / "out")
            by_name = {f["source_file"]: f["provenance"] for f in m["files"]}
            for name in derived_names:
                self.assertEqual(by_name[name], "prior_derived")
            for name in source_names:
                self.assertEqual(by_name[name], "source")

    def test_generic_dir_slug_uses_safe_parent_name(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            parent = Path(td) / "测试公司项目"
            target = parent / "[项目材料]"
            target.mkdir(parents=True)
            (target / "备案证.txt").write_text("filing", encoding="utf-8")
            m, _ = doc_tool.run_probe(target, out_dir=Path(td) / "out_generic")
            self.assertEqual(m["scope"]["slug"], "测试公司项目_项目材料")

            # Forbidden parent directory must not leak into slug
            fake_dl = Path(td) / "FakeDownloads"
            gen_under_dl = fake_dl / "资料清单"
            gen_under_dl.mkdir(parents=True)
            (gen_under_dl / "备案证.txt").write_text("filing", encoding="utf-8")
            patched = set(doc_tool._forbidden_dir_realpaths()) | {str(fake_dl.resolve()), str(fake_dl)}
            with mock.patch.object(doc_tool, "_forbidden_dir_realpaths", return_value=patched):
                m2, _ = doc_tool.run_probe(gen_under_dl, out_dir=Path(td) / "out_dl")
            self.assertEqual(m2["scope"]["slug"], "资料清单")

    def test_duplicate_sha256_unread_low_text_dedup_and_mark_read(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "dup_proj"
            (root / "copy").mkdir(parents=True)
            pdf_bytes = _make_pdf_bytes([
                "Page one has plenty of readable ASCII text beyond thirty characters.",
                "a",
                "b",
            ])
            (root / "a_doc.pdf").write_bytes(pdf_bytes)
            (root / "copy" / "b_doc.pdf").write_bytes(pdf_bytes)

            run_dir = Path(td) / "run_out"
            m, _ = doc_tool.run_probe(root, out_dir=run_dir)
            cov = m["run"]["coverage"]
            self.assertEqual(cov["low_text_pages_total"], 4)
            self.assertEqual(cov["unread_low_text_pages_count"], 2)
            self.assertEqual(len(cov["unread_low_text_pages"]), 2)
            self.assertNotIn("duplicate_of_counted", cov["unread_low_text_pages"][0])
            self.assertTrue(cov["unread_low_text_pages"][1]["duplicate_of_counted"])
            self.assertEqual(cov["unread_low_text_pages"][1]["pages"], [2, 3])
            for rec in m["files"]:
                self.assertEqual(rec["unread_low_text_pages"], [2, 3])

            cov_p2 = doc_tool.mark_read(run_dir, "a_doc.pdf", "2")
            self.assertEqual(cov_p2["unread_low_text_pages_count"], 1)
            cov_all = doc_tool.mark_read(run_dir, "a_doc.pdf", "3")
            self.assertEqual(cov_all["unread_low_text_pages_count"], 0)
            self.assertEqual(cov_all["unread_low_text_pages"], [])
            # Duplicate file record retains its untouched unread_low_text_pages array
            m_after = json.loads((run_dir / "file_manifest.json").read_text(encoding="utf-8"))
            b_rec = next(f for f in m_after["files"] if f["source_file"] == "copy/b_doc.pdf")
            self.assertEqual(b_rec["unread_low_text_pages"], [2, 3])

    def test_record_executed_module_api_cli_and_render_help(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "mod_proj"
            root.mkdir()
            (root / "备案证.txt").write_text("filing", encoding="utf-8")
            run_dir = Path(td) / "run_out"
            doc_tool.run_probe(root, out_dir=run_dir)

            mods = doc_tool.record_executed_module(run_dir, "grid_access", "ready")
            self.assertEqual(mods["grid_access"]["status"], "ready")
            with mock.patch.dict(os.environ, {}, clear=False):
                rc = doc_tool.main([
                    "--no-reexec",
                    "record-module",
                    "--run",
                    str(run_dir),
                    "--module",
                    "credit",
                    "--status",
                    "skipped",
                    "--reason",
                    "missing_reports",
                ])
            self.assertEqual(rc, 0)
            manifest = json.loads((run_dir / "file_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["run"]["executed_modules"]["grid_access"]["status"], "ready")
            self.assertEqual(manifest["run"]["executed_modules"]["credit"]["status"], "skipped")
            self.assertEqual(manifest["run"]["executed_modules"]["credit"]["reason"], "missing_reports")

        help_res = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / "doc_tool.py"), "--no-reexec", "render", "--help"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(help_res.returncode, 0, help_res.stderr)
        self.assertIn("_work/visual_check", help_res.stdout)


if __name__ == "__main__":
    unittest.main()
