# Inference Rules

Use this file before converting raw evidence into sponsor-style judgments.

## Core Discipline

- `事实` is what the source directly states.
- `推断` is a limited commercial conclusion that follows from multiple facts.
- `缺口` is anything that cannot be supported well enough.
- `已检索未证实` means the line of inquiry was actually searched but could not be supported strongly enough.
- a historical true fact without a time anchor can become a false current impression.
- support claims about listing status, guarantees,资质, and platform identity must preserve time when current validity is not established.

Never let a useful hypothesis turn into a fake fact.

## Analyst-Facing Density Rules

These rules apply to `工作底稿版`.

- If supportable quantified facts exist and strengthen the thesis, include them.
- If a section has only generic prose after research, it is not done yet.
- Complete these chains explicitly:
  - `主营业务 -> 产品矩阵 -> 拳头产品`
  - `行业定位 -> 产业链位置 -> 产业链地位`
  - `股东背景 -> 集团布局 -> 主体所在环节 -> 协同机制 -> 经营韧性`
- If the company is weak, small, niche, or regional, say that plainly. Honest low status is better than flattering vagueness.
- A draft fails the density gate if any section could be replaced by “正确的废话” without losing information.
- Put supportable quantified facts inside the section that they support. Do not hide most numbers in a closing paragraph.
- If section 2 or section 3 contains only one-step labels such as `中游制造环节` or `股东背景较强`, the chain is incomplete.

## Safe Wording

These phrases are for analyst-facing `工作底稿版` only. Do not use them in `纯正文版`.

Prefer:

- `可推断`
- `侧面反映`
- `一定程度上说明`
- `从公开信息看`
- `现有资料显示`
- `资料暂不足以判断`

Avoid:

- `必然`
- `确定`
- `刚性支持`
- `不会出问题`
- `行业龙头`
- `核心供应商`

unless direct evidence truly supports those claims.

## Direct-Use Final Prose

For `纯正文版`:

- write only supportable conclusions the user can paste directly into a memo or cell
- write from the reviewed `工作底稿版`, not from raw browsing notes
- keep the strongest supportable positive thesis
- preserve the strongest surviving product facts, flagship product, chain status, and group / affiliate facts from the draft
- if a point is not hard enough for direct use, omit it or move it into one short factual `待补核事项`
- do not rewrite mixed-signal analyst caveats into softened final prose such as `需要把握的边界在于...但暂不足以外推为...`
- if current-name / former-name continuity is unresolved, stop final prose generation and ask for bridge evidence instead of writing around the gap
- do not write self-referential report language such as `第一、第二部分可以支持...`, `上述内容表明...`, or `基于前文判断...`
- do not ask the user to补电费单、客户、订单或产能利用率; either search public-web for those facts or leave them out

## Common Signals and What They Can Support

### 招聘信息

Can support:

- the business is still operating
- there may be ongoing production demand or expansion
- some岗位结构 can hint at factory, sales, quality, engineering, or maintenance intensity

Cannot support by itself:

- revenue growth
- large order wins
- strong profitability

### 扩产 / 投产 / 设备更新

Can support:

- capacity ambition
- production continuity
- management willingness to invest

Cannot support by itself:

- actual demand realization
- utilization rate
- future cash flow certainty

### 母公司 / 集团产业布局

Can support:

- strategic relevance of the subject
- potential upstream / downstream coordination
- stronger resilience than a standalone micro-enterprise

Cannot support by itself:

- formal guarantee
- direct bailout obligation
- guaranteed internal orders

### 政府认定 / 资质 / 专精特新

Can support:

- some degree of manufacturing capability, compliance, or niche specialization
- external recognition

Cannot support by itself:

- current order visibility
- financial strength

### 新闻 / 园区报道 / 展会消息

Can support:

- visibility
- plant activity
- public-facing project progress

Cannot support by itself:

- audited performance
- contract scale unless clearly disclosed

## Negative or Mixed Signals

This section is for analyst-facing `工作底稿版` only. Do not copy these mixed-signal caveats into `纯正文版`.

Examples:

- `公开资料较少，说明该公司并非高曝光主体，需更多依赖用户提供材料与线下核查。`
- `虽未见明确负面经营信号，但现有公开资料对订单、客户集中度和盈利能力的覆盖仍有限。`
- `集团背景对其形成一定背书，但是否存在稳定内部订单，公开资料尚不足以完全确认。`

For `纯正文版`, the handling rule is simpler:

- keep only the strongest supportable positive thesis
- delete weak shareholder / order / support angles instead of adding a residual boundary sentence
- use one short factual `待补核事项` only when omission would hide a material factual gap

## “No Data” Is a Valid Output

When a required line of inquiry produces no usable support, write it explicitly:

- `根据现有公开资料及提供素材，暂无法评估该项内容。`
- `该项已检索未证实。`

Do not fill the gap with plausible-sounding industry common sense.
