# Examples

## Basic Workbook Flow

```bash
python3 /Users/vamlevord/.codex/skills/price-application/scripts/extract_report_fields.py \
  --report /Users/Shared/share/横琴华通金融租赁有限公司光伏电站尽调、合规、审查-贵阳地铁3号线项目（东风&洛湾7.3MW）.xlsx \
  --pretty > /tmp/guiyang.json
```

If `missing_fields` is non-empty, collect the runtime metadata and rerun with a sidecar file:

```json
{
  "committee_session": "2025年第59次会议",
  "minutes_no": "[2025]245号",
  "issue_date": "2025年12月25日",
  "portfolio_cutoff_date": "2025年12月29日",
  "portfolio_amount": "18.88亿元",
  "portfolio_weighted_tax_xirr": "6.47%",
  "reference_or_challenge_rate": "7.1%",
  "pricing_policy_year": "2024"
}
```

```bash
python3 /Users/vamlevord/.codex/skills/price-application/scripts/extract_report_fields.py \
  --report /Users/Shared/share/横琴华通金融租赁有限公司光伏电站尽调、合规、审查-贵阳地铁3号线项目（东风&洛湾7.3MW）.xlsx \
  --metadata /tmp/guiyang-metadata.json \
  --pretty > /tmp/guiyang.json

python3 /Users/vamlevord/.codex/skills/price-application/scripts/render_price_email.py \
  --input /tmp/guiyang.json \
  --output-dir /tmp/guiyang-mail
```

## Basic Word Flow

```bash
python3 /Users/vamlevord/.codex/skills/price-application/scripts/extract_report_fields.py \
  --report /Users/Shared/share/尽调报告-揭阳惠来-final-2.docx \
  --metadata /tmp/huilai-metadata.yaml \
  --pretty > /tmp/huilai.json

python3 /Users/vamlevord/.codex/skills/price-application/scripts/render_price_email.py \
  --input /tmp/huilai.json \
  --output-dir /tmp/huilai-mail
```

Example YAML:

```yaml
committee_session: "2026年第 011 次会议"
minutes_no: "[2026] 038 号"
issue_date: "2026年3月27日"
portfolio_cutoff_date: "2026年3月31日"
portfolio_amount: "5.31亿元"
portfolio_weighted_tax_xirr: "6.63%"
reference_or_challenge_rate: "6.7%"
pricing_policy_year: "2026"
tax_xirr_override: "5.28%"
```

## Storage Workbook With Report Gaps

```bash
python3 /Users/vamlevord/.codex/skills/price-application/scripts/extract_report_fields.py \
  --report /Users/Shared/share/附件1：储能项目调审报告-株洲蓉能.xlsx \
  --pretty > /tmp/zhuzhou.json

python3 /Users/vamlevord/.codex/skills/price-application/scripts/render_price_email.py \
  --input /tmp/zhuzhou.json \
  --output-dir /tmp/zhuzhou-mail
```

When a workbook is recognized as the storage workbook family but still contains placeholders or missing project facts, the extractor returns report-backed gaps such as:

```json
{
  "missing_fields": [
    {
      "name": "project_name",
      "source": "report",
      "message": "Unable to extract report-backed field 'project_name' from the DD report."
    }
  ]
}
```

In that case, do not ask the user for runtime pricing metadata yet. First tell them the report itself is incomplete and point them to `evidence.json`.

## Conversation Reply Contract

When the mail renders successfully, the assistant should reply with:

1. The full email body text inline in the conversation.
2. A compact `Evidence` or `Reference` section that cites the key snippets backing the major facts, for example `4.租金计划表 E2`, `4.租金计划表 M32`, or a DOCX paragraph clue.
3. The artifact paths only as supporting detail, not as a replacement for the actual mail text.

## Missing-Field Flow

If the extractor output includes:

```json
{
  "missing_fields": [
    {
      "name": "committee_session",
      "source": "user",
      "message": "Provide the committee session wording used in the approval mail."
    }
  ]
}
```

Do not render yet. If every missing entry has `source = "user"`, ask only for those runtime fields and rerun the extractor with the metadata file. If any missing entry has `source = "report"`, tell the user the report itself still lacks those fields.
