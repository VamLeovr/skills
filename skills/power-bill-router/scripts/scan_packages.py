from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from pathlib import Path


SUPPORTED_BILL_SUFFIXES = {".pdf", ".jpg", ".jpeg", ".png"}


@dataclass(frozen=True)
class PackageRow:
    folder_name: str
    folder_path: str
    pdf_count: int
    input_kind: str


def has_supported_bill_files(path: Path) -> bool:
    return any(
        child.is_file() and child.suffix.lower() in SUPPORTED_BILL_SUFFIXES
        for child in path.iterdir()
    )


def direct_supported_bill_count(path: Path) -> int:
    return sum(
        1
        for child in path.iterdir()
        if child.is_file() and child.suffix.lower() in SUPPORTED_BILL_SUFFIXES
    )


def discover_packages(input_path: Path) -> list[PackageRow]:
    resolved = input_path.expanduser().resolve()

    if resolved.is_file():
        if resolved.suffix.lower() not in SUPPORTED_BILL_SUFFIXES:
            raise ValueError(f"Unsupported file type: {resolved}")
        parent = resolved.parent
        return [
            PackageRow(
                folder_name=parent.name,
                folder_path=str(parent),
                pdf_count=direct_supported_bill_count(parent),
                input_kind="pdf",
            )
        ]

    if not resolved.is_dir():
        raise ValueError(f"Input path does not exist: {resolved}")

    rows: list[PackageRow] = []
    for path in sorted(resolved.rglob("*")):
        if not path.is_dir():
            continue
        if not has_supported_bill_files(path):
            continue
        rows.append(
            PackageRow(
                folder_name=path.name,
                folder_path=str(path),
                pdf_count=direct_supported_bill_count(path),
                input_kind="directory",
            )
        )

    if has_supported_bill_files(resolved):
        rows.insert(
            0,
            PackageRow(
                folder_name=resolved.name,
                folder_path=str(resolved),
                pdf_count=direct_supported_bill_count(resolved),
                input_kind="directory",
            ),
        )

    deduped: list[PackageRow] = []
    seen: set[str] = set()
    for row in rows:
        if row.folder_path in seen:
            continue
        seen.add(row.folder_path)
        deduped.append(row)
    return deduped


def write_manifest(rows: list[PackageRow], output_path: Path) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["folder_name", "folder_path", "pdf_count", "input_kind"],
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "folder_name": row.folder_name,
                    "folder_path": row.folder_path,
                    "pdf_count": row.pdf_count,
                    "input_kind": row.input_kind,
                }
            )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Discover leaf bill folders with direct supported bill files."
    )
    parser.add_argument("input_path", help="Root folder path, leaf folder path, or supported bill path")
    parser.add_argument("--output", required=True, help="Where to write the manifest CSV")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    rows = discover_packages(Path(args.input_path))
    write_manifest(rows, Path(args.output))


if __name__ == "__main__":
    main()
