# Wind Project Report Contract

Use this contract when `project_type=wind_power` (full contract for `onshore_centralized`; other subtypes retain shared sections and mark subtype gaps explicitly). Inherit the Obsidian Callout status header, bidirectional block-link evidence format (`finalize_obsidian.py` -> `[[#^F-001|[F-001]]]` + `## 证据索引`), engine embedding (`<!-- engine:<name> -->...<!-- /engine -->`), no privacy redaction, and the **5 Mandatory Cross-Check Baselines** from [report-contract.md](report-contract.md).

## 1. Decision Model & Technology Boundaries

Analyze four linked questions in order:
`Resource & project rights -> Buildability -> Physical export -> Cash realization`.

- Keep administrative approval, physical export capability, and realized cashflow separate.
- Never import storage capacity revenue, frequency regulation, or PV self-consumption into wind revenue. Co-located storage is a separate asset earning revenue only where registration, separate metering, dispatch, and contracts support it.

## 2. Development Stage & Package Completeness

Classify the latest evidenced stage (`资源筛选 / 指标配置 / 预可研与征询 / 项目核准 / 开工前要件 / 详细设计与采购 / 施工与融资 / 并网调试 / 全容量并网`) and grade each of the 10 packages (`项目权利 / 核准 / 用地与选址 / 环评与水保 / 其他限制要件 / 工程设计 / 接入系统 / 建设与运维 / 融资与征信 / 市场与收益`) as `已闭合 | 部分闭合 | 未闭合`.
- Distinguish `已取得`、`原则同意/前期意见`、`待办理`、`不适用（理由）`、`无法核实`; consultation letters ("不作为开工依据") never count as construction permits.
- Per **底线3**, cross-check land/resource-development agreement deadlines, interest/late-fee clauses against non-tax receipts (`开票日` vs `入库日`) and tax-clearance vs title deeds (`不动产权证` proves current title only, not fee-waiver).

## 3. Feasibility, Wind-Resource & Workbook Audit

- Extract met mast/lidar period, long-term correction, hub-height wind, wake/availability/electrical/curtailment losses, P50/P75/P90, CapEx vintage, and DSCR/IRR sensitivities.
- Run `python3 scripts/workbook_audit.py --input <excel> --out-dir <run_dir>/modules/feasibility` on Excel financial models and embed `workbook.table.md` (`<!-- engine:workbook_audit -->...<!-- /engine -->`).
- Per **底线4**, build one multi-version CapEx bridge table across 核准批复 / 可研 / 用地预审 / 测算工作簿 / 接入报告 and reconcile unit counts/MW before computing unit CapEx.

## 4. Wind-Grid Access & Node Analysis

Trace `风机机端及箱变 -> 35kV集电线路 -> 升压站及主变/母线 -> 专用送出线路及对侧间隔 -> 接入电网母线与调度 -> 计量/预测/AGC/AVC/结算`.
- Reconcile single-line diagram against written access reply and approval. If power-flow tables exist, run `python3 scripts/grid_access_c1.py --run <run_dir>` (bidirectional check) and embed `c1.table.md`.
- Distinguish 4 propositions: (1) 方案原则同意, (2) 接入工程建成, (3) 具备并网条件, (4) 可按计划发电与结算. A connection reply alone never proves export headroom or zero curtailment.

## 5. Curtailment, Market Settlement & Notice 136 Revenue Bridge

- Keep wind-only utilization, aggregate renewable utilization, technical availability, and actual settled energy distinct.
- Identify legal full-capacity commissioning date against the **2025-06-01** Notice 136 transition line (stock vs incremental).
- Run **live online official search** via [official-source-seeds.md](official-source-seeds.md) (recording full title, doc number, issuer, URL, `retrieved_at` in `evidence_index.csv`; or `policy_unverified` in `quick_takeaway`/offline). Per **底线5**, secondary articles are `弱证据` only.
- Separate energy cashflows, mechanism differential (`min(monthly_delivered * share, remaining_annual_awarded) * (strike - reference)` — symmetric difference settlement, NOT a flat tariff on all MWh), marketized capacity-compensation pool allocation (keep base case 0 until monthly pool/availability settlement records exist), grid-operation assessment/ancillary net settlement, green attributes (prevent double counting with mechanism MWh), and co-located storage.
- Classify revenue slices as `已锁定/高确定性` (actual project-specific award only; if absent, confirmed award = `0 in supplied evidence`), `条件性`, `市场扰动`, or `情景假设`. Label price evidence by tier (`A: 项目结算 / B: 官方披露 / C: 第三方公开方法 / D: 模型假设`).

## 6. Financing, Credit & Guarantor Rules (U5)

- Reconcile shareholding, paid-in vs subscribed capital, shareholder/bank loans, prepayments/CIP vs government-fee payment proofs.
- **U5 Rule**: Do **NOT** route wind guarantors to `dd-research`. Complete credit & guarantor reconciliation inline using **底线1** (合并 vs 单体 vs 法人征信范围拆解) and **底线2** (银行流水 vs 账面货币资金 `coverage-limited` 对账); route enterprise PBOC credit reports and group bank-credit ledgers to `credit-analysis` on demand (producing `授信及征信明细.xlsx` and `creditbundle.json`), while personal credit reports are extracted directly by the main model per [report-contract.md](report-contract.md).

## 7. Required Report Sections (0 - 11)

```text
0. 十分钟 Takeaway
1. 文件读取与覆盖
2. 交易主体与融资结构
3. 开发阶段与核准条件
4. 用地、环境与建设要件
5. 可研/资源/工程量与版本（含多版本总投资桥接与工作簿审计）
6. 接入节点与外送方案
7. 弃风、交易价格与结算
8. 136号文及省级机制电价
9. 高确定性、市场扰动、情景假设收入桥
10. 风险与补充材料清单
11. 项目访谈 QA
```

If policy or critical file reads are partial, set `报告阶段：partial_final` and state exact missing official rules, project awards, time-series, or permits.
