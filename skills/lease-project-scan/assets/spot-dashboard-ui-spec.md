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

## 5. 多 Tab 综合决策看板复用规则

复用至多章节综合看板（如《节点电价与多情景综合分析看板》）时：① 继承全部 `:root` Tokens 与离线三栈字体，主 Tab 栏复用 `.seg-control` 实心激活 + `2px` 微标；② 全部结论块改用 `.verdict-banner` 淘汰旧 `.callout` 粗左边框；③ 顶部指标区改用 `.kpi-rail`；④ 全部敏感性矩阵与情景表统一顶 `2px` 粗黑线、`2px` 徽标与 `<tfoot>` 汇总行。
