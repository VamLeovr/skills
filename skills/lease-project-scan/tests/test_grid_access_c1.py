from __future__ import annotations

import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parents[1]
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from scripts import doc_tool  # noqa: E402
from scripts import grid_access_c1 as c1  # noqa: E402


class TestGridAccessC1(unittest.TestCase):
    def test_bishan_fixture_charge_overload_and_conflicts(self) -> None:
        fixture = SKILL_DIR / "tests" / "fixtures" / "grid_access_bishan_facts.json"
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "out"
            res = c1.run_c1(fixture, out_dir)
            self.assertEqual(res["engine"], "c1")
            self.assertEqual(res["table_file"], "c1.table.md")
            self.assertEqual(res["support_status"], "supported")
            self.assertEqual(res["reconciliation_status"], "conflicted")
            self.assertTrue(res["source_conflicts"])
            by_id = {s["scenario_id"]: s for s in res["scenarios"]}
            self.assertEqual(by_id["2030-summer-peak-station-transformer"]["composite_status"], "charge_exceeded")
            self.assertAlmostEqual(by_id["2030-summer-peak-station-transformer"]["restricted_power_mw"], 67.0, places=2)
            self.assertEqual(by_id["2027-summer-peak-station-transformer"]["composite_status"], "charge_exceeded")
            self.assertAlmostEqual(by_id["2027-summer-peak-station-transformer"]["restricted_power_mw"], 13.0, places=2)
            # Boundary 1 MW check in 2028-summer-n1-zengcheng (1329 / 1330 -> within_limit)
            self.assertEqual(by_id["2028-summer-n1-zengcheng"]["composite_status"], "within_limit")
            self.assertAlmostEqual(by_id["2028-summer-n1-zengcheng"]["charge"]["headroom_mw"], 1.0, places=2)
            # Check outputs exist and CSV is utf-8-sig
            self.assertTrue((out_dir / "c1_results.json").is_file())
            self.assertTrue((out_dir / "c1.table.md").is_file())
            self.assertTrue((out_dir / "c1_summary.md").is_file())
            csv_bytes = (out_dir / "c1_scenario_matrix.csv").read_bytes()
            self.assertTrue(csv_bytes.startswith(b"\xef\xbb\xbf"))
            rows = list(csv.DictReader(csv_bytes.decode("utf-8-sig").splitlines()))
            self.assertGreaterEqual(len(rows), 10)

    def test_lechang_discharge_overload_and_flow_reversal(self) -> None:
        facts = {
            "scenario_inventory": {"status": "partial", "items": ["2028-summer-peak-lechang-220kv"]},
            "scenario_rows": [
                {
                    "scenario_id": "2028-summer-peak-lechang-220kv",
                    "year": "2028",
                    "season": "summer_peak",
                    "operation_mode": "normal",
                    "outage_equipment": "无",
                    "monitored_object": "乐昌220kV及以下电网",
                    "monitored_object_type": "grid_area",
                    "constraint_layer": "near_area_power_flow",
                    "analysis_method": "load_balance",
                    "limit_basis": "电力平衡基准",
                    "action": "baseline",
                    "storage_power_mw": "0",
                    "monitored_value_type": "station_load",
                    "monitored_value_mw": "163",
                    "limit_mw": "163",
                    "evidence_id": "F-045",
                    "source_locator": "表2.3.1-2",
                },
                {
                    "scenario_id": "2028-summer-peak-lechang-220kv",
                    "year": "2028",
                    "season": "summer_peak",
                    "operation_mode": "normal",
                    "outage_equipment": "无",
                    "monitored_object": "乐昌220kV及以下电网",
                    "monitored_object_type": "grid_area",
                    "constraint_layer": "near_area_power_flow",
                    "analysis_method": "load_balance",
                    "limit_basis": "电力平衡基准",
                    "action": "discharge",
                    "storage_power_mw": "218",
                    "monitored_value_type": "station_load",
                    "monitored_value_mw": "381",
                    "limit_mw": "163",
                    "evidence_id": "F-046",
                    "source_locator": "表2.3.1-2",
                },
                {
                    "scenario_id": "2028-summer-peak-lechang-220kv",
                    "year": "2028",
                    "season": "summer_peak",
                    "operation_mode": "normal",
                    "outage_equipment": "无",
                    "monitored_object": "乐昌220kV及以下电网",
                    "monitored_object_type": "grid_area",
                    "constraint_layer": "near_area_power_flow",
                    "analysis_method": "load_balance",
                    "limit_basis": "电力平衡基准",
                    "action": "charge",
                    "storage_power_mw": "218",
                    "monitored_value_type": "station_load",
                    "monitored_value_mw": "-55",
                    "limit_mw": "163",
                    "evidence_id": "F-047",
                    "source_locator": "表2.3.1-2",
                },
            ],
        }
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            ga_dir = run_dir / "modules" / "grid_access"
            ga_dir.mkdir(parents=True)
            (ga_dir / "grid_access_facts.json").write_text(json.dumps(facts, ensure_ascii=False), encoding="utf-8")
            rc = c1.main(["--run", str(run_dir)])
            self.assertEqual(rc, 0)
            res = json.loads((ga_dir / "c1_results.json").read_text(encoding="utf-8"))
            sc = res["scenarios"][0]
            self.assertEqual(sc["composite_status"], "discharge_exceeded")
            self.assertAlmostEqual(sc["discharge"]["utilization_pct"], 233.74, places=2)
            self.assertAlmostEqual(sc["discharge"]["headroom_mw"], -218.0, places=2)
            self.assertAlmostEqual(sc["restricted_power_mw"], 218.0, places=2)
            self.assertIn("限放", sc["curtailment_impact"])
            self.assertEqual(sc["charge"]["flow_direction"], "reversed")
            self.assertEqual(
                sc["charge"]["action_change_text"],
                "潮流反向：由 163 MW 反向至 -55 MW（绝对负载由 163 MW 降至 55 MW，净变化 -218 MW）",
            )
            table_text = (ga_dir / "c1.table.md").read_text(encoding="utf-8")
            self.assertTrue(table_text.startswith("<!-- engine:c1 -->"))
            self.assertIn("233.74%", table_text)
            for anchor in res["anchors"]:
                self.assertEqual(anchor["section_id"], "grid_access")
                self.assertTrue(anchor["unit"])

    def test_boundary_zero_vs_one_mw_tolerance(self) -> None:
        facts = {
            "scenario_rows": [
                {
                    "scenario_id": "sc-boundary-0",
                    "year": "2027",
                    "season": "summer_peak",
                    "operation_mode": "normal",
                    "monitored_object": "LineA",
                    "monitored_object_type": "line",
                    "constraint_layer": "near_area_power_flow",
                    "analysis_method": "power_flow",
                    "limit_basis": "热稳",
                    "action": "charge",
                    "storage_power_mw": "50",
                    "monitored_value_mw": "100",
                    "limit_mw": "100",
                    "evidence_id": "E-1",
                    "source_locator": "表1",
                },
                {
                    "scenario_id": "sc-within-1",
                    "year": "2027",
                    "season": "summer_peak",
                    "operation_mode": "normal",
                    "monitored_object": "LineB",
                    "monitored_object_type": "line",
                    "constraint_layer": "near_area_power_flow",
                    "analysis_method": "power_flow",
                    "limit_basis": "热稳",
                    "action": "charge",
                    "storage_power_mw": "50",
                    "monitored_value_mw": "99",
                    "limit_mw": "100",
                    "evidence_id": "E-2",
                    "source_locator": "表2",
                },
            ]
        }
        with tempfile.TemporaryDirectory() as tmp:
            fp = Path(tmp) / "facts.json"
            fp.write_text(json.dumps(facts, ensure_ascii=False), encoding="utf-8")
            res = c1.run_c1(fp, Path(tmp) / "out")
            by_id = {s["scenario_id"]: s for s in res["scenarios"]}
            self.assertEqual(by_id["sc-boundary-0"]["composite_status"], "at_boundary")
            self.assertEqual(by_id["sc-within-1"]["composite_status"], "within_limit")

    def test_tilde_sanitization_layered_table_full_table_and_manifest_record(self) -> None:
        def make_row(sid: str, obj: str, year: str, action: str, val: str, idx: int) -> dict[str, str]:
            return {
                "scenario_id": sid,
                "year": year,
                "season": "summer_peak",
                "operation_mode": "normal",
                "monitored_object": obj,
                "monitored_object_type": "line",
                "constraint_layer": "near_area_power_flow",
                "analysis_method": "power_flow",
                "limit_basis": "热稳",
                "action": action,
                "storage_power_mw": "50",
                "monitored_value_mw": val,
                "limit_mw": "100",
                "evidence_id": f"F-{idx:03d}",
                "source_locator": f"表{idx}",
            }

        rows = [
            make_row("sc-01-dis", "A~B单回", "2027～2028", "discharge", "120", 1),
            make_row("sc-02-chg", "C~D双回", "2027", "charge", "110", 2),
            make_row("sc-03-bnd", "E～F线", "2027", "charge", "100", 3),
        ]
        for i in range(12):
            val = str(50 + i * 4)  # 50 .. 94 -> Top 5 are 94, 90, 86, 82, 78
            rows.append(make_row(f"sc-pass-{i + 1:02d}", f"Line-{i + 1:02d}", "2028", "charge", val, 4 + i))

        with tempfile.TemporaryDirectory() as tmp:
            proj_dir = Path(tmp) / "proj"
            proj_dir.mkdir()
            (proj_dir / "备案证.txt").write_text("filing", encoding="utf-8")
            run_dir = Path(tmp) / "run"
            doc_tool.run_probe(proj_dir, out_dir=run_dir)

            ga_dir = run_dir / "modules" / "grid_access"
            ga_dir.mkdir(parents=True)
            (ga_dir / "grid_access_facts.json").write_text(
                json.dumps({"scenario_rows": rows}, ensure_ascii=False), encoding="utf-8"
            )

            rc = c1.main(["--run", str(run_dir)])
            self.assertEqual(rc, 0)
            compact_table = (ga_dir / "c1.table.md").read_text(encoding="utf-8")
            self.assertNotIn("~", compact_table)
            self.assertNotIn("～", compact_table)
            self.assertIn("A - B单回", compact_table)
            self.assertIn("2027 - 2028", compact_table)
            self.assertIn("E - F线", compact_table)
            self.assertIn(
                "| SUMMARY-PASS | - | 其余 7 项双向通过工况（全量明细见 c1_results.json） | - | - | - | - | 双向通过 | 0 |",
                compact_table,
            )
            data_lines = [ln for ln in compact_table.splitlines() if ln.startswith("| sc-") or ln.startswith("| SUMMARY-PASS")]
            self.assertEqual(len(data_lines), 9)  # 3 non-within + Top 5 within + 1 SUMMARY-PASS
            for pct in ("94.00%", "90.00%", "86.00%", "82.00%", "78.00%"):
                self.assertIn(pct, compact_table)

            res_compact = json.loads((ga_dir / "c1_results.json").read_text(encoding="utf-8"))
            self.assertEqual(len(res_compact["scenarios"]), 15)
            self.assertTrue(res_compact["anchors"])
            manifest = json.loads((run_dir / "file_manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["run"]["executed_modules"]["grid_access"]["status"], "ready")

            rc_full = c1.main(["--run", str(run_dir), "--full-table"])
            self.assertEqual(rc_full, 0)
            full_table = (ga_dir / "c1.table.md").read_text(encoding="utf-8")
            self.assertNotIn("~", full_table)
            self.assertNotIn("～", full_table)
            self.assertNotIn("SUMMARY-PASS", full_table)
            full_lines = [ln for ln in full_table.splitlines() if ln.startswith("| sc-")]
            self.assertEqual(len(full_lines), 15)
            res_full = json.loads((ga_dir / "c1_results.json").read_text(encoding="utf-8"))
            self.assertEqual(len(res_full["scenarios"]), 15)


if __name__ == "__main__":
    unittest.main()
