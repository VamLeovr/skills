---
name: dd-research
description: Sponsor-style entity research and DD report generation for新能源融资租赁/EMC项目。Use when Codex needs to research an industrial power consumer, manufacturing SME, or LGFV/city-investment entity; combine user materials with public-web or authenticated-web evidence; produce a high-density reviewed `工作底稿版` with paragraph-led `主结论区`, optional `高价值补充信息区`, section-2 customer-supply-chain status, and when qualified a section-3 group-muscle Mermaid map; and then derive a fixed-format direct-use `纯正文版` focused on operating stability, power-consumption logic, shareholder support, and evidence-backed conclusions. Supports `materials-only`, `public-web`, and `authenticated-web` modes.
---

# DD Research

## Overview

Use this skill to research a target entity and write a sponsor-style DD report for renewable leasing / EMC projects. The goal is not to produce a generic profile. The goal is to explain, with evidence, why the subject is or is not a stable payment counterparty over the lease term.

Default stance: say true things, emphasize the strongest supportable positives, and keep the draft information-dense. Never fabricate facts, never overclaim, and never hide missing information.

For `工商业用电方`, treat the outputs as a `2.5-layer` system:

- `工作底稿版` is the primary artifact and the source of truth. It must remain the single information hub.
- Inside `工作底稿版`, use `主结论区` for reviewed thesis-grade claims and `高价值补充信息区` for true, useful, but not yet主体直连结论-grade information, including clearly labeled source-explicit `单源量化信号` when they are analyst-useful but not yet cross-verified.
- `纯正文版` is an extraction layer. It must be derived only from the reviewed `工作底稿版 / 主结论区`, not from the supplement zone and not used to compensate for a thin draft.
- The formal `工作底稿版 / 主结论区` should read like a final analyst memo. It is not a `claim-audit-input`, candidate sheet, or review ledger.

Default task boundary for `工商业用电方`:

- own qualitative operating analysis, public-web business research, shareholder / industry-chain synergy analysis, and qualitative power-use behavior judgment
- do not own standalone工商基础信息 writeups or quantitative electricity-bill / load-curve modeling unless the user explicitly asks to merge those materials
- if power-bill or load-curve materials are absent, judge only whether the business is high-energy / continuous / daytime-biased / batch-processing, not the actual electricity volume
- if customer, order, utilization, or production-status facts are needed, search public-web sources first; do not turn those into user homework by default

Mandatory precondition: before any formal report drafting, first pass an internal `主体澄清闸门` and lock the legal entity. If the target cannot be locked, do not merge current name, former names, English names, affiliates, or group-branded entities into one subject.

Default drafting rule: a shallow but technically correct draft is still a failed draft. Keep searching, mark the real gap, or stop on identity risk. Do not emit a minimum viable memo.

## Fast Path

Use this spine as the short execution order:

1. `锁主体`：主体名、信用代码、地址/园区桥接完成
2. `跑三类深挖 pass`：业务、产业链、股东/集团
3. `写工作底稿版 / 主结论区`：先完成 section 1-4 的主结论区
4. `路由高价值补充信息区`：把 reviewed 但暂不升主结论的内容收进去
5. `做子 agent review / 补证 / changed-claims-only review`
6. `从工作底稿版 / 主结论区抽取纯正文版`

If Fast Path and detailed rules conflict, the detailed rules win.

## Workflow

1. Confirm the working inputs:
   - `主体类型`
   - `企业名称`
   - `研究模式`
   - `允许使用的站点`
   - `用户已自查项`
   - `用户上传素材`
   - `用户给出的 sample / factual checklist`
2. Select the mode:
   - `materials-only`
   - `public-web`
   - `authenticated-web`
3. Run the internal `主体澄清闸门` before full research:
   - ask short, high-yield clarification questions only when ambiguity is material and cannot be resolved from available evidence
   - if the user already gave enough anchor fields, do not ask again
4. Record the entity-lock result internally:
   - exact legal name
   - former names / aliases / English names
   - unified social credit code if available
   - registered location / plant location / park location
   - shareholder / parent-group clues if available
   - bridge evidence
   - near-match entities that must not be merged
   - entity-lock status: `已锁定` / `高概率同一主体` / `存在混淆风险` / `未锁定`
5. Before writing, load the needed references:
   - Read [references/report-framework.md](references/report-framework.md).
   - Read [references/source-policy.md](references/source-policy.md).
   - Read [references/inference-rules.md](references/inference-rules.md).
   - Read [references/final-prose-contract.md](references/final-prose-contract.md).
   - Read [references/examples.md](references/examples.md) only when tone calibration is needed.
   - Copy [assets/report-template.md](assets/report-template.md) if a fixed skeleton helps.
   - When using logged-in or dynamic sites, also read [references/site-capability-matrix.md](references/site-capability-matrix.md) and [references/operability.md](references/operability.md).
6. Use the standard approved public-web search path for static `public-web` search.
   - If `public-web` requires live-page extraction, use runtime [$web-access](/Users/vamlevord/.codex/skills/web-access/SKILL.md) first.
   - If the mode is `authenticated-web`, use runtime [$web-access](/Users/vamlevord/.codex/skills/web-access/SKILL.md) first.
   - If the runtime path is unavailable, report the dependency failure clearly before following the documented public-web fallback policy in [references/operability.md](references/operability.md).
   - For `authenticated-web`, run `scripts/smoke-check.sh` before extraction unless a successful smoke check already exists in the current session.
7. Complete the mandatory research passes before drafting:
   - `业务深挖 pass`
     - identify `主营业务 -> 产品矩阵 -> 拳头产品`
     - search product pages, bilingual pages, brochures,招标公告,招聘, project notices, and technical-center pages when available
     - collect all supportable quantified facts that strengthen the thesis, such as产能、产量、加工规模、出口规模、招标量、项目投资、员工数、厂房面积、物流规模、设备规模
     - identify why the subject is an industrial power consumer and what load type clues exist
   - `产业链深挖 pass`
     - identify `行业定位 -> 产业链位置 -> 核心客户供应链嵌入状态 -> 产业链地位`
     - if the subject is only a regional niche player, small processor, or contract manufacturer, say so plainly rather than inflating status
     - build a likely core-customer pool from products, applications, certifications, exhibitions, and recurring scenario clues
     - run a fixed `核心客户供应链 pass` in this order:
       - customer-side first-party disclosures such as年报、招股书、问询回复、合格供应商名单
       - two-sided bridge evidence such as联合新闻、客户案例、认证公告、展会联合露出、中标公告
       - high-quality third-party disclosures such as协会、地方工信、园区、权威行业媒体
     - for each material customer clue, classify the strongest supportable status as:
       - `直接确认进入供应链`
       - `高概率处于供应链体系内`
       - `仅应用场景重合，未确认供货关系`
     - if the evidence names a `供应商组` / `供应商体系` / `关联企业口径` / `平台口径` rather than the single research subject legal entity, do not write the subject itself as `直接确认进入供应链`; downgrade it to `高概率处于供应链体系内（供应商组/体系口径）` or state explicitly that the directly confirmed scope is the supplier group, not the single legal entity
     - never stop at downstream scenario overlap if customer-side backcheck is still possible
     - search for survivability signals: customers, order visibility, recurring procurement, plant expansion, recruitment, exports, certifications, alliance roles, recurring production signals, government technical-platform roles, and recurring project activity
   - `股东 / 集团扩展 pass`
     - identify the controller, high-shareholding owners, parent group, brand group, and material affiliates where public-web allows
     - if any clue shows `隶属X集团` / `X品牌体系` / `X控股` / `X投资控股` / `X成员企业`, continue searching to the group, material affiliates, and any listed / filing / IPO platform instead of stopping at the clue itself
     - if group clues appear through品牌、官网、自述、董事长身份、上市平台年报、招股书、港交所文件、深交所 / 上交所公告, keep following that chain until you can either map the public-web structure or state `已检索未证实`
     - after the group is identified, judge explicitly whether a `更强信息载体` exists; this means any of: `核心关联公司`、`上市平台`、`IPO / 港交所申报主体`、`并购重组装载平台`、`位于研究主体所在产业链上 / 下游且疑似存在业务协同的关联主体`、or `明显更强的资本市场故事`
     - complete two linked lines when evidence allows:
       - `主体支撑链`: `股东背景 -> 集团业务布局 -> 研究主体所在环节 -> 协同机制 -> 经营韧性`
       - `集团实力展示链`: `股东背景 -> 集团业务布局 -> 核心关联公司 / 上市或申报平台 -> 量化实力 -> show muscle`
     - if a stronger information carrier exists and directly strengthens the subject-level thesis, write it into `主结论区`
     - if a stronger information carrier is true and valuable but does not yet support a主体直连结论 strongly enough, keep it in `高价值补充信息区`
     - if the stronger information carrier was searched but could not be supported strongly enough even as background, mark it as `已检索未证实` rather than omitting it silently
     - complete the chain `股东背景 -> 集团业务布局 -> 研究主体所在环节 -> 协同机制 -> 经营韧性`
     - for shareholder / platform support analysis in section 3, classify support-related evidence with the canonical four-class support-evidence model defined in [references/source-policy.md](references/source-policy.md), then route each claim by class before promotion into `主结论区`
     - for section 3, run `当前助力有效性校验` during review:
       - determine whether each shareholder / platform support claim still provides current decision-useful support
       - historical true facts are not sufficient by themselves
       - if a claim is only a `历史支持事实` or `历史状态事实`, it cannot support current shareholder / platform assistance unless it is bound to at least one source-backed `当前支持面`
     - Do not let former listing status, completed financing support, or expired support events raise the apparent current strength of a shareholder/platform unless a current support surface is separately supported.
     - `当前支持面` means one or more of:
       - current business collaboration
       - current industry-chain collaboration
       - current order / channel / customer / supplier-system support
       - current management / technical / procurement / capacity collaboration
       - currently effective capital or financing support capability
     - if a shareholder / platform support claim is historical rather than current, keep an explicit time anchor in the analyst-facing draft, such as:
       - `曾于[日期/期间]挂牌`
       - `已于[日期]终止挂牌`
       - `该担保发生于[日期/期间]，当前是否仍生效需另核`
     - do not compress historical support facts into timeless present-tense statements
     - for any affiliate, platform, filing entity, or capital-market carrier considered for `主结论区` or Mermaid, require both:
       - one explicit bridge to the research subject
       - one source-backed quantified fact
     - if either condition is missing, keep the node in `高价值补充信息区` or mark it as `已检索未证实`; do not promote it into `主结论区` or Mermaid
   - `冲突消解 pass`
     - when key quantified facts conflict across sources, run one more higher-tier search before finalizing
     - if the conflict remains unresolved, keep the number out of hard facts and preserve the conflict note in `工作底稿版`
8. Build the primary `工作底稿版` from strongest evidence to weakest:
   - user-provided primary materials
   - official / first-party public sources
   - exchange filings / government notices / official media
   - authenticated professional sites
   - secondary summaries only when clearly labeled
   - if the user supplied a sample paragraph with factual claims, verify every concrete claim you can and absorb the verified subset into the `工作底稿版`
   - if a sampled claim cannot be verified, either omit it or mark it clearly as unsupported; do not replace a detailed sampled claim with vague generic prose
   - if a section still reads like generic prose after the first drafting attempt, treat that as a failed density pass and keep researching before delivery
   - if a section still reads like a `claim-audit-input` or review ledger after the first drafting attempt, treat that as a failed style pass and rewrite it into formal analyst prose before delivery
   - route reviewed claims into:
     - `正文可用硬事实`
     - `工作底稿版 / 主结论区`
     - `工作底稿版 / 高价值补充信息区`
     - `工作底稿版 / 高价值补充信息区 / 单源量化信号`
     - `删除`
   - do not create a third standalone artifact for high-value information; keep it inside `工作底稿版`
9. Before any reviewed `public-web` or mixed public-web delivery:
   - if the current thread has not explicitly authorized delegation, ask once before drafting the batch
   - do not silently downgrade a requested final report into an unreviewed draft
10. Before showing any `工作底稿版`, including section-2 `工作底稿版 / 高价值补充信息区` items such as `客户侧回查结果`, that relies on `public-web` or mixed public-web evidence, MUST run a sub-agent review once delegation is explicitly allowed:
   - this step is mandatory and blocking
   - every sub-agent used in this skill must run with model `gpt-5.4` and reasoning `xhigh`
   - the review sub-agent is not a ghostwriter
   - it must return:
     - `A. claim audit`: classify reviewed claims as `可确认` / `倾向确认` / `不能确认` / `存在混淆风险`
     - `A1. 当前助力有效性校验`: determine whether each shareholder / platform support claim still provides current decision-useful support; historical true facts are not sufficient by themselves; if a claim is only a `历史支持事实` or `历史状态事实`, it cannot support current shareholder / platform assistance unless it is bound to at least one source-backed `当前支持面`
     - `B. routing + missing-positives checklist`: for material claims, recommend `主结论区` / `高价值补充信息区` / `高价值补充信息区 / 单源量化信号` / `删除`, and list material omissions in quantified business facts, product matrix / flagship product, industry-position chain, customer-supply-chain status, parent / affiliate / listing-platform relationships, stronger-information-carrier coverage, operating-activity signals, delivery-boundary failures, and readability failures
   - do not deliver the reviewed `工作底稿版` until material items from the missing-positives checklist are either补证、降级、或明确保留为缺口
   - treat the review step as a `真而全 + 正确归层 + 正式底稿风格` gate, not just a `别写错` gate
11. If the review step flags material omissions or critical gaps, open one bounded `补证轮`:
   - the `补证` sub-agent is evidence-fetcher only
   - it may work only from an explicit missing-claims list
   - it must return claim label, source URL, what the source actually supports, entity-lock note, and confidence
   - after integrating accepted additions, run one final `changed-claims-only` review
12. Distinguish four claim states in the `工作底稿版`:
   - `事实`
   - `推断`
   - `缺口`
   - `已检索未证实`
13. Route reviewed public-web claims into destination buckets:
   - `正文可用硬事实`
   - `工作底稿版 / 主结论区`
   - `工作底稿版 / 高价值补充信息区`
   - `工作底稿版 / 高价值补充信息区 / 单源量化信号`
   - `删除`
14. If the user asks for a delivery that can be pasted into Excel or credit memo cells, produce two layers in order:
   - `工作底稿版`: the primary, reviewed, information-dense draft with `主结论区` plus optional `高价值补充信息区`
   - `纯正文版`: fixed-format sponsor prose extracted only from `工作底稿版 / 主结论区`
   - Before delivering `纯正文版`, run a routing-aware final prose gate.
   - Check each sentence in `纯正文版` against `工作底稿版 / 主结论区` only.
   - Allowed outcomes:
   - `keep`
   - `normalize into stronger sponsor prose`
   - `move to 待补核事项 when allowed by final-prose-contract`
   - `fail and reroute upstream`
   - Flag if:
     - the sentence contains analyst-process language such as `可推断` / `大概率` / `概率较高` / `更像` / `侧面印证` / `暂不足` / `不能直接视为` / `边界在于` / `不宜`
     - the sentence cannot be traced to `工作底稿版 / 主结论区`
     - the sentence weakens or distorts a locked section-2 customer-supply-chain level
     - the sentence pulls directly from `高价值补充信息区` or `单源量化信号`
   - The prose gate must never silently delete a material point with a traceable source.
   - If the issue is routing rather than wording, fail the prose pass and fix the draft upstream.
15. End with a conditional recommendation:
   - `建议推进`
   - `审慎推进`
   - `待补核后再判断`
16. Run the hard quality gates before delivering:
   - if the user asked for multiple entities, complete both layers for every entity in the batch before returning
   - do not stop at the internal entity-lock step unless unresolved identity risk blocks `.txt` generation
   - do not deliver `纯正文版` before the reviewed `工作底稿版`
   - if any required section, chain, or quantified supportable fact is missing, revise before emitting
   - fail the draft if:
     - section 1 lacks `产品矩阵` or `拳头产品` when supportable clues exist
     - section 2 does not explicitly complete `行业定位 -> 产业链位置 -> 核心客户供应链嵌入状态 -> 产业链地位`
     - section 2 has material customer clues but no visible customer-side backcheck result
     - section 3 does not explicitly complete `股东背景 -> 集团业务布局 -> 研究主体所在环节 -> 协同机制 -> 经营韧性`
     - section 3 lacks `集团实力展示链` when qualifying nodes with `explicit bridge + quantified fact` exist
     - any section falls back to “correct but empty” prose while stronger quantified facts or named entities are already available
     - high-value but reviewed background information is deleted instead of being routed into `高价值补充信息区`
     - a source-explicit single-source quantified signal is compressed into one abstract discard sentence instead of being routed visibly
     - any `仅应用场景重合` clue is upgraded into a confirmed customer-supply-chain statement
     - any `供应商组` / `供应商体系` / `关联企业口径` / `平台口径` customer evidence is upgraded into a single-entity `直接确认进入供应链` statement
     - sections 1-4 main zones still read like a review ledger instead of a formal analyst memo
     - the delivered artifact still contains markers such as `复核输入稿`, `claim audit`, `candidate`, `未经过子 agent 强校验`, or `候选`
     - any affiliate, platform, or filing entity without `explicit bridge + quantified fact` is promoted into `主结论区` or Mermaid
   - Artifact compliance checklist before delivery:
     - every entity has both `工作底稿版` and `纯正文版` when required
     - every section 1-4 in `工作底稿版` contains a complete `主结论区`
     - `纯正文版` only uses facts already surviving in `工作底稿版 / 主结论区`
     - `纯正文版` contains no banned or half-strength expressions
     - section 2 customer-supply-chain level is preserved without weakening or distortion
     - `单源量化信号` remains outside `纯正文版`

## Output Rules

- Do not repeat工商、涉诉、被执行、代持等基础核查内容 unless the user explicitly asks.
- Use the correct branch from [references/report-framework.md](references/report-framework.md).
- Keep the tone professional, sponsor-oriented, and evidence-based.
- When ambiguity is material, ask the user to clarify the subject before full research instead of silently guessing.
- Do not begin analyst-facing outputs with a `主体消歧卡片`.
- Perform entity lock internally; if unresolved identity risk materially affects the conclusion, surface it in 1-2 concise sentences instead of a standalone card.
- Do not merge claims across current name, former name, English name, affiliate, park mention, or group narrative without recorded bridge evidence.
- In the `工作底稿版`, for `工商业用电方`, use the exact numbered structure from [references/report-framework.md](references/report-framework.md):
  - `1. 主营业务与耗电逻辑`
  - `2. 行业定位、产业链位置与产业链地位`
  - `3. 股东背景、集团布局与产业协同`
  - `4. 舆情动态与经营活跃度`
  - `5. 综合尽调结论`
- In the `工作底稿版`, every major section must contain `主结论区`, and may contain `高价值补充信息区` when valuable background facts are real but not yet strong enough for主体直连结论.
- In the `工作底稿版`, sections 1-4 should be paragraph-led by default. Do not let the final deliverable collapse into stacked label bullets unless a short list is genuinely clearer than prose.
- In the `工作底稿版 / 主结论区`, every major section must contain:
  - `论点`
  - `论据`
  - `判断` or `推断`
  - `缺口` or `已检索未证实`
  - `资料充分度`
  - `主要来源`
- In the `工作底稿版 / 高价值补充信息区`, keep reviewed and useful information that improves analyst understanding but is not yet strong enough for `纯正文版`.
- In the `工作底稿版 / 高价值补充信息区`, `单源量化信号` may also be retained when:
  - the number is concrete
  - the source title and date are explicit
  - the signal is analyst-useful
  - the reason it was not upgraded into `主结论区` is stated plainly
- In the `工作底稿版 / 高价值补充信息区`, do not treat `单源量化信号` as reviewed hard fact. Keep it clearly labeled as single-source.
- In the `工作底稿版`, include all supportable quantified public facts that strengthen the thesis, unless the review step flags strong conflict.
- In the `工作底稿版`, prefer a fact-rich analyst draft over a short elegant paragraph. Information density matters more than smoothness.
- In the `工作底稿版`, complete these analytical chains explicitly:
  - `主营业务 -> 产品矩阵 -> 拳头产品`
  - `行业定位 -> 产业链位置 -> 核心客户供应链嵌入状态 -> 产业链地位`
  - `股东背景 -> 集团业务布局 -> 研究主体所在环节 -> 协同机制 -> 经营韧性`
- In the `工作底稿版`, if supportable quantified facts exist for产能、产量、出口、物流、项目投资、员工、厂房、设备、公用工程、技术平台、资质延续性, include the ones that actually strengthen the thesis.
- In the `工作底稿版`, do not stop section 2 at “中游制造环节” or similar broad labels. Name the fine-grained chain, the honest customer-supply-chain status, and the resulting status inside it.
- In the `工作底稿版`, if core-customer clues exist, section 2 must show the result of customer-side backcheck as one of:
  - `直接确认进入供应链`
  - `高概率处于供应链体系内`
  - `仅应用场景重合，未确认供货关系`
- In the `工作底稿版`, when customer-side backcheck is attempted, record it explicitly in `工作底稿版 / 高价值补充信息区` as:
  - `客户侧回查结果：已检索[客户年报/招股书/合格供应商名单/招标公告]；当前最强证据为[来源类型]；关系等级为[直接确认进入供应链 / 高概率处于供应链体系内 / 仅应用场景重合，未确认供货关系]；升级所需证据为[客户侧文件或双边文件]。`
- In the `工作底稿版`, if the customer-side evidence is scoped to a `供应商组` / `供应商体系` / `关联企业口径` / `平台口径` rather than the single research-subject legal entity, do not write the subject itself as `直接确认进入供应链`.
- In the `工作底稿版`, if a concrete public number has a clear source but lacks cross-verification, do not collapse it into one abstract discard sentence. Route it into `高价值补充信息区 / 单源量化信号`.
- In the `工作底稿版`, do not stop section 3 at “股东背景较强” or “存在协同”. Name the group, business lines, material affiliates, subject role, and mechanism when supportable.
- In the `工作底稿版`, if a group clue exists, section 3 must explicitly judge whether a `更强信息载体` exists and write the strongest supportable one when found.
- In the `工作底稿版`, if qualifying nodes exist, section 3 must also complete the `集团实力展示链` and not stop at a generic “存在更强信息载体” sentence.
- In the `工作底稿版`, any affiliate, platform, or filing entity entering `主结论区` or Mermaid must satisfy `explicit bridge + quantified fact`.
- In the `工作底稿版`, when useful, section 3 may include 1-3 `show muscle` mini-cards in `高价值补充信息区`, each with:
  - `它是谁`
  - `它做什么`
  - `最强量化事实`
  - `与研究主体关系标签`
- In the `工作底稿版`, generate a section-3 `集团实力结构图（Mermaid）` only when:
  - the group map has at least 2 important non-subject nodes, or
  - a stronger information carrier exists, or
  - a historical bridge / loading platform / filing bridge materially helps understanding
- In the `工作底稿版`, do not include a node in Mermaid unless it satisfies `explicit bridge + quantified fact`.
- In the `工作底稿版`, do not delete a reviewed group / affiliate / capital-market fact merely because it is not strong enough for主体直连结论; route it into `高价值补充信息区` when it is true and useful.
- In the `工作底稿版`, if the subject is weak, say so plainly. Do not inflate a regional niche player or small processor into a leader.
- In any analyst-facing first-part output built from `public-web`, integrate the sub-agent review result before delivery and remove claims the sub-agent could not confirm.
- In the `工作底稿版 / 主结论区`, include only reviewed public-web claims. Remove or downgrade any sentence the sub-agent marks `不能确认` or `存在混淆风险`.
- In the `工作底稿版 / 高价值补充信息区`, source-explicit `单源量化信号` may remain only when they satisfy the supplement rules and are not flagged as `存在混淆风险`.
- In the `工作底稿版`, do not deliver a formal artifact if the title or opening still identifies it as a review-input or candidate draft.
- In the `纯正文版`, write direct-use sponsor prose, not a compressed analyst memo.
- In the `纯正文版`, treat the reviewed `工作底稿版 / 主结论区` as the source of truth. Do not reason from scratch.
- In the `纯正文版`, preserve the strongest surviving quantified facts, flagship products, chain-position judgments, and group / affiliate context. Do not flatten them back into generic summary.
- In the `纯正文版`, never pull a point directly from `高价值补充信息区` unless it has already been upgraded into `主结论区`.
- In the `纯正文版`, never pull `单源量化信号` directly into sponsor prose.
- In the `纯正文版`, if section 2 in `工作底稿版 / 主结论区` already locks a customer-supply-chain status, preserve that exact level and do not downgrade it into vague wording such as `存在清晰连接` / `服务于某场景` / `具备一定客户基础` / `产业链连接较深`.
- In the `纯正文版`, for `工商业用电方`, use the exact numbered structure from [references/final-prose-contract.md](references/final-prose-contract.md).
- In the `纯正文版`, preserve the strongest supportable subset of quantified facts, product depth, chain position, and group / affiliate context already surviving in the reviewed `工作底稿版`.
- In the `纯正文版`, if the current name / former name bridge remains unresolved, do not generate the `.txt`正文; stop at `工作底稿版` and state that主体桥接需先补核.
- In the `纯正文版`, do not write analyst-process language such as `本轮公开网页未完成强校验` or `仅作为产业背景股东看待`.
- In the `纯正文版`, do not use hedging phrases such as `可推断`, `大概率`, `更像`, `侧面印证`, `资料暂不足以判断`, `不能直接视为`.
- In the `纯正文版`, if a point is not supportable enough for direct use, omit it or move it into one short factual `待补核事项`; do not leave half-strength analysis, residual boundary notes, or generic filler in the正文.
- In the `纯正文版`, do not append risk-boundary sentences such as `需要把握的边界在于...` `但暂不足以外推为...` `不宜上升为集团兜底...` after the positive thesis.
- In the `纯正文版`, the final paragraph should be directly reusable and conclusion-led, for example: `综上所述，用电方在XX方面有优势：其一，……；其二，……；其三，……。`
- In the `纯正文版`, do not ask the user to补电费单、负荷曲线、客户名单、订单情况或产能利用率数据.

## Guardrails

- Never fabricate numbers, contracts, production capacity, customer names, lawsuits, or news events.
- Never infer same-entity continuity from a similar name alone.
- Never use a shared group brand, shared trade name, or same-city coincidence as sole proof of direct shareholding, control, or主体同一性.
- Never skip the `主体澄清闸门` when ambiguity is high just because partial public-web evidence exists.
- Never stop the group search at `隶属X集团` / `X品牌体系` / `X成员企业` when stronger parent or affiliate mapping may still be obtainable from public-web.
- Never treat section 3 as complete merely because the group itself was identified; if a stronger information carrier may exist, check it before stopping.
- Never deliver the reviewed `工作底稿版` before the density gate and the sub-agent review gate both pass.
- Never let the review sub-agent directly expand the memo with unreviewed new positives; review and补证 are separate roles.
- Never let a `补证` sub-agent run open-ended discovery; it must work from an explicit missing-claims list.
- Never run more than one `补证轮` plus one final changed-claims review for the same draft.
- Never return an unfinished batch after only one entity or only one layer unless a blocking condition was explicitly surfaced.
- Never create a third standalone deliverable for high-value background information; keep it inside `工作底稿版`.
- Never compress `纯正文版` into 2-3 generic lines that drop required product, chain, or shareholder content already available from the reviewed draft.
- Never pass off “correct but empty” prose as a finished `工作底稿版`.
- Never pass off a review-input artifact or claim ledger as the final `工作底稿版`.
- Never ignore supportable quantified public facts that materially strengthen the thesis.
- Never let `纯正文版` introduce a new thesis that is missing from the reviewed `工作底稿版`.
- Never let `纯正文版` de-quantify a strong reviewed draft into vague sponsor prose.
- Never let confirmed high-value background information disappear merely because it is not strong enough for `纯正文版`; route it to `工作底稿版 / 高价值补充信息区`.
- Never let `show muscle` turn section 3 into a free-floating group story. If a node lacks `explicit bridge + quantified fact`, keep it out of `主结论区` and Mermaid.
- Never write `应用场景重合` as `进入核心客户供应链`.
- Never compress a concrete, source-explicit, analyst-useful single-source quantified signal into one vague sentence like `已从主结论中剔除`.
- If browsing is disallowed or no evidence is found, say so plainly.
- If a public-web fact has only one weak source or shows entity-mixing risk, either downgrade it or remove it from the reviewed draft.
- Never present unreviewed public-web claims as reviewed memo content.
- Do not promise full RPA-style automation on anti-bot, captcha-heavy, or behavior-verified sites.
- In `authenticated-web` mode, only use the user's already logged-in Chrome session, only access allowed sites, and only perform necessary, low-frequency, target-specific queries.
- When a logged-in site blocks access with captcha / slider / second-factor verification, stop and ask the user to complete the gate in Chrome; then resume extraction.
- Keep at least one trace artifact for meaningful authenticated-site lookups: page title, screenshot, or serialized DOM text.

## Resources

### references/

- [references/report-framework.md](references/report-framework.md): fixed output structures and section-specific requirements.
- [references/source-policy.md](references/source-policy.md): evidence tiers, search-depth rules, review duties, and citation standards.
- [references/inference-rules.md](references/inference-rules.md): fact / inference / gap discipline and density rules.
- [references/final-prose-contract.md](references/final-prose-contract.md): low-freedom contract for direct-use `纯正文版`.
- [references/site-capability-matrix.md](references/site-capability-matrix.md): realistic capability boundaries for target sites.
- [references/operability.md](references/operability.md): `web-access` health checks, smoke tests, task-trace standards, and diagnostics.
- [references/examples.md](references/examples.md): high-density good patterns and rejection patterns.

### scripts/

- [scripts/smoke-check.sh](scripts/smoke-check.sh): verifies `web-access` preflight, proxy health, tab creation, DOM read, screenshot capture, and tab cleanup.

### assets/

- [assets/report-template.md](assets/report-template.md): fixed drafting skeleton for both `工作底稿版` and `纯正文版`.
