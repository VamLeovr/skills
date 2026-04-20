#!/usr/bin/env python3

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
MONITORED_CODE_PATHS = [
    SCRIPT_DIR / "document_vision_core.py",
    SCRIPT_DIR / "run_document_vision.py",
    SCRIPT_DIR / "summarize_benchmark_dir.py",
]


def classify_effective_status(*, process_status: str, returncode: str, manifest_exists: bool, bundle_exists: bool) -> str:
    if bundle_exists:
        if process_status == "ok":
            return "ok"
        return "artifact_ok_process_error"
    if manifest_exists:
        return "manifest_only"
    if process_status == "timeout" or returncode == "timeout":
        return "timeout"
    return process_status or "missing"


def bundle_quality_metrics(bundle: dict[str, Any]) -> dict[str, int]:
    tables = bundle.get("tables") or []
    pages = bundle.get("pages") or []
    quality_report = bundle.get("quality_report") or {}
    return {
        "tables_count": len(tables),
        "table_row_count_sum": sum(len(table.get("rows") or []) for table in tables),
        "table_max_columns": max((max((len(row) for row in table.get("rows") or []), default=0) for table in tables), default=0),
        "kv_count": len(bundle.get("kv_candidates") or []),
        "manual_review_count": len(quality_report.get("manual_review_pages") or []),
        "text_length_sum": sum(int(page.get("text_length") or 0) for page in pages),
    }


def normalize_cell(value: Any) -> str:
    return " ".join(str(value).split()).strip()


def normalize_row(row: list[Any]) -> list[str]:
    return [normalize_cell(cell) for cell in row]


def row_label(row: list[str]) -> str:
    for cell in row:
        if cell:
            return cell
    return ""


def score_truth_document(bundle: dict[str, Any], truth_document: dict[str, Any]) -> dict[str, Any]:
    metrics: dict[str, Any] = {
        "expected_anchor_rows": 0,
        "matched_anchor_labels": 0,
        "exact_anchor_rows": 0,
        "anchor_cell_match_count": 0,
        "anchor_cell_total": 0,
        "anchor_label_recall": 0.0,
        "anchor_exact_row_recall": 0.0,
        "anchor_cell_accuracy": 0.0,
    }

    expected_rows = truth_document.get("anchor_rows") or []
    if not expected_rows:
        return metrics

    actual_rows = [
        normalize_row(row)
        for table in (bundle.get("tables") or [])
        for row in (table.get("rows") or [])
    ]
    actual_exact_rows = {tuple(row) for row in actual_rows}
    actual_by_label: dict[str, list[str]] = {}
    for row in actual_rows:
        label = row_label(row)
        if label and label not in actual_by_label:
            actual_by_label[label] = row

    for expected_row in expected_rows:
        normalized_expected = normalize_row(expected_row)
        if not normalized_expected:
            continue
        metrics["expected_anchor_rows"] += 1
        metrics["anchor_cell_total"] += len(normalized_expected)

        if tuple(normalized_expected) in actual_exact_rows:
            metrics["matched_anchor_labels"] += 1
            metrics["exact_anchor_rows"] += 1
            metrics["anchor_cell_match_count"] += len(normalized_expected)
            continue

        expected_label = row_label(normalized_expected)
        actual_row = actual_by_label.get(expected_label)
        if actual_row is None:
            continue

        metrics["matched_anchor_labels"] += 1
        metrics["anchor_cell_match_count"] += sum(
            1
            for index, expected_cell in enumerate(normalized_expected)
            if index < len(actual_row) and actual_row[index] == expected_cell
        )

    expected_anchor_rows = metrics["expected_anchor_rows"]
    anchor_cell_total = metrics["anchor_cell_total"]
    if expected_anchor_rows:
        metrics["anchor_label_recall"] = metrics["matched_anchor_labels"] / expected_anchor_rows
        metrics["anchor_exact_row_recall"] = metrics["exact_anchor_rows"] / expected_anchor_rows
    if anchor_cell_total:
        metrics["anchor_cell_accuracy"] = metrics["anchor_cell_match_count"] / anchor_cell_total
    return metrics


def classify_artifact_freshness(*, artifact_paths: list[Path], dependency_paths: list[Path]) -> tuple[str, list[str]]:
    existing_artifacts = [path for path in artifact_paths if path.exists()]
    if not existing_artifacts:
        return "missing", []

    artifact_mtime = min(path.stat().st_mtime for path in existing_artifacts)
    stale_inputs = sorted(
        {
            path.name
            for path in dependency_paths
            if path.exists() and path.stat().st_mtime > artifact_mtime
        }
    )
    if stale_inputs:
        return "stale", stale_inputs
    return "fresh", []


def load_truth_documents(path: Path | None) -> dict[str, dict[str, Any]]:
    if path is None or not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    documents = payload.get("documents") or payload.get("fixtures") or []
    truth_documents: dict[str, dict[str, Any]] = {}
    for document in documents:
        source_name = document.get("source_name")
        if not source_name and document.get("source_path"):
            source_name = Path(document["source_path"]).name
        if source_name:
            truth_documents[source_name] = document
    return truth_documents


def load_existing_summary(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def enrich_row(
    row: dict[str, str],
    *,
    benchmark_dir: Path,
    truth_documents: dict[str, dict[str, Any]] | None = None,
    truth_set_path: Path | None = None,
) -> dict[str, Any]:
    label = row.get("label", "")
    run_dir = benchmark_dir / label if label else benchmark_dir
    manifest_path = run_dir / "manifest.json"
    manifest_exists = manifest_path.exists()
    bundle_exists = False
    truth_documents = truth_documents or {}
    metrics = {
        "tables_count": int(row.get("tables_count") or 0),
        "table_row_count_sum": 0,
        "table_max_columns": 0,
        "kv_count": int(row.get("kv_count") or 0),
        "manual_review_count": int(row.get("manual_review_count") or 0),
        "text_length_sum": int(row.get("text_length_sum") or 0),
    }
    truth_metrics: dict[str, Any] = {
        "truth_available": False,
        "expected_anchor_rows": 0,
        "matched_anchor_labels": 0,
        "exact_anchor_rows": 0,
        "anchor_cell_match_count": 0,
        "anchor_cell_total": 0,
        "anchor_label_recall": 0.0,
        "anchor_exact_row_recall": 0.0,
        "anchor_cell_accuracy": 0.0,
    }
    artifact_paths = [manifest_path]
    dependency_paths = list(MONITORED_CODE_PATHS)
    source_path = Path(row["source"]).expanduser().resolve() if row.get("source") else None
    if source_path is not None:
        dependency_paths.append(source_path)
    if truth_set_path is not None:
        dependency_paths.append(truth_set_path)

    if manifest_exists:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        documents = manifest.get("documents") or []
        if documents:
            bundle_path = Path(documents[0]["bundle_path"])
            bundle_exists = bundle_path.exists()
            artifact_paths.append(bundle_path)
            if bundle_exists:
                bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
                metrics = bundle_quality_metrics(bundle)
                truth_document = truth_documents.get(Path(row.get("source", "")).name)
                if truth_document:
                    truth_metrics = {"truth_available": True}
                    truth_metrics.update(score_truth_document(bundle, truth_document))

    freshness_status, stale_inputs = classify_artifact_freshness(
        artifact_paths=artifact_paths,
        dependency_paths=dependency_paths,
    )

    enriched = dict(row)
    enriched["artifact_status"] = classify_effective_status(
        process_status=row.get("status", ""),
        returncode=row.get("returncode", ""),
        manifest_exists=manifest_exists,
        bundle_exists=bundle_exists,
    )
    enriched["manifest_exists"] = str(manifest_exists)
    enriched["bundle_exists"] = str(bundle_exists)
    enriched["freshness_status"] = freshness_status
    enriched["stale_inputs"] = ",".join(stale_inputs)
    enriched.update({key: str(value) for key, value in metrics.items()})
    enriched.update({key: str(value) for key, value in truth_metrics.items()})
    return enriched


def write_summary(rows: list[dict[str, Any]], output_path: Path) -> None:
    if not rows:
        output_path.write_text("", encoding="utf-8")
        return
    fieldnames: list[str] = []
    for row in rows:
        for key in row.keys():
            if key not in fieldnames:
                fieldnames.append(key)
    with output_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Enrich a document-vision benchmark directory with artifact-aware summary fields.")
    parser.add_argument("--benchmark-dir", required=True, help="Benchmark directory that contains summary.csv and per-run subfolders")
    parser.add_argument("--output", help="Output CSV path; defaults to <benchmark-dir>/enriched_summary.csv")
    parser.add_argument("--truth-set", help="Optional JSON file that defines anchor-row truth documents by source basename")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    benchmark_dir = Path(args.benchmark_dir).expanduser().resolve()
    summary_path = benchmark_dir / "summary.csv"
    output_path = Path(args.output).expanduser().resolve() if args.output else benchmark_dir / "enriched_summary.csv"
    truth_set_path = Path(args.truth_set).expanduser().resolve() if args.truth_set else None
    truth_documents = load_truth_documents(truth_set_path) if truth_set_path else {}
    rows = load_existing_summary(summary_path)
    enriched_rows = [
        enrich_row(row, benchmark_dir=benchmark_dir, truth_documents=truth_documents, truth_set_path=truth_set_path)
        for row in rows
    ]
    write_summary(enriched_rows, output_path)


if __name__ == "__main__":
    main()
