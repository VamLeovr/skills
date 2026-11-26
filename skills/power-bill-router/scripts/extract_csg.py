from __future__ import annotations

import argparse
import csv
import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext
from pathlib import Path
from typing import Iterable, Iterator

import sys

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

from runtime_health import require_runtime_dependencies

getcontext().prec = 18

SEGMENTS: tuple[tuple[str, str], ...] = (
    ("尖峰", "尖"),
    ("峰段", "峰"),
    ("平段", "平"),
    ("谷段", "谷"),
    ("深谷", "深"),
)
RESIDENTIAL_PATTERNS = (
    re.compile(r"用电类别[:：]?\s*居民合表"),
    re.compile(r"用电类别[:：]?\s*居民(?![^\n]*非居民)"),
)
NOTICE_DETAIL_LABELS = (
    "电能电费（尖峰）",
    "电能电费（尖）",
    "电能电费（峰）",
    "电能电费（平）",
    "电能电费（谷）",
    "电能电费（深谷）",
)
NOTICE_SEGMENT_ALIASES = {
    "尖峰": ("尖期电能量电费", "电能电费（尖峰）", "电能电费（尖）"),
    "峰段": ("峰期电能量电费", "电能电费（峰）"),
    "平段": ("平期电能量电费", "电能电费（平）"),
    "谷段": ("谷期电能量电费", "电能电费（谷）"),
    "深谷": ("深期电能量电费", "电能电费（深谷）"),
}
USAGE_HEADER_ALIASES = ("计费电量", "电量（千瓦时）", "电量(千瓦时)", "电量")
PRICE_HEADER_ALIASES = ("单价", "电价（元/千瓦时）", "电价(元/千瓦时)", "电价")
TOTAL_ONLY_LABELS = (
    "电能电费（总）",
    "输配电费（总）",
    "上网环节线损电费（总）",
)
SUPPORTED_SUFFIXES = {".pdf", ".jpg", ".jpeg", ".png"}
FIELD_PRESENT = "present"
FIELD_ABSENT_ON_PAGE = "absent_on_page"
FIELD_UNREADABLE = "unreadable"
VALUE_COMPLETE = "complete"
VALUE_PARTIAL = "partial"
VALUE_BLOCKED = "blocked"
RAW_COLUMNS = [
    "folder_name",
    "folder_path",
    "provider",
    "month",
    "source_pdf",
    "source_page",
    "total_fee",
    "total_quantity",
] + [item for segment, _ in SEGMENTS for item in (f"{segment}电量", f"{segment}电价")] + [
    "row_status",
    "missing_fields",
    "invalid_fields",
]
SKIPPED_COLUMNS = ["folder_name", "folder_path", "source_pdf", "source_page", "reason"]


@dataclass(frozen=True)
class OCRLine:
    text: str
    x: float
    y: float


def normalize_text(text: str) -> str:
    normalized = re.sub(r"\s+", "", text.strip())
    return (
        normalized.replace("（", "(")
        .replace("）", ")")
        .replace("：", ":")
        .replace("【", "[")
        .replace("】", "]")
    )


def decimal_to_str(value: Decimal, places: int | None = None) -> str:
    quantized = value
    if places is not None:
        quantized = value.quantize(Decimal(10) ** -places, rounding=ROUND_HALF_UP)
    rendered = format(quantized, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return rendered or "0"


def render_csv_month(value: str) -> str:
    cleaned = value.strip()
    if cleaned.startswith("'"):
        return cleaned
    return f"'{cleaned}"


def parse_decimal_from_text(text: str) -> Decimal | None:
    cleaned = normalize_text(text).replace(",", "")
    if not cleaned:
        return None
    cleaned = cleaned.replace("￥", "").replace("¥", "").replace("Y", "")
    match = re.search(r"[-+]?\d+(?:\.\d+)?", cleaned)
    if not match:
        return None
    try:
        return Decimal(match.group(0))
    except InvalidOperation:
        return None


def coerce_lines(lines: Iterable[dict[str, float | str] | OCRLine]) -> list[OCRLine]:
    coerced: list[OCRLine] = []
    for line in lines:
        if isinstance(line, OCRLine):
            coerced.append(line)
            continue
        coerced.append(
            OCRLine(
                text=str(line["text"]),
                x=float(line["x"]),
                y=float(line["y"]),
            )
        )
    return sorted(coerced, key=lambda item: (item.y, item.x))


def month_from_source_pdf(source_pdf: str) -> str:
    match = re.search(r"-(20\d{2})(\d{2})-", source_pdf)
    if match:
        return f"{match.group(1)}-{match.group(2)}"
    fallback = re.search(r"-(\d{6})-", source_pdf)
    if fallback:
        value = fallback.group(1)
        return f"{value[:4]}-{value[4:]}"
    direct = re.search(r"(20\d{2})-(\d{2})", source_pdf)
    if direct:
        return f"{direct.group(1)}-{direct.group(2)}"
    single_digit = re.search(r"(20\d{2})-(\d{1,2})-", source_pdf)
    if single_digit:
        return f"{single_digit.group(1)}-{int(single_digit.group(2)):02d}"
    compact = re.search(r"(20\d{2})(\d{2})", source_pdf)
    if compact:
        return f"{compact.group(1)}-{compact.group(2)}"
    raise ValueError(f"Unable to infer month from source pdf: {source_pdf}")


def month_from_page(lines: list[OCRLine]) -> str | None:
    for line in lines:
        normalized = normalize_text(line.text)
        for prefix in ("用电开始时间：", "用电开始时间:", "用电结束时间：", "用电结束时间:"):
            if prefix not in normalized:
                continue
            value = normalized.split(prefix, 1)[1]
            match = re.search(r"(20\d{2})(\d{2})\d{2}", value)
            if match:
                return f"{match.group(1)}-{match.group(2)}"
    return None


def resolve_month(source_pdf: str, lines: list[OCRLine]) -> str:
    page_month = month_from_page(lines)
    if page_month is not None:
        return page_month
    return month_from_source_pdf(source_pdf)


def find_header_x(lines: list[OCRLine], needle: str) -> float | None:
    normalized_needle = normalize_text(needle)
    matches = [line for line in lines if normalized_needle in normalize_text(line.text)]
    if not matches:
        return None
    return sorted(matches, key=lambda item: (item.y, item.x))[0].x


def find_header_x_any(lines: list[OCRLine], needles: tuple[str, ...]) -> float | None:
    for needle in needles:
        value = find_header_x(lines, needle)
        if value is not None:
            return value
    return None


def find_row_y(lines: list[OCRLine], needle: str) -> float | None:
    normalized_needle = normalize_text(needle)
    matches = [line for line in lines if normalized_needle in normalize_text(line.text)]
    if not matches:
        return None
    return sorted(matches, key=lambda item: (item.y, item.x))[0].y


def nearest_numeric(
    lines: list[OCRLine],
    *,
    row_y: float,
    target_x: float,
    y_tolerance: float = 16,
    x_tolerance: float = 220,
) -> Decimal | None:
    candidates: list[tuple[float, float, Decimal]] = []
    for line in lines:
        if abs(line.y - row_y) > y_tolerance:
            continue
        value = parse_decimal_from_text(line.text)
        if value is None:
            continue
        x_distance = abs(line.x - target_x)
        if x_distance > x_tolerance:
            continue
        candidates.append((x_distance, abs(line.y - row_y), value))
    if not candidates:
        return None
    return sorted(candidates, key=lambda item: (item[0], item[1]))[0][2]


def value_near_label(
    lines: list[OCRLine],
    *,
    label: str,
    target_x: float,
    y_tolerance: float = 16,
    x_tolerance: float = 220,
) -> Decimal | None:
    row_y = find_row_y(lines, label)
    if row_y is None:
        return None
    return nearest_numeric(
        lines,
        row_y=row_y,
        target_x=target_x,
        y_tolerance=y_tolerance,
        x_tolerance=x_tolerance,
    )


def value_near_any_label(
    lines: list[OCRLine],
    *,
    labels: tuple[str, ...],
    target_x: float,
    y_tolerance: float = 16,
    x_tolerance: float = 220,
) -> Decimal | None:
    for label in labels:
        value = value_near_label(
            lines,
            label=label,
            target_x=target_x,
            y_tolerance=y_tolerance,
            x_tolerance=x_tolerance,
        )
        if value is not None:
            return value
    return None


def resolve_component_state(
    lines: list[OCRLine],
    family_name: str,
    labels: tuple[str, ...],
    target_x: float,
) -> dict[str, Decimal | str | None]:
    raw_labels = tuple(normalize_text(label) for label in labels)
    present_on_page = any(any(raw_label in normalize_text(line.text) for raw_label in raw_labels) for line in lines)
    value = value_near_any_label(lines, labels=labels, target_x=target_x, x_tolerance=3000)
    if value is not None:
        return {"value": value, "state": FIELD_PRESENT, "label": labels[0]}
    if present_on_page:
        return {"value": None, "state": FIELD_UNREADABLE, "label": family_name}
    return {"value": None, "state": FIELD_ABSENT_ON_PAGE, "label": family_name}


def assemble_segment_price_with_confidence(
    segment: str,
    components: dict[str, dict[str, Decimal | str | None]],
) -> tuple[str, str, list[str]]:
    energy = components["energy"]
    if energy["state"] != FIELD_PRESENT or energy["value"] is None:
        reason = f"OCR未读出{energy['label']}" if energy["state"] == FIELD_UNREADABLE else f"未列出{energy['label']}"
        return "-", VALUE_BLOCKED, [reason]

    total = Decimal(energy["value"])
    reasons: list[str] = []
    status = VALUE_COMPLETE
    for key in ("transmission", "line_loss", "system", "fund"):
        component = components[key]
        if component["state"] == FIELD_PRESENT and component["value"] is not None:
            total += Decimal(component["value"])
            continue
        status = VALUE_PARTIAL
        prefix = "OCR未读出" if component["state"] == FIELD_UNREADABLE else "未列出"
        reasons.append(f"{prefix}{component['label']}")

    return decimal_to_str(total, places=6), status, reasons


def parse_payable_total(
    lines: list[OCRLine],
    *,
    amount_band_lines: list[OCRLine] | None = None,
) -> Decimal | None:
    direct_labels = (
        "计量点电费小计（小写）",
        "计量点电费小计",
        "应收电费合计（小写）",
        "应收电费合计",
        "应结电费",
    )
    for label in direct_labels:
        label_matches = [line for line in lines if label in normalize_text(line.text)]
        if label_matches:
            inline_values: list[Decimal] = []
            for line in label_matches:
                normalized_line = normalize_text(line.text)
                label_index = normalized_line.find(normalize_text(label))
                if label_index == -1:
                    continue
                suffix = normalized_line[label_index + len(normalize_text(label)) :]
                if "=" in suffix:
                    continue
                if not any(marker in suffix for marker in (":", "元")):
                    continue
                value = parse_decimal_from_text(suffix)
                if value is not None:
                    inline_values.append(value)
            if inline_values:
                return inline_values[0]

            label_y = sorted(label_matches, key=lambda item: (item.y, item.x))[0].y
            right_candidates = [
                line
                for line in lines
                if abs(line.y - label_y) <= 30 and line.x >= 1200
            ]
            best: list[tuple[float, Decimal]] = []
            for line in right_candidates:
                value = parse_decimal_from_text(line.text)
                if value is None:
                    continue
                best.append((line.x, value))
            if best:
                return sorted(best, key=lambda item: item[0])[0][1]

    label_y = find_row_y(lines, "应结电费")
    if label_y is not None:
        bottom_candidates = [
            line
            for line in lines
            if abs(line.y - label_y) <= 30 and line.x >= 1200
        ]
        best: list[tuple[float, Decimal]] = []
        for line in bottom_candidates:
            value = parse_decimal_from_text(line.text)
            if value is None:
                continue
            best.append((line.x, value))
        if best:
            return sorted(best, key=lambda item: item[0])[0][1]

    subtotal_y = find_row_y(lines, "以上小计")
    amount_x = find_header_x(lines, "金额")
    if subtotal_y is not None and amount_x is not None:
        value = nearest_numeric(lines, row_y=subtotal_y, target_x=amount_x)
        if value is not None:
            return value

    if amount_band_lines:
        for line in amount_band_lines:
            normalized = normalize_text(line.text)
            if ("(小写)" not in normalized and "小写" not in normalized) or "元" not in normalized:
                continue
            if "=" in normalized:
                continue
            if re.match(r"^\d+[、,]", normalized):
                continue
            value = parse_decimal_from_text(normalized)
            if value is not None:
                return value
    return None


def is_summary_bill(lines: list[OCRLine]) -> bool:
    detail_labels = [f"{short}期电能量电费" for _, short in SEGMENTS]
    if any(find_row_y(lines, label) is not None for label in detail_labels):
        return False
    if any(find_row_y(lines, label) is not None for label in TOTAL_ONLY_LABELS):
        return False
    return not any(find_row_y(lines, label) is not None for label in NOTICE_DETAIL_LABELS)


def is_residential_bill(lines: list[OCRLine]) -> bool:
    return any(
        any(pattern.search(line.text) for pattern in RESIDENTIAL_PATTERNS)
        for line in lines
    )


def is_total_only_bill(lines: list[OCRLine]) -> bool:
    if any(
        value_near_any_label(lines, labels=NOTICE_SEGMENT_ALIASES[segment], target_x=0, x_tolerance=2000) is not None
        for segment, _short in SEGMENTS
    ):
        return False
    return any(find_row_y(lines, label) is not None for label in TOTAL_ONLY_LABELS)


def is_trailing_page(lines: list[OCRLine]) -> bool:
    if find_row_y(lines, "用电状况") is None and find_row_y(lines, "信息公告") is None:
        return False
    if find_row_y(lines, "电费信息") is not None or find_row_y(lines, "计量点电费信息") is not None:
        return False
    if find_row_y(lines, "计费电量") is not None or find_row_y(lines, "单价") is not None:
        return False
    return True


def extract_amount_band_lines(lines: list[OCRLine]) -> list[OCRLine]:
    top_anchor = find_row_y(lines, "金额（元）")
    bottom_status = find_row_y(lines, "用电状况")
    bottom_announcement = find_row_y(lines, "信息公告")
    bottom_anchor = None
    if bottom_status is not None and bottom_announcement is not None:
        bottom_anchor = min(bottom_status, bottom_announcement)
    elif bottom_status is not None:
        bottom_anchor = bottom_status
    elif bottom_announcement is not None:
        bottom_anchor = bottom_announcement
    if top_anchor is None or bottom_anchor is None or bottom_anchor <= top_anchor:
        return []
    return [line for line in lines if top_anchor < line.y < bottom_anchor]


def render_amount_band_ocr_lines(image, lines: list[OCRLine], ocr_engine) -> list[OCRLine]:
    amount_band_lines = extract_amount_band_lines(lines)
    if not amount_band_lines:
        return []
    top = min(line.y for line in amount_band_lines)
    bottom = max(line.y for line in amount_band_lines)
    crop_top = max(int(top - 40), 0)
    crop_bottom = min(int(bottom + 40), image.size[1])
    crop = image.crop((0, crop_top, image.size[0], crop_bottom))
    crop = crop.resize((crop.size[0] * 4, crop.size[1] * 4))
    result, _ = ocr_engine(crop)
    rendered: list[OCRLine] = []
    for item in result or []:
        box, text, _score = item
        xs = [point[0] for point in box]
        ys = [point[1] for point in box]
        rendered.append(
            OCRLine(
                text=text,
                x=sum(xs) / len(xs),
                y=sum(ys) / len(ys),
            )
        )
    return sorted(rendered, key=lambda line: (line.y, line.x))


def extract_total_only_record(
    *,
    folder_name: str,
    folder_path: str,
    source_pdf: str,
    lines: list[OCRLine],
) -> tuple[dict[str, str] | None, str | None]:
    billed_usage_x = find_header_x_any(lines, USAGE_HEADER_ALIASES)
    if billed_usage_x is None:
        billed_usage_x = None

    total_fee = parse_payable_total(lines)
    if total_fee is None:
        return {
            "folder_name": folder_name,
            "folder_path": folder_path,
            "provider": "csg",
            "month": resolve_month(source_pdf, lines),
            "source_pdf": source_pdf,
            "total_fee": "-",
            "total_quantity": "-",
            "尖峰电量": "-",
            "尖峰电价": "-",
            "峰段电量": "-",
            "峰段电价": "-",
            "平段电量": "-",
            "平段电价": "-",
            "谷段电量": "-",
            "谷段电价": "-",
            "深谷电量": "-",
            "深谷电价": "-",
            "row_status": VALUE_PARTIAL,
            "missing_fields": "total_fee,total_quantity",
            "invalid_fields": "",
        }, None

    total_quantity: Decimal | None = None
    if billed_usage_x is not None:
        for label in TOTAL_ONLY_LABELS:
            total_quantity = value_near_label(
                lines,
                label=label,
                target_x=billed_usage_x,
            )
            if total_quantity is not None:
                break

    record: dict[str, str] = {
        "folder_name": folder_name,
        "folder_path": folder_path,
        "provider": "csg",
        "month": resolve_month(source_pdf, lines),
        "source_pdf": source_pdf,
        "total_fee": decimal_to_str(total_fee),
        "total_quantity": decimal_to_str(total_quantity) if total_quantity is not None else "-",
        "row_status": VALUE_PARTIAL if total_quantity is None else VALUE_COMPLETE,
        "missing_fields": "total_quantity" if total_quantity is None else "",
        "invalid_fields": "",
    }
    for output_prefix, _short_label in SEGMENTS:
        record[f"{output_prefix}电量"] = "-"
        record[f"{output_prefix}电价"] = "-"
    return record, None


def extract_bill_record(
    *,
    folder_name: str,
    folder_path: str,
    source_pdf: str,
    lines: Iterable[dict[str, float | str] | OCRLine],
    image=None,
    ocr_engine=None,
) -> tuple[dict[str, str] | None, str | None]:
    ocr_lines = coerce_lines(lines)
    if is_residential_bill(ocr_lines):
        return None, "居民类账单"
    if is_trailing_page(ocr_lines):
        return None, "尾页/附页补充信息"
    if is_summary_bill(ocr_lines):
        return None, "总账单/附页汇总单"
    if is_total_only_bill(ocr_lines):
        return extract_total_only_record(
            folder_name=folder_name,
            folder_path=folder_path,
            source_pdf=source_pdf,
            lines=ocr_lines,
        )

    billed_usage_x = find_header_x_any(ocr_lines, USAGE_HEADER_ALIASES)
    price_x = find_header_x_any(ocr_lines, PRICE_HEADER_ALIASES)
    if billed_usage_x is None or price_x is None:
        return None, "缺失表头锚点"

    amount_band_lines = extract_amount_band_lines(ocr_lines)
    total_fee = parse_payable_total(ocr_lines, amount_band_lines=amount_band_lines)
    if total_fee is None and image is not None and ocr_engine is not None:
        amount_band_lines = render_amount_band_ocr_lines(image, ocr_lines, ocr_engine)
        total_fee = parse_payable_total(ocr_lines, amount_band_lines=amount_band_lines)

    common_addend = value_near_label(ocr_lines, label="基金及附加费", target_x=price_x)
    if common_addend is None:
        common_addend = Decimal("0")

    record: dict[str, str] = {
        "folder_name": folder_name,
        "folder_path": folder_path,
        "provider": "csg",
        "month": resolve_month(source_pdf, ocr_lines),
        "source_pdf": source_pdf,
        "total_fee": decimal_to_str(total_fee) if total_fee is not None else "-",
        "row_status": VALUE_COMPLETE if total_fee is not None else VALUE_PARTIAL,
        "missing_fields": "" if total_fee is not None else "total_fee",
        "invalid_fields": "",
        "total_fee_status": VALUE_COMPLETE if total_fee is not None else VALUE_BLOCKED,
        "total_quantity_status": VALUE_COMPLETE,
    }
    total_quantity = Decimal("0")
    missing_fields: list[str] = ["total_fee"] if total_fee is None else []
    invalid_fields: list[str] = []

    for output_prefix, short_label in SEGMENTS:
        labels = NOTICE_SEGMENT_ALIASES[output_prefix]
        quantity = value_near_any_label(ocr_lines, labels=labels, target_x=billed_usage_x)
        if quantity is None and output_prefix in {"尖峰", "深谷"}:
            quantity = Decimal("0")
        if quantity is None:
            record[f"{output_prefix}电量"] = "-"
            record[f"{output_prefix}电量_status"] = VALUE_BLOCKED
            record[f"{output_prefix}电价"] = "-"
            record[f"{output_prefix}电价_status"] = VALUE_BLOCKED
            missing_fields.append(f"{output_prefix}电量")
            missing_fields.append(f"{output_prefix}电价")
            record["row_status"] = VALUE_PARTIAL
            continue

        record[f"{output_prefix}电量"] = decimal_to_str(quantity)
        record[f"{output_prefix}电量_status"] = VALUE_COMPLETE
        total_quantity += quantity

        if quantity == 0:
            record[f"{output_prefix}电价"] = "0"
            record[f"{output_prefix}电价_status"] = VALUE_COMPLETE
            continue

        components = {
            "energy": resolve_component_state(ocr_lines, f"电能电费（{short_label}）", labels, price_x),
            "transmission": resolve_component_state(
                ocr_lines,
                "输配电费",
                (f"{short_label}期输配电费", f"输配电费（{short_label}）", "输配电费（总）"),
                price_x,
            ),
            "line_loss": resolve_component_state(
                ocr_lines,
                "上网环节线损电费",
                (
                    f"{short_label}期线损电费",
                    f"线损单价({short_label})",
                    f"上网环节线损电费（{short_label}）",
                    "上网环节线损电费",
                    "上网环节线损电费（总）",
                ),
                price_x,
            ),
            "system": resolve_component_state(
                ocr_lines,
                f"系统运行费（{short_label}）",
                (
                    f"系统运行费({short_label})",
                    f"系统运行费（{short_label}）",
                    f"系统运行费用({short_label})",
                    f"系统运行费用（{short_label}）",
                    "系统运行费",
                    "系统运行费用",
                    "系统运行费（总）",
                    "系统运行费用（总）",
                ),
                price_x,
            ),
            "fund": {
                "value": common_addend,
                "state": FIELD_PRESENT if common_addend != Decimal("0") else FIELD_ABSENT_ON_PAGE,
                "label": "基金及附加费",
            },
        }
        price_value, price_status, reasons = assemble_segment_price_with_confidence(output_prefix, components)
        record[f"{output_prefix}电价"] = price_value
        record[f"{output_prefix}电价_status"] = price_status
        if price_status != VALUE_COMPLETE:
            record["row_status"] = VALUE_PARTIAL
            missing_fields.append(f"{output_prefix}电价")
            invalid_fields.extend(reasons)

    record["total_quantity"] = decimal_to_str(total_quantity) if total_quantity != 0 else "0"
    if total_fee is None:
        non_zero_quantity_count = sum(
            1
            for segment, _short_label in SEGMENTS
            if record[f"{segment}电量"] not in {"", "-", "0"}
        )
        if non_zero_quantity_count < 2:
            return None, "缺失应结电费"
    if missing_fields:
        record["missing_fields"] = ",".join(dict.fromkeys(missing_fields))
    if invalid_fields:
        record["invalid_fields"] = ";".join(dict.fromkeys(invalid_fields))

    expected_energy_fee = sum(
        (
            Decimal(record[f"{segment}电量"] if record[f"{segment}电量"] not in {"", "-"} else "0")
            * Decimal(record[f"{segment}电价"] if record[f"{segment}电价"] not in {"", "-"} else "0")
            for segment, _short_label in SEGMENTS
        ),
        Decimal("0"),
    )
    if total_fee is not None and total_fee != 0 and expected_energy_fee != 0 and total_fee < (expected_energy_fee * Decimal("0.1")):
        record["row_status"] = VALUE_PARTIAL
        record["total_fee"] = "-"
        record["total_fee_status"] = VALUE_BLOCKED
        invalid_fields.append("总电费与分项金额严重不符")
        record["invalid_fields"] = ";".join(dict.fromkeys(invalid_fields))
    return record, None


def build_ocr_engine():
    require_runtime_dependencies()
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def render_page_image(source_path: Path, scale: float, page_index: int = 0):
    suffix = source_path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValueError(f"Unsupported input file: {source_path}")

    if suffix == ".pdf":
        import pypdfium2 as pdfium

        document = pdfium.PdfDocument(str(source_path))
        page = document[page_index]
        return page.render(scale=scale).to_pil()
    else:
        from PIL import Image

        return Image.open(source_path)


def iter_rendered_pages(source_path: Path, scale: float) -> Iterator[tuple[str, object]]:
    suffix = source_path.suffix.lower()
    if suffix == ".pdf":
        import pypdfium2 as pdfium

        document = pdfium.PdfDocument(str(source_path))
        for page_index in range(len(document)):
            page = document[page_index]
            yield f"page {page_index + 1}", page.render(scale=scale).to_pil()
        return

    yield "page 1", render_page_image(source_path, scale=scale)


def render_ocr_lines(source_path: Path, scale: float, ocr_engine) -> list[OCRLine]:
    image = render_page_image(source_path, scale)

    result, _ = ocr_engine(image)
    lines: list[OCRLine] = []
    for item in result or []:
        box, text, _score = item
        xs = [point[0] for point in box]
        ys = [point[1] for point in box]
        lines.append(
            OCRLine(
                text=text,
                x=sum(xs) / len(xs),
                y=sum(ys) / len(ys),
            )
        )
    return sorted(lines, key=lambda line: (line.y, line.x))


def read_manifest(manifest_path: Path) -> list[dict[str, str]]:
    with manifest_path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        serialized_rows: list[dict[str, str]] = []
        for row in rows:
            serialized = {field: row.get(field, "") for field in fieldnames}
            if "month" in serialized and serialized["month"]:
                serialized["month"] = render_csv_month(serialized["month"])
            serialized_rows.append(serialized)
        writer.writerows(serialized_rows)


def write_debug_payload(
    *,
    debug_dir: Path | None,
    pdf_path: Path,
    source_page: str,
    lines: list[OCRLine],
    record: dict[str, str] | None,
    reason: str | None,
) -> None:
    if debug_dir is None:
        return
    debug_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "source_pdf": pdf_path.name,
        "source_page": source_page,
        "status": "ok" if reason is None else "skipped",
        "reason": reason,
        "record": record,
        "ocr_lines": [
            {"text": line.text, "x": round(line.x, 3), "y": round(line.y, 3)}
            for line in lines
        ],
    }
    page_slug = normalize_text(source_page).replace(" ", "-") or "page-1"
    (debug_dir / f"{pdf_path.stem}-{page_slug}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract South Grid bill rows into CSV files.")
    parser.add_argument("--manifest", required=True, help="Manifest CSV generated by scan_packages.py")
    parser.add_argument("--raw-output", required=True, help="Where to write raw extracted rows CSV")
    parser.add_argument("--skipped-output", required=True, help="Where to write skipped rows CSV")
    parser.add_argument("--debug-dir", help="Optional directory for per-PDF OCR debug payloads")
    parser.add_argument("--scale", type=float, default=3.0, help="PDF render scale for OCR")
    return parser.parse_args()


def iter_supported_files(folder_path: Path) -> Iterable[Path]:
    for child in sorted(folder_path.iterdir()):
        if child.is_file() and child.suffix.lower() in SUPPORTED_SUFFIXES:
            yield child


def main() -> None:
    args = parse_args()
    manifest_rows = read_manifest(Path(args.manifest))
    debug_dir = Path(args.debug_dir) if args.debug_dir else None
    raw_output_path = Path(args.raw_output).expanduser().resolve()
    require_runtime_dependencies()
    ocr_engine = build_ocr_engine()

    raw_rows: list[dict[str, str]] = []
    skipped_rows: list[dict[str, str]] = []
    for package in manifest_rows:
        folder_name = package["folder_name"]
        folder_path = Path(package["folder_path"])
        for source_path in iter_supported_files(folder_path):
            try:
                rendered_pages = list(iter_rendered_pages(source_path, scale=args.scale))
            except Exception as exc:
                skipped_rows.append(
                    {
                        "folder_name": folder_name,
                        "folder_path": str(folder_path),
                        "source_pdf": source_path.name,
                        "source_page": "",
                        "reason": f"OCR渲染失败: {exc}",
                    }
                )
                continue

            for source_page, image in rendered_pages:
                result, _ = ocr_engine(image)
                ocr_lines: list[OCRLine] = []
                for item in result or []:
                    box, text, _score = item
                    xs = [point[0] for point in box]
                    ys = [point[1] for point in box]
                    ocr_lines.append(
                        OCRLine(
                            text=text,
                            x=sum(xs) / len(xs),
                            y=sum(ys) / len(ys),
                        )
                    )
                ocr_lines = sorted(ocr_lines, key=lambda line: (line.y, line.x))
                try:
                    record, reason = extract_bill_record(
                        folder_name=folder_name,
                        folder_path=str(folder_path),
                        source_pdf=source_path.name,
                        lines=ocr_lines,
                        image=image,
                        ocr_engine=ocr_engine,
                    )
                except Exception as exc:
                    record = None
                    reason = f"解析失败: {exc}"
                if record is not None:
                    record["source_page"] = source_page
                write_debug_payload(
                    debug_dir=debug_dir,
                    pdf_path=source_path,
                    source_page=source_page,
                    lines=ocr_lines,
                    record=record,
                    reason=reason,
                )
                if reason is None:
                    assert record is not None
                    raw_rows.append(record)
                else:
                    skipped_rows.append(
                        {
                            "folder_name": folder_name,
                            "folder_path": str(folder_path),
                            "source_pdf": source_path.name,
                            "source_page": source_page,
                            "reason": reason,
                        }
                    )

    write_csv(raw_output_path, RAW_COLUMNS, raw_rows)
    write_csv(Path(args.skipped_output), SKIPPED_COLUMNS, skipped_rows)


if __name__ == "__main__":
    main()
