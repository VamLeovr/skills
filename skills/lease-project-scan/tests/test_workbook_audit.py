from __future__ import annotations

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import openpyxl

SKILL_DIR = Path(__file__).resolve().parents[1]
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from scripts import workbook_audit as wa


class TestWorkbookAudit(unittest.TestCase):
    def test_all_four_candidates_hidden_sheet_errors_and_missing_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            xlsx_path = Path(tmp) / "audit_synth.xlsx"
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "主表"

            # Base parameters
            ws["F5"] = "功率(MW)"
            ws["G5"] = 100
            ws["F6"] = "容量(MWh)"
            ws["G6"] = 200

            # 1. unit_label_candidate
            ws["A29"] = "有效容量（MWh）"
            ws["C29"] = "=(G6/G5)/6*G5*(1-5%)"

            # 2. efficiency_chain_candidate
            ws["A43"] = "充电侧能量耗损率"
            ws["C43"] = 0.93
            ws["A44"] = "回路效率（上网/下网）"
            ws["C44"] = 0.86
            ws["A47"] = "每日充电电量(kWh)"
            ws["C47"] = "=G6*1000/C43"

            # Error cell
            ws["D10"] = "#DIV/0!"

            # Hidden sheet with horizon + hardcoded override (>3 formulas broken by constant)
            ws2 = wb.create_sheet("汇总测算")
            ws2.sheet_state = "hidden"
            ws2["A1"] = "年数"
            for yr in range(1, 11):
                ws2.cell(1, yr + 1, yr)
            ws2["A2"] = "电能量收益"
            ws2["B2"] = "=主表!G6*10"
            ws2["C2"] = "=B2*0.98"
            ws2["D2"] = "=C2*0.98"
            ws2["E2"] = 999.0  # hardcoded override breaking contiguous formula row
            ws2["F2"] = "=E2*0.98"

            wb.save(xlsx_path)

            out_dir = Path(tmp) / "out"
            res = wa.run_audit(xlsx_path, out_dir)
            self.assertEqual(res["engine"], "workbook_audit")
            self.assertEqual(res["table_file"], "workbook.table.md")
            self.assertEqual(res["formula_count"], 6)
            # openpyxl save without Excel leaves cached values = None -> 100% missing (>20%)
            self.assertEqual(res["cached_missing_count"], 6)
            self.assertTrue(res["cached_values_missing"])
            self.assertEqual(len(res["hidden_sheets"]), 1)
            self.assertEqual(res["hidden_sheets"][0]["sheet"], "汇总测算")
            self.assertEqual(len(res["error_cells"]), 1)
            self.assertEqual(res["error_cells"][0]["value"], "#DIV/0!")

            cand_types = {c["candidate_type"] for c in res["candidates"]}
            self.assertIn("unit_label_candidate", cand_types)
            self.assertIn("efficiency_chain_candidate", cand_types)
            self.assertIn("horizon_length_candidate", cand_types)
            self.assertIn("hardcoded_override_candidate", cand_types)
            for c in res["candidates"]:
                self.assertEqual(c["status"], "candidate")

            horizon_cands = [c for c in res["candidates"] if c["candidate_type"] == "horizon_length_candidate"]
            self.assertEqual(horizon_cands[0]["horizon_years"], 10)
            self.assertFalse(horizon_cands[0]["battery_replacement_keywords_found"])

            csv_bytes = (out_dir / "formula_ledger.csv").read_bytes()
            self.assertTrue(csv_bytes.startswith(b"\xef\xbb\xbf"))
            ledger = list(csv.DictReader(csv_bytes.decode("utf-8-sig").splitlines()))
            self.assertEqual(len(ledger), 6)
            self.assertTrue((out_dir / "workbook.table.md").is_file())
            self.assertTrue((out_dir / "workbook_audit.md").is_file())

    def test_xls_handling_notes_formula_limitation(self) -> None:
        class FakeSheet:
            name = "测算汇总"
            visibility = 1
            nrows = 2
            ncols = 11

            def cell_type(self, r: int, c: int) -> int:
                return 5 if (r == 1 and c == 1) else 1

            def cell_value(self, r: int, c: int) -> object:
                if r == 0 and c == 0:
                    return "年份"
                if r == 0 and 1 <= c <= 10:
                    return c
                if r == 1 and c == 0:
                    return "第5年换电芯"
                if r == 1 and c == 1:
                    return "#REF!"
                return ""

        class FakeBook:
            def sheets(self) -> list[FakeSheet]:
                return [FakeSheet()]

        with tempfile.TemporaryDirectory() as tmp:
            fake_xls = Path(tmp) / "legacy.xls"
            fake_xls.write_bytes(b"stub")
            out_dir = Path(tmp) / "out"
            with mock.patch("xlrd.open_workbook", return_value=FakeBook()):
                res = wa.run_audit(fake_xls, out_dir)
            self.assertEqual(res["file_format"], "xls")
            self.assertTrue(res["xls_formula_limitation"])
            self.assertEqual(len(res["hidden_sheets"]), 1)
            self.assertEqual(len(res["error_cells"]), 1)
            horizon_cands = [c for c in res["candidates"] if c["candidate_type"] == "horizon_length_candidate"]
            self.assertEqual(horizon_cands[0]["horizon_years"], 10)
            self.assertTrue(horizon_cands[0]["battery_replacement_keywords_found"])


if __name__ == "__main__":
    unittest.main()
