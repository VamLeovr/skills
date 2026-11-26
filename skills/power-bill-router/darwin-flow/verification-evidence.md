# Verification Evidence

## Commands

```bash
/usr/bin/python3 -m unittest discover -s skills/power-bill-router/tests
/usr/bin/python3 -m py_compile \
  skills/power-bill-router/scripts/aggregate_csv.py \
  skills/power-bill-router/scripts/extract_csg.py \
  skills/power-bill-router/scripts/export_summary_workbook.py \
  skills/power-bill-router/scripts/extract_sgcc.py \
  skills/power-bill-router/scripts/scan_packages.py \
  skills/power-bill-router/scripts/runtime_health.py
scripts/link-runtime-skills.sh
```

## Results

- Unit tests: `Ran 57 tests ... OK`
- Compile check: passed
- Runtime symlink: `/Users/vamlevord/.codex/skills/power-bill-router -> /Users/vamlevord/developer/codex-skills/skills/power-bill-router`

## Workbook Smoke Test

Synthetic input:

- raw row: `jieteng`, extracted month `2025-09`
- skipped row: `0304000502092099账单202510.pdf`, `page 1`, reason `总账单/附页汇总单`

Observed warning:

```csv
folder_name,folder_path,月份,source_pdf,source_page,字段,详细说明
jieteng,/tmp/jieteng,2025-10,0304000502092099账单202510.pdf page 1 [总账单/附页汇总单],,月份缺失,源文件包含该月份，但没有可用明细进入月表；检查多页PDF、OCR识别和跳过原因。
```

Observed workbook sheets:

```text
['总表', 'jieteng月表', '预警', 'manifest', 'master_trace', 'jietengraw', 'jietengskipped']
```
