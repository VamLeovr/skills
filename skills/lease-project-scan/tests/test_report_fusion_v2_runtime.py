import csv
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = SKILL_DIR / "scripts"
FIXTURE_DIR = Path(__file__).resolve().parent / "fixtures" / "report_fusion_v2"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import report_fusion_context as context_module
import report_fusion_sections as sections_module
import grid_access_c1


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_csv(path: Path, header: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=header)
        writer.writeheader()
        writer.writerows(rows)


def make_run(run_dir: Path) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    write_json(
        run_dir / "source_reading_manifest.json",
        {
            "project_type": "grid_storage",
            "critical_files": [
                {
                    "doc_class": "grid_access_report",
                    "file": "接入系统报告.pdf",
                    "read_method": "manual_excerpt",
                    "read_status": "read",
                    "excerpts_count": 2,
                    "business_fields_found": ["接入节点", "送出线路"],
                    "business_fields_missing": [],
                    "used_in_sections": ["3", "5", "10", "12"],
                }
            ],
        },
    )
    write_json(
        run_dir / "run_status.json",
        {"run_mode": "standard", "report_stage_recommendation": "final", "unfinished_jobs": []},
    )
    (run_dir / "facts.jsonl").write_text(
        "\n".join(
            json.dumps(row, ensure_ascii=False)
            for row in [
                {
                    "fact_id": "FCT-101",
                    "claim_key": "project:location",
                    "subject": "项目",
                    "predicate": "项目地点",
                    "value": "北湾工业园",
                    "evidence_locator": "项目说明第1页",
                    "producer": "feasibility",
                    "confidence": "high",
                },
                {
                    "fact_id": "FCT-102",
                    "claim_key": "party:lessee:name",
                    "subject": "项目公司",
                    "predicate": "项目公司/承租人",
                    "value": "北湾储能有限公司",
                    "evidence_locator": "交易结构第2页",
                    "producer": "deal_structure",
                    "confidence": "high",
                },
                {
                    "fact_id": "FCT-103",
                    "claim_key": "operator:floor",
                    "subject": "运营方",
                    "predicate": "运营兜底金额",
                    "value": "1200万元/年",
                    "evidence_locator": "运营合同第8页",
                    "producer": "operator",
                    "confidence": "medium",
                },
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    write_json(
        run_dir / "deal_structure.json",
        {
            "parties": [
                {"role": "项目公司/承租人", "name": "北湾储能有限公司", "notes": "项目实施主体", "evidence_id": "F-101"},
                {"role": "运营方", "name": "北湾运营服务有限公司", "notes": "运营合同相对方", "evidence_id": "F-102"},
            ]
        },
    )
    write_json(
        run_dir / "project_asset_conditions.json",
        {
            "project_type": "grid_storage",
            "project_name": "北湾储能示范项目",
            "assets": [
                {
                    "category": "备案证",
                    "source_file": "备案文件.pdf",
                    "details": {"project_name": "北湾储能示范项目", "scale": "50MW/100MWh"},
                    "evidence_ids": ["F-103"],
                    "status": "located",
                }
            ],
            "missing_or_unlocated": [],
        },
    )
    write_json(
        run_dir / "revenue_model.json",
        {
            "project_type": "grid_storage",
            "revenue_channels": [
                {"channel": "现货套利", "file_assumption": "待回测", "status": "partial", "evidence_id": "E-101"}
            ],
            "cost_items": [{"item": "运维费", "value": "待补", "evidence_id": "E-102"}],
        },
    )
    write_json(run_dir / "modules" / "grid_access" / "grid_access_facts.json", json.loads((FIXTURE_DIR / "non_sample_access_facts.json").read_text(encoding="utf-8")))
    write_json(
        run_dir / "modules" / "policy" / "storage_policy_data.json",
        {
            "province": "北湾省",
            "sources": [
                {
                    "source_title": "北湾省储能市场规则",
                    "issuer": "北湾省能源主管部门",
                    "publish_date": "2028-01-01",
                    "official_url": "https://example.invalid/rule",
                    "applicable_revenue_channel": ["现货套利"],
                    "summary": "独立储能按准入、调用和结算规则参与市场。",
                }
            ],
        },
    )


class ReportFusionV2RuntimeTest(unittest.TestCase):
    def test_context_v2_domains_and_adapters(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            make_run(run_dir)
            result = context_module.load_fusion_context(run_dir, "北湾储能示范项目")
            self.assertIn(result.status, {"ready", "partial"})
            required = {
                "project", "parties", "assets", "feasibility", "grid_access", "revenue",
                "operator", "credit", "policy", "risks", "qa", "module_gaps",
            }
            self.assertTrue(required.issubset(result.context.domains))
            for domain in result.context.domains.values():
                self.assertTrue({"status", "claim_policy", "facts", "gaps", "conflicts", "source_refs"}.issubset(domain))
            self.assertEqual(result.context.domains["parties"]["records"]["parties"][0]["name"], "北湾储能有限公司")
            self.assertEqual(result.context.domains["grid_access"]["records"]["c1"]["status"], "not_run")
            self.assertIn("F-101", result.context.domains["grid_access"]["source_refs"])
            self.assertIn("source_manifest", result.context.read)
            self.assertIn("completeness_matrix", result.context.read)

    def test_resolver_merges_same_value_and_quarantines_other_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = context_module.EvidenceRegistry(Path(tmp))
            facts = []
            for index, raw in enumerate(
                [
                    {"fact_id": "A", "claim_key": "asset:capacity", "subject": "资产", "predicate": "容量", "value": "50", "unit": "MW", "reference": "F-201", "producer": "module"},
                    {"fact_id": "B", "claim_key": "asset:capacity", "subject": "资产", "predicate": "容量", "value": "50", "unit": "MW", "reference": "F-202", "producer": "ocr"},
                    {"fact_id": "C", "claim_key": "asset:capacity:alternate", "subject": "资产", "predicate": "容量", "value": "80", "unit": "MW", "reference": "F-203", "producer": "module"},
                    {"fact_id": "E", "claim_key": "asset:capacity:alternate", "subject": "资产", "predicate": "容量", "value": "90", "unit": "MW", "reference": "F-205", "producer": "module"},
                    {"fact_id": "D", "claim_key": "asset:capacity:other", "subject": "资产", "predicate": "容量", "value": "90", "unit": "MW", "reference": "F-204", "producer": "module", "project_match": False},
                ],
                1,
            ):
                facts.append(context_module.normalize_fact(raw, registry=registry, run_dir=Path(tmp), index=index, producer=raw["producer"]))
            resolved, conflicts = context_module.resolve_fact_candidates(facts)
            self.assertEqual(sum(item["selection_status"] == "merged" for item in resolved), 2)
            self.assertTrue(any(item["selection_status"] == "conflicted" for item in resolved))
            self.assertTrue(any(item["selection_status"] == "quarantined" for item in resolved))
            self.assertEqual(len(conflicts), 1)

    def test_c1_key_freshness_and_negative_flow_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            make_run(run_dir)
            registry = context_module.EvidenceRegistry(run_dir)
            row = context_module.normalize_c1_row(
                {
                    "scenario_id": "negative-flow",
                    "monitored_object": "园区主变",
                    "monitored_object_type": "transformer",
                    "constraint_layer": "station_transformer_balance",
                    "analysis_method": "load_balance",
                    "limit_basis": "主变限值",
                    "monitored_value_type": "station_load",
                    "action": "charge",
                    "monitored_value_mw": "-1329",
                    "limit_mw": "1330",
                    "storage_power_mw": "50",
                    "source_locator": "表4-1",
                    "pdf_page": "10",
                    "evidence_id": "E-201",
                },
                registry=registry,
            )
            self.assertEqual(row["calculated_utilization_pct"], "99.92481203007518796992481203")
            self.assertEqual(row["headroom_mw"], "1")
            self.assertEqual(row["comparison_key"][-1], "表4-1")
            freshness = context_module.assess_c1_freshness(
                run_dir,
                access_payload=json.loads((run_dir / "modules" / "grid_access" / "grid_access_facts.json").read_text(encoding="utf-8")),
                assessment={"source_hash": "sha256:" + "0" * 64},
                manifest=json.loads((run_dir / "source_reading_manifest.json").read_text(encoding="utf-8")),
            )
            self.assertEqual(freshness["status"], "stale")

    def test_renderer_uses_non_sample_facts_and_artifact_payloads(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            make_run(run_dir)
            result = context_module.load_fusion_context(run_dir, "北湾储能示范项目")
            artifact = sections_module.render_report(result.context)
            self.assertIn("北湾储能示范项目", artifact.markdown)
            self.assertIn("北湾站", artifact.markdown)
            self.assertNotIn("碧山", artifact.markdown)
            self.assertNotIn("黄埔", artifact.markdown)
            self.assertIn("modules/report_fusion/project_qa_checklist.md", artifact.generated_files)
            citations = re.findall(r"\[([FE]-\d{3,})\]\(#[fe]-\d{3,}\)", artifact.markdown)
            headings = re.findall(r"^### ([FE]-\d{3,})$", artifact.markdown, re.M)
            self.assertTrue(set(citations).issubset(set(headings)))

    def test_takeaway_has_business_conclusion_and_blockers(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            make_run(run_dir)
            result = context_module.load_fusion_context(run_dir, "北湾储能示范项目")
            report = sections_module.render_report(result.context).markdown
            section_0 = report[report.index("## 0.") : report.index("## 1.")]

            self.assertIn("当前交付结论", section_0)
            self.assertIn("关键阻断", section_0)
            self.assertNotIn("项目画像：北湾储能示范项目；地点/省份：地点待核；规模：规模待核", section_0)

    def test_file_reading_separates_core_manifest_from_technical_partial_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            make_run(run_dir)
            result = context_module.load_fusion_context(run_dir, "北湾储能示范项目")
            report = sections_module.render_report(result.context).markdown
            section_1 = report[report.index("## 1.") : report.index("## 2.")]

            self.assertIn("核心资料阅读状态", section_1)
            self.assertIn("技术读取台账", section_1)
            self.assertIn("业务字段", section_1)

    def test_v2_golden_gate_requires_business_readability_summary(self):
        golden_path = SKILL_DIR / "scripts" / "golden_regression.py"
        import importlib.util

        spec = importlib.util.spec_from_file_location("lease_project_golden_quality", golden_path)
        golden = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(golden)
        report = """# v2 report

> 报告版本：lease_report_fusion.v2

## 0. 十分钟 Takeaway

项目画像：北湾项目。

## 1. 文件读取情况

读取状态：partial。

## 11. 补材料清单

待补材料。
"""

        verdict = golden.check_business_readability(report)

        self.assertEqual(verdict["status"], "failed")

    def test_renderer_cites_canonical_fact_source_refs(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            make_run(run_dir)
            result = context_module.load_fusion_context(run_dir, "北湾储能示范项目")
            report = sections_module.render_report(result.context).markdown

            self.assertIn("北湾工业园", report)
            self.assertIn("[F-001](#f-001)", report)

    def test_conflicted_project_fact_is_rendered_as_scoped_conflict(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            make_run(run_dir)
            with (run_dir / "facts.jsonl").open("a", encoding="utf-8") as handle:
                handle.write(
                    json.dumps(
                        {
                            "fact_id": "FCT-999",
                            "claim_key": "project:location",
                            "subject": "项目",
                            "predicate": "项目地点",
                            "value": "南港工业园",
                            "reference": "F-999",
                            "producer": "module",
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )

            result = context_module.load_fusion_context(run_dir, "北湾储能示范项目")
            report = sections_module.render_report(result.context).markdown

            self.assertIn("存在冲突", report)
            self.assertIn("北湾工业园", report)
            self.assertIn("南港工业园", report)
            self.assertIn("F-999", report)

    def test_evidence_collision_resolves_by_source_scope(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = context_module.EvidenceRegistry(Path(tmp))
            first = registry.register(
                preferred_id="F-001",
                source_kind="evidence_matrix",
                source_file="first.pdf",
                source_locator="表1",
            )
            second = registry.register(
                preferred_id="F-001",
                source_kind="page_evidence",
                source_file="second.pdf",
                source_locator="第2页",
            )

            self.assertEqual(first, "F-001")
            self.assertNotEqual(second, first)
            self.assertEqual(registry.resolve("F-001", "page_evidence"), second)
            self.assertEqual(registry.records[second].source_file, "second.pdf")

    def test_legacy_run_without_manifest_uses_compatibility_path_when_file_ledger_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            make_run(run_dir)
            (run_dir / "source_reading_manifest.json").unlink()
            (run_dir / "file_index.jsonl").write_text('{"file":"legacy.pdf"}\n', encoding="utf-8")

            result = context_module.load_fusion_context(run_dir, "北湾储能示范项目")

            self.assertNotEqual(result.status, "blocked")
            self.assertTrue(any(item.code == "LEGACY_SOURCE_MANIFEST" for item in result.context.diagnostics))

    def test_legacy_payload_shapes_are_adapted_into_report_domains(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            make_run(run_dir)
            (run_dir / "facts.jsonl").write_text(
                "\n".join(
                    json.dumps(row, ensure_ascii=False)
                    for row in [
                        {
                            "fact_id": "F-001",
                            "category": "project_profile",
                            "claim": "项目位于南湾县，建设规模50MW/100MWh",
                            "source_files": ["备案证.pdf"],
                            "evidence_refs": ["E-001"],
                            "confidence": "high",
                        },
                        {
                            "fact_id": "F-002",
                            "category": "grid_access",
                            "claim": "以110kV接入南湾站，新建送出线路1.2km",
                            "source_files": ["接入批复.pdf"],
                            "evidence_refs": ["E-002"],
                            "confidence": "high",
                        },
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            write_json(
                run_dir / "deal_structure.json",
                {
                    "project_name": "南湾储能项目",
                    "project_type": "grid_storage",
                    "province": "南湾省",
                    "location": "南湾县",
                    "capacity_mw": 50,
                    "capacity_mwh": 100,
                    "parties": {
                        "lessee": {"role": "承租人", "legal_name": "南湾储能有限公司"},
                        "operator": {"role": "运营方", "legal_name": "南湾运营有限公司"},
                    },
                },
            )
            write_json(
                run_dir / "revenue_model.json",
                {
                    "revenue_sources": [
                        {"channel": "现货套利", "annual_revenue_wan": 1200, "evidence_strength": "项目可研"},
                    ],
                    "design_institute_metrics": {"average_annual_revenue_wan": 1200},
                },
            )
            write_json(
                run_dir / "modules" / "grid_access" / "grid_access_facts.json",
                {
                    "access_summary": {
                        "voltage_level": "110kV",
                        "connection_point": "110kV南湾站",
                        "connection_lines": "新建送出线路1.2km",
                    },
                    "shared_facilities": {
                        "shared_outgoing_line": "共用通道待核",
                        "image_layer_status": "附件待复核",
                    },
                },
            )
            write_csv(
                run_dir / "risk_register.csv",
                ["risk_id", "risk_category", "risk_description", "source_file", "mitigation_note", "evidence_ref"],
                [
                    {
                        "risk_id": "R-001",
                        "risk_category": "接入风险",
                        "risk_description": "共用线路责任边界待核",
                        "source_file": "接入批复.pdf",
                        "mitigation_note": "补充共用设施协议",
                        "evidence_ref": "E-002",
                    }
                ],
            )

            result = context_module.load_fusion_context(run_dir, "南湾储能项目")
            context = result.context
            self.assertEqual(
                {row["name"] for row in context.domain("parties")["records"]["parties"]},
                {"南湾储能有限公司", "南湾运营有限公司"},
            )
            self.assertTrue(any("110kV南湾站" in row.get("located_info", "") for row in context.domain("grid_access")["records"]["access_items"]))
            self.assertEqual(context.domain("revenue")["records"]["model"]["revenue_channels"][0]["channel"], "现货套利")
            risk = context.domain("risks")["records"]["risks"][0]
            self.assertEqual(risk["risk_point"], "共用线路责任边界待核")
            self.assertEqual(risk["recommended_action"], "补充共用设施协议")
            self.assertEqual(risk["evidence_ids"], ["E-002"])

    def test_c1_comparison_does_not_cross_source_locators(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir(parents=True)
            facts_dir = run_dir / "modules" / "grid_access"
            facts_dir.mkdir(parents=True)
            base = {
                "scenario_id": "locator-case",
                "year": "2028",
                "season": "summer_peak",
                "operation_mode": "N-1",
                "outage_equipment": "南湾主变",
                "monitored_object": "南湾主变",
                "monitored_object_type": "transformer",
                "constraint_layer": "station_transformer_balance",
                "analysis_method": "load_balance",
                "limit_basis": "主变限值",
                "monitored_value_type": "station_load",
                "limit_mw": "300",
                "evidence_id": "E-201",
            }
            rows = [
                {**base, "action": "baseline", "storage_power_mw": "0", "monitored_value_mw": "200", "source_locator": "表A"},
                {**base, "action": "charge", "storage_power_mw": "50", "monitored_value_mw": "250", "source_locator": "表B"},
            ]
            write_json(facts_dir / "grid_access_facts.json", {"scenario_rows": rows, "scenario_inventory": {"status": "partial", "items": ["locator-case"]}})

            assessment = grid_access_c1.run_c1(run_dir)
            self.assertEqual(assessment["support_status"], "unsupported")
            self.assertFalse(any(item.get("type") == "baseline_action" for item in assessment["comparison_set"]))

    def test_c1_candidate_ranking_keeps_distinct_methods(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            run_dir.mkdir(parents=True)
            facts_dir = run_dir / "modules" / "grid_access"
            facts_dir.mkdir(parents=True)
            def row(method, action, value, locator):
                return {
                    "scenario_id": "method-case",
                    "year": "2028",
                    "season": "summer_peak",
                    "operation_mode": "N-1",
                    "outage_equipment": "南湾主变",
                    "monitored_object": "南湾主变",
                    "monitored_object_type": "transformer",
                    "constraint_layer": "station_transformer_balance",
                    "analysis_method": method,
                    "limit_basis": f"{method}限值",
                    "action": action,
                    "storage_power_mw": "0" if action == "baseline" else "50",
                    "monitored_value_type": "station_load",
                    "monitored_value_mw": str(value),
                    "limit_mw": "300",
                    "evidence_id": f"E-{method}-{action}",
                    "source_locator": locator,
                }
            write_json(
                facts_dir / "grid_access_facts.json",
                {
                    "scenario_rows": [
                        row("load_balance", "baseline", 200, "表A"),
                        row("load_balance", "charge", 250, "表A"),
                        row("power_flow", "baseline", 180, "表B"),
                        row("power_flow", "charge", 280, "表B"),
                    ],
                    "scenario_inventory": {"status": "partial", "items": ["method-case"]},
                },
            )
            assessment = grid_access_c1.run_c1(run_dir)
            self.assertEqual({row["analysis_method"] for row in assessment["takeaway_candidates"]}, {"load_balance", "power_flow"})

    def test_manifest_change_stales_new_c1_artifact(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            make_run(run_dir)
            grid_access_c1.run_c1(run_dir)
            assessment_path = run_dir / "modules" / "grid_access" / "c1_support_assessment.json"
            assessment = json.loads(assessment_path.read_text(encoding="utf-8"))
            self.assertTrue(assessment.get("source_reading_manifest_hash"))
            (run_dir / "source_reading_manifest.json").write_text("{\"critical_files\":[{\"file\":\"changed.pdf\"}]}\n", encoding="utf-8")
            result = context_module.load_fusion_context(run_dir, "北湾储能示范项目")
            self.assertEqual(result.context.c1["status"], "stale")
            self.assertTrue(any(item.code == "C1_STALE" for item in result.context.diagnostics))

    def test_invalid_c1_schema_suppresses_rows_with_diagnostic(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            make_run(run_dir)
            c1_dir = run_dir / "modules" / "grid_access"
            write_json(
                c1_dir / "c1_support_assessment.json",
                {
                    "schema_version": "grid_access_c1.v99",
                    "source_hash": context_module.hash_json(json.loads((c1_dir / "grid_access_facts.json").read_text(encoding="utf-8"))),
                    "support_status": "supported",
                    "coverage_status": "complete",
                    "reconciliation_status": "clear",
                },
            )
            (c1_dir / "c1_scenario_matrix.csv").write_text(
                "scenario_id,monitored_value_mw,limit_mw,source_locator,evidence_id\ninvalid,1,2,表1,E-1\n",
                encoding="utf-8",
            )

            result = context_module.load_fusion_context(run_dir, "北湾储能示范项目")

            self.assertEqual(result.context.c1["status"], "invalid")
            self.assertEqual(result.context.c1["rows"], [])
            self.assertTrue(any(item.code == "C1_INVALID_SCHEMA" for item in result.context.diagnostics))

    def test_risk_adapter_accepts_current_and_legacy_columns(self):
        current = context_module.normalize_risk_row(
            {"risk_id": "R-201", "risk_point": "当前风险", "impact": "影响租金", "recommended_action": "补材料", "fact_ids": "FCT-1", "evidence_ids": "F-301", "status": "open"}
        )
        legacy = context_module.normalize_risk_row(
            {"risk_fact": "历史风险", "lease_debt_impact": "历史影响", "action": "历史动作", "reference": "F-302"}
        )
        self.assertEqual((current["risk_point"], current["impact"], current["recommended_action"]), ("当前风险", "影响租金", "补材料"))
        self.assertEqual((legacy["risk_point"], legacy["impact"], legacy["recommended_action"]), ("历史风险", "历史影响", "历史动作"))

    def test_stale_c1_is_diagnostic_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            run_dir = Path(tmp) / "run"
            make_run(run_dir)
            c1_dir = run_dir / "modules" / "grid_access"
            shutil_source = FIXTURE_DIR / "stale_c1_assessment.json"
            (c1_dir / "c1_support_assessment.json").write_text(shutil_source.read_text(encoding="utf-8"), encoding="utf-8")
            headers = [
                "scenario_id", "year", "season", "operation_mode", "outage_equipment", "monitored_object",
                "monitored_object_type", "constraint_layer", "analysis_method", "limit_basis", "action",
                "storage_power_mw", "monitored_value_type", "monitored_value_mw", "limit_mw", "source_locator", "evidence_id",
            ]
            with (c1_dir / "c1_scenario_matrix.csv").open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=headers)
                writer.writeheader()
                writer.writerow({
                    "scenario_id": "stale-case", "year": "2028", "season": "summer_peak", "operation_mode": "N-1",
                    "outage_equipment": "北湾站主变", "monitored_object": "北湾站主变", "monitored_object_type": "transformer",
                    "constraint_layer": "station_transformer_balance", "analysis_method": "load_balance", "limit_basis": "主变限值",
                    "action": "charge", "storage_power_mw": "50", "monitored_value_type": "station_load", "monitored_value_mw": "299",
                    "limit_mw": "300", "source_locator": "表3-1", "evidence_id": "E-103",
                })
            result = context_module.load_fusion_context(run_dir, "北湾储能示范项目")
            c1 = result.context.domains["grid_access"]["records"]["c1"]
            self.assertEqual(c1["status"], "stale")
            self.assertEqual(c1["rows"], [])
            self.assertTrue(any(item.code == "C1_STALE" for item in result.context.diagnostics))
            self.assertTrue(result.context.freshness["stale_artifacts"])
            report = sections_module.render_report(result.context).markdown
            self.assertIn("C1结果已过期", report)
            self.assertNotIn("299MW / 300MW", report)

    def test_current_risk_fixture_has_canonical_fields(self):
        rows = list(csv.DictReader((FIXTURE_DIR / "risk_current.csv").read_text(encoding="utf-8").splitlines()))
        normalized = context_module.normalize_risk_row(rows[0])
        self.assertEqual(
            {"risk_point", "impact", "recommended_action", "fact_ids", "evidence_ids", "status"},
            set(normalized) & {"risk_point", "impact", "recommended_action", "fact_ids", "evidence_ids", "status"},
        )

    def test_legacy_risk_fixture_has_canonical_fields(self):
        rows = list(csv.DictReader((FIXTURE_DIR / "risk_legacy.csv").read_text(encoding="utf-8").splitlines()))
        normalized = context_module.normalize_risk_row(rows[0])
        self.assertEqual(normalized["risk_point"], "运营合同为两方结构")
        self.assertEqual(normalized["impact"], "运营方付款路径尚未对我司直接生效")
        self.assertEqual(normalized["recommended_action"], "补充三方协议和收益权安排")

    def test_positive_constraint_requires_explicit_semantics(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry = context_module.EvidenceRegistry(Path(tmp))
            row = context_module.normalize_c1_row(
                {
                    "monitored_value_mw": "100",
                    "limit_mw": "200",
                    "reported_constraint_value_mw": "13",
                    "evidence_id": "E-401",
                    "source_locator": "表4-1",
                },
                registry=registry,
            )
            self.assertEqual(row["normalized_restricted_power_mw"], "")


if __name__ == "__main__":
    unittest.main()
