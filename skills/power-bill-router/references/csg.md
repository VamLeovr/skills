# China Southern Power Grid Reference

Use this file only after the user confirms the bills are from 中国南方电网.

## Objective

Extract one structured row per usable detailed bill. The unit of extraction is a single bill page or single bill PDF, not a month summary and not a folder summary.

## Required Fields Per Single Bill Row

- `folder_name`
- `folder_path`
- `provider` = `csg`
- `month` in `YYYY-MM`
- `source_pdf`
- `total_fee`
- `total_quantity` = `尖峰电量 + 峰段电量 + 平段电量 + 谷段电量 + 深谷电量`
- `尖峰电量`
- `尖峰电价`
- `峰段电量`
- `峰段电价`
- `平段电量`
- `平段电价`
- `谷段电量`
- `谷段电价`
- `深谷电量`
- `深谷电价`

If any required value for a detailed bill is missing and cannot be recovered reliably, skip that bill and write a row to `skipped_files.csv`.

## Skip Rules

- Skip total summary bills.
- Skip detailed bills missing required fields for fee, quantity, or price computation.

## Month Extraction

- Prefer the bill's `电费年月`.
- If absent, infer from the settlement or meter-reading period and normalize to `YYYY-MM`.

## Total Fee

- Extract `应收电费合计（小写）` or the bill's payable total.
- This value is stored directly and does not participate in the segment-price formula.

## Segment Quantity and Price Rules

For each segment, extract quantity directly from the detailed bill table. If the segment has no data, set quantity to `0`.
Treat `深谷` as an independent fifth period. Do not merge `深谷` into `谷段`.

Compute each segment price using addition from the source bill components. Do not reverse-engineer prices by division.

### Common Addend

- Use the bill's `基金及附加费单价` as the shared addend.
- If the bill does not list a separate line-loss unit price for a segment, set line-loss to `0`.

### Segment Formulas

- `尖峰电价 = 尖期电能量电费单价 + 尖期输配电费单价 + 尖期线损电费单价 + 系统运行费(尖) + 公共加数`
- `峰段电价 = 峰期电能量电费单价 + 峰期输配电费单价 + 峰期线损电费单价 + 系统运行费(峰) + 公共加数`
- `平段电价 = 平期电能量电费单价 + 平期输配电费单价 + 平期线损电费单价 + 系统运行费(平) + 公共加数`
- `谷段电价 = 谷期电能量电费单价 + 谷期输配电费单价 + 谷期线损电费单价 + 系统运行费(谷) + 公共加数`
- `深谷电价 = 深期电能量电费单价 + 深期输配电费单价 + 深期线损电费单价 + 系统运行费(深) + 公共加数`

## Output Reminder

- Do not output meter number.
- Do not aggregate multiple bills in this step.
- Keep one CSV row per usable single bill.
