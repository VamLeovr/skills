from __future__ import annotations

import hashlib
import html as html_lib
import importlib.util
import json
import math
import os
import re
import shutil
import subprocess
import time
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from statistics import mean
from typing import Any
from contextlib import contextmanager

import numpy as np
from PIL import Image


SUPPORTED_SUFFIXES = {".pdf", ".png", ".jpg", ".jpeg", ".tif", ".tiff"}
SCRIPT_DIR = Path(__file__).resolve().parent
VISION_SOURCE = SCRIPT_DIR / "vision_ocr.swift"
VISION_BINARY = SCRIPT_DIR / ".vision_ocr_bin"
ENGINE_LOCK_DIR = Path(os.environ.get("DOCUMENT_VISION_LOCK_DIR", str(Path.home() / ".codex" / "locks" / "document-vision")))
DEFAULT_ROUTE_MATRIX: dict[str, dict[str, list[str]]] = {
    "pdf": {
        "easy": ["rapidocr", "paddleocr", "macos_vision"],
        "medium": ["rapidocr", "paddleocr", "macos_vision"],
        "hard": ["paddleocr", "table_recognition_v2", "rapidocr", "macos_vision"],
        "extreme": ["table_recognition_v2", "pp_structurev3", "paddleocr", "macos_vision", "rapidocr"],
    },
    "image": {
        "easy": ["rapidocr", "paddleocr", "macos_vision"],
        "medium": ["rapidocr", "paddleocr", "macos_vision"],
        "hard": ["paddleocr", "table_recognition_v2", "rapidocr", "macos_vision"],
        "extreme": ["table_recognition_v2", "pp_structurev3", "paddleocr", "macos_vision", "rapidocr"],
    },
}
PPSTRUCTURE_REQUIRED_MODULES = (
    "paddleocr",
    "paddle",
    "paddlex",
    "bs4",
    "einops",
    "ftfy",
    "imagesize",
    "jinja2",
    "lxml",
    "cv2",
    "openpyxl",
    "premailer",
    "pyclipper",
    "pypdfium2",
    "bidi",
    "regex",
    "safetensors",
    "sklearn",
    "scipy",
    "sentencepiece",
    "shapely",
    "tiktoken",
    "tokenizers",
)
TABLE_RECOGNITION_V2_REQUIRED_MODULES = PPSTRUCTURE_REQUIRED_MODULES
SERIAL_ENGINE_GROUPS = {
    "paddleocr": "paddle_family",
    "table_recognition_v2": "paddle_family",
    "pp_structurev3": "paddle_family",
}


@dataclass(frozen=True)
class LineCandidate:
    text: str
    source: str
    score: float | None = None
    x: float | None = None
    y: float | None = None
    bbox: list[list[float]] | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {"text": self.text, "source": self.source}
        if self.score is not None:
            payload["score"] = round(float(self.score), 6)
        if self.x is not None:
            payload["x"] = round(float(self.x), 3)
        if self.y is not None:
            payload["y"] = round(float(self.y), 3)
        if self.bbox is not None:
            payload["bbox"] = [[round(float(x), 3), round(float(y), 3)] for x, y in self.bbox]
        return payload


class TableHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self._current_row: list[str] | None = None
        self._current_cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        lower_tag = tag.lower()
        if lower_tag == "tr":
            self._current_row = []
        elif lower_tag in {"td", "th"}:
            self._current_cell = []

    def handle_data(self, data: str) -> None:
        if self._current_cell is not None:
            self._current_cell.append(data)

    def handle_endtag(self, tag: str) -> None:
        lower_tag = tag.lower()
        if lower_tag in {"td", "th"} and self._current_row is not None and self._current_cell is not None:
            cell_text = normalize_text(html_lib.unescape("".join(self._current_cell)))
            if cell_text:
                self._current_row.append(cell_text)
            self._current_cell = None
        elif lower_tag == "tr" and self._current_row is not None:
            if self._current_row:
                self.rows.append(self._current_row)
            self._current_row = None


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def compact_text(text: str) -> str:
    return re.sub(r"\s+", "", text)


def looks_label(text: str) -> bool:
    cleaned = normalize_text(text)
    if not cleaned or len(cleaned) > 40:
        return False
    if re.fullmatch(r"[\d\W_]+", cleaned):
        return False
    return bool(re.search(r"[\u4e00-\u9fffA-Za-z]", cleaned))


def looks_value(text: str) -> bool:
    cleaned = normalize_text(text)
    if not cleaned:
        return False
    if re.search(r"[-+]?\d", cleaned):
        return True
    if len(cleaned) <= 24 and re.search(r"[A-Za-z]", cleaned):
        return True
    return False


def bundle_name_for(path: Path) -> str:
    digest = hashlib.sha1(str(path).encode("utf-8")).hexdigest()[:8]
    return f"{path.stem}-{digest}.json"


def discover_documents(input_path: Path) -> list[Path]:
    if input_path.is_file():
        if input_path.suffix.lower() in SUPPORTED_SUFFIXES:
            return [input_path]
        return []

    if not input_path.exists():
        raise FileNotFoundError(f"Input path does not exist: {input_path}")

    paths = [
        path
        for path in input_path.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_SUFFIXES
    ]
    return sorted(paths)


def detect_file_type(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return "pdf"
    return "image"


def text_stats(text: str) -> dict[str, int | bool]:
    stripped = text.strip()
    lines = [line for line in stripped.splitlines() if line.strip()]
    char_count = len(compact_text(stripped))
    return {
        "char_count": char_count,
        "line_count": len(lines),
        "usable": bool(char_count >= 40 or (char_count >= 16 and len(lines) >= 3)),
    }


def image_metrics(image: Image.Image) -> dict[str, float]:
    gray = np.asarray(image.convert("L"), dtype=np.float32)
    if gray.size == 0:
        return {
            "width": float(image.width),
            "height": float(image.height),
            "brightness_mean": 0.0,
            "contrast_std": 0.0,
            "sharpness": 0.0,
        }

    diff_x = np.diff(gray, axis=1) if gray.shape[1] > 1 else np.zeros_like(gray)
    diff_y = np.diff(gray, axis=0) if gray.shape[0] > 1 else np.zeros_like(gray)
    sharpness = float(np.var(diff_x) + np.var(diff_y))
    return {
        "width": float(image.width),
        "height": float(image.height),
        "brightness_mean": float(np.mean(gray)),
        "contrast_std": float(np.std(gray)),
        "sharpness": sharpness,
    }


def difficulty_from_signals(*, has_text_layer: bool, metrics: dict[str, float], avg_score: float | None, text_length: int) -> tuple[str, list[str]]:
    risk_tags: list[str] = []
    score = 0

    if not has_text_layer:
        risk_tags.append("no_text_layer")
        score += 1
    if metrics.get("width", 0) < 1200 or metrics.get("height", 0) < 1200:
        risk_tags.append("low_resolution")
        score += 1
    if metrics.get("contrast_std", 0) < 35:
        risk_tags.append("low_contrast")
        score += 1
    if metrics.get("sharpness", 0) < 120:
        risk_tags.append("low_sharpness")
        score += 1
    if text_length < 20:
        risk_tags.append("sparse_text")
        score += 1
    if avg_score is not None and avg_score < 0.72:
        risk_tags.append("low_ocr_confidence")
        score += 1

    if score <= 1:
        return "easy", risk_tags
    if score <= 3:
        return "medium", risk_tags
    if score <= 5:
        return "hard", risk_tags
    return "extreme", risk_tags


def choose_page_engines(
    *,
    file_type: str,
    native_text_usable: bool,
    difficulty: str,
    prefer_engine: str,
    force_ocr: bool,
    available_engines: dict[str, bool],
) -> list[str]:
    if prefer_engine != "auto":
        if available_engines.get(prefer_engine):
            return [prefer_engine]
        fallback = [
            engine
            for engine in DEFAULT_ROUTE_MATRIX.get(file_type, {}).get(difficulty, [])
            if available_engines.get(engine)
        ]
        return fallback

    if file_type == "pdf" and native_text_usable and not force_ocr:
        return ["native_pdf_text"]

    return [
        engine
        for engine in DEFAULT_ROUTE_MATRIX.get(file_type, {}).get(difficulty, DEFAULT_ROUTE_MATRIX[file_type]["medium"])
        if available_engines.get(engine)
    ]


def vision_helper_possible() -> bool:
    return VISION_SOURCE.exists() and shutil.which("swiftc") is not None


def rapidocr_available() -> bool:
    return importlib.util.find_spec("rapidocr_onnxruntime") is not None


def paddleocr_available() -> bool:
    return importlib.util.find_spec("paddleocr") is not None and importlib.util.find_spec("paddle") is not None


def ppstructure_available() -> bool:
    missing = [name for name in PPSTRUCTURE_REQUIRED_MODULES if importlib.util.find_spec(name) is None]
    if missing:
        return False
    os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
    try:
        from paddleocr import PPStructureV3  # noqa: F401
    except Exception:
        return False
    return True


def table_recognition_v2_available() -> bool:
    missing = [name for name in TABLE_RECOGNITION_V2_REQUIRED_MODULES if importlib.util.find_spec(name) is None]
    if missing:
        return False
    os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
    try:
        from paddleocr._pipelines.table_recognition_v2 import TableRecognitionPipelineV2  # noqa: F401
    except Exception:
        return False
    return True


def get_available_engines() -> dict[str, bool]:
    return {
        "native_pdf_text": True,
        "rapidocr": rapidocr_available(),
        "macos_vision": vision_helper_possible(),
        "paddleocr": paddleocr_available(),
        "table_recognition_v2": table_recognition_v2_available(),
        "pp_structurev3": ppstructure_available(),
    }


def needs_fallback(result: dict[str, Any]) -> bool:
    if result["engine"] == "native_pdf_text":
        return False
    avg_score = result.get("avg_score")
    text_length = result.get("text_length", 0)
    risk_tags = set(result.get("risk_tags", []))
    if avg_score is not None and avg_score < 0.72:
        return True
    if text_length < 20:
        return True
    if avg_score is not None and avg_score < 0.85 and {"low_contrast", "low_sharpness"} & risk_tags:
        return True
    return False


def candidate_rank(result: dict[str, Any]) -> float:
    difficulty_penalty = {"easy": 0.0, "medium": 0.03, "hard": 0.07, "extreme": 0.12}
    if result["engine"] == "native_pdf_text":
        base = 0.95
    else:
        base = float(result.get("avg_score") or 0.0)
    base += min(float(result.get("text_length", 0)), 120.0) / 1000.0
    base -= 0.04 * len(result.get("warnings", []))
    base -= difficulty_penalty.get(result.get("difficulty", "easy"), 0.0)
    return base


def text_to_line_candidates(text: str, *, source: str) -> list[LineCandidate]:
    lines: list[LineCandidate] = []
    for raw in text.splitlines():
        cleaned = normalize_text(raw)
        if cleaned:
            lines.append(LineCandidate(text=cleaned, source=source))
    return lines


def line_candidate_from_textpage_chars(
    textpage,
    *,
    source: str,
    line_y_tolerance: float = 3.0,
    min_gap: float = 8.0,
    gap_multiplier: float = 1.6,
) -> list[LineCandidate]:
    total_chars = getattr(textpage, "count_chars", lambda: 0)()
    if total_chars <= 0 or not hasattr(textpage, "get_charbox"):
        return []

    line_groups: list[list[tuple[str, tuple[float, float, float, float]]]] = []
    current_line: list[tuple[str, tuple[float, float, float, float]]] = []
    current_line_y: float | None = None

    for index in range(total_chars):
        char = textpage.get_text_range(index, 1)
        box = textpage.get_charbox(index)
        if char == "\r":
            continue
        if char == "\n":
            if current_line:
                line_groups.append(current_line)
                current_line = []
                current_line_y = None
            continue

        char_y = (float(box[1]) + float(box[3])) / 2.0
        if current_line and current_line_y is not None and abs(char_y - current_line_y) > line_y_tolerance:
            line_groups.append(current_line)
            current_line = []
            current_line_y = None

        current_line.append((char, box))
        current_line_y = char_y if current_line_y is None else (current_line_y + char_y) / 2.0

    if current_line:
        line_groups.append(current_line)

    line_candidates: list[LineCandidate] = []
    for line_chars in line_groups:
        token_chars: list[str] = []
        token_boxes: list[tuple[float, float, float, float]] = []
        previous_right: float | None = None
        observed_widths = [max(0.0, float(box[2]) - float(box[0])) for char, box in line_chars if not char.isspace()]
        average_width = mean(observed_widths) if observed_widths else 0.0
        gap_threshold = max(min_gap, average_width * gap_multiplier)

        def flush_token() -> None:
            nonlocal token_chars, token_boxes
            if not token_chars:
                return
            token_text = normalize_text("".join(token_chars))
            if not token_text:
                token_chars = []
                token_boxes = []
                return
            left = min(float(item[0]) for item in token_boxes)
            bottom = min(float(item[1]) for item in token_boxes)
            right = max(float(item[2]) for item in token_boxes)
            top = max(float(item[3]) for item in token_boxes)
            line_candidates.append(
                LineCandidate(
                    text=token_text,
                    source=source,
                    x=left,
                    y=(bottom + top) / 2.0,
                    bbox=[[left, bottom], [right, bottom], [right, top], [left, top]],
                )
            )
            token_chars = []
            token_boxes = []

        for char, box in line_chars:
            left = float(box[0])
            right = float(box[2])
            if char.isspace():
                flush_token()
                previous_right = right
                continue
            if previous_right is not None and token_chars and left - previous_right > gap_threshold:
                flush_token()
            token_chars.append(char)
            token_boxes.append(tuple(float(value) for value in box))
            previous_right = right

        flush_token()

    return line_candidates


def sort_line_candidates(lines: list[LineCandidate]) -> list[LineCandidate]:
    native_pdf_coordinates = bool(lines) and all(
        line.y is None or line.source == "native_pdf_text"
        for line in lines
    )
    return sorted(
        lines,
        key=lambda line: (
            math.inf if line.y is None else (-line.y if native_pdf_coordinates else line.y),
            math.inf if line.x is None else line.x,
            line.text,
        ),
    )


def looks_numeric_fragment(text: str) -> bool:
    cleaned = normalize_text(text)
    return bool(cleaned) and bool(re.fullmatch(r"[\d,.\-()]+", cleaned))


def looks_text_fragment(text: str) -> bool:
    cleaned = normalize_text(text)
    return bool(cleaned) and not re.search(r"\d", cleaned)


def mergeable_gap(previous: LineCandidate, candidate: LineCandidate) -> float | None:
    previous_right = previous.bbox[1][0] if previous.bbox and len(previous.bbox) == 4 else previous.x
    candidate_left = candidate.bbox[0][0] if candidate.bbox and len(candidate.bbox) == 4 else candidate.x
    if previous_right is None or candidate_left is None:
        return None
    return candidate_left - previous_right


def merged_line_candidate(previous: LineCandidate, candidate: LineCandidate, *, merged_text: str) -> LineCandidate:
    merged_left = min(
        value
        for value in [
            previous.bbox[0][0] if previous.bbox and len(previous.bbox) == 4 else previous.x,
            candidate.bbox[0][0] if candidate.bbox and len(candidate.bbox) == 4 else candidate.x,
        ]
        if value is not None
    )
    merged_bottom = min(
        value
        for value in [
            previous.bbox[0][1] if previous.bbox and len(previous.bbox) == 4 else previous.y,
            candidate.bbox[0][1] if candidate.bbox and len(candidate.bbox) == 4 else candidate.y,
        ]
        if value is not None
    )
    merged_right = max(
        value
        for value in [
            previous.bbox[1][0] if previous.bbox and len(previous.bbox) == 4 else previous.x,
            candidate.bbox[1][0] if candidate.bbox and len(candidate.bbox) == 4 else candidate.x,
        ]
        if value is not None
    )
    merged_top = max(
        value
        for value in [
            previous.bbox[2][1] if previous.bbox and len(previous.bbox) == 4 else previous.y,
            candidate.bbox[2][1] if candidate.bbox and len(candidate.bbox) == 4 else candidate.y,
        ]
        if value is not None
    )
    return LineCandidate(
        text=merged_text,
        source=previous.source,
        score=previous.score if previous.score is not None else candidate.score,
        x=merged_left,
        y=(merged_bottom + merged_top) / 2.0,
        bbox=[[merged_left, merged_bottom], [merged_right, merged_bottom], [merged_right, merged_top], [merged_left, merged_top]],
    )


def merge_adjacent_fragments_in_row(row: list[LineCandidate], *, gap_threshold: float = 12.0) -> list[LineCandidate]:
    if len(row) < 2:
        return row

    merged: list[LineCandidate] = []
    for candidate in row:
        if not merged:
            merged.append(candidate)
            continue

        previous = merged[-1]
        gap = mergeable_gap(previous, candidate)
        if gap is None or gap > gap_threshold:
            merged.append(candidate)
            continue

        if looks_numeric_fragment(previous.text) and looks_numeric_fragment(candidate.text):
            merged[-1] = merged_line_candidate(previous, candidate, merged_text=f"{previous.text}{candidate.text}")
            continue

        if (
            looks_text_fragment(previous.text)
            and looks_text_fragment(candidate.text)
            and len(normalize_text(previous.text + candidate.text)) <= 48
        ):
            merged[-1] = merged_line_candidate(previous, candidate, merged_text=f"{previous.text}{candidate.text}")
            continue

        merged.append(candidate)

    return merged


def rows_from_line_candidates(lines: list[LineCandidate], y_tolerance: float = 18.0) -> list[list[LineCandidate]]:
    if not lines:
        return []

    if all(line.y is None for line in lines):
        rows: list[list[LineCandidate]] = []
        for line in lines:
            cell_texts = [piece for piece in re.split(r"\s{2,}|\t+|\|", line.text) if piece.strip()]
            if len(cell_texts) <= 1:
                rows.append([line])
            else:
                rows.append([LineCandidate(text=normalize_text(piece), source=line.source) for piece in cell_texts])
        return rows

    sorted_lines = sort_line_candidates(lines)
    heights = [
        abs(float(line.bbox[2][1]) - float(line.bbox[0][1]))
        for line in sorted_lines
        if line.bbox and len(line.bbox) == 4
    ]
    effective_tolerance = min(y_tolerance, max(6.0, mean(heights) * 1.2)) if heights else y_tolerance
    rows = []
    current_row: list[LineCandidate] = []
    current_anchor = sorted_lines[0].y or 0.0
    for line in sorted_lines:
        line_y = line.y if line.y is not None else current_anchor
        if current_row and abs(line_y - current_anchor) >= effective_tolerance:
            rows.append(merge_adjacent_fragments_in_row(sorted(current_row, key=lambda item: math.inf if item.x is None else item.x)))
            current_row = [line]
            current_anchor = line_y
            continue
        current_row.append(line)
        current_anchor = (current_anchor + line_y) / 2.0
    if current_row:
        rows.append(merge_adjacent_fragments_in_row(sorted(current_row, key=lambda item: math.inf if item.x is None else item.x)))
    return rows


def table_candidates_from_rows(rows: list[list[LineCandidate]], *, page_index: int) -> list[dict[str, Any]]:
    candidate_rows: list[list[LineCandidate]] = [row for row in rows if len(row) >= 2]
    if len(candidate_rows) < 2:
        return []

    materialized_rows = [[cell.text for cell in row] for row in candidate_rows]
    width_hint = mean(len(row) for row in materialized_rows)
    confidence = min(0.95, 0.4 + 0.08 * len(materialized_rows) + 0.04 * width_hint)
    tables = [
        {
            "page_index": page_index,
            "row_count": len(materialized_rows),
            "column_hint": round(width_hint, 2),
            "confidence": round(confidence, 3),
            "rows": materialized_rows,
            "variant": "original",
        }
    ]
    tables.extend(two_up_table_variants(materialized_rows, page_index=page_index, base_confidence=confidence))
    return tables


def split_two_up_row(row: list[str], *, header_width: int) -> tuple[list[str], list[str]]:
    if len(row) >= header_width * 2:
        return row[:header_width], row[header_width : header_width * 2]
    if len(row) >= 2 and len(row) % 2 == 0:
        midpoint = len(row) // 2
        return row[:midpoint], row[midpoint:]
    return row, []


def two_up_table_variants(materialized_rows: list[list[str]], *, page_index: int, base_confidence: float) -> list[dict[str, Any]]:
    if len(materialized_rows) < 2:
        return []
    header = materialized_rows[0]
    if len(header) < 6 or len(header) % 2 != 0:
        return []

    header_width = len(header) // 2
    if header[:header_width] != header[header_width:]:
        return []

    left_rows: list[list[str]] = []
    right_rows: list[list[str]] = []
    for row in materialized_rows:
        left_row, right_row = split_two_up_row(row, header_width=header_width)
        if left_row:
            left_rows.append(left_row)
        if right_row:
            right_rows.append(right_row)

    if len(left_rows) < 2 or len(right_rows) < 2:
        return []

    def make_variant(rows_subset: list[list[str]], variant: str) -> dict[str, Any]:
        column_hint = mean(len(row) for row in rows_subset)
        return {
            "page_index": page_index,
            "row_count": len(rows_subset),
            "column_hint": round(column_hint, 2),
            "confidence": round(min(0.95, base_confidence), 3),
            "rows": rows_subset,
            "variant": variant,
            "layout_hint": "two_up",
        }

    return [
        make_variant(left_rows, "two_up_left"),
        make_variant(right_rows, "two_up_right"),
    ]


def kv_candidates_from_rows(rows: list[list[LineCandidate]], *, page_index: int) -> list[dict[str, Any]]:
    candidates: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    for row in rows:
        if not row:
            continue

        first_text = row[0].text
        match = re.match(r"^\s*([^:：]{1,40})[:：]\s*(.+)$", first_text)
        if match:
            key = normalize_text(match.group(1))
            value = normalize_text(match.group(2))
            if key and value:
                pair = (key, value)
                if pair not in seen:
                    seen.add(pair)
                    candidates.append(
                        {
                            "page_index": page_index,
                            "key": key,
                            "value": value,
                            "confidence": 0.9,
                            "source": "same_line_separator",
                        }
                    )
            continue

        if len(row) == 2:
            key_text = normalize_text(row[0].text)
            value_text = normalize_text(row[1].text)
            if looks_label(key_text) and looks_value(value_text):
                pair = (key_text, value_text)
                if pair not in seen:
                    seen.add(pair)
                    candidates.append(
                        {
                            "page_index": page_index,
                            "key": key_text,
                            "value": value_text,
                            "confidence": 0.78,
                            "source": "two_cell_row",
                        }
                    )
            continue

        if len(row) >= 4:
            for index in range(0, len(row) - 1, 2):
                key_text = normalize_text(row[index].text)
                value_text = normalize_text(row[index + 1].text)
                if looks_label(key_text) and looks_value(value_text):
                    pair = (key_text, value_text)
                    if pair not in seen:
                        seen.add(pair)
                        candidates.append(
                            {
                                "page_index": page_index,
                                "key": key_text,
                                "value": value_text,
                                "confidence": 0.7,
                                "source": "alternating_cells",
                            }
                        )
    return candidates


def compile_vision_helper() -> Path | None:
    if not VISION_SOURCE.exists():
        return None
    try:
        if VISION_BINARY.exists() and VISION_BINARY.stat().st_mtime >= VISION_SOURCE.stat().st_mtime:
            return VISION_BINARY
        subprocess.run(["swiftc", str(VISION_SOURCE), "-o", str(VISION_BINARY)], check=True, capture_output=True, text=True)
        return VISION_BINARY
    except Exception:
        return None


def run_vision_helper(path: Path) -> dict[str, Any] | None:
    binary = compile_vision_helper()
    if binary is None:
        return None
    try:
        result = subprocess.run([str(binary), str(path)], check=True, capture_output=True, text=True)
        payload = json.loads(result.stdout)
        documents = payload.get("documents") or []
        return documents[0] if documents else None
    except Exception:
        return None


def build_rapidocr_engine():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def build_paddle_engine():
    os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
    from paddleocr import PaddleOCR

    return PaddleOCR(
        lang="ch",
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
    )


def build_ppstructure_engine():
    os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
    from paddleocr import PPStructureV3

    return PPStructureV3(
        lang="ch",
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_region_detection=False,
        use_formula_recognition=False,
        use_chart_recognition=False,
        use_seal_recognition=False,
        use_table_recognition=True,
        format_block_content=False,
    )


def build_table_recognition_v2_engine():
    os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
    from paddleocr._pipelines.table_recognition_v2 import TableRecognitionPipelineV2

    return TableRecognitionPipelineV2(
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_layout_detection=False,
        use_ocr_model=True,
    )


def ocr_lines_from_payload(payload: dict[str, Any], *, source: str) -> tuple[list[LineCandidate], float | None]:
    texts = payload.get("rec_texts", []) or []
    scores = payload.get("rec_scores", []) or []
    polys = payload.get("rec_polys", []) or payload.get("dt_polys", []) or []

    lines: list[LineCandidate] = []
    numeric_scores: list[float] = []
    for index, text in enumerate(texts):
        cleaned = normalize_text(str(text))
        if not cleaned:
            continue
        raw_score = scores[index] if index < len(scores) else None
        score_value = float(raw_score) if raw_score is not None else None
        if score_value is not None:
            numeric_scores.append(score_value)
        raw_poly = polys[index] if index < len(polys) else None
        points = None
        xs: list[float] = []
        ys: list[float] = []
        if raw_poly is not None:
            try:
                points = [[float(pt[0]), float(pt[1])] for pt in raw_poly]
                xs = [pt[0] for pt in points]
                ys = [pt[1] for pt in points]
            except Exception:
                points = None
                xs = []
                ys = []
        lines.append(
            LineCandidate(
                text=cleaned,
                source=source,
                score=score_value,
                x=sum(xs) / len(xs) if xs else None,
                y=sum(ys) / len(ys) if ys else None,
                bbox=points,
            )
        )
    return sort_line_candidates(lines), round(mean(numeric_scores), 6) if numeric_scores else None


def rows_from_html_table(html: str) -> list[list[str]]:
    if not html:
        return []
    parser = TableHTMLParser()
    parser.feed(html)
    parser.close()
    return [row for row in parser.rows if row]


def normalize_structure_blocks(payload: dict[str, Any]) -> list[dict[str, Any]]:
    blocks: list[dict[str, Any]] = []
    for raw_block in payload.get("parsing_res_list", []) or []:
        block = raw_block.get("res", raw_block) if isinstance(raw_block, dict) else {}
        label = normalize_text(str(block.get("block_label", "")))
        content = block.get("block_content", "")
        if isinstance(content, list):
            content_text = "\n".join(normalize_text(str(item)) for item in content if normalize_text(str(item)))
        else:
            content_text = normalize_text(str(content))
        bbox = block.get("block_bbox")
        blocks.append(
            {
                "label": label,
                "content": content_text,
                "bbox": bbox,
                "order": block.get("block_order"),
            }
        )
    return [block for block in blocks if block["label"] or block["content"]]


def normalize_paddle_table_results(payload: dict[str, Any], *, page_index: int, source: str) -> list[dict[str, Any]]:
    tables: list[dict[str, Any]] = []
    for index, raw_table in enumerate(payload.get("table_res_list", []) or []):
        table = raw_table.get("res", raw_table) if isinstance(raw_table, dict) else {}
        pred_html = str(table.get("pred_html", "") or "")
        rows = rows_from_html_table(pred_html)
        if not rows:
            continue
        width_hint = mean(len(row) for row in rows)
        tables.append(
            {
                "page_index": page_index,
                "row_count": len(rows),
                "column_hint": round(width_hint, 2),
                "confidence": round(min(0.98, 0.72 + 0.03 * len(rows) + 0.02 * width_hint), 3),
                "rows": rows,
                "source": source,
                "table_index": index,
                "html": pred_html,
                "cell_box_count": len(table.get("cell_box_list") or []),
            }
        )
    return tables


def merge_table_candidates(primary: list[dict[str, Any]], secondary: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    seen: set[str] = set()
    for candidate in [*primary, *secondary]:
        signature = json.dumps(candidate.get("rows", []), ensure_ascii=False)
        if signature in seen:
            continue
        seen.add(signature)
        merged.append(candidate)
    return merged


def merge_kv_candidates(primary: list[dict[str, Any]], secondary: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: list[dict[str, Any]] = []
    seen: set[tuple[int, str, str]] = set()
    for candidate in [*primary, *secondary]:
        signature = (
            int(candidate.get("page_index", 0)),
            normalize_text(str(candidate.get("key", ""))),
            normalize_text(str(candidate.get("value", ""))),
        )
        if signature in seen:
            continue
        seen.add(signature)
        merged.append(candidate)
    return merged


def rapidocr_from_image(image: Image.Image, *, page_index: int, ocr_engine) -> dict[str, Any]:
    result, _ = ocr_engine(image)
    lines: list[LineCandidate] = []
    scores: list[float] = []
    for item in result or []:
        box, text, score = item
        xs = [point[0] for point in box]
        ys = [point[1] for point in box]
        lines.append(
            LineCandidate(
                text=normalize_text(text),
                source="rapidocr",
                score=float(score),
                x=sum(xs) / len(xs),
                y=sum(ys) / len(ys),
                bbox=[[float(point[0]), float(point[1])] for point in box],
            )
        )
        scores.append(float(score))
    lines = [line for line in lines if line.text]
    lines = sort_line_candidates(lines)
    text = "\n".join(line.text for line in lines)
    avg_score = round(mean(scores), 6) if scores else None
    return {
        "page_index": page_index,
        "engine": "rapidocr",
        "text": text,
        "text_length": len(compact_text(text)),
        "line_candidates": [line.to_dict() for line in lines],
        "avg_score": avg_score,
        "warnings": [],
    }


def paddleocr_from_image(image: Image.Image, *, page_index: int, paddle_engine) -> dict[str, Any]:
    result = paddle_engine.predict(np.asarray(image))
    if not result:
        return {
            "page_index": page_index,
            "engine": "paddleocr",
            "text": "",
            "text_length": 0,
            "line_candidates": [],
            "avg_score": None,
            "warnings": ["empty_ocr_result"],
        }

    page_result = result[0]
    if hasattr(page_result, "json"):
        payload = page_result.json.get("res", {})
    elif isinstance(page_result, dict):
        payload = page_result
    else:
        payload = {}

    lines, avg_score = ocr_lines_from_payload(payload, source="paddleocr")
    text = "\n".join(line.text for line in lines)
    warnings = []
    if not lines:
        warnings.append("empty_ocr_result")
    return {
        "page_index": page_index,
        "engine": "paddleocr",
        "text": text,
        "text_length": len(compact_text(text)),
        "line_candidates": [line.to_dict() for line in lines],
        "avg_score": avg_score,
        "warnings": warnings,
    }


def ppstructure_result_from_payload(payload: dict[str, Any], *, page_index: int) -> dict[str, Any]:
    overall_ocr = payload.get("overall_ocr_res", {}) or {}
    overall_ocr = overall_ocr.get("res", overall_ocr) if isinstance(overall_ocr, dict) else {}
    lines, avg_score = ocr_lines_from_payload(overall_ocr, source="pp_structurev3")
    structured_blocks = normalize_structure_blocks(payload)
    tables = normalize_paddle_table_results(payload, page_index=page_index, source="pp_structurev3")
    ordered_block_text = [block["content"] for block in structured_blocks if block["content"]]
    text = "\n".join(ordered_block_text) if ordered_block_text else "\n".join(line.text for line in lines)
    warnings = []
    if not lines and not tables:
        warnings.append("empty_ocr_result")
    return {
        "page_index": page_index,
        "engine": "pp_structurev3",
        "text": text,
        "text_length": len(compact_text(text)),
        "line_candidates": [line.to_dict() for line in lines],
        "avg_score": avg_score,
        "warnings": warnings,
        "tables": tables,
        "structured_blocks": structured_blocks,
    }


def table_recognition_v2_result_from_payload(payload: dict[str, Any], *, page_index: int) -> dict[str, Any]:
    overall_ocr = payload.get("overall_ocr_res", {}) or {}
    overall_ocr = overall_ocr.get("res", overall_ocr) if isinstance(overall_ocr, dict) else {}
    lines, avg_score = ocr_lines_from_payload(overall_ocr, source="table_recognition_v2")
    tables = normalize_paddle_table_results(payload, page_index=page_index, source="table_recognition_v2")
    text = "\n".join(line.text for line in lines)
    warnings = []
    if not lines and not tables:
        warnings.append("empty_ocr_result")
    return {
        "page_index": page_index,
        "engine": "table_recognition_v2",
        "text": text,
        "text_length": len(compact_text(text)),
        "line_candidates": [line.to_dict() for line in lines],
        "avg_score": avg_score,
        "warnings": warnings,
        "tables": tables,
    }


def ppstructure_from_image(image: Image.Image, *, page_index: int, ppstructure_engine) -> dict[str, Any]:
    result = ppstructure_engine.predict(np.asarray(image))
    if not result:
        return {
            "page_index": page_index,
            "engine": "pp_structurev3",
            "text": "",
            "text_length": 0,
            "line_candidates": [],
            "avg_score": None,
            "warnings": ["empty_ocr_result"],
            "tables": [],
            "structured_blocks": [],
        }

    page_result = result[0]
    if hasattr(page_result, "json"):
        payload = page_result.json.get("res", {})
    elif isinstance(page_result, dict):
        payload = page_result
    else:
        payload = {}
    return ppstructure_result_from_payload(payload, page_index=page_index)


def table_recognition_v2_from_image(image: Image.Image, *, page_index: int, table_engine) -> dict[str, Any]:
    result = table_engine.predict(
        np.asarray(image),
        use_layout_detection=False,
        use_ocr_model=True,
    )
    if not result:
        return {
            "page_index": page_index,
            "engine": "table_recognition_v2",
            "text": "",
            "text_length": 0,
            "line_candidates": [],
            "avg_score": None,
            "warnings": ["empty_ocr_result"],
            "tables": [],
        }

    page_result = result[0]
    if hasattr(page_result, "json"):
        payload = page_result.json.get("res", {})
    elif isinstance(page_result, dict):
        payload = page_result
    else:
        payload = {}
    return table_recognition_v2_result_from_payload(payload, page_index=page_index)


def native_pdf_page_result(page, *, page_index: int) -> dict[str, Any]:
    textpage = page.get_textpage()
    try:
        text = textpage.get_text_range()
        lines = line_candidate_from_textpage_chars(textpage, source="native_pdf_text")
    finally:
        textpage.close()
    if not lines:
        lines = text_to_line_candidates(text, source="native_pdf_text")
    cleaned = "\n".join(line.text for line in lines)
    return {
        "page_index": page_index,
        "engine": "native_pdf_text",
        "text": cleaned,
        "text_length": len(compact_text(cleaned)),
        "line_candidates": [line.to_dict() for line in lines],
        "avg_score": None,
        "warnings": [],
    }


def page_image_for_pdf(page, *, scale: float) -> Image.Image:
    return page.render(scale=scale).to_pil()


def vision_page_result(document_payload: dict[str, Any], *, page_index: int) -> dict[str, Any]:
    page_payload = (document_payload.get("pages") or [])[page_index]
    lines = [
        LineCandidate(
            text=normalize_text(item["text"]),
            source="macos_vision",
            score=float(item["score"]) if item.get("score") is not None else None,
            x=float(item["x"]) if item.get("x") is not None else None,
            y=float(item["y"]) if item.get("y") is not None else None,
            bbox=item.get("bbox"),
        )
        for item in page_payload.get("lines", [])
        if normalize_text(item.get("text", ""))
    ]
    scores = [line.score for line in lines if line.score is not None]
    text = "\n".join(line.text for line in sort_line_candidates(lines))
    return {
        "page_index": page_index,
        "engine": "macos_vision",
        "text": text,
        "text_length": len(compact_text(text)),
        "line_candidates": [line.to_dict() for line in sort_line_candidates(lines)],
        "avg_score": round(mean(scores), 6) if scores else None,
        "warnings": [],
    }


def page_profile(*, file_type: str, page_index: int, image: Image.Image, native_text: str) -> dict[str, Any]:
    native_stats = text_stats(native_text)
    metrics = image_metrics(image)
    difficulty, risk_tags = difficulty_from_signals(
        has_text_layer=(file_type == "pdf" and native_stats["usable"]),
        metrics=metrics,
        avg_score=None,
        text_length=int(native_stats["char_count"]),
    )
    return {
        "page_index": page_index,
        "native_text_stats": native_stats,
        "image_metrics": metrics,
        "difficulty": difficulty,
        "risk_tags": risk_tags,
    }


def enrich_result_quality(result: dict[str, Any], *, metrics: dict[str, float], native_text_usable: bool) -> dict[str, Any]:
    difficulty, risk_tags = difficulty_from_signals(
        has_text_layer=native_text_usable,
        metrics=metrics,
        avg_score=result.get("avg_score"),
        text_length=result.get("text_length", 0),
    )
    warnings = list(result.get("warnings", []))
    if result.get("text_length", 0) < 20:
        warnings.append("sparse_text")
    if result.get("avg_score") is not None and result["avg_score"] < 0.72:
        warnings.append("low_ocr_confidence")
    result = dict(result)
    result["difficulty"] = difficulty
    result["risk_tags"] = risk_tags
    result["warnings"] = sorted(set(warnings))
    result["manual_review_recommended"] = bool(
        result["warnings"] or difficulty in {"hard", "extreme"}
    )
    return result


def process_pdf(path: Path, *, prefer_engine: str, force_ocr: bool, render_scale: float) -> dict[str, Any]:
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(str(path))
    pages_output: list[dict[str, Any]] = []
    engine_steps: list[dict[str, Any]] = []
    available_engines = get_available_engines()
    ocr_engine = None
    paddle_engine = None
    table_engine = None
    ppstructure_engine = None
    vision_payload: dict[str, Any] | None = None

    try:
        for page_index in range(len(document)):
            page = document[page_index]
            native_result = native_pdf_page_result(page, page_index=page_index)
            native_text_usable = bool(text_stats(native_result["text"])["usable"])
            image = page_image_for_pdf(page, scale=render_scale)
            profile = page_profile(file_type="pdf", page_index=page_index, image=image, native_text=native_result["text"])
            engines = choose_page_engines(
                file_type="pdf",
                native_text_usable=native_text_usable,
                difficulty=profile["difficulty"],
                prefer_engine=prefer_engine,
                force_ocr=force_ocr,
                available_engines=available_engines,
            )

            selected_result: dict[str, Any] | None = None
            best_result: dict[str, Any] | None = None
            for engine_name in engines:
                lock_info: dict[str, Any] = {"group": None, "wait_s": 0.0}
                if engine_name == "native_pdf_text":
                    candidate = native_result
                elif engine_name == "rapidocr":
                    try:
                        if ocr_engine is None:
                            ocr_engine = build_rapidocr_engine()
                        candidate = rapidocr_from_image(image, page_index=page_index, ocr_engine=ocr_engine)
                    except Exception as exc:
                        engine_steps.append(
                            {
                                "page_index": page_index,
                                "engine": engine_name,
                                "reason": f"engine failed: {type(exc).__name__}",
                                "error": str(exc),
                            }
                        )
                        available_engines["rapidocr"] = False
                        continue
                elif engine_name == "paddleocr":
                    try:
                        with engine_runtime_lock(engine_name) as lock_info:
                            if paddle_engine is None:
                                paddle_engine = build_paddle_engine()
                            candidate = paddleocr_from_image(image, page_index=page_index, paddle_engine=paddle_engine)
                        candidate = attach_runtime_lock(candidate, lock_info)
                    except Exception as exc:
                        engine_steps.append(
                            {
                                "page_index": page_index,
                                "engine": engine_name,
                                "reason": f"engine failed: {type(exc).__name__}",
                                "error": str(exc),
                            }
                        )
                        available_engines["paddleocr"] = False
                        continue
                elif engine_name == "table_recognition_v2":
                    try:
                        with engine_runtime_lock(engine_name) as lock_info:
                            if table_engine is None:
                                table_engine = build_table_recognition_v2_engine()
                            candidate = table_recognition_v2_from_image(image, page_index=page_index, table_engine=table_engine)
                        candidate = attach_runtime_lock(candidate, lock_info)
                    except Exception as exc:
                        engine_steps.append(
                            {
                                "page_index": page_index,
                                "engine": engine_name,
                                "reason": f"engine failed: {type(exc).__name__}",
                                "error": str(exc),
                            }
                        )
                        available_engines["table_recognition_v2"] = False
                        continue
                elif engine_name == "pp_structurev3":
                    try:
                        with engine_runtime_lock(engine_name) as lock_info:
                            if ppstructure_engine is None:
                                ppstructure_engine = build_ppstructure_engine()
                            candidate = ppstructure_from_image(image, page_index=page_index, ppstructure_engine=ppstructure_engine)
                        candidate = attach_runtime_lock(candidate, lock_info)
                    except Exception as exc:
                        engine_steps.append(
                            {
                                "page_index": page_index,
                                "engine": engine_name,
                                "reason": f"engine failed: {type(exc).__name__}",
                                "error": str(exc),
                            }
                        )
                        available_engines["pp_structurev3"] = False
                        continue
                elif engine_name == "macos_vision":
                    if vision_payload is None:
                        vision_payload = run_vision_helper(path)
                    if vision_payload is None:
                        continue
                    candidate = vision_page_result(vision_payload, page_index=page_index)
                else:
                    continue

                candidate = enrich_result_quality(
                    candidate,
                    metrics=profile["image_metrics"],
                    native_text_usable=native_text_usable,
                )
                engine_steps.append(
                    {
                        "page_index": page_index,
                        "engine": engine_name,
                        "reason": "explicit preference" if prefer_engine != "auto" else f"auto routing ({profile['difficulty']})",
                        "text_length": candidate["text_length"],
                        "avg_score": candidate.get("avg_score"),
                        "lock_group": lock_info.get("group"),
                        "lock_wait_s": lock_info.get("wait_s"),
                    }
                )
                if best_result is None or candidate_rank(candidate) > candidate_rank(best_result):
                    best_result = candidate
                selected_result = candidate
                if not needs_fallback(candidate):
                    best_result = candidate
                    break

            selected_result = best_result
            if selected_result is None:
                raise RuntimeError(f"No engine produced output for {path} page {page_index}")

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
                    for item in selected_result["line_candidates"]
                ]
            )
            selected_result["tables"] = merge_table_candidates(
                selected_result.get("tables", []),
                table_candidates_from_rows(rows, page_index=page_index),
            )
            selected_result["kv_candidates"] = merge_kv_candidates(
                selected_result.get("kv_candidates", []),
                kv_candidates_from_rows(rows, page_index=page_index),
            )
            selected_result["profile"] = profile
            pages_output.append(selected_result)
    finally:
        document.close()

    return finalize_document_bundle(path=path, file_type="pdf", pages_output=pages_output, engine_steps=engine_steps)


def process_image(path: Path, *, prefer_engine: str) -> dict[str, Any]:
    image = Image.open(path).convert("RGB")
    profile = page_profile(file_type="image", page_index=0, image=image, native_text="")
    available_engines = get_available_engines()
    engines = choose_page_engines(
        file_type="image",
        native_text_usable=False,
        difficulty=profile["difficulty"],
        prefer_engine=prefer_engine,
        force_ocr=True,
        available_engines=available_engines,
    )

    pages_output: list[dict[str, Any]] = []
    engine_steps: list[dict[str, Any]] = []
    selected_result: dict[str, Any] | None = None
    best_result: dict[str, Any] | None = None
    ocr_engine = None
    paddle_engine = None
    table_engine = None
    ppstructure_engine = None
    vision_payload: dict[str, Any] | None = None
    for engine_name in engines:
        lock_info: dict[str, Any] = {"group": None, "wait_s": 0.0}
        if engine_name == "rapidocr":
            try:
                if ocr_engine is None:
                    ocr_engine = build_rapidocr_engine()
                candidate = rapidocr_from_image(image, page_index=0, ocr_engine=ocr_engine)
            except Exception as exc:
                engine_steps.append(
                    {
                        "page_index": 0,
                        "engine": engine_name,
                        "reason": f"engine failed: {type(exc).__name__}",
                        "error": str(exc),
                    }
                )
                available_engines["rapidocr"] = False
                continue
        elif engine_name == "paddleocr":
            try:
                with engine_runtime_lock(engine_name) as lock_info:
                    if paddle_engine is None:
                        paddle_engine = build_paddle_engine()
                    candidate = paddleocr_from_image(image, page_index=0, paddle_engine=paddle_engine)
                candidate = attach_runtime_lock(candidate, lock_info)
            except Exception as exc:
                engine_steps.append(
                    {
                        "page_index": 0,
                        "engine": engine_name,
                        "reason": f"engine failed: {type(exc).__name__}",
                        "error": str(exc),
                    }
                )
                available_engines["paddleocr"] = False
                continue
        elif engine_name == "table_recognition_v2":
            try:
                with engine_runtime_lock(engine_name) as lock_info:
                    if table_engine is None:
                        table_engine = build_table_recognition_v2_engine()
                    candidate = table_recognition_v2_from_image(image, page_index=0, table_engine=table_engine)
                candidate = attach_runtime_lock(candidate, lock_info)
            except Exception as exc:
                engine_steps.append(
                    {
                        "page_index": 0,
                        "engine": engine_name,
                        "reason": f"engine failed: {type(exc).__name__}",
                        "error": str(exc),
                    }
                )
                available_engines["table_recognition_v2"] = False
                continue
        elif engine_name == "pp_structurev3":
            try:
                with engine_runtime_lock(engine_name) as lock_info:
                    if ppstructure_engine is None:
                        ppstructure_engine = build_ppstructure_engine()
                    candidate = ppstructure_from_image(image, page_index=0, ppstructure_engine=ppstructure_engine)
                candidate = attach_runtime_lock(candidate, lock_info)
            except Exception as exc:
                engine_steps.append(
                    {
                        "page_index": 0,
                        "engine": engine_name,
                        "reason": f"engine failed: {type(exc).__name__}",
                        "error": str(exc),
                    }
                )
                available_engines["pp_structurev3"] = False
                continue
        elif engine_name == "macos_vision":
            if vision_payload is None:
                vision_payload = run_vision_helper(path)
            if vision_payload is None:
                continue
            candidate = vision_page_result(vision_payload, page_index=0)
        else:
            continue

        candidate = enrich_result_quality(
            candidate,
            metrics=profile["image_metrics"],
            native_text_usable=False,
        )
        engine_steps.append(
            {
                "page_index": 0,
                "engine": engine_name,
                "reason": "explicit preference" if prefer_engine != "auto" else f"image OCR routing ({profile['difficulty']})",
                "text_length": candidate["text_length"],
                "avg_score": candidate.get("avg_score"),
                "lock_group": lock_info.get("group"),
                "lock_wait_s": lock_info.get("wait_s"),
            }
        )
        if best_result is None or candidate_rank(candidate) > candidate_rank(best_result):
            best_result = candidate
        selected_result = candidate
        if not needs_fallback(candidate):
            best_result = candidate
            break

    selected_result = best_result
    if selected_result is None:
        raise RuntimeError(f"No engine produced output for {path}")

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
            for item in selected_result["line_candidates"]
        ]
    )
    selected_result["tables"] = merge_table_candidates(
        selected_result.get("tables", []),
        table_candidates_from_rows(rows, page_index=0),
    )
    selected_result["kv_candidates"] = merge_kv_candidates(
        selected_result.get("kv_candidates", []),
        kv_candidates_from_rows(rows, page_index=0),
    )
    selected_result["profile"] = profile
    pages_output.append(selected_result)
    return finalize_document_bundle(path=path, file_type="image", pages_output=pages_output, engine_steps=engine_steps)


def finalize_document_bundle(*, path: Path, file_type: str, pages_output: list[dict[str, Any]], engine_steps: list[dict[str, Any]]) -> dict[str, Any]:
    page_difficulties = [page["difficulty"] for page in pages_output]
    difficulty_order = {"easy": 0, "medium": 1, "hard": 2, "extreme": 3}
    overall_difficulty = sorted(page_difficulties, key=lambda item: difficulty_order.get(item, 0))[-1] if page_difficulties else "easy"

    risk_tags = sorted({tag for page in pages_output for tag in page.get("risk_tags", [])})
    tables = [table for page in pages_output for table in page.get("tables", [])]
    kv_candidates = [candidate for page in pages_output for candidate in page.get("kv_candidates", [])]
    review_pages = [page["page_index"] for page in pages_output if page.get("manual_review_recommended")]
    bundle = {
        "bundle_version": "0.1",
        "source_path": str(path),
        "document_profile": {
            "file_type": file_type,
            "page_count": len(pages_output),
            "has_text_layer": any(page["engine"] == "native_pdf_text" for page in pages_output),
            "difficulty": overall_difficulty,
            "risk_tags": risk_tags,
        },
        "engine_plan": {
            "steps": engine_steps,
            "final_engines": [page["engine"] for page in pages_output],
        },
        "pages": [
            {
                "page_index": page["page_index"],
                "engine": page["engine"],
                "text": page["text"],
                "text_length": page["text_length"],
                "avg_score": page.get("avg_score"),
                "warnings": page.get("warnings", []),
                "runtime_notes": page.get("runtime_notes", []),
                "runtime_lock": page.get("runtime_lock"),
                "risk_tags": page.get("risk_tags", []),
                "line_candidates": page["line_candidates"],
            }
            for page in pages_output
        ],
        "tables": tables,
        "kv_candidates": kv_candidates,
        "quality_report": {
            "manual_review_pages": review_pages,
            "bundle_warnings": sorted({warning for page in pages_output for warning in page.get("warnings", [])}),
            "page_difficulties": [
                {"page_index": page["page_index"], "difficulty": page["difficulty"]}
                for page in pages_output
            ],
        },
        "artifacts": {
            "profile": [page["profile"] for page in pages_output],
            "structure_blocks": [
                {
                    "page_index": page["page_index"],
                    "blocks": page.get("structured_blocks", []),
                }
                for page in pages_output
                if page.get("structured_blocks")
            ],
        },
    }
    return bundle


def process_document(path: Path, *, prefer_engine: str = "auto", force_ocr: bool = False, render_scale: float = 2.5) -> dict[str, Any]:
    file_type = detect_file_type(path)
    if file_type == "pdf":
        return process_pdf(path, prefer_engine=prefer_engine, force_ocr=force_ocr, render_scale=render_scale)
    return process_image(path, prefer_engine=prefer_engine)


def write_bundle(path: Path, bundle: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(bundle, ensure_ascii=False, indent=2), encoding="utf-8")


def engine_lock_group(engine_name: str) -> str | None:
    return SERIAL_ENGINE_GROUPS.get(engine_name)


@contextmanager
def engine_runtime_lock(engine_name: str, *, lock_dir: Path | None = None):
    group = engine_lock_group(engine_name)
    if group is None:
        yield {"group": None, "wait_s": 0.0}
        return

    import fcntl

    base_dir = Path(lock_dir) if lock_dir is not None else ENGINE_LOCK_DIR
    base_dir.mkdir(parents=True, exist_ok=True)
    lock_path = base_dir / f"{group}.lock"
    with lock_path.open("w", encoding="utf-8") as handle:
        start = time.monotonic()
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        wait_s = time.monotonic() - start
        try:
            yield {
                "group": group,
                "wait_s": round(wait_s, 6),
                "lock_path": str(lock_path),
            }
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def attach_runtime_lock(candidate: dict[str, Any], lock_info: dict[str, Any]) -> dict[str, Any]:
    if not lock_info.get("group"):
        return candidate
    enriched = dict(candidate)
    enriched["runtime_lock"] = dict(lock_info)
    if float(lock_info.get("wait_s") or 0.0) >= 1.0:
        runtime_notes = list(enriched.get("runtime_notes", []))
        runtime_notes.append("engine_lock_wait")
        enriched["runtime_notes"] = sorted(set(runtime_notes))
    return enriched
