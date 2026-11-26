import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_skill_file_declares_thin_orchestrator():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")

    assert "name: rs-orchestrator" in text
    assert "technology-mapping" in text
    assert "hv-analysis" in text
    assert "thin orchestrator" in text or "轻量" in text
    assert "Do not merge" in text or "不要合并" in text


def test_digest_schema_has_minimal_required_fields():
    schema = json.loads((ROOT / "references" / "mapping_digest.schema.json").read_text(encoding="utf-8"))

    assert schema["type"] == "object"
    assert schema["required"] == [
        "subject",
        "routes",
        "timeline",
        "key_nodes",
        "evidence",
        "open_questions",
        "techmap_artifacts",
    ]
    assert set(schema["properties"]["techmap_artifacts"]["required"]) == {"svg", "report", "script"}


def test_handoff_prompt_stays_small():
    text = (ROOT / "references" / "handoff_prompt.md").read_text(encoding="utf-8")

    assert "mapping_digest.json" in text
    assert "routes" in text
    assert "timeline" in text
    assert "key_nodes" in text
    assert "evidence" in text
    assert "open_questions" in text
    assert len(text.splitlines()) <= 80


def test_skill_enforces_hv_analysis_main_chain():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")

    assert "hv-analysis default main chain" in text
    assert "target reader and application scene" in text
    assert "intermediate_artifact_pack.md" in text
    assert "explicit user confirmation" in text
    assert "Do not write the full report" in text


def test_skill_forbids_orchestrator_owned_reader_scene_file():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")

    assert "target_reader_and_scene.md" not in text


def test_hv_analysis_gate_reference_declares_pdf_quality_bar():
    text = (ROOT / "references" / "hv_analysis_gate.md").read_text(encoding="utf-8")

    assert "26 pages" in text
    assert "extractable Chinese text" in text
    assert "rendered PDF pages are readable" in text
    assert "intermediate_artifact_pack.md" in text
    assert "target reader and application scene" in text
