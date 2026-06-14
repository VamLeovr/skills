# External Power Bill Results

Project scan reads external electricity-bill outputs only. It does not start OCR, spawn bill workers, or run bill extraction.

## Dispatch Threshold

Use `external_power_bill` when either:

- the user provides a result directory
- the project folder already contains explicit result files such as `master_summary.csv`, `monthly_table.csv`, `电费汇总.xlsx`, `imported_summary.md`, or `source_pointer.json`

## Outputs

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
  "import_status": "ready"
}
```

## Report Rules

- State the source path, imported files, covered billing subjects, covered months, and import status.
- Quote annual electricity, annual bill amount, and weighted average price only when `import_status=ready`.
- If the import is partial, show coverage and unresolved inclusion issues.
- Do not request 12-month source bills when source files or imported results already show coverage.
- Do not output meter numbers.
