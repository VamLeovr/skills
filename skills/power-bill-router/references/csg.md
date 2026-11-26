# China Southern Power Grid Reference

Use this file only after the user confirms the bills are from 中国南方电网.

## Objective

Extract one structured row per usable detailed bill. The unit of extraction is a single bill page. A multi-page PDF must be evaluated page by page.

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
- Skip pages where `用电类别` is `居民生活`.
- Skip detailed bills missing required fields for fee, quantity, or price computation.
- Do not skip an entire PDF only because page 1 is a summary or residential page. Continue evaluating later pages in the same PDF.
- When a PDF contains both `居民生活` and `大工业用电` pages, exclude the residential page and keep the usable large-industrial detailed page.

## Month Extraction

- Prefer the bill's `电费年月`.
- If absent, infer from the settlement or meter-reading period and normalize to `YYYY-MM`.

## Total Fee

- Extract `应收电费合计（小写）` or the bill's payable total.
- This value is stored directly and does not participate in the segment-price formula.
- Prefer a full-page payable-total anchor when OCR provides a stable text line.
- If the full-page OCR misses the payable-total line, run a second OCR pass on the page-bottom amount band:
  - top anchor: the bottom edge of the `电费信息 / 计量点电费信息` block
  - bottom anchor: the top edge of `用电状况 / 信息公告`
  - horizontal span: wide enough to include both the `（小写）` and `（大写）` lines
- In that second OCR pass, accept a payable-total candidate only when the line:
  - contains `（小写）` or `(小写)`
  - contains `元`
  - contains a money-looking numeric value
  - does not contain `=`
  - is not a numbered explanation line like `1、` / `2、` / `3、`
- Treat the label text to the left of `（小写）` as soft. OCR may misread `计量点电费` or `应收电费合计`, but the `(小写) + 金额 + 非公式行` structure is still valid.

## Segment Quantity and Price Rules

For each segment, extract quantity directly from the detailed bill table. If the segment has no data, set quantity to `0`.
Treat `深谷` as an independent fifth period. Do not merge `深谷` into `谷段`.

Compute each segment price using addition from the source bill components. Do not reverse-engineer prices by division.

### Common Addend

- Use the bill's `基金及附加费单价` as a shared addend when only a total-form row is present.
- If `输配电费` appears as `（总）`, apply that value to every segment.
- If `上网环节线损电费` appears as `（总）` or without a segment suffix, apply that value to every segment.
- If `系统运行费` appears only as a total-form row, apply that value to every segment.
- If both a segment-specific component and a total-form component exist, prefer the segment-specific component for that segment.
- If the bill does not list a component at all, treat the missing component as `0`.

### Segment Formulas

- `尖峰电价 = 尖期电能量电费单价 + 尖期输配电费单价 + 尖期线损电费单价 + 系统运行费(尖) + 公共加数`
- `峰段电价 = 峰期电能量电费单价 + 峰期输配电费单价 + 峰期线损电费单价 + 系统运行费(峰) + 公共加数`
- `平段电价 = 平期电能量电费单价 + 平期输配电费单价 + 平期线损电费单价 + 系统运行费(平) + 公共加数`
- `谷段电价 = 谷期电能量电费单价 + 谷期输配电费单价 + 谷期线损电费单价 + 系统运行费(谷) + 公共加数`
- `深谷电价 = 深期电能量电费单价 + 深期输配电费单价 + 深期线损电费单价 + 系统运行费(深) + 公共加数`

When a component appears as `（总）`, read the formulas above as:

- `时段电价 = 时段专属组件 + 全时段通用组件`

For example:

- `平段电价 = 电能电费（平） + 输配电费（总或平） + 上网环节线损电费（总或平） + 系统运行费（总或平） + 基金及附加费（总）`

If the page contains a component anywhere in the relevant bill block, that component must be included in the assembled segment price.

## Amount Sanity Gate

- Reject a bill when the extracted payable total is obviously implausible relative to the extracted segment amounts.
- Reject a bill when a formula/explanation line is captured instead of the payable total.
- Do not allow a row like `total_fee=3` to reach `raw_extracted_rows.csv` when the same page contains five-digit or six-digit line-item amounts.

## Output Reminder

- Do not output meter number.
- Do not aggregate multiple bills in this step.
- Keep one CSV row per usable single bill.
- Keep `source_page` in raw, skipped, and debug outputs so later review can verify which page entered or left the dataset.
