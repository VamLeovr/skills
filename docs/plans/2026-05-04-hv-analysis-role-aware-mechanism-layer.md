# hv-analysis Role-Aware Mechanism Layer Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Upgrade `hv-analysis` so it asks one default role/scenario question up front, then uses that answer to control terminology, heuristic questions, case relevance, and reading materials without changing the main HV narrative structure.

**Architecture:** Keep the current `hv-analysis` structure intact. Modify only the skill instructions and Darwin evaluation assets so the main report body still follows the original HV framing, while four high-variance modules become role-aware and mechanism-oriented: `术语解释`, `启发式提问`, `案例模块`, `延伸阅读`.

**Tech Stack:** Markdown skill spec, local test prompts, Darwin dry-run evaluation log, shell-based verification.

---

### Task 1: Add the default pre-generation role/scenario question

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`

**Step 1: Add a new pre-generation rule**

In the `## 前置准备` section, before `### 明确研究对象`, add a new subsection such as `### 目标读者与面向场景` with this behavior:

```markdown
默认提出 1 个前置问题：

`请定义本轮任务产物的目标读者和面向场景。`

这个问题用于确定术语解释、启发式提问、案例使用和延伸阅读的生成策略，不改变正文主叙事结构。

如果用户回答仍然模糊，可追加 1 个半结构化追问，例如：
`更偏行业扫盲、项目判断、投融资尽调、工程机制理解、客户沟通，还是内部汇报？`

除非答案仍然冲突或模糊，否则不得继续追问。
```

**Step 2: Preserve the current HV main body**

Add one explicit sentence:

```markdown
目标读者与面向场景只影响术语、启发式提问、案例模块和延伸阅读，不改变横纵主叙事结构、章节骨架和正文总体写法。
```

**Step 3: Commit**

```bash
git add skills/hv-analysis/SKILL.md
git commit -m "feat: add default role and scenario question to hv-analysis"
```

### Task 2: Add role-aware terminology rules

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`

**Step 1: Add a role-priority matrix**

In `### 术语与读者卡点清单`, add a rule that terminology must be ranked by:

- current reader role familiarity
- understanding blockage
- reuse frequency later in the report

Add a concrete example block:

```markdown
示例：
- 如果读者是金融租赁 / 投融资 / 尽调从业者，`SPV`、`直租`、`经营租赁` 默认降级，不进入高优先解释层。
- 同一场景下，`下网电量`、`占用容量`、`并网型/离网型费用承担`、`配电网`、`增量配电网`、`需求响应`、`接网`、`调度`、`220（330）kV专项评估` 应进入高优先解释层。
```

**Step 2: Add a mechanism-explanation skeleton**

Under the same section, add a reusable explanation template:

```markdown
对政策重 / 工程重 / 机制重主题中的高摩擦概念，优先用这 5 句骨架解释：
1. 它是什么
2. 它在系统里怎么运转
3. 谁受它约束
4. 它为什么影响项目判断
5. 最容易误解的地方是什么
```

**Step 3: Add a QA item**

In the checklist, add:

```markdown
- [ ] 术语优先级是否根据目标读者和面向场景做了收缩/扩张？
- [ ] 机制型术语是否按“是什么/怎么运转/谁受约束/为什么重要/易误解点”展开？
```

**Step 4: Commit**

```bash
git add skills/hv-analysis/SKILL.md
git commit -m "feat: make hv-analysis terminology role-aware"
```

### Task 3: Replace tip-like heuristic prompts with mechanism questions

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`

**Step 1: Add a question-depth rule**

In `### 启发式问题模块`, add a scoring gate:

```markdown
启发式问题的最低质量要求：
- 至少包含以下 4 类元素中的 2-3 个：变量、边界条件、成本/收益重新分配、后续验证动作。
- 不得只是压缩结论、提醒句或方向提示。
- 不得只问“为什么会这样”，而应优先问“哪个条件先成熟/哪个变量决定结果/谁付成本/谁拿收益/如何验证”。
```

**Step 2: Upgrade the index chapter**

In the skeleton, rename or redefine chapter 6:

```markdown
六、机制问题索引（可选）
[只汇总正文中最值得继续深挖的机制问题，不做浅提示、不做段落总结]
```

**Step 3: Add a role-sensitive rule**

Add:

```markdown
目标读者越专业，问题越应偏向机制拆解、变量判断和验证动作；目标读者越泛，问题越可偏向概念边界和框架理解。
```

**Step 4: Add checklist items**

Replace the current question checks with:

```markdown
- [ ] 启发式问题是否是“机制问题”而不是提示语或压缩判断？
- [ ] 每个问题是否至少包含变量、边界条件、成本/收益重新分配、后续验证动作中的 2 项？
- [ ] 第六章索引是否汇总的是高价值机制问题，而不是浅层提醒？
```

**Step 5: Commit**

```bash
git add skills/hv-analysis/SKILL.md
git commit -m "feat: deepen hv-analysis mechanism questions"
```

### Task 4: Make the case module conditional and layered

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`

**Step 1: Add a case-trigger rule**

Add a new subsection near the horizontal analysis or supporting-material rules:

```markdown
案例不是默认必备模块。

只有在以下任一条件下，才主动展开案例模块：
- 用户明确要求案例、试点、实践、项目落地样本
- 主题本身带有 `实践 / 试点 / 落地 / 项目推进` 语义
- 关键判断如果没有案例锚定会显得过于悬空
```

**Step 2: Add the 3-level case layering rule**

```markdown
一旦触发案例模块，必须分层：
- 主案例：直接支撑本题核心机制和核心论点
- 相邻案例：支撑相近机制、收益结构或融资结构
- 远缘案例：只提供结构启发，不进入核心论证链
```

**Step 3: Add wording guidance**

```markdown
案例必须说明“它在本报告中承担什么功能”，例如：证明主论点、补充机制理解、提供结构启发。
```

**Step 4: Add checklist items**

```markdown
- [ ] 案例模块是否是被用户要求或被主题语义触发，而不是默认硬塞进去？
- [ ] 每个案例是否被标注为主案例 / 相邻案例 / 远缘案例？
- [ ] 远缘案例是否避免进入核心论证链？
```

**Step 5: Commit**

```bash
git add skills/hv-analysis/SKILL.md
git commit -m "feat: add conditional layered case module to hv-analysis"
```

### Task 5: Separate evidence sources from learning-path reading materials

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`

**Step 1: Tighten the division**

In `### 末尾内容` and `## 第五步：附注与延伸阅读`, explicitly separate the two sections:

```markdown
`信息来源` 的作用是证明正文结论从哪里来。
`延伸阅读材料` 的作用是告诉读者下一步应该怎么学。
二者不得高度重合；延伸阅读至少应有明显新增材料或新增阅读角度。
```

**Step 2: Add a theme-specific material priority matrix**

For policy / engineering / mechanism-heavy topics:

```markdown
材料优先级建议：
1. 国家级或省级规则原文
2. 官方答记者问 / 官方政策解读
3. 地方实施方案
4. 交易中心规则 / 调度规则 / 接网规则 / 标准
5. 行业协会或权威工程研究材料
6. 高质量研究报告
7. 学术补充材料，例如 arXiv、论文、技术方法文献
```

Add a note:

```markdown
arXiv 不必总是主层材料。对于政策/工程/机制主题，它通常是补充层，用于解释算法、优化模型、调度方法或储能控制技术。
```

**Step 3: Add checklist items**

```markdown
- [ ] `七、信息来源` 是否只承担证据追溯功能？
- [ ] `8.3 延伸阅读材料` 是否真的补充了新的知识路径，而不是来源重排？
- [ ] 对政策/工程/机制重主题，是否优先使用规则、实施、调度、接网、标准和工程材料？
```

**Step 4: Commit**

```bash
git add skills/hv-analysis/SKILL.md
git commit -m "feat: split hv-analysis sources from reading paths"
```

### Task 6: Refresh Darwin evaluation assets so the next score can catch these failures

**Files:**
- Modify: `skills/hv-analysis/test-prompts.json`
- Modify: `skills/hv-analysis/darwin-results.tsv`

**Step 1: Extend the prompt expectations**

Update each prompt's `expected` so the Darwin dry-run can catch:

- default role/scenario question
- role-aware terminology
- mechanism-question quality
- case module conditional trigger
- source vs reading-path separation

Add one new prompt focused on policy/engineering/mechanism-heavy research, for example around `绿电直连 / 零碳园区 / 源网荷储 / 园区综合供能`.

**Step 2: Add dry-run scoring rows**

Append new rows to `darwin-results.tsv` describing:

- baseline before this round
- after role-aware mechanism-layer rule update
- dry-run checks for the old 3 prompts plus the new mechanism-heavy prompt

**Step 3: Commit**

```bash
git add skills/hv-analysis/test-prompts.json skills/hv-analysis/darwin-results.tsv
git commit -m "test: extend hv-analysis Darwin prompts for role-aware quality gates"
```

### Task 7: Add a focused report-level remediation checklist for the current zero-carbon report

**Files:**
- Create: `docs/plans/2026-05-04-hv-analysis-zero-carbon-report-remediation.md`

**Step 1: Write a short remediation checklist**

Create a compact report-specific checklist that applies the new skill rules to:

- chapter 6 rewrite
- 8.1 term reprioritization
- 8.3 true learning-path rebuild
- case layer reclassification for 交银 / 浦银
- mechanism explanations for 下网电量 / 占用容量 / 配电网 / 增量配电网 / 需求响应 / 接网 / 调度 / 220(330)kV 专项评估

This file is not the implementation plan for the skill itself. It is the repair list for the already-generated report.

**Step 2: Commit**

```bash
git add docs/plans/2026-05-04-hv-analysis-zero-carbon-report-remediation.md
git commit -m "docs: add zero-carbon report remediation checklist"
```

### Task 8: Final verification and runtime sync

**Files:**
- Runtime symlink: `~/.codex/skills/hv-analysis`

**Step 1: Verify plan files exist**

```bash
ls -l docs/plans/2026-05-04-hv-analysis-role-aware-mechanism-layer.md
ls -l docs/plans/2026-05-04-hv-analysis-zero-carbon-report-remediation.md
```

**Step 2: Refresh runtime link after skill changes are later implemented**

Document in the plan that implementation must run:

```bash
./scripts/link-runtime-skills.sh hv-analysis
```

**Step 3: Note post-implementation validation**

Document that after implementation, the engineer must:

```bash
git diff --check
python3 -m json.tool skills/hv-analysis/test-prompts.json >/dev/null
./scripts/link-runtime-skills.sh hv-analysis
```

And then run at least one regenerated sample report through the PDF export path.
