# hv-analysis Reader Friction Design

## Goal

Upgrade `hv-analysis` so reports reduce reader friction at the moment it appears: questions appear near the paragraph that triggers them, difficult terms receive immediate plain explanations, citations are visibly trustworthy, and page count becomes a quality signal rather than the primary target.

## Scope

This design covers four behavior changes:

- Inline heuristic-question cards.
- A more precise terms and concepts bucket.
- Source-tiered citation rules.
- A quality-oriented page-length rule.

It also covers the PDF/HTML presentation needed to make these rules stable in generated reports.

## Current Problems

The Shanxi independent energy storage report exposed four issues:

- Heuristic questions appear as fixed chapter-end blocks and follow a rigid four-question template.
- Some generated "questions" are statements.
- Composite terms such as `AGC响应能力` can escape the explanation bucket even when `AGC` itself is explained.
- A second-hand observation article was used as the hyperlink target for `《山西省新型储能发展指南（2026年）》`, creating a citation precision failure.
- The 26-page floor pushed the report toward bullet-heavy expansion.

## Recommended Approach

Use a rule-plus-component-plus-QA approach.

- Rules in `skills/hv-analysis/SKILL.md` define when to insert questions, which terms to explain, and how to tier citations.
- CSS components in `skills/hv-analysis/scripts/md_to_pdf.py` make question cards and summary cards render consistently in HTML and PDF.
- QA rules require source-tier spot checks, real-question validation, term-bucket validation, and rendered PDF checks.

This keeps the change small enough to implement in the existing skill while addressing the failures seen in the v1 report.

## Heuristic Questions

### Reader Stance

The module helps a zero-background but demanding reader form a repeatable understanding, make intermediate judgments, and find the next useful question without leaving the report.

### Internal Generation Angles

Keep the four internal source angles:

- Consensus: questions most serious readers will ask.
- Market attention: questions the market, industry, investors, customers, or operators are actively discussing.
- Counter-consensus or counter-intuitive: questions that expose hidden assumptions or reverse risks.
- Practical: questions about implementation, approval, testing, operation, settlement, contracts, or compliance.

### Frontstage Labels

Use reader-facing labels that describe why the question appears:

- `启发式提问｜判断追问`
- `启发式提问｜市场追问`
- `启发式提问｜反直觉追问`
- `启发式提问｜落地追问`

`判断追问` replaces `决策追问` because many reports are educational and may not involve a direct decision-maker.

### Placement

Questions should follow the exact paragraph or subsection that creates the need for the question. The default unit is one card with one question. A dense paragraph may use two cards when the questions serve different reader jobs.

Valid trigger conditions:

- A high-friction concept appears and affects the reader's interpretation.
- The paragraph depends on an unstated assumption.
- The paragraph contains a tradeoff, sensitivity, or boundary condition.
- The paragraph introduces a market narrative that may be over-read.
- The paragraph describes a practical step where execution failure changes the conclusion.
- The paragraph contains a claim whose meaning depends on source tier or evidence strength.

### Quantity

Do not impose a fixed question count or soft cap. More useful questions are acceptable when they are naturally triggered by the body text.

The quality filter is stricter:

- The question must be a real question.
- It must be answerable or investigable from the report context or a plausible next interaction.
- It must reduce reader friction or sharpen judgment.
- It must avoid generic prompts such as "What risks should we pay attention to?"
- It must not restate the paragraph as a rhetorical question.

### UI

Use an HTML block that survives Markdown conversion and renders consistently in HTML/PDF:

```html
<div class="heuristic-card heuristic-judgment">
  <div class="heuristic-label">启发式提问｜判断追问</div>
  <div class="heuristic-body">如果一个项目申报了调频能力，但并网、通信、调度、性能测试和 EMS 联调没有全部跑顺，账面上的调频收入应该打几折？</div>
</div>
```

CSS should keep cards compact, visually distinct, and safe across page breaks.

## Terms And Concepts Bucket

### Detection Rule

The bucket must capture single terms and phrase-level concepts.

Include:

- Acronyms and abbreviations: `AGC`, `EMS`, `PCS`.
- Composite technical phrases: `AGC响应能力`, `调频性能系数`, `接网消纳边界`.
- Policy and market phrases: `独立储能参与现货`, `辅助服务分摊机制`.
- Financial and project phrases: `收益栈`, `容量租赁`, `贷后监测`.
- High-friction conceptual labels introduced by the report itself: `调度资产`, `交易资产`.

### Explanation Rule

Use two layers:

- Near-body explanation: one or two plain sentences near first meaningful use. The explanation should say what it does, why it matters, and how to picture it.
- Endnote explanation: a longer explanation in `术语速查 -> 展开解释 -> 延伸阅读材料`.

The near-body explanation should avoid encyclopedia tone. Its job is to let the reader continue reading without pausing for an outside AI explanation.

## Citation Tiering

### Tiers

Use three source tiers:

- `一手文件`: official policy pages, official PDFs, regulator publications, exchange rules, standards bodies, company filings, official technical documentation.
- `权威二手`: official interpretations, recognized research reports, industry association analysis, reputable expert reports.
- `线索材料`: news articles, observation articles, reposts, market commentary, and documents that mention a source that has not been obtained directly.

### Writing Rules

- Strong claims should be supported by `一手文件` or `权威二手`.
- `线索材料` can surface leads, context, and market perception.
- When a document name is mentioned but only a clue article is available, write the sentence transparently: "某观察稿提到..." or "该材料提供线索..." and link the clue article under its own title.
- Do not link a document title to a different article title.
- Keep `doc-ref` highlighting for policies, laws, standards, authoritative reports, and extended reading materials.

### QA

Before delivery, sample high-risk citations:

- Open the link.
- Confirm the linked page title matches the cited title or that the text explicitly says it is a clue source.
- Confirm quoted dates and issuing bodies.
- Confirm source tier is acceptable for the claim strength.

## Page Length And Acceptance

Keep 26 pages as a thin-report alarm. The primary acceptance rule is:

- Necessary module coverage.
- Citation precision.
- Information density.
- Layout quality.

Suggested weighting:

- Necessary module coverage: 25%.
- Citation precision: 30%.
- Information density: 25%.
- Layout quality: 20%.

Page count can expand when inline questions and term explanations create real reader value. A 22-30 page range is useful only as an initial estimate for ordinary topics.

## Alternatives Considered

### Skill-only change

Fastest to implement and improves generation behavior, but leaves visual consistency and PDF stability to ad hoc Markdown.

### Rule-plus-component-plus-QA

Recommended. It addresses writing behavior, visual rendering, and delivery checks inside the existing architecture.

### Structured JSON/HTML intermediate layer

Best long-term control, but too large for this iteration. It is better reserved for a future renderer redesign.

## Acceptance Criteria

- `SKILL.md` tells the model to use inline question cards with the four confirmed frontstage labels.
- `SKILL.md` requires phrase-level term detection and near-body Feynman explanations.
- `SKILL.md` defines source tiers and the correct treatment of clue materials.
- `md_to_pdf.py` contains stable CSS for heuristic cards and summary cards.
- Test prompts can dry-run the new structure without producing fixed chapter-end four-question blocks.
- A regenerated or partial sample shows natural inline cards and no overflow in HTML/PDF.
