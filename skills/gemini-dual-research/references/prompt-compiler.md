# Stage 0: Zero-Prior Dual-Target Prompt Compiler

## Operating Modes

1. **Default Direct Run (`默认直跑`)**: Unpack `prompts/intent_brief.md`, compile `prompts/prompt_neon.md` and `prompts/prompt_dr.md`, verify Anti-Drift checks, and enter Stage 1 directly without waiting for confirmation.
2. **Minimal Clarification Gate (Exception Only)**: Pause for at most 1 concise question ONLY when the core subject is absent or two mutually exclusive interpretations exist.
3. **Zero-Shot Bypass (`--raw` Mode)**: Copy the user's prompt verbatim into `prompts/prompt_neon.md` and `prompts/prompt_dr.md`, record `prompt_mode: "raw"` in `research_state.md`, and jump directly to Stage 1 without reformatting or adding cutoff anchors.

## Zero-User-Prior Principle (Separate Fact Injection from Methodological Probes)

Assume the reader/user knows **nothing** about the target entity, power structure, hidden mechanisms, or empirical base rates behind the question. Because the external information space approaches infinity and a passive reader cannot ask for critical angles they do not yet know exist, Stage 0 must proactively supply investigative structure **without inventing facts**:

- **Strictly Forbidden — Fact Injection**: Never inject unverified company tickers, bond/contract names, financial ratios, court case numbers, or directional conclusions absent from the user request or attached files.
- **Required — 4 Domain-Agnostic Universal Epistemic Probes**: Instantiate ONLY the sub-angles naturally relevant to the user's subject (never force financial/convertible-bond templates onto geopolitical, technology, or policy research):
  1. **Actors & Binding Structural Constraints（主体与硬约束全景）**: Map every decisive participant, authority, governance/capital/supply-chain bottleneck, and binding statutory, contractual, or institutional threshold.
  2. **External Hard Anchors & Revealed-Preference Signals（外部基准与真金白银信号）**: Where applicable, anchor claims against empirical historical base rates / comparable precedents AND observable high-cost commitment signals (traded asset/credit/odds pricing for market subjects; signed procurement/cloud/defense contracts, capex allocations, executive appointments, lobbying filings, or judicial injunctions for corporate/policy/tech power struggles; omit cleanly when absent).
  3. **Recent 12-Month Regime Shifts & Second-Order Cliffs（近 12 个月规则与格局突变 + 二阶效应）**: Verify whether governing rules, export controls, threshold limits, or power alignments changed within the last 12 months before the cutoff date, and expose hidden Catch-22 paradoxes or threshold cliffs.
  4. **Counter-Narratives & Falsification Conditions（对立叙事与单因子证伪）**: Demand disconfirming evidence alongside the main thesis and identify concrete observable triggers that would flip conclusions.

## Step 1: 5-Slot Intent Unpacking (`prompts/intent_brief.md`)

1. **Core Target & Absolute Cutoff**: Target subject, core decision/inference question, and explicit `截至 YYYY-MM-DD` converted from relative expressions (`今天`, `当前`, `近期`).
2. **Analytical Lens**: Required reasoning method (causal mechanism chain, multi-factor power mapping, quantitative/probabilistic threshold analysis, scenario comparison).
3. **3 - 6 Orthogonal MECE Retrieval Axes**: Derived from the 4 universal probes matched naturally to the topic domain.
4. **Source Hierarchy & Direct-URL Contract**: Primary official records & Tier-1 reporting prioritized; noisy SEO/self-media excluded; direct clickable URL mandatory per factual claim.
5. **Deliverable Rules & Exclusions**: Zero unverified fact injection, zero false-precision point estimates driven by subjective guesses, and explicit `[待核验]` flagging where evidence gaps remain.

## Step 2: Prompt Blueprints

### `prompts/prompt_neon.md` (Target: 200 - 400 Chinese chars)
Designed to maximize Tab A (`Neon High`) reasoning depth rather than dumping long search lists:
- State topic + `信息截止日期：截至 YYYY-MM-DD`.
- Demand structured causal deduction, explicit mechanism chains, and binding bottlenecks / Catch-22 dilemmas.
- Where quantitative comparison or probabilities apply, distinguish empirical anchors from subjective weights and explicitly test sensitivity boundaries (using coarse brackets when inputs are judgment-based).
- Require an explicit **falsification section**: what observable evidence would weaken or overturn the baseline judgment.
- Enforce tagging uncertain details `[待核验]`, conclusion first, direct affirmative statements, with source titles/dates/URLs where cited.

### `prompts/prompt_dr.md` (Target: 350 - 600 Chinese chars)
Designed as a Research Brief anchoring Deep Research's Research Plan and wide crawl:
- **Objective & Cutoff**: `检索与分析基准日：截至 YYYY-MM-DD，重点覆盖近 12 个月最新官方文件、规则变动与权威一线披露`.
- **MECE Search Dimensions (3 - 6 numbered items)**: Directly embed the topic-adapted axes from the 4 universal epistemic probes (including external precedents/comparable outcomes, primary records, observable revealed-preference actions, and counter-evidence).
- **Bilingual Retrieval**: Whenever US/EU/global actors, export rules, cross-border litigation, or technical standards are involved, explicitly instruct parallel Chinese and English primary searches.
- **Primary Whitelist & Conflict Retention**: Prioritize official gazettes, regulators, courts, exchanges, congressional/procurement databases, corporate IR filings, peer-reviewed reports, and Tier-1 news wires (Reuters, Bloomberg, FT, WSJ, Caixin, Xinhua); exclude anonymous self-media/SEO aggregators; preserve conflicting figures/interpretations side-by-side.
- **Strict Direct-URL Rule**: Every cited fact, rule clause, figure, and event date MUST carry a **direct clickable URL (`http/https` 直达具体网页或公告原文，严禁仅填写域名首页或机构名称)** alongside Title, Issuer, and Publication Date (`YYYY-MM-DD`), marking missing direct links `[来源缺直达URL]`.

## Step 3: 4-Point Anti-Drift Self-Check

1. **Zero Fact Injection**: Neither prompt contains fabricated entity claims, financials, instruments, or directional conclusions absent from user input.
2. **Domain-Clean Zero-Prior Probes**: Applicable universal probes are instantiated cleanly for the topic without forcing irrelevant financial or industry jargon.
3. **Absolute Cutoff**: Exact `截至 YYYY-MM-DD` appears in both prompts.
4. **Direct Clickable URLs**: `prompt_dr.md` explicitly mandates direct webpage URLs + title + issuer + date and forbids bare domain links.

## Worked Examples (Cross-Domain Generality)

### Example A: Tech Geopolitics & Power Struggle (Zero Financial Boilerplate)
**Raw Input**: `分析英伟达事件背后的美国政治权力斗争格局与 Anthropic、SpaceX 等水下暗流的交锋` (Cutoff: `2026-11-24`)

- **Compiled `prompts/prompt_neon.md` (242 chars)**:
  > 围绕“英伟达相关事件背后的美国政治权力斗争格局，以及与 Anthropic、SpaceX 等主体之间水下利益与规则博弈”，信息截止日期：截至 2026-11-24。请穿透表层新闻，按“各方核心利益与政治依附结构 -> 关键权力机构/监管规则卡位机制 -> 明暗线博弈与战略同盟/裂隙 -> 政策与产业格局演化推演”展开深层因果分析。重点拆解算力/出口管制/AI 安全立法/政府采购四大交锋抓手中各方的筹码、矛盾死结及可能触发格局逆转的反证信号。未核实的具体法案条款、会议细节或人事变动请标注 `[待核验]`，结论先行，禁止空泛臆测。

- **Compiled `prompts/prompt_dr.md` (438 chars)**:
  > 请以研究简报（Research Brief）形式调研“英伟达事件背后的美国政治权力斗争格局与 Anthropic、SpaceX 等相关方的利益与规则博弈”。检索基准日：截至 2026-11-24。
  >
  > 一、核心拆解维度（请严格按以下独立维度检索）：
  > 1. **核心参与者与权力版图**：梳理事件涉及的白宫/国安会/商务部 BIS/国会派系、英伟达、Anthropic、SpaceX/xAI 等主体的诉求边界、算力依存度与高层游说网络；
  > 2. **近 12 个月规则突变与硬约束**：核查美国 AI 出口管制条例、联邦采购准入、AI 安全与算力审查框架的最新生效或撤改文件；
  > 3. **可观测的真实行动与“水下”资金/合同信号**：检索公开游说申报（LDA）、国防与联邦算力/发射/AI 大单中标、高管听证会发言、公开论战及司法/监管调查记录；
  > 4. **对立叙事与历史先例**：检索与主流阴谋/派系叙事相反的商业技术解释或反证声明，并对比美国科技政策史上同类巨头游说改变监管规则的先例。
  >
  > 二、检索与来源硬性规则：
  > - 全程采用英文+中文双语检索，一手信源优先覆盖 Federal Register、Congress.gov、U.S. Senate LDA、DOD/DOE/BIS 公告、公司官方博客与路透/彭博/FT/WSJ 一线报道，排除无署名的阴谋论自媒体；冲突观点并列呈现。
  > - **每一项事实、法案条款、合同金额、游说数据与表态必须附带可直达具体原文网页的完整 URL（严禁仅写网站首页或机构名称），并列明标题、发布机构与发布日期（YYYY-MM-DD）。**

### Example B: Enterprise Regulatory Compliance & Exit Risk
**Raw Input**: `评估某跨境云厂商进入欧盟金融云市场的合规门槛与落地障碍` (Cutoff: `2026-11-24`)
- Activates Universal Probe 1 (EU DORA CTPP / GDPR / NIS2 statutory barriers), Probe 2 (historical precedents of non-EU cloud sovereign-JV / Ring-fencing deals), Probe 3 (recent 12-month EUCS certification draft updates & Catch-22 between local data-residency vs cross-border ops), Probe 4 (exemptions/licensing shortcuts that accelerate entry) — again citing direct EUR-Lex / EBA / ESMA / ENISA URLs.
