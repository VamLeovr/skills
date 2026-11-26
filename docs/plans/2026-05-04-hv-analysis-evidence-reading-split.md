# hv-analysis Evidence And Reading Split Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Tighten `hv-analysis` so `七、信息来源` and `8.3 延伸阅读材料` are fully separated by default, and so `arXiv` routing is split cleanly between policy/engineering topics and device-technology / route-analysis topics.

**Architecture:** Keep the existing role-aware and mechanism-layer changes intact. Make a narrow follow-up pass that only hardens two deltas: evidence-vs-learning separation, and `arXiv` theme routing. Apply the rule changes in `SKILL.md`, then update Darwin test prompts and score logs so the next review can explicitly catch regressions.

**Tech Stack:** Markdown skill spec, JSON prompt fixtures, TSV evaluation log, shell validation commands, runtime symlink refresh.

---

### Task 1: Harden the `信息来源` vs `延伸阅读材料` boundary in `SKILL.md`

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`

**Step 1: Confirm the current weaker wording exists**

Run:

```bash
rg -n "二者不得高度重合|新增材料或新增阅读角度|七、信息来源.*8.3" skills/hv-analysis/SKILL.md
```

Expected:
- Matches are found, proving the current wording still allows interpretation room.

**Step 2: Replace weak overlap language with a default zero-overlap rule**

Patch the relevant sections so the rule becomes:

```md
`七、信息来源` 只收录正文实际使用过的证据材料。
`8.3 延伸阅读材料` 只收录正文之外的新材料，用于补充新的知识路径、机制理解或阅读视角。
默认要求二者 0 重合。
```

Also add one explicit exception rule:

```md
如确需复用同一材料，必须显式说明新的阅读视角；否则不得进入 `8.3`。
```

**Step 3: Tighten the checklist**

Add or replace checklist items so they read like this:

```md
- [ ] `七、信息来源` 是否只收录正文实际使用过的证据材料？
- [ ] `8.3 延伸阅读材料` 是否默认与 `七、信息来源` 0 重合？
- [ ] 如存在复用材料，是否明确写出了新的阅读视角？
```

**Step 4: Verify the new wording**

Run:

```bash
rg -n "默认要求二者 0 重合|正文之外的新材料|新的阅读视角" skills/hv-analysis/SKILL.md
```

Expected:
- All new phrases appear exactly once or in the intended locations.

**Step 5: Commit**

```bash
git add skills/hv-analysis/SKILL.md
git commit -m "feat: harden hv-analysis evidence vs reading split"
```

### Task 2: Split `arXiv` routing into three theme classes in `SKILL.md`

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`

**Step 1: Confirm the current mixed `arXiv` language exists**

Run:

```bash
rg -n "arXiv|学术/技术原理|技术主题优先补|补充层" skills/hv-analysis/SKILL.md
```

Expected:
- The command shows both the new and older `arXiv` wording, confirming the mixed rule state.

**Step 2: Replace broad theme wording with three explicit classes**

Patch the relevant sections so the rule becomes:

```md
材料分流规则：

1. 学术 / 算法 / 模型主题：
   arXiv、论文、学术会议材料进入高优先层。

2. 设备技术 / 主流路线 / 控制方法主题：
   优先标准、厂商白皮书、技术文档、行业研究、benchmark 材料；
   arXiv 和论文作为补充或对照层。

3. 政策机制 / 工程实施 / 调度接网 / 市场规则主题：
   优先国家级规则原文、官方答记者问、地方实施方案、交易中心规则、调度规则、接网规则、标准和工程研究材料；
   arXiv 一般不进入主阅读路径。
```

**Step 3: Remove broad phrases that reintroduce ambiguity**

Specifically eliminate wording equivalent to:

```md
技术主题优先补 arXiv
学术/技术原理
```

Replace them with the three classes above or with references back to that rule block.

**Step 4: Tighten the checklist**

Add or replace checklist items like:

```md
- [ ] 当前主题是否已被判定为：学术/算法/模型、设备技术/主流路线、或政策机制/工程实施？
- [ ] 材料优先级是否按对应主题分流执行？
- [ ] 政策机制 / 工程实施主题是否避免把 `arXiv` 放入主阅读路径？
```

**Step 5: Commit**

```bash
git add skills/hv-analysis/SKILL.md
git commit -m "feat: split hv-analysis arxiv routing by theme"
```

### Task 3: Update Darwin prompt expectations to enforce the two deltas

**Files:**
- Modify: `skills/hv-analysis/test-prompts.json`

**Step 1: Update all existing prompt expectations**

For each prompt's `expected`, explicitly require:

- `七、信息来源` only contains body-used evidence sources
- `8.3 延伸阅读材料` contains only new materials by default
- reused materials in `8.3` are allowed only with a clearly stated new reading angle
- `arXiv` routing follows the new three-way split

**Step 2: Refine the zero-carbon / green-power prompt**

For `policy-engineering-zero-carbon-park`, make the `expected` assert:

- policy / engineering / mechanism-heavy topics keep `arXiv` out of the main reading path
- dispatch / connectivity / standards / implementation materials are the main reading path
- device route or control-method discussion can still introduce papers as supplemental material

**Step 3: Validate JSON**

Run:

```bash
python3 -m json.tool skills/hv-analysis/test-prompts.json >/dev/null
```

Expected:
- Exit code 0

**Step 4: Smoke-check the new expectation text**

Run:

```bash
rg -n "0 重合|新的阅读视角|设备技术 / 主流路线 / 控制方法|政策机制 / 工程实施" skills/hv-analysis/test-prompts.json
```

Expected:
- All new expectation phrases are present.

**Step 5: Commit**

```bash
git add skills/hv-analysis/test-prompts.json
git commit -m "test: enforce hv-analysis evidence and arxiv split in prompts"
```

### Task 4: Record the new Darwin dry-run slice in `darwin-results.tsv`

**Files:**
- Modify: `skills/hv-analysis/darwin-results.tsv`

**Step 1: Append a new baseline row**

Add a new `dry_run` row that treats the current latest score as the inherited baseline for this narrow follow-up slice, with notes focused on:

- evidence vs reading split still too soft
- `arXiv` routing still slightly ambiguous

**Step 2: Append a post-change row**

Add a new `dry_run` row describing the expected improvement after the two deltas:

- default zero-overlap rule
- explicit reuse-with-new-angle exception
- three-way `arXiv` routing

**Step 3: Append prompt-level rows**

Add prompt-level dry-run notes that say what should now be caught in:

- `infra-policy-aidc`
- `tech-industry-optical-module`
- `consumer-brand-baijiu`
- `policy-engineering-zero-carbon-park`

The notes should explicitly mention the new zero-overlap requirement and the three-way `arXiv` split.

**Step 4: Validate TSV shape**

Run:

```bash
awk -F '\t' '{print NF}' skills/hv-analysis/darwin-results.tsv | sort -u
```

Expected:
- A single unique field count, matching the existing row shape.

**Step 5: Commit**

```bash
git add skills/hv-analysis/darwin-results.tsv
git commit -m "test: record hv-analysis evidence and arxiv delta review"
```

### Task 5: Final verification and runtime sync

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`
- Modify: `skills/hv-analysis/test-prompts.json`
- Modify: `skills/hv-analysis/darwin-results.tsv`
- Runtime symlink: `~/.codex/skills/hv-analysis`

**Step 1: Run file hygiene checks**

Run:

```bash
git diff --check
python3 -m json.tool skills/hv-analysis/test-prompts.json >/dev/null
awk -F '\t' '{print NF}' skills/hv-analysis/darwin-results.tsv | sort -u
```

Expected:
- No diff formatting issues
- JSON validates
- TSV field count is uniform

**Step 2: Refresh runtime link**

Run:

```bash
./scripts/link-runtime-skills.sh hv-analysis
```

Expected:
- `~/.codex/skills/hv-analysis` points to this repository copy

**Step 3: Check git state**

Run:

```bash
git status --short
```

Expected:
- Only the intended files changed

**Step 4: Commit any remaining tracked changes**

```bash
git add skills/hv-analysis/SKILL.md skills/hv-analysis/test-prompts.json skills/hv-analysis/darwin-results.tsv
git commit -m "chore: finalize hv-analysis evidence and arxiv split"
```

Skip this commit if all prior task commits already leave the tree clean.
