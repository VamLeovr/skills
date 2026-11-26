# hv-analysis Gate For rs-orchestrator

`rs-orchestrator` must preserve the `hv-analysis` default main chain.

The intermediate artifact pack is the only preview layer in this workflow.
After user confirmation, the next user-visible full report must already satisfy
the final quality bar.

## Required Sequence

1. Open and follow `/Users/vamlevord/developer/codex-skills/skills/hv-analysis/SKILL.md`.
2. Let `hv-analysis` ask its own first question: target reader and application scene.
3. Use the user's answer as an input to the `hv-analysis` intermediate artifact pack.
4. Write `hv-analysis/intermediate_artifact_pack.md`.
5. Stop and wait for explicit user confirmation.
6. Only after confirmation, write the full Markdown report, HTML, and PDF.
7. Keep draft iteration internal until the full-report quality gate passes.

## Forbidden Shortcuts

- Do not write the full report before the intermediate artifact pack is confirmed.
- Do not replace `hv-analysis`'s target-reader question with an orchestrator-owned question.
- Do not create a separate orchestrator-owned reader/scene file.
- Do not treat `mapping_digest.json` as the report skeleton.
- Do not deliver a PDF that has unreadable Chinese text.
- Do not expose preview-only `v1/v2` drafts to the user after confirmation when
  the final quality bar has not passed yet.
- Do not create a second preview stage at the正文 level after the intermediate
  artifact pack has already been confirmed.

## Intermediate Artifact Pack Minimum Content

`hv-analysis/intermediate_artifact_pack.md` must include:

- research subject
- target reader and application scene
- source map
- vertical timeline plan
- horizontal route plan
- terminology and reader-friction list
- heuristic question candidates
- evidence boundaries and weak spots
- proposed report outline
- explicit confirmation request

## PDF Quality Bar

Before final response, verify:

- PDF exists and is non-empty.
- PDF has at least 26 pages.
- PDF contains extractable Chinese text.
- rendered PDF pages are readable, including the cover and first body page.
- No browser default URL/date headers are visible.
- No乱码 or tofu-box text appears in sampled pages.

## Acceptance Rule

If any gate fails, keep working. The final response may only happen after all gates pass.

The first user-visible full-report artifact should already satisfy the
`hv-analysis` final quality bar.
