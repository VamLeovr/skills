from __future__ import annotations

import csv
import datetime as dt
import json
import math
import random
import sys
import tempfile
import unittest
from pathlib import Path

import openpyxl

SKILL_DIR = Path(__file__).resolve().parents[1]
if str(SKILL_DIR) not in sys.path:
    sys.path.insert(0, str(SKILL_DIR))

from scripts import spot_price_backtest as spb


def _interval_ending_labels() -> list[str]:
    labels = []
    for s in range(96):
        m = (s + 1) * 15
        labels.append(f"{m // 60:02d}:{m % 60:02d}")
    return labels


def _assert_soc_invariants(test: unittest.TestCase, summary: dict, schedule_csv: Path) -> None:
    p = summary["params"]
    e_max = p["energy_mwh"] * p["dod"]
    eta_d = p["eta_d"]
    test.assertEqual(summary["solver_info"]["soc_violations"], 0)
    rows = list(csv.DictReader(schedule_csv.read_text(encoding="utf-8-sig").splitlines()))
    prev_end = 0.0
    for r in rows:
        s0 = float(r["soc_start_mwh"])
        s1 = float(r["soc_end_mwh"])
        chg = float(r["charge_mwh"])
        dis = float(r["discharge_mwh"])
        test.assertAlmostEqual(s0, prev_end, places=3)
        test.assertGreaterEqual(s0, -1e-4)
        test.assertLessEqual(s0, e_max + 1e-4)
        test.assertGreaterEqual(s1, -1e-4)
        test.assertLessEqual(s1, e_max + 1e-4)
        test.assertGreaterEqual(chg, -1e-6)
        test.assertGreaterEqual(dis, -1e-6)
        if r["incomplete_day"] == "True":
            test.assertAlmostEqual(s1, s0, places=4)
            test.assertAlmostEqual(float(r["realized_revenue_yuan"]), 0.0, places=4)
        # Conservation across day
        expected_s1 = s0 + chg * p["eta_c"] - dis / eta_d
        test.assertAlmostEqual(s1, expected_s1, places=2)
        prev_end = s1


class TestSpotPriceBacktest(unittest.TestCase):
    def test_wutai_like_unsorted_multisheet_rt_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wb = openpyxl.Workbook()
            wb.remove(wb.active)
            times = _interval_ending_labels()
            rng = random.Random(42)
            # 3 days + 1 duplicate date sheet -> 3 unique complete days
            dates = ["2026-05-01", "2026-05-02", "2026-05-02", "2026-05-03"]
            for idx, d_str in enumerate(dates, start=1):
                sname = "实时节点边际电价" if idx == 1 else f"实时节点边际电价 ({idx})"
                ws = wb.create_sheet(sname)
                ws.append(["节点名称", "日期", "时点", "电能量价格（元/MWh）", "阻塞价格（元/MWh）", "节点电价（元/MWh）"])
                rows = []
                for s_idx, t_str in enumerate(times):
                    p = 0.0 if 36 <= s_idx <= 56 else (600.0 if 68 <= s_idx <= 80 else 250.0)
                    rows.append(["山西.永安测试站", d_str, t_str, p, 0.0, p])
                rng.shuffle(rows)
                for r in rows:
                    ws.append(r)
            in_path = Path(tmp) / "wutai_synth.xlsx"
            wb.save(in_path)
            out_dir = Path(tmp) / "out"
            res = spb.run_backtest(in_path, out_dir)
            self.assertEqual(res["data_quality"]["valid_complete_days"], 3)
            self.assertEqual(res["data_quality"]["duplicate_slots_removed"], 96)
            self.assertEqual(res["scenarios"]["da_causal_baseline"]["status"], "N/A")
            self.assertEqual(res["scenarios"]["capture_25pct"]["status"], "N/A")
            self.assertEqual(res["scenarios"]["capture_50pct"]["status"], "N/A")
            self.assertEqual(res["scenarios"]["rt_upper_bound"]["status"], "computed")
            self.assertGreater(res["scenarios"]["rt_upper_bound"]["sample_revenue_yuan"], 0)
            self.assertEqual(res["scenarios"]["stress_a_passive_inverted"]["status"], "computed")
            self.assertEqual(res["scenarios"]["stress_b_assessment"]["status"], "computed")
            _assert_soc_invariants(self, res, out_dir / "daily_dispatch_schedule.csv")

    def test_gansu_like_node_selection_interval_ending_rollover(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            wb = openpyxl.Workbook()
            wb.remove(wb.active)
            for sname in ("柏林变", "沧海变"):
                ws = wb.create_sheet(sname)
                ws.append(["日期", "时点", "日前出清价格", "实时出清价格"])
                base_d = dt.date(2025, 1, 1)
                for day_off in range(3):
                    d = base_d + dt.timedelta(days=day_off)
                    for s in range(96):
                        if s < 95:
                            m = (s + 1) * 15
                            row_d = d.isoformat()
                            t_str = f"{m // 60:02d}:{m % 60:02d}:00"
                        else:
                            # Test next-day 00:00:00 rollover on 沧海变, 24:00:00 on 柏林变
                            if sname == "沧海变":
                                row_d = (d + dt.timedelta(days=1)).isoformat()
                                t_str = "00:00:00"
                            else:
                                row_d = d.isoformat()
                                t_str = "24:00:00"
                        da = 80.0 if 40 <= s <= 55 else (420.0 if 70 <= s <= 85 else 220.0)
                        rt = 40.0 if 40 <= s <= 55 else (500.0 if 70 <= s <= 85 else 220.0)
                        ws.append([row_d, t_str, da, rt])
            in_path = Path(tmp) / "gansu_synth.xlsx"
            wb.save(in_path)
            out_dir = Path(tmp) / "out"
            with self.assertRaises(SystemExit):
                spb.run_backtest(in_path, out_dir, node=None)
            res = spb.run_backtest(in_path, out_dir, node="沧海变")
            self.assertEqual(res["data_quality"]["node"], "沧海变")
            self.assertEqual(res["data_quality"]["valid_complete_days"], 3)
            self.assertTrue(res["data_quality"]["interval_ending_normalized"])
            self.assertGreater(res["scenarios"]["rt_upper_bound"]["sample_revenue_yuan"], res["scenarios"]["da_causal_baseline"]["sample_revenue_yuan"])
            self.assertGreater(res["scenarios"]["capture_50pct"]["sample_revenue_yuan"], res["scenarios"]["capture_25pct"]["sample_revenue_yuan"])
            _assert_soc_invariants(self, res, out_dir / "daily_dispatch_schedule.csv")

    def test_hourly_da_upsampling_and_unit_kwh(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "hourly_kwh.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "日前出清价格(元/kWh)", "实时出清价格(元/kWh)"])
                for h in range(24):
                    p = 0.05 if 10 <= h <= 14 else (0.55 if 18 <= h <= 21 else 0.25)
                    w.writerow(["2025-03-01", f"{h:02d}:00", p, p * 1.1])
            out_dir = Path(tmp) / "out"
            res = spb.run_backtest(csv_path, out_dir)
            self.assertEqual(res["data_quality"]["valid_complete_days"], 1)
            self.assertTrue(res["data_quality"]["da_upsampled_from_hourly"])
            self.assertEqual(res["data_quality"]["detected_unit"], "yuan_per_kwh")
            self.assertEqual(res["data_quality"]["unit_scale_to_mwh"], 1000.0)
            self.assertGreater(res["scenarios"]["da_causal_baseline"]["sample_revenue_yuan"], 0)
            _assert_soc_invariants(self, res, out_dir / "daily_dispatch_schedule.csv")

    def test_continuous_overnight_carry_vs_daily_reset_and_final_residual(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "overnight.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "实时出清价格"])
                # Day 1: cheap noon (50), high evening (500), very cheap late night 22:00-24:00 (20)
                # Day 2: high morning 06:00-09:00 (450), flat rest (200) -> persistent_morning carries from D1 night to D2 morning!
                for d_str, fn in (
                    ("2025-04-01", lambda s: 50.0 if 44 <= s <= 51 else (500.0 if 72 <= s <= 79 else (20.0 if s >= 88 else 300.0))),
                    ("2025-04-02", lambda s: 450.0 if 24 <= s <= 35 else 200.0),
                ):
                    for s in range(96):
                        w.writerow([d_str, f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", fn(s)])
            out_roll = Path(tmp) / "roll"
            res_roll = spb.run_backtest(csv_path, out_roll, horizon="continuous_rolling", terminal_value="persistent_morning")
            sched_roll = list(csv.DictReader((out_roll / "daily_dispatch_schedule.csv").read_text(encoding="utf-8-sig").splitlines()))
            self.assertGreater(float(sched_roll[0]["soc_end_mwh"]), 10.0)
            self.assertAlmostEqual(float(sched_roll[1]["soc_start_mwh"]), float(sched_roll[0]["soc_end_mwh"]), places=3)
            _assert_soc_invariants(self, res_roll, out_roll / "daily_dispatch_schedule.csv")

            out_reset = Path(tmp) / "reset"
            res_reset = spb.run_backtest(csv_path, out_reset, horizon="daily_reset")
            sched_reset = list(csv.DictReader((out_reset / "daily_dispatch_schedule.csv").read_text(encoding="utf-8-sig").splitlines()))
            self.assertAlmostEqual(float(sched_reset[0]["soc_end_mwh"]), 0.0, places=3)
            self.assertAlmostEqual(float(sched_reset[1]["soc_end_mwh"]), 0.0, places=3)
            _assert_soc_invariants(self, res_reset, out_reset / "daily_dispatch_schedule.csv")

    def test_negative_price_milp_prevents_simultaneous_charge_discharge(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "neg.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "实时出清价格"])
                for s in range(96):
                    p = -200.0 if 44 <= s <= 51 else (300.0 if 72 <= s <= 79 else 100.0)
                    w.writerow(["2025-06-01", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", p])
            out_dir = Path(tmp) / "out"
            res = spb.run_backtest(csv_path, out_dir)
            self.assertGreaterEqual(res["solver_info"]["milp_days_count"], 1)
            _assert_soc_invariants(self, res, out_dir / "daily_dispatch_schedule.csv")

    def test_incomplete_day_and_da_only_and_inverted_stress(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "da_only_incomplete.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "日前出清价格"])
                # Day 1: normal profitable arbitrage day
                for s in range(96):
                    p = 50.0 if 40 <= s <= 55 else (400.0 if 72 <= s <= 87 else 200.0)
                    w.writerow(["2025-07-01", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", p])
                # Day 2: only 10 slots -> incomplete
                for s in range(10):
                    w.writerow(["2025-07-02", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", 200.0])
                # Day 3: flat inverted day (price = 250 all day)
                for s in range(96):
                    w.writerow(["2025-07-03", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", 250.0])
            out_dir = Path(tmp) / "out"
            res = spb.run_backtest(csv_path, out_dir, stress_passive_fraction=1.0, assessment_rate=0.05)
            self.assertEqual(res["data_quality"]["incomplete_days"], ["2025-07-02"])
            self.assertEqual(res["data_quality"]["valid_complete_days"], 2)
            self.assertEqual(res["scenarios"]["rt_upper_bound"]["status"], "N/A")
            self.assertLess(res["scenarios"]["stress_a_passive_inverted"]["sample_revenue_yuan"], res["scenarios"]["da_causal_baseline"]["sample_revenue_yuan"])
            self.assertLess(res["scenarios"]["stress_b_assessment"]["sample_revenue_yuan"], res["scenarios"]["stress_a_passive_inverted"]["sample_revenue_yuan"])
            _assert_soc_invariants(self, res, out_dir / "daily_dispatch_schedule.csv")
            # Also verify gross_revenue assessment basis
            out_gross = Path(tmp) / "out_gross"
            res_gross = spb.run_backtest(csv_path, out_gross, stress_passive_fraction=1.0, assessment_rate=0.05, assessment_basis="gross_revenue")
            self.assertLess(res_gross["scenarios"]["stress_b_assessment"]["sample_revenue_yuan"], res["scenarios"]["stress_b_assessment"]["sample_revenue_yuan"])

    def test_full_horizon_sparse_rt_beats_rolling_across_midnight(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "cross_midnight.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "实时出清价格"])
                # Day 1: morning 06:00-09:00 cheap (10), late night 22:00-24:00 cheap (100), rest 250
                # Day 2: morning 06:00-09:00 spike (600), rest 250
                # Rolling LP sees Day 1 morning=10 => v_term=9.22 -> won't charge at 100 overnight.
                # Full-horizon sparse LP sees Day 2's 600 spike -> charges at 100 on Day 1 night and discharges at 600 on Day 2!
                for s in range(96):
                    p1 = 10.0 if 24 <= s <= 35 else (100.0 if s >= 88 else 250.0)
                    w.writerow(["2025-08-01", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", p1])
                for s in range(96):
                    p2 = 600.0 if 24 <= s <= 35 else 250.0
                    w.writerow(["2025-08-02", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", p2])
            out_dir = Path(tmp) / "out"
            res = spb.run_backtest(csv_path, out_dir, horizon="continuous_rolling", terminal_value="persistent_morning")
            self.assertEqual(res["solver_info"]["rt_solver"], "scipy_highs_sparse")
            # Compare against rolling RT directly
            _, days_data = spb.load_normalized_prices(csv_path, None, "auto")
            rolling_rt = spb.run_series_dispatch(days_data, "rt", res["data_quality"]["node"], res["params"])
            self.assertGreater(
                res["scenarios"]["rt_upper_bound"]["sample_revenue_yuan"],
                rolling_rt["total_revenue_yuan"] + 1000.0,
            )
            _assert_soc_invariants(self, res, out_dir / "daily_dispatch_schedule.csv")

    def test_battery_side_one_cycle_cap_and_tariff_surcharges(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            csv_path = Path(tmp) / "surcharge.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "日前出清价格"])
                # Two distinct valleys (10, 20) and peaks (400, 500) so unconstrained cycles would exceed 1
                for s in range(96):
                    if 8 <= s <= 15:
                        p = 10.0
                    elif 24 <= s <= 31:
                        p = 400.0
                    elif 44 <= s <= 51:
                        p = 20.0
                    elif 72 <= s <= 79:
                        p = 500.0
                    else:
                        p = 200.0
                    w.writerow(["2025-09-01", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", p])
            out_base = Path(tmp) / "base"
            res_base = spb.run_backtest(
                csv_path, out_base, power_mw=160.0, energy_mwh=640.0, dod=1.0, eta_c=1.0, eta_d=0.85,
                horizon="daily_reset", max_daily_cycles=1.0,
            )
            sched = list(csv.DictReader((out_base / "daily_dispatch_schedule.csv").read_text(encoding="utf-8-sig").splitlines()))
            # Battery-side 1-cycle cap: discharge_mwh <= E_max * eta_d = 640 * 0.85 = 544.0 MWh
            self.assertLessEqual(float(sched[0]["discharge_mwh"]), 544.0 + 1e-2)
            self.assertAlmostEqual(float(sched[0]["discharge_mwh"]), 544.0, places=1)

            out_sur = Path(tmp) / "sur"
            res_sur = spb.run_backtest(
                csv_path, out_sur, power_mw=160.0, energy_mwh=640.0, dod=1.0, eta_c=1.0, eta_d=0.85,
                horizon="daily_reset", max_daily_cycles=1.0,
                charge_loss_rate=0.0231, charge_surcharge=157.325, discharge_adder=69.3,
            )
            self.assertEqual(res_sur["params"]["charge_loss_rate"], 0.0231)
            self.assertEqual(res_sur["params"]["charge_surcharge"], 157.325)
            self.assertEqual(res_sur["params"]["discharge_adder"], 69.3)
            # Net surcharge reduces revenue since charge_surcharge > discharge_adder * 0.85
            self.assertLess(
                res_sur["scenarios"]["da_causal_baseline"]["sample_revenue_yuan"],
                res_base["scenarios"]["da_causal_baseline"]["sample_revenue_yuan"],
            )

    def test_numpy_dp_fallback_enforces_cycle_cap_and_stress_one_cycle(self) -> None:
        import builtins

        real_import = builtins.__import__

        def block_scipy(name, *args, **kwargs):
            if name == "scipy" or name.startswith("scipy."):
                raise ImportError("simulated missing scipy")
            return real_import(name, *args, **kwargs)

        with tempfile.TemporaryDirectory() as tmp:
            # 1) Two-cycle day with strict max_daily_cycles=0.25 (battery-side <= 10 MWh, grid-side <= 8.5 MWh)
            two_cyc_csv = Path(tmp) / "two_cyc.csv"
            with two_cyc_csv.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "实时出清价格"])
                for s in range(96):
                    p = 10.0 if 8 <= s <= 15 else (500.0 if 24 <= s <= 31 else (20.0 if 48 <= s <= 55 else (600.0 if 72 <= s <= 79 else 200.0)))
                    w.writerow(["2026-02-01", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", p])

            # 2) Flat inverted day (100 yuan/MWh all day): forced 1 cycle loses 40*100 - 34*100 = -600 yuan
            flat_csv = Path(tmp) / "flat.csv"
            with flat_csv.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "实时出清价格"])
                for s in range(96):
                    w.writerow(["2026-01-01", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", 100.0])

            out_sp_2c, out_fb_2c = Path(tmp) / "sp_2c", Path(tmp) / "fb_2c"
            out_sp_fl, out_fb_fl = Path(tmp) / "sp_fl", Path(tmp) / "fb_fl"
            out_infeas = Path(tmp) / "fb_infeas"

            res_sp_2c = spb.run_backtest(
                two_cyc_csv, out_sp_2c, power_mw=20.0, energy_mwh=40.0, dod=1.0, eta_c=1.0, eta_d=0.85,
                max_daily_cycles=0.25, horizon="daily_reset",
            )
            res_sp_fl = spb.run_backtest(
                flat_csv, out_sp_fl, power_mw=20.0, energy_mwh=40.0, dod=1.0, eta_c=1.0, eta_d=0.85,
                max_daily_cycles=0.25, horizon="daily_reset",
            )

            builtins.__import__ = block_scipy
            try:
                res_fb_2c = spb.run_backtest(
                    two_cyc_csv, out_fb_2c, power_mw=20.0, energy_mwh=40.0, dod=1.0, eta_c=1.0, eta_d=0.85,
                    max_daily_cycles=0.25, horizon="daily_reset",
                )
                res_fb_fl = spb.run_backtest(
                    flat_csv, out_fb_fl, power_mw=20.0, energy_mwh=40.0, dod=1.0, eta_c=1.0, eta_d=0.85,
                    max_daily_cycles=0.25, horizon="daily_reset",
                )
                # 3) Physically infeasible 1-cycle Stress A (1 MW / 100 MWh cannot complete 1 cycle in 24h) -> N/A
                res_infeas = spb.run_backtest(
                    flat_csv, out_infeas, power_mw=1.0, energy_mwh=100.0, dod=1.0, eta_c=1.0, eta_d=0.85,
                    max_daily_cycles=1.0, horizon="daily_reset",
                )
            finally:
                builtins.__import__ = real_import

            self.assertEqual(res_fb_2c["solver_info"]["solver"], "numpy_dp_fallback")
            self.assertFalse(res_fb_2c["solver_info"]["cycle_cap_unenforced"])
            self.assertEqual(res_fb_2c["solver_info"]["cycle_cap_violations"], 0)
            sched_fb = list(csv.DictReader((out_fb_2c / "daily_dispatch_schedule.csv").read_text(encoding="utf-8-sig").splitlines()))
            self.assertAlmostEqual(float(sched_fb[0]["discharge_mwh"]), 8.5, places=3)
            self.assertAlmostEqual(
                res_fb_2c["scenarios"]["rt_upper_bound"]["sample_revenue_yuan"],
                res_sp_2c["scenarios"]["rt_upper_bound"]["sample_revenue_yuan"],
                places=2,
            )
            self.assertIn("NumPy离散DP近似", (out_fb_2c / "spot.table.md").read_text(encoding="utf-8"))
            _assert_soc_invariants(self, res_fb_2c, out_fb_2c / "daily_dispatch_schedule.csv")

            # Flat day Stress A matches SciPy exactly (-600 yuan) instead of bogus 0
            self.assertEqual(res_fb_fl["scenarios"]["stress_a_passive_inverted"]["status"], "computed")
            self.assertAlmostEqual(
                res_fb_fl["scenarios"]["stress_a_passive_inverted"]["sample_revenue_yuan"],
                res_sp_fl["scenarios"]["stress_a_passive_inverted"]["sample_revenue_yuan"],
                places=2,
            )
            self.assertAlmostEqual(res_fb_fl["scenarios"]["stress_a_passive_inverted"]["sample_revenue_yuan"], -600.0, places=2)

            # Infeasible 1-cycle Stress A fails closed to N/A for both Stress A and Stress B
            self.assertEqual(res_infeas["scenarios"]["stress_a_passive_inverted"]["status"], "N/A")
            self.assertEqual(res_infeas["scenarios"]["stress_b_assessment"]["status"], "N/A")


if __name__ == "__main__":
    unittest.main()
