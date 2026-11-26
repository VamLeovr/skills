from __future__ import annotations

import argparse
import csv
import re
from collections import defaultdict
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter


SUMMARY_HEADERS = [
    "月份",
    "总电费",
    "总电量",
    "尖峰电量",
    "尖峰电价",
    "峰段电量",
    "峰段电价",
    "平段电量",
    "平段电价",
    "谷段电量",
    "谷段电价",
    "深谷电量",
    "深谷电价",
]
SUMMARY_SUM_COLUMNS = ("B", "C", "D", "F", "H", "J", "L")
SUMMARY_WEIGHTED_COLUMNS = {"E": "D", "G": "F", "I": "H", "K": "J", "M": "L"}
SUMMARY_NUMBER_FORMATS = {
    "B": "#,##0.00",
    "C": "#,##0.00",
    "D": "0",
    "E": "0.#######",
    "F": "0",
    "G": "0.#######",
    "H": "0",
    "I": "0.#######",
    "J": "0",
    "K": "0.#######",
    "L": "0",
    "M": "0.#######",
}
WARNING_HEADERS = ["folder_name", "folder_path", "月份", "source_pdf", "source_page", "字段", "详细说明"]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export aggregated power-bill CSV outputs into an XLSX workbook.")
    parser.add_argument("--input-dir", required=True, help="Root directory containing aggregated CSV outputs")
    parser.add_argument("--output", required=True, help="Where to write the workbook")
    return parser.parse_args()


def read_csv(path: Path) -> list[list[str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.reader(handle))


def read_dict_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def normalize_month(value: str) -> str:
    cleaned = value.strip()
    if cleaned.startswith("'"):
        cleaned = cleaned[1:]
    return cleaned


def infer_month_from_source_name(name: str) -> str | None:
    dashed = re.search(r"(?<!\d)(20\d{2})[-_.年](\d{1,2})(?:\D|$)", name)
    if dashed:
        return f"{dashed.group(1)}-{int(dashed.group(2)):02d}"
    compact = re.search(r"(20\d{2})(0[1-9]|1[0-2])(?:\D|$)", name)
    if compact:
        return f"{compact.group(1)}-{compact.group(2)}"
    return None


def is_excluded_residential_row(row: dict[str, str]) -> bool:
    return "居民生活" in row.get("reason", "")


def collect_field_warning_rows(rows: list[dict[str, str]]) -> list[dict[str, str]]:
    warning_rows: list[dict[str, str]] = []
    for row in rows:
        missing_fields = [item for item in row.get("missing_fields", "").split(",") if item]
        invalid_fields = row.get("invalid_fields", "")
        for field in missing_fields:
            warning_rows.append(
                {
                    "folder_name": row.get("folder_name", ""),
                    "folder_path": row.get("folder_path", ""),
                    "月份": normalize_month(row.get("month", "")),
                    "source_pdf": row.get("source_pdf", ""),
                    "source_page": row.get("source_page", ""),
                    "字段": field,
                    "详细说明": invalid_fields or f"缺失{field}",
                }
            )
        if invalid_fields and not missing_fields:
            warning_rows.append(
                {
                    "folder_name": row.get("folder_name", ""),
                    "folder_path": row.get("folder_path", ""),
                    "月份": normalize_month(row.get("month", "")),
                    "source_pdf": row.get("source_pdf", ""),
                    "source_page": row.get("source_page", ""),
                    "字段": "unknown",
                    "详细说明": invalid_fields,
                }
            )
    return warning_rows


def collect_missing_month_warning_rows(
    raw_rows: list[dict[str, str]],
    skipped_rows: list[dict[str, str]],
) -> list[dict[str, str]]:
    extracted_months: dict[tuple[str, str], set[str]] = defaultdict(set)
    source_months: dict[tuple[str, str], dict[str, list[dict[str, str]]]] = defaultdict(lambda: defaultdict(list))
    for row in raw_rows:
        month = normalize_month(row.get("month", ""))
        if not month:
            continue
        key = (row.get("folder_name", ""), row.get("folder_path", ""))
        extracted_months[key].add(month)
        source_months[key][month].append(
            {
                "source_pdf": row.get("source_pdf", ""),
                "source_page": row.get("source_page", ""),
                "reason": "已提取",
            }
        )

    for skipped in skipped_rows:
        if is_excluded_residential_row(skipped):
            continue
        month = infer_month_from_source_name(skipped.get("source_pdf", ""))
        if month is None:
            continue
        key = (skipped.get("folder_name", ""), skipped.get("folder_path", ""))
        source_months[key][month].append(skipped)

    warning_rows: list[dict[str, str]] = []
    for (folder_name, folder_path), months in sorted(source_months.items()):
        for month, sources in sorted(months.items()):
            if month in extracted_months[(folder_name, folder_path)]:
                continue
            source_list = "; ".join(
                dict.fromkeys(
                    f"{source.get('source_pdf', '')}"
                    + (f" {source.get('source_page', '')}" if source.get("source_page") else "")
                    + (f" [{source.get('reason', '')}]" if source.get("reason") else "")
                    for source in sources
                )
            )
            warning_rows.append(
                {
                    "folder_name": folder_name,
                    "folder_path": folder_path,
                    "月份": month,
                    "source_pdf": source_list,
                    "source_page": "",
                    "字段": "月份缺失",
                    "详细说明": "源文件包含该月份，但没有可用明细进入月表；检查多页PDF、OCR识别和跳过原因。",
                }
            )
    return warning_rows


def collect_warning_sheet_rows(input_dir: Path) -> list[list[str]]:
    raw_rows: list[dict[str, str]] = []
    skipped_rows: list[dict[str, str]] = []
    trace_root = input_dir / ".trace"
    for folder_dir in sorted(path for path in trace_root.iterdir() if path.is_dir()) if trace_root.exists() else []:
        raw_path = folder_dir / "raw_extracted_rows.csv"
        skipped_path = folder_dir / "skipped_files.csv"
        if raw_path.exists():
            raw_rows.extend(read_dict_csv(raw_path))
        if skipped_path.exists():
            skipped_rows.extend(read_dict_csv(skipped_path))

    warning_dicts = collect_field_warning_rows(raw_rows) + collect_missing_month_warning_rows(raw_rows, skipped_rows)
    return [WARNING_HEADERS] + [[row.get(header, "") for header in WARNING_HEADERS] for row in warning_dicts]


def unique_sheet_name(base_name: str, used_names: set[str]) -> str:
    candidate = base_name[:31]
    if candidate not in used_names:
        used_names.add(candidate)
        return candidate

    for index in range(2, 100):
        suffix = f"-{index}"
        candidate = f"{base_name[:31 - len(suffix)]}{suffix}"
        if candidate not in used_names:
            used_names.add(candidate)
            return candidate
    raise ValueError(f"Unable to allocate unique sheet name for {base_name}")


def auto_fit_columns(worksheet) -> None:
    for column in worksheet.columns:
        letter = get_column_letter(column[0].column)
        max_len = 0
        for cell in column:
            value = "" if cell.value is None else str(cell.value)
            max_len = max(max_len, len(value))
        worksheet.column_dimensions[letter].width = min(max(max_len + 2, 10), 18)


def convert_numeric(text: str):
    cleaned = text.strip()
    if cleaned == "":
        return ""
    if cleaned.startswith("'"):
        return cleaned[1:]
    try:
        return float(cleaned.replace(",", ""))
    except ValueError:
        return cleaned


def format_summary_sheet(worksheet) -> None:
    data_row_count = worksheet.max_row - 1
    if data_row_count <= 0:
        return

    if worksheet.cell(row=worksheet.max_row, column=1).value == "合计":
        worksheet.delete_rows(worksheet.max_row, 1)
        data_row_count -= 1

    data_start = 2
    data_end = worksheet.max_row
    total_row = data_end + 1

    worksheet.cell(row=total_row, column=1, value="合计")
    for column in SUMMARY_SUM_COLUMNS:
        worksheet[f"{column}{total_row}"] = f"=SUM({column}{data_start}:{column}{data_end})"
    for price_column, quantity_column in SUMMARY_WEIGHTED_COLUMNS.items():
        worksheet[f"{price_column}{total_row}"] = (
            f"=IF(SUM({quantity_column}{data_start}:{quantity_column}{data_end})=0,0,"
            f"SUMPRODUCT({quantity_column}{data_start}:{quantity_column}{data_end},"
            f"{price_column}{data_start}:{price_column}{data_end})/"
            f"SUM({quantity_column}{data_start}:{quantity_column}{data_end}))"
        )

    for cell in worksheet[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(horizontal="center")

    for row in range(2, worksheet.max_row + 1):
        worksheet[f"A{row}"].number_format = "@"
        for column, fmt in SUMMARY_NUMBER_FORMATS.items():
            worksheet[f"{column}{row}"].number_format = fmt

    worksheet.freeze_panes = "A2"
    auto_fit_columns(worksheet)


def write_sheet(worksheet, rows: list[list[str]], *, summary: bool) -> None:
    for row in rows:
        if summary:
            worksheet.append([convert_numeric(value) for value in row])
        else:
            worksheet.append(row)
    if summary:
        format_summary_sheet(worksheet)
    else:
        if worksheet.max_row >= 1:
            for cell in worksheet[1]:
                cell.font = Font(bold=True)
        worksheet.freeze_panes = "A2"
        auto_fit_columns(worksheet)


def main() -> None:
    args = parse_args()
    input_dir = Path(args.input_dir)
    output_path = Path(args.output)

    workbook = Workbook()
    workbook.remove(workbook.active)
    used_names: set[str] = set()

    summary_specs = [("总表", input_dir / "master_summary.csv")]
    for folder_dir in sorted(path for path in input_dir.iterdir() if path.is_dir() and not path.name.startswith("_")):
        monthly_path = folder_dir / "monthly_table.csv"
        if monthly_path.exists():
            summary_specs.append((f"{folder_dir.name}月表", monthly_path))

    for sheet_name, csv_path in summary_specs:
        worksheet = workbook.create_sheet(unique_sheet_name(sheet_name, used_names))
        write_sheet(worksheet, read_csv(csv_path), summary=True)

    warning_sheet = workbook.create_sheet(unique_sheet_name("预警", used_names))
    write_sheet(warning_sheet, collect_warning_sheet_rows(input_dir), summary=False)

    trace_root = input_dir / ".trace"
    extra_specs = [
        ("manifest", trace_root / "manifest.csv"),
        ("master_trace", trace_root / "master_aggregation_trace.csv"),
    ]
    for folder_dir in sorted(path for path in trace_root.iterdir() if path.is_dir()) if trace_root.exists() else []:
        extra_specs.extend(
            [
                (f"{folder_dir.name}raw", folder_dir / "raw_extracted_rows.csv"),
                (f"{folder_dir.name}skipped", folder_dir / "skipped_files.csv"),
            ]
        )

    for sheet_name, csv_path in extra_specs:
        if not csv_path.exists():
            continue
        worksheet = workbook.create_sheet(unique_sheet_name(sheet_name, used_names))
        write_sheet(worksheet, read_csv(csv_path), summary=False)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(output_path)


if __name__ == "__main__":
    main()
