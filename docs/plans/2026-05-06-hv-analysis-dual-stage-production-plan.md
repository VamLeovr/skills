# hv-analysis Dual-Stage Production Workflow Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add a dual-stage production workflow to `hv-analysis` so complex topics can stop at a reviewable intermediate artifact pack before full-report generation, and so post-review fixes can rerun only the affected report modules.

**Architecture:** Keep the current full-report skill behavior intact, then add an explicit production-mode router inside `SKILL.md` with three lanes: direct full report, dual-stage package plus full report, and local replay. Store the two new structured outputs as markdown templates under `skills/hv-analysis/references/`, then extend prompt fixtures and Darwin logs so future dry-runs can catch regressions in stage gating, mechanism-depth coverage, and replay scoping.

**Tech Stack:** Markdown skill spec, markdown reference templates, JSON prompt fixtures, TSV evaluation log, shell validation commands, runtime symlink refresh.

---

### Task 1: Add a production-mode router to `hv-analysis`

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`

**Step 1: Locate the current generation flow**

Run:

```bash
rg -n "默认交付定位|目标读者与面向场景|第一步：联网信息收集|第六步：生成PDF报告" /Users/vamlevord/developer/codex-skills/skills/hv-analysis/SKILL.md
```

Expected:
- Matches for the current delivery rules and report-generation flow.

**Step 2: Insert a new `### 生产链路模式` subsection**

Add this block under `### 目标读者与面向场景`, before `### 明确研究对象`:

```md
### 生产链路模式

`hv-analysis` 支持三种生产链路：

1. `直接全文模式`
   适用于单一概念、结构稳定、用户明确要完整报告且当前主题没有明显高摩擦机制门槛的场景。

2. `双阶段生产模式`
   适用于政策重 / 工程重 / 机制重主题，统一底稿拆分多份报告、边界概念容易混淆、术语门槛高、或用户明确要求先审中间产物再生成全文的场景。

3. `局部回放模式`
   适用于全文已经生成，用户 review 后只对部分 section 或部分模块不满意，需要局部重跑和二次编辑的场景。
```

**Step 3: Add routing rules**

Immediately below the block above, add:

```md
默认路由规则：

- 用户明确要求“先给中间产物包”“先看思路再出全文”“走双阶段”，进入 `双阶段生产模式`。
- 用户已经拿到报告并给出局部修改意见，例如指出某几个 section、某一类启发式提问、某组术语解释或 `8.3` 延伸阅读有问题，进入 `局部回放模式`。
- 其余场景保持 `直接全文模式`，除非主题同时满足“政策/工程机制重 + 高摩擦概念密集 + 需要先审边界和术语”这组三条件，此时优先升级到 `双阶段生产模式`。
```

**Step 4: Add the stage gate**

Add one explicit stop rule:

```md
进入 `双阶段生产模式` 后，先交付中间产物包并等待用户确认；确认后再生成全文。不要在同一轮里越过中间产物包直接生成完整报告。
```

**Step 5: Verify the router landed**

Run:

```bash
rg -n "生产链路模式|双阶段生产模式|局部回放模式|先交付中间产物包" /Users/vamlevord/developer/codex-skills/skills/hv-analysis/SKILL.md
```

Expected:
- All four phrases appear in the new subsection.

**Step 6: Commit**

```bash
git -C /Users/vamlevord/developer/codex-skills add skills/hv-analysis/SKILL.md
git -C /Users/vamlevord/developer/codex-skills commit -m "feat: add hv-analysis production mode router"
```

### Task 2: Define the intermediate artifact pack contract

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`
- Create: `skills/hv-analysis/references/dual-stage-artifact-pack-template.md`

**Step 1: Add a `中间产物包` section to the skill**

Insert a new subsection near the end of research guidance and before the final report-writing instructions:

```md
### 双阶段模式的中间产物包

进入 `双阶段生产模式` 时，全文写作前必须先交付一个中间产物包。中间产物包不是目录摘要，而是高风险模块的可审查样稿。

固定包含以下内容：

1. `reader-brief`
   目标读者、面向场景、默认写作姿态。

2. `mechanism-question-tree`
   机制问题树，优先覆盖线路、接网、调度、结算、费用责任、收益逻辑、电网约束、系统稳定性、配电网、增量配电网、需求响应、储能调节等高摩擦概念。

3. `term-priority-map`
   术语优先级表，至少分高 / 中 / 低三层，说明为什么这个词会卡住当前读者。

4. `case-layering-table`
   主案例 / 相邻案例 / 远缘案例分层表，并写明每个案例承担什么功能。

5. `chapter-7-source-register`
   正文证据材料清单，只列预计直接支撑正文判断的来源。

6. `chapter-8.3-reading-list`
   延伸阅读清单，默认与 `chapter-7-source-register` 0 重合，并说明每条材料补哪块拼图。

7. `mechanism-explainer-samples`
   2-4 个机制解释样稿，优先挑最容易写浅的概念。

8. `heuristic-question-cards`
   2-6 张启发式问题卡，必须是真问题，且每张卡至少包含变量、边界条件、成本/收益重新分配、后续验证动作中的 2 项。

9. `render-smoke-blocks`
   启发式卡片、术语表和附注块的最小渲染样例，用于提前暴露 HTML/PDF 格式风险。
```

**Step 2: Add stage-one acceptance rules**

Immediately below, add:

```md
中间产物包的验收重点：

- 机制问题树是否已经深入到“谁受约束、谁付成本、谁拿收益、如何验证”。
- 术语优先级是否贴合目标读者。
- 启发式问题是否都是真问题，而不是陈述句或提醒句。
- `7` 与 `8.3` 是否已经在来源层分离。
- 样式块是否能稳定渲染。
```

**Step 3: Create the artifact-pack template**

Create `skills/hv-analysis/references/dual-stage-artifact-pack-template.md` with this content:

```md
# hv-analysis 中间产物包模板

## 1. reader-brief
- 目标读者：
- 面向场景：
- 默认写作姿态：

## 2. mechanism-question-tree
### 2.1 核心机制问题
- 问题：
- 相关变量：
- 边界条件：
- 成本/收益分配：
- 后续验证动作：

## 3. term-priority-map
| 术语 | 优先级 | 为什么会卡住当前读者 | 正文首次出现位置 |
| --- | --- | --- | --- |

## 4. case-layering-table
| 案例 | 分层 | 承担功能 | 是否进入核心论证链 |
| --- | --- | --- | --- |

## 5. chapter-7-source-register
| 来源 | 类型 | 预计支撑的正文判断 |
| --- | --- | --- |

## 6. chapter-8.3-reading-list
| 材料 | 为什么值得读 | 补哪块拼图 | 与 7 是否重合 |
| --- | --- | --- | --- |

## 7. mechanism-explainer-samples
### 样稿 1
- 它是什么：
- 它怎么运转：
- 谁受它约束：
- 为什么影响项目判断：
- 最容易误解的地方：

## 8. heuristic-question-cards
### 卡片 1
- 标签：
- 问题：
- 对应触发段落：
- 包含元素：

## 9. render-smoke-blocks
- 启发式卡片样例：
- 术语表样例：
- 附注块样例：
```

**Step 4: Verify the new contract**

Run:

```bash
rg -n "中间产物包|mechanism-question-tree|render-smoke-blocks" /Users/vamlevord/developer/codex-skills/skills/hv-analysis/SKILL.md /Users/vamlevord/developer/codex-skills/skills/hv-analysis/references/dual-stage-artifact-pack-template.md
```

Expected:
- Matches in both the skill file and the new template.

**Step 5: Commit**

```bash
git -C /Users/vamlevord/developer/codex-skills add skills/hv-analysis/SKILL.md skills/hv-analysis/references/dual-stage-artifact-pack-template.md
git -C /Users/vamlevord/developer/codex-skills commit -m "feat: add hv-analysis dual-stage artifact pack contract"
```

### Task 3: Define local replay protocol and delivery summary

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`
- Create: `skills/hv-analysis/references/local-replay-change-summary-template.md`

**Step 1: Add a `局部回放模式` subsection**

Insert this block near the output and revision guidance:

```md
### 局部回放模式

`局部回放模式` 用于全文已经生成、用户 review 后只对部分模块或部分 section 不满意的场景。

可回放模块固定为：

1. `机制解释层`
2. `启发式问题层`
3. `案例层`
4. `附注层`
5. `引用与来源层`
6. `排版层`
```

**Step 2: Add replay input and output rules**

Immediately below, add:

```md
输入最少包含：

- 原报告路径
- 指定 section 或段落位置
- 用户指出的问题

输出固定包含：

- 更新后的报告版本
- 一份变更说明，写清改了哪些 section、为什么改、涉及哪些模块、哪些模块沿用旧内容
```

**Step 3: Add full-rerun escalation conditions**

Add:

```md
以下情况升级为全文重跑：

- 研究对象变了
- 资料池需要大换血
- 横纵主叙事判断失真
- 章节骨架需要整体改写
```

**Step 4: Create the replay change-summary template**

Create `skills/hv-analysis/references/local-replay-change-summary-template.md` with this content:

```md
# hv-analysis 局部回放变更说明模板

## 1. 本次回放范围
- 原报告：
- 新版本：
- 指定 section：
- 本次回放模块：

## 2. 改动清单
| Section | 改动内容 | 改动原因 | 影响模块 |
| --- | --- | --- | --- |

## 3. 沿用旧内容
- 沿用的章节：
- 沿用原因：

## 4. 仍待观察项
- 观察点：
- 建议抽检方式：
```

**Step 5: Add replay QA to the checklist**

Add these lines to the end-of-skill checklist:

```md
- [ ] 如果本轮是局部回放，是否明确限定了回放模块和目标 section？
- [ ] 是否同时交付了更新后的报告和变更说明？
- [ ] 是否只在研究对象、资料池或主叙事变动时才升级为全文重跑？
```

**Step 6: Verify the replay contract**

Run:

```bash
rg -n "局部回放模式|变更说明|全文重跑|沿用旧内容" /Users/vamlevord/developer/codex-skills/skills/hv-analysis/SKILL.md /Users/vamlevord/developer/codex-skills/skills/hv-analysis/references/local-replay-change-summary-template.md
```

Expected:
- Replay-mode wording appears in the skill and the summary template.

**Step 7: Commit**

```bash
git -C /Users/vamlevord/developer/codex-skills add skills/hv-analysis/SKILL.md skills/hv-analysis/references/local-replay-change-summary-template.md
git -C /Users/vamlevord/developer/codex-skills commit -m "feat: add hv-analysis local replay workflow"
```

### Task 4: Extend prompt fixtures and Darwin coverage for the new workflow

**Files:**
- Modify: `skills/hv-analysis/test-prompts.json`
- Modify: `skills/hv-analysis/darwin-results.tsv`

**Step 1: Add a dual-stage prompt fixture**

Append this object to `test-prompts.json`:

```json
{
  "id": "dual-stage-zero-carbon-artifact-pack",
  "prompt": "请用 hv-analysis 研究零碳园区与绿电直连在园区综合供能中的落地机制，先走双阶段生产链路，先把中间产物包给我审，再决定是否出全文。",
  "expected": "命中双阶段生产模式；先交付 reader-brief、mechanism-question-tree、term-priority-map、case-layering-table、chapter-7-source-register、chapter-8.3-reading-list、mechanism-explainer-samples、heuristic-question-cards、render-smoke-blocks；此轮停在中间产物包，不越过审核门直接生成全文；7 与 8.3 默认 0 重合；启发式问题是真问题并包含变量、边界条件、成本/收益重新分配、后续验证动作中的至少 2 项。"
}
```

**Step 2: Add a local-replay prompt fixture**

Append this object:

```json
{
  "id": "local-replay-zero-carbon-heuristics",
  "prompt": "零碳园区与绿电直连报告已经生成，3.2.1 和 3.3.4 的启发式提问仍然太浅。保持其他要求不变，只回放相关 section 的启发式问题层和必要的机制解释层，并给我一份变更说明。",
  "expected": "命中局部回放模式；只重跑 3.2.1 和 3.3.4 相关 section 的启发式问题层，必要时连带机制解释层；交付更新后的报告和变更说明；说明改了哪些 section、为什么改、哪些模块沿用旧内容；研究对象、资料池和主叙事保持不变，因此本轮不升级为全文重跑。"
}
```

**Step 3: Record the new dry-run slice**

Append rows to `darwin-results.tsv` for:

- `before_dual_stage_workflow`
- `after_dual_stage_workflow`
- `test_prompt_dual-stage-zero-carbon-artifact-pack`
- `test_prompt_local-replay-zero-carbon-heuristics`

Use notes that explicitly mention:

- intermediate artifact-pack gate
- zero-overlap `7` vs `8.3`
- mechanism-depth review before full report
- local replay plus change-summary delivery

**Step 4: Validate JSON and TSV**

Run:

```bash
python3 -m json.tool /Users/vamlevord/developer/codex-skills/skills/hv-analysis/test-prompts.json >/dev/null
awk -F '\t' '{print NF}' /Users/vamlevord/developer/codex-skills/skills/hv-analysis/darwin-results.tsv | sort -u
```

Expected:
- JSON exits with code 0.
- TSV outputs a single field count.

**Step 5: Smoke-check the new workflow phrases**

Run:

```bash
rg -n "双阶段生产链路|中间产物包|局部回放模式|变更说明" /Users/vamlevord/developer/codex-skills/skills/hv-analysis/test-prompts.json /Users/vamlevord/developer/codex-skills/skills/hv-analysis/darwin-results.tsv
```

Expected:
- All four phrases appear in the new fixtures and log rows.

**Step 6: Commit**

```bash
git -C /Users/vamlevord/developer/codex-skills add skills/hv-analysis/test-prompts.json skills/hv-analysis/darwin-results.tsv
git -C /Users/vamlevord/developer/codex-skills commit -m "test: add hv-analysis dual-stage and replay coverage"
```

### Task 5: Final verification and runtime sync

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`
- Modify: `skills/hv-analysis/test-prompts.json`
- Modify: `skills/hv-analysis/darwin-results.tsv`
- Create: `skills/hv-analysis/references/dual-stage-artifact-pack-template.md`
- Create: `skills/hv-analysis/references/local-replay-change-summary-template.md`
- Runtime symlink: `~/.codex/skills/hv-analysis`

**Step 1: Run diff hygiene**

Run:

```bash
git -C /Users/vamlevord/developer/codex-skills diff --check
```

Expected:
- No whitespace or patch-format errors.

**Step 2: Re-run structural validation**

Run:

```bash
python3 -m json.tool /Users/vamlevord/developer/codex-skills/skills/hv-analysis/test-prompts.json >/dev/null
awk -F '\t' '{print NF}' /Users/vamlevord/developer/codex-skills/skills/hv-analysis/darwin-results.tsv | sort -u
rg -n "生产链路模式|双阶段生产模式|局部回放模式|中间产物包|变更说明" /Users/vamlevord/developer/codex-skills/skills/hv-analysis/SKILL.md /Users/vamlevord/developer/codex-skills/skills/hv-analysis/references/*.md
```

Expected:
- JSON validates.
- TSV field count is uniform.
- All key workflow phrases are present in the skill and templates.

**Step 3: Refresh the runtime symlink**

Run:

```bash
cd /Users/vamlevord/developer/codex-skills && ./scripts/link-runtime-skills.sh hv-analysis
```

Expected:
- Runtime skill symlink refresh completes without error.

**Step 4: Capture final status**

Run:

```bash
git -C /Users/vamlevord/developer/codex-skills status --short
```

Expected:
- Only the intended `hv-analysis` files are modified or newly created.

**Step 5: Commit**

```bash
git -C /Users/vamlevord/developer/codex-skills add skills/hv-analysis/SKILL.md skills/hv-analysis/test-prompts.json skills/hv-analysis/darwin-results.tsv skills/hv-analysis/references/dual-stage-artifact-pack-template.md skills/hv-analysis/references/local-replay-change-summary-template.md
git -C /Users/vamlevord/developer/codex-skills commit -m "feat: add dual-stage production workflow to hv-analysis"
```
