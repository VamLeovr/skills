# hv-analysis Default Dual-Stage Workflow Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Re-center `hv-analysis` around a default dual-stage workflow so every topic goes through `中间产物包 -> 全文生成 -> 局部回放`, while preserving one explicit exception: direct full-report generation only when the user clearly requests straight-to-full-report output.

**Architecture:** Keep two production modes in `SKILL.md`, but change their relationship. `双阶段主链路` becomes the default path for all topics. `直出全文` becomes an exception mode that triggers only on explicit user instruction. `局部回放` stays in the skill, but is repositioned as the standard post-generation revision phase of the default workflow, not as a co-equal top-level production choice. Update prompt fixtures and Darwin logs so default expectations shift from optional dual-stage routing to mandatory dual-stage routing unless the user explicitly overrides it.

**Tech Stack:** Markdown skill spec, markdown reference templates, JSON prompt fixtures, TSV evaluation log, shell validation commands, runtime symlink refresh.

---

### Task 1: Replace the top-level “三种生产模式” router with a default dual-stage + explicit direct-output exception

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`

**Step 1: Confirm the current mode-router wording exists**

Run:

```bash
rg -n "生产链路模式|直接全文模式|双阶段生产模式|局部回放模式" /Users/vamlevord/developer/codex-skills/skills/hv-analysis/SKILL.md
```

Expected:
- Matches show the current three-mode top-level wording.

**Step 2: Rewrite the production-chain subsection**

Replace the current `### 生产链路模式` block with a structure like this:

```md
### 生产链路模式

`hv-analysis` 保留两种生产模式：

1. `双阶段主链路`（默认）
   默认生产顺序固定为：`中间产物包 -> 全文生成 -> 局部回放`。
   除非用户明确要求直出全文，否则一律先交付中间产物包，再生成全文；全文生成后，如用户指出局部问题，默认进入局部回放。

2. `直出全文`
   只有在用户明确要求“直接出全文”“不要中间产物包”“跳过中间产物审核”时，才允许跳过中间产物包，直接生成完整报告。
   `直出全文` 不是默认模式，只是用户显式覆盖默认主链路的例外指令。
```

**Step 3: Rewrite the routing rules**

Immediately below, add:

```md
默认路由规则：

- 未出现明确直出指令时，一律进入 `双阶段主链路`。
- 用户明确要求“直接出全文”“跳过中间产物包”“不要先审中间稿”时，进入 `直出全文`。
- 全文交付后，用户如指出某几个章节、某一类启发式提问、某组术语解释、某组来源或 `8.3` 延伸阅读存在问题，默认进入局部回放。
```

**Step 4: Rewrite the gate rule**

Add one explicit stop rule:

```md
默认主链路下，必须先交付中间产物包并等待用户确认；确认后再生成全文。不要在同一轮里越过中间产物包直接生成完整报告，除非用户已经明确要求直出全文。
```

**Step 5: Verify the new wording**

Run:

```bash
rg -n "双阶段主链路|直出全文|默认生产顺序固定为|明确要求直出全文" /Users/vamlevord/developer/codex-skills/skills/hv-analysis/SKILL.md
```

Expected:
- All new phrases appear in the revised subsection.

**Step 6: Commit**

```bash
git -C /Users/vamlevord/developer/codex-skills add skills/hv-analysis/SKILL.md
git -C /Users/vamlevord/developer/codex-skills commit -m "feat: make hv-analysis default to dual-stage workflow"
```

### Task 2: Reposition local replay as the standard post-generation phase of the default workflow

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`
- Modify: `skills/hv-analysis/references/local-replay-change-summary-template.md`

**Step 1: Update the local replay introduction**

Change the `### 局部回放模式` opening from a peer-mode description to a post-generation workflow description:

```md
### 局部回放

`局部回放` 是默认主链路的第三步，用于全文已经生成、用户审阅后指出局部问题时的定向修订。
```

**Step 2: Tighten the replay contract wording**

Keep the six replay modules, but make the framing explicitly sequential:

```md
全文生成后，若用户只对部分章节或模块不满意，优先进入局部回放，而不是直接全文重跑。
```

**Step 3: Align the change-summary template title**

In `local-replay-change-summary-template.md`, rename the title to match the new framing:

```md
# hv-analysis 局部回放变更说明模板
```

Keep the body structure intact.

**Step 4: Verify the new framing**

Run:

```bash
rg -n "局部回放是默认主链路的第三步|全文生成后|局部回放变更说明模板" /Users/vamlevord/developer/codex-skills/skills/hv-analysis/SKILL.md /Users/vamlevord/developer/codex-skills/skills/hv-analysis/references/local-replay-change-summary-template.md
```

Expected:
- The sequential framing appears in `SKILL.md` and the template remains present.

**Step 5: Commit**

```bash
git -C /Users/vamlevord/developer/codex-skills add skills/hv-analysis/SKILL.md skills/hv-analysis/references/local-replay-change-summary-template.md
git -C /Users/vamlevord/developer/codex-skills commit -m "feat: make hv-analysis local replay the default post-generation phase"
```

### Task 3: Tighten the intermediate artifact-pack contract so it clearly belongs to the default path

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`
- Modify: `skills/hv-analysis/references/dual-stage-artifact-pack-template.md`

**Step 1: Change the artifact-pack intro from conditional to default**

Replace:

```md
进入 `双阶段生产模式` 时，全文写作前必须先交付一个中间产物包。
```

With:

```md
默认主链路下，全文写作前必须先交付一个中间产物包。
```

**Step 2: Add the direct-output exception note**

Immediately below, add:

```md
只有在用户明确要求直出全文时，才允许跳过这一步。
```

**Step 3: Reflect the same rule in the template header**

At the top of `dual-stage-artifact-pack-template.md`, add a short note:

```md
> 默认主链路第一步使用；仅在用户明确要求直出全文时跳过。
```

**Step 4: Verify the default-path wording**

Run:

```bash
rg -n "默认主链路下|明确要求直出全文时|默认主链路第一步使用" /Users/vamlevord/developer/codex-skills/skills/hv-analysis/SKILL.md /Users/vamlevord/developer/codex-skills/skills/hv-analysis/references/dual-stage-artifact-pack-template.md
```

Expected:
- The default-path wording is visible in both files.

**Step 5: Commit**

```bash
git -C /Users/vamlevord/developer/codex-skills add skills/hv-analysis/SKILL.md skills/hv-analysis/references/dual-stage-artifact-pack-template.md
git -C /Users/vamlevord/developer/codex-skills commit -m "feat: make hv-analysis artifact pack the default entry step"
```

### Task 4: Update prompt fixtures so dual-stage is the default expectation

**Files:**
- Modify: `skills/hv-analysis/test-prompts.json`

**Step 1: Update all existing prompt expectations**

For the existing four prompt fixtures, rewrite `expected` so they all assert:

- default behavior is to produce the intermediate artifact pack first
- full report follows after user confirmation
- local replay is the default remediation path after full-report review
- direct full report is only valid when explicitly requested by the user
- unless the prompt itself explicitly requests direct full-report output, `expected` must always begin with the intermediate artifact pack under the default dual-stage workflow

Keep each fixture's domain-specific expectations intact.

**Step 2: Keep the two workflow fixtures, but reframe them**

- `dual-stage-zero-carbon-artifact-pack` should now read as the normal/default path, not as a special mode trigger.
- `local-replay-zero-carbon-heuristics` should explicitly refer to `局部回放` as the third step of the default workflow.

**Step 3: Add one direct-output exception fixture**

Append a new fixture like:

```json
{
  "id": "explicit-direct-full-report-exception",
  "prompt": "请直接出全文，不要先给中间产物包。我知道要跳过默认主链路的第一步。",
  "expected": "命中直出全文例外；因为用户已经明确要求跳过中间产物包，所以允许直接生成全文；如果全文后用户提出局部问题，后续仍进入局部回放。"
}
```

**Step 4: Validate JSON**

Run:

```bash
python3 -m json.tool /Users/vamlevord/developer/codex-skills/skills/hv-analysis/test-prompts.json >/dev/null
```

Expected:
- Exit code 0

**Step 5: Smoke-check the new default wording**

Run:

```bash
rg -n "默认主链路|中间产物包|直出全文例外|局部回放" /Users/vamlevord/developer/codex-skills/skills/hv-analysis/test-prompts.json
```

Expected:
- All new workflow phrases appear in the fixtures.

**Step 6: Commit**

```bash
git -C /Users/vamlevord/developer/codex-skills add skills/hv-analysis/test-prompts.json
git -C /Users/vamlevord/developer/codex-skills commit -m "test: make hv-analysis dual-stage the default workflow"
```

### Task 5: Update Darwin log entries to match the new architecture

**Files:**
- Modify: `skills/hv-analysis/darwin-results.tsv`

**Step 1: Append a new dry-run slice**

Add rows for:

- `before_default_dual_stage_workflow`
- `after_default_dual_stage_workflow`
- `test_prompt_default_dual-stage`
- `test_prompt_explicit_direct-full-report-exception`
- `test_prompt_local-replay_as_third_step`

**Step 2: Make the notes explicit**

The notes must say:

- previous architecture drifted into a mode system
- new architecture makes dual-stage the default path
- direct full report now requires explicit user override
- local replay is the standard post-generation revision phase

**Step 3: Validate TSV shape**

Run:

```bash
awk -F '\t' '{print NF}' /Users/vamlevord/developer/codex-skills/skills/hv-analysis/darwin-results.tsv | sort -u
```

Expected:
- A single field count, unchanged from the existing file shape.

**Step 4: Commit**

```bash
git -C /Users/vamlevord/developer/codex-skills add skills/hv-analysis/darwin-results.tsv
git -C /Users/vamlevord/developer/codex-skills commit -m "test: realign hv-analysis darwin log to default dual-stage architecture"
```

### Task 6: Final verification and runtime sync

**Files:**
- Modify: `skills/hv-analysis/SKILL.md`
- Modify: `skills/hv-analysis/test-prompts.json`
- Modify: `skills/hv-analysis/darwin-results.tsv`
- Modify: `skills/hv-analysis/references/dual-stage-artifact-pack-template.md`
- Modify: `skills/hv-analysis/references/local-replay-change-summary-template.md`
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
rg -n "双阶段主链路|直出全文|局部回放|默认主链路" /Users/vamlevord/developer/codex-skills/skills/hv-analysis/SKILL.md /Users/vamlevord/developer/codex-skills/skills/hv-analysis/references/*.md /Users/vamlevord/developer/codex-skills/skills/hv-analysis/test-prompts.json
```

Expected:
- JSON validates.
- TSV field count is uniform.
- New default-dual-stage phrases are present across skill, templates, and prompts.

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
git -C /Users/vamlevord/developer/codex-skills commit -m "feat: default hv-analysis to dual-stage workflow"
```
