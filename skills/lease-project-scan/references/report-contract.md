# Shared Report Rules & Commercial PV Contract

Use this contract for shared reporting rules across all project types, and as the full section contract when `project_type=commercial_pv`. For `grid_storage` use [grid-storage-contract.md](grid-storage-contract.md); for `wind_power` use [wind-project-contract.md](wind-project-contract.md).

## 1. Shared Status Header & Evidence Format

Every `重点核验报告.md` begins with one `# <项目名称> 重点核验报告` H1 title (no second `# ` heading anywhere in the body) followed by an Obsidian-friendly status callout (or blockquote list):

```markdown
> [!info] 核验状态与覆盖边界
> - **运行模式**：quick_takeaway | standard | deep
> - **报告阶段**：preview | partial_final | final
> - **专业模块**：征信 ready | 政策 ready | 外部电费 skipped（按实际执行模块填写）
> - **覆盖率**：文件 X/Y 份可读；PDF 低文本/扫描页已读 A/B 页
> - **本报告可用于**：客户经理重点核验底稿
```

- `报告阶段：final` is permitted **only** when every planned/executed module is `ready` (or `skipped_reason=out_of_scope_single_file` in `file_manifest.json`). Otherwise use `partial_final`.
- **Obsidian Bidirectional Evidence Format**: Draft inline citations cleanly as `[^F-001]` / `[^E-001]` (or `[F-001](#f-001)`) and define every cited ID in `## 证据索引` (list items `[^F-001]: ...`, `- **F-001** ...`, or table rows), then run `python3 scripts/finalize_obsidian.py --report <run_dir>/重点核验报告.md` to compile into Obsidian bidirectional block links (`[[#^F-001|[F-001]]]` in prose/lists, `[[#^F-001\|[F-001]]]` inside tables, separated by a single space between adjacent citations, with `^pNN` block IDs, blank-line-separated `^tNN` table IDs, and `- **F-001** ... · ↩ [[#^p01|0]] ^F-001` backlink definitions). Use `F-` exclusively for `local` first-hand files and `E-` exclusively for `engine` and `web` sources, matching `evidence_index.csv`. Keep table cells concise for Obsidian readable line width (`700px`), placing long derivations or itemized details in bullet lists beneath each table, and keep CJK units outside `$...$` MathJax spans. Never cite `prior_derived` files.
- **Temporal Reference Consistency**: Evaluate every start date, commissioning milestone, and payment due date against the report run date (`retrieved_at`); label past milestones `"已逾期 X 个月 / X 天"`, forbidding stale future wording (such as `"仅剩数月"`) copied from historical drafts.
- **New Rules Override Historical Files**: When historical project files conflict with current official formal rules retrieved online, apply the current official rules across every section and mark `"项目所附历史文件口径已于 X 年 X 月被新规替代"`.
- **Expression Discipline**: State conclusions directly in affirmative phrasing; forbid contrastive negation patterns (“非 X 即 Y / X 而非 Y”对比否定句式), use `"至"` or spaced `" - "` for numeric/date ranges, and keep prose/engine tables free of bare 波浪号 (`~`).
- **No Privacy Redaction**: Preserve natural person names, roles, and bank account verification details.
- **Engine Tables**: Embed every executed engine's `.table.md` verbatim inside `<!-- engine:<name> -->...<!-- /engine -->`.

## 2. Five Mandatory Cross-Check Baselines (五条交叉核验底线)

Apply across **all** project types (`commercial_pv`, `grid_storage`, `wind_power`) using the **exact baseline numbers and canonical names below** (never renumber, rename, or transpose Baselines 1 - 5):

1. **合并 vs 单体 vs 法人征信范围拆解**：核对审计报告合并报表、母公司单体报表与人行法人征信时，必须按主体范围拆解；未取得合并抵销底稿与子公司借款明细前，不得直接归因差异原因，须明确标注“不同报表范围下的已观察差异”。
2. **银行流水 vs 账面货币资金 `coverage-limited` 对账**：仅就已提供银行流水覆盖的账户、期间与期末余额，与账面货币资金做 `coverage-limited` 核对；未覆盖账户或非同一截止日差异只列明范围缺口，不主观推断资金异常。
3. **土地出让金 / 资源费付款条款 vs 票据与产权文件边界**：逐一核对合同付款截止日、分期计息条款、迟延违约金条款与非税收入票据开票日、实际入库日；严格区分完税证明与出让金入库日，不动产权证仅作为当前权属现状证据，不作历史违约豁免或违约销项。
4. **多版本总投资强制同表桥接**：备案证、核准批复、可研报告、接入系统报告及测算工作簿中的总投资、装机容量与单位造价必须在同一桥接表中并列对比，逐项说明口径差异（含静态/动态、建设期利息、配套送出等）。
5. **二手公众号 / 推介稿弱证据隔离**：第三方公众号、研报推介稿数据强制标记为`弱证据`，严禁替代官方现行政策规则、电网批复或项目级节点电价回测。

## 3. Credit & Guarantor Rules (U5)

- **Primary Power Consumer (`commercial_pv` / `commercial_storage`)**: Route corporate operating due diligence of the primary electricity-consuming enterprise to `dd-research` when needed.
- **Enterprise Credit & Guarantor (`grid_storage` / `wind_power` secondary repayment source)**: **Do NOT route guarantors to `dd-research`**. Complete the structured guarantor checklist & credit reconciliation directly in the main report following the 5 Cross-Check Baselines above. Route enterprise PBOC credit reports and group bank-credit ledgers to `credit-analysis` on demand (producing `授信及征信明细.xlsx` and `creditbundle.json`). Extract personal credit reports (自然人征信) directly via the main model per the credit summary rules below (pending future `credit-analysis` personal-credit support).
- **Credit Summary Rules**: Ignore `结清`/`销户`/`转出`; sum active balances in `万元` (2 decimals); separate direct debt from contingent liabilities; write a concise conclusion paragraph before tables covering subject, report date, overdue status, direct loans/credit cards, and contingent guarantees. 个人征信按**房贷 + 消费/经营贷 + 小贷/消金 + 汽车/设备融资租赁 + 贷记卡已用**五类逐笔核对余额（严禁遗漏汽车/设备融资租赁），并逐笔核查配偶及关联自然人担保是否属于**内部互保**，分别列示合并去重后直接负债与实际对外或有负债。

## 4. Commercial PV Sections (0 - 7)

```text
0. 十分钟 Takeaway
1. 文件读取情况
2. 交易主体与关系
3. 项目资产与建设条件
4. 现金流来源与合同约束
5. 专业模块结果
6. 风险提示与待核验项
7. 补材料清单
```

- **Section 0 (`十分钟 Takeaway`)**: Three lines (`项目画像`、`交易结构`、`现金流`). Quote annual kWh, annual bill, and weighted average tariff **only** from a `ready` external power-bill import.
- **Section 1 (`文件读取情况`)**: List only unreadable files, suspected duplicates, mixed-project suspects, and calendar-month bill grouping anomalies with full file names.
- **Section 2 (`交易主体与关系`)**: `角色 | 法人或自然人全称 | 备注`. Omit lessor if only implied; split multiple guarantors into separate rows; reconcile lessee against filing subject.
- **Section 3 (`项目资产与建设条件`)**: `类别 | 详细介绍 | 备注`. Cover 备案证、接入批复、EPC/建设文件、屋顶/土地/场地（逐证列示每份四证/不动产权证/租赁协议及抵押限制，按底线3核验出让金与票据）、可研/设计文件、多版本总投资桥接表（底线4）。Missing items marked `未在已读文件中定位` (using scoped wording if scan pages remain unread).
- **Section 4 (`现金流来源与合同约束`)**: Pricing mechanism (fixed/discount/TOU/export), settlement path, roof/land rent & escalators, O&M/tax/insurance, and floor/adjustment triggers. For ordinary EMC C&I PV, keep space focused on pricing and costs.
- **Section 5 (`专业模块结果`)**:
  - **外部电费结果导入**: Follow [external-power-bill-results.md](external-power-bill-results.md) (`power-bill-router` boundary).
  - **征信债务模块**: Conclusion paragraph + direct/contingent split + cross-check baselines 1 - 2.
  - **省级政策模块**: Live official search from [official-source-seeds.md](official-source-seeds.md) (or `policy_unverified` in `quick_takeaway`/offline). Structure:
    1. `第一部分：{省份} 工商业分时电价梳理（已合并尖峰规则）`（含文件全称、文号、发布时间、官方 URL 及 `retrieved_at`）
    2. `第二部分：光伏出力时段（08:00-18:00）消纳折扣系数表`（各月别 尖峰/峰/平/谷/深谷 时段占 08:00-18:00 比例，无该时段填 `0.00%`）
    3. `第三部分：{省份} 光伏 区域政策分析（基于136号文）`（存量/增量划分、机制电价、机制电量、执行期限、竞价上下限及最新竞价结果）
- **Section 6 (`风险提示与待核验项`)**: Concrete clause/subject/amount risks; exclude generic PV boilerplate or closing-stage lease/guarantee contract existence.
- **Section 7 (`补材料清单`)**: Judgment-changing gaps only; never ask for 12-month power bills if already covered.
