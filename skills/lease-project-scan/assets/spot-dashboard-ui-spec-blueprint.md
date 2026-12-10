# 储能现货可视化看板 UI 设计规范 · 档案蓝图手册版（Archival Blueprint Manual v1.0）

> **定位与启用边界（Opt-in 独立规范）**：本规范是 `lease-project-scan` 看板视觉体系的**独立可选主题**，与默认规范 `assets/spot-dashboard-ui-spec.md`（Editorial Audit Terminal v1.0）**完全并行、互不取代**。
> - **默认行为**：未显式指定主题时，所有 96 点逐日审计看板与 4-Tab 综合决策看板恒按 `spot-dashboard-ui-spec.md` 生成；
> - **显式启用**：仅当用户在指令中显式开启蓝图/档案手册主题开关（验收通过接入 `SKILL.md` 后，约定标识 `ui_theme=blueprint`）时，严格按本规范渲染。
> - **数据与算法零分叉**：本规范仅约束视觉语言、排版骨架、图表编码与新增的龙卷风敏感性模块（`L13-A`），所有 9 维现货回测合成公式、物理守恒核验、`calcDscrCore` 偿债计算与 C1–Cn 审计修复口径均与默认体系保持 bit-identical 一致。

---

## 1. 乐高选型基线与系统缝合裁决

本体系基于 4-Tab 乐高画布（`L1–L13 × 4 列`）的用户拍板组合收敛而成：**9 块采用档案手册语言（Col 4）+ 4 块吸收工程蓝图高辨识度编码（Col 3）**。为避免跨列拼接产生风格割裂，先将 4 处界面接缝（Seam）收口为全站统一设计法则。

### 1.1 L1–L13 乐高来源映射

| 模块 | 覆盖范围 | 选定基线 | 核心视觉基因 |
| :-: | :--- | :---: | :--- |
| **L1** | 全局顶栏、4-Tab 切换与 `.beta-bar` | Col 4（档案手册） | `1px` 墨黑报头线、无底色下划线等宽切换、透明发丝线 `β` 栏 + ASCII 刻度条 |
| **L2** | 三类口径结论横幅（Tab 1 / 2 / 3） | Col 4（档案手册） | 0px 锐角细框（实线 / 虚线 / 浅灰底区分三档语义），零彩色大背景块 |
| **L3** | 非对称 KPI 决策轨（6 格行为 / 5 格偿债） | Col 3（工程蓝图） | 顶 `2px` 全周墨框、Hero 钴蓝/警戒红浅洗 + `PRIMARY ANCHOR` / `CREDIT ALERT` 铭牌、粗体数字 |
| **L4** | Tab 1 · 96 点分时节点电价与充放频次图 | Col 3（工程蓝图） | `20×20` 蓝图细网格 + 午谷网点带 + 晚峰钴蓝洗 + `VALLEY/PEAK` 引出标，紧致无冗余导语段 |
| **L5** | Tab 1 · 分月净收益与倒挂天数双轴图 | Col 4（档案手册） | 裸价差钴蓝网点柱 vs 含费实心钴蓝柱 + 右轴纯黑虚线倒挂天数 |
| **L6** | Tab 1 · 333 日循环分桶堆积条 | Col 4（档案手册） | 四类纯印刷纹理堆积（黑网点 / 钴蓝斜纹 / 浅钴蓝 / 实心钴蓝）+ 透明顶线四列统计卡 |
| **L7** | Tab 1 · 收益集中度帕累托曲线 | Col 3（工程蓝图） | 钴蓝曲线 + `6×6` 钴蓝网点面积填充 + 裸价差黑虚线 + Top 20% 十字锚点 |
| **L8** | Tab 1 · 333 日单日净收益日历热力图 | Col 4（档案手册） | 0px 锐角矩阵 + 黑/4 档钴蓝五阶离散色板 + 底部透明墨线明细读数条 |
| **L9** | Tab 2 · 收益桥瀑布图（`M4-c`） | Col 3（工程蓝图） | 费用/拆分/折扣扣减柱用**警戒红网点**醒目区隔，右侧虚线隔离非因果天花板柱 |
| **L10** | Tab 2 · 12 组情景全量程哑铃图（`M3-b`） | Col 4（档案手册） | 浅钴蓝可执行带 + 钴蓝虚线菱形上限 + 黑虚托管拍定线 + FM20 锚点行高亮 |
| **L11** | Tab 2 三列组矩阵（`M2-c`）& Tab 1 实证对比 | Col 4（档案手册） | 透明黑线表头 + 双黑线锚点行 + 0px 黑框徽标；紧凑实证对比升级为**虚点引导账本** |
| **L12** | Tab 3 · DSCR 模拟器与 C1–C6 抽屉（`M5-b`） | Col 4（档案手册） | 无底色下划线预设栏 + 顶发丝线透明控件组 + 无上限黑框输入框 + 蓝/黑 CFADS 柱线图 |
| **L13** | 龙卷风敏感性图 + 9 列现金流表 + Tab 4 目录 | Col 4（档案手册） | 新增 OAT 龙卷风图（黑网点承压 / 钴蓝增益）+ 透明黑线 9 列明细表 + 虚点引导书目索引 |

### 1.2 四项跨列缝合统一法则（Seam Reconciliation）

1. **色彩分层法则（双墨主轴 + 手术刀警戒红）**：
   - 全站 **95% 视觉面积**严格收束在**档案纸 `#fbfbfb` + 档案墨 `#09090b` + 工程钴蓝 `#1342ff`**三色构成的双墨印刷秩序内，杜绝大面积多色块干扰；
   - **手术刀级警戒红（`--alert-crimson: #c42828`）与健康绿（`--pass-emerald: #146c43`）仅授权用于两处核心决策焦点**——`L3` KPI 决策轨（`CREDIT ALERT` / `CREDIT PASS`、倒挂天数、低 DSCR 与现金流缺口数值）与 `L9` 收益桥瀑布图（费用、拆分与 $\beta$ 扣减柱的半色调网点与描边）。其余图表、日历、横幅与表格统一用纯黑/黑网点承载承压语义，保持整页高克制的工程手册气质。
2. **双层交互控件法则（Navigation Bare + Chart-Local Tactile）**：
   - **导航、列组与预设切换（`.btn-mono-bare`）**：全站 4-Tab 主切换、`.beta-bar` 预设、Tab 2 三列组切换、Tab 3 `S1–S6` 预设栏、Tab 3 C1–C6 抽屉按钮、龙卷风口径/指标切换、Tab 4 目录视图切换，统一采用**无底色、无边框、大写等宽、激活态 `1.5px` 钴蓝下划线**；
   - **图表局部工况切换（`.btn-tactile`）**：仅用于嵌入图表卡片标题栏右侧、直接切换底层数据曲线的轻量开关（如 `L4` 96 点剖面的 `含 520 费用 / 裸价差`、`L7` 帕累托曲线的 `含费+裸 / 仅含费 / 仅裸`），采用 `25px` 高、`4px` 微圆角、双层微斜角内高光（Bevel）按键，确保读图时手眼焦点清晰。
3. **容器外框与标题字重统一法则**：
   - 全站内容容器（`.surface`）统一 `0px` 锐角、`1px solid var(--line-frame)`（`rgba(9, 9, 11, 0.50)`），取消圆角卡片与投影；仅 `L3` KPI 决策轨与核心报刊表顶线采用 `2px solid var(--ink-main)` 强化首屏锚点。
   - **嵌入字体真实字重对齐**：`assets/spot_dashboard_template.html` 内联的离线可变字体子集覆盖范围为 `Source Serif 4: 600 700`、`JetBrains Mono: 500 700`、`Manrope: 400 700`。因此本规范约定：
     - 主标题 `<h1>` 与常规卡片 `<h3>` 声明 `font-weight: 400`（中文字体呈现轻量宋体手册气质，西文自动吸附至 `Source Serif 4` 嵌入下限 `600` SemiBold）；
     - 工程蓝图重点图（`L4` / `L7` / `L9`）标题与 `L3` KPI Hero 大数/核心数据列声明 `font-weight: 700`，形成清晰的主次阅读层级。
4. **零裸 `#000`/`#fff` 纪律适配**：
   - 严禁在组件 CSS 或内联 SVG 属性中散写裸 `#000`、`#000000`、`#fff`、`#ffffff`；档案墨色统一声明为 `:root` Token `--ink-main: #09090b`，档案纸白统一为 `--bg-canvas: #fbfbfb`，所有 SVG 颜色均引用语义变量或与 `:root` 对齐的受控十六进制值。

---

## 2. Design Tokens（Hex 回退 + OKLCH 双层声明）

```css
:root {
  /* 1. 档案纸基与发丝线骨架 (Archival Paper & Hairline Skeleton) */
  --bg-canvas: #fbfbfb;            --bg-canvas: oklch(0.988 0.001 260);
  --bg-surface: #fbfbfb;           --bg-surface: oklch(0.988 0.001 260);
  --bg-recessed: #f4f5f9;          --bg-recessed: oklch(0.968 0.006 264);
  --line-hair: rgba(9, 9, 11, 0.10);
  --line-strong: rgba(9, 9, 11, 0.50);
  --line-frame: rgba(9, 9, 11, 0.50);
  --top-rule: 2px solid #09090b;

  /* 2. 档案墨色层级 (Editorial Ink Hierarchy) */
  --ink-main: #09090b;             --ink-main: oklch(0.141 0.005 285);
  --ink-body: #1c1e24;             --ink-body: oklch(0.235 0.010 265);
  --ink-muted: rgba(9, 9, 11, 0.52);

  /* 3. 工程钴蓝主轴 (Engineering Cobalt Primary) */
  --accent-cobalt: #1342ff;        --accent-cobalt: oklch(0.515 0.258 264);
  --accent-cobalt-rt: #6b87ff;     --accent-cobalt-rt: oklch(0.655 0.175 266);
  --accent-cobalt-mid: #b9c7fd;    --accent-cobalt-mid: oklch(0.845 0.072 268);
  --accent-cobalt-soft: #e6ebff;   --accent-cobalt-soft: oklch(0.945 0.028 268);
  --accent-cobalt-tint: #eef2ff;   --accent-cobalt-tint: oklch(0.962 0.018 268);
  --accent-cobalt-line: rgba(19, 66, 255, 0.40);

  /* 4. 手术刀级警戒与健康语义 (Strictly Scoped to L3 KPI & L9 Waterfall) */
  --alert-crimson: #c42828;        --alert-crimson: oklch(0.510 0.195 25);
  --alert-crimson-soft: #fdf2f2;   --alert-crimson-soft: oklch(0.965 0.016 20);
  --alert-crimson-line: rgba(196, 40, 40, 0.38);
  --pass-emerald: #146c43;         --pass-emerald: oklch(0.465 0.112 155);
  --pass-emerald-soft: #eef8f2;    --pass-emerald-soft: oklch(0.965 0.018 152);
  --pass-emerald-line: rgba(20, 108, 67, 0.36);

  /* 5. 5 阶日历离散色板 (L8 Calendar Ramp: Inversion -> High Revenue) */
  --cal-0-inv: #09090b;
  --cal-1-low: #f4f5f9;
  --cal-2-mid: #dce4ff;
  --cal-3-high: #8ea6ff;
  --cal-4-peak: #1342ff;

  /* 6. 几何、阴影与动效 (0px Sharp Architecture + Tactile Bevel Exception) */
  --r-sharp: 0px;
  --r-tactile: 4px;
  --bevel-shadow: inset 1px 1px 0 2px rgba(251, 251, 251, 0.85), inset -1px -1px 0 2px rgba(9, 9, 11, 0.10);
  --ease-archival: cubic-bezier(0.4, 0, 0.2, 1);
}
```

---

## 3. 离线三栈字体、固定字阶与可复用 SVG 印刷纹理

### 3.1 离线三栈字体与字阶（零外链 CDN，禁用 `clamp()`）

- **字体复用**：运行时直接从 `assets/spot_dashboard_template.html` 正则提取 3 段 Base64 `@font-face`（`JetBrains Mono` 500–700、`Manrope` 400–700、`Source Serif 4` 600–700），严禁引入任何 `http://`/`https://` 外链字体或 CDN。
- **字族职责**：
  - `--font-serif`（`"Source Serif 4", "Songti SC", "Noto Serif SC", Georgia, serif`）：页面 `<h1>`、章节 `<h2>/<h3>`、`L3` KPI Hero 大数、Tab 4 目录主标题。
  - `--font-sans`（`"Manrope", "PingFang SC", "Noto Sans SC", -apple-system, BlinkMacSystemFont, sans-serif`）：横幅解释正文、表格名称列、审计数说明（行宽控制 `62ch` 至 `72ch`）。
  - `--font-mono`（`"JetBrains Mono", ui-monospace, "SFMono-Regular", Menlo, Monaco, monospace`）：**全部数字、表格数值列、图注编号（`FIG_00X`）、导航切换、坐标刻度与 ASCII 进度条**，强制 `font-variant-numeric: tabular-nums lining-nums`。
- **固定 `rem` 字阶**：`--fs-2xs: 0.625rem` (10px，图注与表头) / `--fs-xs: 0.75rem` (12px，控件与次级标注) / `--fs-sm: 0.84375rem` (13.5px，正文) / `--fs-md: 1.0625rem` (17px，卡片标题) / `--fs-kpi: 1.25rem` (20px，次级 KPI) / `--fs-lg: 1.5rem` (24px，主标题) / `--fs-xl: 1.875rem` (30px，Hero 大数)。

### 3.2 四组标准 SVG 印刷纹理（`<defs><pattern>` 复用库）

所有采用蓝图/档案纹理的 SVG 图表必须按以下统一几何规格声明 `<pattern>`，避免跨图点距与粗细飘移：

| Pattern ID | 规格 | 填充样式 | 适用模块 |
| --- | --- | --- | --- |
| `pat-bp-grid` | `20×20` px | `M 20 0 L 0 0 0 20` 细线，`#1342ff` @ `6%` 透明，`1px` | `L4` 96 点剖面底图、可选 `L13-A` 龙卷风底图 |
| `pat-cobalt-dots` | `5×5` px（`L7` 面积用 `6×6`） | 圆心 `(1.5, 1.5)`、`r=0.85`，`#1342ff` @ `34%`（`L7` 用 `22%`） | `L4` 午谷带、`L5` 裸价差对照柱、`L7` 帕累托面积 |
| `pat-ink-dots` | `5×5` px | 圆心 `(1.5, 1.5)`、`r=0.90`，`#09090b` @ `55%` 透明 | `L6` 倒挂分桶段、`L13-A` 龙卷风左臂承压条 |
| `pat-crimson-dots` | `5×5` px | 圆心 `(1.5, 1.5)`、`r=0.90`，`#c42828` @ `45%` 透明 | **`L9` 瀑布图扣减柱专用（手术刀警戒红）** |
| `pat-cobalt-hatch` | `6×6` px | 对角线 `M0,6 L6,0`，`#1342ff` @ `35%` 透明，`1px` | `L6` 半循环分桶段 |

---

## 4. 4-Tab 综合决策看板全量模块细则（L1 至 L13）

主容器 `.shell`：`max-width: 1560px; margin: 0 auto; padding: 24px 28px 56px;`；所有间距按 `4px` 步进。

### L1 · 全局顶栏、4-Tab 切换与 `.beta-bar` 控制骨（Col 4）
- **开放式手册报头 (`.open-header`)**：无外框，底 `1px solid var(--ink-main)`；左上为等宽大写 eyebrow（`--accent-cobalt`）、`<h1>`（`--font-serif`，`font-weight: 400`）与 `.param-ribbon`；右上置等宽章节索引铭牌（如 `░ SEC 00 · MANUAL`）及指向子看板的纯下划线文字链接。
- **控制条 (`.control-strip`)**：
  - 左置 4-Tab `.btn-mono-bare` 横向切换栏（`role="tablist"`，间距 `16px`，底部贯通 `1px solid var(--line-hair)`，激活态 `--accent-cobalt` 文字 + `1.5px` 钴蓝底线）；
  - 右置 0px 锐角 `.audit-pills`：常规合规标（`SOC 0 违约`）为透明底 + `1px solid var(--line-strong)` 墨字；基准 DSCR 动态预警标（`#topDscrPill`）采用**实心 `--ink-main` 黑底反白**（`#fbfbfb` 字体），随 `activeBeta` 实时刷新。
- **全局常驻 `.beta-bar`（`M1-b`）**：透明背景，上下各 `1px solid var(--line-hair)`，无左右外框；左侧含等宽标签、`80% / 85% / 90% / 100%` `.btn-mono-bare` 预设、`50%–100%` 钴蓝滑块、0px 锐角整数输入框、以及 **`14` 格钴蓝 ASCII 比例刻度条（`█▒░`）**；右侧 `#betaLiveHint` 严格按当前 Tab 与 Tab 2 列组刷新：
  - 主文案：`全局联动 Tab 1–3（日前实盘 = XX% × DA* · 0 Python 瞬时重算）`；
  - 切入 Tab 2 `理论上限与缺口` 组时精确追加：` · 当前表格为理论上限组（β 无关）`；
  - 切入 Tab 4 目录时精确追加：` · 当前为独立子看板默认 β₀=85% 入口目录`；
  - 切换主 Tab 时必须同步调用 `renderBetaBar()`，杜绝跨 Tab 提示残留或丢失。

### L2 · 三类口径结论横幅（Col 4）
- 严禁 `border-left >= 4px` 装饰条；全部采用 `0px` 锐角全周 `1px` 边框与左侧等宽 `.verdict-code`：
  - **Tab 1 行为口径（常规）**：`border: 1px solid var(--line-strong)`、`background: var(--bg-surface)`；`.verdict-code` 透明底 + `1px solid var(--accent-cobalt)` 钴蓝字；
  - **Tab 2 定量口径（上限提醒）**：`border: 1px dashed var(--ink-main)`、`background: var(--bg-surface)`；`.verdict-code` 透明底 + `1px dashed var(--ink-main)` 墨字；
  - **Tab 3 偿债压力（风控警示）**：`border: 1px solid var(--ink-main)`、`background: var(--bg-recessed)`；`.verdict-code` 实心 `--ink-main` 反白；由独立函数 `renderBetaBaseline()` 随 `activeBeta` 动态重绘，保证与 `#topDscrPill`、S3 Hero 数值 bit-identical。

### L3 · 非对称 KPI 决策轨（Col 3 · 手术刀警戒红授权区）
- **布局**：Tab 1 为 6 格 `.kpi-rail.cols-6`（`1.55fr repeat(5, 1fr)`）；Tab 3 为 5 格 `.kpi-rail`（`1.48fr repeat(4, 1fr)`）。外框全周 `1px solid var(--ink-main)` + 顶线 `2px solid var(--ink-main)`，`0px` 锐角，列间 `1px solid var(--line-hair)`，Hero 右侧加粗为 `1px solid var(--ink-main)`。
- **Hero 首格语义**：
  - 默认锚点态（Tab 1 含费全容实盘）：垂直浅蓝洗 `linear-gradient(180deg, var(--accent-cobalt-tint) 0%, var(--bg-surface) 100%)`，顶置 `9px` 等宽铭牌 `PRIMARY ANCHOR`（`--accent-cobalt`）；
  - 偿债预警态（Tab 3 累计 `DSCR < 1.00x`）：铺 `--alert-crimson-soft` 浅红洗，铭牌切换为 `CREDIT ALERT`（`--alert-crimson`）；
  - 偿债达标态（Tab 3 累计 `DSCR >= 1.10x`）：铺 `--pass-emerald-soft` 浅绿洗，铭牌切换为 `CREDIT PASS`（`--pass-emerald`）。
- **字阶与高亮**：标签采用 `9.5px–10.5px` 大写等宽；Hero 数值为 `font-weight: 700` 衬线大数（不加 ASCII 进度条，保持 1 秒扫数）；次级格内核心营收用 `--accent-cobalt`，倒挂日占比、最低单年 `< 1.0x`、负现金流缺口用 `--alert-crimson`。Tab 1 第 5 格固定展示实测充/放含费有效均价与度电净毛利。

### L4 · Tab 1 96 点分时节点电价与充放频次图（Col 3）
- **容器**：`0px` 锐角 `1px solid var(--line-frame)`；**图表上方不插冗长导语段**，标题加粗衬线，右侧置 `.btn-tactile` 双态开关（`含 520 费用 / 裸价差 (0费)`）；底栏配 `1px` 分割线与等宽图注 `FIG_004 [ 96-POINT NODAL PROFILE ]` 及保本价/倒挂日摘要。
- **SVG 编码**：
  - 底铺 `url(#pat-bp-grid)` 钴蓝微网格；
  - 午间光伏深谷（10:00–15:00）铺 `url(#pat-cobalt-dots)` + 虚线钴蓝框，晚间主峰（17:00–22:00）铺 `#e6ebff`（`65%` 透明）+ 细钴蓝框；
  - 底部充/放频次柱：`#1342ff` @ `25%`（充电）、`#09090b` @ `18%`（放电）；
  - 均价线：日前 DA 实线 `#1342ff`（`2.1px`）、实时 RT 虚线 `#6b87ff`（`1.5px`，`4,3`）、保本放电线 `rgba(9,9,11,0.48)` 虚线（`5,3`）；
  - 极值标尺引出点：空心钴蓝圈标 `VALLEY <min>`、实心钴蓝点标 `PEAK <max>`。

### L5 · Tab 1 分月净收益与倒挂天数双轴图（Col 4）
- **容器**：`0px` 锐角 `1px solid var(--line-frame)`，图注 `FIG_005 [ MONTHLY REVENUE & INVERSION ]`，随全局 `β` 实时缩放双柱高度。
- **双轴 SVG 编码**：
  - 左轴（万元）：每月并排两根 `0px` 锐角柱——左柱（裸价差对照）用 `url(#pat-cobalt-dots)` + `0.8px` `#1342ff` 细框；右柱（含费实盘 `×β`）用实心 `#1342ff`；
  - 右轴（倒挂天数）：`#09090b` 纯黑虚线（`1.8px`，`3,2`）串接各月含费倒挂天数；倒挂 `>= 5` 天的月份采用实心黑圆点并标黑体 `Nd`，其余为空心白芯黑环点。

### L6 · Tab 1 333 日循环分桶堆积条（Col 4）
- **容器**：`0px` 锐角 `1px solid var(--line-frame)`，图注 `FIG_006 [ CYCLE BUCKETS ]`。
- **100% 水平堆积条**（上行 `含 520 费用`、下行 `裸价差 (0费)`）：四类纹理完全无彩色杂音，黑白打印亦可 100% 辨识：
  1. `倒挂/停机`：`url(#pat-ink-dots)` + `#09090b` 描边；
  2. `半循环(<0.9)`：`url(#pat-cobalt-hatch)` + `#1342ff` 描边；
  3. `标准单循环`：`#b9c7fd` 实心 + `#1342ff` 描边；
  4. `多循环(>1.1)`：`#1342ff` 实心 + `#fbfbfb` 反白等宽数字。
- **底部四列对照读数**：4 等分透明格，仅顶置 `1px solid var(--line-hair)`，并列展示含费天数/占比与裸价差对照天数。

### L7 · Tab 1 收益集中度帕累托曲线（Col 3）
- **容器**：`0px` 锐角 `1px solid var(--line-frame)`，加粗衬线标题 + 右侧 `.btn-tactile` 三态切换（`含费+裸叠显 / 仅含520费 / 仅裸价差`），底注 `FIG_007 [ PARETO CONCENTRATION ]`。
- **SVG 编码**：`25%` 步进浅灰网格 + `rgba(9,9,11,0.28)` 等分配对角虚线；含费曲线 `#1342ff` 实线（`2.2px`）下方填充 `6×6` 钴蓝网点面积；裸价差曲线 `rgba(9,9,11,0.55)` 虚线（`1.6px`）；Top 20% 处画十字虚线锚点、空心环与加粗等宽标签 `Top 20% (N天) → XX.X%`。

### L8 · Tab 1 333 日单日净收益日历热力图（Col 4）
- **容器**：`0px` 锐角 `1px solid var(--line-frame)`；31 列 × 月份行，`0px` 锐角方格（高 `15px`，悬停 `scale(1.25)` + `1px` 墨黑描边）。
- **五档离散色阶**：严格使用 `--cal-0-inv` (`#09090b`) → `--cal-1-low` (`#f4f5f9`) → `--cal-2-mid` (`#dce4ff`) → `--cal-3-high` (`#8ea6ff`) → `--cal-4-peak` (`#1342ff`)，图例同步展示 5 档方格。
- **底部交互读数条**：透明背景 + `border-top: 1px solid var(--ink-main)`，悬停或点击任一日期格即实时回显日期、净收益、等效循环数、日前峰谷差与分桶状态。

### L9 · Tab 2 收益桥瀑布图 `M4-c`（Col 3 · 手术刀警戒红授权区）
- **容器**：`0px` 锐角 `1px solid var(--line-frame)`，加粗衬线标题，底注 `FIG_009 [ WATERFALL BRIDGE ]`，随全局 `β` 实时重算。
- **SVG 编码**（全部 `0px` 锐角矩形）：
  - 起点（裸 DA*）与各小计柱：`#e6ebff` 浅洗 + `1px` `#1342ff` 描边；
  - **全部扣减柱（520 费用、调频拆分、×β 折扣）**：`url(#pat-crimson-dots)` **警戒红网点** + `1px` `#c42828` 描边（负值标签用 `#09090b` 或 `#c42828` 等宽标注）；
  - 正向捕获增厚（`+25% 捕获`）：`#b9c7fd` 填充 + `#1342ff` 描边；
  - 推荐估值锚点柱：实心 `#1342ff` 填充 + 粗体数值；
  - 竖向 `#09090b` 虚线分隔右侧理论天花板柱（`RT*`、`DA+RT*`）：`#f4f5f9` 底 + `#1342ff` 虚线框（`3,2`）。

### L10 · Tab 2 全部 12 组情景全量程哑铃图 `M3-b`（Col 4）
- **容器**：`0px` 锐角 `1px solid var(--line-frame)`，底注 `FIG_010 [ 12-SCENARIO DUMBBELL ]`，量程覆盖 `0` 至最高 `DA+RT*` 上限并随全局 `β` 平移。
- **SVG 编码**：
  - 核心主表锚点行（如 FM20）铺 `#eef2ff` 行背景（`70%` 透明）配加粗 `#1342ff` 情景名；
  - 可执行区间带（`压力 B → 捕获 75%`）：`#b9c7fd` 实心宽带（`4.5px`）；天花板延长线（`捕获 75% → DA+RT*`）：`#1342ff` 细虚线（`1.1px`，`3,2`）；
  - 节点标记：`压力 B` 实心 `#09090b` 圆点、`日前实盘×β` 实心 `#1342ff` 圆点、`捕获 25%` 白芯 `1.7px` `#1342ff` 粗环、`捕获 75%` 实心 `#6b87ff` 圆点、`DA+RT*` 实心 `#1342ff` 菱形；
  - 客户/托管拍定参照线（如 2,100 万）：竖向 `#09090b` 虚线（`4,3`）。

### L11 · Tab 2 三列组矩阵 `M2-c` & Tab 1 实证对比账本（Col 4）
- **Tab 2 三列组九维矩阵**：
  - 顶栏 `.btn-mono-bare` 三列组切换（`核心决策 (8列)`、`调减与压力 (9列)`、`理论上限与缺口 (8列) β无关`）；
  - 表框顶线 `2px solid var(--ink-main)`、底线 `1px solid var(--line-strong)`；`<thead>` 透明无灰底，底 `1px solid var(--ink-main)`，大写等宽表头；
  - 锚点行 `.row-anchor` 铺 `--bg-recessed` + 上下各 `1px solid var(--ink-main)` 双细黑线框定；`.role-badge` 为 `0px` 锐角 `1px solid var(--ink-main)` 墨框黑字；`<tfoot>` 透明底顶 `2px` 黑线。
- **Tab 1 右侧实证对比（升级为虚点引导账本）**：
  - 取消厚重多格边框，采用 `grid-template-columns: auto 1fr auto auto` 账本行，中间以 `1px dotted rgba(9,9,11,0.45)` 引导线连接指标名称与右侧等宽双栏读数（含费主值加粗墨黑 + `vs 裸价差` 弱化灰字）；
  - 核心实证行（`实测充/放含费均价 (元/MWh)`）铺 `--accent-cobalt-soft` 浅蓝洗高亮并保留四项费用拆解悬停 `title`。

### L12 · Tab 3 DSCR 偿债模拟器与 C1–C6 抽屉 `M5-b`（Col 4）
- **容器与抽屉**：`0px` 锐角 `1px solid var(--ink-main)`；标题栏右侧为 `.btn-mono-bare` 抽屉开关（初始 `aria-expanded="false"`），控制 `0fr -> 1fr` 平滑展开的 C1–Cn 审计修复留痕表。
- **预设与手动控件严格隔离**：
  - 顶部 `.preset-bar` 采用 `.btn-mono-bare` 水平无框栏 + 底 `1px solid var(--line-hair)`；
  - 任意 9 个手动控件（含 `<select>` 的 `onchange` 与 `oninput`）触发即刻清除所有预设 `.active` 态，但拖动全局 `.beta-bar` 时保留当前预设激活态；
  - 控件单元去灰底，采用透明背景 + `border-top: 1px solid var(--line-hair)` + 大写 `10px` 等宽标签 + 钴蓝滑块 + `0px` 锐角 `1px solid var(--ink-main)` 无上限数字输入框（严禁锁死滑块最大值截断手输）。
- **CFADS vs 应还本息柱线图**：
  - `0px` 锐角柱：应还本息 `#d4d8e2`，CFADS 达标年（`DSCR >= 1.0x`）实心 `#1342ff`，不足年（`< 1.0x`）实心 `#09090b`；
  - DSCR 折线与圆点 `#1342ff`（`1.8px`），`1.0x` 警戒线为 `#09090b` 虚线（`4,3`）；纵轴按 `Math.max(baseFloor, ...values) * 1.1` 动态重标定防极端手输截顶。

### L13 · 新增龙卷风敏感性图 + 9 列逐年现金流表 + Tab 4 书目目录（Col 4）
1. **`L13-A` 龙卷风单因子敏感性图（Tornado Chart · Tab 3 新增标配模块）**：
   - **定位与计算铁律**：以当前模拟器参数为基准中轴 $Y_0$，对 6 至 7 个核心风控变量逐一执行单因子双向冲击（OAT），**必须调用真实 `calcDscrCore` 完整重跑 8 年现金流（含增值税留抵、附加税与 5 年亏损结转）**，按总波动跨度 $|Y^{+} - Y^{-}|$ 降序排列。
   - **双口径 × 三指标切换（`.btn-mono-bare`）**：
     - 冲击口径：`实盘冲击`（政策/合同真实边界，如容量电价 `0` 至顶格、本金增减额、现货 ±25%、调频 ±30%、地租、滑坡、电芯衰减）与 `对称±20%`（标准化纯模型弹性排名）；
     - 目标指标：`累计 DSCR`、`最低单年 DSCR`、`8 年现金流缺口(万)`；并支持 `全宽放大 / 双图并排` 视图切换。
   - **视觉编码（按结果好坏归边）**：
     - 中轴垂直线 `1.5px solid var(--ink-main)` 标注当前基准值；
     - **左侧承压下行臂**：`url(#pat-ink-dots)` 黑网点填充 + `1px` `#09090b` 描边，外侧标负向 `Δ`；
     - **右侧改善上行臂**：`#1` 头号杠杆实心 `#1342ff`，`#2..#n` 用 `#b9c7fd` + `#1342ff` 描边，外侧标正向 `Δ`；
     - 叠画竖向业务底线：`1.00x` 保本线（`#09090b` 虚线）与 `1.10x` 安全线（`#1342ff` 虚线）；
   - **可点击反演探针 + 同序定量表**：悬停显示冲击条件、指标前后变化与 `ΔCFADS`；点击任一可调因子条形可直接将冲击代入上方模拟器并弹出**一键还原冲击前参数**条；图下方紧接实时同序的 9 列敏感性定量表（含 `单因子可跨 1.10x / 仅可跨 1.00x / 单因子不足 1.00x` 判定徽标）。
2. **`L13-B` 逐年现金流与偿债明细表（9 列 + `<tfoot>`）**：
   - 与 `L11` 共用档案透明黑线表风格：`<thead>` 透明底 `1px solid var(--ink-main)`、`<tfoot>` 透明底顶 `1.5px solid var(--ink-main)`，全部数字 `tabular-nums`，`DSCR >= 1.0x` 为 `#1342ff` 加粗，`< 1.0x` 为 `#09090b` 加粗。
3. **`L13-C` Tab 4 96 点子看板目录（书目索引模式）**：
   - 以档案手册 `Table of Contents` 替代 3 列卡片网格：标题 `96-Point Child Dashboards. V3.5`，右上配 `.btn-mono-bare` 切换（`ANNUAL RMB` / `FILE PATH`）；
   - 每行采用 `auto 1fr auto` 布局（编号标题 + 虚点引导线 + 右对齐等宽年化收益或相对路径），下方紧跟一行弱化灰字审计定位说明；悬停整行标题与右栏等宽值同步切至 `#1342ff`。

---

## 5. 96 点逐日审计子看板的蓝图主题映射规则

若用户在生成独立 96 点逐日审计子看板时同样显式启用 `ui_theme=blueprint`，直接沿用 §2 Tokens 与 §3 纹理库，关键图层按如下规则确定性映射（保留全部 DOM/图层契约 ID 与 `viewBox` 尺寸）：

| 96 点子看板部件 | 默认规范 (`Editorial Audit`) | 档案蓝图手册版 (`Archival Blueprint`) |
| --- | --- | --- |
| 报头、情景切换与 `.beta-bar` | 浅灰凹槽 + 深青实心按钮 | 继承 `L1`：透明发丝线 + `.btn-mono-bare` + ASCII 刻度 |
| 口径横幅与抽屉（`#methodDrawer`/`#tsDrawer`） | 浅色洗 1px 框 | 继承 `L2`：0px 锐角实线/虚线/浅灰档案框 |
| 顶部 5 格 KPI 轨 | 顶 2px 墨线 + 浅青 Hero | 继承 `L3`：全周墨框 + 钴蓝/警戒红洗 + 铭牌 |
| 上图 `#svgPrice`（`1220×472`） | 蓝 DA / 紫 RT / 琥珀保本 | 铺 `pat-bp-grid`；DA `#1342ff`、RT `#6b87ff` 虚线、保本 `rgba(9,9,11,0.5)` 虚线；零电价 `pat-cobalt-dots`、负电价 `pat-ink-dots` |
| 下图 `#svgDispatch`（`1220×236`） | 蓝充 / 橙放 / 深绿 SOC | 充 `#1342ff` (`0.26`)、放 `#09090b` (`0.20`)、SOC 线 `#1342ff` 加 `4.6px` `#fbfbfb` 描边、`layerC1` `#09090b` 虚线、`layerStressBand` `pat-ink-dots` |
| 情景梯度表与 11 列分月表 | 2px 黑顶线 + 多色比例条 | 继承 `L11` 透明黑线表；比例条改用三段式（黑网点压力 / `#b9c7fd` 调减 / `#1342ff` 锚点与虚框天花板） |

---

## 6. 自动化验收门禁（Blueprint QA Gate）

除完整继承默认规范 §4 与 §5.3 的全部功能、离线字体、零 `NaN`、零外链 URL、首屏 `scrollY === 0` 与无上限手输门禁外，本主题交付前必须额外通过以下 6 项专项核验：

1. **零散写裸黑/裸白**：除 `:root` Token 声明外，样式与内联 SVG 中零裸 `#000`/`#000000`/`#fff`/`#ffffff`；全站无 `clamp()` 与 `border-left >= 4px`。
2. **几何与控件纪律**：所有内容容器与表格徽标 `border-radius === 0px`；仅 `.btn-tactile` 允许 `4px` 圆角与内斜角阴影；导航与预设栏统一 `.btn-mono-bare`。
3. **手术刀警戒红作用域**：核验 `--alert-crimson`（`#c42828`）仅出现在 `L3` KPI 轨与 `L9` 瀑布图扣减柱内，不向 `L5`/`L6`/`L8`/`L10`/`L11`/`L12`/`L13` 扩散。
4. **SVG 印刷纹理挂载**：`L4`/`L5`/`L6`/`L7`/`L9`/`L13-A` 对应 `<pattern>` 在 DOM 中真实存在且被引用，无断链 `url(#...)`。
5. **三项状态一致性**：调整 `.beta-bar` 时 `#topDscrPill`、`#t3Verdict`、`L3` S3 Hero 三处数字一致；切换 4-Tab 与 Tab 2 列组时 `#betaLiveHint` 精确切换 `β 无关` 与 `Tab 4 目录` 后缀；手动改动 Tab 3 任一控件（含 `<select>` `onchange`）自动清除预设激活态。
6. **龙卷风 OAT 闭环**：切换 `实盘冲击 / 对称±20%` 与 `累计 DSCR / 最低年 DSCR / 8年缺口` 时条形按跨度严格降序重排，下方定量表同序更新；点击任一可调因子条形后模拟器即时重算，点击一键还原精确复原至冲击前数值。

---

## 7. 待验收后接入 `SKILL.md` 的开关草案（本阶段暂不写入 `SKILL.md`）

本规范验收定稿后，建议在 `SKILL.md` 的资产索引与看板生成节以如下最小侵入开关挂载（**缺省恒走原版 `Editorial Audit Terminal v1.0`**）：

```markdown
- Dashboard UI Theme Switch (default `editorial-audit`, opt-in `blueprint`):
  - Default (`ui_theme=editorial-audit`, when user does not specify a visual theme): follow `assets/spot-dashboard-ui-spec.md` (Editorial Audit Terminal v1.0) and `assets/spot_dashboard_template.html`.
  - Opt-in (`ui_theme=blueprint`, ONLY when user explicitly requests "蓝图风 / 档案手册风 / Making Software / blueprint UI"): follow `assets/spot-dashboard-ui-spec-blueprint.md` (Archival Blueprint Manual v1.0). Never replace the default theme unless explicitly requested.
```
