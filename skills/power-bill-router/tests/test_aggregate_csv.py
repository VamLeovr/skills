from __future__ import annotations

import csv
import subprocess
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "aggregate_csv.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures"


class AggregateCSVCLITest(unittest.TestCase):
    def test_generates_folder_level_and_master_csv_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            subprocess.run(
                [
                    "python3",
                    str(SCRIPT),
                    "--raw",
                    str(FIXTURES / "raw_rows_sample.csv"),
                    "--skipped",
                    str(FIXTURES / "skipped_rows_sample.csv"),
                    "--output-dir",
                    str(out_dir),
                ],
                check=True,
            )

            alpha_monthly = out_dir / "alpha-meter" / "monthly_table.csv"
            alpha_trace = out_dir / "alpha-meter" / "monthly_aggregation_trace.csv"
            alpha_skipped = out_dir / "alpha-meter" / "skipped_files.csv"
            master_summary = out_dir / "master_summary.csv"
            master_trace = out_dir / "master_aggregation_trace.csv"

            self.assertTrue(alpha_monthly.exists())
            self.assertTrue(alpha_trace.exists())
            self.assertTrue(alpha_skipped.exists())
            self.assertTrue(master_summary.exists())
            self.assertTrue(master_trace.exists())

            with alpha_monthly.open(newline="", encoding="utf-8") as handle:
                alpha_rows = list(csv.DictReader(handle))
            with master_summary.open(newline="", encoding="utf-8") as handle:
                master_rows = list(csv.DictReader(handle))
            with master_trace.open(newline="", encoding="utf-8") as handle:
                master_trace_header = next(csv.reader(handle))
            with alpha_skipped.open(newline="", encoding="utf-8") as handle:
                skipped_rows = list(csv.DictReader(handle))

        self.assertEqual(3, len(alpha_rows))
        self.assertEqual("'2025-01", alpha_rows[0]["月份"])
        self.assertEqual("250", alpha_rows[0]["总电费"])
        self.assertEqual("120", alpha_rows[0]["总电量"])
        self.assertEqual("25", alpha_rows[0]["峰段电量"])
        self.assertEqual("1.12", alpha_rows[0]["峰段电价"])
        self.assertEqual("45", alpha_rows[0]["平段电量"])
        self.assertEqual("0.555556", alpha_rows[0]["平段电价"])
        self.assertEqual("40", alpha_rows[0]["谷段电量"])
        self.assertEqual("0.225", alpha_rows[0]["谷段电价"])
        self.assertEqual("10", alpha_rows[0]["深谷电量"])
        self.assertEqual("0.075", alpha_rows[0]["深谷电价"])
        self.assertEqual("合计", alpha_rows[-1]["月份"])
        self.assertEqual("=SUM(B2:B3)", alpha_rows[-1]["总电费"])
        self.assertEqual("=SUM(C2:C3)", alpha_rows[-1]["总电量"])
        self.assertEqual("=SUM(F2:F3)", alpha_rows[-1]["峰段电量"])
        self.assertEqual("=IF(SUM(F2:F3)=0,0,SUMPRODUCT(F2:F3,G2:G3)/SUM(F2:F3))", alpha_rows[-1]["峰段电价"])
        self.assertEqual("=SUM(L2:L3)", alpha_rows[-1]["深谷电量"])
        self.assertEqual("=IF(SUM(L2:L3)=0,0,SUMPRODUCT(L2:L3,M2:M3)/SUM(L2:L3))", alpha_rows[-1]["深谷电价"])

        self.assertEqual(3, len(master_rows))
        self.assertEqual("'2025-01", master_rows[0]["月份"])
        self.assertEqual("450", master_rows[0]["总电费"])
        self.assertEqual("165", master_rows[0]["总电量"])
        self.assertEqual("45", master_rows[0]["峰段电量"])
        self.assertEqual("1.288889", master_rows[0]["峰段电价"])
        self.assertEqual("20", master_rows[0]["深谷电量"])
        self.assertEqual("0.1375", master_rows[0]["深谷电价"])
        self.assertEqual("合计", master_rows[-1]["月份"])
        self.assertEqual("=SUM(B2:B3)", master_rows[-1]["总电费"])
        self.assertEqual("=SUM(C2:C3)", master_rows[-1]["总电量"])
        self.assertEqual(1, master_trace_header.count("month"))
        self.assertIn("total_quantity", master_trace_header)

        self.assertEqual(1, len(skipped_rows))
        self.assertEqual("missing-fields.pdf", skipped_rows[0]["source_pdf"])
        self.assertEqual("缺失关键字段", skipped_rows[0]["reason"])

    def test_zero_quantity_produces_zero_price(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw.csv"
            skipped = Path(tmp) / "skipped.csv"
            out_dir = Path(tmp) / "out"
            raw.write_text(
                (
                    "folder_name,folder_path,provider,month,source_pdf,total_fee,total_quantity,尖峰电量,尖峰电价,峰段电量,峰段电价,平段电量,平段电价,谷段电量,谷段电价,深谷电量,深谷电价\n"
                    "gamma,/tmp/gamma,csg,2025-01,one.pdf,100,10,0,0,10,1.1,0,0,0,0,0,0\n"
                ),
                encoding="utf-8",
            )
            skipped.write_text(
                "folder_name,folder_path,source_pdf,reason\n",
                encoding="utf-8",
            )

            subprocess.run(
                [
                    "python3",
                    str(SCRIPT),
                    "--raw",
                    str(raw),
                    "--skipped",
                    str(skipped),
                    "--output-dir",
                    str(out_dir),
                ],
                check=True,
            )

            monthly = out_dir / "gamma" / "monthly_table.csv"
            with monthly.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))

        self.assertEqual("0", rows[0]["尖峰电量"])
        self.assertEqual("0", rows[0]["尖峰电价"])
        self.assertEqual("0", rows[0]["深谷电量"])
        self.assertEqual("0", rows[0]["深谷电价"])
        self.assertEqual("10", rows[0]["总电量"])
        self.assertEqual("合计", rows[-1]["月份"])

    def test_preserves_readable_unicode_output_folder_names(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw.csv"
            skipped = Path(tmp) / "skipped.csv"
            out_dir = Path(tmp) / "out"
            raw.write_text(
                (
                    "folder_name,folder_path,provider,month,source_pdf,total_fee,total_quantity,尖峰电量,尖峰电价,峰段电量,峰段电价,平段电量,平段电价,谷段电量,谷段电价,深谷电量,深谷电价\n"
                    "c1栋7087,/tmp/c1栋7087,csg,2025-01,one.pdf,100,10,0,0,10,1.1,0,0,0,0,0,0\n"
                ),
                encoding="utf-8",
            )
            skipped.write_text(
                "folder_name,folder_path,source_pdf,reason\n",
                encoding="utf-8",
            )

            subprocess.run(
                [
                    "python3",
                    str(SCRIPT),
                    "--raw",
                    str(raw),
                    "--skipped",
                    str(skipped),
                    "--output-dir",
                    str(out_dir),
                ],
                check=True,
            )

            self.assertTrue((out_dir / "c1栋7087" / "monthly_table.csv").exists())


if __name__ == "__main__":
    unittest.main()
