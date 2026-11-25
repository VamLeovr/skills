import csv
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
OCR_EXECUTE = SKILL_DIR / "scripts" / "ocr_execute.py"

READ_MATRIX_HEADER = [
    "file_id",
    "file_name",
    "path",
    "critical_doc_class",
    "text_layer_status",
    "page_image_status",
    "embedded_image_count",
    "page_count",
    "mixed_layer_suspicion",
    "read_completeness",
    "critical_fields_expected",
    "critical_fields_found",
    "critical_fields_missing",
    "negative_claim_guard",
    "required_by_modules",
    "report_permission",
    "notes",
]

PAGE_EVIDENCE_HEADER = [
    "page_evidence_id",
    "file_id",
    "file_name",
    "page_no",
    "layer_type",
    "extraction_method",
    "locator_text",
    "ocr_text_excerpt",
    "detected_entities",
    "critical_fields_found",
    "confidence",
    "producer",
]


def load_ocr_execute_module():
    script_dir = str(OCR_EXECUTE.parent)
    if script_dir not in sys.path:
        sys.path.insert(0, script_dir)
    spec = importlib.util.spec_from_file_location("lease_project_ocr_execute", OCR_EXECUTE)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def run_script(script: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(SKILL_DIR),
        text=True,
        capture_output=True,
        check=False,
    )


def write_csv(path: Path, header: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=header)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in header})


def write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows),
        encoding="utf-8",
    )


class OcrRouteAdapterTest(unittest.TestCase):
    def test_ocr_execute_failed_job_keeps_concrete_route_attempts(self):
        module = load_ocr_execute_module()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            project = tmp_path / "project"
            run_dir = tmp_path / "run"
            source = project / "接入系统资料" / "接入意见扫描件.pdf"
            source.parent.mkdir(parents=True)
            run_dir.mkdir()
            source.write_bytes(b"")
            evidence_rows = []
            job = {
                "job_id": "VISION-ROUTE-FAIL",
                "file_id": "FILE-001",
                "source_file": "接入系统资料/接入意见扫描件.pdf",
                "page_range": "1-1",
                "route_hint": "apple_vision",
                "fallback_routes": ["document_vision", "model_vision"],
                "expected_fields": ["升压站", "送出线路"],
                "blocking_fields": ["升压站", "送出线路"],
                "status": "queued",
            }

            updated_job, found_fields, evidence_id = module.execute_job(project, run_dir, job, evidence_rows)

        self.assertEqual(updated_job["status"], "failed")
        self.assertEqual(found_fields, [])
        self.assertEqual(evidence_id, "")
        self.assertEqual(
            [attempt["route"] for attempt in updated_job["route_attempts"]],
            ["text_layer_parser", "apple_vision", "document_vision", "model_vision"],
        )
        self.assertTrue(all(attempt["error"] for attempt in updated_job["route_attempts"]))
        self.assertEqual(updated_job["error"], "blocking_fields_not_found")

    def test_ocr_execute_uses_partial_terminal_state_when_some_fields_are_found(self):
        module = load_ocr_execute_module()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            project = tmp_path / "project"
            run_dir = tmp_path / "run"
            source = project / "接入系统资料" / "接入意见.txt"
            source.parent.mkdir(parents=True)
            run_dir.mkdir()
            source.write_text("项目容量100MW/200MWh，接入系统关键页仍需视觉复核。", encoding="utf-8")
            evidence_rows = []
            job = {
                "job_id": "VISION-PARTIAL",
                "file_id": "FILE-001",
                "source_file": "接入系统资料/接入意见.txt",
                "page_range": "1-1",
                "route_hint": "text_layer_parser",
                "fallback_routes": [],
                "expected_fields": ["容量", "升压站"],
                "blocking_fields": ["容量", "升压站"],
                "status": "queued",
            }

            updated_job, found_fields, evidence_id = module.execute_job(project, run_dir, job, evidence_rows)

        self.assertEqual(updated_job["status"], "blocked_business_field_unresolved")
        self.assertEqual(updated_job["error"], "blocking_fields_not_found")
        self.assertIn("容量", found_fields)
        self.assertEqual(evidence_id, "")

    def test_ocr_execute_consumes_document_vision_bundle_after_text_route_is_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            project = tmp_path / "project"
            run_dir = tmp_path / "run"
            source = project / "接入系统资料" / "接入意见扫描件.pdf"
            source.parent.mkdir(parents=True)
            run_dir.mkdir()
            source.write_bytes(b"")

            write_jsonl(
                run_dir / "vision_jobs.jsonl",
                [
                    {
                        "job_id": "VISION-001",
                        "file_id": "FILE-001",
                        "source_file": "接入系统资料/接入意见扫描件.pdf",
                        "page_range": "1-1",
                        "route_hint": "text_layer_parser",
                        "fallback_routes": ["document_vision"],
                        "expected_fields": ["升压站", "送出线路"],
                        "blocking_fields": ["升压站", "送出线路"],
                        "status": "queued",
                    }
                ],
            )
            write_jsonl(
                run_dir / "file_index.jsonl",
                [
                    {
                        "file_id": "FILE-001",
                        "file_name": source.name,
                        "path": "接入系统资料/接入意见扫描件.pdf",
                        "critical_doc_class": "grid_access_opinion",
                        "critical_fields_expected": ["升压站", "送出线路"],
                        "critical_fields_found": [],
                        "critical_fields_missing": ["升压站", "送出线路"],
                        "negative_claim_guard": True,
                        "read_completeness": "partial",
                    }
                ],
            )
            write_csv(
                run_dir / "read_completeness_matrix.csv",
                READ_MATRIX_HEADER,
                [
                    {
                        "file_id": "FILE-001",
                        "file_name": source.name,
                        "path": "接入系统资料/接入意见扫描件.pdf",
                        "critical_doc_class": "grid_access_opinion",
                        "text_layer_status": "empty",
                        "page_image_status": "pending",
                        "page_count": "1",
                        "mixed_layer_suspicion": "True",
                        "read_completeness": "partial",
                        "critical_fields_expected": json.dumps(["升压站", "送出线路"], ensure_ascii=False),
                        "critical_fields_found": "[]",
                        "critical_fields_missing": json.dumps(["升压站", "送出线路"], ensure_ascii=False),
                        "negative_claim_guard": "True",
                        "required_by_modules": json.dumps(["grid_access"], ensure_ascii=False),
                        "report_permission": "scoped_claims_required",
                    }
                ],
            )
            write_csv(run_dir / "page_evidence_index.csv", PAGE_EVIDENCE_HEADER, [])
            (run_dir / "run_status.json").write_text("{}", encoding="utf-8")
            (run_dir / "processing_log.json").write_text('{"events":[]}', encoding="utf-8")

            docvision_dir = run_dir / "modules" / "document_vision"
            bundles_dir = docvision_dir / "bundles"
            bundles_dir.mkdir(parents=True)
            bundle_path = bundles_dir / "access.json"
            bundle_path.write_text(
                json.dumps(
                    {
                        "source_path": str(source),
                        "pages": [
                            {
                                "page_index": 0,
                                "engine": "fixture_document_vision",
                                "text": "项目接入静游智慧光伏升压站，最终经静游智慧光伏~岚县汇集站220kV线路送出。",
                                "text_length": 45,
                            }
                        ],
                        "kv_candidates": [],
                        "tables": [],
                        "quality_report": {"manual_review_pages": []},
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (docvision_dir / "manifest.json").write_text(
                json.dumps(
                    {
                        "documents": [
                            {
                                "source_path": str(source),
                                "bundle_path": str(bundle_path),
                            }
                        ]
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            result = run_script(OCR_EXECUTE, "--project", str(project), "--run", str(run_dir))

            self.assertEqual(result.returncode, 0, result.stderr)
            jobs = [json.loads(line) for line in (run_dir / "vision_jobs.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(jobs[0]["status"], "completed")
            self.assertEqual(jobs[0]["actual_route"], "document_vision")
            self.assertEqual([attempt["route"] for attempt in jobs[0]["route_attempts"]], ["text_layer_parser", "document_vision"])
            self.assertEqual(jobs[0]["route_attempts"][0]["status"], "empty")
            self.assertEqual(jobs[0]["route_attempts"][1]["status"], "succeeded")

            evidence_rows = list(csv.DictReader((run_dir / "page_evidence_index.csv").read_text(encoding="utf-8").splitlines()))
            self.assertEqual(evidence_rows[0]["extraction_method"], "document_vision")
            self.assertIn("静游智慧光伏升压站", evidence_rows[0]["detected_entities"])
            self.assertIn("送出线路", evidence_rows[0]["critical_fields_found"])

            processing_log = json.loads((run_dir / "processing_log.json").read_text(encoding="utf-8"))
            job_events = [event for event in processing_log["events"] if event.get("job_id") == "VISION-001"]
            self.assertEqual(job_events[-1]["actual_route"], "document_vision")
            self.assertEqual([attempt["route"] for attempt in job_events[-1]["route_attempts"]], ["text_layer_parser", "document_vision"])

    def test_apple_vision_route_cannot_consume_document_vision_fallback_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            project = tmp_path / "project"
            run_dir = tmp_path / "run"
            source = project / "合规文件" / "土地证扫描件.pdf"
            source.parent.mkdir(parents=True)
            run_dir.mkdir()
            source.write_bytes(b"")

            write_jsonl(
                run_dir / "vision_jobs.jsonl",
                [
                    {
                        "job_id": "VISION-002",
                        "file_id": "FILE-002",
                        "source_file": "合规文件/土地证扫描件.pdf",
                        "page_range": "1-1",
                        "route_hint": "apple_vision",
                        "fallback_routes": ["document_vision"],
                        "expected_fields": ["权利人", "坐落", "用途", "面积", "期限"],
                        "blocking_fields": ["权利人", "坐落"],
                        "status": "queued",
                    }
                ],
            )
            write_jsonl(
                run_dir / "file_index.jsonl",
                [
                    {
                        "file_id": "FILE-002",
                        "file_name": source.name,
                        "path": "合规文件/土地证扫描件.pdf",
                        "critical_doc_class": "certificate_bundle",
                        "critical_fields_expected": ["权利人", "坐落", "用途", "面积", "期限"],
                        "critical_fields_found": [],
                        "critical_fields_missing": ["权利人", "坐落"],
                        "negative_claim_guard": True,
                        "read_completeness": "partial",
                    }
                ],
            )
            write_csv(
                run_dir / "read_completeness_matrix.csv",
                READ_MATRIX_HEADER,
                [
                    {
                        "file_id": "FILE-002",
                        "file_name": source.name,
                        "path": "合规文件/土地证扫描件.pdf",
                        "critical_doc_class": "certificate_bundle",
                        "text_layer_status": "empty",
                        "page_image_status": "pending",
                        "page_count": "1",
                        "mixed_layer_suspicion": "True",
                        "read_completeness": "partial",
                        "critical_fields_expected": json.dumps(["权利人", "坐落", "用途", "面积", "期限"], ensure_ascii=False),
                        "critical_fields_found": "[]",
                        "critical_fields_missing": json.dumps(["权利人", "坐落"], ensure_ascii=False),
                        "negative_claim_guard": "True",
                        "required_by_modules": json.dumps(["asset"], ensure_ascii=False),
                        "report_permission": "scoped_claims_required",
                    }
                ],
            )
            write_csv(run_dir / "page_evidence_index.csv", PAGE_EVIDENCE_HEADER, [])
            (run_dir / "run_status.json").write_text("{}", encoding="utf-8")
            (run_dir / "processing_log.json").write_text('{"events":[]}', encoding="utf-8")

            docvision_dir = run_dir / "modules" / "document_vision"
            bundles_dir = docvision_dir / "bundles"
            bundles_dir.mkdir(parents=True)
            bundle_path = bundles_dir / "land.json"
            bundle_path.write_text(
                json.dumps(
                    {
                        "source_path": str(source),
                        "pages": [
                            {
                                "page_index": 0,
                                "engine": "fixture_document_vision",
                                "text": "权利人为长治协鑫储能科技有限公司，坐落于山西省长治市屯留区。",
                                "text_length": 36,
                            }
                        ],
                        "kv_candidates": [],
                        "tables": [],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (docvision_dir / "manifest.json").write_text(
                json.dumps(
                    {"documents": [{"source_path": str(source), "bundle_path": str(bundle_path)}]},
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )

            result = run_script(OCR_EXECUTE, "--project", str(project), "--run", str(run_dir))

            self.assertEqual(result.returncode, 0, result.stderr)
            jobs = [json.loads(line) for line in (run_dir / "vision_jobs.jsonl").read_text(encoding="utf-8").splitlines()]
            self.assertEqual(jobs[0]["status"], "completed")
            self.assertEqual(jobs[0]["actual_route"], "document_vision")
            self.assertEqual(
                [attempt["route"] for attempt in jobs[0]["route_attempts"]],
                ["text_layer_parser", "apple_vision", "document_vision"],
            )
            self.assertEqual(jobs[0]["route_attempts"][1]["error_code"], "apple_vision_unavailable")
            evidence_rows = list(csv.DictReader((run_dir / "page_evidence_index.csv").read_text(encoding="utf-8").splitlines()))
            self.assertEqual(evidence_rows[0]["extraction_method"], "document_vision")


if __name__ == "__main__":
    unittest.main()
