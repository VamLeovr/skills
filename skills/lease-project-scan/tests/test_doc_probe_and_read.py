from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

SCRIPTS_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _runtime  # noqa: E402
import doc_tool  # noqa: E402


def _make_minimal_pdf_bytes(page_texts: list[str], landscape_pages: set[int] | None = None) -> bytes:
    """Build a valid multi-page PDF using Helvetica /Type1 font (ASCII text)."""
    landscape = landscape_pages or set()
    objects: list[bytes] = []

    def add_obj(body: bytes) -> int:
        objects.append(body)
        return len(objects)

    catalog_id = add_obj(b"")  # placeholder 1
    pages_id = add_obj(b"")    # placeholder 2
    font_id = add_obj(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    page_ids: list[int] = []
    for idx, text in enumerate(page_texts, start=1):
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream_data = ("BT /F1 14 Tf 50 500 Td (%s) Tj ET\n" % escaped).encode("latin-1")
        content_id = add_obj(
            b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream_data), stream_data)
        )
        media = b"[0 0 842 595]" if idx in landscape else b"[0 0 595 842]"
        pid = add_obj(
            b"<< /Type /Page /Parent %d 0 R /MediaBox %s /Resources << /Font << /F1 %d 0 R >> >> /Contents %d 0 R >>"
            % (pages_id, media, font_id, content_id)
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
    out.extend(
        b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n"
        % (len(objects) + 1, catalog_id, xref_pos)
    )
    return bytes(out)


def _make_synthetic_pptx(path: Path, slides: list[str]) -> None:
    with zipfile.ZipFile(str(path), "w") as zf:
        zf.writestr("[Content_Types].xml", "<Types/>")
        for idx, text in enumerate(slides, start=1):
            xml = (
                '<?xml version="1.0" encoding="UTF-8"?>'
                '<p:sld xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
                'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                "<p:cSld><p:spTree><p:sp><p:txBody><a:p><a:r><a:t>%s</a:t></a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld>"
                "</p:sld>"
            ) % text
            zf.writestr("ppt/slides/slide%d.xml" % idx, xml)


class TestDocProbeAndRead(unittest.TestCase):
    def test_runtime_probe_and_no_reexec(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.dict(os.environ, {"LPS_CACHE_DIR": td, "LPS_NO_REEXEC": "1"}):
                caps = _runtime.probe_capabilities(use_cache=False)
                self.assertIn("openpyxl", caps)
                self.assertIn("pypdfium2", caps)
                self.assertIn("vision_ocr", caps)
                self.assertIn("ocr", caps)
                self.assertTrue((Path(td) / "runtime.json").is_file())

                caps_cached = _runtime.probe_capabilities(use_cache=True)
                self.assertTrue(caps_cached["cached"])

                with mock.patch("os.execve") as mock_exec:
                    res = _runtime.ensure_runtime(("nonexistent_fake_cap_xyz",))
                    self.assertFalse(res.get("nonexistent_fake_cap_xyz", False))
                    mock_exec.assert_not_called()

    def test_homebrew_reexec_to_working_python(self) -> None:
        hb = Path("/opt/homebrew/bin/python3")
        if not hb.exists():
            self.skipTest("Homebrew python3 not present")
        res = subprocess.run(
            [str(hb), str(SCRIPTS_DIR / "doc_tool.py"), "check-env"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        self.assertEqual(res.returncode, 0, res.stderr)
        data = json.loads(res.stdout)
        self.assertTrue(data["openpyxl"])
        self.assertTrue(data["pypdfium2"])

    def test_ignore_rules_archives_uppercase_and_provenance(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "proj"
            root.mkdir()
            # Ignored dirs at nested depth
            for d in ["_takeaway/run1", "_takeaway_old", "sub/.git", "sub/__pycache__", "sub/node_modules", ".venv", "__MACOSX"]:
                p = root / d
                p.mkdir(parents=True, exist_ok=True)
                (p / "ignored.txt").write_text("nope", encoding="utf-8")
            # Ignored files
            for f in ["~$temp.docx", ".DS_Store", "._hidden.pdf", "Thumbs.db", "desktop.ini", "x.tmp", "y.part"]:
                (root / f).write_text("ignored", encoding="utf-8")

            # Archives
            (root / "bundle.zip").write_bytes(b"PK\x05\x06" + b"\x00" * 18)
            sub = root / "sub"
            sub.mkdir(exist_ok=True)
            (sub / "extra.7z").write_bytes(b"7z")

            # Prior derived
            (root / "PROJECT_HANDOFF_REVIEW.md").write_text("# handoff", encoding="utf-8")
            (root / "重点核验报告_old.md").write_text("# old", encoding="utf-8")

            # Valid files with uppercase extensions & duplicate
            pdf_bytes = _make_minimal_pdf_bytes(
                ["This is page one with more than thirty non whitespace characters for testing.", "hi"]
            )
            (root / "MAIN.PDF").write_bytes(pdf_bytes)
            (sub / "DUP.PDF").write_bytes(pdf_bytes)

            # Unsupported binary
            (root / "grid.wps").write_bytes(b"wps")

            out_dir = Path(td) / "out"
            manifest, _ = doc_tool.run_probe(root, mode="standard", out_dir=out_dir)

            self.assertEqual(manifest["schema_version"], "lps_manifest.v3")
            self.assertEqual(manifest["scope"]["kind"], "dir")
            self.assertEqual(manifest["run"]["executed_modules"], {})
            rel_files = [f["source_file"] for f in manifest["files"]]
            self.assertNotIn("ignored.txt", " ".join(rel_files))
            self.assertNotIn("~$temp.docx", rel_files)
            self.assertNotIn(".DS_Store", rel_files)
            self.assertEqual(len(manifest["archives"]), 2)
            self.assertNotIn("bundle.zip", rel_files)

            by_name = {f["source_file"]: f for f in manifest["files"]}
            self.assertEqual(by_name["MAIN.PDF"]["ext"], ".pdf")
            self.assertEqual(by_name["MAIN.PDF"]["page_count"], 2)
            self.assertEqual(by_name["MAIN.PDF"]["low_text_pages"], [2])
            self.assertEqual(by_name["PROJECT_HANDOFF_REVIEW.md"]["provenance"], "prior_derived")
            self.assertEqual(by_name["重点核验报告_old.md"]["provenance"], "prior_derived")
            self.assertEqual(by_name["MAIN.PDF"]["provenance"], "source")
            self.assertEqual(by_name["grid.wps"]["status"], "unread_no_converter")
            self.assertEqual(len(manifest["duplicate_groups"]), 1)
            self.assertEqual(sorted(manifest["duplicate_groups"][0]["files"]), ["MAIN.PDF", "sub/DUP.PDF"])

    def test_public_dir_guard_symlink_and_single_file_mode(self) -> None:
        downloads = Path.home() / "Downloads"
        if downloads.exists():
            with self.assertRaises(PermissionError):
                doc_tool.run_probe(downloads)

        with tempfile.TemporaryDirectory() as td:
            if downloads.exists():
                sym = Path(td) / "dl_link"
                sym.symlink_to(downloads)
                with self.assertRaises(PermissionError):
                    doc_tool.run_probe(sym)

            # Single file inside a forbidden directory (mocked to avoid writing to real ~/Downloads)
            fake_dl = Path(td) / "FakeDownloads"
            fake_dl.mkdir()
            single_pdf = fake_dl / "single_doc.pdf"
            single_pdf.write_bytes(_make_minimal_pdf_bytes(["Single file mode test content exceeding thirty characters easily."]))

            orig_forbidden = doc_tool._forbidden_dir_realpaths()
            patched = set(orig_forbidden)
            patched.add(os.path.realpath(str(fake_dl)))
            with mock.patch.object(doc_tool, "_forbidden_dir_realpaths", return_value=patched):
                with self.assertRaises(PermissionError):
                    doc_tool.run_probe(fake_dl)

                out_dir = Path(td) / "out_single"
                manifest, _ = doc_tool.run_probe(single_pdf, mode="standard", out_dir=out_dir)
                self.assertEqual(manifest["scope"]["kind"], "file")
                self.assertEqual(manifest["run"]["skipped_reason"], "out_of_scope_single_file")
                self.assertEqual(len(manifest["files"]), 1)
                self.assertEqual(manifest["files"][0]["source_file"], "single_doc.pdf")

    def test_multi_project_and_subproject_shared(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "multi_root"
            root.mkdir()
            (root / "PROJECT_HANDOFF_REVIEW.md").write_text("# review", encoding="utf-8")
            (root / "共享开发协议.txt").write_text("shared agreement", encoding="utf-8")

            p1 = root / "甲项目200MW储能"
            p2 = root / "乙项目100MW储能"
            p1.mkdir()
            p2.mkdir()
            (p1 / "01 备案证.txt").write_text("filing A", encoding="utf-8")
            (p1 / "02 接入批复.txt").write_text("grid A", encoding="utf-8")
            (p2 / "01 备案证.txt").write_text("filing B", encoding="utf-8")
            (p2 / "02 可研报告.txt").write_text("feas B", encoding="utf-8")

            out1 = Path(td) / "out1"
            m1, _ = doc_tool.run_probe(root, mode="standard", out_dir=out1)
            self.assertTrue(m1["multi_project_detected"])
            self.assertEqual(m1["subprojects"], ["乙项目100MW储能", "甲项目200MW储能"])

            out2 = Path(td) / "out2"
            m2, _ = doc_tool.run_probe(root, mode="standard", subproject="甲项目200MW储能", out_dir=out2)
            self.assertEqual(m2["scope"]["kind"], "subproject")
            self.assertEqual(m2["scope"]["base"], os.path.realpath(str(root)))
            by_sf = {f["source_file"]: f for f in m2["files"]}
            self.assertIn("甲项目200MW储能/01 备案证.txt", by_sf)
            self.assertNotIn("乙项目100MW储能/01 备案证.txt", by_sf)
            self.assertTrue(by_sf["共享开发协议.txt"]["shared"])
            self.assertEqual(by_sf["共享开发协议.txt"]["shared_with"], ["乙项目100MW储能", "甲项目200MW储能"])
            self.assertEqual(by_sf["PROJECT_HANDOFF_REVIEW.md"]["provenance"], "prior_derived")

    def test_category_dirs_not_false_positive_multi_project(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "single_proj"
            (root / "项目主体资质文件").mkdir(parents=True)
            (root / "项目用地审批").mkdir(parents=True)
            (root / "项目主体资质文件" / "营业执照.txt").write_text("lic", encoding="utf-8")
            (root / "项目用地审批" / "选址意见.txt").write_text("land", encoding="utf-8")
            m, _ = doc_tool.run_probe(root, out_dir=Path(td) / "out")
            self.assertFalse(m["multi_project_detected"])

    def test_manifest_summary_line_limit_and_ranges(self) -> None:
        self.assertEqual(doc_tool.compress_page_ranges([1, 2, 3, 5, 8, 9, 10]), "p.1-3, 5, 8-10")
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "big_proj"
            root.mkdir()
            for i in range(180):
                (root / ("doc_%03d.txt" % i)).write_text("data %d" % i, encoding="utf-8")
            out_dir = Path(td) / "out"
            doc_tool.run_probe(root, out_dir=out_dir)
            summary_lines = (out_dir / "manifest_summary.md").read_text(encoding="utf-8").splitlines()
            self.assertLessEqual(len(summary_lines), 150)

    def test_read_render_ocr_and_mark_read(self) -> None:
        import docx  # type: ignore
        import openpyxl  # type: ignore
        from PIL import Image, ImageDraw  # type: ignore

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            # PDF
            pdf_path = root / "sample.pdf"
            pdf_path.write_bytes(
                _make_minimal_pdf_bytes(
                    [
                        "Page one has sufficient readable ASCII text for testing read.",
                        "x",
                        "Page three landscape text exceeding thirty non whitespace characters.",
                    ],
                    landscape_pages={3},
                )
            )
            txt_pdf = doc_tool.read_document(pdf_path, pages_spec="1,3")
            self.assertIn("[Page 1]", txt_pdf)
            self.assertIn("Page one", txt_pdf)
            self.assertIn("[Page 3]", txt_pdf)
            self.assertNotIn("[Page 2]", txt_pdf)

            # XLSX
            xlsx_path = root / "calc.xlsx"
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "Revenue"
            ws.append(["Node", "Price"])
            ws.append(["Canghai", 350.5])
            wb.save(str(xlsx_path))
            txt_xlsx = doc_tool.read_document(xlsx_path)
            self.assertIn("[Page 1] Sheet: Revenue", txt_xlsx)
            self.assertIn("350.5", txt_xlsx)

            # DOCX
            docx_path = root / "memo.docx"
            d = docx.Document()
            d.add_paragraph("Approval number 2026-001")
            d.save(str(docx_path))
            txt_docx = doc_tool.read_document(docx_path)
            self.assertIn("[Page 1]", txt_docx)
            self.assertIn("2026-001", txt_docx)

            # PPTX
            pptx_path = root / "deck.pptx"
            _make_synthetic_pptx(pptx_path, ["Slide One Title", "Slide Two Details"])
            txt_pptx = doc_tool.read_document(pptx_path, pages_spec="2")
            self.assertIn("[Page 2]", txt_pptx)
            self.assertIn("Slide Two Details", txt_pptx)

            # Render
            render_dir = root / "renders"
            rendered = doc_tool.render_document(pdf_path, render_dir, pages_spec="1,3", dpi=180)
            self.assertEqual(len(rendered), 2)
            for p in rendered:
                self.assertTrue(Path(p).is_file())
            with Image.open(rendered[1]) as im:
                self.assertGreater(im.width, im.height)  # landscape page 3 preserved

            # OCR on synthetic image + PDF
            img_path = root / "ocr_test.png"
            im = Image.new("RGB", (600, 160), "white")
            draw = ImageDraw.Draw(im)
            draw.text((30, 50), "220kV SUBSTATION APPROVAL 2026", fill="black")
            im.save(str(img_path))
            ocr_img_rows = doc_tool.ocr_document(img_path)
            self.assertEqual(len(ocr_img_rows), 1)
            self.assertEqual(ocr_img_rows[0]["page"], 1)
            self.assertIsNone(ocr_img_rows[0]["error"])
            self.assertIn("220", ocr_img_rows[0]["text"])

            ocr_pdf_rows = doc_tool.ocr_document(pdf_path, pages_spec="1,3")
            self.assertEqual([r["page"] for r in ocr_pdf_rows], [1, 3])
            self.assertIsNone(ocr_pdf_rows[0]["error"])
            self.assertIn("Page", ocr_pdf_rows[0]["text"])

            # Probe + mark-read + --out / --out-dir CLI alias
            proj_dir = root / "proj_mark"
            proj_dir.mkdir()
            (proj_dir / "sample.pdf").write_bytes(pdf_path.read_bytes())
            run_dir = root / "run_out"
            rc = doc_tool.main(["--no-reexec", "probe", "--input", str(proj_dir), "--out", str(run_dir)])
            self.assertEqual(rc, 0)
            m = json.loads((run_dir / "file_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(m["scope"]["kind"], "dir")
            self.assertEqual(m["run"]["executed_modules"], {})
            self.assertEqual(m["run"]["coverage"]["low_text_pages_total"], 1)
            self.assertEqual(m["run"]["coverage"]["unread_low_text_pages_count"], 1)
            self.assertEqual(
                m["run"]["coverage"]["unread_low_text_pages"],
                [{"source_file": "sample.pdf", "pages": [2]}],
            )

            cov_after = doc_tool.mark_read(run_dir, "sample.pdf", "2")
            self.assertEqual(cov_after["read_pages"], 1)
            self.assertEqual(cov_after["unread_low_text_pages_count"], 0)
            self.assertEqual(cov_after["unread_low_text_pages"], [])

            run_dir_alias = root / "run_out_alias"
            rc2 = doc_tool.main(["--no-reexec", "probe", "--input", str(proj_dir), "--out-dir", str(run_dir_alias)])
            self.assertEqual(rc2, 0)
            self.assertTrue((run_dir_alias / "file_manifest.json").is_file())


if __name__ == "__main__":
    unittest.main()
