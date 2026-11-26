#!/usr/bin/env python3
"""Validate hardware diagram live-output behavior.

This catches failures that structural SKILL.md validators miss: the runtime may
read the right skill docs but still collapse the response into a short prompt.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
ORCHESTRATOR = ROOT / "skills/hardware-diagram-orchestrator/SKILL.md"
ADAPTER = ROOT / "skills/image-prompt-adapter/SKILL.md"
SST_SAMPLE = (
    ROOT
    / "skills/hardware-physical-path-diagram/examples/sst_800vdc_physical_path_chain.json"
)
SST_PROMPTS = ROOT / "skills/hardware-physical-path-diagram/test-prompts.json"

REQUIRED_TOP_LEVEL_ORDER = [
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

REQUIRED_FINAL_PROMPT_TERMS = [
    "Internal generation constraints",
    "These internal constraints control generation and must not appear as visible image text",
    "Internal facts to preserve",
    "Internal path constraints",
    "Internal boundary constraints",
    "Internal failure exclusions",
    "Visible text plan",
]


def fail(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


def assert_contains(path: Path, terms: list[str]) -> None:
    text = path.read_text(encoding="utf-8")
    for term in terms:
        if term not in text:
            fail(f"{path}: missing required behavior term: {term}")


def assert_prompt_fixtures_current() -> None:
    data = json.loads(SST_PROMPTS.read_text(encoding="utf-8"))
    stale = "fact_pack、diagram_plan、contract_profile、prompt_pack、qa_report"
    for idx, case in enumerate(data):
        prompt = case.get("prompt", "")
        if stale in prompt:
            fail(f"{SST_PROMPTS}: case {idx} still asks for stale pre-fact_review chain")
        if "fact_pack、fact_review、diagram_plan、contract_profile、prompt_pack、qa_report" not in prompt:
            fail(f"{SST_PROMPTS}: case {idx} must explicitly request the v1.1 fact-gated chain")


def validate_structured_output(data: dict[str, Any], label: str) -> list[str]:
    errors: list[str] = []
    for key in REQUIRED_TOP_LEVEL_ORDER:
        if key not in data:
            errors.append(f"{label}: missing top-level {key}")

    present = [key for key in REQUIRED_TOP_LEVEL_ORDER if key in data]
    actual_positions = [list(data).index(key) for key in present]
    if actual_positions != sorted(actual_positions):
        errors.append(
            f"{label}: top-level sections must follow exact order: "
            + " -> ".join(REQUIRED_TOP_LEVEL_ORDER)
        )

    adapter_output = data.get("adapter_output")
    if not isinstance(adapter_output, dict):
        errors.append(f"{label}: adapter_output must be an object")
        return errors

    if "qa_report" in adapter_output:
        errors.append(f"{label}: qa_report must stay top-level, not nested in adapter_output")

    final_prompt = adapter_output.get("final_prompt")
    if not isinstance(final_prompt, str) or not final_prompt.strip():
        errors.append(f"{label}: adapter_output.final_prompt must be a non-empty string")
        return errors

    for term in REQUIRED_FINAL_PROMPT_TERMS:
        if term not in final_prompt:
            errors.append(f"{label}: final_prompt missing manual template term: {term}")

    return errors


def validate_text_output(text: str, label: str) -> list[str]:
    errors: list[str] = []
    positions: dict[str, int] = {}
    for key in REQUIRED_TOP_LEVEL_ORDER:
        match = re.search(rf"(?m)^{re.escape(key)}\s*:", text)
        if not match:
            errors.append(f"{label}: missing top-level {key}")
            continue
        positions[key] = match.start()

    present_positions = [positions[key] for key in REQUIRED_TOP_LEVEL_ORDER if key in positions]
    if present_positions != sorted(present_positions):
        errors.append(
            f"{label}: top-level sections must follow exact order: "
            + " -> ".join(REQUIRED_TOP_LEVEL_ORDER)
        )

    adapter_block = re.search(r"(?ms)^adapter_output\s*:(.*)", text)
    if adapter_block and re.search(r"(?m)^\s{2,}qa_report\s*:", adapter_block.group(1)):
        errors.append(f"{label}: qa_report must stay top-level, not nested in adapter_output")

    for term in REQUIRED_FINAL_PROMPT_TERMS:
        if term not in text:
            errors.append(f"{label}: final_prompt missing manual template term: {term}")

    return errors


def validate_output_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        return validate_text_output(text, str(path))
    if not isinstance(parsed, dict):
        return [f"{path}: output JSON must be an object"]
    return validate_structured_output(parsed, str(path))


def run_self_tests() -> None:
    good = json.loads(SST_SAMPLE.read_text(encoding="utf-8"))
    good_errors = validate_structured_output(good, "sst fixture")
    if good_errors:
        fail("\n".join(good_errors))

    bad_live_output = """
fact_pack:
  scope_statement: typical SST
fact_review:
  pass_status: pass
diagram_plan:
  main_visual: cabinet
contract_profile:
  id: physical_path.ordered_flow.v1
adapter_output:
  output_mode: manual_chatbox
  final_prompt: >
    生成一张中文标注的专业工程学习图，主题是“SST 电能物理路径”。
  qa_report:
    ready_for_image_model: true
"""
    bad_errors = validate_text_output(bad_live_output, "bad live output")
    expected = [
        "missing top-level prompt_pack",
        "missing top-level qa_report",
        "qa_report must stay top-level",
        "final_prompt missing manual template term: Internal generation constraints",
    ]
    for term in expected:
        if not any(term in error for error in bad_errors):
            fail(f"self-test did not catch expected bad live output error: {term}")

    bad_order_output = """
orchestrator_decision:
  topic: SST
expert_request:
  depth: working
fact_pack:
  scope_statement: typical SST
diagram_plan:
  main_visual: cabinet
contract_profile:
  id: physical_path.ordered_flow.v1
prompt_pack:
  generation_prompt: prompt
qa_report:
  ready_for_image_model: true
adapter_output:
  output_mode: manual_chatbox
  final_prompt: |
    Internal generation constraints
    These internal constraints control generation and must not appear as visible image text
    Internal facts to preserve
    Internal path constraints
    Internal boundary constraints
    Internal failure exclusions
    Visible text plan
fact_review:
  pass_status: pass
"""
    bad_order_errors = validate_text_output(bad_order_output, "bad order output")
    if not any("top-level sections must follow exact order" in error for error in bad_order_errors):
        fail("self-test did not catch out-of-order top-level sections")


def main() -> None:
    assert_contains(
        ORCHESTRATOR,
        [
            "## Runtime Output Invariants",
            "top-level sections in this exact order",
            "Do not nest `qa_report` inside `adapter_output`",
            "If the user asks for a shorter answer",
        ],
    )
    assert_contains(
        ADAPTER,
        [
            "## Manual Chatbox Completion Invariant",
            "must use the complete Manual Chatbox Template",
            "Never replace `final_prompt` with summary prose",
        ],
    )
    assert_prompt_fixtures_current()
    run_self_tests()

    for arg in sys.argv[1:]:
        errors = validate_output_file(Path(arg))
        if errors:
            fail("\n".join(errors))

    print("hardware diagram behavior validation passed")


if __name__ == "__main__":
    main()
