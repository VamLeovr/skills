from __future__ import annotations

import multiprocessing
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock


REPO_ROOT = Path("/Users/vamlevord/Developer/document-vision")
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from document_vision.adapters.generic import GenericDocumentAdapter  # noqa: E402
from document_vision.core import (  # noqa: E402
    LineCandidate,
    attach_runtime_lock,
    candidate_rank,
    choose_page_engines,
    difficulty_from_signals,
    discover_documents,
    engine_runtime_lock,
    enrich_result_quality,
    kv_candidates_from_rows,
    native_pdf_page_result,
    needs_fallback,
    ppstructure_available,
    ppstructure_result_from_payload,
    rows_from_line_candidates,
    table_recognition_v2_result_from_payload,
    table_candidates_from_rows,
    text_stats,
)


def _lock_wait_worker(queue, lock_dir: str, hold_s: float) -> None:
    start = time.monotonic()
    with engine_runtime_lock("paddleocr", lock_dir=Path(lock_dir)) as lock_info:
        queue.put((time.monotonic() - start, lock_info["group"]))
        time.sleep(hold_s)


class DocumentVisionCoreTests(unittest.TestCase):
    @staticmethod
    def _make_textpage_rows(rows: list[list[tuple[str, float]]], *, y_start: float = 100.0, y_step: float = 18.0):
        chars: list[tuple[str, tuple[float, float, float, float]]] = []
        for row_index, row in enumerate(rows):
            y = y_start - row_index * y_step
            for token_index, (token, start_x) in enumerate(row):
                cursor = start_x
                for char in token:
                    width = 6.0 if char not in ",." else 2.0
                    chars.append((char, (cursor, y, cursor + width, y + 8.0)))
                    cursor += width + 1.0
                if token_index < len(row) - 1:
                    chars.append((" ", (cursor, y + 0.5, cursor, y + 0.5)))
            chars.append(("\r", (0.0, y, 0.0, y)))
            chars.append(("\n", (0.0, y, 0.0, y)))
        return chars

    @staticmethod
    def _make_fake_page(chars: list[tuple[str, tuple[float, float, float, float]]]):
        class FakeTextPage:
            def __init__(self, char_items):
                self.char_items = char_items

            def count_chars(self):
                return len(self.char_items)

            def get_text_range(self, start=0, count=-1):
                text = "".join(char for char, _ in self.char_items)
                if count == -1:
                    return text[start:]
                return text[start : start + count]

            def get_charbox(self, index):
                return self.char_items[index][1]

            def close(self):
                return None

        class FakePage:
            def __init__(self, textpage):
                self._textpage = textpage

            def get_textpage(self):
                return self._textpage

        return FakePage(FakeTextPage(chars))

    def test_discover_documents_filters_supported_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            (root / "a.pdf").write_text("x", encoding="utf-8")
            (root / "b.jpg").write_text("x", encoding="utf-8")
            (root / "c.txt").write_text("x", encoding="utf-8")
            nested = root / "nested"
            nested.mkdir()
            (nested / "d.png").write_text("x", encoding="utf-8")

            found = discover_documents(root)
            self.assertEqual([path.name for path in found], ["a.pdf", "b.jpg", "d.png"])

    def test_text_stats_marks_dense_text_as_usable(self) -> None:
        usable = text_stats("应结电费：1234.56\n计费期间：2025-01\n峰段电量：36720")
        sparse = text_stats("12")
        self.assertTrue(usable["usable"])
        self.assertFalse(sparse["usable"])

    def test_choose_page_engines_prefers_native_pdf_text_when_available(self) -> None:
        native = choose_page_engines(
            file_type="pdf",
            native_text_usable=True,
            difficulty="easy",
            prefer_engine="auto",
            force_ocr=False,
            available_engines={"native_pdf_text": True, "rapidocr": True, "macos_vision": True, "paddleocr": True},
        )
        forced = choose_page_engines(
            file_type="pdf",
            native_text_usable=True,
            difficulty="easy",
            prefer_engine="auto",
            force_ocr=True,
            available_engines={"native_pdf_text": True, "rapidocr": True, "macos_vision": True, "paddleocr": True},
        )
        self.assertEqual(native, ["native_pdf_text"])
        self.assertEqual(forced, ["rapidocr", "paddleocr", "macos_vision"])

    def test_choose_page_engines_routes_hard_pages_to_paddle_first_when_available(self) -> None:
        engines = choose_page_engines(
            file_type="image",
            native_text_usable=False,
            difficulty="hard",
            prefer_engine="auto",
            force_ocr=True,
            available_engines={
                "native_pdf_text": False,
                "rapidocr": True,
                "macos_vision": True,
                "paddleocr": True,
                "table_recognition_v2": True,
                "pp_structurev3": True,
            },
        )
        self.assertEqual(engines, ["paddleocr", "table_recognition_v2", "rapidocr", "macos_vision"])

    def test_choose_page_engines_routes_extreme_pages_to_ppstructure_first_when_available(self) -> None:
        engines = choose_page_engines(
            file_type="image",
            native_text_usable=False,
            difficulty="extreme",
            prefer_engine="auto",
            force_ocr=True,
            available_engines={
                "native_pdf_text": False,
                "rapidocr": True,
                "macos_vision": True,
                "paddleocr": True,
                "table_recognition_v2": True,
                "pp_structurev3": True,
            },
        )
        self.assertEqual(engines, ["table_recognition_v2", "pp_structurev3", "paddleocr", "macos_vision", "rapidocr"])

    def test_choose_page_engines_falls_back_when_paddle_unavailable(self) -> None:
        engines = choose_page_engines(
            file_type="image",
            native_text_usable=False,
            difficulty="extreme",
            prefer_engine="auto",
            force_ocr=True,
            available_engines={
                "native_pdf_text": False,
                "rapidocr": True,
                "macos_vision": True,
                "paddleocr": False,
                "table_recognition_v2": True,
                "pp_structurev3": True,
            },
        )
        self.assertEqual(engines, ["table_recognition_v2", "pp_structurev3", "macos_vision", "rapidocr"])

    def test_table_recognition_v2_result_from_payload_extracts_tables(self) -> None:
        payload = {
            "overall_ocr_res": {
                "rec_texts": ["项目", "本期", "上期", "营收", "100", "90"],
                "rec_scores": [0.99, 0.98, 0.97, 0.96, 0.95, 0.94],
                "rec_polys": [
                    [[0, 0], [40, 0], [40, 10], [0, 10]],
                    [[60, 0], [100, 0], [100, 10], [60, 10]],
                    [[120, 0], [160, 0], [160, 10], [120, 10]],
                    [[0, 20], [40, 20], [40, 30], [0, 30]],
                    [[60, 20], [100, 20], [100, 30], [60, 30]],
                    [[120, 20], [160, 20], [160, 30], [120, 30]],
                ],
            },
            "table_res_list": [
                {
                    "pred_html": "<table><tr><td>项目</td><td>本期</td><td>上期</td></tr><tr><td>营收</td><td>100</td><td>90</td></tr></table>",
                    "cell_box_list": [[0, 0, 40, 10], [60, 0, 100, 10], [120, 0, 160, 10]],
                    "table_ocr_pred": {"rec_texts": ["项目", "本期", "上期", "营收", "100", "90"]},
                }
            ],
        }

        result = table_recognition_v2_result_from_payload(payload, page_index=0)

        self.assertEqual(result["engine"], "table_recognition_v2")
        self.assertEqual(result["tables"][0]["source"], "table_recognition_v2")
        self.assertEqual(result["tables"][0]["rows"][1], ["营收", "100", "90"])
        self.assertGreater(result["avg_score"], 0.9)

    def test_ppstructure_availability_requires_extra_dependencies(self) -> None:
        available_specs = {
            "paddleocr",
            "paddle",
            "paddlex",
            "bs4",
            "imagesize",
            "jinja2",
            "lxml",
            "cv2",
            "openpyxl",
            "pyclipper",
            "pypdfium2",
            "bidi",
            "regex",
            "safetensors",
            "sklearn",
            "scipy",
            "shapely",
            "tokenizers",
        }

        def fake_find_spec(name: str):
            return object() if name in available_specs else None

        with mock.patch("document_vision.core.importlib.util.find_spec", side_effect=fake_find_spec):
            self.assertFalse(ppstructure_available())

    def test_ppstructure_result_from_payload_extracts_lines_and_tables(self) -> None:
        payload = {
            "overall_ocr_res": {
                "rec_texts": ["项目", "金额", "营收", "100"],
                "rec_scores": [0.99, 0.98, 0.97, 0.96],
                "rec_polys": [
                    [[0, 0], [40, 0], [40, 10], [0, 10]],
                    [[60, 0], [100, 0], [100, 10], [60, 10]],
                    [[0, 20], [40, 20], [40, 30], [0, 30]],
                    [[60, 20], [100, 20], [100, 30], [60, 30]],
                ],
            },
            "parsing_res_list": [
                {"block_label": "table", "block_content": "项目 金额 营收 100", "block_bbox": [0, 0, 100, 30]},
                {"block_label": "text", "block_content": "资产总计 1000", "block_bbox": [0, 40, 100, 60]},
            ],
            "table_res_list": [
                {
                    "pred_html": "<table><tr><td>项目</td><td>金额</td></tr><tr><td>营收</td><td>100</td></tr></table>",
                    "cell_box_list": [[0, 0, 40, 10], [60, 0, 100, 10], [0, 20, 40, 30], [60, 20, 100, 30]],
                    "table_ocr_pred": ["项目", "金额", "营收", "100"],
                }
            ],
        }

        result = ppstructure_result_from_payload(payload, page_index=0)

        self.assertEqual(result["engine"], "pp_structurev3")
        self.assertEqual(result["tables"][0]["source"], "pp_structurev3")
        self.assertEqual(result["tables"][0]["rows"][1], ["营收", "100"])
        self.assertEqual(result["line_candidates"][0]["source"], "pp_structurev3")
        self.assertGreater(result["avg_score"], 0.9)

    def test_difficulty_from_signals_marks_poor_page_as_hard(self) -> None:
        difficulty, risk_tags = difficulty_from_signals(
            has_text_layer=False,
            metrics={"width": 900, "height": 1000, "contrast_std": 20, "sharpness": 60},
            avg_score=0.61,
            text_length=8,
        )
        self.assertIn(difficulty, {"hard", "extreme"})
        self.assertIn("low_contrast", risk_tags)
        self.assertIn("low_ocr_confidence", risk_tags)

    def test_rows_from_line_candidates_groups_by_y_position(self) -> None:
        rows = rows_from_line_candidates(
            [
                LineCandidate(text="项目", source="rapidocr", x=10, y=10),
                LineCandidate(text="金额", source="rapidocr", x=120, y=11),
                LineCandidate(text="营收", source="rapidocr", x=12, y=42),
                LineCandidate(text="100", source="rapidocr", x=118, y=43),
            ]
        )
        self.assertEqual(len(rows), 2)
        self.assertEqual([cell.text for cell in rows[0]], ["项目", "金额"])
        self.assertEqual([cell.text for cell in rows[1]], ["营收", "100"])

    def test_rows_from_line_candidates_merges_numeric_fragments(self) -> None:
        rows = rows_from_line_candidates(
            [
                LineCandidate(text="一、营业总收入", source="native_pdf_text", x=10, y=100, bbox=[[10, 96], [70, 96], [70, 104], [10, 104]]),
                LineCandidate(text="1", source="native_pdf_text", x=90, y=100, bbox=[[90, 96], [94, 96], [94, 104], [90, 104]]),
                LineCandidate(text="9,127", source="native_pdf_text", x=130, y=100, bbox=[[130, 96], [155, 96], [155, 104], [130, 104]]),
                LineCandidate(text=",", source="native_pdf_text", x=157, y=100, bbox=[[157, 96], [158, 96], [158, 104], [157, 104]]),
                LineCandidate(text="100", source="native_pdf_text", x=161, y=100, bbox=[[161, 96], [176, 96], [176, 104], [161, 104]]),
                LineCandidate(text=",", source="native_pdf_text", x=178, y=100, bbox=[[178, 96], [179, 96], [179, 104], [178, 104]]),
                LineCandidate(text="871.62", source="native_pdf_text", x=182, y=100, bbox=[[182, 96], [212, 96], [212, 104], [182, 104]]),
            ]
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual([cell.text for cell in rows[0]], ["一、营业总收入", "1", "9,127,100,871.62"])

    def test_rows_from_line_candidates_merges_label_fragments(self) -> None:
        rows = rows_from_line_candidates(
            [
                LineCandidate(text="五、净利润（净亏损以", source="native_pdf_text", x=10, y=100, bbox=[[10, 96], [110, 96], [110, 104], [10, 104]]),
                LineCandidate(text="“－”号填列）", source="native_pdf_text", x=116, y=100, bbox=[[116, 96], [176, 96], [176, 104], [116, 104]]),
                LineCandidate(text="28", source="native_pdf_text", x=225, y=100, bbox=[[225, 96], [235, 96], [235, 104], [225, 104]]),
                LineCandidate(text="1,193,976,312.80", source="native_pdf_text", x=260, y=100, bbox=[[260, 96], [340, 96], [340, 104], [260, 104]]),
            ]
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual(
            [cell.text for cell in rows[0]],
            ["五、净利润（净亏损以“－”号填列）", "28", "1,193,976,312.80"],
        )

    def test_native_pdf_page_result_uses_coordinate_aware_tokens(self) -> None:
        fake_page = self._make_fake_page(
            self._make_textpage_rows(
                [
                    [("项目", 10.0), ("行", 80.0), ("年初数", 120.0), ("累计发生数", 200.0)],
                    [("货币资金", 10.0), ("2", 80.0), ("10,450,241,792.65", 120.0), ("8,922,356,648.37", 200.0)],
                ]
            )
        )

        result = native_pdf_page_result(fake_page, page_index=0)
        texts = [item["text"] for item in result["line_candidates"]]

        self.assertIn("项目", texts)
        self.assertIn("货币资金", texts)
        self.assertTrue(any(item.get("x") is not None for item in result["line_candidates"]))
        self.assertGreater(len(result["line_candidates"]), 4)

    def test_native_pdf_tokens_can_form_table_candidates_without_double_spaces(self) -> None:
        fake_page = self._make_fake_page(
            self._make_textpage_rows(
                [
                    [("项目", 10.0), ("行", 80.0), ("年初数", 120.0), ("累计发生数", 200.0)],
                    [("货币资金", 10.0), ("2", 80.0), ("10,450,241,792.65", 120.0), ("8,922,356,648.37", 200.0)],
                ]
            )
        )

        result = native_pdf_page_result(fake_page, page_index=0)
        rows = rows_from_line_candidates(
            [
                LineCandidate(
                    text=item["text"],
                    source=item["source"],
                    score=item.get("score"),
                    x=item.get("x"),
                    y=item.get("y"),
                    bbox=item.get("bbox"),
                )
                for item in result["line_candidates"]
            ]
        )
        tables = table_candidates_from_rows(rows, page_index=0)

        self.assertEqual(len(tables), 1)
        self.assertEqual(tables[0]["rows"][0], ["项目", "行", "年初数", "累计发生数"])
        self.assertEqual(tables[0]["rows"][1][0], "货币资金")

    def test_table_candidates_require_multiple_multi_cell_rows(self) -> None:
        rows = [
            [LineCandidate(text="项目", source="rapidocr"), LineCandidate(text="金额", source="rapidocr")],
            [LineCandidate(text="营收", source="rapidocr"), LineCandidate(text="100", source="rapidocr")],
        ]
        tables = table_candidates_from_rows(rows, page_index=0)
        self.assertEqual(len(tables), 1)
        self.assertEqual(tables[0]["rows"][1], ["营收", "100"])

    def test_table_candidates_emit_split_variants_for_two_up_layouts(self) -> None:
        rows = [
            [
                LineCandidate(text="项目", source="native_pdf_text"),
                LineCandidate(text="行", source="native_pdf_text"),
                LineCandidate(text="年初数", source="native_pdf_text"),
                LineCandidate(text="累计发生数", source="native_pdf_text"),
                LineCandidate(text="项目", source="native_pdf_text"),
                LineCandidate(text="行", source="native_pdf_text"),
                LineCandidate(text="年初数", source="native_pdf_text"),
                LineCandidate(text="累计发生数", source="native_pdf_text"),
            ],
            [
                LineCandidate(text="货币资金", source="native_pdf_text"),
                LineCandidate(text="2", source="native_pdf_text"),
                LineCandidate(text="10,450,241,792.65", source="native_pdf_text"),
                LineCandidate(text="8,922,356,648.37", source="native_pdf_text"),
                LineCandidate(text="短期借款", source="native_pdf_text"),
                LineCandidate(text="51", source="native_pdf_text"),
                LineCandidate(text="50,000,000.00", source="native_pdf_text"),
                LineCandidate(text="159,226,000.00", source="native_pdf_text"),
            ],
        ]

        tables = table_candidates_from_rows(rows, page_index=0)

        self.assertEqual(len(tables), 3)
        self.assertEqual(tables[0]["variant"], "original")
        self.assertEqual(tables[1]["variant"], "two_up_left")
        self.assertEqual(tables[2]["variant"], "two_up_right")
        self.assertEqual(tables[1]["rows"][0], ["项目", "行", "年初数", "累计发生数"])
        self.assertEqual(tables[2]["rows"][1], ["短期借款", "51", "50,000,000.00", "159,226,000.00"])

    def test_kv_candidates_detect_separator_and_two_cell_rows(self) -> None:
        rows = [
            [LineCandidate(text="应结电费：1234.56", source="native_pdf_text")],
            [LineCandidate(text="计费期间", source="rapidocr"), LineCandidate(text="2025-01", source="rapidocr")],
            [
                LineCandidate(text="峰段电量", source="rapidocr"),
                LineCandidate(text="36720", source="rapidocr"),
                LineCandidate(text="峰段电价", source="rapidocr"),
                LineCandidate(text="1.056", source="rapidocr"),
            ],
        ]
        candidates = kv_candidates_from_rows(rows, page_index=0)
        pairs = {(item["key"], item["value"]) for item in candidates}
        self.assertIn(("应结电费", "1234.56"), pairs)
        self.assertIn(("计费期间", "2025-01"), pairs)
        self.assertIn(("峰段电量", "36720"), pairs)

    def test_high_confidence_ocr_does_not_fallback_just_for_low_quality_tags(self) -> None:
        strong = {
            "engine": "rapidocr",
            "avg_score": 0.99,
            "text_length": 32,
            "risk_tags": ["low_contrast", "low_sharpness"],
            "warnings": [],
            "difficulty": "hard",
        }
        weak = {
            "engine": "macos_vision",
            "avg_score": 0.5,
            "text_length": 32,
            "risk_tags": ["low_ocr_confidence"],
            "warnings": ["low_ocr_confidence"],
            "difficulty": "hard",
        }
        self.assertFalse(needs_fallback(strong))
        adapter = GenericDocumentAdapter()
        self.assertGreater(
            candidate_rank(strong, document_adapter=adapter),
            candidate_rank(weak, document_adapter=adapter),
        )

    def test_engine_runtime_lock_serializes_paddle_family(self) -> None:
        ctx = multiprocessing.get_context("spawn")
        with tempfile.TemporaryDirectory() as tmpdir:
            first_queue = ctx.Queue()
            second_queue = ctx.Queue()
            first = ctx.Process(target=_lock_wait_worker, args=(first_queue, tmpdir, 0.25))
            second = ctx.Process(target=_lock_wait_worker, args=(second_queue, tmpdir, 0.05))

            first.start()
            time.sleep(0.05)
            second.start()

            first_wait, first_group = first_queue.get(timeout=5)
            second_wait, second_group = second_queue.get(timeout=5)

            first.join(timeout=5)
            second.join(timeout=5)

            self.assertEqual(first_group, "paddle_family")
            self.assertEqual(second_group, "paddle_family")
            self.assertLess(first_wait, 0.1)
            self.assertGreaterEqual(second_wait, 0.15)

    def test_engine_lock_wait_does_not_trigger_manual_review(self) -> None:
        candidate = attach_runtime_lock(
            {
                "engine": "paddleocr",
                "text_length": 120,
                "avg_score": 0.99,
                "warnings": [],
            },
            {"group": "paddle_family", "wait_s": 12.0, "lock_path": "/tmp/paddle.lock"},
        )

        enriched = enrich_result_quality(
            candidate,
            metrics={"width": 1800, "height": 2400, "contrast_std": 55, "sharpness": 220},
            native_text_usable=False,
        )

        self.assertNotIn("engine_lock_wait", enriched["warnings"])
        self.assertIn("engine_lock_wait", enriched["runtime_notes"])
        self.assertFalse(enriched["manual_review_recommended"])


if __name__ == "__main__":
    unittest.main()
