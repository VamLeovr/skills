---
name: rs-orchestrator
description: |
  Thin orchestrator for research workflows. Use when the user explicitly asks to run a
  combined technology-mapping -> hv-analysis workflow, wants all outputs in one folder,
  or asks for a research bundle that includes a TechMap SVG plus an hv-analysis PDF.
  This skill does not merge technology-mapping and hv-analysis. It preserves both
  outputs, adds a minimal mapping_digest.json, and passes a short handoff prompt to
  hv-analysis.
---

# RS Orchestrator

This is a thin orchestrator. Do not merge `technology-mapping` and `hv-analysis`.

`rs-orchestrator` uses exactly one preview layer:

- `hv-analysis/intermediate_artifact_pack.md`

After the user confirms that intermediate artifact pack, the next user-facing
full report must be the first acceptable final report. Treat it as `v1 final`,
not as a正文试写稿.

## Purpose

Run one explicit workflow:

```text
technology-mapping
-> mapping_digest.json
-> hv-analysis
-> final research bundle
```

## Inputs

Required:

- research subject

Optional:

- target reader and scene for `hv-analysis`
- special focus areas
- direct-full-report instruction for `hv-analysis`

## Output Folder

Create one folder:

```text
<研究主体>_research/
```

Inside it, preserve all outputs:

```text
<研究主体>_research/
  technology-mapping/
    [Topic]_TechMap.svg
    [Topic]_TechMap_Report.md
    generate_techmap.py

  mapping_digest.json
  mapping_digest_notes.md

  hv-analysis/
    intermediate_artifact_pack.md
    [Topic]_hv_v1.md
    [Topic]_hv_v1.html
    [Topic]_hv_v1.pdf

  README.md
```

## Workflow

### Step 1: Run technology-mapping

Open and follow `/Users/vamlevord/.skills-manager/skills/technology-mapping/SKILL.md`.

Use the research subject as the technology-mapping subject.

After it finishes, move or copy its three primary outputs into:

```text
<研究主体>_research/technology-mapping/
```

Required technology-mapping outputs:

- `[Topic]_TechMap.svg`
- `[Topic]_TechMap_Report.md`
- `generate_techmap.py`

### Step 2: Create mapping_digest.json

Read:

- `<研究主体>_research/technology-mapping/[Topic]_TechMap_Report.md`
- `<研究主体>_research/technology-mapping/generate_techmap.py`

Write:

- `<研究主体>_research/mapping_digest.json`
- `<研究主体>_research/mapping_digest_notes.md`

Use the schema at:

```text
references/mapping_digest.schema.json
```

Keep the digest small. Include only material that `hv-analysis` can use.

Required digest fields:

- `subject`
- `routes`
- `timeline`
- `key_nodes`
- `evidence`
- `open_questions`
- `techmap_artifacts`

### Step 3: Handoff to hv-analysis

Open and follow `/Users/vamlevord/developer/codex-skills/skills/hv-analysis/SKILL.md`.

Also read and obey:

```text
references/hv_analysis_gate.md
references/handoff_prompt.md
```

Use the `hv-analysis default main chain`.

Before `hv-analysis` writes any full report, it must ask and receive the target reader and application scene through its own normal first-step question.

Provide `hv-analysis` with:

- `<研究主体>_research/mapping_digest.json`
- `references/handoff_prompt.md`
- `references/hv_analysis_gate.md`

The handoff rule:

```text
mapping_digest.json is priority source material, not the report skeleton.
```

The gate rule:

```text
Do not write the full report until hv-analysis/intermediate_artifact_pack.md exists and the user gives explicit user confirmation.
```

After explicit user confirmation, continue the workflow internally until the
full Markdown report, HTML, PDF, and quality gates pass.

Do not surface preview drafts, partial正文, `v1/v2` trial reports, or
intermediate quality-check outputs as user-facing deliverables once the
workflow has entered full-report generation.

Do not introduce a second preview concept such as "正文 preview" after the
intermediate artifact pack has already served as the preview layer.

If the user asks to "看看效果", "生成正文", "先出一版", or similar after
confirming the intermediate artifact pack, treat that as permission to continue
the default main chain to completion rather than permission to stop at a
preview-level draft.

The `hv-analysis` intermediate artifact pack goes into:

```text
<研究主体>_research/hv-analysis/intermediate_artifact_pack.md
```

The final `hv-analysis` outputs go into:

```text
<研究主体>_research/hv-analysis/
```

### Step 4: Write README.md

Create:

```text
<研究主体>_research/README.md
```

Include:

- research subject
- run date
- reading order
- list of all artifacts
- what `mapping_digest.json` contains
- where to start if the reader wants graph view
- where to start if the reader wants narrative report

### Step 5: Acceptance Checks

Before final response, verify:

- `technology-mapping/[Topic]_TechMap.svg` exists
- `technology-mapping/[Topic]_TechMap_Report.md` exists
- `technology-mapping/generate_techmap.py` exists
- `mapping_digest.json` exists and has all required fields
- `hv-analysis/intermediate_artifact_pack.md` exists
- `hv-analysis/intermediate_artifact_pack.md` includes target reader and application scene
- user explicitly confirmed the intermediate artifact pack before full report generation
- `hv-analysis/[Topic]_hv_v1.pdf` exists
- `hv-analysis/[Topic]_hv_v1.pdf` has at least 26 pages
- `hv-analysis/[Topic]_hv_v1.pdf` contains extractable Chinese text
- rendered PDF pages are readable, including cover and first body page
- `README.md` exists
- hv-analysis used at least `routes`, `timeline`, `key_nodes`, and `evidence`
- weak evidence or open questions are represented in the hv-analysis report
- no separate orchestrator-owned reader/scene file was created
- the first user-facing full-report deliverable already passes the final
  `hv-analysis` quality bar; internal draft iteration stays internal
- the intermediate artifact pack is the only preview artifact in the workflow

## Final Response

Return the research bundle folder and artifact list.
Mention whether all acceptance checks passed.
