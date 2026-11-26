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
    source_page: str
    customer_name: str
    total_fee_raw: str
    total_quantity_raw: str
    market_cumulative_quantity_raw: str
    segment_quantities_raw: dict[str, str]
    segment_prices_raw: dict[str, str]
    total_only: bool
    row_status: str
    missing_fields: str
    invalid_fields: str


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


def parse_optional_decimal(value: str) -> Decimal | None:
    cleaned = value.strip()
    if cleaned in {"", "-"}:
        return None
    return parse_decimal(cleaned)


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
            total_only = all(record[f"{segment}电量"].strip() in {"", "-"} for segment in SEGMENTS)
            rows.append(
                BillRow(
                    folder_name=record["folder_name"],
                    folder_path=record["folder_path"],
                    provider=record["provider"],
                    month=normalize_month(record["month"]),
                    source_pdf=record["source_pdf"],
                    source_page=record.get("source_page", ""),
                    customer_name=record.get("customer_name", "").strip(),
                    total_fee_raw=record["total_fee"],
                    total_quantity_raw=record["total_quantity"],
                    market_cumulative_quantity_raw=record.get("market_cumulative_quantity", ""),
                    segment_quantities_raw={
                        segment: record[f"{segment}电量"] for segment in SEGMENTS
                    },
                    segment_prices_raw={
                        segment: record[f"{segment}电价"] for segment in SEGMENTS
                    },
                    total_only=total_only,
                    row_status=record.get("row_status", "complete"),
                    missing_fields=record.get("missing_fields", ""),
                    invalid_fields=record.get("invalid_fields", ""),
                )
            )
    return rows


def bill_row_total_fee(row: BillRow) -> Decimal | None:
    return parse_optional_decimal(row.total_fee_raw)


def bill_row_total_quantity(row: BillRow) -> Decimal | None:
    return parse_optional_decimal(row.total_quantity_raw)


def bill_row_market_cumulative_quantity(row: BillRow) -> Decimal | None:
    return parse_optional_decimal(row.market_cumulative_quantity_raw)


def bill_row_segment_quantity(row: BillRow, segment: str) -> Decimal | None:
    return parse_optional_decimal(row.segment_quantities_raw[segment])


def bill_row_segment_price(row: BillRow, segment: str) -> Decimal | None:
    return parse_optional_decimal(row.segment_prices_raw[segment])


def read_skipped_rows(skipped_path: Path) -> list[dict[str, str]]:
    if not skipped_path.exists():
        return []
    with skipped_path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def infer_month_from_source_name(source_name: str) -> str | None:
    dashed = re.search(r"(?<!\d)(20\d{2})[-_.年](\d{1,2})(?:\D|$)", source_name)
    if dashed:
        return f"{dashed.group(1)}-{int(dashed.group(2)):02d}"
    compact = re.search(r"(20\d{2})(0[1-9]|1[0-2])(?:\D|$)", source_name)
    if compact:
        return f"{compact.group(1)}-{compact.group(2)}"
    return None


def normalize_duplicate_source_name(source_name: str) -> str:
    return re.sub(r"\(\d+\)(?=\.pdf$)", "", source_name, flags=re.IGNORECASE)


def dedupe_month_rows(rows: list[BillRow]) -> list[BillRow]:
    deduped: dict[tuple[str, str, str], BillRow] = {}
    for row in rows:
        key = (
            row.folder_name,
            row.month,
            normalize_duplicate_source_name(row.source_pdf),
        )
        existing = deduped.get(key)
        if existing is None:
            deduped[key] = row
            continue
        # Prefer the canonical non-suffixed filename when both are otherwise identical.
        if "(" in existing.source_pdf and "(" not in row.source_pdf:
            deduped[key] = row
    return sorted(deduped.values(), key=lambda row: row.source_pdf)


def filter_customer_rows(rows: list[BillRow]) -> list[BillRow]:
    named_rows = [row for row in rows if row.customer_name]
    if not named_rows:
        return rows
    customer_totals: dict[str, int] = defaultdict(int)
    for row in named_rows:
        customer_totals[row.customer_name] += 1
    expected_customer = max(customer_totals.items(), key=lambda item: (item[1], item[0]))[0]
    return [row for row in rows if not row.customer_name or row.customer_name == expected_customer]


def choose_sgcc_month_row(rows: list[BillRow]) -> list[BillRow]:
    if not rows or any(row.provider != "sgcc" for row in rows):
        return rows

    def sort_key(row: BillRow) -> tuple[int, Decimal, Decimal, str]:
        market = bill_row_market_cumulative_quantity(row) or Decimal("0")
        total = bill_row_total_quantity(row) or Decimal("0")
        return (
            1 if market > 0 else 0,
            market,
            total,
            row.source_pdf,
        )

    best = max(rows, key=sort_key)
    return [best]


def rewrite_sgcc_selected_row(row: BillRow) -> BillRow:
    market = bill_row_market_cumulative_quantity(row)
    if market is None or market <= 0:
        return row
    segment_quantities = dict(row.segment_quantities_raw)
    segment_prices = dict(row.segment_prices_raw)
    non_zero_segments = [segment for segment in SEGMENTS if segment_quantities.get(segment, "").strip() not in {"", "-", "0"}]
    if len(non_zero_segments) != 1:
        return row
    segment = non_zero_segments[0]
    current_quantity = bill_row_segment_quantity(row, segment)
    current_price = bill_row_segment_price(row, segment)
    if current_quantity is None or current_price is None or current_quantity == 0:
        return row
    amount = current_quantity * current_price
    segment_quantities[segment] = decimal_to_str(market)
    segment_prices[segment] = decimal_to_str(amount / market, places=6)
    return BillRow(
        folder_name=row.folder_name,
        folder_path=row.folder_path,
        provider=row.provider,
        month=row.month,
        source_pdf=row.source_pdf,
        source_page=row.source_page,
        customer_name=row.customer_name,
        total_fee_raw=row.total_fee_raw,
        total_quantity_raw=decimal_to_str(market),
        market_cumulative_quantity_raw=row.market_cumulative_quantity_raw,
        segment_quantities_raw=segment_quantities,
        segment_prices_raw=segment_prices,
        total_only=row.total_only,
        row_status=row.row_status,
        missing_fields=row.missing_fields,
        invalid_fields=row.invalid_fields,
    )


def is_excluded_residential_row(row: dict[str, str]) -> bool:
    return "居民" in row.get("reason", "")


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
    rows = dedupe_month_rows(rows)
    rows = filter_customer_rows(rows)
    rows = choose_sgcc_month_row(rows)
    rows = [rewrite_sgcc_selected_row(row) for row in rows]
    total_fee_values = [bill_row_total_fee(row) for row in rows]
    if any(value is None for value in total_fee_values):
        total_fee_rendered = "-"
    else:
        total_fee_rendered = decimal_to_str(sum((value for value in total_fee_values if value is not None), Decimal("0")))

    if rows and all(row.total_only for row in rows):
        total_quantity_values = [bill_row_total_quantity(row) for row in rows]
        total_quantity_rendered = "-"
        if all(value is not None for value in total_quantity_values):
            total_quantity_rendered = decimal_to_str(sum((value for value in total_quantity_values if value is not None), Decimal("0")))
        record: dict[str, str] = {
            "month": rows[0].month,
            "total_fee": total_fee_rendered,
            "total_quantity": total_quantity_rendered,
        }
        for segment in SEGMENTS:
            record[f"{segment}电量"] = ""
            record[f"{segment}电价"] = ""
        return record

    quantity_values_by_segment = {
        segment: [bill_row_segment_quantity(row, segment) for row in rows]
        for segment in SEGMENTS
    }
    price_values_by_segment = {
        segment: [bill_row_segment_price(row, segment) for row in rows]
        for segment in SEGMENTS
    }

    merged_quantities: dict[str, Decimal | None] = {}
    for segment in SEGMENTS:
        if any(value is None for value in quantity_values_by_segment[segment]):
            merged_quantities[segment] = None
        else:
            merged_quantities[segment] = sum(
                (value for value in quantity_values_by_segment[segment] if value is not None),
                Decimal("0"),
            )

    record: dict[str, str] = {
        "month": rows[0].month,
        "total_fee": total_fee_rendered,
        "total_quantity": "-"
        if any(value is None for value in merged_quantities.values())
        else decimal_to_str(sum((value for value in merged_quantities.values() if value is not None), Decimal("0"))),
    }
    for segment in SEGMENTS:
        quantity_sum = merged_quantities[segment]
        quantity_values = quantity_values_by_segment[segment]
        price_values = price_values_by_segment[segment]
        if quantity_sum is None:
            record[f"{segment}电量"] = "-"
            record[f"{segment}电价"] = "-"
            continue
        if any(value is None for value in price_values):
            record[f"{segment}电量"] = decimal_to_str(quantity_sum)
            record[f"{segment}电价"] = "-"
            continue
        weighted_total = sum(
            (
                quantity * price
                for quantity, price in zip(quantity_values, price_values)
                if quantity is not None and price is not None
            ),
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
    trace_root = output_dir / ".trace"

    raw_columns = [
        "folder_name",
        "folder_path",
        "provider",
        "month",
        "source_pdf",
        "source_page",
        "customer_name",
        "total_fee",
        "total_quantity",
        "market_cumulative_quantity",
    ] + [item for segment in SEGMENTS for item in (f"{segment}电量", f"{segment}电价")] + [
        "row_status",
        "missing_fields",
        "invalid_fields",
    ]
    trace_columns = raw_columns
    skipped_columns = ["folder_name", "folder_path", "source_pdf", "source_page", "reason"]

    for key, months in sorted(grouped.items()):
        folder_name, folder_path = key
        folder_slug = folder_mapping[key]
        folder_out = output_dir / folder_slug
        folder_trace_out = trace_root / folder_slug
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
                "source_page": row.source_page,
                "customer_name": row.customer_name,
                "total_fee": row.total_fee_raw,
                "total_quantity": row.total_quantity_raw,
                "market_cumulative_quantity": row.market_cumulative_quantity_raw,
                **{f"{segment}电量": row.segment_quantities_raw[segment] for segment in SEGMENTS},
                **{f"{segment}电价": row.segment_prices_raw[segment] for segment in SEGMENTS},
                "row_status": row.row_status,
                "missing_fields": row.missing_fields,
                "invalid_fields": row.invalid_fields,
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
        write_summary_csv(folder_out / "monthly_table.csv", monthly_output)
        write_csv(folder_trace_out / "raw_extracted_rows.csv", raw_columns, raw_output)
        write_csv(folder_trace_out / "monthly_aggregation_trace.csv", trace_columns, raw_output)
        write_csv(folder_trace_out / "skipped_files.csv", skipped_columns, skipped_output)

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


def write_master_outputs(rows: list[BillRow], skipped_rows: list[dict[str, str]], output_dir: Path) -> None:
    grouped: dict[str, list[BillRow]] = defaultdict(list)
    trace_root = output_dir / ".trace"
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
        trace_root / "master_aggregation_trace.csv",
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
    write_master_outputs(rows, skipped_rows, output_dir)
    write_csv(
        output_dir / ".trace" / "manifest.csv",
        ["folder_name", "folder_path", "output_folder", "source_bill_count", "skipped_bill_count"],
        manifest_rows,
    )


if __name__ == "__main__":
    main()
