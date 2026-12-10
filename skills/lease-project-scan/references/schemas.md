# Schemas (v3)

All JSON files use `UTF-8` (`ensure_ascii=False, indent=2`); all CSV files use `utf-8-sig`.

## 1. `file_manifest.json` (`lps_manifest.v3`)

Written by `scripts/doc_tool.py probe` and updated by `mark-read`.

```json
{
  "schema_version": "lps_manifest.v3",
  "scope": {
    "kind": "dir|subproject|file",
    "input_realpath": "",
    "base": "",
    "slug": ""
  },
  "capabilities": {
    "openpyxl": true,
    "xlrd": true,
    "docx": true,
    "pypdfium2": true,
    "numpy": true,
    "scipy": true,
    "pdftotext": true,
    "vision_ocr": true,
    "rapidocr": false,
    "ocr": true
  },
  "multi_project_detected": false,
  "subprojects": [],
  "archives": [],
  "duplicate_groups": [],
  "files": [
    {
      "source_file": "rel/path/to/file.pdf",
      "ext": ".pdf",
      "size_bytes": 0,
      "sha256": "",
      "provenance": "source|prior_derived",
      "shared": false,
      "shared_with": [],
      "status": "readable|unread_no_converter|error",
      "page_count": 0,
      "low_text_pages": [],
      "read_pages": []
    }
  ],
  "run": {
    "mode": "quick_takeaway|standard|deep",
    "planned_modules": [],
    "executed_modules": {},
    "skipped_reason": "",
    "visual_page_budget": 150,
    "coverage": {
      "total_files": 0,
      "readable_files": 0,
      "unread_files": 0,
      "total_pdf_pages": 0,
      "read_pages": 0,
      "low_text_pages_total": 0,
      "unread_low_text_pages_count": 0,
      "unread_low_text_pages": [{"source_file": "...", "pages": []}]
    }
  }
}
```

- `manifest_summary.md`: Agent-first reading digest generated alongside `file_manifest.json`, strictly `<= 150` lines, grouping files by subfolder, compressing consecutive pages (`p.1-3, 18`), and highlighting duplicates, archives, `prior_derived`, unread files, multi-project splits, and visual page budget.

## 2. Minimal 6-Column CSVs (`utf-8-sig`)

### `evidence_index.csv`

```text
id,source_type,source_file,locator,claim,retrieved_at
```

- `id`: `F-001` (project fact) or `E-001` (external/policy/engine fact).
- `source_type`: `local`, `web`, `engine`.
- `source_file`: relative path matching `file_manifest.json` (never a `prior_derived` file!) or official URL/engine artifact.
- `locator`: PDF page (`p.12`), Excel `Sheet!Cell`, or section/clause.
- `retrieved_at`: ISO timestamp/date (mandatory for `web` policy sources).

### `risk_register.csv`

```text
risk_id,priority,category,fact_and_impact,action,evidence_ids
```

- `priority`: `P0`, `P1`, `P2`.
- `evidence_ids`: `;`-separated IDs only (e.g. `F-001;E-003`; commas or `、` fail lint).

## 3. Engine JSON, Anchors & `.table.md` Contract

Every deterministic engine (`grid_access_c1.py`, `spot_price_backtest.py`, `workbook_audit.py`) emits a primary JSON artifact containing:

```json
{
  "engine": "c1|spot_backtest|workbook_audit",
  "table_file": "c1.table.md|spot.table.md|workbook.table.md",
  "anchors": [
    {
      "key": "summer_peak_discharge_util_pct",
      "value": 233.74,
      "unit": "%",
      "decimals": 2,
      "display": "233.74%",
      "section_id": "grid_access",
      "prose": true
    }
  ]
}
```

- **Engine outputs**:
  - `modules/grid_access/`: `c1_results.json`, `c1_scenario_matrix.csv`, `c1.table.md`, `c1_summary.md`.
  - `modules/spot_backtest/`: `backtest_summary.json`, `daily_dispatch_schedule.csv`, `spot.table.md`.
  - `modules/feasibility/`: `workbook_audit.json`, `formula_ledger.csv`, `workbook_audit.md`, `workbook.table.md`.
- **Table Embedding**: `.table.md` wraps its Markdown table in `<!-- engine:<engine> -->...<!-- /engine -->`. Copy it verbatim into `重点核验报告.md`. `report_lint.py` checks exact numeric multiset equality inside `<!-- engine:... -->` and verifies every `prose: true` anchor appears in report prose within `0.5 * 10^(-decimals)` tolerance with matching sign and unit.

## 4. `lint_report.json`

Produced by `scripts/report_lint.py`:

```json
{
  "report": "重点核验报告.md",
  "passed": true,
  "exit_code": 0,
  "hard_blocks": [],
  "soft_warnings": [],
  "stats": {
    "anchors_cited": 0,
    "anchors_defined": 0,
    "engines_checked": []
  }
}
```

- **6 Hard Blocks (exit 2)**:
  1. `evidence_anchor_integrity`: broken/uncompiled anchors, bare `[[F-001]]` double brackets, unescaped `|` in table citations or invalid `\|` in prose, broken Obsidian `^pNN`/`^tNN` backlinks, `prior_derived` cited in `evidence_index.csv`, or non-`;` separator in `risk_register.csv`.
  2. `status_header_consistency`: missing header fields, or `报告阶段：final` while any module is `partial`/`failed`/`blocked` (except `out_of_scope_single_file`).
  3. `raw_json_leak`: raw JSON object literal outside fenced/inline code.
  4. `heading_hierarchy`: more than one `# ` H1 heading outside code fences.
  5. `math_escape_and_tilde`: corrupted LaTeX control chars (`\x09ext{`, `\x0crac{`, bare `$ext{`) or unescaped prose range `~` between numbers/units.
  6. `engine_value_anchor_audit`: missing `<!-- engine:<name> -->` block, table numeric multiset mismatch, or missing `prose: true` anchor.
- **2 Soft Warnings (exit 0)**:
  1. `unread_scan_negative_claim`: unqualified absence claim when `unread_low_text_pages` > 0.
  2. `empty_table_cells_or_placeholders`: 2+ consecutive empty table cells or `TBD`/`TODO`/`None`/`null`/`未形成`/`待补充`.
