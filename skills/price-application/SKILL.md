---
name: price-application
description: Extract structured fields from due-diligence reports in `.xlsx` or `.docx` format and draft Chinese pricing-application emails for the supported financing templates. Use when Codex needs to read a DD report, auto-detect workbook vs Word format, collect evidence-backed project facts, merge user-supplied meeting/pricing metadata, and return the finalized价格审批邮件全文 plus evidence references directly in the conversation.
---

# Price Application

## Overview

Use this skill when the user has a due-diligence report and wants a finished价格审批邮件 rather than a generic summary. The report is the source of truth for project facts. Meeting/session identifiers and portfolio pricing history are runtime-only fields and must come from the user.

This v1 skill supports three report families:

- `guiyang-pv-xlsx`: 贵阳地铁 3 号线分布式光伏 workbook-style DD packages
- `storage-workbook-xlsx`: 储能调审 workbook-style DD packages with sheets such as `说明` / `1.项目概况` / `4.租金计划表` / `11.意见汇总`
- `huilai-storage-docx`: 揭阳惠来集中共享储能 narrative Word reports

## Workflow

1. Confirm the report path and keep the original file untouched.
2. If the user supplied structured metadata inline, write it to a temp `.json` or `.yaml` file before running the extractor.
3. Run the extractor:

```bash
python3 /Users/vamlevord/.codex/skills/price-application/scripts/extract_report_fields.py \
  --report /absolute/path/to/report.xlsx \
  --metadata /absolute/path/to/metadata.json \
  --pretty
```

4. Inspect `missing_fields` in the extractor output.
   - If it only lists runtime-only metadata such as `committee_session` or portfolio pricing fields, ask the user for those values.
   - If it lists report-backed fields with `source = "report"`, the workbook/profile was recognized but the report itself is incomplete or still contains placeholders. Do not render the mail; tell the user which report-backed fields are absent and point them to `evidence.json`.
5. Save the extractor JSON to a file, then render the email:

```bash
python3 /Users/vamlevord/.codex/skills/price-application/scripts/render_price_email.py \
  --input /absolute/path/to/extracted.json \
  --output-dir /absolute/path/to/output-dir
```

6. Read the generated artifacts and reply in the conversation itself:
   - paste the full contents of `price_approval_email.txt` directly in the reply when the mail rendered successfully
   - include an `Evidence` or `Reference` section with the key sheet/cell or paragraph clues from `evidence.json`
   - if `missing_fields.json` exists, return the missing-field checklist directly in the reply instead of only giving file paths

## Runtime Metadata

Do not invent these fields. They are expected from the user or a sidecar metadata file:

- `committee_session`
- `minutes_no`
- `issue_date`
- `portfolio_cutoff_date`
- `portfolio_amount`
- `portfolio_weighted_tax_xirr`
- `reference_or_challenge_rate`
- `pricing_policy_year`
- `addressee` (optional, defaults to `王总`)

Optional overrides are allowed only when the user explicitly provides them. This is useful when the report wording and the final approval口径 differ slightly. See [references/examples.md](references/examples.md).

## Routing Rules

- For `.xlsx`, run the workbook extractor and expect either `guiyang-pv-xlsx` or `storage-workbook-xlsx`.
- For `.docx`, run the OOXML extractor and expect the `huilai-storage-docx` profile.
- If a file extension is unsupported, stop and say that v1 only supports `.xlsx` and `.docx`.
- If the file extension is supported but the content does not match a known profile, stop and say that the report family is not yet implemented.

Read [references/profiles.md](references/profiles.md) when you need the exact routing checks, field ownership, or failure behavior.

## Output Rules

- Treat the report as the source of truth for extracted facts and snippets.
- Always keep the evidence trail. `evidence.json` is mandatory.
- Do not silently drop placeholders from a template.
- If rendering fails because required values are missing, surface the missing keys and stop.
- Keep Chinese punctuation and business tone in the rendered mail.
- Never reply with only artifact paths when the user asked for a pricing application mail. Return the full email text inline, then cite the supporting evidence or references.

## Resources

### scripts/

- [scripts/extract_report_fields.py](scripts/extract_report_fields.py): profile detection, field extraction, evidence collection, metadata merge.
- [scripts/render_price_email.py](scripts/render_price_email.py): template rendering, placeholder validation, final output emission.

### references/

- [references/profiles.md](references/profiles.md): supported profiles, extracted vs runtime-only fields, error handling.
- [references/examples.md](references/examples.md): example metadata payloads, CLI usage, and one missing-field flow.

### assets/

- [assets/guiyang-pv-price-approval.txt](assets/guiyang-pv-price-approval.txt): editable text template for the贵阳光伏审批邮件.
- [assets/huilai-storage-price-approval.txt](assets/huilai-storage-price-approval.txt): editable text template for the惠来储能审批邮件.
