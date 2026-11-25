# Built-In Analyzer Contracts

Grid-storage analyzers use fixed prompt contracts in `grid-storage-prompts.md`. The main skill may fill prompt variables from project files and module outputs, but must preserve the prompt goals and output contracts.

## Credit Analyzer

Run when personal or corporate credit reports are found.

Extract:

- subject name
- report date
- overdue/default status
- direct loans and credit cards
- related repayment responsibility / guarantees
- conclusion paragraph suitable for the main report

Rules:

- Ignore records with status 结清、销户、转出.
- Keep only normal/current-balance records in debt totals.
- Convert 元 to 万元 with two decimals.
- Keep direct debt separate from contingent liabilities.
- If the same subject has multiple reports, use the newest report date for the main report. Put older or conflicting reports in verification points.
- If the active mode budget expires, write `partial` result status. Show identified report subjects and unfinished file names, then reserve final debt totals.
- The main report must include a conclusion paragraph before tables.

Required conclusion shape:

```text
{姓名/主体名称}：经查询{YYYY年M月D日}的人行征信报告，{姓名/主体名称}{有/无}逾期记录，其名下贷款余额合计{总债务余额}万，具体为{贷款类型A}余额{金额}万元，{贷款类型B}余额{金额}万，信用卡余额{金额}万（授信总额{金额}万）。此外，{主体称谓}名下或有负债余额{担保总余额}万，为其向{被担保公司/人}于{贷款机构}的{笔数}笔{业务类型}提供连带责任担保。
```

For corporate credit reports, adapt subject wording while preserving direct financing first and contingent liabilities second. Omit unavailable fields only after writing `未在已读文件中定位`.

Outputs:

```text
modules/credit/
  credit_summary.md
  credit_debt_table.csv
  credit_guarantee_table.csv
```

## PV Policy Analyzer

Run when `project_type=commercial_pv` and province confidence is medium or high. Use current official-source search.

Official sources first: government, 发改委, 能源局, 电网公司, 电力交易中心.

Rules:

- Keep policy title, document number, published date, and URL.
- Missing figures or rules use `未检索到` or `未明确规定`.
- Do not invent tariff periods, mechanism price, mechanism electricity, or bidding results.
- Merge 尖峰 into the base peak category only for calculation cleanup; output non-overlapping 尖峰、峰、平、谷、深谷 periods whose total covers 24 hours for each month group.
- Calculate PV output discount against 08:00-18:00 exactly: overlap hours of each tariff period divided by that tariff period's full hours. If a month group has no tariff category, write `0.00%`.
- Avoid generic C&I PV statements. Use province-specific policy, electricity market, energy structure, resource, or bidding facts.

`policy_scan.md` required structure:

```markdown
## 第一部分：{省份} 工商业分时电价梳理（已合并尖峰规则）
> **政策来源**：{政策文件全称}（{发文字号}）
> **发布时间**：{YYYY-MM-DD}
> **官方链接**：{URL}

## 第二部分：光伏出力时段（08:00-18:00）消纳折扣系数表

## 第三部分：{省份} 光伏 区域政策分析（基于136号文）
```

Outputs:

```text
modules/policy/
  policy_scan.md
  policy_tariff_data.json
```

## Grid Storage Policy Analyzer

Run when `project_type=grid_storage` and province confidence is medium or high. In `standard` and `deep`, use current official-source search unless the user disables external search. Local research packs are hints.

Prompt contracts:

- `province-policy-scan`
- `province-benchmark-xlsx-reference`

Reference-pack pre-read:

- `quick_takeaway`: read `grid-storage-reference-pack.md` and the quick labels in `grid-storage-domain-reference.md`.
- `standard`: read `grid-storage-reference-pack.md`, the relevant province card in `grid-storage-regional-practice-reference.md`, `grid-storage-quant-evidence.csv`, and `grid-storage-reference-data.json` before writing province policy and revenue conclusions.
- `deep`: when feasibility assumptions, operator revenue floors, or official policy scan conflict with the reference pack, trace the relevant number to the PDF page or XLS row through `grid-storage-quant-evidence.csv`.
- Every number from the reference pack remains `弱证据` until official policy, project documents, contracts, or price backtests support it.

Scan directions:

- 容量补偿/容量电费
- 现货市场
- 中长期交易
- 辅助服务：一次调频、二次调频、调峰、备用、爬坡、黑启动
- 独储专项政策：建设计划、入库、示范项目、补贴奖励、调用机制
- 并网调度：AGC/AVC、并网测试、调度协议、SOC 管理
- 新能源装机结构：风光装机、负荷特征、外送通道、弃风弃光、调峰压力
- 省级收益模式：调频主导、调峰/现货主导、混合型、市场尚早

Rules:

- Each key policy needs title, doc number, issuer, published date, effective date when available, official URL, and evidence ID.
- Use `未检索到` or `未明确规定` for missing rules.
- Correct stale feasibility assumptions against current policy and market rules.
- The grid-storage policy report should focus on storage market mechanisms. PV 136号文 and PV output discount tables belong to PV projects.

Outputs:

```text
modules/policy/
  storage_policy_scan.md
  storage_policy_data.json
  policy_source_index.csv
  province_benchmark_reference.md
  province_benchmark_data.json
  province_benchmark_rows.csv
```

`storage_policy_data.json` minimum shape:

```json
{
  "province": "山西",
  "project_type": "grid_storage",
  "retrieval_date": "2026-06-10",
  "market_label": {
    "value": "混合型，调频权重快速抬升",
    "confidence": "high",
    "basis": []
  },
  "policy_documents": [],
  "revenue_channels": [],
  "capacity_compensation": {},
  "spot_market": {},
  "frequency_regulation": {},
  "peak_shaving_backup": {},
  "storage_specific_policy": {},
  "new_energy_structure": {},
  "unresolved_items": []
}
```

`policy_source_index.csv` columns:

```text
policy_category,title,doc_no,issuer,published_date,effective_date,official_url,source_type,evidence_id,notes
```

## Feasibility Analyzer

Dispatch threshold:

- `project_type=grid_storage`
- at least one feasibility report, access report, operation analysis report, or model workbook is located

Prompt contract:

- `feasibility-revenue-audit`

Extract:

- feasibility metadata: full file name, issuing institution, date/version, scale, investment
- site and construction conditions
- access node, access method, line length
- technology route, MW/MWh, duration, equipment and fire protection
- revenue mode, model assumptions, and data vintage
- stale assumptions and current-policy reconciliation points

Outputs:

```text
modules/feasibility/
  feasibility_extract.md
  feasibility_facts.json
  data_vintage_table.csv
  revenue_assumption_table.csv
  revenue_audit.md
```

## Grid Access Analyzer

Dispatch threshold:

- access approval, access system report, consumption analysis, power quality report, or feasibility access chapter is located

Prompt contract:

- `grid-access-shared-facility-analysis`

Extract:

- voltage level
- access node
- line length
- access method
- key section and section margin when available
- N-1, short-circuit, voltage stability, transient stability
- power quality
- AGC/AVC access
- limit-charge, limit-discharge, or limit-AGC scenarios
- supply area, monitored object, constraint layer, and calculation method
- source-native flow/limit fields, scenario identity, action labels, and page/table locators
- adjacent narrative claims and source conflicts that can change the operating envelope

Outputs:

```text
modules/grid_access/
  access_extract.md
  grid_access_facts.json
  constraint_indicators.csv
  shared_facility_impact.csv
  shared_facility_questions.md
  c1_support_assessment.json
  c1_scenario_matrix.csv
  c1_summary.md
```

The access analyzer owns A's normalized input. When `scenario_rows` contain a valid comparison set, run:

```bash
python3 scripts/grid_access_c1.py --run <run_dir>
```

C1 uses the selected `medium` threshold. It reports `support_status`, `coverage_status`, and `reconciliation_status` separately. The source report remains the authority for raw values and source semantics; C1 owns only deterministic recalculation, comparison, ranking, and artifact generation.

`grid_access_facts.json` may carry:

```text
scenario_inventory, scenario_rows, narrative_claims, source_conflicts, source_hash
```

Each `scenario_rows` item should include scenario identity, action, storage power, monitored value/type, positive limit, constraint layer, analysis method, compatible units, and either an evidence ID or page/table locator.

`constraint_indicators.csv` columns:

```text
indicator,value,unit,source_file,source_page,confidence,meaning,evidence_id,notes
```

## Operator Analyzer

Dispatch threshold:

- operation agreement, entrusted operation agreement, operation analysis report, operator intro, or operation performance file is located

Extract:

- operator and floor obligor
- floor amount or formula
- settlement period
- deficit make-up mechanism
- operation fees and other fee items
- data confirmation path
- deduction items
- payment path, default liability, termination conditions
- public evidence of operating capability and historical performance
- aggregate exposure from floor commitments across existing projects when evidence allows

Outputs:

```text
modules/operator/
  operator_contract_extract.md
  operator_strength_scan.md
  operator_obligation_table.csv
```

`operator_obligation_table.csv` columns:

```text
operator,obligor,term,amount_or_formula,settlement_period,deduction_items,fee_items,data_confirmation,source_file,source_page,evidence_id,notes
```

## Report Fusion

Run after every dispatched module has ended. Use prompt contract `report-fusion` from `grid-storage-prompts.md`.

Outputs:

```text
重点核验报告.md
run_status.json
risk_register.csv
revenue_model.json
```
