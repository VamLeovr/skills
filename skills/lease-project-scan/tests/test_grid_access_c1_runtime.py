import csv
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
C1_SCRIPT = SKILL_DIR / "scripts" / "grid_access_c1.py"


def load_c1_module():
    spec = importlib.util.spec_from_file_location("lease_project_grid_access_c1", C1_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def base_row(**overrides):
    row = {
        "scenario_id": "2027-summer-n2-bishan-luntou",
        "year": "2027",
        "season": "summer_peak",
        "operation_mode": "N-2",
        "outage_equipment": "增城-碧山双回",
        "monitored_object": "碧山—沦头单回",
        "monitored_object_type": "line",
        "constraint_layer": "near_area_power_flow",
        "analysis_method": "power_flow",
        "limit_basis": "断面负载能力",
        "action": "charge",
        "storage_power_mw": "100",
        "monitored_value_type": "active_power_flow",
        "monitored_value_mw": "381",
        "limit_mw": "550",
        "reported_utilization_pct": "69",
        "evidence_id": "E-662",
        "pdf_page": "93",
        "printed_page": "82",
        "source_locator": "表6.6-2",
    }
    row.update(overrides)
    return row


def write_facts(run_dir: Path, rows, **payload_overrides):
    facts_dir = run_dir / "modules" / "grid_access"
    facts_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "source_native_headers": ["满功率放电", "满功率充电"],
        "scenario_inventory": {"status": "partial", "items": ["2027-summer-n2-bishan-luntou"]},
        "scenario_rows": rows,
    }
    payload.update(payload_overrides)
    (facts_dir / "grid_access_facts.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


class GridAccessC1RuntimeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = load_c1_module()

    def run_rows(self, rows, **payload_overrides):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            write_facts(run_dir, rows, **payload_overrides)
            assessment = self.module.run_c1(run_dir)
            with (run_dir / "modules/grid_access/c1_scenario_matrix.csv").open(encoding="utf-8") as handle:
                matrix = list(csv.DictReader(handle))
            return assessment, matrix

    def test_equal_power_pair_passes_medium_gate_and_separates_storage_power(self):
        discharge = base_row(action="discharge", monitored_value_mw="275", reported_utilization_pct="50", evidence_id="E-661")
        charge = base_row(action="charge", monitored_value_mw="381", reported_utilization_pct="69", evidence_id="E-662")
        assessment, matrix = self.run_rows([discharge, charge])

        self.assertEqual(assessment["support_status"], "supported")
        self.assertEqual(assessment["coverage_status"], "partial")
        self.assertEqual(assessment["reconciliation_status"], "clear")
        self.assertEqual(assessment["source_native_headers"], ["满功率放电", "满功率充电"])
        self.assertEqual(len(matrix), 2)
        charge_row = next(row for row in matrix if row["action"] == "charge")
        self.assertEqual(charge_row["storage_power_mw"], "100")
        self.assertEqual(charge_row["monitored_value_mw"], "381")
        self.assertEqual(charge_row["endpoint_loading_difference_mw"], "106")
        self.assertEqual(charge_row["storage_action_swing_mw"], "200")
        self.assertEqual(charge_row["endpoint_order"], "charge_endpoint_higher")
        self.assertEqual(charge_row["physical_status"], "通过，有余量")

    def test_1329_1330_is_near_boundary_with_raw_headroom_and_rounded_utilization(self):
        baseline = base_row(
            scenario_id="2028-summer-n1-zengcheng",
            year="2028",
            operation_mode="N-1",
            outage_equipment="增城站#1主变",
            monitored_object="增城#4主变",
            monitored_object_type="transformer",
            action="baseline",
            storage_power_mw="0",
            monitored_value_mw="1199",
            reported_utilization_pct="90",
            evidence_id="E-662",
        )
        charge = base_row(
            scenario_id="2028-summer-n1-zengcheng",
            year="2028",
            operation_mode="N-1",
            outage_equipment="增城站#1主变",
            monitored_object="增城#4主变",
            monitored_object_type="transformer",
            action="charge",
            monitored_value_mw="1329",
            limit_mw="1330",
            reported_utilization_pct="100",
            evidence_id="E-663",
            source_locator="表6.6-2",
        )
        assessment, matrix = self.run_rows([baseline, charge])

        self.assertEqual(assessment["support_status"], "supported")
        row = next(item for item in matrix if item["action"] == "charge")
        self.assertEqual(row["headroom_mw"], "1")
        self.assertEqual(row["physical_status"], "通过，有余量")
        self.assertEqual(row["reported_utilization_pct"], "100")
        self.assertTrue(row["calculated_utilization_pct"].startswith("99.9248"))
        self.assertEqual(row["utilization_rounding_consistent"], "true")

    def test_mismatched_charge_discharge_power_does_not_form_pair(self):
        discharge = base_row(action="discharge", storage_power_mw="80", monitored_value_mw="275", evidence_id="E-661")
        charge = base_row(action="charge", storage_power_mw="100", monitored_value_mw="381", evidence_id="E-662")
        assessment, _ = self.run_rows([discharge, charge])

        self.assertEqual(assessment["support_status"], "unsupported")
        self.assertIn("comparable_operating_points", assessment["blockers"])
        self.assertTrue(any(item["reason"] == "mismatched_charge_discharge_power_magnitudes" for item in assessment["excluded_rows"]))

    def test_signed_margin_and_narrative_conflict_are_separate_from_physical_status(self):
        baseline = base_row(
            scenario_id="2027-summer-n1-bishan-transformer",
            season="summer_peak",
            operation_mode="N-1",
            outage_equipment="碧山站主变N-1",
            monitored_object="碧山站主变",
            monitored_object_type="transformer",
            constraint_layer="station_transformer_balance",
            analysis_method="load_balance",
            limit_basis="主变N-1限值",
            action="baseline",
            storage_power_mw="0",
            monitored_value_mw="431",
            limit_mw="518",
            evidence_id="E-441",
            pdf_page="76",
            printed_page="65",
            source_locator="表4.4-6",
        )
        discharge = dict(baseline, action="discharge", storage_power_mw="100", monitored_value_mw="331", evidence_id="E-442")
        charge = dict(
            baseline,
            action="charge",
            storage_power_mw="100",
            monitored_value_mw="531",
            reported_constraint_value_mw="-13",
            constraint_value_semantics="negative_means_restricted",
            evidence_id="E-443",
        )
        assessment, matrix = self.run_rows(
            [baseline, discharge, charge],
            narrative_claims=[
                {
                    "claim_id": "N-441",
                    "text": "仅在2030年受限67MW",
                    "source_locator": "表4.4-6后正文",
                    "conflict": True,
                    "source_conflict": "2027年充电受限-13MW与正文表述不一致",
                }
            ],
        )

        self.assertEqual(assessment["support_status"], "supported")
        self.assertEqual(assessment["reconciliation_status"], "conflicted")
        charge_row = next(row for row in matrix if row["action"] == "charge")
        self.assertEqual(charge_row["physical_status"], "超限")
        self.assertEqual(charge_row["normalized_restricted_power_mw"], "13")
        self.assertEqual(charge_row["charge_vs_baseline_mw"], "100")
        self.assertTrue(assessment["clarification_requests"])

    def test_missing_facts_keeps_old_run_compatible_and_writes_scoped_reason(self):
        assessment, matrix = self.run_rows([])

        self.assertEqual(assessment["support_status"], "unsupported")
        self.assertEqual(assessment["coverage_status"], "not_assessed")
        self.assertEqual(matrix, [])
        self.assertTrue(assessment["blockers"])

    def test_bishan_case_values_and_decision_ranking(self):
        rows = [
            base_row(
                scenario_id="2027-summer-peak-station-transformer",
                season="summer_peak",
                operation_mode="N-1",
                outage_equipment="碧山站主变N-1",
                monitored_object="碧山站主变",
                monitored_object_type="transformer",
                constraint_layer="station_transformer_balance",
                analysis_method="load_balance",
                limit_basis="主变N-1限值",
                action="baseline",
                storage_power_mw="0",
                monitored_value_mw="431",
                limit_mw="518",
                monitored_value_type="station_load",
                evidence_id="E-441",
                pdf_page="76",
                printed_page="65",
                source_locator="表4.4-6",
            ),
            base_row(
                scenario_id="2027-summer-peak-station-transformer",
                season="summer_peak",
                operation_mode="N-1",
                outage_equipment="碧山站主变N-1",
                monitored_object="碧山站主变",
                monitored_object_type="transformer",
                constraint_layer="station_transformer_balance",
                analysis_method="load_balance",
                limit_basis="主变N-1限值",
                action="discharge",
                monitored_value_mw="331",
                limit_mw="518",
                monitored_value_type="station_load",
                evidence_id="E-442",
                pdf_page="76",
                printed_page="65",
                source_locator="表4.4-6",
            ),
            base_row(
                scenario_id="2027-summer-peak-station-transformer",
                season="summer_peak",
                operation_mode="N-1",
                outage_equipment="碧山站主变N-1",
                monitored_object="碧山站主变",
                monitored_object_type="transformer",
                constraint_layer="station_transformer_balance",
                analysis_method="load_balance",
                limit_basis="主变N-1限值",
                action="charge",
                monitored_value_mw="531",
                limit_mw="518",
                monitored_value_type="station_load",
                reported_constraint_value_mw="-13",
                constraint_value_semantics="negative_means_restricted",
                evidence_id="E-443",
                pdf_page="76",
                printed_page="65",
                source_locator="表4.4-6",
            ),
            base_row(
                scenario_id="2030-summer-peak-station-transformer",
                year="2030",
                season="summer_peak",
                operation_mode="N-1",
                outage_equipment="碧山站主变N-1",
                monitored_object="碧山站主变",
                monitored_object_type="transformer",
                constraint_layer="station_transformer_balance",
                analysis_method="load_balance",
                limit_basis="主变N-1限值",
                action="baseline",
                storage_power_mw="0",
                monitored_value_mw="485",
                limit_mw="518",
                monitored_value_type="station_load",
                evidence_id="E-444",
                source_locator="表4.4-6",
            ),
            base_row(
                scenario_id="2030-summer-peak-station-transformer",
                year="2030",
                season="summer_peak",
                operation_mode="N-1",
                outage_equipment="碧山站主变N-1",
                monitored_object="碧山站主变",
                monitored_object_type="transformer",
                constraint_layer="station_transformer_balance",
                analysis_method="load_balance",
                limit_basis="主变N-1限值",
                action="charge",
                monitored_value_mw="585",
                limit_mw="518",
                monitored_value_type="station_load",
                reported_constraint_value_mw="-67",
                constraint_value_semantics="negative_means_restricted",
                evidence_id="E-445",
                source_locator="表4.4-6",
            ),
            base_row(
                scenario_id="2028-summer-n1-zengcheng",
                year="2028",
                season="summer_peak",
                operation_mode="N-1",
                outage_equipment="增城站#1主变",
                monitored_object="增城#4主变",
                monitored_object_type="transformer",
                action="discharge",
                monitored_value_mw="1199",
                limit_mw="1330",
                constraint_layer="near_area_power_flow",
                analysis_method="power_flow",
                limit_basis="主变N-1断面负载能力",
                evidence_id="E-662",
                pdf_page="93",
                printed_page="82",
                source_locator="表6.6-2",
            ),
            base_row(
                scenario_id="2028-summer-n1-zengcheng",
                year="2028",
                season="summer_peak",
                operation_mode="N-1",
                outage_equipment="增城站#1主变",
                monitored_object="增城#4主变",
                monitored_object_type="transformer",
                action="charge",
                monitored_value_mw="1329",
                limit_mw="1330",
                reported_utilization_pct="100",
                constraint_layer="near_area_power_flow",
                analysis_method="power_flow",
                limit_basis="主变N-1断面负载能力",
                evidence_id="E-663",
                pdf_page="93",
                printed_page="82",
                source_locator="表6.6-2",
            ),
            base_row(
                scenario_id="2030-winter-n1-bishan-luntou",
                year="2030",
                season="winter_small",
                operation_mode="N-1",
                outage_equipment="碧山—沦头单回",
                monitored_object="碧山—沦头单回",
                monitored_object_type="line",
                action="discharge",
                monitored_value_mw="294",
                limit_mw="550",
                reported_utilization_pct="53",
                evidence_id="E-663",
                pdf_page="94",
                printed_page="83",
                source_locator="表6.6-3",
            ),
            base_row(
                scenario_id="2030-winter-n1-bishan-luntou",
                year="2030",
                season="winter_small",
                operation_mode="N-1",
                outage_equipment="碧山—沦头单回",
                monitored_object="碧山—沦头单回",
                monitored_object_type="line",
                action="charge",
                monitored_value_mw="399",
                limit_mw="550",
                reported_utilization_pct="73",
                evidence_id="E-664",
                pdf_page="94",
                printed_page="83",
                source_locator="表6.6-3",
            ),
        ]
        assessment, matrix = self.run_rows(
            rows,
            narrative_claims=[
                {
                    "claim_id": "N-441",
                    "text": "仅在2030年受限67MW",
                    "source_locator": "表4.4-6后正文",
                    "conflict": True,
                    "source_conflict": "2027年充电受限-13MW与正文表述不一致",
                }
            ],
        )
        self.assertEqual(assessment["support_status"], "supported")
        self.assertEqual(assessment["reconciliation_status"], "conflicted")
        self.assertEqual(len(matrix), len(rows))
        charge_1329 = next(row for row in matrix if row["monitored_value_mw"] == "1329")
        self.assertEqual(charge_1329["headroom_mw"], "1")
        self.assertEqual(charge_1329["physical_status"], "通过，有余量")
        self.assertEqual(charge_1329["reported_utilization_pct"], "100")
        self.assertEqual(charge_1329["normalized_restricted_power_mw"], "")
        charge_399 = next(row for row in matrix if row["monitored_value_mw"] == "399")
        self.assertEqual(charge_399["headroom_mw"], "151")
        self.assertEqual(charge_399["physical_status"], "通过，有余量")
        self.assertEqual(charge_399["endpoint_loading_difference_mw"], "105")
        self.assertEqual(charge_399["storage_action_swing_mw"], "200")
        candidate_scenarios = [item["scenario_id"] for item in assessment["takeaway_candidates"]]
        self.assertIn("2030-summer-peak-station-transformer", candidate_scenarios)
        self.assertIn("2028-summer-n1-zengcheng", candidate_scenarios)

    def test_bishan_source_anchored_fixture_replays_as_supported_partial_conflicted(self):
        fixture_path = SKILL_DIR / "tests" / "fixtures" / "grid_access_bishan_facts.json"
        payload = json.loads(fixture_path.read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            facts_dir = run_dir / "modules" / "grid_access"
            facts_dir.mkdir(parents=True)
            (facts_dir / "grid_access_facts.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            assessment = self.module.run_c1(run_dir)
            self.assertEqual(assessment["support_status"], "supported")
            self.assertEqual(assessment["coverage_status"], "partial")
            self.assertEqual(assessment["reconciliation_status"], "conflicted")
            self.assertEqual(assessment["source_native_headers"], ["满功率放电", "满功率充电"])
            self.assertEqual(payload["source_file"].split("/")[-1], "6、斯拓恩碧山站新型储能电站项目接入系统报告.pdf")
            self.assertTrue(all(row["pdf_page"] in {"76", "77", "93", "94"} for row in payload["scenario_rows"]))


if __name__ == "__main__":
    unittest.main()
