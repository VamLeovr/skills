# 储能现货可视化看板 UI 设计规范（Editorial Audit Terminal v1.0）

适用于 `lease-project-scan` 自动生成的 96 点逐日审计看板（`assets/spot_dashboard_template.html`）以及多 Tab 综合决策看板（如《节点电价与多情景综合分析看板》）。严格遵循 **60–30–10 视觉权重解耦**（60% Hue 220° 纸感底噪 + 30% 社论墨色与发丝线 + 10% OKLCH 低彩度浅色洗与 `2px` 锐角像素强锚点）。

## 1. Design Tokens（Hex 回退 + OKLCH 双层声明，禁止裸写 `#000` / `#fff`）

```css
:root {
  --bg-canvas: #f5f7f9;      --bg-canvas: oklch(0.974 0.006 220);
  --bg-surface: #fbfcfd;     --bg-surface: oklch(0.992 0.004 220);
  --bg-recessed: #ebf0f3;    --bg-recessed: oklch(0.952 0.008 220);
  --line-hair: #dce3e8;      --line-hair: oklch(0.89 0.009 220);
  --line-strong: #bfc9d1;    --line-strong: oklch(0.80 0.012 220);
  --ink-main: #182026;       --ink-main: oklch(0.20 0.015 225);
  --ink-body: #34414b;       --ink-body: oklch(0.35 0.014 225);
  --ink-muted: #56636e;      --ink-muted: oklch(0.46 0.014 225);

  --accent-grid: #0f5c6e;    --accent-grid: oklch(42% 0.095 212);
  --accent-grid-soft: #e4f1f4; --accent-grid-soft: oklch(94.5% 0.022 212); --accent-grid-line: #b7d7de;
  --data-da: #16598f;        --data-da: oklch(46% 0.11 232);
  --data-dis: #c95c1e;       --data-dis: oklch(57% 0.15 48);
  --data-rt: #6e41a8;        --data-rt: oklch(48% 0.13 295);
  --data-rt-soft: #f4effa;   --data-rt-soft: oklch(95.5% 0.020 295); --data-rt-line: #d6c5eb;
  --data-ceiling: #9a6b16;   --data-ceiling: oklch(55% 0.13 78);
  --data-ceiling-soft: #fbf5e6; --data-ceiling-soft: oklch(96.5% 0.026 82); --data-ceiling-line: #e4cf9b;
  --data-risk: #b92b27;      --data-risk: oklch(50% 0.17 24);
  --data-risk-soft: #fdf0ef; --data-risk-soft: oklch(95.8% 0.020 24); --data-risk-line: #eab9b7;
  --data-soc: #0d6e5d;       --data-soc: oklch(45% 0.10 175);
  --data-ok: #15663e;        --data-ok-soft: #eaf6ef; --data-ok-line: #b4dcc4;
  --data-c1: #7c3aed;
}
```

**情景梯度自然色谱（表格比例条专用）**：压力底线深红 `#b92b27` -> 倒挂受罚浅红 `#cf5753` -> 日前基准深青 `#0f5c6e` -> 捕获 25% 蓝青 `#2c7da0` -> 捕获 50% 靛蓝 `#5862b0` -> 捕获 75% 灰紫 `#6e41a8` -> 纯 RT 上限深紫 `#7b4db8` -> DA+RT 双市场 100% 天花板琥珀金 `#9a6b16`。

## 2. 离线三栈字体与固定 `rem` 字阶（零外链 CDN）

- **社论衬线 (`--font-serif`)**：`"Source Serif 4", "Songti SC", "Noto Serif SC", Georgia, serif` — 主标题 `<h1>`、章节 `<h2>`、日视图日期、KPI 首格 Hero 大数（强制 `tabular-nums lining-nums`）。
- **无衬线正文 (`--font-sans`)**：`"Manrope", "PingFang SC", "Noto Sans SC", -apple-system, BlinkMacSystemFont, sans-serif` — 正文、按钮、表头；说明文案 `max-width: 68ch` 至 `72ch`。
- **等宽精算 (`--font-mono`)**：`"JetBrains Mono", ui-monospace, "SFMono-Regular", Menlo, Monaco, monospace` — 表格数字、坐标刻度、像素微标（强制 `tabular-nums lining-nums`）。
- **固定字阶（禁用 `clamp()`）**：`--fs-xs: 0.75rem` (12px) / `--fs-sm: 0.875rem` (14px) / `--fs-md: 1.125rem` (18px) / `--fs-kpi: 1.25rem` (20px，次级 KPI 数值) / `--fs-lg: 1.5rem` (24px) / `--fs-xl: 1.875rem` (30px)。
- **圆角与间距**：微标/标签/比例条 `2px`，交互按钮/输入框 `3px`，容器/面板/Tooltip `4px`，报刊粗黑线表框 `0 0 4px 4px`；间距严格 `4px` 步进。
- **离线字体内嵌铁律**：模板严禁包含 `http://`、`https://`、Google Fonts `@import` 或任何外部 CDN 链接；通过 `@font-face { src: url("data:font/woff2;base64,...") format("woff2"); }` 直接内联拉丁与数字可变字体子集（`JetBrains Mono` 31 KB + `Manrope` 24 KB + `Source Serif 4` 122 KB，Base64 约 233 KB），确保任意断网 Mac/Windows 电脑像素级还原字体美学，中文字符优雅回退至系统原生宋体/苹方/微软雅黑。

## 3. 六段式阅读流与核心组件规范

主容器 `.shell`：`max-width: 1560px; margin: 0 auto; padding: 24px 28px 52px;`。

1. **开放式社论报头 (`.open-header`)**：无外框，底 `1px solid var(--line-strong)`；顶部 `11px` 等宽大写 eyebrow + 衬线 `<h1>` + 单行 `.param-ribbon`（动态展示装机/调频物理拆分、样本区间、费率口径与扩频提示）；右侧为轻量虚线下划线文字按钮（`方法论与公式 ▾`、`口径与术语说明 ▾`、`物理守恒自检 ▾`）。
2. **控制条与日前实现系数微调栏 (`.control-strip` & `.beta-bar`)**：左置 3 组 8 按钮 `.seg-control`（调减主线 `日前实盘×β / 捕获 25% / 50% / 75%`｜理论上限 `DA* / RT* / DA+RT*` 灰标 `β无关`｜压力底线 `倒挂日被动受罚`；`role="tablist"` 与 `←/→` 键盘切换且 `stopPropagation()`）；右置 `.audit-pill`（分仓物理违约绝不用合成数组重算）。紧贴控制条下方为单行 `38px` 凹陷 `.beta-bar`（`80%/85%/90%/100%` 预设、`50% - 100%` 滑块、数字输入框及重置按钮，零 Python 浏览器端瞬时联动；RT-only 自动隐藏）。
3. **口径判定横幅与平滑抽屉 (`.verdict-banner` & `.smooth-drawer`)**：全周 `1px` 同色细框 + 低彩度浅色洗 + 左侧实心反白像素代码块 `.verdict-code`；**严禁 `border-left >= 4px`**。审计抽屉、术语抽屉、双层方法论说明书抽屉（`#methodDrawer`）及**两阶段双结算默认折叠对照抽屉（`#tsDrawer`，按初始 $\beta_0$ 锁定，左栏独立单轴偏差预算 SVG 图 + `RT*`/`DA+RT*` 水平细参考线 + 单列 $K$，右栏 4 列对照表明确区分 $\alpha_{\text{dev}}$ 与容量份额 $\alpha$）**统一采用 `display: grid; grid-template-rows: 0fr -> 1fr`（`0.24s cubic-bezier(0.22, 1, 0.36, 1)`）。
4. **非对称 KPI 决策轨 (`.kpi-rail`)**：`1.48fr repeat(4, 1fr)`，顶 `2px solid var(--ink-main)` 粗黑报刊线、底 `1px solid var(--line-strong)`、列间 `1px` 发丝线；首格 `.kpi-hero` 铺低彩度浅色洗配衬线 `1.875rem` 大数与较基准增减幅，右侧 4 格保持 `--bg-surface` 纸白底与 `--fs-kpi` (`1.25rem`) 等宽黑字。
5. **96 点交互工作区 (`.audit-workspace`)**：`270px minmax(0, 1fr)`，`align-items: stretch`。
   - 左侧 `.day-rail` 禁止写死高度：内部 `.day-scroll-wrap { position: relative; flex: 1; min-height: 240px; }` 包裹 `.day-scroll { position: absolute; inset: 0; overflow-y: auto; }`，保证底边严密齐平右侧双图；选中日定位必须用 `sc.scrollTop = ...`，禁止调用 `scrollIntoView()` 避免首屏跳动。
   - 右侧双联 SVG（`PAD_L=66, PAD_R=96` 像素垂直对齐）：
     - 上图 `id="svgPrice"` `viewBox="0 0 1220 472"`（高 `472`、主副比 `2.0:1`，6 等分细灰线）；日前实线 `#16598f`、`2.2px`；实时虚线 `#6e41a8`、`1.8px`；保本线琥珀虚线 `#9a6b16`；零电价浅绿阴影 `#eaf6ef`、负电价浅红阴影 `#fdf0ef`（出现时必配图例）；双市场模式叠加 `#9a6b16` 包络带与命中点圆标。
     - 下图 `id="svgDispatch"` `viewBox="0 0 1220 236"`，保留契约图层 ID：`layerGrid`、`layerC1`（紫色 C1 限充/限放虚线）、`layerStressBand`（倒挂被动执行浅红底带）、`layerPowerBars`（蓝充/橙放，透明 `0.28 -> hover 0.84`，双市场模式柱顶加 `3px` 深青/灰紫像素微帽）、`layerSocLine`（`#0d6e5d` 加 `4.6px` 纸白描边）、`layerEndpoints`（空心起点圆 + 实心终点圆）。
6. **报刊级汇总表区**：外框顶 `2px solid var(--ink-main)`、`border-radius: 0 0 4px 4px`。
   - **情景梯度表**：按风险层级分组行 `.group-row` 留白；仅基准行铺 `--accent-grid-soft`、双市场天花板行铺 `--data-ceiling-soft`；定位列用 `2px` 像素徽标 `.role-badge`；年化净收益列右侧嵌 `108px × 10px` 绝对比例条 + 墨黑竖线 `.prop-bar-ref` 锚定日前基准；紧邻右侧仅列纯等宽文字 `较日前 Δ%`（禁止并排双条）。
   - **分月审计表（11 列 + `<tfoot>`）**：`月份 | 有效日 | 日前均差 | 实时均差 | 加权充电均价(--data-da) | 加权放电均价(--data-dis) | 月充电 | 月放电 | 日均循环 | 月净收益 | 倒挂日`。均价单元格 `title` 悬停展示含政策附加有效均价；底部 `<tfoot><tr class="total-row">` 顶 `2px` 黑线，累加列求和、日均列按有效日加权、均价列按全年电量全局加权；点击月份行联动筛选并跳转至图表区。

## 4. 自动化验收红线（QA Gate）

1. 零 `border-left >= 4px` 装饰条；2. 零卡片嵌套与等宽 KPI 克隆卡；3. 屏显样式零裸 `#000`/`#fff` 且模板零外链 URL；4. 初始加载 `window.scrollY === 0`；5. `svgPrice` `viewBox` 高 `>= 472`、主副图高比 `2:1`；6. 宽屏下左右栏底边严密齐平；7. 所有色带/辅助线/微帽必配图例；8. 情景表零双进度条、分月表必含充放加权均价与 `<tfoot>` 汇总行；9. 所有大数与表格列开启 `tabular-nums`。

## 5. 多 Tab 综合决策看板组件细则（4-Tab 乐高体系 `M1-b` 至 `M6-b`）

当电网侧独立储能项目同时具备全年 96 点节点电价、多组敏感性回测（如主基准 / 调频拆分 / 裸价差 / C1 限额）以及项目级偿债现金流模型时，可按以下 4-Tab 综合决策看板规范合成离线单文件 HTML（如《节点电价与多情景综合分析看板》）。

### 5.1 视觉基座、离线字体复用与容器骨架

1. **视觉与排版继承**：完整沿用 §1 全部 `:root` Tokens（Hex 回退 + OKLCH 双层声明）、§2 固定 `rem` 字阶（禁用 `clamp()`）与 `tabular-nums lining-nums` 等宽数字规范。
2. **离线三栈字体单点复用**：综合看板生成器直接从同目录 `assets/spot_dashboard_template.html` 的 `<style>` 中正则提取 3 段 Base64 `@font-face` 声明内联至产物，严禁引入任何 `http://`/`https://` 外链 CDN，也无需在 `assets/` 中重复存放第二份 233 KB 字体副本。
3. **顶栏与主控区**：
   - `.open-header`：顶部 eyebrow + 衬线 `<h1>` + `.param-ribbon`（节点、样本区间、引擎版本与政策文号），右侧 `.header-links` 放置指向各 96 点子看板的相对路径链接。
   - `.control-strip`：左置 4-Tab `.seg-control`（`role="tablist"`，依次为 `一、充放电行为梳理`、`二、多情景九维收益矩阵`、`三、DSCR 偿债模拟器`、`四、96 点子看板目录`，实心 `--accent-grid` 激活态配 `2px` `.seg-tag`）；右置 `.audit-pills`（物理 SOC 0 违约与全母本同时充放 0 点绿标、费用压降黄标、基准 DSCR 随 $\beta$ 联动的动态风险标）。
   - 全部章节结论统一使用 `.verdict-banner`（全周 `1px` 同色细框 + 低彩度浅色洗 + 实心反白 `.verdict-code`，禁用 `border-left >= 4px` 旧 `.callout`）。

### 5.2 六大乐高组件规范（`M1-b` 至 `M6-b`）

1. **`M1-b` 全局常驻日前实现系数栏 (`.beta-bar`)**：
   - 紧贴主 Tab 控制条下方，跨 4-Tab 常驻；含 `80% / 85% / 90% / 100%` 预设按钮、`50% - 100%` 滑块（步进 `5%`）、整数输入框（`50 - 100`，步进 `1%`）、复位默认按钮及右侧实时口径提示（`#betaLiveHint`）。
   - 零 Python 浏览器端瞬时联动 Tab 1、Tab 2、Tab 3 全部图表、表格与模拟器下拉选项（通过 `requestAnimationFrame` 合帧防抖）；前端合成公式与 `spot_price_backtest.py` 严格一致（`da_real = da * beta`，`capture_α = (1 - α) * da_real + α * dual`，压力 A/B 读取 `stress_scalars` 4 标量；当 `|beta - beta0| < 1e-6` 时直显后端原值，消除 `0.01 万` 尾差）。
2. **`M2-c` Tab 2 三聚类列组切换与 `.beta-bar` 语义对齐**：
   - 多情景九维汇总表顶部配置 `.mini-seg` 三列组切换按钮：`核心决策 (8列)` 与 `调减与压力 (9列)` 动态挂载 `随β=XX%` 微标（表头 `日前实盘(×XX%)`、全部联动数值与底部 `<tfoot>` 主锚点随滑块同步刷新）；`理论上限与缺口 (8列)` 挂载 `β无关` 微标。
   - 当用户切入 `理论上限与缺口` 组时，顶栏 `.beta-bar` 右侧 `#betaLiveHint` 同步追加提示 `"当前表格为理论上限组（β 无关）"`，保持与 96 点子看板一致的心智边界。
   - 表格外框统一 `.tbl-frame`（顶 `2px solid var(--ink-main)`、`border-radius: 0 0 4px 4px`）、`2px` `.role-badge`、锚点行 `.row-anchor` 铺浅青底、底部 `<tfoot><tr class="total-row">` 顶 `2px` 黑线。
3. **`M3-b` Tab 2 全量程哑铃图**：
   - 水平轴量程覆盖 `0` 至最高情景 `DA+RT*` 上限（含留白），全量呈现所有敏感性情景从 `压力 B` 到 `捕获 75%` 的浅青实心带（`stroke-width: 5`）与 `捕获 75%` 延伸至 `DA+RT*` 琥珀金菱形的细虚延长线；彩色圆点依次标注 `压力 B`、`日前实盘×β`、`捕获 25% / 50% / 75%`，按需叠加客户/托管方拍定收益竖向红虚参考线，随 $\beta$ 实时平移。
4. **`M4-c` Tab 2 9 柱收益桥瀑布图 + 天花板虚线参照柱**：
   - 左侧 9 柱完整桥接 `裸价差 DA* -> 费用扣减 -> 全容 DA* 小计 -> 调频拆分 -> 拆分 DA* 小计 -> ×β 折扣 -> 实盘基准 -> +25% 分簇增厚 -> 推荐锚点`（无调频拆分或无政策费项目按实际步数删减），右侧以浅灰竖向虚线分隔并列两根半透明虚线框参照柱（`纯 RT* 理论上限`、`DA+RT* 双市场上限`），清晰隔离可执行估值与非因果天花板。
5. **`M5-b` Tab 3 偿债模拟器、无上限输入铁律与折叠审计抽屉**：
   - **预设与控件分工铁律**：保守授信判断沉淀在顶部预设按钮栏（`.preset-bar`，如 S1 悲观底线至 S6 乐观改善及降额适配）；**模拟器输入控件严禁人为锁死上限**（不得把滑块截断在客户原表假设或省内真实头部站点实盘值以下，阻断反向压测）。
   - **双模式与无上限手输**：现货首年净收益支持 `.mini-seg` 双模式切换——`按 9 维档位选（随 β 联动）`（`<select>` 覆盖压力 B 至捕获 75% 及裸价差对照）与 `自由调节（滑块 + 无上限数字输入框）`；辅助服务（如二次调频）等高波动收入项均采用**宽松滑块 + 同行无上限 `<input type="number" min="0">` 双向联动**，键入超出滑块上限的任意非负数值均可即时重算，且下方 SVG 柱线图坐标轴必须按 `Math.max(baseFloor, ...values) * 1.1` 自动重标定防溢出；调频控件下方附省级最新政策锚定依据注脚。
   - **折叠财务审计抽屉**：模拟器标题栏右侧配 `.drawer-btn`，控制默认折叠的 `.smooth-drawer`（`aria-expanded="false"`），以 4 列表格（`编号 | 原表位置 | 原表公式缺陷诊断 | 本模拟器修订口径`）完整留痕工作簿审计修复项（如 C1 至 C6）。
   - **底部输出区**：5 格非对称 `.kpi-rail`（首格 Hero 展示累计 DSCR 及含保证金冲抵口径，随 `>=1.10x` / `<1.00x` 切换绿/红浅色洗）+ `.grid-2`（左置 `CFADS vs 应还本息 + DSCR 折线 + 1.0x 红虚警戒线` SVG，右置逐年现金流 `.tbl-frame` 明细表与 `<tfoot>` 合计行）。
6. **`M6-b` Tab 1 含费均价强化与 Tab 4 子看板目录**：
   - **Tab 1 顶部 6 格非对称 KPI 轨 (`.kpi-rail.cols-6`，`1.42fr repeat(5, 1fr)`)**：首格 Hero 展示含费全容日前实盘（`×β`）；第 5 格突出展示**实测充/放含费有效均价**（主数 `eff_chg / eff_dis 元(含费)`，次行并列裸均价与度电净毛利）；
   - **Tab 1 行为图表与实证对比表**：`.grid-2`（96 点均价与充放频次分布含/裸切换图 + 分月含费/裸价差收益与倒挂日双轴图）+ `.grid-3`（循环分桶堆积条 + 收益集中度帕累托曲线 + 实证对比表，表中以 `.row-anchor` 独立高亮行展示`实测充/放含费均价（元/MWh）`并附四项费用拆解悬停 `title`）+ 全样本单日净收益日历热力图（`.cal-grid`，5 档离散色阶）。
   - **Tab 4 96 点子看板目录 (`.link-grid`)**：3 列响应式卡片（`.link-card`，顶 `2px solid var(--accent-grid)` 细线），以相对路径直达新版 v3.5 96 点审计子看板（如 `main` / `fm20` / `bare`），附核心年化数字与审计定位说明。

### 5.3 4-Tab 综合看板专属 QA 门禁

除满足 §4 全部基础门禁（零 `border-left >= 4px`、零 `clamp()`、零裸 `#000`/`#fff`、零外链 URL、首屏 `scrollY === 0`、三款内嵌字体全 `loaded`、`tabular-nums`）外，交付前必须通过以下专项验收：
1. 切换全部 4 个 Tab 及 Tab 2 三组列视图，DOM 全文零 `NaN` / `undefined`；
2. 调整 `.beta-bar` 至非默认整数（如 `80%`、`82%`），核验 Tab 1 月度图/KPI/实证表、Tab 2 瀑布图/哑铃图/核心与调减列组及 Tab 3 现货下拉项同步更新；切入 Tab 2 `理论上限与缺口` 组时，顶栏提示精确显示 `β 无关`；
3. 在 Tab 3 自由手输超出滑块上限的极端收入值（如 `5000`），核验数值不被滑块截断、DSCR 实时重算、SVG 坐标轴自动重标定无截顶；点击预设按钮可一键复位；
4. Tab 3 财务审计缺陷抽屉初始保持折叠（`aria-expanded="false"`），点击可平滑展开完整修复对照行；
5. Tab 4 全部子看板相对路径链接在同目录层级下 100% 指向真实存在的 HTML 文件。

### 5.4 通用 4-Tab 模板入包边界说明

`assets/` 当前仅内嵌 96 点逐日审计子看板通用模板（`spot_dashboard_template.html`），暂不单独打包完整 4-Tab 综合看板模板：96 点子看板拥有跨省完全一致的物理与 9 维数据结构，适合由引擎确定性一键渲染；4-Tab 综合看板的 Tab 3 现金流模型（租赁期限、利率与保证金结构、县市附加税率、折旧税率拆解、省级容量电价与调频滑坡机制及客户工作簿 C1 至 Cn 公式缺陷）高度随项目变化，强行固化通用 JS 计算器易引发跨省错算与高维护负担。待累计沉淀 2 至 3 个不同省份的独立储能 4-Tab 实盘案例并收敛参数化现金流 Schema 后，再评估向 `assets/` 抽离轻量化 4-Tab 壳层模板（仅固化公共样式、`.beta-bar` 与 Tab 1/2/4 通用渲染器，字体仍运行时从 `spot_dashboard_template.html` 提取）。
