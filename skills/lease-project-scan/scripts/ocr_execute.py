#!/usr/bin/env python3
import argparse
import csv
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional

from ocr_preflight import (
    PAGE_EVIDENCE_HEADER,
    READ_MATRIX_HEADER,
    detect_fields,
    json_dumps,
    missing_fields,
    read_probe_text,
    report_permission_for,
    utc_now,
)


DOCUMENT_VISION_CLI = Path("/Users/vamlevord/Developer/document-vision/scripts/run_document_vision_foundation.py")
DOCUMENT_VISION_OUT = Path("modules") / "document_vision"


def load_jsonl(path: Path) -> tuple[list[dict], list[dict]]:
    meta = []
    rows = []
    if not path.exists():
        return meta, rows
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if "artifact_meta" in row:
            meta.append(row)
        else:
            rows.append(row)
    return meta, rows


def write_jsonl(path: Path, meta: list[dict], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in meta:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def parse_json_cell(value: str) -> list[str]:
    if not value:
        return []
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return [item.strip() for item in value.split(";") if item.strip()]
    if isinstance(parsed, list):
        return [str(item) for item in parsed]
    return [str(parsed)]


def bool_cell(value) -> bool:
    if isinstance(value, bool):
        return value
    return str(value).lower() == "true"


def next_evidence_id(rows: list[dict]) -> str:
    max_id = 0
    for row in rows:
        value = row.get("page_evidence_id", "")
        if value.startswith("PE-"):
            try:
                max_id = max(max_id, int(value.split("-", 1)[1]))
            except ValueError:
                continue
    return f"PE-{max_id + 1:03d}"


def source_path_for(project: Path, job: dict) -> Path:
    source = Path(job.get("source_file", ""))
    if source.is_absolute():
        return source
    candidate = project / source
    if candidate.exists():
        return candidate
    matches = list(project.rglob(source.name))
    return matches[0] if matches else candidate


def load_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return list(csv.DictReader(path.read_text(encoding="utf-8").replace("\x00", " ").splitlines()))


def write_csv(path: Path, header: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=header)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key, "") for key in header})


def merge_fields(existing: list[str], found: list[str]) -> list[str]:
    return sorted(set(existing) | set(found))


def update_file_row(row: dict, found_fields: list[str], failed: bool) -> dict:
    expected = row.get("critical_fields_expected", [])
    if isinstance(expected, str):
        expected = parse_json_cell(expected)
    current_found = row.get("critical_fields_found", [])
    if isinstance(current_found, str):
        current_found = parse_json_cell(current_found)
    merged = merge_fields(current_found, found_fields)
    missing = missing_fields(expected, merged)
    row["critical_fields_found"] = merged
    row["critical_fields_missing"] = missing
    if failed or missing:
        row["page_image_status"] = "failed" if failed else row.get("page_image_status", "pending")
        row["read_completeness"] = "partial"
        row["negative_claim_guard"] = True
    else:
        row["page_image_status"] = "succeeded"
        row["read_completeness"] = "complete"
        row["negative_claim_guard"] = False
    row["report_permission"] = report_permission_for(
        row["read_completeness"],
        bool_cell(row["negative_claim_guard"]),
        merged,
    )
    return row


def matrix_row_from_file_row(row: dict) -> dict:
    return {
        key: json_dumps(row[key]) if isinstance(row.get(key), list) else row.get(key, "")
        for key in READ_MATRIX_HEADER
    }


def report_permissions_from_matrix(matrix_rows: list[dict]) -> list[dict]:
    permissions = []
    for row in matrix_rows:
        if row.get("critical_doc_class") == "ordinary":
            continue
        blocking_fields = parse_json_cell(row.get("critical_fields_missing", ""))
        permission = row.get("report_permission", "")
        permissions.append(
            {
                "file_id": row.get("file_id", ""),
                "document_role": row.get("critical_doc_class", ""),
                "permission": permission,
                "blocking_fields": blocking_fields,
                "qa_required": permission in {"scoped_claims_required", "technical_failure_only"},
            }
        )
    return permissions


def route_chain_for(job: dict) -> list[str]:
    routes = []
    primary = job.get("route_hint") or "text_layer_parser"
    routes.append(primary)
    for route in job.get("fallback_routes", []):
        if route not in routes:
            routes.append(route)
    if "text_layer_parser" not in routes:
        routes.insert(0, "text_layer_parser")
    return routes


def load_document_vision_text(run_dir: Path, source_path: Path) -> tuple[str, str]:
    output_dir = run_dir / DOCUMENT_VISION_OUT
    manifest_path = output_dir / "manifest.json"
    if not manifest_path.exists() and DOCUMENT_VISION_CLI.exists():
        completed = subprocess.run(
            [
                sys.executable,
                str(DOCUMENT_VISION_CLI),
                "--input",
                str(source_path),
                "--output-dir",
                str(output_dir),
                "--adapter",
                "generic",
            ],
            text=True,
            capture_output=True,
            check=False,
        )
        if completed.returncode != 0:
            return "", f"document_vision_cli_failed:{completed.stderr.strip() or completed.stdout.strip()}"
    if not manifest_path.exists():
        return "", "document_vision_manifest_missing"

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return "", "document_vision_manifest_invalid"

    source_resolved = str(source_path.resolve()) if source_path.exists() else str(source_path)
    documents = manifest.get("documents", [])
    candidates = []
    for document in documents:
        document_source = document.get("source_path", "")
        if document_source == source_resolved or Path(document_source).name == source_path.name:
            candidates.append(document)
    if not candidates:
        candidates = documents
    if not candidates:
        return "", "document_vision_bundle_missing"

    bundle_path = Path(candidates[0].get("bundle_path", ""))
    if not bundle_path.is_absolute():
        bundle_path = output_dir / bundle_path
    if not bundle_path.exists():
        return "", "document_vision_bundle_missing"

    try:
        bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return "", "document_vision_bundle_invalid"

    page_text = "\n".join(str(page.get("text", "")) for page in bundle.get("pages", []))
    kv_text = "\n".join(
        " ".join(str(value) for value in item.values())
        for item in bundle.get("kv_candidates", [])
        if isinstance(item, dict)
    )
    table_text = "\n".join(json.dumps(table, ensure_ascii=False) for table in bundle.get("tables", []))
    text = "\n".join(part for part in [page_text, kv_text, table_text] if part.strip())
    return text, "succeeded" if text.strip() else "empty"


def run_route(project: Path, run_dir: Path, job: dict, source_path: Path, route: str) -> tuple[str, str]:
    if route in {"text_layer_parser", "text_probe", "pdftotext", "textutil", "strings"}:
        return read_probe_text(source_path)
    if route == "document_vision":
        return load_document_vision_text(run_dir, source_path)
    if route == "model_vision":
        return "", "model_vision_unavailable"
    if route == "apple_vision":
        return "", "apple_vision_unavailable"
    if route == "quicklook_render_plus_apple_vision":
        return "", "quicklook_render_failed"
    if route == "targeted_render_ocr":
        return "", "targeted_render_ocr_unavailable"
    return "", f"unsupported_route:{route}"


def route_attempt(route: str, status: str, found_fields: Optional[list[str]] = None, error: str = "") -> dict:
    return {
        "route": route,
        "status": status,
        "fields_found": found_fields or [],
        "error": error,
        "error_code": error,
    }


def execute_job(project: Path, run_dir: Path, job: dict, evidence_rows: list[dict]) -> tuple[dict, list[str], str]:
    if job.get("status") == "completed":
        return job, [], ""
    if job.get("status") == "blocked_no_route" or job.get("route_hint") == "blocked_no_route":
        job["status"] = "failed"
        job["error"] = "blocked_no_route"
        job["route_attempts"] = []
        return job, [], ""

    source_path = source_path_for(project, job)
    expected = job.get("expected_fields", [])
    blocking_fields = job.get("blocking_fields") or expected
    attempts = []
    best_found_fields = []
    best_text = ""
    best_entities = []
    best_route = ""
    terminal_error = ""

    for route in route_chain_for(job):
        text, text_status = run_route(project, run_dir, job, source_path, route)
        if text_status in {"failed", "empty"} or text_status.startswith((
            "source_text_",
            "document_vision_",
            "unsupported_route",
            "apple_vision_",
            "model_vision_",
            "quicklook_render_",
            "targeted_render_",
        )):
            attempts.append(route_attempt(route, text_status, error=text_status))
            terminal_error = text_status
            continue
        found_fields, entities = detect_fields(text)
        best_found_fields = merge_fields(best_found_fields, found_fields)
        remaining = missing_fields(blocking_fields, best_found_fields)
        attempts.append(route_attempt(route, "succeeded" if not remaining else "partial", found_fields))
        if not remaining:
            best_text = text
            best_entities = entities
            best_route = route
            break
        terminal_error = "blocking_fields_not_found"

    job["route_attempts"] = attempts
    if not best_route:
        job["status"] = "blocked_business_field_unresolved" if best_found_fields else "failed"
        job["error"] = "blocking_fields_not_found" if best_found_fields or attempts else (terminal_error or "blocking_fields_not_found")
        return job, best_found_fields, ""

    evidence_id = next_evidence_id(evidence_rows)
    evidence_rows.append(
        {
            "page_evidence_id": evidence_id,
            "file_id": job.get("file_id", ""),
            "file_name": source_path.name,
            "page_no": str(job.get("page_range", "1").split("-", 1)[0] or "1"),
            "layer_type": "page_image",
            "extraction_method": best_route,
            "locator_text": best_text[:120].replace("\n", " "),
            "ocr_text_excerpt": best_text[:240].replace("\n", " "),
            "detected_entities": json_dumps(best_entities),
            "critical_fields_found": json_dumps(best_found_fields),
            "confidence": "medium",
            "producer": "ocr_execute",
        }
    )
    job["status"] = "completed"
    job["actual_route"] = best_route
    job["result_pointer"] = f"page_evidence_index.csv#{evidence_id}"
    job["error"] = ""
    return job, best_found_fields, evidence_id


def main() -> int:
    parser = argparse.ArgumentParser(description="Execute queued lease-project-scan OCR/vision jobs.")
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--mode", choices=["quick_takeaway", "standard", "deep"], default="standard")
    args = parser.parse_args()

    start = time.time()
    _, jobs = load_jsonl(args.run / "vision_jobs.jsonl")
    file_meta, file_rows = load_jsonl(args.run / "file_index.jsonl")
    matrix_rows = load_csv(args.run / "read_completeness_matrix.csv")
    evidence_rows = load_csv(args.run / "page_evidence_index.csv")
    status_path = args.run / "run_status.json"
    status = json.loads(status_path.read_text(encoding="utf-8")) if status_path.exists() else {}
    log_path = args.run / "processing_log.json"
    processing_log = json.loads(log_path.read_text(encoding="utf-8")) if log_path.exists() else {"events": []}

    processing_log.setdefault("events", []).append(
        {
            "ts": utc_now(),
            "event": "ocr_execution_started",
            "mode": args.mode,
            "jobs": len(jobs),
        }
    )

    file_rows_by_id = {row.get("file_id"): row for row in file_rows}
    matrix_by_id = {row.get("file_id"): row for row in matrix_rows}
    completed = 0
    failed = 0
    partial = 0

    for index, job in enumerate(jobs):
        updated_job, found_fields, evidence_id = execute_job(args.project, args.run, job, evidence_rows)
        jobs[index] = updated_job
        file_id = updated_job.get("file_id", "")
        failed_job = updated_job.get("status") == "failed"
        if failed_job:
            failed += 1
        elif updated_job.get("status") == "completed":
            completed += 1
        else:
            partial += 1

        if file_id in file_rows_by_id:
            file_rows_by_id[file_id] = update_file_row(file_rows_by_id[file_id], found_fields, failed_job)
        if file_id in matrix_by_id and file_id in file_rows_by_id:
            matrix_by_id[file_id] = matrix_row_from_file_row(file_rows_by_id[file_id])

        processing_log["events"].append(
            {
                "ts": utc_now(),
                "event": "ocr_job_completed" if updated_job.get("status") == "completed" else "ocr_job_failed",
                "job_id": updated_job.get("job_id", ""),
                "file_id": file_id,
                "status": updated_job.get("status", ""),
                "error": updated_job.get("error", ""),
                "result_pointer": updated_job.get("result_pointer", ""),
                "page_evidence_id": evidence_id,
                "actual_route": updated_job.get("actual_route", ""),
                "route_attempts": updated_job.get("route_attempts", []),
            }
        )

    matrix_rows = [matrix_by_id.get(row.get("file_id"), row) for row in matrix_rows]
    file_rows = [file_rows_by_id.get(row.get("file_id"), row) for row in file_rows]
    write_jsonl(args.run / "file_index.jsonl", file_meta, file_rows)
    write_jsonl(args.run / "vision_jobs.jsonl", [], jobs)
    write_csv(args.run / "read_completeness_matrix.csv", READ_MATRIX_HEADER, matrix_rows)
    write_csv(args.run / "page_evidence_index.csv", PAGE_EVIDENCE_HEADER, evidence_rows)

    unfinished_jobs = [job for job in jobs if job.get("status") != "completed"]
    partial_rows = [
        row for row in matrix_rows
        if row.get("read_completeness") in {"partial", "failed"} or bool_cell(row.get("negative_claim_guard"))
    ]
    duration = round(time.time() - start, 3)
    status["ocr_execution"] = {
        "status": "partial" if unfinished_jobs else "completed",
        "started_at": processing_log["events"][-(len(jobs) + 1)]["ts"] if jobs else utc_now(),
        "ended_at": utc_now(),
        "duration_seconds": duration,
        "jobs_total": len(jobs),
        "jobs_completed": completed,
        "jobs_failed": failed,
        "jobs_partial": partial,
    }
    status["unfinished_jobs"] = unfinished_jobs
    status["report_permissions"] = report_permissions_from_matrix(matrix_rows)
    status["report_stage_recommendation"] = "partial_final" if unfinished_jobs or partial_rows else "final"
    processing_log["events"].append(
        {
            "ts": utc_now(),
            "event": "ocr_execution_completed",
            "duration_seconds": duration,
            "jobs_completed": completed,
            "jobs_failed": failed,
        }
    )
    status_path.write_text(json.dumps(status, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    log_path.write_text(json.dumps(processing_log, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
