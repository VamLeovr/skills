# Grid Storage Evidence Audit

用途：从 `grid-storage-quant-evidence.csv` 派生，用于审阅 v2 schema 覆盖率、来源分布和冲突标记。

## Source Coverage

| source_type | rows |
| :--- | ---: |
| pdf_training | 61 |
| xls_benchmark | 304 |

## Domain Coverage

| evidence_domain | rows |
| :--- | ---: |
| market_signal | 22 |
| policy_transition | 3 |
| province_practice | 335 |
| technical_performance | 5 |

## XLS 覆盖率

- 省份数：19
- 指标数：16
- XLS evidence rows：304
- 覆盖省份：吉林, 四川, 宁夏, 安徽, 山东, 山西, 广东, 广西, 江西, 河北, 河南, 浙江, 甘肃, 福建, 蒙东, 蒙西, 辽宁, 陕西, 黑龙江

## source_conflict

| evidence_id | province | source_type | metric | source_anchor | value_raw |
| :--- | :--- | :--- | :--- | :--- | :--- |
| GS-P069-001 | 山西 | pdf_training | capacity_compensation_100mw_200mwh | page 69 | 600 |
| GS-P070-002 | 山西 | pdf_training | irr | page 70 | 19.3 |
| GS-P070-SX-002 | 山西 | pdf_training | primary_frequency_wan | page 70 | 367 |
| GS-P070-SX-004 | 山西 | pdf_training | reserve_or_other_aux_wan | page 70 | 128 |
| GS-P070-SX-003 | 山西 | pdf_training | secondary_frequency_wan | page 70 | 2194 |
| GS-P070-SX-001 | 山西 | pdf_training | spot_revenue_wan | page 70 | 1788 |
| GS-P070-001 | 山西 | pdf_training | total_revenue | page 70 | 4978 |
| GS-XLS-R010-山西-spot_revenue_wan | 山西 | xls_benchmark | spot_revenue_wan | Sheet1 row 10 column 山西 | 784 |
| GS-XLS-R011-山西-primary_frequency_wan | 山西 | xls_benchmark | primary_frequency_wan | Sheet1 row 11 column 山西 | 1500 |
| GS-XLS-R012-山西-secondary_frequency_wan | 山西 | xls_benchmark | secondary_frequency_wan | Sheet1 row 12 column 山西 | 2000 |
| GS-XLS-R004-山西-annual_revenue_wan | 山西 | xls_benchmark | annual_revenue_wan | Sheet1 row 4 column 山西 | 4284 |
| GS-XLS-R005-山西-irr_pct | 山西 | xls_benchmark | irr_pct | Sheet1 row 5 column 山西 | 0.1669 |
| GS-XLS-R008-山西-capacity_fee_wan | 山西 | xls_benchmark | capacity_fee_wan | Sheet1 row 8 column 山西 | 0 |
