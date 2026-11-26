from __future__ import annotations

import csv
import subprocess
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "scan_packages.py"


class ScanPackagesCLITest(unittest.TestCase):
    def test_scans_directories_that_contain_pdfs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "bills"
            (root / "meter-a").mkdir(parents=True)
            (root / "meter-b" / "2025").mkdir(parents=True)
            (root / "empty-folder").mkdir(parents=True)
            (root / "meter-a" / "202501.pdf").write_bytes(b"%PDF-1.4\n")
            (root / "meter-a" / "202502.PDF").write_bytes(b"%PDF-1.4\n")
            (root / "meter-b" / "2025" / "jan.pdf").write_bytes(b"%PDF-1.4\n")
            output = Path(tmp) / "manifest.csv"

            subprocess.run(
                ["python3", str(SCRIPT), str(root), "--output", str(output)],
                check=True,
            )

            with output.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))

        self.assertEqual(2, len(rows))
        self.assertEqual(["meter-a", "2025"], [row["folder_name"] for row in rows])
        self.assertEqual(["2", "1"], [row["pdf_count"] for row in rows])
        self.assertEqual(["directory", "directory"], [row["input_kind"] for row in rows])

    def test_pdf_input_uses_parent_folder_as_package(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "meter-c"
            folder.mkdir(parents=True)
            pdf = folder / "bill.pdf"
            pdf.write_bytes(b"%PDF-1.4\n")
            output = Path(tmp) / "single.csv"

            subprocess.run(
                ["python3", str(SCRIPT), str(pdf), "--output", str(output)],
                check=True,
            )

            with output.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))

        self.assertEqual(1, len(rows))
        self.assertEqual("meter-c", rows[0]["folder_name"])
        self.assertEqual("1", rows[0]["pdf_count"])
        self.assertEqual("pdf", rows[0]["input_kind"])

    def test_scans_directories_that_contain_images(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "bills"
            (root / "meter-images").mkdir(parents=True)
            (root / "meter-images" / "202501.jpg").write_bytes(b"fake-jpg")
            (root / "meter-images" / "202502.png").write_bytes(b"fake-png")
            (root / "meter-images" / "ignore.txt").write_text("ignore", encoding="utf-8")
            output = Path(tmp) / "images.csv"

            subprocess.run(
                ["python3", str(SCRIPT), str(root), "--output", str(output)],
                check=True,
            )

            with output.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))

        self.assertEqual(1, len(rows))
        self.assertEqual("meter-images", rows[0]["folder_name"])
        self.assertEqual("2", rows[0]["pdf_count"])
        self.assertEqual("directory", rows[0]["input_kind"])

    def test_scans_directories_that_contain_mixed_pdf_and_images(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "bills"
            (root / "meter-mixed").mkdir(parents=True)
            (root / "meter-mixed" / "jan.pdf").write_bytes(b"%PDF-1.4\n")
            (root / "meter-mixed" / "feb.jpg").write_bytes(b"fake-jpg")
            output = Path(tmp) / "mixed.csv"

            subprocess.run(
                ["python3", str(SCRIPT), str(root), "--output", str(output)],
                check=True,
            )

            with output.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))

        self.assertEqual(1, len(rows))
        self.assertEqual("meter-mixed", rows[0]["folder_name"])
        self.assertEqual("2", rows[0]["pdf_count"])
        self.assertEqual("directory", rows[0]["input_kind"])


if __name__ == "__main__":
    unittest.main()
