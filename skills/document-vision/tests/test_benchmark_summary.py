from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from summarize_benchmark_dir import (  # noqa: E402
    bundle_quality_metrics,
    classify_artifact_freshness,
    classify_effective_status,
    score_truth_document,
)


class BenchmarkSummaryTests(unittest.TestCase):
    def test_classify_effective_status_prefers_bundle_validity(self) -> None:
        status = classify_effective_status(
            process_status="error",
            returncode="-9",
            manifest_exists=True,
            bundle_exists=True,
        )
        self.assertEqual(status, "artifact_ok_process_error")

    def test_bundle_quality_metrics_reports_row_and_column_shape(self) -> None:
        metrics = bundle_quality_metrics(
            {
                "tables": [
                    {"rows": [["项目", "本期", "上期"], ["营收", "100", "90"]]},
                    {"rows": [["现金", "50"]]},
                ],
                "kv_candidates": [{"key": "净利润", "value": "10"}],
                "quality_report": {"manual_review_pages": [2]},
                "pages": [{"text_length": 120}, {"text_length": 80}],
            }
        )
        self.assertEqual(metrics["tables_count"], 2)
        self.assertEqual(metrics["table_row_count_sum"], 3)
        self.assertEqual(metrics["table_max_columns"], 3)
        self.assertEqual(metrics["kv_count"], 1)
        self.assertEqual(metrics["manual_review_count"], 1)
        self.assertEqual(metrics["text_length_sum"], 200)

    def test_score_truth_document_uses_anchor_rows(self) -> None:
        metrics = score_truth_document(
            bundle={
                "tables": [
                    {
                        "rows": [
                            ["项目", "本期", "上期"],
                            ["营收", "100", "90"],
                            ["净利润", "10", "9"],
                        ]
                    }
                ]
            },
            truth_document={
                "anchor_rows": [
                    ["项目", "本期", "上期"],
                    ["营收", "100", "91"],
                    ["毛利", "5", "4"],
                ]
            },
        )
        self.assertEqual(metrics["expected_anchor_rows"], 3)
        self.assertEqual(metrics["matched_anchor_labels"], 2)
        self.assertEqual(metrics["exact_anchor_rows"], 1)
        self.assertEqual(metrics["anchor_cell_match_count"], 5)
        self.assertEqual(metrics["anchor_cell_total"], 9)
        self.assertAlmostEqual(metrics["anchor_label_recall"], 2 / 3, places=6)
        self.assertAlmostEqual(metrics["anchor_exact_row_recall"], 1 / 3, places=6)
        self.assertAlmostEqual(metrics["anchor_cell_accuracy"], 5 / 9, places=6)

    def test_score_truth_document_returns_empty_metrics_without_anchors(self) -> None:
        metrics = score_truth_document(bundle={"tables": []}, truth_document={})
        self.assertEqual(metrics["expected_anchor_rows"], 0)
        self.assertEqual(metrics["matched_anchor_labels"], 0)
        self.assertEqual(metrics["exact_anchor_rows"], 0)
        self.assertEqual(metrics["anchor_cell_match_count"], 0)
        self.assertEqual(metrics["anchor_cell_total"], 0)
        self.assertEqual(metrics["anchor_label_recall"], 0.0)
        self.assertEqual(metrics["anchor_exact_row_recall"], 0.0)
        self.assertEqual(metrics["anchor_cell_accuracy"], 0.0)

    def test_classify_artifact_freshness_marks_newer_dependency_as_stale(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            artifact = root / "bundle.json"
            dependency = root / "document_vision_core.py"
            artifact.write_text("{}", encoding="utf-8")
            dependency.write_text("# updated", encoding="utf-8")
            os.utime(artifact, (100, 100))
            os.utime(dependency, (200, 200))

            freshness, stale_inputs = classify_artifact_freshness(
                artifact_paths=[artifact],
                dependency_paths=[dependency],
            )

            self.assertEqual(freshness, "stale")
            self.assertEqual(stale_inputs, ["document_vision_core.py"])


if __name__ == "__main__":
    unittest.main()
