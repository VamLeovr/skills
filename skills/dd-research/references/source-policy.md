# Source Policy

Use this file before collecting, ranking, and citing evidence.

## Routing Principle

For `public-web` and mixed-evidence drafts, separate `truth` from `destination`.

- A claim may be true, but still belong only in `工作底稿版 / 高价值补充信息区`.
- A claim may support the subject strongly enough to enter `工作底稿版 / 主结论区`.
- A claim may be too weak or too mixed to survive at all.

Default claim destinations:

- `正文可用硬事实`
- `工作底稿版 / 主结论区`
- `工作底稿版 / 高价值补充信息区`
- `工作底稿版 / 高价值补充信息区 / 单源量化信号`
- `删除`

For section-3 shareholder / platform support-related evidence, classify it into:

- `当前业务协同事实`: current upstream / downstream business collaboration, current order flow, current channel sharing, current customer / supplier-system collaboration, current management / technical / procurement / capacity collaboration
- `当前支持能力事实`: currently effective capital platform, currently available financing channel, currently effective guarantee / credit / resource-transfer mechanism
- `历史支持事实`: past financing support, past guarantee events, past project support, past platform-level resource transfer
- `历史状态事实`: former listing status, former高新技术企业 status, former白名单 entry, former member-enterprise identity

Boundary rules for edge-case splits:

- `当前支持能力事实` records support capacity or mechanisms that are currently available.
- `当前业务协同事实` records operating collaboration already occurring in the business chain; `当前支持能力事实` records financing / guarantee / credit / resource-mobilization mechanisms that are currently available.
- `历史支持事实` records realized support events that have already happened.
- `历史状态事实` records past labels or identities and cannot independently prove current support.

`历史支持事实` and `历史状态事实` may strengthen background judgment, but they do not independently establish `当前支持能力事实`; any current-capacity claim needs current mechanism evidence.

For section-3 shareholder / platform support analysis, run `当前助力有效性校验` during review:

- determine whether each shareholder / platform support claim still provides current decision-useful support
- historical true facts are not sufficient by themselves
- if a claim is only a `历史支持事实` or `历史状态事实`, it cannot support current shareholder / platform assistance unless it is bound to at least one source-backed `当前支持面`

`当前支持面` means one or more of:

- current business collaboration
- current industry-chain collaboration
- current order / channel / customer / supplier-system support
- current management / technical / procurement / capacity collaboration
- currently effective capital or financing support capability

Routing guidance for historical support claims:

- if a shareholder/platform claim is only historical and has no `当前支持面`, it must not be upgraded into `主结论区`
- if a historical support fact is retained, the review must say whether a `当前支持面` exists
- Examples that must be downgraded or removed from `主结论区` unless tied to a current support surface:
- former NEEQ / listing-platform status that is no longer active
- historical guarantee or completed financing support that has already completed and no longer proves current support capacity

Use `高价值补充信息区` for reviewed, useful, non-trivial background that should not disappear from the analyst hub, but is not yet strong enough for主体直连结论 or `纯正文版`.
Use `高价值补充信息区 / 单源量化信号` for public, concrete, source-explicit, analyst-useful quantified signals that are worth keeping visible, but are not yet cross-verified enough for `主结论区`.

## Delivery Boundary

The final `工作底稿版` is a reviewed analyst memo, not a review-input artifact.

If a draft still contains markers such as:

- `复核输入稿`
- `claim audit`
- `candidate`
- `未经过子 agent 强校验`
- `候选`

then it is not ready for formal delivery and must continue through rewrite or review.

## Research Modes

### `materials-only`

- Use only user-provided materials.
- Do not browse.
- Any unsupported field must be marked as unavailable.

### `public-web`

- Use public internet sources and public documents.
- Prefer first-party pages and official announcements.

### `authenticated-web`

- Use public sources plus allowed logged-in sites in the user's local Chrome session.
- Logged-in site evidence is allowed, but must still be handled conservatively.

## Evidence Tiers

### Tier A: strongest

- user-provided primary materials
- company official website or official announcements
- stock exchange filings / prospectuses / listing documents
- government or regulator notices
- official court / enforcement portals when accessible

Use for direct factual claims whenever possible.

### Tier B: strong corroboration

- official media
- local government media
- rating reports or offering memoranda provided by the user
- professional authenticated sites with visible structured fields and screenshots

Use for support, discovery, and cross-checking.

### Tier C: secondary discovery

- industry media
- reposted articles
- summary databases

Use only when labeled and preferably backed by stronger evidence.

### Tier D: weak signals

- blogs
- aggregator pages
- scraped mirrors
- forum-style pages

Use only for lead generation, not for core conclusions.

## Mandatory Search-Depth Rules

When clues exist, these are not optional. Search them before drafting:

- `主营业务 / 产品矩阵 / 拳头产品`
- quantified business scale
- export or logistics scale
- industry-position signals
- core-customer supply-chain status
- parent / affiliate / listing-platform relationships
- alliance, technical-center, or recurring operating-activity signals
- recurring procurement,招标,扩产,设备改造,招聘, or production-activity signals

If the evidence set contains any clue like:

- `隶属X集团`
- `X品牌体系`
- `X控股`
- `X投资控股`
- `X成员企业`

continue searching to:

- the group itself
- material affiliates
- listed / filing / IPO platforms
- capital-market or filing clues tied to material affiliates
- any `更强信息载体`, meaning:
  - core affiliate
  - listed platform
  - IPO / HKEX filing entity
  - M&A loading platform
  - upstream / downstream affiliate that appears to have business synergy with the subject
  - a clearly stronger capital-market story than the abstract group name

Do not stop at the clue itself.

Treat the search as incomplete until you can say one of these things explicitly:

- `已找到并写入工作底稿版`
- `已检索未证实`
- `存在强冲突，已降级或移出硬事实`

When key quantified facts conflict across sources:

- run one more higher-tier search
- keep unresolved conflicts out of hard facts
- preserve the conflict in the analyst-facing draft

## Public-web Review Contract

Before delivering any reviewed `工作底稿版` built from `public-web` or mixed public-web evidence, run a sub-agent cross-check when subagents are available and delegation is allowed.

The review sub-agent must return:

### A. Claim audit

- classify each reviewed claim as:
  - `可确认`
  - `倾向确认`
  - `不能确认`
  - `存在混淆风险`

### A1. 当前助力有效性校验

- determine whether each shareholder / platform support claim still provides current decision-useful support
- historical true facts are not sufficient by themselves
- if a claim is only a `历史支持事实` or `历史状态事实`, it cannot support current shareholder / platform assistance unless it is bound to at least one source-backed `当前支持面`

### B. Routing + Missing-positives checklist

- for material claims, recommend one of:
  - `主结论区`
  - `高价值补充信息区`
  - `高价值补充信息区 / 单源量化信号`
  - `删除`

- list material omissions in:
  - quantified business facts
  - product matrix / flagship product
  - industry-position chain
  - customer-supply-chain status
  - parent / affiliate / listing-platform relationships
  - stronger-information-carrier coverage
  - `show muscle` coverage when qualifying nodes exist
  - operating-activity signals
  - density failures where a section is structurally complete but informationally weak
  - delivery-boundary failures where the output still reads like a review-input artifact

The reviewed `工作底稿版` is not deliverable yet if the missing-positives checklist still contains unresolved material items.

Prioritize these lines in the review:

- market-share percentages
- export geography / export scale
- product-count and capacity summaries
- customer-name lists
- parent / affiliate / listing-platform relationships
- stronger-information-carrier coverage
- awards, rankings, and revenue-scale numbers
- cross-entity confusion risk inside the same group
- section 2 chain completion quality
- section 3 group-mapping depth
- section 3 `show muscle` completeness and restraint
- section 1-4 main-zone readability versus claim-ledger drift

Keep claims with `可确认` or strong `倾向确认` in the reviewed `工作底稿版`.

Routing rule:

- if a claim is reviewed, true, and directly strengthens the subject-level thesis, keep it in `主结论区`
- if a claim is reviewed, true, and materially useful, but does not yet support主体直连结论 strongly enough, keep it in `高价值补充信息区`
- if a claim is a concrete, source-explicit, analyst-useful single-source quantified signal, keep it in `高价值补充信息区 / 单源量化信号`
- if a claim is `不能确认` or `存在混淆风险`, delete it or downgrade it into a visible gap

`单源量化信号` is allowed only when all of these are true:

- the number is concrete
- the source page, title, and date are explicit enough to cite
- the signal matters to the section thesis
- the reason it was not upgraded into `主结论区` is written plainly

`单源量化信号` is not allowed when the number comes only from:

- search-result snippets
- fuzzy reposts with no retrievable source body
- uncited summary pages
- mixed or entity-confused references

For group affiliates, listed platforms, filing entities, and capital-market carriers:

- keep them in `主结论区` or Mermaid only if they have:
  - one explicit bridge to the research subject
  - one source-backed quantified fact
- if either condition is missing but the information is still true and valuable, keep it in `高价值补充信息区`
- if the information is mixed or entity-bridging is unreliable, delete it or downgrade it into a visible gap

The draft is still incomplete if the review confirms accuracy but also shows that:

- section 1 lacks product depth while supportable product facts exist
- section 2 lacks honest chain status while chain clues exist
- section 2 has material customer clues but no customer-side backcheck result
- section 3 stops at a brand clue without checking group and affiliate mapping
- section 3 lacks `show muscle` despite qualifying nodes that satisfy `explicit bridge + quantified fact`
- high-value reviewed background information was deleted instead of being routed into `高价值补充信息区`
- a concrete, source-explicit single-source quantified signal was compressed into one abstract discard sentence instead of being routed visibly
- a point that belongs only in `高价值补充信息区` was incorrectly upgraded into `主结论区`
- a scenario-overlap clue was promoted into a confirmed customer-supply-chain statement
- a node without `explicit bridge + quantified fact` was promoted into `主结论区` or Mermaid
- sections 1-4 main zones are mostly second- or third-level bullets and still read like a claim ledger instead of a reviewed analyst memo
- the delivered artifact still looks like a review-input sheet rather than a formal `工作底稿版`

If subagents are unavailable, blocked, or disallowed, do not call the output a reviewed `工作底稿版`.

## Citation Rules

- Cite the strongest 1-3 sources per major section.
- Label whether evidence came from:
  - `用户材料`
  - `公开网页`
  - `登录态专业站点`
- If a logged-in site is used, preserve at least one of:
  - screenshot
  - page title
  - serialized DOM text
- If a claim comes only from a weak or secondary source, say so.
- For group entities with similar names, cite the exact legal entity name in the analyst-facing draft before collapsing to shorthand.

## Search Completion Labels

Use these labels when helpful:

- `资料充分度：高`
  - multiple strong sources
  - little contradiction
  - enough evidence for a firm judgment
- `资料充分度：中`
  - some direct support
  - some gaps remain
- `资料充分度：低`
  - sparse evidence
  - mostly indirect or secondary support

Use `已检索未证实` when a required line of inquiry was actually searched but could not be supported strongly enough.

Use `高价值补充信息区` when a line of inquiry was actually searched, the core background is real, but the bridge from that background to the subject-level thesis is still not strong enough for `主结论区`.

Use `高价值补充信息区 / 单源量化信号` when a quantified statement is public, concrete, source-explicit, and useful for analyst judgment, but still not cross-verified enough for `主结论区`.

## Authenticated Professional Sites

Treat these sites as evidence-enhancers, not truth magic.

- Good uses:
  - find structured company pages
  - confirm visible fields
  - collect screenshots
  - identify leads for stronger primary evidence
- Bad uses:
  - claiming unsupported ownership structures
  - copying unverified narrative summaries as fact
  - pretending a blocked query succeeded

If the site is blocked by captcha, slider, second-factor verification, or rate limit:

1. record the blocker
2. ask the user to clear it in Chrome
3. resume only after access is restored

## What Not To Treat As Core Evidence

- AI-generated summaries
- uncited reposts
- broad industry labels with no commercial context
- generic company-introduction blurbs copied across multiple sites
