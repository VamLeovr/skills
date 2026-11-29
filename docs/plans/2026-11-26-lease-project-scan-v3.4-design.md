# `lease-project-scan` v3.4 正式设计稿（第二步迭代与看板改造执行蓝图）

- **文档版本**：v3.4 Formal Design Spec
- **适用基线**：`/Users/vamlevord/developer/codex-skills` 分支 `main` / `lps-v3`，基线提交 `b961ada`（标签 `lps-v3.3`，54 项单元测试全绿，生产代码 5,997 行）
- **生成日期**：2026-11-26
- **目标用途**：供全新执行 session 零歧义逐项编码、测试与验收落地

---

## 第 1 章 背景、目标与工程硬约束

### 1.1 本轮迭代触发源
本设计稿整合三项输入结论，作为 `lease-project-scan` 第二步迭代的唯一权威开发规范：
1. **斯拓恩碧山站 v3.3 首跑全盘审校发现的 10 项工程缺陷**（负电价日 MILP 15 分钟交替充放套取损耗伪解、双市场政策前后自相矛盾、`doc_tool.py` 单项目误报 6 个子项目且漏拦内部派生稿、`grid_access_c1.py` 33 行全量倾倒及裸波浪号、`report_lint.py` 4 处门禁漏放等）。
2. **电网侧独立储能 96 点充放电与出清电价双图同轴审计看板需求**（参考单文件离线 SVG 审计看板交互架构，并完成图 2 充放电功率与图 3 连续 SOC 的双轴防重叠合图设计）。
3. **2026 年南网调频与独立储能双侧四项费用口径校准**：
   - 南网 2026 年 9 月起实施的《南方区域调频辅助服务市场交易实施细则（2026 年版）》（`总调市场〔2026〕8 号`）与《工作方案》（`总调水新〔2026〕19 号`）已取消调频与现货互斥，实务信审按物理容量拆分评估（调频中标基准约 20% 且里程单价下行调减 + 现货扣除调频占用容量后回测，例如 100MW/200MWh 拆分为 20MW/40MWh 调频与 80MW/160MWh 现货）；
   - 运行 `spot_price_backtest.py` 前，必须逐项核验目标省份现行官方规则对独立储能**充放电双侧四项费用**（输配电价、上网环节线损费用、系统运行费用、政府性基金及附加）的真实口径：每一项分别核明**充电侧是否收取、收多少**，以及**放电侧是否收取/退减、收（退）多少**。

### 1.2 不可突破的工程红线
1. **唯一真身目录**：全部代码、文档、静态模板与测试修改仅允许发生在 `/Users/vamlevord/developer/codex-skills/skills/lease-project-scan/`，严禁向 `~/.gemini/config/skills/`、`~/.codex/skills/` 或 `~/.skills-manager/skills/` 写入实体副本。
2. **运行时兼容性**：全部 Python 脚本顶部保留 `from __future__ import annotations`，语法与标准库调用严格兼容 Python 3.9（禁止 `match/case` 与未导入 `annotations` 时的 `X | Y` 运行时类型），沿用 `scripts/_runtime.py` 自动择优至已实测通过 `xml.parsers.expat`、`openpyxl`、`xlrd`、`numpy`、`scipy` 的解释器。
3. **多源政策与事实分级（不限制外部参考查阅）**：`doc_tool.py probe` 默认索引用户指定的项目目录或单文件，允许通过 web search 和本地文件定位项目相关的政策文件、政策解读、区域数据等相关资料；仅通过 `prior_derived` 标记排除项目内历史 AI/尽调成品作为一手 `F-` 证据锚点，不禁止外部知识库查阅。
4. **零真实主体与静态数值硬编码**：生产脚本、引用合同、种子表、HTML 模板及 `tests/` 严禁出现真实客户/项目名（如具体电站名、公司名）、个人绝对路径（禁止 `/Users/...`）或静态电价/费率数字（仅在说明规则结构或测试合成夹具中使用虚拟参数）。
5. **表达规范（文档与报告产物共用）**：正文直接陈述结论，禁用“不是 X，而是 Y”“X，而不是 Y”句式；所有数值与时间区间使用“至”或带空格的 ` - `，严禁出现裸波浪号 `~`（仅反引号内字面量/代码/正则允许出现）。

---

## 第 2 章 文件变更总表

| 序号 | 文件路径（相对 `skills/lease-project-scan/`） | 所属模块 | 动作 | 核心改造摘要 |
| :---: | :--- | :---: | :---: | :--- |
| 1 | `SKILL.md` | M1 | 修改 | 政策检索前置；新规覆写旧文件铁律；`credit-analysis` 路由修正；`_work/visual_check/` 路径对齐 |
| 2 | `references/official-source-seeds.md` | M1 | 修改 | 增补输配电价三/四周期、独立储能电价及南网 2026 调频官方检索种子（零静态数值） |
| 3 | `references/grid-storage-contract.md` | M1 | 修改 | 新增充放电双侧四项费用核验表、时态核对、错误码分类、底线原名核验及 `credit-analysis` 路由修正 |
| 4 | `references/grid-storage-domain-reference.md` | M1 | 修改 | 新增南网双市场物理约束与容量拆分评估法（含 20%/80% 示例逻辑）、双侧四项费用参数映射表 |
| 5 | `references/report-contract.md` | M1 | 修改 | 修正 `credit-analysis` 企业征信定位；补充时态与底线命名规范 |
| 6 | `references/wind-project-contract.md` | M1 | 修改 | 修正 `credit-analysis` 企业征信路由表述 |
| 7 | `scripts/spot_price_backtest.py` | M2/M3 | 修改 | 负电价禁放防锯齿、双文件 `--da-input/--rt-input`、`--discharge-loss-rate`、`--fm-reserved-*`、扩频/费用回显、C1 限值注入、看板渲染及自动回写 manifest |
| 8 | `assets/spot_dashboard_template.html` | M3 | 新增 | 零 CDN 单文件离线 96 点双图同轴审计看板（电价上层图 + 功率/SOC 五线共格合图 + 情景切换 + 分月/全样本审计） |
| 9 | `scripts/doc_tool.py` | M4 | 修改 | 角色目录防误判、`PRIOR_DERIVED_PATTERNS` 扩容、通用目录 `slug` 拼接、重复组未读页去重、`record-module`、渲染默认路径调整 |
| 10 | `scripts/grid_access_c1.py` | M4 | 修改 | 线路 `~` 清洗、`>12` 行默认分层摘要表（加 `--full-table`）、自动回写 manifest |
| 11 | `scripts/workbook_audit.py` | M4 | 修改 | 汇总 JSON 增补 `error_code_counts` 分码计数、自动回写 manifest |
| 12 | `scripts/report_lint.py` | M5 | 修改 | 升级 HB4/HB5/HB2（`grid_storage` 章节、引擎表与中文地名 `~`、`partial_final` 实存核对）、新增 SW3（过期时态 + `F-`/`E-` 前缀校验） |
| 13 | `tests/test_contract_docs.py` 及 4 份引擎单测 | M6 | 修改 | 生产行数上限调至 `6500`、模板离线契约单测及 8 组功能/回归单元测试 |

---

## 第 3 章 模块 1：政策检索前置、南网 2026 容量拆分与双侧四项费用核验

### 3.1 流程顺序与“新规覆写旧文件”规则（`SKILL.md`）
1. **强制执行顺序**：
   `doc_tool.py probe`（读 `manifest_summary.md`） → **在线官方政策检索（`standard` / `deep` 必做）** → 核心文件文本提取与关键扫描页视觉精读 → 三大确定性引擎执行（`grid_access_c1.py`、`spot_price_backtest.py`、`workbook_audit.py`） → 撰写 `重点核验报告.md` + `evidence_index.csv` + `risk_register.csv` → `report_lint.py` 门禁通过 → （`deep` 模式触发独立只读复核子代理并复跑 `report_lint.py`）。
2. **新规覆写旧文件铁律**：
   - 当项目文件夹内的历史接入评审纪要、可研假设或客户测算底稿与在线检索到的**现行有效官方正式细则**冲突时，全篇所有章节（含第 0 节 Takeaway、第 5 节接入与调度规则、第 6 节收益测算核验、第 8 节政策扫描与第 10 节风险台账）**统一按现行正式细则定性**，并在对应位置注明“项目所附历史文件口径已于 X 年 X 月被新规替代”。严禁第 0/5/6 节引用已废止旧规指控违规、第 8/9 节却列出现行新规的自我矛盾现象。

### 3.2 `references/official-source-seeds.md` 增量条目（保持 <= 60 行预算与零静态数值红线）
在现有国家级上位文件与省份入口表中，保持结构紧凑，补入以下官方检索种子（严禁写入任何元/kWh、元/kW 或百分比数值）：

| 领域/区域 | 文件全称 | 发文机关 | 文号 | 官方链接起点 |
| :--- | :--- | :--- | :--- | :--- |
| 储能电价机制 | 关于进一步推动新型储能参与电力市场和调度运用的通知 | 国家发改委、国家能源局 | 发改办运行〔2022〕475号 | `https://www.ndrc.gov.cn/xxgk/zcfb/tz/` |
| 第三周期输配电价 | 关于第三监管周期省级电网输配电价及有关事项的通知 | 国家发改委 | 发改价格〔2023〕526号 | `https://www.ndrc.gov.cn/xxgk/zcfb/tz/` |
| 第四周期输配电价 | 关于第四监管周期省级电网输配电价、区域电网输电价格及有关事项的通知 | 国家发改委 | 发改价格〔2026〕1077号 | `https://www.ndrc.gov.cn/xxgk/zcfb/tz/` |
| 广东第四周期转发 | 广东省转发第四监管周期省级电网输配电价等有关事项的通知 | 广东省发改委 | 粤发改价格〔2026〕242号 | `https://drc.gd.gov.cn/` |
| 广东现货与充电口径 | 广东省独立储能参与电能量市场交易细则（试行） | 南方能源监管局、广东省能源局 | 广东交易〔2023〕177号 | `https://nfj.nea.gov.cn/` |
| 南方区域调频新规 | 南方区域调频辅助服务市场交易实施细则（2026年版） | 南网总调、南方能源监管局 | 总调市场〔2026〕8号 | `https://nfj.nea.gov.cn/` |
| 南方区域市场方案 | 支持新型储能参与南方区域电力市场工作方案（2026年版） | 中国南方电力调度控制中心 | 总调水新〔2026〕19号 | `https://nfj.nea.gov.cn/` |

### 3.3 南网 2026“调频 + 现货”并行规则与容量物理拆分信审口径（`references/grid-storage-domain-reference.md`）
写入以下标准审贷分析框架（不含项目特例数据，保持通用方法论）：
1. **制度机制跃迁**：南方区域 2026 年版细则（第 43、53、55、63 条）取消同一时段调频与现货的绝对互斥，实行**“日前 SCUC → 调频日前预安排 → 日前 SCED → 日内调频正式出清 → AGC 实时控制”**分步出清；独立储能中标调频容量 $C$ 时，以日前现货出清计划 $P_{\text{spot}}$ 为基准功率、$\pm C$ 为双向调节带宽（$P_{\text{actual}} = P_{\text{spot}} + \Delta P_{\text{AGC}}$）。
2. **三道物理与市场硬约束**：
   - **功率双向扣减与电量裕度**：为保证 AGC 上下调节不突破设备边界，现货基准功率收窄为 $-P_{\text{ch,max}} + C \le P_{\text{spot}} \le P_{\text{dis,max}} - C$，且须预留充放电电量（SOC）裕度；因调频响应导致后续现货计划无法执行时，偏差考核责任归属储能电站。
   - **调频中标集中度分散与动态降价**：2026 年版细则引入“申报容量奖励分”削弱单纯依赖高性能指标 K 值的集中中标（单站常态化中标容量比例大幅压缩至申报上限或约 20% 水平），并建立调频里程报价下限动态下调机制，中长期调频单价面临下行调减压力。
3. **容量物理拆分信审评估法**：
   - 当被审项目测算表同时列示“调频收益 + 现货电能量收益”时，采用**物理容量拆分法**分别校验两部分上限：将总功率与容量按预期调频占用比例拆为**调频预留单元**（如 100MW / 200MWh 项目按约 20% 中标概率拆分出 20MW / 40MWh，且对其里程出清价格按现行市场趋势打折并设定逐年退坡敏感性）与**现货套利单元**（剩余 80MW / 160MWh，调用 `spot_price_backtest.py --fm-reserved-mw 20` 或 `--fm-reserved-ratio 0.2` 得出扣除调频占用后的现货净收益天花板）。
   - 若测算表既未在功率容量上做拆分扣减、又对 100% 装机同时计收满额调频里程与满额现货套利，直接定性为“物理容量重复计收 + 调频中标率与里程单价双重高估”。

### 3.4 独立储能充放电双侧四项费用核验矩阵（`references/grid-storage-contract.md` & `references/grid-storage-domain-reference.md`）
运行 `spot_price_backtest.py` 前，Agent 必须依据在线检索到的目标省份现行官方规则（涵盖发改价格〔2026〕1077 号及省转发文、现货交易细则、代理购电公告等），按**“充电侧（购电）+ 放电侧（售电）双侧闭环”**逐项查明以下四项费用各自是否收取及具体费率，并在报告第 6 节与第 8 节单列核验明细表：

| 费用项目 | 充电侧（购电）必查口径 | 放电侧（售电）必查口径 | `spot_price_backtest.py` 精确参数映射 |
| :--- | :--- | :--- | :--- |
| **1. 输配电价（含交叉补贴/容需电价）** | 充电电量是否收取？适用电压等级及单一制/两部制标准（元/MWh）是多少？是否存在需量/容量固定电费？ | 放电电量是免收、收取，还是按对应充电输配电价**相应退减**（“充收放退”实质形成损耗电量过网费）？ | 充电收取每 MWh 单价计入 `+charge_surcharge`；放电退减计入 `+discharge_adder`，放电收取则计入 `-discharge_adder` |
| **2. 上网环节线损费用** | 充电电量是否收取？按实时购电价乘综合线损率 $\lambda_{\text{chg}}$ 计收，还是按固定元/MWh 计收？ | 放电电量是否同样收取线损费用、冲抵或免收？适用比例 $\lambda_{\text{dis}}$ 或定额为多少？ | 充电比例费率映射 `--charge-loss-rate`；放电比例费率映射 `--discharge-loss-rate`；定额部分计入对应 `surcharge` / `adder` |
| **3. 系统运行费用** | 充电电量是否分摊系统运行费？目标省份近期月度公布标准及波动区间（元/MWh）是多少？ | 放电电量是否收取、退减或免收系统运行费？具体标准（元/MWh）是多少？ | 充电收取计入 `+charge_surcharge`；放电收取计入 `-discharge_adder`，放电退减计入 `+discharge_adder` |
| **4. 政府性基金及附加** | 充电电量是否全免、全额收取，还是仅对净下网损耗电量收取？现行标准（元/MWh）是多少？ | 放电电量是否同样收取、退减或免收政府性基金及附加？现行标准（元/MWh）是多少？ | 充电收取计入 `+charge_surcharge`；放电收取计入 `-discharge_adder`，放电退减计入 `+discharge_adder` |

**强制参数计算公式与披露要求**：
- 对单位电量成本而言，设充电定额费用合计数为 $S_{\text{chg}} \ge 0$（元/MWh），放电侧收支净调整量为 $A_{\text{dis}} = \text{放电退减合计数} - \text{放电收费合计数}$（元/MWh，正数表示放电净退回、负数表示放电额外扣费）：
  - 有效充电价：$p^{\text{eff}}_{\text{chg},t} = p^{\text{raw}}_t \cdot (1 + \lambda_{\text{chg}}) + S_{\text{chg}}$
  - 有效放电价：$p^{\text{eff}}_{\text{dis},t} = p^{\text{raw}}_t \cdot (1 - \lambda_{\text{dis}}) + A_{\text{dis}}$
  - 单次周期套利毛净利：$\sum p^{\text{eff}}_{\text{dis},t} p^{\text{dis}}_t \Delta t - \sum p^{\text{eff}}_{\text{chg},t} p^{\text{chg}}_t \Delta t$
- 若省级官方最新电价表/细则已给出明确费率，除保留一份“裸节点价差基线（四项参数为 0）”外，**必须加跑一组代入实测四项参数的“扣费后可执行口径”回测**并对照展示差异（例如损耗电量需承担输配电价及双侧均收线损/系统运行费/基金对净收益的压缩幅度）；若当前缺失最新省费率（仅跑裸节点价差），必须显式声明“当前为裸节点价差口径，尚未扣减充放电双侧输配电价/线损/系统运行费/政府性基金及附加，存在高估套利净空间风险”。

### 3.5 `credit-analysis` 路由修正与 4 条报告写作纪律
1. **`credit-analysis` 路由统一更正**（同步修改 `SKILL.md`、`report-contract.md`、`grid-storage-contract.md`、`wind-project-contract.md`）：
   - 将原“自然人征信提取路由给 `credit-analysis`”修正为：**企业人行征信报告与集团银行授信台账的结构化提取与汇总按需路由至 `credit-analysis`（生成 `授信及征信明细.xlsx` 与 `creditbundle.json`）；自然人征信由主模型按征信规则直接提取明细（待后续阶段扩展 `credit-analysis` 支持自然人征信）**。
2. **`grid-storage-contract.md` 新增 4 条刚性写作纪律**：
   - **底线原名核对铁律**：禁止在正文中自编或错位改写“底线 1 至 5”编号，必须严格对应 [report-contract.md](file:///Users/vamlevord/developer/codex-skills/skills/lease-project-scan/references/report-contract.md) 第 2 节五条交叉核验底线原名；存在多版本总投资数据时必须在第 3 节输出同表桥接表，缺失银行流水时必须在第 9 节显式写明按底线 2 处于 `coverage-limited` 缺口状态。
   - **时间基准一致铁律**：所有开工期、并网期、付款截止日均须以报告运行当日（`retrieved_at` 日期）为基准核算，已逾期节点直标“已逾期 X 个月 / X 天”，严禁出现残留历史底稿的“仅剩数月”类错误时态。
   - **错误单元格分码报数**：引用 `workbook_audit.json` 时按 `error_code_counts` 精确列出各错误码数量（区分 `#DIV/0!`、`#VALUE!`、`#REF!` 等），禁止笼统混为一类。
   - **13 节结构刚性完整**：第 0 节（含 C1 纵向情景卡片）、第 4 节《可研报告核心提取与时效性校验》、第 6 节（含收益项处理窄表 `保留|折减|剔除|待材料回测|无法判断`）与第 12 节《项目级访谈 QA》不得省略或并入他节；头部状态栏统一采用 Markdown 引用块 `> 字段：值`。

---

## 第 4 章 模块 2：`scripts/spot_price_backtest.py` 引擎升级精确规格

### 4.1 负电价日“15 分钟交替充放烧电”物理纠偏（P0）
1. **问题根因与数学约束**：在 `_solve_day_lp` 与 `run_full_horizon_rt` 中，当 `dis_prices[t] <= 0` 且 `degradation_cost == 0` 时，尽管 MILP 阻止了同一 15 分钟内同时充放，求解器仍可通过相邻 15 分钟交替 `满充 -> 满放`（仅靠 $1 - \text{RTE}$ 损耗向负电价电网多吞吐电量）虚增正收益。
2. **精确修改位置与参数**：
   - `run_backtest(...)`、`run_series_dispatch(...)`、`run_full_horizon_rt(...)`、`_solve_day_lp(...)`、`_numpy_dp_fallback(...)` 统一新增参数 `no_negative_discharge: bool = True`；
   - CLI 新增开关 `--allow-negative-discharge`（`action="store_true"`，默认 `False`，传入时令 `no_negative_discharge = False`）；
   - `params` 字典记录 `"no_negative_discharge": bool(no_negative_discharge)`。
3. **求解核硬约束实现**：
   - 在 `_solve_day_lp(...)`（L403）当 `no_negative_discharge and not force_exact_one_cycle` 时：构造放电变量逐时段上界向量 `dis_ub = np.where(dis_prices <= 0.0, 0.0, p_max)`，分别填入：
     - `linprog` 的 `bounds`：`[(0.0, p_max)] * n_slots + [(0.0, float(dis_ub[t])) for t in range(n_slots)] + ...`；
     - `milp` 路径（`force_milp=True` 或出现同时充放时）的 `ub` 上界向量中对应 `p_dis[t]` 的上界亦严格取 `dis_ub[t]`。
   - 在 `run_full_horizon_rt(...)`（L778）当 `no_negative_discharge` 时：向量化构造 `dis_ub_all = np.where(dis_all <= 0.0, 0.0, p_max)` 填入全局 `linprog(..., bounds=...)`。
   - 在 `_numpy_dp_fallback(...)`（L516）当 `no_negative_discharge` 且 `dis_prices[t] <= 0.0` 时：跳过所有 `delta < 0`（放电）状态转移分支。
   - 注意：`compute_stress_a` 调用 `_solve_day_lp(..., force_exact_one_cycle=True)` 检验倒挂日被迫满单循环成本，保持 `force_exact_one_cycle=True` 时豁免禁放（否则倒挂且全负电价日会误判无解）。
4. **物理健康审计指标 `chatter_reversals_count`**：
   - 在 `_evaluate_day_metrics` 中统计单日内无零功率停顿的直接充放反转次数：
     `rev_cnt = int(np.sum((p_chg[:-1] > 1e-6) & (p_dis[1:] > 1e-6)) + np.sum((p_dis[:-1] > 1e-6) & (p_chg[1:] > 1e-6)))`
   - 写入每日行字典 `chatter_reversals`，汇总写入 `solver_info["chatter_reversals_count"]`（按 DA 或主运行口径及各情景独立统计），并在 `daily_dispatch_schedule.csv` 末尾新增 `chatter_reversals` 列（保留前 13 列顺序不变）。

### 4.2 充放电双侧有效电价公式升级（`_effective_prices`，L393）
- CLI 新增 `--discharge-loss-rate <float>`（默认 `0.0`，范围 `[0.0, 0.5)`）；
- `params` 增设 `"discharge_loss_rate": discharge_loss_rate` 与 `"fee_mode_label"`；
- 精确计算公式：
  ```python
  chg_eff = raw_prices * (1.0 + charge_loss_rate) + charge_surcharge
  dis_eff = raw_prices * (1.0 - discharge_loss_rate) + discharge_adder
  ```
- 若 `charge_loss_rate == 0 and discharge_loss_rate == 0 and charge_surcharge == 0 and discharge_adder == 0`，设 `fee_mode_label = "裸节点价差口径（未扣充放电双侧输配电价/线损/系统运行费/政府性基金及附加）"`；否则生成精确费率摘要字符串（如 `"含双侧附加: 充损+3.31% / 放损-3.31% / 充附加+272.40 / 放调整+157.10 元/MWh"`）。

### 4.3 原生双文件输入与小时扩频双标记（`load_normalized_prices` & `main`）
1. **CLI 参数校验**：
   - 将原 `--input` 由 `required=True` 改为可选（`default=None`）；
   - 新增 `--da-input <Path>` 与 `--rt-input <Path>`（均可选）；
   - 参数互斥校验：若同时指定 `--input` 与 `--da-input`/`--rt-input`，或三者皆空，则抛出清晰 `ValueError` 并非零退出；
   - `run_backtest(...)` 保持位置/关键字参数向后兼容：`input_path: Path | None = None, out_dir: Path = ..., ..., da_input_path: Path | None = None, rt_input_path: Path | None = None`。
2. **双文件对齐与表头识别**：
   - 重构 `_read_raw_tables` 与列探测 `_detect_columns(headers, forced_role: str | None = None)`：
     - 单表模式（`forced_role is None`）保持原有自动识别；
     - 双文件模式分别以 `forced_role="da"` 读取 `da_input_path`、`forced_role="rt"` 读取 `rt_input_path`，支持仅含通用单价列（`节点价格-平均值`、`实时价格-平均值`、`电价`、`价格`、`price`）的导出表，按 `forced_role` 直接映射到 `da` 或 `rt`；
     - 节点默认名称若表内无独立节点列且未传 `--node`，从文件名尝试提取（优先截取首个 `_` 之后节点段或使用清洗后主文件名）；
     - 将两表解析行按 `(actual_date, slot_idx)` 合并至同一个 `slot_map`。
3. **RT 小时扩频探测补全**：
   - 在 96 点补全循环中对称检查 `rt_non_null`：若 `has_rt_any and len(rt_non_null) == 24 and all(i % 4 == 0 for i in rt_non_null)`，执行 4 倍零阶保持扩频并置 `rt_upsampled = True`（当整表为 `is_hourly` 且 `has_rt_any` 时同样置 `rt_upsampled = True`）；
   - `data_quality` 同时包含 `"da_upsampled_from_hourly": da_upsampled` 与 `"rt_upsampled_from_hourly": rt_upsampled`。

### 4.4 调频容量物理拆分参数（`run_backtest` & `main`）
- 新增 CLI 参数：
  - `--fm-reserved-mw <float>`（默认 `0.0`）
  - `--fm-reserved-ratio <float>`（默认 `0.0`）
- 校验规则：禁止同时传入非零的 `--fm-reserved-mw` 与 `--fm-reserved-ratio`；且须满足 `0.0 <= fm_reserved_mw < power_mw` 与 `0.0 <= fm_reserved_ratio < 1.0`。
- 计算逻辑：
  ```python
  total_power_mw = float(power_mw)
  total_energy_mwh = float(energy_mwh)
  if fm_reserved_ratio > 0.0:
      reserved_ratio = fm_reserved_ratio
      reserved_mw = round(total_power_mw * reserved_ratio, 4)
  else:
      reserved_mw = float(fm_reserved_mw)
      reserved_ratio = round(reserved_mw / total_power_mw, 6) if total_power_mw > 0 else 0.0
  spot_power_mw = total_power_mw - reserved_mw
  spot_energy_mwh = total_energy_mwh * (spot_power_mw / total_power_mw)
  reserved_mwh = total_energy_mwh - spot_energy_mwh
  ```
- 调度优化引擎传入 `spot_power_mw` 与 `spot_energy_mwh`；`params` 中保留 `power_mw = round(spot_power_mw, 4)`、`energy_mwh = round(spot_energy_mwh, 4)`，并新增 `total_power_mw`、`total_energy_mwh`、`fm_reserved_mw`、`fm_reserved_mwh`、`fm_reserved_ratio`。

### 4.5 可选 `--c1-summary`、`--emit-dashboard / --no-dashboard` 与输出回写
1. CLI 参数：
   - `--emit-dashboard`（`dest="emit_dashboard"`, `action="store_true"`, `default=True`）与 `--no-dashboard`（`dest="emit_dashboard"`, `action="store_false"`）；
   - `--c1-summary <Path>`（默认 `None`，指向 `c1_results.json`）。
2. `c1_results.json` 解析规则：
   - 读取 `scenarios[]`，针对本项目生效现货功率 `spot_power_mw` 检查是否存在 `charge_exceeded`/`both_exceeded` 与 `discharge_exceeded`/`both_exceeded`：
     - 取所有超限场景下最小允许满充上限 `charge_limit_mw = min(max(0.0, spot_power_mw - restricted_charge_mw))` 与满放上限 `discharge_limit_mw = min(max(0.0, spot_power_mw - restricted_discharge_mw))`；
     - 无任何超限场景时，标记 `charge_binding = false` / `discharge_binding = false`，看板图层 1 不绘制干扰红线；若传入有效 `c1_results.json` 且某方向 `binding = true`，看板图 2 自动绘制紫色虚线水平限值并附工况说明。
3. **`spot.table.md` 表头增强（`render_spot_table`）**：
   - 首行摘要必须完整回显：节点、容量（存在调频拆分时写 `全站 X MW / Y MWh -> 现货 A MW / B MWh（已扣调频预留 C MW / D MWh）`）、小时扩频标志（仅当 `da_upsampled` 或 `rt_upsampled` 为真时写 `；小时数据扩频(DA=是/否, RT=是/否)`）、求解器、费用口径（`fee_mode_label`）。
4. **自动回写 `file_manifest.json`**：
   - 当 `out_dir.parent.name == "modules"` 且 `(out_dir.parent.parent / "file_manifest.json").is_file()` 时，安全调用 `doc_tool.record_executed_module(out_dir.parent.parent, "spot_backtest", "ready")`（包在宽松 `try/except` 中以免独立单测受阻，但必须测试真实 `modules/spot_backtest` 路径下的成功回写）。

---

## 第 5 章 模块 3：96 点出清电价 × 功率/SOC 双图同轴审计看板规格（`assets/spot_dashboard_template.html`）

### 5.1 离线单文件安全与体量控制规则
1. **零外链 CDN**：HTML 模板不得引用任何 `http://` 或 `https://` 外部 JS/CSS/字体，全部图表使用原生内联 SVG + Vanilla JS。
2. **安全数据注入**：模板仅保留一处占位符 `const D = __DASHBOARD_DATA__;`。Python 侧生成 `json.dumps(payload, ensure_ascii=False, separators=(",", ":"))` 并执行 `.replace("</", "<\\/")` 转义后替换占位符，写出 `<out_dir>/spot_audit_dashboard.html`。
3. **去重紧凑 Payload（控制 455 天 3 情景单文件体积 `< 3.5 MB`）**：
   - 全部 96 点数组数值四舍五入至 **2 位小数**；
   - **电价序列只存一份**（`days_prices`），`scenarios_trace` 不重复存储 DA/RT 价格数组；
   - Stress A 情景在非倒挂日当 `da_causal_baseline` 可用时无需改写其调度曲线——前端若检测到 `day.same_as_base === true`（或服务端仅在 `inv === true` 且未超出合理大小时存储覆写配列，前端按 `base.days[idx]` 零拷贝引用），可将 Stress A 的逐点体积压缩约 95%（全量 455 天总 JSON 可稳定压在 1.6 至 2.5 MB）。

### 5.2 `D` 对象的精确 JSON Schema
```json
{
  "meta": {
    "node": "string",
    "generated_at": "YYYY-MM-DDTHH:MM:SS",
    "date_start": "YYYY-MM-DD",
    "date_end": "YYYY-MM-DD",
    "calendar_days": 181,
    "valid_complete_days": 178,
    "incomplete_days_count": 3,
    "has_da": true,
    "has_rt": true,
    "da_upsampled": true,
    "rt_upsampled": true
  },
  "params": {
    "total_power_mw": 100.0,
    "total_energy_mwh": 200.0,
    "fm_reserved_mw": 20.0,
    "fm_reserved_mwh": 40.0,
    "power_mw": 80.0,
    "energy_mwh": 160.0,
    "usable_energy_mwh": 144.0,
    "dod": 0.9,
    "rte": 0.85,
    "eta_c": 0.921954,
    "eta_d": 0.921954,
    "annual_days": 330.0,
    "max_daily_cycles": 2.0,
    "degradation_cost": 0.0,
    "horizon": "continuous_rolling",
    "no_negative_discharge": true,
    "charge_loss_rate": 0.0,
    "discharge_loss_rate": 0.0,
    "charge_surcharge": 0.0,
    "discharge_adder": 0.0,
    "fee_mode_label": "string"
  },
  "audit_badges": {
    "simul_viol_pts": 0,
    "total_pts": 17088,
    "soc_viol_pts": 0,
    "cycle_viol_days": 0,
    "valid_days": 178,
    "solver": "scipy_highs",
    "milp_days": 7,
    "chatter_reversals": 0,
    "cycle_cap_unenforced": false
  },
  "c1_limits": {
    "present": false,
    "charge_binding": false,
    "discharge_binding": false,
    "charge_limit_mw": null,
    "discharge_limit_mw": null,
    "note": ""
  },
  "scenarios_summary": [
    {
      "key": "da_causal_baseline",
      "label": "日前可执行基准 (DA Baseline)",
      "status": "computed",
      "sample_revenue_wan": 868.25,
      "annual_revenue_wan": 1609.67,
      "non_causal_upper_bound": false,
      "note": "..."
    }
  ],
  "days_prices": [
    {
      "i": 0,
      "d": "2026-01-01",
      "m": 1,
      "inc": false,
      "has_neg": true,
      "has_zero": false,
      "spread_da": 554.01,
      "spread_rt": 482.10,
      "high_spread": false,
      "da": [96],
      "rt": [96]
    }
  ],
  "scenarios_trace": {
    "da_causal_baseline": {
      "available": true,
      "reason": "",
      "kpis": {
        "sample_rev_wan": 868.25,
        "annual_rev_wan": 1609.67,
        "chg_mwh_total": 58102.4,
        "dis_mwh_total": 49387.0,
        "realized_rte_pct": 85.0,
        "avg_daily_cycles": 1.53,
        "residual_energy_mwh": 0.0
      },
      "monthly": [
        {
          "ym": "2026-01",
          "valid_days": 31,
          "avg_spread_da": 380.2,
          "avg_spread_rt": 410.5,
          "chg_mwh": 10200.0,
          "dis_mwh": 8670.0,
          "avg_cycles": 1.55,
          "rev_wan": 145.2,
          "inverted_days": 1
        }
      ],
      "days": [
        {
          "inv": false,
          "milp": true,
          "chatter": 0,
          "rev": 94033.37,
          "chg_mwh": 350.0,
          "dis_mwh": 297.5,
          "cyc": 1.79,
          "soc0": 0.0,
          "soc96": 0.0,
          "be_price": -44.2,
          "pc": [96],
          "pd": [96],
          "soc": [96],
          "same_as_base": false
        }
      ]
    },
    "rt_upper_bound": { "...": "..." },
    "stress_a_passive_inverted": { "...": "..." }
  }
}
```
注：`be_price` 为当日保本放电等效原始门槛价（元/MWh），若当日无充电则置 `null`；有充电时计算当日有效充电加权均价 $\bar{P}_{\text{chg,eff}} = \frac{\sum p^{\text{eff}}_{\text{chg},t} p^{\text{chg}}_t \Delta t}{\sum p^{\text{chg}}_t \Delta t}$，反算原始出清价保本线：
$$\text{be\_price} = \frac{\bar{P}_{\text{chg,eff}} / \text{RTE} + c_{\text{deg}} - A_{\text{dis}}}{1 - \lambda_{\text{dis}}}$$

### 5.3 页面视觉结构与双图同轴防重叠规范（零歧义几何规格）

1. **Header + 4 红线徽章 + 情景切换器**：
   - 副行展示：节点、全站与现货拆分功率/容量、DoD/RTE、运行模式（`continuous_rolling` / `daily_reset`）、小时扩频状态、收费口径（`fee_mode_label`）。
   - 4 枚红线徽章：
     - `同时充放违约: {simul_viol_pts} / {total_pts} 点`（`=0` 绿，`>0` 红）
     - `SOC 越界违约: {soc_viol_pts} / {total_pts} 点`（`=0` 绿，`>0` 红）
     - `日循环超限: {cycle_viol_days} / {valid_days} 天`（`=0` 且 `not cycle_cap_unenforced` 绿，否则红）
     - `求解与抗锯齿: {solver} · MILP {milp_days}天 · 反转 {chatter_reversals}次`（若 fallback 或 `chatter_reversals > 0` 或允许负电价放电则橙/红警告）
   - 情景切换胶囊：`DA 可执行基准`、`RT 理论上限(非因果)`、`Stress A(倒挂被动)`；不可用情景（如 RT-only 样本下的 DA 基准）按钮置灰并附悬浮不可用原因，切换情景后 KPI、左侧列表、图表、分月表同步更新且尽量保持当前选中日期索引。
2. **顶部 6 张 KPI 卡**（随所选情景实时联动）：
   - `有效交易日 / 缺失日`、`所选情景样本净收益(万元)`、`年化净收益(万元 · {annual_days}天)`、`累计充电 / 放电(MWh) & 实测均效`、`样本日均等效循环(次/日)`、`期末结转余能(MWh · 收益计0)`。
3. **左侧 235px 日期审计侧栏**：
   - 7 个互斥筛选按钮：`全部`、`倒挂日`、`负/0电价日`、`高价差日(Top10%)`、`跨日结转日(SOC_end>0)`、`MILP纠偏日`、`不完整日`；
   - 日期模糊搜索框（如 `2026-01`、`02-18`）、当前筛选数量、日列表（显示日期 + 当日净收益元 + 彩色状态徽章 `倒挂` / `负价` / `结转` / `缺失`）；
   - 右上支持 `← 上一天`、`下一天 →` 按钮及全局键盘 `ArrowLeft` / `ArrowRight` 切换。
4. **主区右栏双图逐像素同轴坐标规范**：
   - 两张 SVG 均锁定 `viewBox` 宽度 **`W = 1220`**，且左右留白严格锁死 **`pad = { l: 64, r: 86, ... }`**（绘图区净宽 `pw = 1070`），第 `t`（`0` 至 `95`）个 15 分钟切片中心横坐标统一为：
     `xOf(t) = 64 + (t + 0.5) / 96 * 1070`，柱宽 `colW = 1070 / 96`（约 `11.15px`）。
   - **图 1（上，`viewBox="0 0 1220 220"`，`pad.t = 20, pad.b = 22`，96 点出清电价，单位：元/MWh）**：
     - 纵轴自适应当日 DA 与 RT 极值（并保证包含 `0` 与 `be_price`，上下留 `8%` 边距）；
     - 背景层先绘特殊电价带：对任意时段满足 `min(da[t], rt[t]) < 0`（或单侧 `< 0`）铺浅红 `#fee2e2`（`opacity=0.65`），严格 `== 0` 铺浅绿 `#dcfce7`（`opacity=0.65`）；
     - 水平绘 `0 元/MWh` 实线 `#94a3b8` 与当日保本放电门槛虚线 `#d97706`（`stroke-dasharray="5 3"`，右端标注 `保本线 XXX 元/MWh`）；
     - 若同时有 DA 与 RT，在两条折线间绘制半透明差值带 `#e2e8f0`（`opacity=0.45`）；然后绘制 `DA 出清价`（深蓝实线 `#1d4ed8`，`stroke-width="2.0"`）与 `RT 出清价`（紫红虚线 `#9333ea`，`stroke-width="1.6"`，`stroke-dasharray="4 3"`）；RT-only 时隐藏 DA 图层并在右上显示徽标 `RT-only`；
     - 左轴标注电价刻度，右轴留空保持对齐；底部不重复冗余时刻标签或仅画细刻度线，X 轴时间整点标签（`00:00`、`02:00` ... `24:00`）统一置于图 2 底部形成整体阅读收口。
   - **图 2（下合图，`viewBox="0 0 1220 330"`，`pad.t = 22, pad.b = 28`，96 点充放电功率 × 连续 SOC 双轴合图）**：
     - **5 线共格锁定 + 上下 12% 呼吸带**：
       - 左轴（功率 MW）数据全跨度映射为 `[-1.15 * P_max, +1.15 * P_max]`，确保 `±P_max` 线上下各有充足呼吸留白；
       - 右轴（电池余量 `E_t`）严格将 `0 MW` 线对应 `50% E_max`、`+P_max` 线对应 `100% E_max`、`-P_max` 线对应 `0% E_max`：线性公式为 `syOf(soc_mwh) = pad.t + ph * (0.5 - (soc_mwh / E_max - 0.5) / 1.15)`（即 `100% E_max` 与 `+P_max` 严格共用同一像素高度 `y`，`0% E_max` 与 `-P_max` 严格共用同一像素高度 `y`）。
     - **左/右双轴色系分离**：
       - 左轴：顶标题 `功率 (MW)`；`+P_max` 与 `+0.5 P_max` 用蓝色 `#1d4ed8`、`0` 用深灰 `#475569`、`-0.5 P_max` 与 `-P_max` 用橙色 `#c2410c`；
       - 右轴：顶标题 `余量 MWh (%)`；统一用深青绿 `#0f766e`，5 档格式 `"{MWh} ({pct}%)"`（如 `144 (100%)`、`108 (75%)`、`72 (50%)`、`36 (25%)`、`0 (0%)`）。
     - **严格四层 Z-Order（禁止擅自调换）**：
       - **Layer 1（网格与条件 C1 限值）**：5 条网格线 `#e2e8f0`（`0 MW / 50%` 线略深 `#94a3b8`）；仅当 `c1_limits.present && c1_limits.charge_binding` 时绘 `+charge_limit_mw` 紫色虚线 `#7c3aed`（`stroke-dasharray="5 3"`）并附右侧文字标注 `C1限充 XX MW`，`discharge_binding` 时绘 `-discharge_limit_mw` 紫色虚线；未触发限值时绝不绘制额外红/紫线；
       - **Layer 2（退后功率柱 `<g id="layerPower">`）**：充电向上（`y = yOf(pc[t])` 至 `yOf(0)`，`fill="#3b82f6" fill-opacity="0.26"` + 细边 `stroke="#2563eb" stroke-opacity="0.45"`）；放电向下（`y = yOf(0)` 至 `yOf(-pd[t])`，`fill="#f97316" fill-opacity="0.26"` + 细边 `stroke="#ea580c" stroke-opacity="0.45"`）；若当前为 `stress_a_passive_inverted` 且当日 `inv === true`，对强调用柱叠加 SVG 细斜纹 `<pattern id="diagRed">` 并加 `#dc2626` `1.2px` 边框；
       - **Layer 3（白边隔离 SOC 前景折线 `<g id="layerSoc">`）**：完整日先绘 `5.0px` 纯白描边（`stroke="#ffffff" stroke-linecap="round" stroke-linejoin="round"`），再叠绘 `2.6px` 深青绿主线（`stroke="#0f766e"`），**严禁任何 SOC 面积填充 `<polygon>`**；缺失/不完整日改为 `2.2px` 灰虚线 `#64748b`（`stroke-dasharray="6 4"`）并于中央绘白底灰框胶囊 `缺失日 · 余量冻结于 XX.X MWh`；
       - **Layer 4（端点胶囊与悬停聚焦）**：左端 `(pad.l, syOf(soc0))` 与右端 `(W - pad.r, syOf(soc96))` 绘制空心/实心圆点与紧凑白底青框胶囊（`fill="rgba(255,255,255,0.94)" stroke="#0f766e"`），自动防撞逻辑：`soc0/soc96 > 0.80 * E_max` 时胶囊放在圆点**下方 `+18px`**，`soc0/soc96 < 0.20 * E_max` 或其余情况放在圆点**上方 `-14px`**（保证永不压线或被画布边缘裁切）；当 `soc96 > 0.01` 时右端胶囊附 `跨日结转` 角标。
     - **联动交互与图例切换**：
       - 合图上方单行图例分为左（功率：`充电(向上)`、`放电(向下)`、`C1限值`、`Stress A强调用`）右（余量：`SOC折线`、`期初/期末结转端点`）两组，点击按钮切换对应 `<g>` 显示/隐藏；
       - 鼠标滑过任一图任意横坐标，计算最近 `t ∈ [0, 95]`：双图同步移动垂直十字准星；合图仅将第 `t` 根功率柱 `fill-opacity` 从 `0.26` 提亮至 `0.85` 并在 SOC 曲线对应点显示高亮圆环；图 1 同步点亮 DA 与 RT 高亮圆点；单一悬浮 Tooltip 同框显示 9 项字段：`时段 (HH:MM - HH:MM)`、`DA 出清价`、`RT 出清价`、`DA - RT 偏差`、`充电功率 MW`、`放电功率 MW`、`时段末 SOC (MWh / %)`、`本 15 分钟净现金流(元)`、`当日累计已实现收益(元)`。
5. **底部双汇总表**：
   - 表 1：**6 层标准情景汇总表**（直接消费 `scenarios_summary`，与 `spot.table.md` 完全同源）；
   - 表 2：**分月运行审计汇总表**（按所选情景消费 `monthly[]`：月份、有效天数、月均 DA 峰谷极差、月均 RT 峰谷极差、月充电 MWh、月放电 MWh、日均等效循环、月实现净收益万元、倒挂天数）。

---

## 第 6 章 模块 4：`doc_tool.py`、`grid_access_c1.py` 与 `workbook_audit.py` 修复规格

### 6.1 `scripts/doc_tool.py` 五项修复
1. **`_CATEGORY_DIR_RE` 与 `_detect_multi_project` 防误判（L48 - L58 & L208 - L231）**：
   - 将 `_CATEGORY_DIR_RE` 扩展为兼容编号前缀与 `--` / `-` / `：` / 空格 + 主体名的标准尽调分类目录，覆盖关键词组：
     `承租人|担保人|保证人|实控人|借款人|业主|EPC|总包|运营方|运维方|管理人|项目资料|项目材料|项目文件|项目手续|核心资料|基础资料|前期资料|财务|财报|审计|征信|合规|批复|备案|核准|纳规|接入|电网|可研|合同|协议|电价|测算|设备|土地|用地|选址|房产|附件|清单`
     正则形态：
     ```python
     _CATEGORY_DIR_RE = re.compile(
         r"^(?:\d+[、.\s_-]*)?(?:承租人|担保人|保证人|实控人|业主|EPC|总包方?|运营方?|运维方?|项目资料|项目材料|项目文件|项目手续|基础资料|核心资料|前期资料|支持性文件|财务报表?|财报|审计报告?|征信报告?|合规文件|批复文件|备案文件|接入系统?|电网资料|可研文件|合同协议|电价资料|测算文件|设备资料|土地资料|用地资料|房产资料|附件)(?:(?:\s*(?:--|-|：|:|_|—)\s*).+)?$",
         re.IGNORECASE,
     )
     ```
   - 在 `_detect_multi_project` 中修改判定条件：若 `is_cat` 为真且 `not has_cap`（即文件夹名称属于上述尽调角色/分类目录且目录名本身不含不同电站容量标识），**不得**再因内部包含 `>= 2` 类支柱文件而误判为独立子项目；仅当存在 `>= 2` 个**非分类目录**各自满足 `has_cap or len(pillars_hit) >= 2` 时，才返回 `multi_project_detected = True`。
2. **`PRIOR_DERIVED_PATTERNS` 扩容防历史稿回流（L38 - L46）**：
   - 在现有精确规则基础上，增补以下匹配模式（严格控制边界，绝不误杀一手合同/可研/清册/征信/年报）：
     ```python
     re.compile(r".*尽职调查报告.*\.(?:docx?|pdf|md)$", re.IGNORECASE),
     re.compile(r".*项目调查报告.*\.(?:docx?|pdf|md)$", re.IGNORECASE),
     re.compile(r".*评审会汇报.*\.(?:docx?|pptx?|pdf|md)$", re.IGNORECASE),
     re.compile(r".*核验报告.*\.(?:md|docx?|pdf)$", re.IGNORECASE),
     re.compile(r".*核验结果.*\.(?:xlsx?|csv|md)$", re.IGNORECASE),
     re.compile(r".*造价整理.*\.(?:xlsx?|xls)$", re.IGNORECASE),
     ```
3. **通用集合目录名 `slug` 父目录增强**：
   - 新增 `_GENERIC_DIR_NAMES = frozenset({"项目材料", "项目资料", "资料清单", "项目文件", "资料", "files", "docs", "materials"})`；
   - 在 `run_probe` 构造单目录输出 `slug` 时，将目录名脱去外围 `[]` / `【】` 后若命中 `_GENERIC_DIR_NAMES` 且 `target_path.parent != target_path` 且父目录非禁用根目录（`not is_forbidden_directory(target_path.parent)`），则取 `_sanitize_slug(f"{target_path.parent.name}_{cleaned_name}")`；否则维持 `_sanitize_slug(cleaned_name)`。
4. **重复文件未读页统计去重 + `record-module` 原子回写**：
   - 在 `run_probe` 计算 `run.coverage.unread_low_text_pages_count` 时，按文件 `sha256` 去重：同一哈希组仅计首个（非隐藏、非重复标记）代表文件的 `unread_low_text_pages` 页数，`unread_low_text_pages` 数组保持完整可读或在每项附 `"duplicate_of_counted": true`（计数不重复累加）；
   - 新增公有函数 `record_executed_module(run_dir: Path, module_name: str, status: str, reason: str | None = None) -> dict[str, Any]`，读写 `run_dir / "file_manifest.json"` 并通过 `_write_json_atomic` 写入 `manifest["run"]["executed_modules"][module_name] = {"status": status, ...}`；
   - 新增 CLI 子命令：`doc_tool.py record-module --run <dir> --module <name> --status <ready|skipped|failed> [--reason <str>]`。
5. **视觉渲染目录默认值整理**：
   - 在 `doc_tool.py` CLI 帮助文案与 `SKILL.md` 中将推荐 `--out-dir` 统一指引为 `<run_dir>/_work/visual_check/`（保留传参全权覆盖，不影响显式调用方）。

### 6.2 `scripts/grid_access_c1.py` 两项修复
1. **清洗输出表 `~` 波浪号（`render_c1_table`，L599）**：
   - 新增辅助函数 `_sanitize_table_cell(text: str) -> str`：将全角或半角 `~` 统一规范为带空格的 ` - `（压缩多余空格），在 `render_c1_table` 渲染 `scenario_id`、`period_mode`、`monitored_element`、`composite_status_cn` 时强制应用，彻底杜绝 `c1.table.md` 向正文引入波浪号。
2. **大表分层摘要（`render_c1_table` 与 `main`）**：
   - `render_c1_table(scenarios: list[dict[str, Any]], full_table: bool = False) -> str`，`main()` 新增 `--full-table`（`action="store_true"`，默认 `False`）；
   - 当 `len(scenarios) <= 12 or full_table` 时保持全量逐行输出；
   - 当 `len(scenarios) > 12 and not full_table` 时按以下顺序筛选展示行：
     1. 全部非 `"within_limit"` 行（即所有超限与边界行，按严重程度与最大负载率降序）；
     2. 从剩余 `"within_limit"` 行中选取最大负载率（`max(charge_util, discharge_util)`）最高的 **Top 5** 行；
     3. 若还有剩余通过行（设数量为 `rem_cnt > 0`），追加 1 行结构化汇总行（该行不引入额外锚点冲突数字以外的无意义编号）：`| SUMMARY-PASS | - | 其余 {rem_cnt} 项双向通过工况（全量明细见 c1_results.json） | - | - | - | - | 双向通过 | 0 |`；
   - 注意：`c1_results.json` 始终保存完整全量 `scenarios[]`，且 `build_anchors()` 照常按已输出规则生成；**务必核验**：由于 `report_lint.py` HB6 会核对 `c1.table.md` 与正文 `<!-- engine:c1 -->...<!-- /engine -->` 的数字多重集，上述 `render_c1_table` 本身即直接写出 `c1.table.md`，只要模板与正文原样嵌入 `c1.table.md`，HB6 多重集天然精确一致。
3. **自动回写 manifest**：输出至 `<run_dir>/modules/grid_access/` 时自动调用 `record_executed_module(run_dir, "grid_access", "ready")`。

### 6.3 `scripts/workbook_audit.py` 增量完善
1. 计算 `error_code_counts: dict[str, int]`（统计 `#DIV/0!`、`#VALUE!`、`#REF!`、`#NAME?`、`#N/A`、`#NUM!` 等各类错误单元格个数），写入 `workbook_audit.json` 与 `workbook_audit.md` 摘要头部。
2. 输出至 `<run_dir>/modules/feasibility/` 时自动调用 `record_executed_module(run_dir, "feasibility", "ready")`。

---

## 第 7 章 模块 5：`scripts/report_lint.py` 门禁补漏精确规格

### 7.1 升级 HB4：按资产类型核验核心二级章节覆盖（`_check_hb4_heading_hierarchy`，L708）
- 函数签名扩展为 `_check_hb4_heading_hierarchy(segments, asset_type, manifest)`：
  - 保留原有 3 条通用核心校验（Takeaway / 风险 / 证据）作为硬阻断；
  - 当 `asset_type == "grid_storage"` 时，增设大储专属二级章节列表（共 11 组关键词模式）：
    1. `文件读取`（`文件读取|覆盖边界`）
    2. `交易主体`（`交易主体|项目全貌`）
    3. `资产/合规`（`项目资产|合规|建设条件`）
    4. `可研核验`（`可研|可行性|时效性`）
    5. `接入与C1`（`接入|潮流|C1`）
    6. `收益与回测`（`收益|测算|回测`）
    7. `运营兜底`（`运营|运维|兜底`）
    8. `政策扫描`（`政策|市场机制`）
    9. `担保与征信`（`担保|征信|主体实力`）
    10. `补材料`（`补材料|待核验|前置条件`）
    11. `访谈QA`（`访谈|QA`）
  - 判定级别：若 `manifest` 存在且 `manifest.get("run", {}).get("mode") in ("standard", "deep")`，缺失上述任一组计入 **HB4 硬阻断**；若无 `manifest` 或 `mode == "quick_takeaway"`，对缺失项记为软告警（`SW-SECTION`，不破坏现有极简单测夹具）。

### 7.2 升级 HB5：捕获引擎表与中文地名间的裸 `~`（`_check_hb5_math_and_tilde`，L760）
- 新增中文实体连接波浪号正则：
  `_CJK_TILDE_RE = re.compile(r"[\u4e00-\u9fff]\s*(?<!~)~(?!~)\s*[\u4e00-\u9fff]")`
- 将波浪号检测由原先仅检查 `seg.kind == "prose"` 扩展为检查 **`seg.kind in ("prose", "engine_block")`**（继续跳过 `fenced_code`、`inline_code`、`math_block`）；
- 每行先剥离 `_URL_RE` 与 `_TILDE_PATH_RE`，再同时检验 `_PROSE_TILDE_RE` 与 `_CJK_TILDE_RE`，命中任一即记为 **HB5 硬阻断**（提示将 `~` 替换为 `至` 或 ` - `）。

### 7.3 升级 HB2：`partial_final` 下校验已声明 `ready` 引擎的物理实存（`_check_hb2_status_header`，L570）
- 将“核对状态头 `专业模块` 中声明为 `ready` 的引擎模块”提前到 `if stage_val.lower() != "final": return issues` **之前**执行（覆盖 `final` 与 `partial_final` 两种阶段）：
  - 若 `专业模块` 字段出现 `(?:grid_access|c1)\s*(?:\(\s*ready\s*\)|[:：]?\s*ready)`，但 `run_dir` 下既无 `modules/grid_access/c1_results.json` 且 `manifest.run.executed_modules` 中也无 `grid_access`，触发 **HB2 硬阻断**；
  - 同理覆盖 `spot_backtest`（校验 `modules/spot_backtest/backtest_summary.json` 或 `executed_modules["spot_backtest"]`）与 `feasibility`（校验 `modules/feasibility/workbook_audit.json` 或 `executed_modules["feasibility"]`）；
  - 当所有 `planned_modules` 均已在 `executed_modules` 中标记 `ready` 但 `报告阶段` 仍写成 `partial_final` 时，在 `soft_warnings` 给出提示（仅告警不阻断，允许存在未读扫描页时人工保守降级 `partial_final`）。

### 7.4 新增 SW3 软告警：时态倒挂与证据前缀错编（`_check_sw3_temporal_and_id_prefix`）
1. **基准日期推断**：按优先级从 `evidence_index.csv` 全部非空 `retrieved_at`（`YYYY-MM-DD`）取最大值，其次从 `run_dir.name` 末尾匹配 `20\d{6}`，再缺省取 `dt.date.today()`，得到 `ref_date`。
2. **过期未来时态检测**：在 `prose` 与 `engine_block` 分段扫描正则：
   `re.compile(r"(?:距|距离)\s*(20\d{2})[-/年](\d{1,2})[-/月](\d{1,2})日?[^。；\n]{0,16}(?:仅剩|尚余|还有|不足|未到期)")`
   解析目标日期，若非法日期跳过，若 `target_date < ref_date`，触发 `rule_id="SW3"`（`stale_relative_date_claim`）软告警。
3. **证据 ID 前缀语义校验**：遍历 `evidence_index.csv` 每一行，设 `eid = row["id"].upper()`、`stype = row["source_type"].lower()`：
   - `stype == "local"` 且 `eid.startswith("E-")` → 触发 `SW3`（提示本地一手材料应使用 `F-` 前缀，`E-` 仅限引擎/在线检索来源）；
   - `stype in ("engine", "web")` 且 `eid.startswith("F-")` → 触发 `SW3`。

---

## 第 8 章 模块 6：行数预算与 8 组单元测试矩阵

### 8.1 `tests/test_contract_docs.py` 更新
- 将 `test_total_production_line_budget` 总生产代码行数门禁由 `6000` 调整至 **`6500`**（`docs_total <= 1000` 保持不变）；
- 新增 `test_spot_dashboard_template_contract`：验证 `assets/spot_dashboard_template.html` 文件存在、包含 `__DASHBOARD_DATA__`、且全文零外链 CDN（禁止 `<script src="http` 与 `<link href="http`）。

### 8.2 新增合成单元测试清单（全部使用匿名合成 fixture，严禁含真实主体名或本地个人路径）

| 组别 | 目标测试文件 | 验证核心断言 |
| :---: | :--- | :--- |
| T1 | `tests/test_spot_price_backtest.py` | 负电价日（如连续 `-40 元/MWh` + `200 元/MWh` 高峰）默认 `no_negative_discharge=True` 时，`chatter_reversals_count == 0` 且负价时段 `p_dis == 0`；传入 `--allow-negative-discharge` 时复现对比差异且 Stress A 仍可求解 |
| T2 | `tests/test_spot_price_backtest.py` | `--da-input` + `--rt-input` 双文件独立传入（宽表/长表组合）自动外连接对齐，缺失时段判为 `incomplete_day`，且 24 点 RT 正确标记 `rt_upsampled_from_hourly == True` |
| T3 | `tests/test_spot_price_backtest.py` | `--fm-reserved-mw` 与 `--fm-reserved-ratio` 互斥校验与等比例 80/160 拆分结果验证；充放电双侧四项费用参数（含 `--discharge-loss-rate`、充收放退净额、裸节点口径提示文本）数学断言 |
| T4 | `tests/test_spot_price_backtest.py` | `spot_audit_dashboard.html` 写出与正则提取 `const D = ...;` 成功 `json.loads`、含 `</script>` 节点名转义安全、RT-only 样本 DA 灰显状态、`--c1-summary` 正确注入 `c1_limits`、双情景体积/结构校验 |
| T5 | `tests/test_doc_tool.py` | 含 `1、承租人--测试主体`、`3、担保人--测试乙`、`6、项目资料` 目录不误报多项目；扩展 `PRIOR_DERIVED_PATTERNS` 精准拦截 `普通业务尽职调查报告.docx` / `造价整理.xlsx` / `评审会汇报.docx` 且对 `可行性研究报告.pdf` / `设备材料清册.pdf` 零误杀；`[项目材料]` 拼接父目录 `slug`；重复组未读页不重复累加；`record-module` 正确落盘 |
| T6 | `tests/test_grid_access_c1.py` | 线路名称含 `A~B单回` 在 `c1.table.md` 自动清洗为 `A - B单回`；超过 12 行工况时默认输出全部超限 + Top 5 通过 + `SUMMARY-PASS` 行，传 `--full-table` 时全量展开，且两者均与 `c1_results.json` 自洽 |
| T7 | `tests/test_report_lint.py` | HB4 在 `asset_type="grid_storage"` + `standard` 模式下检出缺失第 4/12 节；HB5 检出 `engine_block` 内 `甲~乙单回` 与正文中 `2026~2027` 裸波浪号；HB2 在 `partial_final` 下检出伪造 `spot_backtest(ready)`（无 JSON 时阻断）；SW3 检出 `距 2026-09-01 仅剩数月`（参考日 `2026-11-26`）及 `local` 误用 `E-` 前缀 |
| T8 | `tests/test_contract_docs.py` | 全量文档链接、禁用 token、`6500` 行生产预算、模板离线与占位符断言全绿 |

---

## 第 9 章 新 Session 执行流水线、验收门禁与 Re-plan 红线

### 9.1 分阶段实施顺序
1. **Phase 1（M1 文档与合同校准）**：更新 `SKILL.md` 与 5 份 `references/*.md`，完成政策前置、南网 2026 容量拆分与充放电双侧四项费用核验矩阵、`credit-analysis` 路由及书写纪律。
2. **Phase 2（M2 + M3 回测引擎与双图审计看板）**：开发 `assets/spot_dashboard_template.html` 并改造 `scripts/spot_price_backtest.py`（先完成内核数学修复与 schema 输出，再完成模板注入与双文件/拆分/C1 参数对接）。
3. **Phase 3（M4 探针与接入/工作簿修复）**：改造 `scripts/doc_tool.py`、`scripts/grid_access_c1.py`、`scripts/workbook_audit.py`。
4. **Phase 4（M5 门禁补漏）**：改造 `scripts/report_lint.py`（HB4/HB5/HB2/SW3）。
5. **Phase 5（M6 测试扩展、多项目实测与浏览器可视化验收）**：补齐全部 8 组单测 → 跑全量测试套件 → 在本地 3 个代表性真实项目（只读目录）执行引擎与看板实测 → 用 `ego-browser` 打开生成 HTML 做无报错交互核验。

### 9.2 强制验收命令与通过标准
1. **全量单元测试**：
   ```bash
   /usr/bin/python3 -m unittest discover -s /Users/vamlevord/developer/codex-skills/skills/lease-project-scan/tests -v
   ```
   标准：全部测试 PASS（0 failure / 0 error），生产代码总行数 `<= 6500`、文档总行数 `<= 1000`。
2. **三大代表性本地项目只读实测（输出统一落入 `/tmp/lps_v34_smoke/`，严禁污染项目原目录）**：
   - **斯拓恩碧山站**（双文件 178 天 + 80MW/160MWh 拆分对照 + C1 限值注入）：
     - 验证 `doc_tool.py probe` 报 `multi_project_detected=false` 且拦截造价整理/旧尽调稿、`slug` 包含主体标识、重复组未读页去重；
     - 验证 `spot_price_backtest.py --da-input ... --rt-input ... --c1-summary ...` 与 `--fm-reserved-mw 20` 两组结果中 `chatter_reversals_count == 0`、负电价日无锯齿放空、`spot.table.md` 正确回显扩频与裸口径/拆分参数；
     - 验证 `grid_access_c1.py` 产出零波浪号、分层精简 `c1.table.md`（且与最新 `report_lint.py` 复跑此前斯拓恩报告时精确捕获全部旧缺陷）；
   - **甘肃白银（DA+RT 455 天大样本）**：验证生成的单文件 HTML 体积 `< 3.5 MB`，跨日结转筛选器、分月表与 `00:00`/`24:00` 端点胶囊无重叠；
   - **忻州五台县（RT-only 179 天）**：验证 DA 情景灰显不可用、图 1 仅绘 RT 折线与 `RT-only` 徽标、无任何 JS 异常。
3. **浏览器真机端到端检查（`ego-browser`）**：打开至少两份生成后的 `spot_audit_dashboard.html`（双市场含负电价日 + RT-only 样本），核验零 console error、左右双轴无遮挡、悬停十字准星与单柱提亮联动正常、图例显隐切换与情景切换胶囊正常工作。

### 9.3 Re-plan if（执行期触发任一条即暂停回退规划）
1. 开启 `no_negative_discharge=True` 后，在甘肃白银或忻州五台县无负电价历史区间出现 `> 0.01%` 非预期偏差（需重新核对 `<= 0` 与 `< 0` 对零电价区间的边界影响）；
2. 455 天 3 情景完整 96 点数据注入后，尽管启用了去重价格数组与 Stress A 基准引用，HTML 体积仍超过 `5 MB` 或日期切换明显卡顿（需切换为整数定点数缩放数组）；
3. 扩展后的 `PRIOR_DERIVED_PATTERNS` 在 5 个本地真实验收项目上误杀任何一手原始合同、可研、接入报告、设计图纸或官方文件；
4. 生产代码改动完成后总行数仍超出 `6,500` 行预算（须精简模板生成胶水或抽离非必要冗余代码，不得削减测试）。
