---
name: power-bill-router
description: Use when the user provides a folder path, subfolder tree, or PDF set of Chinese electricity bills from State Grid or China Southern Power Grid and wants structured extraction, monthly summaries, CSV outputs, or electricity-bill data entry tables, even if they only mention 电费单, 电费结算单, 电费录入, 国网, 南网, or monthly rollups.
---

# Power Bill Router

Process Chinese electricity bill packages with one unified entrypoint. Keep the top-level skill thin: route by provider, split work by leaf folder, let deterministic scripts handle CSV aggregation, and export a reviewable workbook with a warning sheet.

## When to Use

- The user gives a root path, folder path, or one or more PDFs for 国网 or 南网 electricity bills.
- The user wants 电费录入表, 月度汇总, CSV 导出, or batch processing across many folders.
- The user wants one table per folder and a final cross-folder monthly summary.

## Workflow

1. If the provider is already stated, use it.
2. If the provider is unclear, ask one short question:
   - `这是国家电网还是南方电网账单？如果不确定，我再抽样识别。`
3. Expand the input into leaf folders with direct PDF children:

```bash
python3 ~/.codex/skills/power-bill-router/scripts/scan_packages.py "<input-path>" --output "<workdir>/manifest.csv"
```

4. Treat each leaf folder as one billing object. Never mix folders during extraction.
5. Read only the relevant provider reference:
   - South Grid: [references/csg.md](references/csg.md)
   - State Grid: [references/sgcc.md](references/sgcc.md)
6. For South Grid packages, run the formal extractor script against the manifest to produce raw and skipped CSVs. The extractor must process every page of every PDF; one skipped page must not cause the whole PDF to be skipped.

```bash
python3 ~/.codex/skills/power-bill-router/scripts/extract_csg.py \
  --manifest "<workdir>/manifest.csv" \
  --raw-output "<workdir>/raw_extracted_rows.csv" \
  --skipped-output "<workdir>/skipped_files.csv"
```

7. For State Grid packages, use the provider-specific extractor that follows `references/sgcc.md`.
8. Aggregate with the deterministic script:

```bash
python3 ~/.codex/skills/power-bill-router/scripts/aggregate_csv.py \
  --raw "<workdir>/raw_extracted_rows.csv" \
  --skipped "<workdir>/skipped_files.csv" \
  --output-dir "<workdir>/outputs"
```

9. Export the workbook after CSV aggregation:

```bash
python3 ~/.codex/skills/power-bill-router/scripts/export_summary_workbook.py \
  --input-dir "<workdir>/outputs" \
  --output "<workdir>/outputs/电费汇总.xlsx"
```

10. Before delivery, inspect the workbook `预警` sheet. If any row has `字段=月份缺失`, name the missing month and source file in the final response.
11. After the outputs are ready, ask one short question:
   - `整理已完成。是否要共享到 Windows 中？`
12. Interpret `共享到 Windows` as copying or exporting the deliverables to the mounted SMB share `smb://100.125.15.21/share`, which appears on macOS as `/Volumes/share`, unless the user says otherwise.
13. If `/Volumes/share` is not mounted, tell the user that the Windows share is unavailable and ask them to connect it before attempting the copy.
14. If the outputs are already inside `/Volumes/share`, tell the user that the files are already in the Windows-synced location instead of creating a duplicate copy.

## Stability Gates

- Treat `用电类别=居民生活` as excluded data. Record the skipped page or file; do not include it in monthly or master summaries.
- Treat each PDF page as a candidate bill page. A PDF may contain a residential page and a large-industrial page for the same customer; keep the usable detailed page and skip the excluded page.
- Infer expected months from source filenames and extracted rows. If a source filename contains a month and that month has no usable extracted row for the same billing object, write `字段=月份缺失` to the workbook `预警` sheet.
- Keep warnings visible in the final workbook as the `预警` sheet. The skill must not deliver warning as a standalone CSV file.
- Before final delivery, verify the month range in `monthly_table.csv` against source filenames. Missing months require an explicit warning row and a final-response note.

## State Grid Canonicalization Rules

- For State Grid overview bills, derive the billing month from the bill period first. Use the source filename month only as fallback when the bill period cannot be recovered.
- Extract `customer_name` for every usable State Grid bill row. If a row's customer name conflicts with the billing object represented by the leaf folder, skip the row and record the mismatch.
- Treat `overview_total_quantity` as the bill's current-period quantity.
- Treat `market_cumulative_quantity` as an auxiliary field only. Keep it in raw rows and traces, but do not let it overwrite `total_quantity` during monthly aggregation.
- Within the same leaf folder and canonical month, do not sum State Grid overview bills by default. First de-duplicate obvious reprints, then choose the single best candidate row for the month unless there is explicit evidence that multiple rows represent distinct meter objects that should be aggregated.

## Output Contract

### Conversation output

- For each folder:
  - `以下是 <folder-name> 的电费录入表：`
  - A Markdown table preview of the folder-level monthly CSV, using the header order `月份 | 总电费 | 总电量 | 尖峰电量 | 尖峰电价 | 峰段电量 | 峰段电价 | 平段电量 | 平段电价 | 谷段电量 | 谷段电价 | 深谷电量 | 深谷电价`
- After all folders:
  - `以下是全局月度汇总表：`
  - A Markdown table preview of the global summary CSV, using the header order `月份 | 总电费 | 总电量 | 尖峰电量 | 尖峰电价 | 峰段电量 | 峰段电价 | 平段电量 | 平段电价 | 谷段电量 | 谷段电价 | 深谷电量 | 深谷电价`

### Filesystem output

For each folder:

- `monthly_table.csv`

Global:

- `master_summary.csv`
- `电费汇总.xlsx`

Hidden trace bundle:

- `.trace/manifest.csv`
- `.trace/master_aggregation_trace.csv`
- `.trace/<folder>/raw_extracted_rows.csv`
- `.trace/<folder>/skipped_files.csv`
- `.trace/<folder>/monthly_aggregation_trace.csv`

Workbook:

- One `总表` sheet
- One monthly sheet per billing object
- One `预警` sheet in the same workbook as the monthly tables
- Trace sheets for manifest, raw rows, skipped rows, and master trace

## Rules

- Do not output or derive meter numbers.
- Do not treat the whole root path as one extraction unit when it contains multiple leaf folders.
- Skip summary bills.
- Skip pages or bills where `用电类别` is `居民生活`.
- Skip detailed bills missing required fields.
- Put warning rows in the workbook `预警` sheet. Do not create standalone `warning.csv` files in the delivered output tree.
- Let scripts do sums and weighted averages. Do not do batch arithmetic manually in prose.
- In monthly and summary outputs, use the Chinese header row `月份 | 总电费 | 总电量 | 尖峰电量 | 尖峰电价 | 峰段电量 | 峰段电价 | 平段电量 | 平段电价 | 谷段电量 | 谷段电价 | 深谷电量 | 深谷电价`.
- In monthly and summary outputs, place `总电量` immediately to the right of `总电费`.
- `总电量 = 尖峰电量 + 峰段电量 + 平段电量 + 谷段电量 + 深谷电量`.
- Add one final data row labeled `合计` below the monthly or summary rows. `总电费`、`总电量`、`尖峰电量`、`峰段电量`、`平段电量`、`谷段电量`、`深谷电量` use direct sums. `尖峰电价`、`峰段电价`、`平段电价`、`谷段电价`、`深谷电价` use quantity-weighted averages for their matching quantity columns.
- Default to a five-period model: `尖峰 / 峰段 / 平段 / 谷段 / 深谷`. If a bill omits `深谷`, emit `深谷电量=0` and `深谷电价=0`.
- In CSV outputs, write the `month` column as spreadsheet-safe text like `'2025-01`, not as a date-looking value that Excel may auto-convert to `2025-01-01` or `Jan-25`.
- In Excel exports, write the `月份` cells as text values like `2025-01`, not as date-formatted cells.
- Final display tables do not need a `source_folder` column. Keep source information in trace CSVs instead.
- Do not assume Windows sharing is wanted. Ask after finishing the整理 and wait for user confirmation before copying or moving deliverables for Windows access.
- Do not treat the local shared-drive convention for source files as the same thing as the Windows SMB destination. `共享到 Windows` refers specifically to the mounted SMB path `/Volumes/share`.

## Notes

- This skill is CSV-first. JSON is not the primary output format.
- `extract_csg.py` can optionally emit per-PDF debug JSON via `--debug-dir` when validating OCR field mapping changes.
- For South Grid payable totals, the parser may use a second OCR pass on the page-bottom amount band when full-page OCR misses the `（小写）` amount line.
- For South Grid price assembly, any component present on the page is a required input to the matching segment price. Total-form rows like `输配电费（总）` and `上网环节线损电费（总）` apply to every segment.
- If the user asks for Excel later, generate CSV first and then export a workbook that preserves the same Chinese headers, keeps `月份` as text, and adds a `合计` row with spreadsheet formulas.
- Default to exporting Excel in the same run. The workbook is the primary review artifact when warnings are present because warnings must appear as a sheet.
- If the package mixes providers, stop and ask the user to split or explicitly confirm how to route each subtree.
- `共享到 Windows` means placing the deliverable under the mounted SMB share at `/Volumes/share` from `smb://100.125.15.21/share`.
- This Windows SMB destination is separate from the default local `共享盘` path convention used for source-file discovery.
