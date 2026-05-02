# hv-analysis Reader Friction Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Upgrade `hv-analysis` so generated reports use natural inline heuristic questions, better term explanations, source-tiered citations, and quality-first length checks.

**Architecture:** Keep the current skill-based report generator. Update `SKILL.md` for generation rules, update `scripts/md_to_pdf.py` for stable HTML/PDF components, then validate with dry-run prompt checks and a small rendered sample.

**Tech Stack:** Markdown, inline HTML blocks, Python `markdown`, WeasyPrint/Chrome PDF export fallback, shell-based smoke checks.

---

### Task 1: Add A Minimal Fixture For Heuristic Cards

**Files:**
- Create: `skills/hv-analysis/test-fixtures/reader-friction-sample.md`

**Step 1: Create the fixture**

Create a small Markdown fixture that contains one heading, one `doc-ref`, one inline Feynman term explanation, and four heuristic cards:

```markdown
# 读者摩擦测试报告

山西独立储能项目更像工程资产、调度资产和交易资产的组合。EMS（能量管理系统，可以理解为负责算电怎么充、怎么放、怎么跟市场和调度联动的大脑）会直接影响收益。

<div class="heuristic-card heuristic-judgment">
  <div class="heuristic-label">启发式提问｜判断追问</div>
  <div class="heuristic-body">如果一个项目申报了调频能力，但并网、通信、调度、性能测试和 EMS 联调没有全部跑顺，账面上的调频收入应该打几折？</div>
</div>

<div class="heuristic-card heuristic-market">
  <div class="heuristic-label">启发式提问｜市场追问</div>
  <div class="heuristic-body">当前市场更关注储能电站的容量租赁收入，还是辅助服务收入的可持续性？</div>
</div>

<div class="heuristic-card heuristic-counter">
  <div class="heuristic-label">启发式提问｜反直觉追问</div>
  <div class="heuristic-body">如果电芯价格继续下降，已经投运的项目反而会承受哪些竞争压力？</div>
</div>

<div class="heuristic-card heuristic-practical">
  <div class="heuristic-label">启发式提问｜落地追问</div>
  <div class="heuristic-body">项目公司需要拿到哪些调度、结算和性能测试数据，才能证明收益模型可以被贷款机构复核？</div>
</div>
```

**Step 2: Commit**

```bash
git add skills/hv-analysis/test-fixtures/reader-friction-sample.md
git commit -m "test: add hv-analysis reader friction fixture"
```

### Task 2: Add Renderer CSS For Inline Question Cards

**Files:**
- Modify: `skills/hv-analysis/scripts/md_to_pdf.py`
- Test: `skills/hv-analysis/test-fixtures/reader-friction-sample.md`

**Step 1: Add CSS classes**

In `CSS_TEMPLATE`, after the `.doc-ref a` rule, add:

```css
.heuristic-card {
    margin: 3.5mm 0 4.5mm 0;
    padding: 3.2mm 4mm;
    border-radius: 4pt;
    border: 0.7pt solid #c8d6dc;
    background: #f6faf9;
    break-inside: avoid;
    page-break-inside: avoid;
}

.heuristic-label {
    font-size: 8.6pt;
    font-weight: bold;
    color: #1a5276;
    margin-bottom: 1.2mm;
}

.heuristic-body {
    font-size: 10pt;
    line-height: 1.65;
    color: #243746;
}

.heuristic-judgment {
    border-left: 3pt solid #1a5276;
}

.heuristic-market {
    border-left: 3pt solid #1e8449;
}

.heuristic-counter {
    border-left: 3pt solid #8e44ad;
}

.heuristic-practical {
    border-left: 3pt solid #ba4a00;
}
```

**Step 2: Render the fixture**

```bash
python skills/hv-analysis/scripts/md_to_pdf.py \
  skills/hv-analysis/test-fixtures/reader-friction-sample.md \
  /tmp/hv-analysis-reader-friction-sample.pdf \
  --title "读者摩擦测试报告"
```

Expected:

- HTML generated at `/tmp/hv-analysis-reader-friction-sample.html`.
- PDF generated at `/tmp/hv-analysis-reader-friction-sample.pdf`.
- No script error.

**Step 3: Inspect generated HTML**

```bash
rg -n "heuristic-card|启发式提问｜判断追问|启发式提问｜落地追问" /tmp/hv-analysis-reader-friction-sample.html
```

Expected: all four card labels appear.

**Step 4: Inspect generated PDF text**

```bash
pdftotext /tmp/hv-analysis-reader-friction-sample.pdf - | rg "启发式提问｜判断追问|账面上的调频收入|落地追问"
```

Expected: extracted PDF text contains the labels and question bodies.

**Step 5: Commit**

```bash
git add skills/hv-analysis/scripts/md_to_pdf.py
git commit -m "feat: add hv-analysis heuristic card styles"
```

### Task 3: Rewrite Heuristic Question Rules

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`

**Step 1: Replace the current heuristic module section**

Replace the `### 启发式问题模块` section with rules matching the approved design:

```markdown
### 启发式问题模块

这是报告内置的无感交互模块。它的作用是在读者产生疑问前，把最值得追问的问题嵌入到相关正文附近，帮助零基础但高要求读者形成可复述、可判断、可继续追问的理解。

内部生成时从四类线索池取问题：

1. **共识线索**：多数严肃读者都会问的问题，例如边界、价值、谁付钱、谁控制稀缺资源、瓶颈在哪里。
2. **市场关注线索**：市场、行业媒体、研报、投资者、客户或从业者正在集中讨论的问题，例如资本市场叙事、供需周期、客户认证、政策会议议题、采购顾虑。
3. **反共识/反直觉线索**：少数人会问但能改变理解的问题，例如流行解释背后的隐藏假设、官方叙事和商业现实之间的缝隙、看似利好的反向风险。
4. **实务线索**：落地过程中的问题，例如生产、良率、资质、审批、认证、采购、交付、运维、合规、项目验收。

前台展示统一使用四类读者语义标签：

- `启发式提问｜判断追问`
- `启发式提问｜市场追问`
- `启发式提问｜反直觉追问`
- `启发式提问｜落地追问`

触发条件：

- 正文出现高摩擦概念，且该概念会影响后文理解。
- 正文结论依赖一个尚未完全展开的前提。
- 正文涉及关键 tradeoff、敏感性、边界条件或反向风险。
- 正文描述市场正在关注的争议或叙事。
- 正文描述实务环节，且执行失败会改变项目判断。
- 正文使用了线索材料或较弱证据，需要提醒读者证据强度。

输出规则：

- 问题跟随触发它的段落或小节出现，禁止固定堆在每章末尾。
- 每张卡片只放一个问题；同一位置有多个高价值追问时，可以连续放 2 张卡片。
- 不设置数量软上限；高价值问题可以多放。
- 问题必须是真问题，必须以问句形式呈现，并能引出后续研究或交互。
- 禁止装饰性反问、陈述句伪装成问题、泛泛提问和与前文脱节的问题。

使用如下 HTML 卡片格式：

```html
<div class="heuristic-card heuristic-judgment">
  <div class="heuristic-label">启发式提问｜判断追问</div>
  <div class="heuristic-body">如果一个项目申报了调频能力，但并网、通信、调度、性能测试和 EMS 联调没有全部跑顺，账面上的调频收入应该打几折？</div>
</div>
```

类名对应关系：

- `heuristic-judgment`：判断追问
- `heuristic-market`：市场追问
- `heuristic-counter`：反直觉追问
- `heuristic-practical`：落地追问
```

**Step 2: Remove fixed-index implication**

In the report skeleton, replace `六、启发式问题索引` with `六、启发式追问索引（可选）` and state that the index is only for collecting the strongest inline questions when useful.

**Step 3: Update QA checklist**

Update the checklist item from fixed four-category coverage to:

```markdown
- [ ] 启发式问题是否贴近触发段落，并使用 `判断追问 / 市场追问 / 反直觉追问 / 落地追问` 的前台标签？
- [ ] 启发式问题是否都是真问题，且没有陈述句伪装成问题？
```

**Step 4: Commit**

```bash
git add skills/hv-analysis/SKILL.md
git commit -m "feat: make hv-analysis heuristic questions inline"
```

### Task 4: Expand The Terms And Concepts Bucket

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`

**Step 1: Update the terms section**

In `### 术语与读者卡点清单`, add phrase-level detection requirements:

```markdown
额外注意短语级概念。很多阅读摩擦来自组合词，而不是单个词，例如：

- 缩写组合：`AGC响应能力`、`EMS联调`、`PCS变流器效率`
- 政策/市场组合：`辅助服务分摊机制`、`独立储能参与现货`、`容量租赁`
- 项目金融组合：`收益栈`、`贷后监测指标`、`现金流覆盖倍数`
- 报告自造概念：`调度资产`、`交易资产`、`工程资产`
```

**Step 2: Add explanation placement rule**

Add:

```markdown
正文解释应靠近首次有理解门槛的位置，而不是只在文末解释。解释目标是让读者继续读下去，不需要另行找 AI 问“这个词是什么意思”。
```

**Step 3: Update QA checklist**

Add:

```markdown
- [ ] 是否抽检了短语级术语，例如 `AGC响应能力` 这类组合概念？
- [ ] 正文附近的解释是否足够让零基础读者继续读下去？
```

**Step 4: Commit**

```bash
git add skills/hv-analysis/SKILL.md
git commit -m "feat: expand hv-analysis term bucket rules"
```

### Task 5: Add Source Tiering And Citation QA

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`

**Step 1: Update citation rules**

In `### 引用与链接规则`, add:

```markdown
引用分三层：

1. **一手文件**：官方政策页、官方 PDF、监管机构、交易所、标准组织、公司公告、项目官方文档。
2. **权威二手**：官方解读、行业协会、权威报告、严肃研报、专家机构文章。
3. **线索材料**：新闻稿、观察稿、转载、市场评论、提到某文件但无法直接取得原文的材料。

强结论优先绑定一手文件或权威二手。线索材料可以使用，但必须透明表述为“某材料提到”“该材料提供线索”。当正文提到一个文件名时，链接目标必须指向该文件本身；如果只能拿到线索材料，就链接线索材料自己的标题。
```

**Step 2: Add citation QA**

Add to PDF/report QA:

```markdown
- [ ] 抽检高风险引用：链接打开后的标题是否匹配正文所称文件？
- [ ] 线索材料是否按线索材料表述，没有冒充一手文件？
- [ ] 强结论是否有一手文件或权威二手支撑？
```

**Step 3: Commit**

```bash
git add skills/hv-analysis/SKILL.md
git commit -m "feat: add hv-analysis citation tiering"
```

### Task 6: Reframe Page-Length Acceptance

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`

**Step 1: Update length language**

Change language that treats 26 pages as the main target. Preserve it as a thin-report alarm:

```markdown
PDF 成品默认应达到 26 页以上；26 页是薄报告报警线。真正验收看必要模块覆盖、引用精度、信息密度和排版质量。启发式问题和术语解释只要能降低阅读摩擦，就算有效内容，篇幅可以自然扩展。
```

**Step 2: Add weighted acceptance target**

Add:

```markdown
验收权重建议：

- 必要模块覆盖：25%
- 引用精度：30%
- 信息密度：25%
- 排版质量：20%
```

**Step 3: Update checklist**

Replace the final page-count checklist item with:

```markdown
- [ ] PDF 是否触发薄报告报警线？若低于 26 页，是否确实因为主题简单且四项验收仍然充分？
- [ ] 是否存在为了页数堆 bullet、重复摘要或空洞扩写？
```

**Step 4: Commit**

```bash
git add skills/hv-analysis/SKILL.md
git commit -m "feat: reframe hv-analysis length acceptance"
```

### Task 7: Dry-Run The Three Existing Test Prompts

**Files:**
- Read: `skills/hv-analysis/test-prompts.json`
- Modify: `skills/hv-analysis/darwin-results.tsv` only if this project convention expects appending evaluation records.

**Step 1: Inspect prompts**

```bash
cat skills/hv-analysis/test-prompts.json
```

**Step 2: Structure dry-run each prompt**

For each prompt, check that the expected report outline would include:

- Inline heuristic cards near triggering paragraphs.
- Frontstage labels: `判断追问 / 市场追问 / 反直觉追问 / 落地追问`.
- Phrase-level terms in the bucket.
- Source tiers in citation handling.
- Page-length acceptance based on the four quality axes.

**Step 3: Record result**

Append a concise evaluation row to `skills/hv-analysis/darwin-results.tsv` if that file is already used as the local evaluation log.

**Step 4: Commit**

```bash
git add skills/hv-analysis/darwin-results.tsv
git commit -m "test: record hv-analysis reader friction dry run"
```

Skip this commit if no file changes are needed.

### Task 8: Run Runtime Link Refresh And Final Checks

**Files:**
- Runtime symlink: `~/.codex/skills/hv-analysis`

**Step 1: Refresh runtime skill link**

```bash
./scripts/link-runtime-skills.sh hv-analysis
```

Expected: runtime `hv-analysis` points to this repository's `skills/hv-analysis`.

**Step 2: Check git state**

```bash
git status --short
```

Expected: only intended files are changed or the tree is clean after commits.

**Step 3: Run final renderer smoke check**

```bash
python skills/hv-analysis/scripts/md_to_pdf.py \
  skills/hv-analysis/test-fixtures/reader-friction-sample.md \
  /tmp/hv-analysis-reader-friction-sample.pdf \
  --title "读者摩擦测试报告"
pdftotext /tmp/hv-analysis-reader-friction-sample.pdf - | rg "启发式提问｜判断追问|启发式提问｜市场追问|启发式提问｜反直觉追问|启发式提问｜落地追问"
```

Expected: all four labels appear in extracted PDF text.

**Step 4: Commit link-related tracked changes if any**

```bash
git status --short
git add <tracked-files-if-any>
git commit -m "chore: refresh hv-analysis runtime link"
```

Skip this commit if the link script changes only untracked or external runtime state.
