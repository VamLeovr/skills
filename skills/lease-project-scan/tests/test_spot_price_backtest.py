from __future__ import annotations

import csv
import datetime as dt
import json
import math
import random
import re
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
            res = spb.run_backtest(csv_path, out_dir, no_negative_discharge=False)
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
                horizon="daily_reset", max_daily_cycles=1.0, da_realization_beta=1.0,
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

    def test_t1_negative_price_no_discharge_and_allow_override(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            csv_path = t / "neg_t1.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "日前出清价格", "实时出清价格"])
                for s in range(96):
                    p = -40.0 if 36 <= s <= 55 else (200.0 if 72 <= s <= 83 else 80.0)
                    w.writerow(["2026-01-01", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", p, p])
                # Day 2: flat all-negative inverted day so Stress A forced 1-cycle still solves cleanly
                for s in range(96):
                    w.writerow(["2026-01-02", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", -40.0, -40.0])

            out_def = t / "out_def"
            rc_def = spb.main(["--input", str(csv_path), "--out-dir", str(out_def), "--horizon", "daily_reset"])
            self.assertEqual(rc_def, 0)
            res_def = json.loads((out_def / "backtest_summary.json").read_text(encoding="utf-8"))
            self.assertTrue(res_def["params"]["no_negative_discharge"])
            self.assertEqual(res_def["solver_info"]["chatter_reversals_count"], 0)
            self.assertEqual(res_def["scenarios"]["stress_a_passive_inverted"]["status"], "computed")

            html = (out_def / "spot_audit_dashboard.html").read_text(encoding="utf-8")
            m = re.search(r"const D = (\{.*?\});\n", html)
            self.assertIsNotNone(m)
            d_def = json.loads(m.group(1))
            pd_day0 = d_def["scenarios_trace"]["da_causal_baseline"]["days"][0]["pd"]
            for s in range(36, 56):
                self.assertEqual(pd_day0[s], 0.0)
            rows = list(csv.DictReader((out_def / "daily_dispatch_schedule.csv").read_text(encoding="utf-8-sig").splitlines()))
            self.assertEqual(list(rows[0].keys()), spb.DAILY_CSV_HEADER)
            self.assertEqual(int(rows[0]["chatter_reversals"]), 0)
            _assert_soc_invariants(self, res_def, out_def / "daily_dispatch_schedule.csv")

            out_allow = t / "out_allow"
            rc_allow = spb.main(["--input", str(csv_path), "--out-dir", str(out_allow), "--horizon", "daily_reset", "--allow-negative-discharge"])
            self.assertEqual(rc_allow, 0)
            res_allow = json.loads((out_allow / "backtest_summary.json").read_text(encoding="utf-8"))
            self.assertFalse(res_allow["params"]["no_negative_discharge"])
            self.assertGreater(res_allow["scenarios"]["da_causal_baseline"]["sample_revenue_yuan"], res_def["scenarios"]["da_causal_baseline"]["sample_revenue_yuan"])
            self.assertGreater(res_allow["solver_info"]["chatter_reversals_count"] + res_allow["solver_info"]["milp_days_count"], 0)
            self.assertEqual(res_allow["scenarios"]["stress_a_passive_inverted"]["status"], "computed")

    def test_t2_dual_input_wide_long_outer_merge_and_rt_upsampling(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            da_csv = t / "日前节点电价_合成甲站_LONG.csv"
            with da_csv.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["时间", "节点价格-平均值"])
                for d_str in ("2026-03-01", "2026-03-02", "2026-03-03"):
                    for s in range(96):
                        p = 50.0 if 40 <= s <= 55 else (400.0 if 72 <= s <= 83 else 200.0)
                        w.writerow([f"{d_str} {(s * 15) // 60:02d}:{(s * 15) % 60:02d}:00", p])

            rt_xlsx = t / "实时节点电价_合成甲站_按日宽表.xlsx"
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "数据"
            ws.append(["日期"] + [f"{h:02d}:00:00" for h in range(24)])
            ws.append(["2026-03-01"] + [30.0 if 10 <= h <= 13 else (500.0 if 18 <= h <= 20 else 220.0) for h in range(24)])
            ws.append(["2026-03-02"] + [None if h == 3 else 220.0 for h in range(24)])
            ws.append(["2026-03-04"] + [240.0 for _ in range(24)])
            wb.save(rt_xlsx)

            with self.assertRaises(ValueError):
                spb.run_backtest(input_path=da_csv, da_input_path=da_csv, out_dir=t / "bad1")
            with self.assertRaises(ValueError):
                spb.run_backtest(out_dir=t / "bad2")
            self.assertNotEqual(spb.main(["--out-dir", str(t / "bad_cli")]), 0)

            out_dir = t / "dual_out"
            rc = spb.main(["--da-input", str(da_csv), "--rt-input", str(rt_xlsx), "--out-dir", str(out_dir)])
            self.assertEqual(rc, 0)
            res = json.loads((out_dir / "backtest_summary.json").read_text(encoding="utf-8"))
            self.assertEqual(res["data_quality"]["node"], "合成甲站")
            self.assertEqual(res["data_quality"]["calendar_days"], 4)
            self.assertEqual(res["data_quality"]["valid_complete_days"], 1)
            self.assertEqual(res["data_quality"]["incomplete_days"], ["2026-03-02", "2026-03-03", "2026-03-04"])
            self.assertFalse(res["data_quality"]["da_upsampled_from_hourly"])
            self.assertTrue(res["data_quality"]["rt_upsampled_from_hourly"])
            self.assertIn("小时数据扩频(DA=否, RT=是)", (out_dir / "spot.table.md").read_text(encoding="utf-8"))
            _assert_soc_invariants(self, res, out_dir / "daily_dispatch_schedule.csv")

    def test_t3_fm_capacity_split_and_bilateral_fees(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            csv_path = t / "fee_split.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "日前出清价格"])
                for s in range(96):
                    p = 100.0 if s < 4 else (500.0 if 4 <= s < 8 else 250.0)
                    w.writerow(["2026-04-01", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", p])

            with self.assertRaises(ValueError):
                spb.run_backtest(csv_path, t / "bad_fm", fm_reserved_mw=20.0, fm_reserved_ratio=0.2)
            self.assertNotEqual(spb.main(["--input", str(csv_path), "--out-dir", str(t / "bad_cli"), "--fm-reserved-mw", "20", "--fm-reserved-ratio", "0.2"]), 0)
            with self.assertRaises(ValueError):
                spb.run_backtest(csv_path, t / "bad_loss", discharge_loss_rate=0.5)

            out_mw = t / "fm_mw"
            out_ratio = t / "fm_ratio"
            res_mw = spb.run_backtest(csv_path, out_mw, power_mw=100.0, energy_mwh=200.0, fm_reserved_mw=20.0)
            res_ratio = spb.run_backtest(csv_path, out_ratio, power_mw=100.0, energy_mwh=200.0, fm_reserved_ratio=0.2)
            self.assertEqual(res_mw["params"]["power_mw"], 80.0)
            self.assertEqual(res_mw["params"]["energy_mwh"], 160.0)
            self.assertEqual(res_mw["params"]["fm_reserved_mw"], 20.0)
            self.assertEqual(res_mw["params"]["fm_reserved_mwh"], 40.0)
            self.assertAlmostEqual(res_mw["scenarios"]["da_causal_baseline"]["sample_revenue_yuan"], res_ratio["scenarios"]["da_causal_baseline"]["sample_revenue_yuan"], places=2)
            self.assertIn("全站 100 MW / 200 MWh -> 现货 80 MW / 160 MWh（已扣调频预留 20 MW / 40 MWh）", (out_mw / "spot.table.md").read_text(encoding="utf-8"))

            out_bare = t / "bare"
            res_bare = spb.run_backtest(csv_path, out_bare, power_mw=100.0, energy_mwh=100.0, dod=1.0, eta_c=1.0, eta_d=1.0, horizon="daily_reset", max_daily_cycles=1.0)
            self.assertAlmostEqual(res_bare["scenarios"]["da_causal_baseline"]["sample_revenue_yuan"], 40000.0, places=2)
            self.assertIn("裸节点价差口径", (out_bare / "spot.table.md").read_text(encoding="utf-8"))

            out_fee = t / "fee"
            rc = spb.main([
                "--input", str(csv_path), "--out-dir", str(out_fee), "--power-mw", "100", "--energy-mwh", "100",
                "--dod", "1.0", "--rte", "1.0", "--horizon", "daily_reset", "--max-daily-cycles", "1.0",
                "--charge-loss-rate", "0.05", "--discharge-loss-rate", "0.04", "--charge-surcharge", "30", "--discharge-adder", "20",
            ])
            self.assertEqual(rc, 0)
            res_fee = json.loads((out_fee / "backtest_summary.json").read_text(encoding="utf-8"))
            self.assertEqual(res_fee["params"]["discharge_loss_rate"], 0.04)
            self.assertAlmostEqual(res_fee["scenarios"]["da_causal_baseline"]["sample_revenue_yuan"], 36500.0, places=2)
            self.assertIn("含双侧附加", (out_fee / "spot.table.md").read_text(encoding="utf-8"))
            m = re.search(r"const D = (\{.*?\});\n", (out_fee / "spot_audit_dashboard.html").read_text(encoding="utf-8"))
            d_fee = json.loads(m.group(1))
            self.assertAlmostEqual(d_fee["scenarios_trace"]["da_causal_baseline"]["days"][0]["be_price"], 119.79, places=2)

    def test_t4_dashboard_html_c1_limits_rt_only_and_manifest_hook(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            run_dir = t / "run_01"
            run_dir.mkdir(parents=True)
            manifest_path = run_dir / "file_manifest.json"
            manifest_path.write_text(json.dumps({"schema_version": "lps_manifest.v3", "run": {"executed_modules": {}}}, ensure_ascii=False), encoding="utf-8")

            c1_path = t / "c1_results.json"
            c1_path.write_text(json.dumps({
                "scenarios": [
                    {"scenario_id": "TEST-TX-SUM", "monitored_object": "测试断面", "composite_status": "charge_exceeded", "charge": {"status": "exceeded", "restricted_power_mw": 30.0}, "discharge": {"status": "within_limit", "restricted_power_mw": 0.0}},
                    {"scenario_id": "TEST-LINE-WIN", "monitored_object": "测试线路", "composite_status": "discharge_exceeded", "charge": {"status": "within_limit", "restricted_power_mw": 0.0}, "discharge": {"status": "exceeded", "restricted_power_mw": 10.0}},
                ]
            }, ensure_ascii=False), encoding="utf-8")

            csv_dual = t / "dual_xss.csv"
            with csv_dual.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["节点名称", "日期", "时点", "日前出清价格", "实时出清价格"])
                for s in range(96):
                    p = 50.0 if 40 <= s <= 55 else (450.0 if 72 <= s <= 83 else 200.0)
                    w.writerow(["</script>测试站", "2026-05-01", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", p, p * 1.1])
                for s in range(96):
                    w.writerow(["</script>测试站", "2026-05-02", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", 250.0, 250.0])

            out_mod = run_dir / "modules" / "spot_backtest"
            res = spb.run_backtest(csv_dual, out_mod, fm_reserved_mw=20.0, c1_summary_path=c1_path)
            html = (out_mod / "spot_audit_dashboard.html").read_text(encoding="utf-8")
            self.assertNotIn("http://", html)
            self.assertNotIn("https://", html)
            self.assertNotIn("</script>测试站", html)
            m = re.search(r"const D = (\{.*?\});\n", html)
            self.assertIsNotNone(m)
            d_obj = json.loads(m.group(1))
            self.assertEqual(d_obj["meta"]["node"], "</script>测试站")
            self.assertTrue(d_obj["c1_limits"]["present"])
            self.assertTrue(d_obj["c1_limits"]["charge_binding"])
            self.assertEqual(d_obj["c1_limits"]["charge_limit_mw"], 50.0)
            self.assertTrue(d_obj["c1_limits"]["discharge_binding"])
            self.assertEqual(d_obj["c1_limits"]["discharge_limit_mw"], 70.0)
            self.assertEqual(len(d_obj["days_prices"]), 2)
            stress_days = d_obj["scenarios_trace"]["stress_a_passive_inverted"]["days"]
            self.assertEqual(stress_days[0], {"same_as_base": True})
            self.assertFalse(stress_days[1]["same_as_base"])
            self.assertEqual(len(stress_days[1]["pc"]), 96)
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            self.assertEqual(manifest["run"]["executed_modules"]["spot_backtest"]["status"], "ready")

            # RT-only sample grays out DA in dashboard trace
            csv_rt = t / "rt_only.csv"
            with csv_rt.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "实时出清价格"])
                for s in range(96):
                    w.writerow(["2026-06-01", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", 40.0 if 40 <= s <= 55 else 350.0])
            out_rt = t / "out_rt"
            spb.run_backtest(csv_rt, out_rt)
            m_rt = re.search(r"const D = (\{.*?\});\n", (out_rt / "spot_audit_dashboard.html").read_text(encoding="utf-8"))
            d_rt = json.loads(m_rt.group(1))
            self.assertFalse(d_rt["meta"]["has_da"])
            self.assertFalse(d_rt["scenarios_trace"]["da_causal_baseline"]["available"])
            self.assertTrue(d_rt["scenarios_trace"]["rt_upper_bound"]["available"])
            self.assertEqual(d_rt["scenarios_trace"]["stress_a_passive_inverted"]["base_key"], "rt_upper_bound")
            self.assertEqual(res["c1_limits"]["charge_limit_mw"], 50.0)

    def test_t9_chatter_reversals_valley_peak_vs_oscillation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            # 1) Normal midday valley 12:00-14:00 chg -> 14:00-16:00 dis, plus 2-cycle day -> 0 chatter
            csv_norm = t / "norm_t9.csv"
            with csv_norm.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "日前出清价格"])
                for s in range(96):
                    p = 20.0 if 48 <= s <= 55 else (500.0 if 56 <= s <= 63 else 200.0)
                    w.writerow(["2026-06-01", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", p])
                for s in range(96):
                    p = 15.0 if 8 <= s <= 15 else (420.0 if 32 <= s <= 39 else (25.0 if 48 <= s <= 55 else (520.0 if 76 <= s <= 83 else 200.0)))
                    w.writerow(["2026-06-02", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", p])
            res_norm = spb.run_backtest(csv_norm, t / "out_norm", horizon="daily_reset")
            self.assertEqual(res_norm["solver_info"]["chatter_reversals_count"], 0)

            # Direct boundary check: 11:00-11:30 chg -> 11:30-12:00 dis (2 slots) -> 12:00-13:00 chg => 1
            p_c, p_d = spb.np.zeros(96), spb.np.zeros(96)
            p_c[44:46] = 50.0; p_d[46:48] = 50.0; p_c[48:52] = 50.0
            self.assertEqual(spb._count_chatter_reversals(p_c, p_d), 1)

            # 2) Negative-price oscillation under --allow-negative-discharge => chatter >= 1
            csv_neg = t / "neg_t9.csv"
            with csv_neg.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "日前出清价格"])
                for s in range(96):
                    # Alternating deep negative & less-negative slots encourage rapid back-and-forth burn when allowed
                    if 40 <= s <= 55:
                        p = -80.0 if (s % 2 == 0) else -10.0
                    else:
                        p = 200.0
                    w.writerow(["2026-06-03", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", p])
            out_neg = t / "out_neg"
            rc = spb.main(["--input", str(csv_neg), "--out-dir", str(out_neg), "--horizon", "daily_reset", "--allow-negative-discharge"])
            self.assertEqual(rc, 0)
            res_neg = json.loads((out_neg / "backtest_summary.json").read_text(encoding="utf-8"))
            self.assertGreaterEqual(res_neg["solver_info"]["chatter_reversals_count"], 1)

    def test_t10_c1_default_unenforced_and_window_hard_cap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            c1_path = t / "c1_results.json"
            c1_path.write_text(json.dumps({
                "scenarios": [
                    {"scenario_id": "S-SUM", "monitored_object": "测试主变", "composite_status": "charge_exceeded",
                     "restricted_charge_mw": 60.0, "charge": {"status": "exceeded", "restricted_power_mw": 60.0},
                     "discharge": {"status": "within_limit", "restricted_power_mw": 0.0}},
                ]
            }, ensure_ascii=False), encoding="utf-8")

            csv_path = t / "c1_days.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "日前出清价格", "实时出清价格"])
                for d_str in ("2026-06-15", "2026-12-15"):
                    for s in range(96):
                        # 00:00-02:00 (0..7) valley1, 08:00-10:00 (32..39) peak1, 12:00-14:00 (48..55) valley2, 19:00-21:00 (76..83) peak2
                        if 0 <= s <= 7:
                            p = 20.0
                        elif 32 <= s <= 39:
                            p = 450.0
                        elif 48 <= s <= 55:
                            p = 10.0
                        elif 76 <= s <= 83:
                            p = 500.0
                        else:
                            p = 250.0
                        w.writerow([d_str, f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", p, p])

            # Baseline without --c1-summary
            res_base = spb.run_backtest(csv_path, t / "base", power_mw=100.0, energy_mwh=200.0, horizon="daily_reset")

            # 1) --c1-summary only (default: NOT enforced in LP)
            out_ref = t / "ref"
            rc_ref = spb.main(["--input", str(csv_path), "--out-dir", str(out_ref), "--power-mw", "100", "--energy-mwh", "200", "--horizon", "daily_reset", "--c1-summary", str(c1_path)])
            self.assertEqual(rc_ref, 0)
            res_ref = json.loads((out_ref / "backtest_summary.json").read_text(encoding="utf-8"))
            self.assertFalse(res_ref["c1_limits"]["enforced_in_lp"])
            self.assertAlmostEqual(res_ref["scenarios"]["da_causal_baseline"]["sample_revenue_yuan"], res_base["scenarios"]["da_causal_baseline"]["sample_revenue_yuan"], places=2)
            self.assertIn("未在LP硬截断", (out_ref / "spot.table.md").read_text(encoding="utf-8"))
            m_ref = re.search(r"const D = (\{.*?\});\n", (out_ref / "spot_audit_dashboard.html").read_text(encoding="utf-8"))
            self.assertIsNotNone(m_ref)
            d_ref = json.loads(m_ref.group(1))
            self.assertEqual(d_ref["c1_limits"]["charge_limit_mw"], 40.0)
            self.assertFalse(d_ref["c1_limits"]["enforced_in_lp"])

            # 2) --c1-summary + --enforce-c1-cap --c1-months 6 --c1-hours 10-22
            out_cap = t / "cap"
            rc_cap = spb.main([
                "--input", str(csv_path), "--out-dir", str(out_cap), "--power-mw", "100", "--energy-mwh", "200",
                "--horizon", "daily_reset", "--c1-summary", str(c1_path), "--enforce-c1-cap", "--c1-months", "6", "--c1-hours", "10-22",
            ])
            self.assertEqual(rc_cap, 0)
            res_cap = json.loads((out_cap / "backtest_summary.json").read_text(encoding="utf-8"))
            self.assertTrue(res_cap["c1_limits"]["enforced_in_lp"])
            self.assertIn("LP硬截断已启用", (out_cap / "spot.table.md").read_text(encoding="utf-8"))
            m_cap = re.search(r"const D = (\{.*?\});\n", (out_cap / "spot_audit_dashboard.html").read_text(encoding="utf-8"))
            self.assertIsNotNone(m_cap)
            d_cap = json.loads(m_cap.group(1))
            pc_jun = d_cap["scenarios_trace"]["da_causal_baseline"]["days"][0]["pc"]
            pc_dec = d_cap["scenarios_trace"]["da_causal_baseline"]["days"][-1]["pc"]
            # June 10:00-22:00 (slots 40..87) capped <= 40.0 MW
            self.assertLessEqual(max(pc_jun[40:88]), 40.0 + 1e-4)
            # June 00:00-06:00 (slots 0..23) still allowed > 40.0 MW
            self.assertGreater(max(pc_jun[0:24]), 40.0)
            # December 10:00-22:00 (slots 40..87) NOT capped > 40.0 MW
            self.assertGreater(max(pc_dec[40:88]), 40.0)
            self.assertLess(res_cap["scenarios"]["da_causal_baseline"]["sample_revenue_yuan"], res_ref["scenarios"]["da_causal_baseline"]["sample_revenue_yuan"])

            # 3) --enforce-c1-cap without --c1-summary -> non-zero error
            self.assertNotEqual(spb.main(["--input", str(csv_path), "--out-dir", str(t / "bad_cap"), "--enforce-c1-cap"]), 0)
            with self.assertRaises(ValueError):
                spb.run_backtest(csv_path, t / "bad_cap2", enforce_c1_cap=True)

    def test_t11_dashboard_root_mirror_delivery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            csv_path = t / "mirror.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "日前出清价格", "实时出清价格"])
                for s in range(96):
                    p = 50.0 if 40 <= s <= 55 else (420.0 if 72 <= s <= 83 else 200.0)
                    w.writerow(["2026-05-01", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", p, p * 1.05])

            run_root = t / "run"
            # 1) Primary modules/spot_backtest -> root 储能现货回测审计看板.html
            out_main = run_root / "modules" / "spot_backtest"
            spb.run_backtest(csv_path, out_main)
            mod_html = out_main / "spot_audit_dashboard.html"
            root_html = run_root / "储能现货回测审计看板.html"
            self.assertTrue(mod_html.is_file())
            self.assertTrue(root_html.is_file())
            self.assertEqual(mod_html.read_text(encoding="utf-8"), root_html.read_text(encoding="utf-8"))

            # 2) Variant modules/spot_backtest_baseline -> root 储能现货回测审计看板_baseline.html
            out_var = run_root / "modules" / "spot_backtest_baseline"
            spb.run_backtest(csv_path, out_var)
            var_mod_html = out_var / "spot_audit_dashboard.html"
            var_root_html = run_root / "储能现货回测审计看板_baseline.html"
            self.assertTrue(var_mod_html.is_file())
            self.assertTrue(var_root_html.is_file())
            self.assertEqual(var_mod_html.read_text(encoding="utf-8"), var_root_html.read_text(encoding="utf-8"))

            # 3) Standalone output dir (parent != modules) -> must NOT write mirror in parent
            out_standalone = t / "standalone_out"
            spb.run_backtest(csv_path, out_standalone)
            self.assertTrue((out_standalone / "spot_audit_dashboard.html").is_file())
            self.assertEqual(list(t.glob("储能现货回测审计看板*.html")), [])

    def test_v35_beta_homogeneity_and_auto_calibration(self) -> None:
        rng = random.Random(2026)
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            csv_path = t / "homo.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "日前出清价格", "实时出清价格"])
                for d_off in range(3):
                    d_str = (dt.date(2026, 7, 1) + dt.timedelta(days=d_off)).isoformat()
                    for s in range(96):
                        base = 60.0 if 40 <= s <= 55 else (460.0 if 72 <= s <= 83 else 210.0)
                        da = round(base + rng.uniform(-12.0, 12.0), 2)
                        rt = round(base + rng.uniform(-35.0, 35.0), 2)
                        w.writerow([d_str, f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", da, rt])
            res_2h = spb.run_backtest(csv_path, t / "o2h", power_mw=100.0, energy_mwh=200.0, compute_two_stage=False)
            res_4h = spb.run_backtest(csv_path, t / "o4h", power_mw=100.0, energy_mwh=400.0, compute_two_stage=False)
            self.assertEqual(res_2h["params"]["da_realization_beta_default"], 0.85)
            self.assertEqual(res_4h["params"]["da_realization_beta_default"], 0.90)
            res_scaled_lp = spb.run_backtest(csv_path, t / "oscaled", power_mw=85.0, energy_mwh=170.0, da_realization_beta=1.0, compute_two_stage=False)
            r_beta = res_2h["scenarios"]["da_realized_baseline"]["sample_revenue_yuan"]
            r_true = res_scaled_lp["scenarios"]["da_causal_baseline"]["sample_revenue_yuan"]
            self.assertAlmostEqual(r_beta, r_true, delta=max(1.0, abs(r_true) * 1e-6))
            # CSV matches da_realized_baseline (beta0=0.85)
            csv_sum = sum(float(r["realized_revenue_yuan"]) for r in csv.DictReader((t / "o2h" / "daily_dispatch_schedule.csv").read_text(encoding="utf-8-sig").splitlines()))
            self.assertAlmostEqual(csv_sum, r_beta, places=1)
            _assert_soc_invariants(self, res_2h, t / "o2h" / "daily_dispatch_schedule.csv")

    def test_v35_dual_envelope_milp_constructive_bound_and_payload_fields(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            csv_path = t / "dual_env.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "日前出清价格", "实时出清价格"])
                # Construct slots where DA < RT and RT < DA to trigger d_dual > c_dual
                for d_str in ("2026-08-01", "2026-08-02"):
                    for s in range(96):
                        da = 60.0 if 36 <= s <= 51 else (520.0 if 68 <= s <= 83 else 220.0)
                        rt = 480.0 if 36 <= s <= 43 else (20.0 if 44 <= s <= 55 else (620.0 if 72 <= s <= 83 else 180.0))
                        w.writerow([d_str, f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", da, rt])
            out_dir = t / "out"
            res = spb.run_backtest(csv_path, out_dir, charge_loss_rate=0.0467, charge_surcharge=179.4, discharge_adder=84.3)
            sc = res["scenarios"]
            self.assertEqual(tuple(sc.keys()), spb.CANONICAL_SCENARIO_KEYS)
            self.assertGreaterEqual(sc["joint_clearing_upper_bound"]["sample_revenue_yuan"], max(sc["da_causal_baseline"]["sample_revenue_yuan"], sc["rt_upper_bound"]["sample_revenue_yuan"]) - 1e-2)
            self.assertGreaterEqual(sc["joint_clearing_upper_bound"]["lp_relaxation_wan"], sc["joint_clearing_upper_bound"]["annual_revenue_wan"] - 0.02)
            self.assertEqual(res["solver_info"]["soc_violations"], 0)
            m = re.search(r"const D = (\{.*?\});\n", (out_dir / "spot_audit_dashboard.html").read_text(encoding="utf-8"))
            self.assertIsNotNone(m)
            d_obj = json.loads(m.group(1))
            jt = d_obj["scenarios_trace"]["joint_clearing_upper_bound"]
            self.assertTrue(jt["available"])
            for k in ("da_chg_slots", "rt_chg_slots", "da_dis_slots", "rt_dis_slots", "milp_days", "milp_fail_days"):
                self.assertIn(k, jt["kpis"])
            day0 = jt["days"][0]
            self.assertEqual(len(day0["mc"]), 96)
            self.assertEqual(len(day0["md"]), 96)
            self.assertTrue(set(day0["mc"]).issubset({"0", "1", "2"}))
            self.assertNotIn("soc", day0)
            self.assertIn("soc96", day0)
            for tk in ("da_causal_baseline", "rt_upper_bound", "joint_clearing_upper_bound"):
                for fk in ("chg_cost_raw", "chg_cost_eff", "dis_rev_raw", "dis_rev_eff"):
                    self.assertIn(fk, d_obj["scenarios_trace"][tk]["days"][0])

    def test_v35_two_stage_leg_loss_negative_rt_and_daily_reset(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            # 1) Non-negative RT with bilateral fees & line-loss -> exact alpha=0 and alpha=1 parity
            csv_pos = t / "pos_2s.csv"
            with csv_pos.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "日前出清价格", "实时出清价格"])
                for d_str in ("2026-09-01", "2026-09-02"):
                    for s in range(96):
                        da = 90.0 if 40 <= s <= 55 else (520.0 if 72 <= s <= 83 else 260.0)
                        rt = 40.0 if 44 <= s <= 59 else (640.0 if 76 <= s <= 87 else 240.0)
                        w.writerow([d_str, f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", da, rt])
            res_pos = spb.run_backtest(csv_pos, t / "out_pos", charge_loss_rate=0.0467, discharge_loss_rate=0.02, charge_surcharge=120.0, discharge_adder=60.0)
            ts = res_pos["two_stage_comparison"]
            self.assertEqual(ts["status"], "computed")
            self.assertEqual(ts["infeasible_days"], 0)
            r_da_b = res_pos["scenarios"]["da_realized_baseline"]["sample_revenue_yuan"]
            r_rt = res_pos["scenarios"]["rt_upper_bound"]["sample_revenue_yuan"]
            self.assertAlmostEqual(ts["levels"][0]["two_stage_sample_yuan"], r_da_b, delta=0.02)
            self.assertAlmostEqual(ts["levels"][-1]["two_stage_sample_yuan"], r_rt + ts["k_lock_yuan"], delta=0.05)

            # 2) Negative RT when DA discharged -> 0 infeasibility & R_2S(1) >= RT* + K - tol, also test daily_reset
            csv_neg = t / "neg_2s.csv"
            with csv_neg.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "日前出清价格", "实时出清价格"])
                for d_str in ("2026-09-03", "2026-09-04"):
                    for s in range(96):
                        da = 60.0 if 40 <= s <= 51 else (480.0 if 72 <= s <= 83 else 200.0)
                        rt = -50.0 if 72 <= s <= 77 else (50.0 if 40 <= s <= 51 else (520.0 if 78 <= s <= 87 else 180.0))
                        w.writerow([d_str, f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", da, rt])
            for hz in ("continuous_rolling", "daily_reset"):
                res_n = spb.run_backtest(csv_neg, t / f"out_neg_{hz}", horizon=hz)
                ts_n = res_n["two_stage_comparison"]
                self.assertEqual(ts_n["status"], "computed")
                self.assertEqual(ts_n["infeasible_days"], 0)
                self.assertAlmostEqual(ts_n["levels"][0]["two_stage_sample_yuan"], res_n["scenarios"]["da_realized_baseline"]["sample_revenue_yuan"], delta=0.02)
                self.assertGreaterEqual(ts_n["levels"][-1]["two_stage_sample_yuan"], res_n["scenarios"]["rt_upper_bound"]["sample_revenue_yuan"] + ts_n["k_lock_yuan"] - 1.0)

    def test_v35_stress_scalars_and_net_simultaneous(self) -> None:
        # 1) Verify _net_simultaneous preserves exact SOC & bounds
        pc = spb.np.array([100.0, 20.0, 0.0]); pd = spb.np.array([10.0, 80.0, 0.0])
        ec, ed = 0.92, 0.92
        nc, nd = spb._net_simultaneous(pc, pd, ec, ed)
        self.assertTrue(spb.np.all((nc <= 1e-9) | (nd <= 1e-9)))
        self.assertTrue(spb.np.allclose(nc * ec - nd / ed, pc * ec - pd / ed, atol=1e-9))
        self.assertTrue(spb.np.all(nc <= pc + 1e-9) and spb.np.all(nd <= pd + 1e-9))
        # 2) Verify stress_scalars reproduce Stress A & Stress B (gross_revenue basis) at default beta0
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            csv_path = t / "st.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "日前出清价格"])
                for s in range(96):
                    w.writerow(["2026-10-01", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", 50.0 if 40 <= s <= 55 else (420.0 if 72 <= s <= 83 else 200.0)])
                for s in range(96):
                    w.writerow(["2026-10-02", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", 220.0])
            res = spb.run_backtest(csv_path, t / "out", assessment_rate=0.05, assessment_basis="gross_revenue")
            ss = res["stress_scalars"]
            b0 = res["params"]["da_realization_beta_default"]
            self.assertTrue(ss["anchor_beta_applied"])
            sa_exp = b0 * ss["normal_net_yuan"] + ss["inverted_net_yuan"]
            sg_exp = b0 * ss["normal_gross_yuan"] + ss["inverted_gross_yuan"]
            sb_exp = sa_exp - 0.05 * max(0.0, sg_exp)
            self.assertAlmostEqual(res["scenarios"]["stress_a_passive_inverted"]["sample_revenue_yuan"], sa_exp, places=1)
            self.assertAlmostEqual(res["scenarios"]["stress_b_assessment"]["sample_revenue_yuan"], sb_exp, places=1)

    def test_v35_incomplete_day_overnight_carry_csv_soc_continuity(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            csv_path = t / "carry_inc.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "日前出清价格", "实时出清价格"])
                # Day 1: cheap late night (10) -> overnight carry > 0
                for s in range(96):
                    p = 50.0 if 44 <= s <= 51 else (500.0 if 72 <= s <= 79 else (10.0 if s >= 88 else 300.0))
                    w.writerow(["2026-11-01", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", p, p * 1.05])
                # Day 2: incomplete day (only 12 slots)
                for s in range(12):
                    w.writerow(["2026-11-02", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", 200.0, 200.0])
                # Day 3: morning peak (500) discharges carried SOC
                for s in range(96):
                    p = 500.0 if 24 <= s <= 35 else 200.0
                    w.writerow(["2026-11-03", f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", p, p * 1.05])
            out_dir = t / "out"
            res = spb.run_backtest(csv_path, out_dir, horizon="continuous_rolling", terminal_value="persistent_morning", compute_two_stage=False)
            self.assertEqual(res["params"]["da_realization_beta_default"], 0.85)
            sched = list(csv.DictReader((out_dir / "daily_dispatch_schedule.csv").read_text(encoding="utf-8-sig").splitlines()))
            self.assertEqual(len(sched), 3)
            self.assertGreater(float(sched[0]["soc_end_mwh"]), 10.0)
            self.assertEqual(sched[1]["incomplete_day"], "True")
            self.assertAlmostEqual(float(sched[1]["soc_start_mwh"]), float(sched[0]["soc_end_mwh"]), places=4)
            self.assertAlmostEqual(float(sched[1]["soc_end_mwh"]), float(sched[0]["soc_end_mwh"]), places=4)
            self.assertAlmostEqual(float(sched[2]["soc_start_mwh"]), float(sched[1]["soc_end_mwh"]), places=4)
            _assert_soc_invariants(self, res, out_dir / "daily_dispatch_schedule.csv")

    def test_v35_milp_failure_netted_fallback_preserves_soc_and_zero_simul_viol(self) -> None:
        from types import SimpleNamespace
        from unittest import mock
        with tempfile.TemporaryDirectory() as tmp:
            t = Path(tmp)
            csv_path = t / "milp_fail.csv"
            with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.writer(fh)
                w.writerow(["日期", "时点", "日前出清价格", "实时出清价格"])
                # Opposite DA/RT spikes guarantee d_dual > c_dual -> force_milp=True on dual envelope
                for d_str in ("2026-11-10", "2026-11-11"):
                    for s in range(96):
                        da = 40.0 if 36 <= s <= 51 else (520.0 if 68 <= s <= 83 else 220.0)
                        rt = 480.0 if 36 <= s <= 43 else (15.0 if 44 <= s <= 55 else (620.0 if 72 <= s <= 83 else 180.0))
                        w.writerow([d_str, f"{(s * 15) // 60:02d}:{(s * 15) % 60:02d}", da, rt])
            out_dir = t / "out"
            with mock.patch("scipy.optimize.milp", return_value=SimpleNamespace(success=False, x=None)):
                res = spb.run_backtest(csv_path, out_dir, compute_two_stage=False)
            self.assertGreaterEqual(res["solver_info"]["milp_fail_days"], 1)
            self.assertEqual(res["solver_info"]["soc_violations"], 0)
            self.assertGreater(res["scenarios"]["joint_clearing_upper_bound"]["sample_revenue_yuan"], 0.0)
            m = re.search(r"const D = (\{.*?\});\n", (out_dir / "spot_audit_dashboard.html").read_text(encoding="utf-8"))
            self.assertIsNotNone(m)
            d_obj = json.loads(m.group(1))
            self.assertEqual(d_obj["audit_badges"]["simul_viol_pts"], 0)
            self.assertGreaterEqual(d_obj["audit_badges"]["milp_fail_days"], 1)
            _assert_soc_invariants(self, res, out_dir / "daily_dispatch_schedule.csv")


if __name__ == "__main__":
    unittest.main()
