from __future__ import annotations

import argparse
import csv
import re
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, getcontext
from pathlib import Path


getcontext().prec = 18

SEGMENTS = ["尖峰", "峰段", "平段", "谷段", "深谷"]
SUMMARY_COLUMN_SPECS = [
    ("month", "月份"),
    ("total_fee", "总电费"),
    ("total_quantity", "总电量"),
    ("尖峰电量", "尖峰电量"),
    ("尖峰电价", "尖峰电价"),
    ("峰段电量", "峰段电量"),
    ("峰段电价", "峰段电价"),
    ("平段电量", "平段电量"),
    ("平段电价", "平段电价"),
    ("谷段电量", "谷段电量"),
    ("谷段电价", "谷段电价"),
    ("深谷电量", "深谷电量"),
    ("深谷电价", "深谷电价"),
]
SUMMARY_SUM_KEYS = [
    "total_fee",
    "total_quantity",
    "尖峰电量",
    "峰段电量",
    "平段电量",
    "谷段电量",
    "深谷电量",
]
SUMMARY_WEIGHTED_PRICE_KEYS = [
    ("尖峰电价", "尖峰电量"),
    ("峰段电价", "峰段电量"),
    ("平段电价", "平段电量"),
    ("谷段电价", "谷段电量"),
    ("深谷电价", "深谷电量"),
]


@dataclass(frozen=True)
class BillRow:
    folder_name: str
    folder_path: str
    provider: str
    month: str
    source_pdf: str
    total_fee: Decimal
    segment_quantities: dict[str, Decimal]
    segment_prices: dict[str, Decimal]


def parse_decimal(value: str) -> Decimal:
    cleaned = value.strip()
    if cleaned == "":
        return Decimal("0")
    try:
        return Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid decimal value: {value}") from exc


def normalize_month(value: str) -> str:
    cleaned = value.strip()
    if cleaned.startswith("'"):
        cleaned = cleaned[1:]
    return cleaned


def render_csv_month(value: str) -> str:
    return f"'{normalize_month(value)}"


def decimal_to_str(value: Decimal, places: int | None = None) -> str:
    quantized = value
    if places is not None:
        quantized = value.quantize(Decimal(10) ** -places)
    rendered = format(quantized, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return rendered or "0"


def total_quantity(segment_quantities: dict[str, Decimal]) -> Decimal:
    return sum((segment_quantities[segment] for segment in SEGMENTS), Decimal("0"))


def safe_slug(text: str) -> str:
    slug = re.sub(r"[^\w.-]+", "-", text.strip(), flags=re.UNICODE).strip("-")
    return slug or "folder"


def output_folder_names(rows: list[BillRow]) -> dict[tuple[str, str], str]:
    grouped: dict[str, set[tuple[str, str]]] = defaultdict(set)
    for row in rows:
        key = (row.folder_name, row.folder_path)
        grouped[safe_slug(row.folder_name)].add(key)

    result: dict[tuple[str, str], str] = {}
    for base_slug, keys in grouped.items():
        sorted_keys = sorted(keys)
        if len(sorted_keys) == 1:
            result[sorted_keys[0]] = base_slug
            continue
        for index, key in enumerate(sorted_keys, start=1):
            result[key] = f"{base_slug}-{index}"
    return result


def read_raw_rows(raw_path: Path) -> list[BillRow]:
    rows: list[BillRow] = []
    with raw_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        for record in reader:
            rows.append(
                BillRow(
                    folder_name=record["folder_name"],
                    folder_path=record["folder_path"],
                    provider=record["provider"],
                    month=normalize_month(record["month"]),
                    source_pdf=record["source_pdf"],
                    total_fee=parse_decimal(record["total_fee"]),
                    segment_quantities={
                        segment: parse_decimal(record[f"{segment}电量"]) for segment in SEGMENTS
                    },
                    segment_prices={
                        segment: parse_decimal(record[f"{segment}电价"]) for segment in SEGMENTS
                    },
                )
            )
    return rows


def read_skipped_rows(skipped_path: Path) -> list[dict[str, str]]:
    if not skipped_path.exists():
        return []
    with skipped_path.open(newline="", encoding="utf-8") as handle:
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


def build_summary_formula_row(row_count: int) -> dict[str, str]:
    total_row = {key: "" for key, _label in SUMMARY_COLUMN_SPECS}
    total_row["month"] = "合计"

    if row_count <= 0:
        for key in SUMMARY_SUM_KEYS:
            total_row[key] = "0"
        for price_key, _quantity_key in SUMMARY_WEIGHTED_PRICE_KEYS:
            total_row[price_key] = "0"
        return total_row

    data_start = 2
    data_end = row_count + 1
    column_map = {key: chr(ord("A") + index) for index, (key, _label) in enumerate(SUMMARY_COLUMN_SPECS)}

    for key in SUMMARY_SUM_KEYS:
        column = column_map[key]
        total_row[key] = f"=SUM({column}{data_start}:{column}{data_end})"

    for price_key, quantity_key in SUMMARY_WEIGHTED_PRICE_KEYS:
        price_column = column_map[price_key]
        quantity_column = column_map[quantity_key]
        total_row[price_key] = (
            f"=IF(SUM({quantity_column}{data_start}:{quantity_column}{data_end})=0,0,"
            f"SUMPRODUCT({quantity_column}{data_start}:{quantity_column}{data_end},"
            f"{price_column}{data_start}:{price_column}{data_end})/"
            f"SUM({quantity_column}{data_start}:{quantity_column}{data_end}))"
        )

    return total_row


def write_summary_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    display_rows = list(rows)
    display_rows.append(build_summary_formula_row(len(rows)))

    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow([label for _key, label in SUMMARY_COLUMN_SPECS])
        for row in display_rows:
            rendered: list[str] = []
            for key, _label in SUMMARY_COLUMN_SPECS:
                value = row.get(key, "")
                if key == "month" and value and value != "合计":
                    value = render_csv_month(value)
                rendered.append(value)
            writer.writerow(rendered)


def aggregate_month(rows: list[BillRow]) -> dict[str, str]:
    total_fee = sum((row.total_fee for row in rows), Decimal("0"))
    merged_quantities = {
        segment: sum((row.segment_quantities[segment] for row in rows), Decimal("0"))
        for segment in SEGMENTS
    }
    record: dict[str, str] = {
        "month": rows[0].month,
        "total_fee": decimal_to_str(total_fee),
        "total_quantity": decimal_to_str(total_quantity(merged_quantities)),
    }
    for segment in SEGMENTS:
        quantity_sum = merged_quantities[segment]
        weighted_total = sum(
            (row.segment_quantities[segment] * row.segment_prices[segment] for row in rows),
            Decimal("0"),
        )
        merged_price = Decimal("0")
        if quantity_sum != 0:
            merged_price = weighted_total / quantity_sum
        record[f"{segment}电量"] = decimal_to_str(quantity_sum)
        record[f"{segment}电价"] = decimal_to_str(merged_price, places=6)
    return record


def group_rows_by_folder_and_month(rows: list[BillRow]) -> dict[tuple[str, str], dict[str, list[BillRow]]]:
    grouped: dict[tuple[str, str], dict[str, list[BillRow]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        grouped[(row.folder_name, row.folder_path)][row.month].append(row)
    return grouped


def write_folder_outputs(
    rows: list[BillRow],
    skipped_rows: list[dict[str, str]],
    output_dir: Path,
) -> list[dict[str, str]]:
    folder_mapping = output_folder_names(rows)
    grouped = group_rows_by_folder_and_month(rows)
    manifest_rows: list[dict[str, str]] = []

    raw_columns = [
        "folder_name",
        "folder_path",
        "provider",
        "month",
        "source_pdf",
        "total_fee",
        "total_quantity",
    ] + [item for segment in SEGMENTS for item in (f"{segment}电量", f"{segment}电价")]
    trace_columns = raw_columns
    skipped_columns = ["folder_name", "folder_path", "source_pdf", "reason"]

    for key, months in sorted(grouped.items()):
        folder_name, folder_path = key
        folder_slug = folder_mapping[key]
        folder_out = output_dir / folder_slug
        folder_rows = sorted(
            [row for month_rows in months.values() for row in month_rows],
            key=lambda row: (row.month, row.source_pdf),
        )

        raw_output = [
            {
                "folder_name": row.folder_name,
                "folder_path": row.folder_path,
                "provider": row.provider,
                "month": row.month,
                "source_pdf": row.source_pdf,
                "total_fee": decimal_to_str(row.total_fee),
                "total_quantity": decimal_to_str(total_quantity(row.segment_quantities)),
                **{
                    f"{segment}电量": decimal_to_str(row.segment_quantities[segment])
                    for segment in SEGMENTS
                },
                **{
                    f"{segment}电价": decimal_to_str(row.segment_prices[segment], places=6)
                    for segment in SEGMENTS
                },
            }
            for row in folder_rows
        ]
        monthly_output = [
            aggregate_month(sorted(month_rows, key=lambda row: row.source_pdf))
            for _, month_rows in sorted(months.items())
        ]
        skipped_output = [
            row for row in skipped_rows if row["folder_name"] == folder_name and row["folder_path"] == folder_path
        ]

        write_csv(folder_out / "raw_extracted_rows.csv", raw_columns, raw_output)
        write_summary_csv(folder_out / "monthly_table.csv", monthly_output)
        write_csv(folder_out / "monthly_aggregation_trace.csv", trace_columns, raw_output)
        write_csv(folder_out / "skipped_files.csv", skipped_columns, skipped_output)

        manifest_rows.append(
            {
                "folder_name": folder_name,
                "folder_path": folder_path,
                "output_folder": folder_slug,
                "source_bill_count": str(len(folder_rows)),
                "skipped_bill_count": str(len(skipped_output)),
            }
        )

    return manifest_rows


def write_master_outputs(rows: list[BillRow], output_dir: Path) -> None:
    grouped: dict[str, list[BillRow]] = defaultdict(list)
    for row in rows:
        grouped[row.month].append(row)

    summary_rows = [
        aggregate_month(sorted(month_rows, key=lambda row: (row.folder_name, row.source_pdf)))
        for _, month_rows in sorted(grouped.items())
    ]

    trace_rows = []
    for month, month_rows in sorted(grouped.items()):
        folder_groups: dict[tuple[str, str], list[BillRow]] = defaultdict(list)
        for row in month_rows:
            folder_groups[(row.folder_name, row.folder_path)].append(row)
        for (folder_name, folder_path), folder_rows in sorted(folder_groups.items()):
            aggregated = aggregate_month(folder_rows)
            trace_rows.append(
                {
                    "month": month,
                    "folder_name": folder_name,
                    "folder_path": folder_path,
                    "source_bill_count": str(len(folder_rows)),
                    **aggregated,
                }
            )

    write_summary_csv(output_dir / "master_summary.csv", summary_rows)
    write_csv(
        output_dir / "master_aggregation_trace.csv",
        ["month", "folder_name", "folder_path", "source_bill_count", "total_fee", "total_quantity"]
        + [item for segment in SEGMENTS for item in (f"{segment}电量", f"{segment}电价")],
        trace_rows,
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Aggregate extracted power-bill rows into CSV outputs.")
    parser.add_argument("--raw", required=True, help="Path to raw extracted rows CSV")
    parser.add_argument("--skipped", required=True, help="Path to skipped rows CSV")
    parser.add_argument("--output-dir", required=True, help="Directory for aggregated CSV outputs")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    raw_path = Path(args.raw)
    skipped_path = Path(args.skipped)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    rows = read_raw_rows(raw_path)
    skipped_rows = read_skipped_rows(skipped_path)
    manifest_rows = write_folder_outputs(rows, skipped_rows, output_dir)
    write_master_outputs(rows, output_dir)
    write_csv(
        output_dir / "manifest.csv",
        ["folder_name", "folder_path", "output_folder", "source_bill_count", "skipped_bill_count"],
        manifest_rows,
    )


if __name__ == "__main__":
    main()
