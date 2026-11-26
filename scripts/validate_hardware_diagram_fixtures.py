#!/usr/bin/env python3
"""Validate hardware diagram golden fixtures and skill-chain contracts."""

from __future__ import annotations

import json
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

FIXTURE_FILES = {
    "hardware-overview-diagram": ROOT / "skills/hardware-overview-diagram/test-prompts.json",
    "hardware-physical-path-diagram": ROOT / "skills/hardware-physical-path-diagram/test-prompts.json",
    "hardware-anatomy-diagram": ROOT / "skills/hardware-anatomy-diagram/test-prompts.json",
    "hardware-comparison-diagram": ROOT / "skills/hardware-comparison-diagram/test-prompts.json",
    "hardware-bottleneck-overlay": ROOT / "skills/hardware-bottleneck-overlay/test-prompts.json",
}

SST_SAMPLE_PATH = (
    ROOT
    / "skills/hardware-physical-path-diagram/examples/sst_800vdc_physical_path_chain.json"
)

EXPECTED_CASES = {
    "sst_800vdc_physical_path": {
        "skill": "hardware-physical-path-diagram",
        "diagram_type": "physical_path",
        "profile": "physical_path.ordered_flow.v1",
        "required_terms": [
            "typical SST topology",
            "ordered energy states",
            "AC/DC outputs",
            "source boundary",
            "output boundary",
        ],
    },
    "gpu_hbm_storage_overview": {
        "skill": "hardware-overview-diagram",
        "diagram_type": "overview",
        "profile": "overview.spatial_system.v1",
        "required_terms": [
            "package",
            "board",
            "server motherboard",
            "storage bay",
        ],
    },
    "semiconductor_process_overview": {
        "skill": "hardware-overview-diagram",
        "diagram_type": "overview",
        "profile": "process.overview_with_insets.v1",
        "required_terms": [
            "EDA",
            "Wafer Fab",
            "Advanced Packaging",
            "at most two insets",
        ],
    },
    "logic_folding_engineering_view": {
        "skill": "hardware-comparison-diagram",
        "diagram_type": "comparison",
        "profile": "comparison.same_coordinate.v1",
        "required_terms": [
            "same coordinate",
            "2D long critical path",
            "3D folded path",
            "path-length evidence",
        ],
    },
    "cpo_npo_lpo_comparison": {
        "skill": "hardware-comparison-diagram",
        "diagram_type": "comparison",
        "profile": "comparison.same_coordinate.v1",
        "required_terms": [
            "same PCB scale",
            "same ASIC anchor",
            "PCB edge",
            "path-length evidence",
        ],
    },
    "hbm_stack_anatomy": {
        "skill": "hardware-anatomy-diagram",
        "diagram_type": "anatomy",
        "profile": "anatomy.single_subject.v1",
        "required_terms": [
            "dominant subject",
            "8 DRAM dies",
            "base/logic die",
            "TSVs",
        ],
    },
    "gpu_hbm_thermal_bottleneck": {
        "skill": "hardware-bottleneck-overlay",
        "diagram_type": "bottleneck_overlay",
        "profile": "bottleneck.overlay_physical_location.v1",
        "required_terms": [
            "physical component",
            "path segment",
            "physical cause",
            "system constraint",
        ],
    },
}

REQUIRED_EXPECTED_FIELDS = {
    "expert_skill",
    "diagram_type",
    "contract_profile",
    "required_outputs",
    "quality_gate",
    "adapter_chain",
    "must_include",
}

REQUIRED_OUTPUTS = {
    "fact_pack",
    "fact_review",
    "diagram_plan",
    "contract_profile",
    "prompt_pack",
    "qa_report",
}

REQUIRED_QUALITY_FIELDS = {
    "factual_correctness_min",
    "path_or_spatial_readability_min",
    "ready_for_image_model_required",
}

REQUIRED_ADAPTER_FIELDS = {
    "next_adapter",
    "output_mode",
    "final_prompt_policy",
}


def fail(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


def load_fixtures() -> dict[str, tuple[str, dict]]:
    fixtures: dict[str, tuple[str, dict]] = {}
    for skill, path in FIXTURE_FILES.items():
        if not path.exists():
            fail(f"missing fixture file: {path}")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            fail(f"invalid JSON in {path}: {exc}")
        if not isinstance(data, list):
            fail(f"fixture file must contain a list: {path}")
        for case in data:
            case_id = case.get("id")
            if not case_id:
                fail(f"fixture without id in {path}")
            if case_id in fixtures:
                fail(f"duplicate fixture id: {case_id}")
            fixtures[case_id] = (skill, case)
    return fixtures


def require_expected_schema(case_id: str, case: dict) -> dict:
    expected = case.get("expected")
    if not isinstance(expected, dict):
        fail(f"{case_id}: expected must be an object with machine-verifiable fields")
    missing = REQUIRED_EXPECTED_FIELDS - expected.keys()
    if missing:
        fail(f"{case_id}: expected missing fields: {', '.join(sorted(missing))}")
    return expected


def validate_case(case_id: str, actual_skill: str, case: dict) -> None:
    if case_id not in EXPECTED_CASES:
        fail(f"unexpected fixture id: {case_id}")
    spec = EXPECTED_CASES[case_id]
    expected = require_expected_schema(case_id, case)

    if actual_skill != spec["skill"]:
        fail(f"{case_id}: fixture lives under {actual_skill}, expected {spec['skill']}")
    if expected["expert_skill"] != spec["skill"]:
        fail(f"{case_id}: expert_skill {expected['expert_skill']}, expected {spec['skill']}")
    if expected["diagram_type"] != spec["diagram_type"]:
        fail(f"{case_id}: diagram_type {expected['diagram_type']}, expected {spec['diagram_type']}")
    if expected["contract_profile"] != spec["profile"]:
        fail(f"{case_id}: contract_profile {expected['contract_profile']}, expected {spec['profile']}")

    required_outputs = set(expected["required_outputs"])
    if missing := REQUIRED_OUTPUTS - required_outputs:
        fail(f"{case_id}: required_outputs missing {', '.join(sorted(missing))}")

    quality_gate = expected["quality_gate"]
    if not isinstance(quality_gate, dict):
        fail(f"{case_id}: quality_gate must be an object")
    if missing := REQUIRED_QUALITY_FIELDS - quality_gate.keys():
        fail(f"{case_id}: quality_gate missing {', '.join(sorted(missing))}")
    if float(quality_gate["factual_correctness_min"]) < 9.0:
        fail(f"{case_id}: factual_correctness_min must be >= 9.0")
    if float(quality_gate["path_or_spatial_readability_min"]) < 9.0:
        fail(f"{case_id}: path_or_spatial_readability_min must be >= 9.0")
    if quality_gate["ready_for_image_model_required"] is not True:
        fail(f"{case_id}: ready_for_image_model_required must be true")

    adapter_chain = expected["adapter_chain"]
    if not isinstance(adapter_chain, dict):
        fail(f"{case_id}: adapter_chain must be an object")
    if missing := REQUIRED_ADAPTER_FIELDS - adapter_chain.keys():
        fail(f"{case_id}: adapter_chain missing {', '.join(sorted(missing))}")
    if adapter_chain["next_adapter"] != "image-prompt-adapter":
        fail(f"{case_id}: next_adapter must be image-prompt-adapter")
    if adapter_chain["output_mode"] != "manual_chatbox":
        fail(f"{case_id}: output_mode must be manual_chatbox")
    if adapter_chain["final_prompt_policy"] != "blocked_when_qa_not_ready":
        fail(f"{case_id}: final_prompt_policy must be blocked_when_qa_not_ready")

    joined_terms = "\n".join(str(term) for term in expected["must_include"])
    for term in spec["required_terms"]:
        if term not in joined_terms:
            fail(f"{case_id}: must_include missing term '{term}'")


def validate_skill_failure_rules() -> None:
    required_rules = [
        "if fact_pack.topology_or_architecture is empty",
        "if ordered_path is incomplete",
        "if physical_boundaries are incomplete",
        "ready_for_image_model: false",
        "missing_facts",
        "path_gaps",
        "boundary_gaps",
        "revision_instructions",
    ]
    skill_paths = [
        ROOT / "skills/hardware-overview-diagram/SKILL.md",
        ROOT / "skills/hardware-physical-path-diagram/SKILL.md",
        ROOT / "skills/hardware-anatomy-diagram/SKILL.md",
        ROOT / "skills/hardware-comparison-diagram/SKILL.md",
        ROOT / "skills/hardware-bottleneck-overlay/SKILL.md",
    ]
    for path in skill_paths:
        text = path.read_text(encoding="utf-8")
        for rule in required_rules:
            if rule not in text:
                fail(f"{path}: missing failure rule phrase '{rule}'")


def validate_sst_chain_fixture(fixtures: dict[str, tuple[str, dict]]) -> None:
    _, case = fixtures["sst_800vdc_physical_path"]
    expected = case["expected"]
    chain = expected.get("sample_chain")
    if not isinstance(chain, dict):
        fail("sst_800vdc_physical_path: expected.sample_chain is required")
    if chain.get("orchestrator") != "hardware-diagram-orchestrator":
        fail("sst_800vdc_physical_path: sample_chain.orchestrator must be hardware-diagram-orchestrator")
    if chain.get("expert") != "hardware-physical-path-diagram":
        fail("sst_800vdc_physical_path: sample_chain.expert must be hardware-physical-path-diagram")
    if chain.get("adapter") != "image-prompt-adapter":
        fail("sst_800vdc_physical_path: sample_chain.adapter must be image-prompt-adapter")
    required_stages = [
        "orchestrator_decision",
        "expert_request",
        "fact_pack",
        "fact_review",
        "diagram_plan",
        "contract_profile",
        "prompt_pack",
        "qa_report",
        "adapter_output",
    ]
    if chain.get("required_stages") != required_stages:
        fail("sst_800vdc_physical_path: sample_chain.required_stages must match the full SST dry-run chain")


def validate_sst_chain_sample() -> None:
    if not SST_SAMPLE_PATH.exists():
        fail(f"missing SST chain sample: {SST_SAMPLE_PATH}")
    try:
        sample = json.loads(SST_SAMPLE_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        fail(f"invalid JSON in {SST_SAMPLE_PATH}: {exc}")

    required_top = [
        "orchestrator_decision",
        "expert_request",
        "fact_pack",
        "fact_review",
        "diagram_plan",
        "contract_profile",
        "prompt_pack",
        "qa_report",
        "adapter_output",
    ]
    for key in required_top:
        if key not in sample:
            fail(f"SST chain sample missing top-level key: {key}")

    decision = sample["orchestrator_decision"]
    if decision.get("expert_skill") != "hardware-physical-path-diagram":
        fail("SST chain sample must route to hardware-physical-path-diagram")
    if decision.get("contract_profile", {}).get("id") != "physical_path.ordered_flow.v1":
        fail("SST chain sample must use physical_path.ordered_flow.v1")

    fact_pack = sample["fact_pack"]
    for key in ["topology_or_architecture", "core_path", "branches", "physical_boundaries"]:
        if not fact_pack.get(key):
            fail(f"SST fact_pack missing {key}")

    fact_review = sample["fact_review"]
    if fact_review.get("pass_status") != "pass":
        fail("SST fact_review.pass_status must be pass")
    checks = fact_review.get("checks")
    if not isinstance(checks, dict):
        fail("SST fact_review.checks must be an object")
    for key in [
        "concept_boundary",
        "scope_and_example_type",
        "parameter_source",
        "physical_conversion_completeness",
        "impossible_direct_connection",
        "visual_text_budget",
    ]:
        if key not in checks:
            fail(f"SST fact_review.checks missing {key}")

    path_text = json.dumps(fact_pack["core_path"], ensure_ascii=False)
    for term in [
        "中压 AC",
        "AC/DC",
        "高频 AC",
        "高频隔离变压器",
        "二次侧 DC",
        "800VDC",
    ]:
        if term not in path_text:
            fail(f"SST core_path missing term: {term}")

    branch_text = json.dumps(fact_pack["branches"], ensure_ascii=False)
    for term in ["DC 输出", "AC 输出"]:
        if term not in branch_text:
            fail(f"SST branches missing term: {term}")

    qa = sample["qa_report"]
    if qa.get("ready_for_image_model") is not True:
        fail("SST qa_report.ready_for_image_model must be true")
    if qa.get("gate_status") != "pass":
        fail("SST qa_report.gate_status must be pass")
    if float(qa.get("factual_correctness", {}).get("score", 0)) < 9.0:
        fail("SST factual_correctness score must be >= 9.0")
    if float(qa.get("path_readability", {}).get("score", 0)) < 9.0:
        fail("SST path_readability score must be >= 9.0")

    adapter_output = sample["adapter_output"]
    if adapter_output.get("output_mode") != "manual_chatbox":
        fail("SST adapter output must use manual_chatbox")
    if adapter_output.get("stop_before_final_prompt") is True:
        fail("SST adapter output should produce final_prompt for pass sample")
    final_prompt = adapter_output.get("final_prompt") or ""
    for term in [
        "Internal generation constraints",
        "Internal facts to preserve",
        "Internal path constraints",
        "Internal boundary constraints",
        "Internal failure exclusions",
        "Visible text plan",
        "These internal constraints control generation and must not appear as visible image text",
        "forbidden_visible_text",
    ]:
        if term not in final_prompt:
            fail(f"SST final_prompt missing v1.1 prompt-only visible text term: {term}")
    for forbidden in [
        "FACT LOCK / 事实锁定",
        "PHYSICAL PATH CONTRACT / 路径硬约束",
        "BOUNDARY CONTRACT / 边界硬约束",
        "FAILURE EXCLUSION / 失败禁区",
        "QA HARDENING / QA 强化",
    ]:
        if forbidden in final_prompt:
            fail(f"SST final_prompt still uses visual internal heading: {forbidden}")
    for term in [
        "高频隔离变压器",
        "800VDC",
    ]:
        if term not in final_prompt:
            fail(f"SST final_prompt missing term: {term}")

    visible_text_plan = adapter_output.get("visible_text_plan")
    if not isinstance(visible_text_plan, dict):
        fail("SST adapter_output.visible_text_plan must be an object")
    forbidden_visible = visible_text_plan.get("forbidden_visible_text")
    if not isinstance(forbidden_visible, list):
        fail("SST visible_text_plan.forbidden_visible_text must be a list")
    for term in [
        "FACT LOCK",
        "PHYSICAL PATH CONTRACT",
        "BOUNDARY CONTRACT",
        "FAILURE EXCLUSION",
        "QA HARDENING",
    ]:
        if term not in forbidden_visible:
            fail(f"SST forbidden_visible_text missing {term}")


def main() -> None:
    fixtures = load_fixtures()
    missing_cases = EXPECTED_CASES.keys() - fixtures.keys()
    if missing_cases:
        fail(f"missing fixture cases: {', '.join(sorted(missing_cases))}")

    extra_cases = fixtures.keys() - EXPECTED_CASES.keys()
    if extra_cases:
        fail(f"unexpected fixture cases: {', '.join(sorted(extra_cases))}")

    for case_id, (skill, case) in fixtures.items():
        validate_case(case_id, skill, case)

    validate_sst_chain_fixture(fixtures)
    validate_sst_chain_sample()
    validate_skill_failure_rules()
    print("hardware diagram fixture validation passed")


if __name__ == "__main__":
    main()
