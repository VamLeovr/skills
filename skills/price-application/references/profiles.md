# Supported Profiles

## Routing

### `guiyang-pv-xlsx`

- Expected extension: `.xlsx`
- Expected workbook traits:
  - sheet `1.项目概况`
  - sheet `13.意见汇总`
  - sheet `8.屋顶业主方情况（适用分布式）`
- Purpose: 贵阳地铁 3 号线东风 / 洛湾分布式光伏设备直租项目价格审批邮件

### `storage-workbook-xlsx`

- Expected extension: `.xlsx`
- Expected workbook traits:
  - sheet `说明`
  - sheet `1.项目概况`
  - sheet `4.租金计划表`
  - sheet `8.用电业主方情况`
  - sheet `11.意见汇总`
  - cell `说明!A2` contains `储能项目`
- Purpose: workbook-style 储能调审报告；当报告已完整填写时可渲染储能价格审批邮件，当报告仍是半模板状态时返回结构化报缺

### `huilai-storage-docx`

- Expected extension: `.docx`
- Expected content markers:
  - `蔚能（惠来）储能科技有限公司`
  - `惠来200MW/400MWh`
  - `广州市哲明惠科技有限责任公司`
- Purpose: 惠来集中共享储能电站直租项目价格审批邮件

## Field Ownership

### Extract from the report

- `project_profile`
- `report_format`
- `project_name`
- `lessee`
- `epc`
- `lease_amount`
- `lease_term`
- `annual_rate`
- `prepayment`
- `residual_value`
- `tax_xirr`
- `funds_use`
- `highlights`
- `counterparties`
- `guarantee_measures`
- `conclusion`
- `evidence`

### Runtime-only user metadata

- `committee_session`
- `minutes_no`
- `issue_date`
- `portfolio_cutoff_date`
- `portfolio_amount`
- `portfolio_weighted_tax_xirr`
- `reference_or_challenge_rate`
- `pricing_policy_year`
- `addressee`

### Explicit user overrides

Use only when the user provides them. Typical examples:

- `tax_xirr_override`
- `project_name_override`
- `project_name_bracket_override`

Overrides exist to handle cases where the DD report still shows an earlier wording but the final pricing approval mail uses the latest internal口径.

## Failure Behavior

- Unsupported extension: exit non-zero and explain that only `.xlsx` and `.docx` are supported.
- Unknown family within a supported extension: exit non-zero and explain that the family is not implemented.
- Missing runtime-only metadata: emit `missing_fields` entries with `source = "user"`.
- Missing report-backed fields in a recognized profile: emit `missing_fields` entries with `source = "report"` and stop the render step.
- Rendering with unresolved placeholders: fail loudly and print the unresolved keys.

## Evidence Format

### Workbook evidence

Each field stores one or more entries like:

```json
{
  "source_type": "xlsx",
  "sheet": "1.项目概况",
  "cell": "B10",
  "snippet": "用于支付贵阳轨道交通3号线东风车辆段4.37MW..."
}
```

### Word evidence

Each field stores one or more entries like:

```json
{
  "source_type": "docx",
  "paragraph_index": 33,
  "snippet": "我部与蔚能（惠来）储能科技有限公司..."
}
```
