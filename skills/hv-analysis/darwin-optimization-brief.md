# hv-analysis Darwin Optimization Brief

## Target Outcome

Upgrade `hv-analysis` from a roughly 15-page introductory report generator into a default 26+ page learning-oriented deep research report generator.

The target reader is a beginner in the topic, but expects a mature, high-confidence, information-dense report. The report should preserve the original strengths of `hv-analysis`: policy and history tracking, horizontal-vertical structure, narrative flow, and polished PDF formatting.

## Source Of Truth

Darwin should edit the repo-managed skill file:

- `/Users/vamlevord/developer/codex-skills/skills/hv-analysis/SKILL.md`

Runtime or manager copies should not be edited as the primary source. After Darwin keeps a change, refresh the runtime symlink according to `/Users/vamlevord/developer/codex-skills/AGENTS.md`.

The skill author and default report author should be `鸡毛大人`. Existing references to `数字生命卡兹克` in frontmatter, method description, examples, or export commands should be updated when Darwin edits `SKILL.md`.

## Target Sample

- Positive target sample: `/Users/vamlevord/developer/execution/IDC_AIDC_认知研究/IDC与AIDC_横纵分析报告_v3.md`
- Negative sample: `/Users/vamlevord/developer/execution/IDC_AIDC_认知研究/IDC与AIDC_横纵分析报告.md`

`v3` is the current quality floor to approximate. It is still improvable, but it shows the desired move from basic explainer to deliverable-grade learning report.

## Required Defaults

1. Default report level is beginner-friendly deep research.
2. Default length floor is 26 PDF pages. More is acceptable when information density stays high.
3. Historical evolution, policy/regulatory context, industry chain, competitive landscape, business model, and investment judgment should be considered by default.
4. Technical route analysis is included when the topic materially depends on technology, such as computing, optical modules, semiconductors, AI, energy storage, beauty ingredients, or other technical consumer categories.
5. Practical implementation details are not a default standalone chapter. They should appear as one category inside the heuristic question module when the research material shows the topic is closely tied to engineering, production, approval, capacity, compliance, or project delivery.
6. No change-highlighting markers in first-pass reports. Revision comparison markers are only used when explicitly requested.
7. Do not ask frontloaded questions about delivery level, output length, or generic focus areas when the research object and user intent are already clear. Default to deep beginner-friendly research.
8. Ask clarifying questions only when the research object is ambiguous, the requested scope conflicts with the skill defaults, or missing context would materially change the report.

## Industry Chain Requirement

The industry chain section must avoid shallow upstream/midstream/downstream labels.

For each major layer:

- Identify first-level categories.
- Split each first-level category into precise second-level categories when useful.
- Explain what each category contributes.
- List representative players.
- Describe the competition pattern: oligopoly, concentrated leader group, fragmented competition, red-ocean competition, policy-driven competition, or customer-lock-in competition.
- Explain why the pattern exists.

Example for AIDC upstream:

- First-level category: infrastructure and computing supply.
- Second-level categories: AI chips, acceleration cards, AI servers, high-speed switches, optical modules, liquid cooling, power equipment, storage.
- For each second-level category, name head players and the competitive pattern.

## Term Explanation Requirement

The default reader is topic-new. Every professional term, technical term, policy term, acronym, and high-friction concept should be handled in two layers:

1. First appearance in body text: add a short Feynman-style explanation.
2. End appendix: add `术语速查 -> 展开解释 -> 延伸阅读材料`.

The appendix must include high-quality learning material. Prioritize:

- Official policy or standards pages.
- Official company or project documentation.
- China Academy of Information and Communications Technology reports or equivalent authoritative reports.
- arXiv papers or other primary technical sources when the topic is technical.
- High-quality securities research reports or reputable industry reports.
- Widely circulated, high-signal public essays or social media articles when they add useful framing.

Before drafting, internally create a reader-friction checklist for concepts likely to block comprehension. This checklist is for AI self-review, not for user confirmation. Convert it into body explanations and appendix entries.

## Reference Formatting Rules

Policy files, laws, regulations, technical standards, authority reports, and appendix reading materials must always be formatted as highlighted inline links whenever they appear.

Rules:

- Use the report's `doc-ref` style for these references.
- Apply the style every time the item appears, not just on first mention.
- Prefer stable direct links. For Chinese government documents, verify that the URL opens the specific document instead of redirecting to the portal home.
- If a direct official page is unstable, prefer an official PDF, standards database page, local source PDF, or another stable authority mirror.

## Output Naming Rules

All report output files must use versioned naming:

- First generated version: `<报告主题>_v1.md`, `<报告主题>_v1.html`, `<报告主题>_v1.pdf`
- Next revision: `<报告主题>_v2.*`
- Continue sequentially.

This avoids local PDF viewer cache problems and annotation contamination.

## PDF QA Rules

Before delivery, check:

- Chinese policy names and standards render correctly.
- Mixed Chinese-English text does not show abnormal spacing.
- Inline highlighted links render correctly.
- PDF has no annotation objects unless explicitly requested.
- HTML and PDF were regenerated from the same Markdown version.

## Heuristic Question Module

Add a light heuristic question module inside the report, not a heavy interview before research.

This is a report-writing device. It should appear as short reader-facing prompts in relevant sections, not as a required preflight interview.

The module covers four question families:

1. Consensus questions: questions most serious readers of this topic are likely to ask after reading mainstream sources. These usually cover definition boundaries, why the topic matters now, who benefits, who pays, who controls scarce resources, and where the money or bottleneck sits.
2. Market-attention questions: questions the current market, industry media, research reports, investors, practitioners, or customer groups are visibly discussing. These usually come from repeated source patterns, hot controversies, capital-market narratives, procurement concerns, customer adoption concerns, or policy/industry conference agendas.
3. Counter-consensus questions: questions fewer readers notice, but which reveal a hidden assumption, reverse a common explanation, or point to a less obvious risk. These usually start from tensions in sources, mismatches between official narrative and commercial reality, or facts that make the obvious story incomplete.
4. Practical questions: questions about implementation, production, approval, capacity, customer validation, certification, procurement, project delivery, compliance, or operational constraints.

Use a question when a section is easy to misunderstand, slightly counterintuitive, frequently debated in sources, or a place where the reader may want to choose a deeper branch later.

Question density rule:

- Put 1-2 heuristic questions after major sections where the question genuinely changes how the reader thinks.
- Do not turn every subsection into a Q&A block.
- Prefer questions that create a useful fork for later dialogue.
- Mark the family lightly when useful, for example `启发问题（共识）`, `启发问题（市场关注）`, `启发问题（反直觉）`, or `启发问题（实务）`.

Practical questions should make the reader notice a possible branch for later follow-up. They should not force a full practical chapter into every report. Consensus, market-attention, and counter-consensus questions are equally valid parts of the module.

## Skill Version Control Layout

Use this directory layout:

```text
/Users/vamlevord/developer/codex-skills/
  AGENTS.md
  scripts/
    link-runtime-skills.sh
    adopt-skill-into-repo.sh
  skills/
    hv-analysis/
      SKILL.md
      test-prompts.json
      darwin-optimization-brief.md
      references/
      scripts/
```

Rules:

- Source of truth: `/Users/vamlevord/developer/codex-skills/skills/hv-analysis/`
- Runtime entry: `/Users/vamlevord/.codex/skills/hv-analysis`
- Runtime entry must be a symlink pointing to the repo-managed source directory.
- Manager/archive copies under `/Users/vamlevord/.skills-manager/skills/` are not primary version-control targets.
- Darwin edits should happen in the repo-managed directory.
- After a kept Darwin change, run `/Users/vamlevord/developer/codex-skills/scripts/link-runtime-skills.sh hv-analysis`.
- Commit from `/Users/vamlevord/developer/codex-skills`, not from `/Users/vamlevord/developer/execution`.

Recommended git workflow for Darwin:

1. Confirm baseline: `git -C /Users/vamlevord/developer/codex-skills status --short -- skills/hv-analysis`
2. Create a branch: `git -C /Users/vamlevord/developer/codex-skills switch -c codex/hv-analysis-darwin-vNext`
3. Run Darwin against `/Users/vamlevord/developer/codex-skills/skills/hv-analysis/SKILL.md`.
4. Keep test prompts and brief in the same skill directory, because they are evaluation assets for this skill.
5. Refresh runtime symlink after the change is accepted.
6. Commit the accepted change with the brief and test prompts.

## Darwin Evaluation Mode

Because `hv-analysis` outputs long PDF reports, use a two-tier evaluation:

1. For all prompts in `test-prompts.json`, evaluate whether the updated `SKILL.md` would force the right outline, required modules, formatting rules, and QA gates.
2. For at least one prompt, preferably `infra-policy-aidc`, run a fuller output simulation or partial report generation to verify that the revised instructions actually change the output toward the target sample.

Record whether each evaluation is `full_test` or `dry_run` in Darwin results.

## Darwin Acceptance Criteria

Use `test-prompts.json` as the test set.

A successful optimization should improve `hv-analysis` so that the expected output for each prompt:

- Meets the 26+ page floor.
- Preserves the original longitudinal policy/history quality.
- Produces a granular industry chain, not just upstream/midstream/downstream.
- Explains professional terms in the body and appendix.
- Adds high-quality linked reading materials.
- Formats policies, laws, standards, authority reports, and learning materials with highlighted links.
- Uses versioned output file names.
- Treats practical implementation as heuristic-question-driven unless the user explicitly asks for a full practical chapter.
- Produces visually stable PDF output.
