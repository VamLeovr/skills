# `lease-project-scan` v3.4.1 收口补丁设计文稿

- **文档版本**：v3.4.1 Patch Spec
- **适用基线**：`/Users/vamlevord/developer/codex-skills` v3.4 工作区（生产代码当前 `6,370 / 6,500` 行，文档 `676 / 1,000` 行；69 项单测全绿）
- **生成日期**：2026-11-28
- **核心目标**：一次性收口斯拓恩 `deep` 模式实测暴露的 4 项工具链与流程缺陷（P1 至 P4），控制全部生产代码严格在既有 `6,500` 行门禁以内，验证全绿后由用户确认锁版提交并打标签 `lps-v3.4`。

---

## 第 1 章 补丁背景与修改文件清单

### 1.1 问题来源
v3.4 在斯拓恩 `deep` 模式全链路实测通过（`33/33` 锚点闭合、`263/263` 引用闭合、`exit 0`），同时检出 4 项必须收口的短板：
1. **P1**：`report_lint.py` 扫描 `modules/**/*.json` 时会把多组现货对照目录（如 `spot_backtest_baseline` / `spot_backtest_fm_split`）视作主 `spot_backtest` 重复比对，触发 HB6 假失败。
2. **P2**：`spot_price_backtest.py` 接入 `--c1-summary` 时仅作看板限值叠加，未明确声明“LP 未硬截断”，也缺少面向高负荷夏大窗口的可选硬截断压测开关。
3. **P3**：`spot_price_backtest.py` 将正常的谷段充电结束立即进入峰段放电误计为 `chatter_reversals`，造成 `反转 25 次` 的误告警。
4. **P4**：本次全靠 `deep` 模式独立复核才兜住的三类高频漏检（关键合同签章页未渲染导致误判“未签章打印件”、工作簿隐蔽非零收入行与 5 类候选项漏回查、自然人征信遗漏汽车融资租赁与配偶内部互保识别），须前置固化至 `standard` 主流程。

### 1.2 涉及文件清单与行数边界
| 文件路径（相对 `skills/lease-project-scan/`） | 模块 | 行数预估增量 | 说明 |
| :--- | :---: | :---: | :--- |
| `scripts/report_lint.py` | P1 | +35 行 | 支持 `<!-- engine:<name>:<variant> -->` 变体后缀与多目录主/从分流 |
| `scripts/spot_price_backtest.py` | P2/P3 | +70 行 | 新增 `--enforce-c1-cap` / `--c1-months` / `--c1-hours`；显式口径标记；重构 `_count_chatter_reversals` |
| `assets/spot_dashboard_template.html` | P2 | 约 +10 行 | Header/图例区分“仅看板参考（LP未硬截断）”与“LP已按指定时段硬截断” |
| `SKILL.md` | P4 | +5 行 | `standard`/`deep` 强制签章页与批复视觉渲染；多对照目录命名说明 |
| `references/grid-storage-contract.md` | P4 | +6 行 | 工作簿全非零收入行 + 5 类候选项逐查；个人征信五分类与内部互保识别 |
| `references/report-contract.md` | P4 | +3 行 | 个人征信五分类（含融资租赁）与夫妻内部互保口径对齐 |
| `tests/test_report_lint.py` | 测试 | 不计入预算 | 多对照目录 `variant` 校验单测 |
| `tests/test_spot_price_backtest.py` | 测试 | 不计入预算 | `chatter_reversals` 谷峰 vs 抖动单测；C1 默认不截断与时间窗硬截断单测 |

> **预算红线**：当前生产代码 `6,370` 行、文档 `676` 行；预计补丁后生产约 `6,480 / 6,500` 行、文档约 `690 / 1,000` 行，**禁止突破既有 `6,500 / 1,000` 门禁**（若超限须精简辅助表格式或紧凑函数写法，禁止上调预算或删减测试）。

---

## 第 2 章 P1：`scripts/report_lint.py` 多组对照引擎目录支持

### 2.1 正则升级（支持可选 `:variant` 后缀）
将文件顶部 `_ENGINE_BLOCK_RE`（L57 - L60）与 `_ENGINE_TAG_RE`（L61）修改为：
```python
_ENGINE_BLOCK_RE = re.compile(
    r"<!--\s*engine:([a-zA-Z0-9_-]+(?::[a-zA-Z0-9_-]+)?)\s*-->(.*?)<!--\s*/engine\s*-->",
    re.DOTALL,
)
_ENGINE_TAG_RE = re.compile(
    r"<!--\s*/?engine(?::[a-zA-Z0-9_-]+(?::[a-zA-Z0-9_-]+)?)?\s*-->"
)
```

### 2.2 `_check_hb6_engine_audit` 多目录分流逻辑（L880 - L1006）
定义标准主目录映射：
```python
_CANONICAL_ENGINE_DIR = {
    "c1": "grid_access",
    "spot_backtest": "spot_backtest",
    "workbook_audit": "feasibility",
}
```
在扫描 `modules_dir.rglob("*.json")` 时改为两阶段处理：
1. **收集并按 `engine_name` 分组**：
   遍历所有含 `"engine"` 且含 `"table_file"` 或 `"anchors"` 的有效 JSON，按 `engine_name` 归入 `grouped_records[engine_name]`（每条记录保存 `(json_path, data)`）。
2. **主/从校验分流规则**：
   - **情况 A（单目录组 `len(records) == 1`）**：行为完全与现行一致——强制要求存在 `<!-- engine:{engine_name} -->`（若缺失则报错，如报告写了带冒号的唯一变体块亦可降级兼容 `engine_blocks.get(f"{engine_name}:{json_path.parent.name}")`），全量核对求解器完整性、表格数值多重集及全部 `prose: true` 锚点。
   - **情况 B（多目录组 `len(records) >= 2`）**：
     - **选定唯一主记录**：按优先级选 1 条作 `primary_record`：
       1. `json_path.parent.name == _CANONICAL_ENGINE_DIR.get(engine_name, engine_name)`；
       2. `json_path.parent.name == engine_name`；
       3. 按 `json_path` 排序后的第 1 条。
     - **主记录校验**：匹配 `engine_blocks.get(engine_name)`（如为空则依次尝试 `f"{engine_name}:{primary_dir}"`），执行完整三项检查（求解器完整性、表格数值多重集、`prose: true` 锚点）。
     - **其余兄弟对照记录**（目录名 `subdir = json_path.parent.name`）：
       - 推导短变体名：`short_tag = subdir[len(engine_name) + 1:]`（若 `subdir.startswith(engine_name + "_")`），否则 `short_tag = subdir`；
       - 匹配候选块：`blocks = engine_blocks.get(f"{engine_name}:{short_tag}") or engine_blocks.get(f"{engine_name}:{subdir}") or []`；
       - **若正文显式嵌入了对应变体块（`blocks` 非空）**：强制校验该变体目录的求解器完整性及变体表格数值多重集一致性；
       - **若正文未嵌入对应变体块（`blocks` 为空）**：仅将 `{engine_name}:{short_tag}` 视作独立辅助对照归档，**不报 HB6 缺块阻断，也不强求正文复述辅助组的 `prose: true` 锚点**。

---

## 第 3 章 P2：`spot_price_backtest.py` C1 口径声明 + 可选时间窗硬截断压测开关

### 3.1 设计原则
电力潮流报告中的越限工况通常指“迎峰度夏高峰 + 主变 N-1”条件，在夏季午夜低谷或非夏季月份电网仍有充足裕度。若拿到 `--c1-summary` 就对全年/全天硬截断功率，会歪曲低谷合法充电收益。正确工程架构是：**默认不截断且高调声明未截断 + 提供显式可控的时间窗硬截断压测开关**。

### 3.2 新增 CLI 参数与参数校验
在 `main()`（L1232）及 `run_backtest(...)`（L1015）新增以下 3 个参数：
1. `--enforce-c1-cap`（`action="store_true"`, default `False`, 函数参数 `enforce_c1_cap: bool = False`）：是否在 LP/MILP/DP 优化器中对指定月份及高负荷时段施加 C1 功率硬上限；
2. `--c1-months`（`type=str`, default `"6,7,8,9"`, 函数参数 `c1_months: str = "6,7,8,9"`）：触发截断的月份集合，支持逗号分隔 `1` 至 `12`（如 `"6,7,8"`）或 `"all"`（代表 `1` 至 `12` 月）；
3. `--c1-hours`（`type=str`, default `"10-22"`, 函数参数 `c1_hours: str = "10-22"`）：触发截断的日内小时区间 `H1-H2`（满足 `0 <= H1 < H2 <= 24`，对应 96 点切片范围 `range(H1 * 4, H2 * 4)`；传 `"0-24"` 表示全天 96 个切片）。

**硬校验规则**：
- 若 `enforce_c1_cap=True` 但 `c1_summary_path is None`，立即抛出 `ValueError("启用 --enforce-c1-cap 时必须同时提供 --c1-summary <c1_results.json>")` 并以非零退出；
- 新增 `_parse_c1_months(spec: str) -> set[int]` 与 `_parse_c1_hours(spec: str) -> tuple[int, int]`，解析失败直接抛出 `ValueError`。

### 3.3 `_parse_c1_limits` 扩展与时间窗硬截断实现
1. **元数据结构扩展（`_parse_c1_limits`，L829）**：
   返回的 `c1_limits` 新增以下字段（无论是否启用硬截断均写入 `backtest_summary.json["c1_limits"]` 与看板 JSON）：
   ```python
   {
       "present": bool,
       "charge_binding": bool,
       "discharge_binding": bool,
       "charge_limit_mw": float | None,
       "discharge_limit_mw": float | None,
       "enforced_in_lp": bool,       # True 仅当 enforce_c1_cap and (charge_binding or discharge_binding)
       "enforce_months": list[int],  # e.g. [6, 7, 8, 9]，未开启时为 []
       "enforce_hours": str,         # e.g. "10-22"，未开启时为 ""
       "note": str,
   }
   ```
   注：当 `enforce_c1_cap=True` 但 `not charge_binding and not discharge_binding`（所有工况双向通过）时，`enforced_in_lp` 保持 `False`，避免虚标已截断。
2. **逐日逐时段功率上界向量构建**：
   新增辅助函数 `_build_day_power_bounds(day_date: str, p_max: float, dis_prices: np.ndarray, no_negative_discharge: bool, c1_limits: dict[str, Any], enforce_months: set[int], slot_range: tuple[int, int]) -> tuple[np.ndarray, np.ndarray]`：
   - 基础充/放电上界均初始化为全 `p_max` 的长度-96 浮点数组；
   - 若 `no_negative_discharge=True`：令 `dis_ub = np.where(dis_prices <= 0.0, 0.0, dis_ub)`；
   - 若 `c1_limits.get("enforced_in_lp")` 且 `int(day_date[5:7]) in enforce_months`：
     - 切片 `s0, s1 = slot_range`；
     - 若 `c1_limits["charge_binding"]` and `c1_limits["charge_limit_mw"] is not None`：
       `chg_ub[s0:s1] = np.minimum(chg_ub[s0:s1], float(c1_limits["charge_limit_mw"]))`
     - 若 `c1_limits["discharge_binding"]` and `c1_limits["discharge_limit_mw"] is not None`：
       `dis_ub[s0:s1] = np.minimum(dis_ub[s0:s1], float(c1_limits["discharge_limit_mw"]))`
   - 返回 `(chg_ub, dis_ub)`。
3. **求解核接线**：
   - `_solve_day_lp(...)` 新增可选参数 `p_chg_ub: np.ndarray | None = None` 与 `p_dis_ub: np.ndarray | None = None`（`force_exact_one_cycle=True` 的 Stress A 被动单循环校验保持全 `p_max`，不受可选 C1 截断阻塞）。在 `linprog` 边界、`milp` 变量上界及 `_numpy_dp_fallback` 状态转移时，分别用逐点 `chg_ub_vec[t]` / `dis_ub_vec[t]` 替代标量 `p_max`；
   - `run_series_dispatch(...)` 逐日调用 `_build_day_power_bounds(...)` 并传给 `_solve_day_lp`；
   - `run_full_horizon_rt(...)` 对 `complete_indices` 中每日调用 `_build_day_power_bounds(...)` 并拼接 `chg_ub_all` / `dis_ub_all` 传入全样本稀疏 `linprog` 的 `bounds`（若某日触发了 MILP 切档，同样透传该日 `chg_ub, dis_ub`）；
   - `params` 写入 `"c1_cap_enforced": bool(c1_limits["enforced_in_lp"])`、`"c1_months": c1_limits["enforce_months"]`、`"c1_hours": c1_limits["enforce_hours"]`。

### 3.4 `render_spot_table` 与 `assets/spot_dashboard_template.html` 显式回显
1. **`render_spot_table`（L1196）**：
   读取 `c1_info = summary.get("c1_limits") or {}`，当 `c1_info.get("present")` 为真时，在首行摘要末尾追加：
   - 若 `c1_info.get("enforced_in_lp")` 为假：
     `｜C1约束：未在LP硬截断（仅看板红线参考）`
   - 若 `c1_info.get("enforced_in_lp")` 为真：
     按受限方向展示具体参数，例如 `｜C1约束：LP硬截断已启用（月={months_str}，时={c1_info['enforce_hours']}，充={chg_txt}/放={dis_txt} MW）`。
   > 注意：`spot.table.md` 表头此段文字中的数字必须与正文嵌入一致，或仅对绑定限值数字保留规范格式，避免触发无意的多重集差异。
2. **`assets/spot_dashboard_template.html`**：
   在看板 C1 图例/副标条中读取 `D.c1_limits.enforced_in_lp`，精确区分展示：
   - `false`：`C1 限值虚线（仅看板参考 · LP 未硬截断）`
   - `true`：`C1 限值已按 ${enforce_months.join(',')} 月 ${enforce_hours} 时硬截断 LP`

---

## 第 4 章 P3：`spot_price_backtest.py` 修正 `chatter_reversals_count` 误报

### 4.1 问题定性
现有实现（L652）：
```python
rev_cnt = int(np.sum((p_chg[:-1] > 1e-6) & (p_dis[1:] > 1e-6)) + np.sum((p_dis[:-1] > 1e-6) & (p_chg[1:] > 1e-6)))
```
在标准套利日程中，午谷充电 14:00 结束、14:00 起高价开始放电时，两个单向连续段相邻即被计为 1 次反转，导致正常日程月均误报数十次。

### 4.2 精确替换算法 `_count_chatter_reversals`
在 `_evaluate_day_metrics`（L642）上方新增确定性函数并替换 L652：
```python
def _count_chatter_reversals(p_chg: np.ndarray, p_dis: np.ndarray, tol: float = 1e-6) -> int:
    """Count rapid back-and-forth chatter oscillations (e.g. chg -> brief dis <= 30m -> chg), ignoring normal valley-peak transitions."""
    states: list[int] = []
    for t in range(len(p_chg)):
        if p_chg[t] > tol and p_dis[t] <= tol:
            states.append(1)
        elif p_dis[t] > tol and p_chg[t] <= tol:
            states.append(-1)
        else:
            states.append(0)

    # Compress non-zero contiguous runs: (sign, start_idx, end_idx)
    runs: list[tuple[int, int, int]] = []
    i = 0
    n = len(states)
    while i < n:
        if states[i] == 0:
            i += 1
            continue
        sgn = states[i]
        j = i
        while j + 1 < n and states[j + 1] == sgn:
            j += 1
        runs.append((sgn, i, j))
        i = j + 1

    chatter = 0
    for k in range(1, len(runs) - 1):
        prev_s, _, prev_end = runs[k - 1]
        cur_s, cur_start, cur_end = runs[k]
        next_s, next_start, _ = runs[k + 1]
        cur_len = cur_end - cur_start + 1
        gap_before = cur_start - prev_end - 1
        gap_after = next_start - cur_end - 1
        if prev_s == next_s and cur_s == -prev_s and cur_len <= 2 and gap_before <= 1 and gap_after <= 1:
            chatter += 1
    return chatter
```

### 4.3 关键边界判定说明
- **正常谷峰切换**（例如 `04:00 - 06:00 充 -> 08:00 - 10:00 放` 或 `12:00 - 14:00 充 -> 14:00 - 16:00 放`）：仅 2 个连续段或中间放段长达 8 个切片（2 小时 `> 2` 切片），返回 **`0`**；
- **单日正常两充两放**（`02:00-04:00 充 -> 08:00-10:00 放 -> 12:00-14:00 充 -> 19:00-21:00 放`）：`cur_len = 8` 且 `gap > 1`，返回 **`0`**；
- **负电价高频烧电锯齿**（`11:00-11:30 充 -> 11:30-12:00 放(2切片) -> 12:00-13:00 充`）：`prev_s == next_s == 1`、`cur_len == 2 <= 2`、`gap_before == 0 <= 1`、`gap_after == 0 <= 1`，精准计为 **`1`**（连续锯齿 3 轮即计 3 至 5 次）。

---

## 第 5 章 P4：将 `deep` 实测高发漏点前置固化至 `standard` 文档规范

### 5.1 `skills/lease-project-scan/SKILL.md`
1. 在 `Reading & Visual Strategy`（L60 - L66）补充全环境通用视觉强制项（不局限在 `capabilities.ocr=false` 分支，增加 <= 3 行）：
   - 规定 `standard` 与 `deep` 模式下，**关键合同签署盖章页（EPC 合同、运维协议、土地租赁/转租合同、担保函）及关键批复/一次接线图/土地意向协议扫描页必须调用 `doc_tool.py render` 做原生视觉核验**，严禁未看签章页直接将“承租人单方盖章”误判为“全空未签章打印件”。
2. 在 `Engine Embedding & Quality Gate`（L94）追加 1 句：
   - 多组现货对照目录可落盘于 `modules/spot_backtest_<tag>/`；正文仅需展示主表 `<!-- engine:spot_backtest -->`，若正文需同表对照展示辅组，嵌入 `<!-- engine:spot_backtest:<tag> -->...<!-- /engine -->`。

### 5.2 `references/grid-storage-contract.md` & `references/report-contract.md`
1. **`grid-storage-contract.md` 第 6 节 `Workbook Audit`**：
   - 追加 1 条硬核验动作：强制逐行扫描测算工作簿利润表/偿债能力表全部**非零收入行**（识别隐藏按传闻计列的容量电费等），并按 5 类候选项逐项抽检底层公式（含跨期效率复利折损与空白单元引用归零风险）。
2. **`grid-storage-contract.md` 第 9 节 & `report-contract.md` 征信规则**：
   - 补充个人征信五分类核对口径：按**房贷 + 消费/经营贷 + 小贷/消金 + 汽车/设备融资租赁 + 贷记卡已用**五类逐笔核对余额，严禁遗漏汽车/设备融资租赁账户；对配偶及关联自然人担保明细须逐笔核查是否属于**内部互保**，分别列示合并去重后直接负债与实际对外或有负债。

---

## 第 6 章 单元测试与锁版验收门禁

### 6.1 新增单元测试规格（脱敏合成 fixture，零真实主体）
1. **`tests/test_report_lint.py`**：
   - 构造 `run_dir/modules/spot_backtest/`（主目录，年化 1000.00）与 `run_dir/modules/spot_backtest_baseline/`（对照目录，年化 1250.00）：
     - 正文仅嵌入主块 `<!-- engine:spot_backtest -->`（数值匹配主目录）且未嵌入 `:baseline` 时，`lint_report` 返回 `passed=True, exit_code=0, hard_block_count=0`；
     - 正文同时嵌入 `<!-- engine:spot_backtest -->` 与 `<!-- engine:spot_backtest:baseline -->` 且数值分别匹配各自 `spot.table.md` 时，通过校验；
     - 篡改 `:baseline` 块内任一数字后，精准触发 HB6 数值多重集不一致硬阻断。
2. **`tests/test_spot_price_backtest.py`**：
   - **T9（`chatter_reversals` 边界）**：
     - 正常“午谷 12:00 - 14:00 充电 → 14:00 - 16:00 放电”及两充两放工况，`chatter_reversals_count == 0`；
     - 在 `--allow-negative-discharge` 下触发负电价锯齿日程，`chatter_reversals_count >= 1`（确认与既有 `test_t1` 兼容）。
   - **T10（C1 默认不截断 + 时间窗硬截断压测）**：
     - 构造含 `charge_exceeded`（如 `restricted_charge_mw = 60` 对 100 MW 系统即 `charge_limit_mw = 40`）的合成 `c1_results.json` 与 6 月 + 12 月共 2 天电价数据：
     - 仅传 `--c1-summary`（未传 `--enforce-c1-cap`）：断言 `summary["c1_limits"]["enforced_in_lp"] is False`、收益与未传 `--c1-summary` 完全相等、`spot.table.md` 含 `未在LP硬截断`、且看板 HTML `D.c1_limits.charge_limit_mw == 40.0`；
     - 传入 `--c1-summary ... --enforce-c1-cap --c1-months 6 --c1-hours 10-22`：断言 `enforced_in_lp is True`、6 月日 10:00 - 22:00 每个切片 `p_chg <= 40.0 + 1e-4`、6 月日 00:00 - 06:00 仍可充电 `> 40.0 MW`、12 月日全天 10:00 - 22:00 不受 40 MW 限制，`spot.table.md` 回显 `LP硬截断已启用`；
     - 未传 `--c1-summary` 而单独传 `--enforce-c1-cap` 返回非零报错。

### 6.2 最终验收门禁与锁版条件
1. **全量单元测试**：
   `/usr/bin/python3 -m unittest discover -s /Users/vamlevord/developer/codex-skills/skills/lease-project-scan/tests -v` 全绿（`0` failures / `0` errors），且 `test_contract_docs.py` 行数断言通过（`docs <= 1000`、`prod <= 6500`）。
2. **斯拓恩只读链路实测（输出统一放 `/tmp/lps_v341_smoke/`，严禁写项目原目录）**：
   - 将主拆分测算放于 `modules/spot_backtest/`，将全站基线放于 `modules/spot_backtest_baseline/`，验证 `report_lint.py` 多目录支持正常通过；
   - 验证默认 `--c1-summary` 模式下 `chatter_reversals_count == 0`、`spot.table.md` 显式标注 `未在LP硬截断`；
   - 验证加 `--enforce-c1-cap --c1-months 6 --c1-hours 10-22` 后仅 6 月高负荷时段被压至 33 MW，与不截断基线形成定量对比；
   - 用 `ego-browser` 打开生成看板确认控制台零报错且 C1 提示区分清晰。
3. **锁版与清理**：
   - 向用户汇报改动清单、精确行数、`unittest` 与实测对比数值后，再按用户指示执行 `git commit` 与打标签 `lps-v3.4`。
