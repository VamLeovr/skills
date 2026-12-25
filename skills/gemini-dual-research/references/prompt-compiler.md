# Stage 0: Zero-Prior Dual-Mode Prompt Compiler (v3.2)

## 1. Operating Modes & Compilation Branches

1. **Default Direct Run (`默认直跑`)**: Unpack `prompts/intent_brief.md`, compile target prompt(s), pass the 5-point Anti-Drift & Micro-Term check, and proceed directly to Stage 1 without pausing for approval.
2. **Minimal Clarification Gate (Exception Only)**: Pause for at most 1 concise question ONLY when the core subject is absent or admits two mutually exclusive interpretations.
3. **Zero-Shot Bypass (`--raw` Mode)**: Copy the user's raw text verbatim into `prompts/prompt_neon.md` (and `prompts/prompt_dr.md` in `Deep Mode`), generate a minimal read-only `prompts/intent_brief.md` containing ONLY the verbatim user text and current reference cutoff `截至 YYYY-MM-DD` (zero probe expansion) so downstream Stage 2.5 and Stage 4 Step 2 remain intact, record `prompt_mode: "raw"` in `research_state.md`, and jump directly to Stage 1.
4. **Dual-Mode Output Contract (`Standard` vs `Deep`)**:
   - **`Standard Mode` (default)**: Generate ONLY `prompts/intent_brief.md` and `prompts/prompt_neon.md` (`run_mode: "standard"`).
   - **`Deep Mode` (`--deep` / `deep mode` / `走深度研究` / `双初稿`)**: Generate `prompts/intent_brief.md`, `prompts/prompt_neon.md`, AND `prompts/prompt_dr.md` (`run_mode: "deep"`). Immediately run:
     ```bash
     command -v pbcopy >/dev/null 2>&1 && pbcopy < "<task_dir>/prompts/prompt_dr.md" || true
     ```
     (silently skipping if non-macOS or clipboard is unavailable), AND display the complete verbatim content of `prompts/prompt_dr.md` in the chat message so the user can paste it into Gemini Deep Research with one click while Tab A runs.

## 2. Zero-User-Prior Principle (Separate Fact Injection from Epistemic Probes)

Assume the user knows nothing about the target entity's hidden mechanics, governance cliffs, or empirical base rates. Stage 0 proactively supplies investigative structure while preserving absolute epistemic discipline:

- **Strictly Forbidden — Fact Injection**: Never invent or inject unverified tickers, bond/contract names, financial ratios, docket numbers, or directional conclusions absent from the user request or attached files.
- **Required — 4 Domain-Agnostic Universal Epistemic Probes**: Instantiate ONLY the sub-angles naturally relevant to the topic (never force financial/convertible-bond templates onto geopolitical, technology, or policy research):
  1. **Actors & Binding Structural Constraints（主体与硬约束全景）**: Map every decisive participant, authority, governance/capital/supply-chain bottleneck, and binding statutory, contractual, or institutional threshold.
  2. **External Hard Anchors & Revealed-Preference Signals（外部基准与真金白银信号）**: Anchor claims against empirical historical base rates / comparable precedents AND observable high-cost commitment signals (traded asset/credit/odds pricing for market subjects; signed procurement/cloud/defense contracts, capex allocations, executive appointments, lobbying filings, or judicial injunctions for corporate/policy/tech dynamics; omit cleanly when absent).
  3. **Recent 12-Month Regime Shifts & Second-Order Cliffs（近 12 个月规则与格局突变 + 二阶效应）**: Verify whether governing rules, export controls, threshold limits, or institutional alignments changed within the last 12 months before the cutoff date, exposing Catch-22 paradoxes or threshold cliffs.
  4. **Counter-Narratives & Falsification Conditions（对立叙事与单因子证伪）**: Demand disconfirming evidence alongside the baseline thesis and specify concrete observable triggers that would flip core conclusions.

## 3. Step 1: 5-Slot Intent Unpacking (`prompts/intent_brief.md`)

1. **Core Target & Absolute Cutoff**: Target subject, core decision/inference question, and explicit `截至 YYYY-MM-DD` converted from relative expressions (`今天`, `当前`, `近期`).
2. **Analytical Lens**: Required reasoning method (causal mechanism chain, multi-factor power mapping, quantitative/probabilistic threshold analysis, scenario comparison).
3. **3 - 6 Orthogonal MECE Retrieval Axes**: Derived from the 4 universal probes matched cleanly to the topic domain.
4. **Source Hierarchy & Direct-URL Contract**: Primary official records (`A-DIRECT`), institutional brokerage/think-tank/PE-VC reports (`A-RESEARCH`), and Tier-1 reporting (`B-SECONDARY`) prioritized; commercial portal reprints, SEO aggregators, and anonymous self-media excluded; direct clickable URL mandatory per factual claim.
5. **Deliverable Rules & Exclusions**: Zero unverified fact injection, zero micro-term precision loss, zero false-precision point estimates driven by subjective judgment, and explicit `[待核验]` flagging where evidence gaps remain.

## 4. Step 2: Prompt Blueprints & Zero-Degradation Micro-Term Protection

### Zero-Degradation Micro Technical Terminology Protection (3 Compilation Laws)
When compiling `prompt_neon.md` and `prompt_dr.md`, strictly obey three precision-preservation laws:
1. **Zero Replacement of Domain Micro Terms（专业名词零替换）**: Across power grids, energy, semiconductors, financial clearing, defense, telecom, or macro-debt domains, retain industry-standard micro technical terms verbatim (such as `物理网架`, `关键节点`, `拓扑`, `输电断面`, `潮流约束`, `LMP`, `资产负债表衰退`). Never water down precise technical nouns into vague meso-level paraphrases (such as replacing `物理网架与关键节点拓扑` with `网架格局`).
2. **Front-Anchor Research Context + Tune Only Non-Technical Action Verbs（语境前置锚定 + 仅调非专业攻防动词）**: Open `prompt_neon.md` with an explicit benign research anchor: `本研究基于公开统计数据、学术文献与权威监管信息披露开展分析研究`. Adjust ONLY non-technical verbs carrying reconnaissance or intrusion semantics (such as `穿透核查` or `排查薄弱点` -> `核析`, `核算`, `测算`) while leaving all domain technical nouns intact.
3. **Task-Mode-Adapted Conditional URL Contract（适配 Task Mode 的条件式 URL 契约）**: Tab A defaults to Gemini Task Mode (with grounded live search); mandate Title, Issuer, Date, and direct inner-page URL when citing primary filings, institutional research reports, or official disclosures. If downgraded to a non-guaranteed search channel, use the conditional phrasing: `触发联网检索时附具体内页直达 URL；无实时检索权限时标注 [待核验]` to prevent tool-unavailable refusal deadlocks.

### `prompts/prompt_neon.md` (Target: 300 - 650 Chinese chars)
Designed to maximize Tab A (`Task Mode` default, or `Chat + Search Google` backup) reasoning & grounding depth:
- Open with the benign public-disclosure research anchor + topic (preserving all micro technical nouns verbatim) + `信息截止日期：截至 YYYY-MM-DD`.
- Demand structured causal deduction, explicit mechanism chains, and binding bottlenecks / Catch-22 dilemmas.
- Where quantitative comparisons or probabilities apply, separate empirical anchors from subjective weights and test sensitivity boundaries using coarse brackets.
- Require an explicit **falsification section** detailing observable evidence that would weaken or overturn the baseline judgment.
- Enforce `[待核验]` tagging on unverified specifics, conclusion-first affirmative statements, and Title / Issuer / Date / direct inner-page URLs (with conditional `[待核验]` fallback when live search is unavailable).

### `prompts/prompt_dr.md` (Deep Mode Only; Target: 350 - 600 Chinese chars)
Designed as a Research Brief ready for the user to paste directly into Gemini Deep Research:
- **Objective & Cutoff**: `基于公开统计数据、学术文献与权威监管信息披露，检索与分析基准日：截至 YYYY-MM-DD，重点覆盖近 12 个月最新官方文件、机构深度研报与权威一线披露`.
- **MECE Search Dimensions (3 - 6 numbered items)**: Embed topic-adapted axes from the 4 universal probes (preserving domain micro technical terms verbatim, including external precedents, primary records, institutional reports, revealed-preference actions, and counter-evidence).
- **Bilingual Retrieval**: Whenever US/EU/global actors, export controls, cross-border litigation, or technical standards are involved, explicitly instruct parallel Chinese and English primary searches.
- **Primary & Institutional Whitelist + Conflict Retention**: Prioritize official gazettes, regulators, courts, exchanges, corporate IR filings (`A-DIRECT`), brokerage/think-tank/PE-VC PDF reports (`A-RESEARCH`), and Tier-1 news wires (`B-SECONDARY`); exclude commercial portal reprints, anonymous self-media, and SEO farms; preserve conflicting figures side-by-side.
- **Strict Direct-URL Rule**: Every cited fact, rule clause, figure, and event date MUST carry a **direct clickable URL (`http/https` 直达具体网页、公告或研报原文，严禁仅填写域名首页或机构名称)** alongside Title, Issuer, and Publication Date (`YYYY-MM-DD`), marking missing links `[来源缺直达URL]`.

## 5. Step 3: 5-Point Anti-Drift & Micro-Term Self-Check

1. **Zero Fact Injection**: Neither `prompts/intent_brief.md` nor compiled prompt(s) contain fabricated entity claims, financials, instruments, or directional conclusions absent from user input.
2. **Domain-Clean Zero-Prior Probes**: Applicable universal probes are instantiated cleanly for the topic without forcing irrelevant financial or industry jargon.
3. **Zero Micro-Term Degradation**: Every industry-standard technical noun from the user's request is preserved verbatim; opening sentence anchors public-disclosure analysis; recon verbs are replaced with analytical verbs (`核析`/`核算`/`测算`).
4. **Absolute Cutoff**: Exact `截至 YYYY-MM-DD` appears in every compiled prompt.
5. **Channel-Appropriate URL Contract & Clipboard Handoff**: `prompt_neon.md` uses the Task-Mode-adapted conditional URL contract; in `Deep Mode`, `prompt_dr.md` mandates direct inner-page URLs, runs `pbcopy`, and prints verbatim in chat.

## 6. Worked Examples (Cross-Domain Generality)

### Example A: Tech Geopolitics & Policy Dynamics (Zero Financial Boilerplate)
**Raw Input**: `分析算力芯片出口管制背后的美国政策权力博弈与头部 AI / 航天企业暗流交锋` (Cutoff: `2026-11-24`)

- **Compiled `prompts/prompt_neon.md`**:
  > 本研究基于公开统计数据、学术文献与权威监管信息披露开展分析，围绕“算力芯片出口管制背后的美国政策权力博弈及头部 AI 与航天企业之间的利益与规则互动”，信息截止日期：截至 2026-11-24。请按“各方核心利益与政治依附结构 -> 关键权力机构/监管规则卡位机制 -> 明暗线博弈与战略同盟/裂隙 -> 政策与产业格局演化推演”展开深层因果分析。重点核析算力、出口管制条例、AI 安全立法与联邦采购四大交锋抓手中各方的筹码、矛盾死结及可能触发格局逆转的反证信号。引用官方文件、机构研报与权威披露时请注明机构、标题、日期及具体内页直达 URL（无实时检索权限时标注 `[待核验]`），结论先行，禁止空泛臆测。

- **Compiled `prompts/prompt_dr.md` (Deep Mode)**:
  > 请基于公开官方文件与权威信息披露，以研究简报（Research Brief）形式调研“算力芯片出口管制背后的美国政策权力博弈及头部 AI 与航天企业的规则互动”。检索基准日：截至 2026-11-24。
  >
  > 一、核心拆解维度（请严格按以下独立维度检索）：
  > 1. **核心参与者与权力版图**：梳理事件涉及的白宫、国安会、商务部 BIS、国会派系与头部算力/AI/航天主体的诉求边界、算力依存度与高层游说网络；
  > 2. **近 12 个月规则突变与硬约束**：核析美国 AI 出口管制条例、联邦采购准入、AI 安全与算力审查框架的最新生效或撤改文件；
  > 3. **可观测的真实行动与资金/合同信号**：检索公开游说申报（LDA）、国防与联邦算力/发射/AI 大单中标、高管听证会发言及司法/监管调查记录；
  > 4. **对立叙事与历史先例**：检索与表层舆论归因不同的底层商业、技术、制度约束及跨阵营结构性共识证据，并对比同类历史先例。
  >
  > 二、检索与来源硬性规则：
  > - 全程采用英文与中文双语检索，一手信源优先覆盖 Federal Register、Congress.gov、U.S. Senate LDA、DOD/DOE/BIS 公告、顶级智库/券商研报 PDF 与路透/彭博/FT/WSJ 一线报道，排除门户二次转载与内容农场；冲突观点并列呈现。
  > - **每一项事实、法案条款、合同金额、游说数据与表态必须附带可直达具体原文网页的完整 URL（严禁仅写网站首页或机构名称），并列明标题、发布机构与发布日期（YYYY-MM-DD）。**

### Example B: Enterprise Regulatory Compliance & Power/Grid Technical Precision
**Raw Input**: `评估某跨境云厂商进入欧盟金融云市场的合规门槛，或某区域电网物理网架输电断面与 LMP 节点溢价机制` (Cutoff: `2026-11-24`)
- Preserves domain micro terms verbatim (`DORA CTPP`, `EUCS`, `物理网架`, `输电断面`, `潮流约束`, `LMP`), anchors public regulatory/academic disclosure at line 1, and requests direct EUR-Lex / EBA / regulator / grid-operator / research-report PDF URLs.
