# Stage 2a, 2b, 2.5, 3 & 4: Mechanical Audit, Adversarial Debate & Verified Synthesis Protocol

## 1. Stage 2a & 2b: Mechanical Audit (`worker-audit` on `gemini-4-hydrogen-medium`)

Delegate ALL mechanical text extraction and line-by-line diff work to `worker-audit` so `Neon XHigh` stays unpolluted by 40KB drafts and 300KB URL arrays.

- **Stage 2a Static Decomposition (`静态稽核，零开放网搜`)**: Run while Tab B crawls. Extract atomic claims from `_drafts/draft_neon.md` + `_drafts/draft_neon_urls.json` into `audit/claim_ledger.md` with **zero open-web search** (narrow exception: user-attached local files or closed paid terminals such as `gildata_standard_tool`).
  - Ledger Schema: `ClaimID | Category | Atomic Claim | Draft A Citation & URL Grade | Draft B Match & URL Grade | Stage 3 Action | Final Verdict | Verified Primary Source (Title / Issuer / Date / Direct URL)`
  - Categories: `NUM`, `DATE`, `RULE`, `ENTITY`, `LOGIC`.
  - URL Grades: `A-DIRECT` (authoritative primary direct URL), `B-SECONDARY` (Tier-1 news direct URL), `C-NOISY` (self-media/forum/SEO), `D-DOMAIN` (bare homepage/domain), `E-REDIRECT` (opaque redirect shell), `F-NONE` (no URL).
- **Stage 2b Mechanical Reconciliation (`audit/mechanical_diff.md`)**: Once host `wc -c` confirms `_drafts/draft_dr.md` (or `_drafts/draft_dr_local.md` under human-initiated degradation) > 500 bytes, `worker-audit` reconciles Draft B claims and anchors against `claim_ledger.md`, grouping differences into `CANDIDATE_VERIFIED`, `CONFLICT`, `URL_DEFICIT`, and `MATH_CHECK`, and posts a **`<= 30`-line executive digest** (thesis, core claims, explicit uncertainties, counts of `CONFLICT` & `URL_DEFICIT`) plus file paths.
- **Local Multi-Worker Deep-Crawl Fallback (`degraded_mode: true (human-initiated)`)**: When the user explicitly invokes `主动降级` because Gemini Deep Research is unavailable or aborted, split `prompts/prompt_dr.md`'s 3 - 6 MECE dimensions across 3 parallel `worker-fetch` (`gemini-4-hydrogen-medium`) workers using `tavily_search`, `tavily_extract`, and `search_web` (bilingual where applicable). Consolidate verified snippets and direct URLs into `_drafts/draft_dr_local.md` and `_drafts/draft_dr_urls.json` so `worker-audit` feeds full dual-channel coverage into **Stage 2.5 (`Neon High` adversarial debate)** without losing Stage 2.5's second-order discovery power; disclose `degraded_mode: true (human-initiated; local multi-worker deep-crawl fallback)` at the top of `output/final_report.md` and `output/audit_diff_log.md`.

## 2. Stage 2.5: Parallel Adversarial Deepening Debate (`2 × gemini-4-neon-high`)

Because external information approaches infinity and initial dual drafts anchor thinking, run **1 parallel round** of adversarial critique BEFORE Stage 3 unified supplementation so critiques convert directly into search work-orders.

- **Inputs Given to Both Critics**: Only the `<= 30`-line executive digest, `prompts/intent_brief.md`, and `audit/mechanical_diff.md` (preserving clean context).
- **Critic 1 (`critic-adversary`, `gemini-4-neon-high`) -> `audit/debate_briefs/adversary.md`**:
  - **Bidirectional Pressure-Test**:
    1. Attack the core consensus/thesis from the opposite side (strongest disconfirming mechanism or overlooked turnaround path);
    2. Attack every pillar both drafts dismissed as `safe`, `settled`, or `low-risk` (hidden tail risks, outdated rules, unexamined counterparties, undisclosed conflicts of interest).
- **Critic 2 (`critic-method`, `gemini-4-neon-high`) -> `audit/debate_briefs/method.md`**:
  - **Methodology, Blind-Spot & False-Precision Audit**:
    1. Check for missing external empirical base rates / historical comparable cohorts;
    2. Check for unqueried revealed-preference signals matched to the topic (e.g., secondary market / bond / credit / prediction pricing for traded assets; procurement contracts, LDA lobbying disclosures, capex shifts, court injunctions, or personnel changes for policy/tech battles);
    3. Check for unverified 12-month rule/regime changes, second-order threshold cliffs, Catch-22 dilemmas, unused closed/structured tools (e.g., `gildata_standard_tool`), and subjective numbers masquerading as decimals.
- **Strict Deliverable Contract for Both Critics** (zero vague prose allowed):
  ```markdown
  | OrderID | Target Weakness | Falsification / Deepening Hypothesis | Decision Impact (>=5pp or Pillar Flip) | Exact Retrieval Query or Data Tool |
  | :--- | :--- | :--- | :--- | :--- |
  ```
- **Orchestrator (`gemini-4-neon-xhigh`) Arbitration (`audit/diff_and_targets.md`)**:
  - Rank all items across `mechanical_diff.md` and `debate_briefs/` strictly by materiality.
  - Allocate **约 70% of Stage 3 retrieval budget** to Stage 2.5 second-order deepening work-orders and **约 30%** to P0 draft conflicts and primary URL repairs. Explicitly tag low-impact surface typos `LOW_IMPACT_SKIP` (quick fix or omit without multi-hop rabbit holes).

## 3. Stage 3: Consolidated Supplementation (`统一补源`) & Math Checks

Execute **once as a consolidated batch** via `worker-fetch` (`gemini-4-hydrogen-medium`; shard `1` - `3` via `tasks` when `>= 6` targets) strictly against `audit/diff_and_targets.md`:
1. **Tool Priority**: Closed structured MCP (`gildata_standard_tool`, etc.) -> targeted primary-domain web retrieval (`tavily_search` / `tavily_extract` / `search_web`) -> `ego-browser` for JS-rendered portals.
2. **Structured Evidence Card (`audit/supplements/<target_id>.md`)**:
   ```text
   ClaimID | Verdict | Exact Verbatim Quote (<= 60 chars) | Title | Issuer | PubDate (YYYY-MM-DD) | Direct Clickable URL (verified non-homepage)
   ```
   Negative conclusions (`未见` / `不存在`) MUST record queries run, portals covered, cutoff window, and image-layer inspection for scanned PDFs.
3. **URL Cleanup & Arithmetic Script**: Resolve every `E-REDIRECT` link; forbid `D-DOMAIN` links. When the task involves financial, threshold, or probability calculations, run Python `audit/supplements/verify_calc.py` saving stdout to `audit/supplements/verify_calc_out.txt` (asserting branch sums `== 1.0`).
4. **Final Verdict Adjudication (`audit/claim_ledger.md`)**: Mark every item `VERIFIED`, `CORRECTED`, `SUPPLEMENTED`, `DROPPED`, or `UNVERIFIED` (`[未查实]` + scope).

## 4. Stage 4: Synthesis, Anti-False-Precision Gate, Visualization & Trailing Appendices

### Anti-False-Precision Gate（反伪精确门禁：设计与稽核双锁定）
- **Quantitative / Probabilistic Topics**: Tag EVERY model input `[实证统计]` (large-sample empirical base rate), `[市场隐含]` (derived from traded prices/yields/odds), or `[主观推断]` (analyst judgment). Whenever headline conclusions rely on `[主观推断]` parameters, **forbid 2-decimal point estimates** in executive headlines/summary tables; present **5% step coarse ranges** (e.g., `70% 至 85%`) alongside external empirical/market anchors (exact Python decimals remain solely in `verify_calc_out.txt` for arithmetic audit). Include a mandatory **`《模型输入来源与敏感性边界表》`**.
- **Qualitative / Power-Politics / Policy Topics**: Never force artificial percentages; replace numerical tables with a mandatory **`《核心推断依据与证据层级表》`** tagging key causal claims `[公开实证]` / `[多源交叉]` / `[分析推演]` alongside key counter-evidence.

### Dual-Layer Timeline Visualization Rule
Whenever a section covers `>= 4` chronological milestones or cross-jurisdiction / multi-actor causal chains:
1. Render a compact **Mermaid swimlane flowchart (`flowchart LR` with `subgraph` lanes)** showing 6 - 8 inflection points and causal blockers (avoiding brackets/HTML tags inside unquoted labels);
2. Pair with a clean **4-column Milestone Table** (`日期 | 主体/法域 | 关键事件与案号/文号 | 对核心结论的边际影响`), keeping prose synthesis to 3 - 5 sharp sentences.

### Mandatory Trailing Chapters in `output/final_report.md`
Every `final_report.md` MUST conclude with these two explicit top-level chapters before completion:
1. **`## 参考文献与权威信源全索引`**: Grouped cleanly by source tier (1. 主体公告与官方披露；2. 监管规则、司法裁决与政府公报；3. 市场数据、评级报告与权威媒体)，columns `编号 | 文件标题 | 发布机构 | 发布日期 | 直达 URL | 对应主张 ID`.
2. **`## 研究底稿与稽核追踪索引`**: Summary audit table (Draft A vs B vs Final coverage, Stage 2.5 deepening breakthroughs, major corrections, calc exit status) plus clickable `file://` links to `audit/claim_ledger.md`, `output/audit_diff_log.md`, `audit/debate_briefs/{adversary.md, method.md}`, `audit/supplements/verify_calc.py` (when created), `_drafts/draft_neon.md`, and `_drafts/draft_dr.md`.

### Automated Stage 4 Exit-Gate Check & Audit Diff Log (`output/audit_diff_log.md`)
Before browser teardown, run a quick Python validator on `output/final_report.md` confirming: (a) both trailing chapters (`参考文献` & `研究底稿`) exist; (b) zero `vertexaisearch.cloud.google.com` or `google.com/url` redirects and zero homepage-only URLs; (c) zero contrastive negation inversions or tilde characters; (d) presence of `模型输入来源` / `核心推断依据` table.

Required `output/audit_diff_log.md` sections:
1. **运行元数据** (subject, cutoff date, `prompt_mode`, `degraded_mode`, `tab_a` model, `tab_b_model_actual` & `tab_b_model_fallback` trail)
2. **覆盖度与 URL 质量对比表** (Draft A vs Draft B vs Verified Ledger)
3. **Stage 2.5 对抗质询新增二阶发现** (how `critic-adversary` & `critic-method` expanded beyond both drafts)
4. **重大事实纠偏表** (`ClaimID | 初稿 A | 初稿 B | 定稿口径 | 直达一手来源`)
5. **剔除声明 (`DROPPED`) 与计算复核 / `[未查实]` 披露**

Enforce conclusion-first affirmative prose throughout (forbid contrastive "not X, rather Y" inversions, forbid tilde ranges, omit pleasantries, summary prefixes, and trailing service offers).
