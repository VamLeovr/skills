# Report Framework

Use this file to choose the correct report branch and keep the deliverable aligned with the user's real workflow.

## Shared Output Principles

- Start directly with business analysis. Do not repeat工商、涉诉、执行、注册资本等基础信息 unless the user explicitly asks.
- Treat the reviewed `工作底稿版` as the primary artifact and the only information hub. Use two internal zones:
  - `主结论区`
  - optional `高价值补充信息区`
- Treat `纯正文版` as an extraction layer built only from `工作底稿版 / 主结论区`.
- Keep the writing in金融风控 / 投资研究风格, not marketing copy.
- The formal `工作底稿版` should read like a final analyst memo, not a `claim-audit-input`, candidate sheet, or review ledger.
- In sections 1-4, write the main argument as paragraphs first. Then close the `主结论区` with short audit fields for `缺口 / 已检索未证实`、`资料充分度`、`主要来源`.
- In sections 1-4, default to paragraph-led writing:
  - `论点`: 1-2 complete sentences
  - `论据`: 1-3 dense paragraphs by default
  - `判断 / 推断`: 1-2 complete sentences
- Use lists only when they genuinely improve clarity, such as:
  - product-matrix enumeration
  - quantified fact bundles
  - peer-level affiliate or platform cards
  - sources
- If supportable quantified public facts strengthen the thesis, put them in the `工作底稿版` by default unless strong source conflict prevents that.
- If a required analytical chain cannot be completed, mark the missing part as `缺口` or `已检索未证实`. Do not hide the gap with generic prose.
- A `工作底稿版` that is structurally complete but information-thin is not complete. Prefer density over smoothness.
- If a delivered draft still carries markers such as `复核输入稿`, `claim audit`, `candidate`, `未经过子 agent 强校验`, or `候选`, it is not yet a formal `工作底稿版`.

## Branch A: 工商业用电方

### 工作底稿版

Use the exact numbered structure below. Numbering is mandatory.

Within each numbered section:

- `主结论区` is mandatory.
- `高价值补充信息区` is optional.
- Use `高价值补充信息区` for reviewed, true, and useful background that improves analyst understanding but does not yet support a主体直连结论 strongly enough.
- `高价值补充信息区` may also keep clearly labeled `单源量化信号` when the number is concrete, the source title/date is explicit, and the point is useful for analyst judgment but not yet cross-verified enough for `主结论区`.
- Do not create a third standalone artifact for this material.

#### 1. 主营业务与耗电逻辑

- `本节必须回答`:
  - `主营业务 -> 产品矩阵 -> 拳头产品 -> 用电逻辑`
- `主结论区 / 论点`:
  - what the company actually does
  - why it is a制造型 industrial power consumer
- `主结论区 / 论据` must cover:
  - 主营业务
  - 产品矩阵
  - 拳头产品
  - supportable quantified facts such as产能、产量、加工规模、出口规模、员工数、厂房或项目规模, and other material numbers like招标量、物流量、设备规模、公用工程投入
  - power-use clues from process, equipment, utilities, plant notices,招标,招聘, or project documents
- `主结论区 / 判断 / 推断`:
  - answer the load question as far as evidence allows, such as `24h连续` / `双班轮转` / `日间为主`
- `主结论区 / 结尾短字段`:
  - `缺口 / 已检索未证实`
    - unresolved conflicts in capacity or scale
    - missing load-structure specifics after actual search
  - `资料充分度`
  - `主要来源`
- `高价值补充信息区`:
  - use only when product history, legacy SKUs, old capacity lines, or adjacent process background is true and useful but not stable enough for the main thesis

#### 2. 行业定位、产业链位置与产业链地位

- `本节必须回答`:
  - `行业定位 -> 产业链位置 -> 核心客户供应链嵌入状态 -> 产业链地位`
- `主结论区 / 论点`:
  - complete the chain `行业定位 -> 产业链位置 -> 核心客户供应链嵌入状态 -> 产业链地位`
- `主结论区 / 论据` must cover:
  - fine-grained industry, not just a broad industry code
  - exact place in the chain, such as upstream raw material, midstream processing, application-layer ingredient, regional niche supplier, contract manufacturer, or downstream brand-support node
  - customer-supply-chain embedding status, stated explicitly as `直接确认进入供应链` / `高概率处于供应链体系内` / `仅应用场景重合，未确认供货关系` when clues exist
  - chain status, stated honestly
  - survivability signals from certifications, recurring procurement, customer or export signals, expansion, hiring, alliance role, or technical platform role
  - supportable quantified facts that strengthen chain analysis
- if core-customer clues exist, continue searching from the likely customer side until you can either confirm the relationship, downgrade it to probability / overlap, or mark it `已检索未证实`
- if the confirming evidence is only at `供应商组` / `供应商体系` / `关联企业口径` / `平台口径`, do not write the single research subject as `直接确认进入供应链`
- do not stop at `中游制造环节` if the evidence allows a more exact chain description
- `主结论区 / 判断 / 推断`:
  - explain why the entity survives there
  - if the company is small or niche, say that plainly instead of assigning a flattering title
- `主结论区 / 结尾短字段`:
  - `缺口 / 已检索未证实`
  - `资料充分度`
  - `主要来源`
- `高价值补充信息区`:
  - use for reviewed but non-thesis-grade market context, secondary rankings, or historical chain signals that should not disappear from the analyst hub
  - place `客户侧回查结果` here when customer-side backcheck is attempted: `已检索[客户年报/招股书/合格供应商名单/招标公告]；当前最强证据为[来源类型]；关系等级为[直接确认进入供应链 / 高概率处于供应链体系内 / 仅应用场景重合，未确认供货关系]；升级所需证据为[客户侧文件或双边文件]。`
  - when useful, keep 1-3 `核心客户供应链信号卡` in the shape `客户 / 体系 -> 关系强度 -> 证据来源 -> 未升入主结论原因`
  - when useful, keep `单源量化信号` in the shape `原始表述 -> 来源 -> 信号价值 -> 未升入主结论原因`

#### 3. 股东背景、集团布局与产业协同

- `本节必须回答`:
  - `股东背景 -> 集团业务布局 -> 研究主体所在环节 -> 协同机制 -> 经营韧性`
  - `业务协同优先：优先论证当前业务协同事实、当前产业链协同事实、当前支持能力事实；历史担保、历史融资支持、历史挂牌平台只能作为受控背景`
- `主结论区 / 论点`:
  - complete the chain `股东背景 -> 集团业务布局 -> 研究主体所在环节 -> 协同机制 -> 经营韧性`
- `主结论区 / 论据` must cover:
  - controller / parent / high-shareholding owners where public-web allows
  - group or brand clues
  - material affiliates
  - listed / filing / IPO platforms if supportable
  - the strongest supportable `更强信息载体` if one exists
  - group business lines and where the subject sits inside them
  - supportable quantified facts that strengthen the group thesis
  - when qualifying nodes exist, a short `show muscle` summary explaining why the group is materially stronger than a generic abstract brand clue
  - prioritize `当前业务协同事实` over legacy financing support when arguing current resilience
- if a group clue exists, continue searching until the public-web group map is as complete as available evidence allows, or mark the unresolved piece as `已检索未证实`
- `更强信息载体` means any of:
  - core affiliate
  - listed platform
  - IPO / HKEX filing entity
  - M&A loading platform
  - upstream / downstream affiliate that appears to have business synergy with the subject
  - a clearly stronger capital-market story than the abstract group name
- if an affiliate, platform, or capital-market carrier is promoted into `主结论区` or Mermaid, it must have:
  - one explicit bridge to the research subject
  - one source-backed quantified fact
- `主结论区 / 判断 / 推断`:
  - explain the mechanism, not just “there is synergy”
  - cost / quality / channel / order visibility / profit capture / management support / operating resilience are the right targets
  - do not let historical guarantee or former listing status stand in for current support
  - 当前业务协同缺席时直接写明，并单独判断是否存在当前支持能力；历史担保、已完成的历史融资支持、曾经挂牌平台不得进入当前支持判断。
- `主结论区 / 结尾短字段`:
  - `缺口 / 已检索未证实`
    - keep real public-web gaps visible
    - do not jump from a brand clue to a guarantee conclusion
  - `资料充分度`
  - `主要来源`
- `高价值补充信息区`:
  - use for reviewed group-level entities, capital-market carriers, or upstream / downstream affiliates that are real and valuable but not yet strong enough for主体直连结论
  - never convert this zone into direct股权证明,刚性订单证明, or信用兜底
  - keep time-anchored `历史支持事实` and `历史状态事实` here when they are true and useful background, but not sufficient for current-support conclusions
  - when useful, keep 1-3 `show muscle` mini-cards in the shape `它是谁 / 它做什么 / 最强量化事实 / 与研究主体关系标签`
- `集团实力结构图（Mermaid，可选）`:
  - generate only when:
    - the group map has at least 2 important non-subject nodes, or
    - a stronger information carrier exists, or
    - a historical bridge / loading platform / filing bridge matters for understanding the structure
  - include only nodes that satisfy `explicit bridge + quantified fact`
  - use solid lines for confirmed bridges and dashed lines for historical or not-fully-locked bridges

#### 4. 舆情动态与经营活跃度

- `本节必须回答`:
  - `当前是否仍处于活跃经营状态 + 关键活跃信号`
- `主结论区 / 论点`:
  - summarize whether the company still looks operationally active
- `主结论区 / 论据` must cover meaningful items only:
  - awards
  - expansion
  - procurement
  - export logistics
  - exhibitions
  - production updates
  - financing or filing updates
  - meaningful negative items
- `主结论区 / 判断 / 推断`
- `主结论区 / 结尾短字段`:
  - `缺口 / 已检索未证实`
  - `资料充分度`
  - `主要来源`
- `高价值补充信息区`:
  - use for reviewed but secondary activity signals that help analysts understand the operating picture without upgrading them into core thesis drivers

#### 5. 综合尽调结论

- `正面判断`
- `保留意见`
- `建议`
- do not summarize `高价值补充信息区` as if it were equal in weight to the `主结论区`
- if helpful, include `待补核事项`, but keep them factual and concise
- `正面判断` should summarize the strongest supportable positives from sections 1-4, not reintroduce generic filler

### 纯正文版

Use the exact numbered structure below. Numbering is mandatory.

1. 主营业务 + 产品矩阵 + 拳头产品 + why it is an industrial power consumer
2. 行业定位 + 产业链位置 + 核心客户供应链嵌入状态 + 产业链地位 + survivability thesis
3. 股东 / 集团背景 + 协同机制 + operating-resilience thesis
4. one reusable conclusion-led paragraph in this shape:

`综上所述，用电方在XX方面有优势：其一，……；其二，……；其三，……。`

Rules for `纯正文版`:

- write from the reviewed `工作底稿版 / 主结论区`, not from raw notes
- preserve the strongest supportable quantified facts and named entities from the draft
- preserve the exact customer-supply-chain status from section 2 when it exists; do not downgrade it into vague summary wording
- do not collapse a dense draft into generic summary
- do not append analyst-process or residual boundary language
- do not omit `拳头产品`, `产业链地位`, or material group / affiliate context if they survived review in the draft
- do not pull directly from `高价值补充信息区` unless the point has been upgraded into `主结论区`

## Branch B: 城投主体

### 工作底稿版

Use fixed numbering:

1. 区域经济与财政基础
2. 主体定位、平台重要性与职能边界
3. 核心业务与财务概况
4. 股东背景、政府支持与舆情动态
5. 综合尽调结论

For each section, use the same fixed subfields:

- `论点`
- `论据`
- `判断 / 推断`
- `缺口 / 已检索未证实`
- `资料充分度`
- `主要来源`

### 纯正文版

Use fixed numbering:

1. 区域经济 / 财政承载
2. 主体角色 / 平台重要性
3. 股东 / 政府支持逻辑
4. one reusable conclusion-led paragraph

## Recommendation Language

### 建议推进

Use only when the evidence set is coherent and major operating or credit concerns are not visible from available materials.

### 审慎推进

Use when the positive thesis exists, but material gaps remain or the evidence is mixed.

### 待补核后再判断

Use when critical facts are missing, contradictory, or blocked by unavailable evidence.
