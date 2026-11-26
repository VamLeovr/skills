---
name: invoice-renaming
description: Use when the user provides a folder path of Chinese travel reimbursement PDFs and wants them batch-renamed in place, not moved, by invoice category plus city, route, departure city, or stay date. Trigger for requests like 发票重命名, 报销整理, PDF批量改名, 滴滴/酒店/水单/地铁/通行费/机票/登机凭证/高铁归类, or when filenames should follow deterministic patterns such as `酒店-城市-mmdd` and `高铁-出发站-到达站-mmdd`.
---

# Invoice Renaming

Rename Chinese travel reimbursement PDFs in place. "分类" in this skill means filename prefixes, not new folders. Do not create category folders or extra report files. Prefer a dry run before making changes.

## When to Use

- The user gives a folder path containing travel invoices, railway tickets, hotel PDFs, boarding passes, or similar reimbursement documents.
- The user wants one-shot renaming for reimbursement prep and explicitly does not want subfolders.
- The user asks to "整理发票", "批量改名", "按类别重命名", "高铁改成出发地", or anything similar.
- If the user first asks what kinds of invoices are present, inspect the folder or run `--dry-run`, summarize the categories briefly, and then use the same script for renaming if asked.

## Quick Start

Run:

```bash
python3 ~/.codex/skills/invoice-renaming/scripts/rename_invoices.py --dry-run /path/to/folder
python3 ~/.codex/skills/invoice-renaming/scripts/rename_invoices.py /path/to/folder
```

The script scans the folder recursively for PDFs, extracts text with `PDFKit`, uses `Vision` OCR when the text layer is too thin, and renames files in place.

## Expected Behavior

- Rename in place only. Never create category folders.
- Put the category first in the filename.
- Use departure city for trip-related documents.
- Use hotel or stay city and check-in date for hotel invoices and water slips.
- For hotel-city ambiguity, use the most likely city instead of leaving the file unchanged.
- When a target filename already exists, append `-2`, `-3`, and so on.

## Naming Rules

Use these filename patterns:

- `酒店-城市-mmdd.pdf`
- `酒店-专票-城市-mmdd.pdf`
- `水单-城市-mmdd.pdf`
- `滴滴-出发城市.pdf`
- `地铁-出发城市.pdf`
- `通行费-出发城市.pdf`
- `机票-出发城市-到达城市.pdf`
- `行程单-出发城市.pdf`
- `个人登机凭证-出发城市.pdf`
- `高铁-出发站-到达站-mmdd.pdf`

Read [references/naming-rules.md](references/naming-rules.md) when the user wants the exact rule set or needs the heuristics adjusted.

## Detection Rules

- Treat `滴滴出行-行程单` as `行程单`.
- Treat railway electronic tickets as `高铁`.
- For hotel and water-slip files, prefer the actual stay city and check-in date, not the seller registration address.
- If the user says "分类", interpret that as filename-based categorization unless they explicitly ask for folder moves.

## Workflow

1. Ask for the folder path if it is not already provided.
2. Run the script with `--dry-run` first.
3. Review the proposed renames in terminal output.
4. If the user already approved the naming rules and wants speed, proceed to the non-dry-run command after the quick preview.
5. Run the same command without `--dry-run` to apply changes.

## Notes

- This skill does not generate a standalone report file.
- The terminal summary is the only output besides the rename operation itself.
- If a file type or place cannot be determined, the script skips that file rather than forcing a bad rename.
- Keep the response short. The value of this skill is the rename result, not a long report.
