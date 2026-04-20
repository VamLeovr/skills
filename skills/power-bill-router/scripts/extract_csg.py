from __future__ import annotations

import argparse
import csv
import json
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext
from pathlib import Path
from typing import Iterable

getcontext().prec = 18

SEGMENTS: tuple[tuple[str, str], ...] = (
    ("尖峰", "尖"),
    ("峰段", "峰"),
    ("平段", "平"),
    ("谷段", "谷"),
    ("深谷", "深"),
)


@dataclass(frozen=True)
class OCRLine:
    text: str
    x: float
    y: float


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", "", text.strip())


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
    raise ValueError(f"Unable to infer month from source pdf: {source_pdf}")


def find_header_x(lines: list[OCRLine], needle: str) -> float | None:
    normalized_needle = normalize_text(needle)
    matches = [line for line in lines if normalized_needle in normalize_text(line.text)]
    if not matches:
        return None
    return sorted(matches, key=lambda item: (item.y, item.x))[0].x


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


def parse_payable_total(lines: list[OCRLine]) -> Decimal | None:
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
        return nearest_numeric(lines, row_y=subtotal_y, target_x=amount_x)
    return None


def is_summary_bill(lines: list[OCRLine]) -> bool:
    detail_labels = [f"{short}期电能量电费" for _, short in SEGMENTS]
    return not any(find_row_y(lines, label) is not None for label in detail_labels)


def extract_bill_record(
    *,
    folder_name: str,
    folder_path: str,
    source_pdf: str,
    lines: Iterable[dict[str, float | str] | OCRLine],
) -> tuple[dict[str, str] | None, str | None]:
    ocr_lines = coerce_lines(lines)
    if is_summary_bill(ocr_lines):
        return None, "总账单/附页汇总单"

    billed_usage_x = find_header_x(ocr_lines, "计费电量")
    price_x = find_header_x(ocr_lines, "单价")
    if billed_usage_x is None or price_x is None:
        return None, "缺失表头锚点"

    total_fee = parse_payable_total(ocr_lines)
    if total_fee is None:
        return None, "缺失应结电费"

    common_addend = value_near_label(ocr_lines, label="基金及附加费", target_x=price_x)
    if common_addend is None:
        common_addend = Decimal("0")

    record: dict[str, str] = {
        "folder_name": folder_name,
        "folder_path": folder_path,
        "provider": "csg",
        "month": month_from_source_pdf(source_pdf),
        "source_pdf": source_pdf,
        "total_fee": decimal_to_str(total_fee),
    }
    total_quantity = Decimal("0")

    for output_prefix, short_label in SEGMENTS:
        quantity = value_near_label(
            ocr_lines,
            label=f"{short_label}期电能量电费",
            target_x=billed_usage_x,
        )
        energy_price = value_near_label(
            ocr_lines,
            label=f"{short_label}期电能量电费",
            target_x=price_x,
        )
        transmission_price = value_near_label(
            ocr_lines,
            label=f"{short_label}期输配电费",
            target_x=price_x,
        )
        line_loss_price = (
            value_near_label(
                ocr_lines,
                label=f"{short_label}期线损电费",
                target_x=price_x,
            )
            or value_near_label(
                ocr_lines,
                label=f"线损单价({short_label})",
                target_x=price_x,
            )
            or Decimal("0")
        )
        system_price = (
            value_near_label(
                ocr_lines,
                label=f"系统运行费({short_label})",
                target_x=price_x,
            )
            or Decimal("0")
        )

        if quantity is None and output_prefix == "深谷":
            quantity = Decimal("0")
        if quantity is None:
            return None, f"缺失{output_prefix}计费电量"
        if energy_price is None:
            energy_price = Decimal("0")
        if transmission_price is None:
            transmission_price = Decimal("0")

        if quantity == 0:
            merged_price = Decimal("0")
        else:
            merged_price = energy_price + transmission_price + line_loss_price + system_price + common_addend

        total_quantity += quantity
        record[f"{output_prefix}电量"] = decimal_to_str(quantity)
        record[f"{output_prefix}电价"] = decimal_to_str(merged_price, places=6)

    record["total_quantity"] = decimal_to_str(total_quantity)
    return record, None


def build_ocr_engine():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def render_ocr_lines(pdf_path: Path, scale: float, ocr_engine) -> list[OCRLine]:
    import pypdfium2 as pdfium

    document = pdfium.PdfDocument(str(pdf_path))
    page = document[0]
    image = page.render(scale=scale).to_pil()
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
    lines: list[OCRLine],
    record: dict[str, str] | None,
    reason: str | None,
) -> None:
    if debug_dir is None:
        return
    debug_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "source_pdf": pdf_path.name,
        "status": "ok" if reason is None else "skipped",
        "reason": reason,
        "record": record,
        "ocr_lines": [
            {"text": line.text, "x": round(line.x, 3), "y": round(line.y, 3)}
            for line in lines
        ],
    }
    (debug_dir / f"{pdf_path.stem}.json").write_text(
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


def main() -> None:
    args = parse_args()
    manifest_rows = read_manifest(Path(args.manifest))
    debug_dir = Path(args.debug_dir) if args.debug_dir else None
    raw_output_path = Path(args.raw_output).expanduser().resolve()
    ocr_engine = build_ocr_engine()

    raw_rows: list[dict[str, str]] = []
    skipped_rows: list[dict[str, str]] = []
    raw_columns = [
        "folder_name",
        "folder_path",
        "provider",
        "month",
        "source_pdf",
        "total_fee",
        "total_quantity",
    ] + [item for segment, _ in SEGMENTS for item in (f"{segment}电量", f"{segment}电价")]
    skipped_columns = ["folder_name", "folder_path", "source_pdf", "reason"]

    for package in manifest_rows:
        folder_name = package["folder_name"]
        folder_path = Path(package["folder_path"])
        for pdf_path in sorted(folder_path.glob("*.pdf")):
            ocr_lines = render_ocr_lines(pdf_path, scale=args.scale, ocr_engine=ocr_engine)
            record, reason = extract_bill_record(
                folder_name=folder_name,
                folder_path=str(folder_path),
                source_pdf=pdf_path.name,
                lines=ocr_lines,
            )
            write_debug_payload(
                debug_dir=debug_dir,
                pdf_path=pdf_path,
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
                        "source_pdf": pdf_path.name,
                        "reason": reason,
                    }
                )

    write_csv(raw_output_path, raw_columns, raw_rows)
    write_csv(Path(args.skipped_output), skipped_columns, skipped_rows)


if __name__ == "__main__":
    main()
