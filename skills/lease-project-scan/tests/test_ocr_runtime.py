import csv
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
HEALTHCHECK = SKILL_DIR / "scripts" / "ocr_healthcheck.py"
PREFLIGHT = SKILL_DIR / "scripts" / "ocr_preflight.py"
OCR_EXECUTE = SKILL_DIR / "scripts" / "ocr_execute.py"

REQUIRED_ROUTES = {
    "pdftotext",
    "textutil",
    "strings",
    "qlmanage",
    "sips",
    "apple_vision",
    "document_vision",
    "python_rapidocr",
    "python_paddleocr",
    "python_pypdfium2",
    "tesseract",
    "ocrmypdf",
    "model_vision",
}

REQUIRED_ARTIFACTS = {
    "file_index.jsonl",
    "read_completeness_matrix.csv",
    "read_completeness_matrix.meta.json",
    "vision_jobs.jsonl",
    "page_candidates.jsonl",
    "page_evidence_index.csv",
    "run_status.json",
    "processing_log.json",
    "ocr_capability_registry.json",
    "ocr_registry_snapshot.json",
    "quick_probe_result.json",
}


def run_script(script: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, str(script), *args],
        cwd=str(SKILL_DIR),
        text=True,
        capture_output=True,
        check=False,
    )


def write_registry(path: Path) -> None:
    result = run_script(HEALTHCHECK, "--write", str(path), "--print-json")
    if result.returncode != 0:
        raise AssertionError(result.stderr or result.stdout)


def load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if "artifact_meta" not in row:
            rows.append(row)
    return rows


class OcrRuntimeTest(unittest.TestCase):
    def test_healthcheck_writes_registry_with_required_routes(self):
        with tempfile.TemporaryDirectory() as tmp:
            registry_path = Path(tmp) / "ocr_capability_registry.json"

            result = run_script(HEALTHCHECK, "--write", str(registry_path), "--print-json")

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(registry_path.exists())
            registry = json.loads(registry_path.read_text(encoding="utf-8"))
            printed = json.loads(result.stdout)

        for payload in [registry, printed]:
            self.assertEqual(payload["registry_schema_version"], 1)
            self.assertEqual(payload["registry_cache_status"], "fresh")
            self.assertIn("last_full_healthcheck_at", payload)
            self.assertEqual(payload["freshness_ttl_days"], 30)
            self.assertEqual(payload["warning_after_days"], 7)
            self.assertEqual(payload["project_preflight_budget_seconds"]["standard_min"], 120)
            self.assertEqual(payload["project_preflight_budget_seconds"]["standard_max"], 180)
            self.assertTrue(REQUIRED_ROUTES.issubset(payload["routes"].keys()))
            for route_name in REQUIRED_ROUTES:
                route = payload["routes"][route_name]
                self.assertIn("available", route)
                self.assertIn("command_or_entrypoint", route)
                self.assertIn("best_for", route)
                self.assertIn("relative_speed", route)
                self.assertIn("last_probe_status", route)
                self.assertIn("failure_reason", route)

    def test_preflight_generates_required_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            registry_path = tmp_path / "registry.json"
            project = tmp_path / "project"
            run_dir = tmp_path / "run"
            (project / "普通资料").mkdir(parents=True)
            (project / "普通资料" / "项目说明.txt").write_text("项目位于山西省，建设规模100MW/200MWh。", encoding="utf-8")
            access_dir = project / "娄烦储实能源科技有限公司项目合规文件"
            access_dir.mkdir()
            (access_dir / "接入系统方案的意见.wps").write_text(
                "晋电发展〔2025〕1015号\n接入静游智慧光伏升压站。\n",
                encoding="utf-8",
            )
            (project / "土地证图片.jpg").write_bytes(b"fake image bytes")
            write_registry(registry_path)

            result = run_script(
                PREFLIGHT,
                "--project",
                str(project),
                "--out",
                str(run_dir),
                "--mode",
                "standard",
                "--registry",
                str(registry_path),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            for artifact in REQUIRED_ARTIFACTS:
                self.assertTrue((run_dir / artifact).exists(), artifact)
            status = json.loads((run_dir / "run_status.json").read_text(encoding="utf-8"))
            self.assertEqual(status["run_mode"], "standard")
            self.assertEqual(status["project_preflight"]["status"], "completed")
            self.assertGreaterEqual(status["project_preflight"]["files_indexed"], 3)
            self.assertEqual(status["registry_snapshot_path"], str(run_dir / "ocr_registry_snapshot.json"))
            self.assertEqual(status["quick_probe_result_path"], str(run_dir / "quick_probe_result.json"))
            quick_probe = json.loads((run_dir / "quick_probe_result.json").read_text(encoding="utf-8"))
            self.assertTrue(quick_probe["attempted"])

    def test_preflight_sanitizes_nul_bytes_from_csv_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            registry_path = tmp_path / "registry.json"
            project = tmp_path / "project"
            run_dir = tmp_path / "run"
            access_dir = project / "接入系统资料"
            access_dir.mkdir(parents=True)
            (access_dir / "接入意见扫描件.pdf").write_bytes(
                "接入系统方案\n项目接入新西殿500kV变电站，送出线路π接辛庄。".encode("utf-8") + b"\x00\x00"
            )
            write_registry(registry_path)

            result = run_script(
                PREFLIGHT,
                "--project",
                str(project),
                "--out",
                str(run_dir),
                "--mode",
                "standard",
                "--registry",
                str(registry_path),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            for artifact in ["page_evidence_index.csv", "read_completeness_matrix.csv"]:
                raw = (run_dir / artifact).read_bytes()
                self.assertNotIn(b"\x00", raw, artifact)
                rows = list(csv.DictReader((run_dir / artifact).read_text(encoding="utf-8").splitlines()))
                self.assertTrue(rows)

    def test_preflight_flags_wps_grid_access_opinion_for_vision(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            registry_path = tmp_path / "registry.json"
            project = tmp_path / "project"
            run_dir = tmp_path / "run"
            access_dir = project / "娄烦储实能源科技有限公司项目合规文件"
            access_dir.mkdir(parents=True)
            (access_dir / "接入系统方案的意见.wps").write_text(
                "\n".join(
                    [
                        "国网山西省电力公司文件 晋电发展〔2025〕1015号",
                        "项目接入静游智慧光伏升压站。",
                        "过渡期经静游智慧光伏~袁家村站220kV线路送出。",
                        "最终经静游智慧光伏~岚县汇集站220kV线路送出。",
                    ]
                ),
                encoding="utf-8",
            )
            write_registry(registry_path)

            result = run_script(
                PREFLIGHT,
                "--project",
                str(project),
                "--out",
                str(run_dir),
                "--mode",
                "standard",
                "--registry",
                str(registry_path),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            file_rows = load_jsonl(run_dir / "file_index.jsonl")
            access_row = [row for row in file_rows if row["file_name"] == "接入系统方案的意见.wps"][0]
            self.assertEqual(access_row["critical_doc_class"], "grid_access_opinion")
            self.assertTrue(access_row["mixed_layer_suspicion"])
            self.assertIn(access_row["read_completeness"], {"partial", "page_vision_ready"})
            self.assertIn("接入批复文号", access_row["critical_fields_found"])
            self.assertIn("升压站", access_row["critical_fields_found"])
            self.assertIn("送出线路", access_row["critical_fields_found"])

            jobs = load_jsonl(run_dir / "vision_jobs.jsonl")
            self.assertTrue(any(job["priority"] == "P0" and job["file_id"] == access_row["file_id"] for job in jobs))
            evidence_rows = list(csv.DictReader((run_dir / "page_evidence_index.csv").read_text(encoding="utf-8").splitlines()))
            evidence_text = "\n".join(row["critical_fields_found"] + row["detected_entities"] for row in evidence_rows)
            self.assertIn("静游智慧光伏升压站", evidence_text)
            self.assertIn("静游智慧光伏~袁家村站220kV线路", evidence_text)
            self.assertIn("静游智慧光伏~岚县汇集站220kV线路", evidence_text)

    def test_preflight_negative_claim_guard_when_access_image_layer_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            registry_path = tmp_path / "registry.json"
            project = tmp_path / "project"
            run_dir = tmp_path / "run"
            access_dir = project / "接入系统资料"
            access_dir.mkdir(parents=True)
            (access_dir / "接入系统方案的意见.wps").write_text(
                "接入系统方案的意见\n详见附件。\n",
                encoding="utf-8",
            )
            write_registry(registry_path)

            result = run_script(
                PREFLIGHT,
                "--project",
                str(project),
                "--out",
                str(run_dir),
                "--mode",
                "standard",
                "--registry",
                str(registry_path),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            file_rows = load_jsonl(run_dir / "file_index.jsonl")
            access_row = file_rows[0]
            self.assertEqual(access_row["critical_doc_class"], "grid_access_opinion")
            self.assertEqual(access_row["page_image_status"], "pending")
            self.assertEqual(access_row["read_completeness"], "partial")
            self.assertTrue(access_row["negative_claim_guard"])
            self.assertIn("升压站", access_row["critical_fields_missing"])
            self.assertIn("送出线路", access_row["critical_fields_missing"])
            status = json.loads((run_dir / "run_status.json").read_text(encoding="utf-8"))
            self.assertEqual(status["report_stage_recommendation"], "partial_final")

    def test_page_candidates_are_deterministic_and_merge_into_vision_jobs(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            registry_path = tmp_path / "registry.json"
            project = tmp_path / "project"
            run_dir = tmp_path / "run"
            access_dir = project / "娄烦储实能源科技有限公司项目合规文件"
            access_dir.mkdir(parents=True)
            (access_dir / "接入系统方案的意见.wps").write_text(
                "\n".join(
                    [
                        "接入系统方案的意见",
                        "项目容量100MW/200MWh。",
                        "项目接入静游智慧光伏升压站。",
                        "过渡期经静游智慧光伏~袁家村站220kV线路送出。",
                        "最终经静游智慧光伏~岚县汇集站220kV线路送出。",
                    ]
                ),
                encoding="utf-8",
            )
            write_registry(registry_path)

            result = run_script(
                PREFLIGHT,
                "--project",
                str(project),
                "--out",
                str(run_dir),
                "--mode",
                "standard",
                "--registry",
                str(registry_path),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            candidates = [
                row for row in load_jsonl(run_dir / "page_candidates.jsonl")
                if "artifact_meta" not in row
            ]
            self.assertEqual(len(candidates), 1)
            candidate = candidates[0]
            self.assertEqual(candidate["document_role"], "grid_access_opinion")
            self.assertEqual(candidate["priority"], "P0")
            self.assertEqual(candidate["page_range"], "1-1")
            self.assertIn("role_required_first_pages", candidate["candidate_reason"])
            self.assertIn("shared_facility_signal", candidate["candidate_reason"])
            self.assertEqual(candidate["target_fields"], ["接入点", "升压站", "送出线路", "电压等级", "容量"])
            self.assertEqual(candidate["status"], "queued")

            jobs = load_jsonl(run_dir / "vision_jobs.jsonl")
            self.assertEqual(len(jobs), 1)
            job = jobs[0]
            self.assertEqual(job["page_candidates"], [candidate["candidate_id"]])
            self.assertEqual(job["route_hint"], "quicklook_render_plus_apple_vision")
            self.assertIn("document_vision", job["fallback_routes"])
            self.assertIn("model_vision", job["fallback_routes"])

    def test_route_fallback_uses_document_vision_when_apple_vision_is_degraded(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            registry_path = tmp_path / "registry.json"
            project = tmp_path / "project"
            run_dir = tmp_path / "run"
            land_dir = project / "土地证照"
            land_dir.mkdir(parents=True)
            (land_dir / "不动产权证.jpg").write_bytes(b"fake image bytes")
            write_registry(registry_path)
            registry = json.loads(registry_path.read_text(encoding="utf-8"))
            registry["routes"]["apple_vision"]["available"] = False
            registry["routes"]["apple_vision"]["last_probe_status"] = "failed_recently"
            registry["routes"]["apple_vision"]["failure_reason"] = "fixture_degraded"
            registry["routes"]["document_vision"]["available"] = True
            registry_path.write_text(json.dumps(registry, ensure_ascii=False), encoding="utf-8")

            result = run_script(
                PREFLIGHT,
                "--project",
                str(project),
                "--out",
                str(run_dir),
                "--mode",
                "standard",
                "--registry",
                str(registry_path),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            jobs = load_jsonl(run_dir / "vision_jobs.jsonl")
            self.assertEqual(len(jobs), 1)
            self.assertEqual(jobs[0]["route_hint"], "document_vision")
            self.assertIn("primary_route_unavailable:apple_vision", jobs[0]["route_decision_reason"])

    def test_read_completeness_meta_and_report_permission_are_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            registry_path = tmp_path / "registry.json"
            project = tmp_path / "project"
            run_dir = tmp_path / "run"
            access_dir = project / "接入系统资料"
            access_dir.mkdir(parents=True)
            (access_dir / "接入系统方案的意见.wps").write_text("接入系统方案的意见\n详见附件。\n", encoding="utf-8")
            write_registry(registry_path)

            result = run_script(
                PREFLIGHT,
                "--project",
                str(project),
                "--out",
                str(run_dir),
                "--mode",
                "standard",
                "--registry",
                str(registry_path),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            meta = json.loads((run_dir / "read_completeness_matrix.meta.json").read_text(encoding="utf-8"))
            self.assertEqual(meta["artifact_name"], "read_completeness_matrix.csv")
            self.assertEqual(meta["schema_version"], "1.0")
            self.assertTrue(meta["source_hash"])

            matrix_rows = list(csv.DictReader((run_dir / "read_completeness_matrix.csv").read_text(encoding="utf-8").splitlines()))
            self.assertEqual(matrix_rows[0]["report_permission"], "scoped_claims_required")

            status = json.loads((run_dir / "run_status.json").read_text(encoding="utf-8"))
            self.assertEqual(status["report_permissions"][0]["permission"], "scoped_claims_required")
            self.assertTrue(status["report_permissions"][0]["qa_required"])
            self.assertIn("升压站", status["report_permissions"][0]["blocking_fields"])

    def test_legacy_vision_jobs_are_promoted_to_legacy_page_candidates(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            legacy_jobs = tmp_path / "vision_jobs.jsonl"
            legacy_jobs.write_text(
                json.dumps(
                    {
                        "job_id": "VISION-001",
                        "file_id": "FILE-001",
                        "source_file": "接入系统方案的意见.wps",
                        "page_range": "1-3",
                        "trigger": "grid_access_opinion",
                        "priority": "P0",
                        "expected_fields": ["接入点", "升压站", "送出线路"],
                    },
                    ensure_ascii=False,
                )
                + "\n",
                encoding="utf-8",
            )

            result = run_script(PREFLIGHT, "--promote-legacy-vision-jobs", str(legacy_jobs))

            self.assertEqual(result.returncode, 0, result.stderr)
            promoted = [row for row in json.loads(result.stdout)["page_candidates"]]
            self.assertEqual(promoted[0]["legacy_candidate"], True)
            self.assertEqual(promoted[0]["status"], "queued")
            self.assertEqual(promoted[0]["page_range"], "1-3")

    def test_ocr_execute_completes_pending_jobs_and_updates_read_completeness(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            registry_path = tmp_path / "registry.json"
            project = tmp_path / "project"
            run_dir = tmp_path / "run"
            access_dir = project / "接入系统资料"
            access_dir.mkdir(parents=True)
            (access_dir / "接入系统方案的意见.wps").write_text(
                "\n".join(
                    [
                        "接入系统方案的意见",
                        "项目容量100MW/200MWh。",
                        "项目接入静游智慧光伏升压站。",
                        "过渡期经静游智慧光伏~袁家村站220kV线路送出。",
                        "最终经静游智慧光伏~岚县汇集站220kV线路送出。",
                    ]
                ),
                encoding="utf-8",
            )
            write_registry(registry_path)
            preflight = run_script(
                PREFLIGHT,
                "--project",
                str(project),
                "--out",
                str(run_dir),
                "--mode",
                "standard",
                "--registry",
                str(registry_path),
            )
            self.assertEqual(preflight.returncode, 0, preflight.stderr)

            result = run_script(
                OCR_EXECUTE,
                "--project",
                str(project),
                "--run",
                str(run_dir),
                "--mode",
                "standard",
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            jobs = load_jsonl(run_dir / "vision_jobs.jsonl")
            self.assertEqual(jobs[0]["status"], "completed")
            self.assertIn("page_evidence_index.csv#PE-", jobs[0]["result_pointer"])
            self.assertEqual(jobs[0]["error"], "")

            evidence_rows = list(csv.DictReader((run_dir / "page_evidence_index.csv").read_text(encoding="utf-8").splitlines()))
            execute_rows = [row for row in evidence_rows if row["producer"] == "ocr_execute"]
            self.assertEqual(len(execute_rows), 1)
            self.assertEqual(execute_rows[0]["layer_type"], "page_image")
            self.assertIn("静游智慧光伏升压站", execute_rows[0]["detected_entities"])
            self.assertIn("送出线路", execute_rows[0]["critical_fields_found"])

            matrix_rows = list(csv.DictReader((run_dir / "read_completeness_matrix.csv").read_text(encoding="utf-8").splitlines()))
            self.assertEqual(matrix_rows[0]["page_image_status"], "succeeded")
            self.assertEqual(matrix_rows[0]["read_completeness"], "complete")
            self.assertEqual(matrix_rows[0]["negative_claim_guard"], "False")
            self.assertEqual(matrix_rows[0]["report_permission"], "strong_claims_allowed")

            status = json.loads((run_dir / "run_status.json").read_text(encoding="utf-8"))
            self.assertEqual(status["ocr_execution"]["status"], "completed")
            self.assertEqual(status["unfinished_jobs"], [])
            self.assertEqual(status["report_permissions"][0]["permission"], "strong_claims_allowed")

    def test_ocr_execute_failed_jobs_keep_scoped_report_permission(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            registry_path = tmp_path / "registry.json"
            project = tmp_path / "project"
            run_dir = tmp_path / "run"
            access_dir = project / "接入系统资料"
            access_dir.mkdir(parents=True)
            (access_dir / "接入系统方案的意见.wps").write_text(
                "接入系统方案的意见\n详见附件。\n",
                encoding="utf-8",
            )
            write_registry(registry_path)
            preflight = run_script(
                PREFLIGHT,
                "--project",
                str(project),
                "--out",
                str(run_dir),
                "--mode",
                "standard",
                "--registry",
                str(registry_path),
            )
            self.assertEqual(preflight.returncode, 0, preflight.stderr)

            result = run_script(
                OCR_EXECUTE,
                "--project",
                str(project),
                "--run",
                str(run_dir),
                "--mode",
                "standard",
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            jobs = load_jsonl(run_dir / "vision_jobs.jsonl")
            self.assertEqual(jobs[0]["status"], "failed")
            self.assertEqual(jobs[0]["error"], "blocking_fields_not_found")

            matrix_rows = list(csv.DictReader((run_dir / "read_completeness_matrix.csv").read_text(encoding="utf-8").splitlines()))
            self.assertEqual(matrix_rows[0]["page_image_status"], "failed")
            self.assertEqual(matrix_rows[0]["read_completeness"], "partial")
            self.assertEqual(matrix_rows[0]["negative_claim_guard"], "True")
            self.assertEqual(matrix_rows[0]["report_permission"], "scoped_claims_required")

            status = json.loads((run_dir / "run_status.json").read_text(encoding="utf-8"))
            self.assertEqual(status["ocr_execution"]["status"], "partial")
            self.assertEqual(status["unfinished_jobs"][0]["status"], "failed")
            self.assertEqual(status["report_stage_recommendation"], "partial_final")


if __name__ == "__main__":
    unittest.main()
