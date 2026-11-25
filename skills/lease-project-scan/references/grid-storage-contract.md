# Grid Storage Report Contract

Use this contract when `project_type=grid_storage`. Inherit shared header, Obsidian evidence format (`[F-001](#f-001)` + `## 证据索引`), engine embedding (`<!-- engine:<name> -->...<!-- /engine -->`), no privacy redaction, and the **5 Mandatory Cross-Check Baselines** from [report-contract.md](report-contract.md).

## Required Sections (0 - 12)

```text
0. 十分钟 Takeaway
1. 文件读取情况
2. 交易主体与关系
3. 项目资产与合规建设条件
4. 可研报告核心提取与时效性校验
5. 接入系统、潮流与断面分析（含 C1 双向校核）
6. 收益模式、工作簿审计与现货回测复核
7. 运营合同与现金流兜底
8. 省级政策与市场机制扫描
9. 担保、征信与主体实力
10. 风险提示与待核验项
11. 补材料清单
12. 项目级访谈 QA
```

## Section Contracts

### 0. 十分钟 Takeaway
- Fixed 3 profile lines (`项目画像`、`交易结构`、`现金流`) + 3 decision-control lines (`当前交付结论`、`关键阻断`、`下一步动作`).
- When `grid_access_c1.py` ran, append up to 3 decision-ranked vertical scenario cards (`监测对象`、`基准工况`、`满放`/`满充` 实际监测值 / 允许限值、潮流变化与反向说明、充电/放电功率边界、SOC 后果、收益影响、工程判断与证据). Partial inventory writes `场景覆盖为部分覆盖`. Static scenarios never become annual revenue without time-series & price evidence.

### 1. 文件读取情况
- Report `file_manifest.json` coverage (`total_files`, `readable_files`, `unread_files`, `low_text_pages_total`, `unread_low_text_pages`, `duplicate_groups`, `archives`, `prior_derived`).
- List unreadable files, suspected duplicates, and multi-project/shared files with full paths. If `unread_low_text_pages > 0`, apply scoped wording (`已读文本层暂未定位，扫描/图像页尚未完整核验`) on negative findings.

### 2. 交易主体与关系
- Table: `角色 | 法人或自然人全称 | 备注`. Cover 项目公司/承租人、控股股东、实控人、保证人、EPC、设备供货方、运营方、运营兜底主体、土地权利人、备案主体、电网相对方. Split multiple guarantors into separate rows.

### 3. 项目资产与合规建设条件
- Table: `类别 | 详细介绍 | 备注`. Cover 备案证、纳规/入库、接入批复/电网意见、可研、接入系统报告、土地/场地（按**底线3**逐证核对土地出让金付款截止日、计息/违约金条款 vs 非税票据开票日、入库日与完税证明；不动产权证仅作权属现状）、自然资源/规划、消防/安评/环评/水保、EPC、设备文件（电芯/PCS/EMS/质保）。
- Include **多版本总投资同表桥接（底线4）**：备案 vs 核准 vs 可研 vs 接入报告 vs 测算工作簿。

### 4. 可研报告核心提取与时效性校验
- Table 1 (`文件全名 | 出具机构 | 版本/日期 | 项目规模 | 总投资 | 证据索引`)；Table 2 (技术与建设核心提取)；Table 3 (`数据类别 | 可研怎么写 | 引用年份/期间 | 现行口径 | 审查结论 | 证据索引`)，核查新能源装机、负荷、现货价格、调频/调峰政策、容量补偿、调用小时与设备单价的时效性。

### 5. 接入系统、潮流与断面分析（双向 C1）
- Run `python3 scripts/grid_access_c1.py --run <run_dir>` whenever access power-flow tables exist. Embed `c1.table.md` inside `<!-- engine:c1 -->...<!-- /engine -->`.
- **Bidirectional C1 Rule**: Independently compute and present **both** `满充` (`charge`) and `满放` (`discharge`) utilization (`abs(val)/limit * 100`), headroom (`limit - abs(val)`), and status (`exceeded`, `at_boundary`, `within_limit`). Overall `composite_status` takes the worst of both (`both_exceeded`, `discharge_exceeded`, `charge_exceeded`, `at_boundary`, `within_limit`) — never stop after checking charge alone.
- **Flow Reversal Rule**: When `baseline * target < 0` (e.g. `163 MW -> -55 MW`), explicitly state `"潮流反向：由 X MW 反向至 -Y MW（绝对负载变化...）"`, never `"升至 -Y MW"`.
- **Shared Facilities**: When access files indicate shared booster station, shared main transformer, shared outgoing line, or co-located PV/wind, add `### 共用升压站/外送线路影响分析` (`共用事项 | 文件定位事实 | 可能影响 | 当前判断 | 需追问/补材料 | 证据索引`), linking physical limits to metering, AGC/AVC independence, and operator floor deductions.
- Write `未在已读文件中定位` for missing PTDF, section margin, limit hours, N-1, short-circuit, or stability inputs.

### 6. 收益模式、工作簿审计与现货回测复核
- **Revenue & Cost Tables**: `收益项 | 文件测算值 | 政策依据 | 实现条件 | 主要敏感变量 | 核验结论` & `成本项 | 文件测算值 | 合同依据 | 是否进入现金流测算 | 备注`.
- **Workbook Audit (`workbook_audit.py`)**: Run on Excel financial models (`--out-dir <run_dir>/modules/feasibility`). Embed `workbook.table.md` inside `<!-- engine:workbook_audit -->...<!-- /engine -->`. Inspect every `candidate` (`unit_label_candidate` 如 MW/MWh 混淆、`efficiency_chain_candidate` 如双重乘以效率、`horizon_length_candidate` 如测算期 vs 换电芯周期、`hardcoded_override_candidate`、`cached_values_missing`) against actual formulas before adopting model IRR/cashflow.
- **Spot Price Backtest (`spot_price_backtest.py`)**: Run whenever 15-min node/zone price Excel/CSV is provided (`--out-dir <run_dir>/modules/spot_backtest --node <node>`). Embed `spot.table.md` inside `<!-- engine:spot_backtest -->...<!-- /engine -->`.
  - Default solver uses continuous rolling SOC LP (`linprog` + `persistent_morning` terminal value, MILP fallback on negative-price simultaneous charge/discharge days).
  - Report Data Availability Matrix cleanly (`N/A` for DA/capture scenarios when dataset is RT-only). Distinguish causal DA/capture scenarios from `rt_upper_bound` (`non_causal_upper_bound=true`) and passive/assessment stress scenarios (`stress_a_passive_inverted`, `stress_b_assessment`).
- **Revenue Assumption Treatment**: Narrow table `收益项 | 文件是否测算 | 文件口径 | 模型处理 | reference` (`✓`/`-`, `模型处理` in `保留|折减|剔除|待材料回测|无法判断`), with long policy/recalculation details as bullets below.

### 7. 运营合同与现金流兜底
- Table (`事项 | 合同约定 | 对现金流的影响 | 证据索引`): 合作期限、运营方、兜底主体、兜底金额/公式、结算周期、扣减事项（限电/共享设施故障/政策变化）、付款路径、违约与解除。
- Operator strength table (`维度 | 文件内资料 | 公开检索结果 | 判断`): 运营规模、收益样本、调频/现货策略、团队、存量兜底组合敞口、母公司支持。

### 8. 省级政策与市场机制扫描
- In `standard` and `deep`, perform **live online official search** starting from [official-source-seeds.md](official-source-seeds.md). Record every cited policy's full title, doc number, issuer, publish date, URL, and `retrieved_at` in `evidence_index.csv` (and table column `来源等级`: `official_current | official_historical | project_file | weak_benchmark | unverified`).
- In `quick_takeaway` or offline runs, write `policy_unverified` for unverified rules — **never fabricate prices/rules from memory**. Per **底线5**, secondary WeChat/promotional articles are `弱证据` only and cannot override official rules.
- Cover: 容量补偿/容量电费、现货市场、中长期交易、一次/二次调频、调峰/备用、独储专项政策/建设计划、并网调度（AGC/AVC/SOC）、新能源装机与弃电结构。

### 9. 担保、征信与主体实力
- **U5 Rule**: Do **NOT** route grid-storage guarantors to `dd-research`. Complete structured guarantor due diligence & credit reconciliation directly here; invoke `credit-analysis` on demand for complex personal credit reports.
- Write a credit conclusion paragraph before tables (separating direct debt and contingent liabilities, ignoring 结清/销户/转出).
- Apply **底线1** (合并 vs 单体 vs 法人征信范围拆解，未取抵销底稿/子公司清单时标“不同报表范围下的已观察差异”) and **底线2** (已提供银行流水 vs 账面货币资金 `coverage-limited` 对账).
- Write `第二还款来源判断` connecting project revenue shortfall, operator floor enforceability, and guarantor liquidity/debt burden to leasing debt service.

### 10. 风险提示与待核验项
- Table: `序号 | 风险点 | 触发依据 | 影响 | 建议核验动作`. Each material item follows `风险事实 -> 租赁债权影响 -> 可执行核验动作`, covering 运营合同相对性、我司直接追索权、担保能力、现金流传导链、共用设施约束及未回测数据缺口。Record matching rows in `risk_register.csv` (`;` separator in `evidence_ids`).

### 11. 补材料清单 & 12. 项目级访谈 QA
- Section 11 (`优先级 | 对象/资料包 | 必问问题 | 已有依据 | 影响的判断 | 期望拿到的材料/回答`): only items changing credit/revenue/compliance judgment.
- Section 12 (`对象 | 必问问题 | 已有依据 | 影响的判断 | 期望拿到的材料/回答`): group by 业主/项目公司、电网/接入单位、运营方、政策/交易侧、担保/征信侧.
