from __future__ import annotations

import csv
import subprocess
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile
import xml.etree.ElementTree as ET


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "aggregate_csv.py"
WORKBOOK_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "export_summary_workbook.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures"
WORKBOOK_PYTHON = "/usr/bin/python3"
TEST_PYTHON = "/usr/bin/python3"


class AggregateCSVCLITest(unittest.TestCase):
    def test_generates_folder_level_and_master_csv_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            subprocess.run(
                [
                    TEST_PYTHON,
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
            alpha_trace = out_dir / ".trace" / "alpha-meter" / "monthly_aggregation_trace.csv"
            alpha_skipped = out_dir / ".trace" / "alpha-meter" / "skipped_files.csv"
            master_summary = out_dir / "master_summary.csv"
            master_trace = out_dir / ".trace" / "master_aggregation_trace.csv"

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
                    TEST_PYTHON,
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
                    TEST_PYTHON,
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

    def test_total_only_rows_keep_blank_period_cells_in_monthly_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw.csv"
            skipped = Path(tmp) / "skipped.csv"
            out_dir = Path(tmp) / "out"
            raw.write_text(
                (
                    "folder_name,folder_path,provider,month,source_pdf,total_fee,total_quantity,尖峰电量,尖峰电价,峰段电量,峰段电价,平段电量,平段电价,谷段电量,谷段电价,深谷电量,深谷电价\n"
                    "guiyang,/tmp/guiyang,csg,2025-05,total.pdf,1000,2000,,,,,,,,,,\n"
                ),
                encoding="utf-8",
            )
            skipped.write_text(
                "folder_name,folder_path,source_pdf,reason\n",
                encoding="utf-8",
            )

            subprocess.run(
                [
                    TEST_PYTHON,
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

            monthly = out_dir / "guiyang" / "monthly_table.csv"
            with monthly.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))

        self.assertEqual("'2025-05", rows[0]["月份"])
        self.assertEqual("1000", rows[0]["总电费"])
        self.assertEqual("2000", rows[0]["总电量"])
        self.assertEqual("", rows[0]["尖峰电量"])
        self.assertEqual("", rows[0]["尖峰电价"])
        self.assertEqual("", rows[0]["峰段电量"])
        self.assertEqual("", rows[0]["峰段电价"])
        self.assertEqual("", rows[0]["平段电量"])
        self.assertEqual("", rows[0]["平段电价"])
        self.assertEqual("", rows[0]["谷段电量"])
        self.assertEqual("", rows[0]["谷段电价"])
        self.assertEqual("", rows[0]["深谷电量"])
        self.assertEqual("", rows[0]["深谷电价"])
        self.assertEqual("合计", rows[-1]["月份"])

    def test_monthly_aggregation_does_not_overwrite_total_quantity_with_market_cumulative_quantity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw.csv"
            skipped = Path(tmp) / "skipped.csv"
            out_dir = Path(tmp) / "out"
            raw.write_text(
                (
                    "folder_name,folder_path,provider,month,source_pdf,total_fee,total_quantity,market_cumulative_quantity,尖峰电量,尖峰电价,峰段电量,峰段电价,平段电量,平段电价,谷段电量,谷段电价,深谷电量,深谷电价\n"
                    "jx,/tmp/jx,sgcc,2025-12,a.pdf,342601.11,484560,483027,0,0,0,0,484560,0.652202,0,0,0,0\n"
                    "jx,/tmp/jx,sgcc,2025-12,b.pdf,127916.09,153792,636352,0,0,0,0,153792,0.735937,0,0,0,0\n"
                ),
                encoding="utf-8",
            )
            skipped.write_text("folder_name,folder_path,source_pdf,reason\n", encoding="utf-8")

            subprocess.run(
                [
                    TEST_PYTHON,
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

            monthly = out_dir / "jx" / "monthly_table.csv"
            with monthly.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))

        self.assertEqual("'2025-12", rows[0]["月份"])
        self.assertEqual("127916.09", rows[0]["总电费"])
        self.assertEqual("636352", rows[0]["总电量"])
        self.assertEqual("636352", rows[0]["平段电量"])
        self.assertEqual("0.177859", rows[0]["平段电价"])

    def test_monthly_aggregation_keeps_only_one_reprint_row(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw.csv"
            skipped = Path(tmp) / "skipped.csv"
            out_dir = Path(tmp) / "out"
            raw.write_text(
                (
                    "folder_name,folder_path,provider,month,source_pdf,total_fee,total_quantity,market_cumulative_quantity,尖峰电量,尖峰电价,峰段电量,峰段电价,平段电量,平段电价,谷段电量,谷段电价,深谷电量,深谷电价\n"
                    "jx,/tmp/jx,sgcc,2026-01,3600339796517202601月账单1770098923977.pdf,130321.91,146952,427816,0,0,0,0,146952,0.792654,0,0,0,0\n"
                    "jx,/tmp/jx,sgcc,2026-01,3600339796517202601月账单1770098923977(1).pdf,130321.91,146952,427816,0,0,0,0,146952,0.792654,0,0,0,0\n"
                ),
                encoding="utf-8",
            )
            skipped.write_text("folder_name,folder_path,source_pdf,reason\n", encoding="utf-8")

            subprocess.run(
                [
                    TEST_PYTHON,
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

            monthly = out_dir / "jx" / "monthly_table.csv"
            with monthly.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))

        self.assertEqual("'2026-01", rows[0]["月份"])
        self.assertEqual("130321.91", rows[0]["总电费"])
        self.assertEqual("427816", rows[0]["总电量"])
        self.assertEqual("427816", rows[0]["平段电量"])
        self.assertEqual("0.272271", rows[0]["平段电价"])

    def test_monthly_aggregation_prefers_single_sgcc_candidate_with_largest_market_cumulative_quantity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw.csv"
            skipped = Path(tmp) / "skipped.csv"
            out_dir = Path(tmp) / "out"
            raw.write_text(
                (
                    "folder_name,folder_path,provider,month,source_pdf,source_page,customer_name,total_fee,total_quantity,market_cumulative_quantity,尖峰电量,尖峰电价,峰段电量,峰段电价,平段电量,平段电价,谷段电量,谷段电价,深谷电量,深谷电价,row_status,missing_fields,invalid_fields\n"
                    "jx,/tmp/jx,sgcc,2026-03,a.pdf,,江西佳维诚铝箔有限公司,335889.9,470904,469437,0,0,0,0,470904,0.649629,0,0,0,0,complete,,\n"
                    "jx,/tmp/jx,sgcc,2026-03,b.pdf,,江西佳维诚铝箔有限公司,133168.93,175176,644080,0,0,0,0,175176,0.697956,0,0,0,0,complete,,\n"
                    "jx,/tmp/jx,sgcc,2026-03,c.pdf,,江西佳维诚铝箔有限公司,308082.9,441408,439941,0,0,0,0,441408,0.62778,0,0,0,0,complete,,\n"
                ),
                encoding="utf-8",
            )
            skipped.write_text("folder_name,folder_path,source_pdf,reason\n", encoding="utf-8")

            subprocess.run(
                [
                    TEST_PYTHON,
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

            monthly = out_dir / "jx" / "monthly_table.csv"
            with monthly.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))

        self.assertEqual("'2026-03", rows[0]["月份"])
        self.assertEqual("133168.93", rows[0]["总电费"])
        self.assertEqual("644080", rows[0]["总电量"])
        self.assertEqual("644080", rows[0]["平段电量"])
        self.assertEqual("0.189829", rows[0]["平段电价"])

    def test_monthly_aggregation_filters_rows_with_mismatched_customer_name(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw.csv"
            skipped = Path(tmp) / "skipped.csv"
            out_dir = Path(tmp) / "out"
            raw.write_text(
                (
                    "folder_name,folder_path,provider,month,source_pdf,source_page,customer_name,total_fee,total_quantity,market_cumulative_quantity,尖峰电量,尖峰电价,峰段电量,峰段电价,平段电量,平段电价,谷段电量,谷段电价,深谷电量,深谷电价,row_status,missing_fields,invalid_fields\n"
                    "jx,/tmp/jx,sgcc,2026-04,right.pdf,,江西佳维诚铝箔有限公司,443474.16,681552,680019,0,0,0,0,681552,0.6047,0,0,0,0,complete,,\n"
                    "jx,/tmp/jx,sgcc,2026-04,right(1).pdf,,江西佳维诚铝箔有限公司,443474.16,681552,680019,0,0,0,0,681552,0.6047,0,0,0,0,complete,,\n"
                    "jx,/tmp/jx,sgcc,2026-04,foreign.pdf,,万年县兴诚电子材料有限公司,58870.11,91194,88458,0,0,0,0,91194,0.650224,0,0,0,0,complete,,\n"
                ),
                encoding="utf-8",
            )
            skipped.write_text("folder_name,folder_path,source_pdf,reason\n", encoding="utf-8")

            subprocess.run(
                [
                    TEST_PYTHON,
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

            monthly = out_dir / "jx" / "monthly_table.csv"
            with monthly.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))

        self.assertEqual("443474.16", rows[0]["总电费"])
        self.assertEqual("680019", rows[0]["总电量"])

    def test_partial_monthly_field_downgrades_to_dash_when_any_source_is_partial(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw.csv"
            skipped = Path(tmp) / "skipped.csv"
            out_dir = Path(tmp) / "out"
            raw.write_text(
                (
                    "folder_name,folder_path,provider,month,source_pdf,total_fee,total_quantity,尖峰电量,尖峰电价,峰段电量,峰段电价,平段电量,平段电价,谷段电量,谷段电价,深谷电量,深谷电价,row_status,missing_fields,invalid_fields\n"
                    "alpha,/tmp/alpha,csg,2025-10,a.jpg,114383.33,91336,0,0,28840,0.719616,51576,0.509266,10920,0.298916,0,0,complete,,\n"
                    "alpha,/tmp/alpha,csg,2025-10,b.jpg,104298.40,116984,0,0,36904,0.719616,43400,-,36680,0.298916,0,0,partial,平段电价,\n"
                ),
                encoding="utf-8",
            )
            skipped.write_text("folder_name,folder_path,source_pdf,reason\n", encoding="utf-8")

            subprocess.run(
                [TEST_PYTHON, str(SCRIPT), "--raw", str(raw), "--skipped", str(skipped), "--output-dir", str(out_dir)],
                check=True,
            )

            monthly = out_dir / "alpha" / "monthly_table.csv"
            with monthly.open(newline="", encoding="utf-8") as handle:
                rows = list(csv.DictReader(handle))

        self.assertEqual("'2025-10", rows[0]["月份"])
        self.assertEqual("-", rows[0]["平段电价"])

    def test_warning_is_not_emitted_as_standalone_csv(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw.csv"
            skipped = Path(tmp) / "skipped.csv"
            out_dir = Path(tmp) / "out"
            raw.write_text(
                (
                    "folder_name,folder_path,provider,month,source_pdf,total_fee,total_quantity,尖峰电量,尖峰电价,峰段电量,峰段电价,平段电量,平段电价,谷段电量,谷段电价,深谷电量,深谷电价,row_status,missing_fields,invalid_fields\n"
                    "alpha,/tmp/alpha,csg,2025-10,a.jpg,114383.33,91336,0,0,28840,0.719616,51576,0.509266,10920,0.298916,0,0,complete,,\n"
                    "alpha,/tmp/alpha,csg,2025-10,b.jpg,104298.40,116984,0,0,36904,0.719616,43400,-,36680,0.298916,0,0,partial,平段电价,OCR未读出系统运行费（峰）\n"
                ),
                encoding="utf-8",
            )
            skipped.write_text("folder_name,folder_path,source_pdf,reason\n", encoding="utf-8")

            subprocess.run(
                [TEST_PYTHON, str(SCRIPT), "--raw", str(raw), "--skipped", str(skipped), "--output-dir", str(out_dir)],
                check=True,
            )

        self.assertFalse((out_dir / "warning.csv").exists())
        self.assertFalse((out_dir / "alpha" / "warning.csv").exists())

    def test_workbook_contains_monthly_table_and_warning_sheet(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw.csv"
            skipped = Path(tmp) / "skipped.csv"
            out_dir = Path(tmp) / "out"
            workbook_path = Path(tmp) / "result.xlsx"
            raw.write_text(
                (
                    "folder_name,folder_path,provider,month,source_pdf,total_fee,total_quantity,尖峰电量,尖峰电价,峰段电量,峰段电价,平段电量,平段电价,谷段电量,谷段电价,深谷电量,深谷电价,row_status,missing_fields,invalid_fields\n"
                    "alpha,/tmp/alpha,csg,2025-10,a.jpg,114383.33,91336,0,0,28840,0.719616,51576,0.509266,10920,0.298916,0,0,complete,,\n"
                    "alpha,/tmp/alpha,csg,2025-10,b.jpg,104298.40,116984,0,0,36904,0.719616,43400,-,36680,0.298916,0,0,partial,平段电价,OCR未读出系统运行费（峰）\n"
                ),
                encoding="utf-8",
            )
            skipped.write_text("folder_name,folder_path,source_pdf,reason\n", encoding="utf-8")

            subprocess.run(
                [TEST_PYTHON, str(SCRIPT), "--raw", str(raw), "--skipped", str(skipped), "--output-dir", str(out_dir)],
                check=True,
            )
            subprocess.run(
                [WORKBOOK_PYTHON, str(WORKBOOK_SCRIPT), "--input-dir", str(out_dir), "--output", str(workbook_path)],
                check=True,
            )

            result = subprocess.run(
                [
                    WORKBOOK_PYTHON,
                    "-c",
                    (
                        "from openpyxl import load_workbook;"
                        "p=r'''%s''';"
                        "wb=load_workbook(p, data_only=False);"
                        "values=[];"
                        "ws=wb['预警'];"
                        "\nfor row in ws.iter_rows(values_only=True):\n"
                        " values.extend('' if value is None else str(value) for value in row)\n"
                        "print({'sheets': wb.sheetnames, 'strings': values})"
                    )
                    % str(workbook_path),
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            workbook_info = eval(result.stdout.strip())

        self.assertIn("alpha月表", workbook_info["sheets"])
        self.assertIn("预警", workbook_info["sheets"])
        self.assertIn("平段电价", workbook_info["strings"])
        self.assertTrue(any("OCR未读出系统运行费" in item for item in workbook_info["strings"]))

    def test_workbook_warning_sheet_flags_month_present_in_sources_but_absent_from_monthly_table(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "raw.csv"
            skipped = Path(tmp) / "skipped.csv"
            out_dir = Path(tmp) / "out"
            workbook_path = Path(tmp) / "result.xlsx"
            raw.write_text(
                (
                    "folder_name,folder_path,provider,month,source_pdf,source_page,total_fee,total_quantity,尖峰电量,尖峰电价,峰段电量,峰段电价,平段电量,平段电价,谷段电量,谷段电价,深谷电量,深谷电价\n"
                    "jieteng,/tmp/jieteng,csg,2025-09,2025-9-1.jpg,,47955.01,56571,14297.09,1.21172,16731.91,0.97329,20711,0.576647,4831,0.225332,0,0\n"
                ),
                encoding="utf-8",
            )
            skipped.write_text(
                (
                    "folder_name,folder_path,source_pdf,source_page,reason\n"
                    "jieteng,/tmp/jieteng,0304000502092099账单202510.pdf,page 1,总账单/附页汇总单\n"
                    "jieteng,/tmp/jieteng,0304000502092099账单202511.pdf,page 1,剔除用电类别=居民生活\n"
                ),
                encoding="utf-8",
            )

            subprocess.run(
                [TEST_PYTHON, str(SCRIPT), "--raw", str(raw), "--skipped", str(skipped), "--output-dir", str(out_dir)],
                check=True,
            )
            subprocess.run(
                [WORKBOOK_PYTHON, str(WORKBOOK_SCRIPT), "--input-dir", str(out_dir), "--output", str(workbook_path)],
                check=True,
            )

            result = subprocess.run(
                [
                    WORKBOOK_PYTHON,
                    "-c",
                    (
                        "from openpyxl import load_workbook;"
                        "p=r'''%s''';"
                        "wb=load_workbook(p, data_only=False);"
                        "ws=wb['预警'];"
                        "rows=list(ws.iter_rows(values_only=True));"
                        "print({'sheets': wb.sheetnames, 'rows': rows})"
                    )
                    % str(workbook_path),
                ],
                capture_output=True,
                text=True,
                check=True,
            )
            workbook_info = eval(result.stdout.strip())

        warning_rows = workbook_info["rows"][1:]
        self.assertFalse((out_dir / "warning.csv").exists())
        self.assertFalse((out_dir / "jieteng" / "warning.csv").exists())
        self.assertIn("预警", workbook_info["sheets"])
        self.assertEqual(1, len(warning_rows))
        self.assertEqual("2025-10", warning_rows[0][2])
        self.assertEqual("月份缺失", warning_rows[0][5])
        self.assertIn("0304000502092099账单202510.pdf page 1", warning_rows[0][3])


if __name__ == "__main__":
    unittest.main()
