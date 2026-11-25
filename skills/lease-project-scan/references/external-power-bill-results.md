# External Power Bill Results

Project scan reads external electricity-bill outputs only. It does not start bill OCR, spawn bill workers, or run `power-bill-router`.

## Import Trigger

Import external bill results when either:
- the user provides a `power-bill-router` output directory; or
- the project folder contains explicit result files such as `master_summary.csv`, `monthly_table.csv`, `电费汇总.xlsx`, `imported_summary.md`, or `source_pointer.json`.

## Outputs (`modules/external_power_bill/`)

```text
modules/external_power_bill/
  imported_summary.md
  imported_master_summary.csv
  imported_monthly_table.csv
  source_pointer.json
```

`source_pointer.json`:

```json
{
  "source_kind": "power-bill-router-output",
  "source_path": "",
  "files_imported": [],
  "coverage": {},
  "import_status": "ready|partial|failed"
}
```

## Report Rules

- State source path, imported files, covered billing subjects, covered months, and `import_status`.
- Quote annual electricity, annual bill amount, and weighted average price **only** when `import_status=ready`.
- If `import_status=partial`, state exact month/subject gaps before quoting partial totals.
- Do not request 12-month source bills when source files or imported results already establish coverage.
- Do not output meter numbers.
