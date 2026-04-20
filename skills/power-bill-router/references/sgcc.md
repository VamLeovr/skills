# State Grid Reference

Use this file only after the user confirms the bills are from 国家电网.

## Objective

Extract one structured row per usable detailed bill. Do not aggregate multiple bills in this step.

## Required Fields Per Single Bill Row

- `folder_name`
- `folder_path`
- `provider` = `sgcc`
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

If a detailed bill is missing required fields and the missing values cannot be recovered reliably, skip it and record the reason in `skipped_files.csv`.

## Skip Rules

- Skip monthly summary or total summary bills.
- Skip detailed bills with missing key rows needed for quantities or additive price computation.

## Month Extraction

- Prefer the bill's declared billing month.
- If absent, infer the month from the billing period and normalize to `YYYY-MM`.

## Total Fee

- Extract the payable bill total from the detailed bill.
- Store it directly; do not use it to reverse-calculate segment prices.

## Segment Quantity and Price Rules

Extract segment quantities from the detailed bill rows. When a segment is absent, write quantity `0` and price `0`.
Treat `深谷` as an independent fifth period. Do not merge `深谷` into `谷段`.

For each segment price, add the unit-price components listed on the bill. Do not derive a unit price by dividing amount by quantity unless the bill explicitly gives no other valid component view and the user later asks for a fallback rule.

## Output Reminder

- Do not output meter number.
- Keep one row per usable detailed bill.
- Let the aggregation script compute folder-level and global weighted averages later.
