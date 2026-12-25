# Stages 2, 2.5, 3 & 4: Pre-Wash, Neon XHigh Debate, Institutional Sourcing & Causal Synthesis (v3.2)

## 1. Stage 2: Zero-Token 6-Tier URL Pre-Wash & Single-Pass Mechanical Audit

### Step 2.1: Local Pre-Wash (`scripts/prep_audit.py`)
Main Brain executes locally before spawning any audit worker (under `gemini_app`, prefix `PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"`):

```bash
python3 <skill_dir>/scripts/prep_audit.py --task-dir "<task_dir>"
```

- Reads `_drafts/draft_neon_urls.json` and (if present) `_drafts/draft_dr_urls.json`.
- Unwraps `google.com/url?q=`, normalizes and deduplicates URLs, flags commercial portal reprints (`PORTAL_REPRINT_DOMAINS`), and assigns deterministic **6-tier authority grades**:
  - `A-DIRECT`: authoritative official/regulatory/judicial/exchange/grid/statistics inner pages (`.gov`, `.gov.cn`, `.edu`, `sec.gov`, `federalregister.gov`, `congress.gov`, `govinfo.gov`, `supremecourt.gov`, `justice.gov`, `bis.doc.gov`, `lda.gov`, `sse.com.cn`, `szse.cn`, `cninfo.com.cn`, `csrc.gov.cn`, `pbc.gov.cn`, `ndrc.gov.cn`, `mof.gov.cn`, `stats.gov.cn`, `nea.gov.cn`, `sasac.gov.cn`, `mohrss.gov.cn`, `chinatax.gov.cn`, `moj.gov.cn`, `csg.cn`, `sgcc.com.cn`, `eur-lex.europa.eu`, etc.);
  - `A-RESEARCH`: brokerage deep research reports, PE/VC institutional reports, top macro/industry think-tank whitepapers, and peer-reviewed academic preprints/journals (`pdf.dfcfw.com`, `data.eastmoney.com/report/`, `hibor.com.cn`, `cicc.com`, `citics.com`, `htsc.com.cn`, `goldmansachs.com`, `morganstanley.com`, `imf.org`, `bis.org`, `worldbank.org`, `oecd.org`, `iea.org`, `irena.org`, `bnef.com`, `nifd.cn`, `scgc.com.cn`, `cec.org.cn`, `eppei.com`, `mckinsey.com`, `bcg.com`, `bain.com`, `brookings.edu`, `piie.com`, `rand.org`, `csis.org`, `sequoiacap.com`, `a16z.com`, `semianalysis.com`, `arxiv.org`, `nber.org`, `ssrn.com`, `nature.com`, `science.org`, etc.);
  - `B-SECONDARY`: Tier-1 financial and official news media inner pages (`reuters.com`, `bloomberg.com`, `ft.com`, `wsj.com`, `caixin.com`, `xinhuanet.com`, `news.cn`, `people.com.cn`, `yicai.com`, `21jingji.com`, `stcn.com`, `cls.cn`, `thepaper.cn`, `cnenergynews.cn`, `cpnn.com.cn`, etc.);
  - `C-NOISY`: general commercial sites, portal reprints, forums, or self-media;
  - `D-DOMAIN`: bare root homepage links requiring replacement;
  - `E-REDIRECT`: opaque redirect shells (`vertexaisearch.cloud.google.com`, unresolved redirects) requiring resolution.
- Outputs compact `audit/url_summary.md` (strictly isolating `body_cited` / `used_drawer` links from `browsed_unused` search-drawer noise, blocking site-search & directory/listing pages from `A-DIRECT`/`A-RESEARCH`, sorting by domain-agnostic `(scope_rank, -len(sources), host_depth, -recency_year)` with first-pass per-domain diversity cap `<= 3`, per-tier quotas `30`/`25`/`15`, and a dedicated `## 商业门户转载待回溯清单`) plus full `audit/urls_normalized.json` (preserving `citationScope` and `isListingOrSearch`) and stdout JSON with `portal_reprints_count` and `browsed_unused_count`.

### Step 2.2: Single-Pass Pure Mechanical `worker-audit` (`antigravity` Swarm)
Spawn **one** `worker-audit` (`gemini-helium-medium`, `workspace="inherit"`; `invoke_subagent`: `Gemini Helium (Medium)`), confirm model pinning via `swarm(action="status")`, and assign pure mechanical extraction:
- Reads `_drafts/draft_neon.md`, `_drafts/draft_dr.md` (if `Deep Mode`), and `audit/url_summary.md` with **zero open-web search** (narrow exception: user-attached local files or closed structured terminals).
- Writes `audit/claim_ledger.md` using the 8-column schema:
  ```markdown
  | ClaimID | Category | Atomic Claim | Draft A Citation & URL Grade | Draft B Match & URL Grade | Stage 3 Action | Final Verdict | Verified Primary Source (Title / Issuer / Date / Direct URL) |
  ```
  Categories: `NUM`, `DATE`, `RULE`, `ENTITY`, `LOGIC`.
- Writes `audit/mechanical_diff.md` grouping surface discrepancies into `CANDIDATE_VERIFIED`, `CONFLICT`, `URL_DEFICIT`, and `MATH_CHECK`. In **`Standard Mode` (single draft)**, ALSO extract `UNSUPPORTED_LEAP` (ungrounded causal or quantitative jumps) and `HIGH_CONVICTION_PILLAR` (load-bearing pillars assumed settled without disconfirming evidence) so Stage 2.5 always receives high-leverage pressure-test targets without dumping raw numeric prose.
- Replies with a **`<= 30`-line executive digest** (baseline thesis, core claims, explicit uncertainties, counts of `CONFLICT` / `URL_DEFICIT` / `UNSUPPORTED_LEAP` / `HIGH_CONVICTION_PILLAR`) plus file paths.
- **Hard Boundaries**:
  1. `worker-audit` is **strictly forbidden from performing A/B importance grading**;
  2. Confirm `claim_ledger.md` and `mechanical_diff.md` exist on disk, then **kill `worker-audit` immediately**;
  3. **Never re-wake `worker-audit` after Stage 3** (ledger merging and `GRADE_B_LOG_ONLY` sync are performed deterministically by `scripts/merge_ledger.py`).

### Non-Swarm Linear Branch (`gemini_app` / `codex_cli`) — Stage 2
Without Swarm, the active model reads `_drafts/draft_neon.md` (and `_drafts/draft_dr.md` if `Deep Mode`) in bounded slices alongside `audit/url_summary.md`, writes the identical `audit/claim_ledger.md` and `audit/mechanical_diff.md` (including `UNSUPPORTED_LEAP` / `HIGH_CONVICTION_PILLAR` under `Standard Mode`), and hands off strictly via those disk files to Stage 2.5.

## 2. Stage 2.5: Parallel `Gemini 4 Neon (XHigh)` Adversarial Debate & A/B Materiality Grading

Spawn `critic-adversary` and `critic-method` pinned strictly to **`gemini-4-neon-xhigh`** (`workspace="inherit"`) in **1 parallel round** (about 3 - 5 turns each, kill immediately after disk check). Feed both critics ONLY the `<= 30`-line executive digest, `prompts/intent_brief.md`, and `audit/mechanical_diff.md`.

### Critic 1 (`critic-adversary`) -> `audit/debate_briefs/adversary.md`
- **Bidirectional Pressure-Test**:
  1. Attack the baseline thesis with the strongest disconfirming mechanism or overlooked turnaround path;
  2. Attack every pillar the draft(s) treated as "safe", "settled", or "low-risk" (hidden tail risks, outdated rules, unexamined counterparties, undisclosed conflicts).
- Deliverable format (executable work-orders only):
  ```markdown
  | OrderID | Target Weakness | Falsification / Deepening Hypothesis | Decision Impact (>=5pp or Pillar Flip) | Exact Retrieval Query or Data Tool |
  | :--- | :--- | :--- | :--- | :--- |
  ```

### Critic 2 (`critic-method`) -> `audit/debate_briefs/method.md`
- **Part 1 — Methodology, Base-Rate, Regime-Shift, False-Precision & `A-RESEARCH` Gap Work-Orders**: Same 5-column executable table covering missing empirical base rates, unqueried revealed-preference signals, recent 12-month rule shifts, Catch-22 cliffs, unused closed/structured tools, false-precision decimals, AND explicitly checking whether the draft(s) lack institutional deep research reports, industry profit-pool sizing, or peer valuation / IRR benchmarks — proactively issuing **1 - 2 dedicated `A-RESEARCH` retrieval work-orders**.
- **Part 2 — Full A/B Importance Grade Recommendation Table**: Evaluate **every** conflict/discrepancy in `audit/mechanical_diff.md` against the **3 domain-agnostic A/B materiality criteria**:
  1. **反事实方向检验 (Counterfactual Direction Test)**: Does adopting the high vs low figure flip or materially shift (`>= 5pp`) a chapter's qualitative judgment or headline probability? No shift favors Grade B.
  2. **机制与硬红线检验 (Mechanism & Hard-Cliff Test)**: Does the discrepancy touch statutory exemptions/jurisdiction, mandatory delisting/voting thresholds, credit/guarantee cliffs, or secondary-sanction triggers? Minor historical base rounding or clerical typos favor Grade B.
  3. **主线相关性检验 (Main-Axis Relevance Test)**: Does the item directly answer one of the 3 - 6 axes in `prompts/intent_brief.md`? Peripheral trivia weakly tied to the thesis favors Grade B.
- Output table:
  ```markdown
  | DiffID / ClaimID | Discrepancy Summary | Criterion 1 (Direction) | Criterion 2 (Hard Cliff) | Criterion 3 (Main Axis) | Recommended Grade (A / B) | Rationale |
  | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
  ```

### Main Brain Final Arbitration (`audit/diff_and_targets.md`)
Kill both critics once their files are verified on disk. Main Brain holds **sole final A/B verdict authority**:
- **Anti-False-Kill Rule**: Borderline gray items default to **Grade A** for verification in Stage 3;
- **Verify-Write Decoupling（查写解耦）**: If Stage 3 confirms a borderline Grade A item is purely a scope/rounding difference with zero directional impact, record the verified reconciliation inside `output/audit_diff_log.md` and keep it out of `output/final_report.md`.
- Mark confirmed Grade B items `GRADE_B_LOG_ONLY` in a standard Markdown table whose `ClaimID` column lists the exact `Cxx` IDs (automatically synced into `audit/claim_ledger.md` by `merge_ledger.py` and archived in `output/audit_diff_log.md`).

### Non-Swarm Linear Branch (`gemini_app` / `codex_cli`) — Stage 2.5
Under `gemini_app` or `codex_cli`, skip creating simulated multi-critic files (`adversary.md` / `method.md`); instead output **one consolidated file** `audit/self_critique_and_targets.md` (also mirrored to `audit/diff_and_targets.md` for `merge_ledger.py` `GRADE_B_LOG_ONLY` sync) containing: (1) bidirectional counter-mechanism & safe-pillar attacks, (2) methodology / base-rate / `A-RESEARCH` gap orders, (3) full A/B grade table with `ClaimID` column, and (4) finalized Stage 3 target list.

## 3. Stage 3: Elastic `A-DIRECT` + `A-RESEARCH` Supplementation & Auto-Merge

### Elastic Budget, Institutional Research Channels & Anti-Portal-Reprint Law
- **Baseline Target Quota**: **`6 - 8` high-leverage A-grade targets** (unified across `Standard` and `Deep` modes). Typically allocate 60% - 75% to Stage 2.5 second-order deepening work-orders; shift flexibly toward P0 factual repair whenever draft foundations contain multiple hard errors.
- **Emergency Overflow Valve**: If retrieval uncovers a newly emerged breaking event capable of rewriting a core conclusion, Main Brain may explicitly authorize up to **`+2` emergency targets** (absolute hard cap **`10`**; log `stage3_overflow_used` in `research_state.md`).
- **`URL_BATCH` Packed Target**: Bundle uncontested factual claims that solely lack direct primary URLs into **1 single `URL_BATCH` target** fetched concurrently so URL repair never crowds out deepening targets.
- **Closed Brokerage Research MCP Rule (`antigravity` Host)**: For every industry, macro, energy, technology, financial, or corporate topic, Stage 3 MUST schedule an explicit independent retrieval action calling **`gildata_standard_tool/FinancialResearchReport`** to pull top brokerage deep research (earnings models, industry profit-pool estimates, report title/broker/date), pairing with `MacroIndustryData` and `AnnouncementData` as needed.
- **Public-Web Institutional & PE/VC PDF Deep Search**: Assign at least **1** `worker-fetch` shard to run targeted `filetype:pdf` queries combined with authoritative institution names (top brokerage research institutes, SCGC / 深创投研究院, EPPEI / 电规总院, CEC / 中电联, NIFD / 国家金融与发展实验室, IMF / IEA / BNEF, McKinsey / BCG) to retrieve full whitepapers and PE/VC research PDFs.
- **Source-Tier Discipline & Anti-Portal-Reprint Hard Redline**:
  - Anchor factual numbers, regulatory clauses, and financial hard metrics on **`A-DIRECT`** (official/regulatory/exchange filings);
  - Actively incorporate **`A-RESEARCH`** for earnings frameworks, value-chain profit-pool splits, competitive landscapes, and peer IRR/valuation benchmarks — label `[机构研报]` or `[学术与智库]` and cross-verify against `A-DIRECT` filings to avoid uncritical sell-side optimism;
  - Restrict **`B-SECONDARY`** financial news media to timely event corroboration so references remain anchored on primary & institutional sources;
  - **Tiered Portal-Reprint Policy (Both `antigravity` & `gemini_app` Hosts)**: Commercial portal reprints (`PORTAL_REPRINT_DOMAINS`: Sina, Sohu, 163, Tencent, Baijiahao, Ifeng, Toutiao, Hexun, JRJ, Zhihu, Eastmoney news) are automatically tagged `is_portal_reprint: true` (`[行业转引·待核验]`) and **NEVER** accepted as the sole evidence for a Grade A core claim. When an official provincial document or parameter is genuinely unpublished online, preserve it transparently as a `[行业转引·待核验]` scenario reference while marking the primary claim `UNVERIFIED` and logging queried official portals and cutoff date in `output/audit_diff_log.md`.
- **Anti-Echo-Chamber Primary Pool Rule & 4 Engineering Circuit Breakers**:
  - **Quota Isolation (No Echo Chamber)**: Never assign standalone Stage 3 target slots merely to re-read Tab B's existing URL pool; keep Stage 3 target quotas driven by Stage 2.5 counter-evidence, blank-jurisdiction primary portals absent from Tab B, breaking rules, and closed `gildata_standard_tool/FinancialResearchReport` brokerage models. Use `urls_normalized.json` (`body_cited` / `used_drawer` `A-DIRECT` / `A-RESEARCH`) strictly as an **in-target first hop** for already-assigned targets (including `URL_BATCH`), pivoting immediately to external retrieval when missing, blocked, or outdated.
  - **4 Circuit Breakers for Direct Source Penetration**: (1) **Timeout & Retry Cap**: `<= 15s` per URL fetch, at most 2 attempts; on 403/WAF/JS shell immediately switch to `search_web` mirrors or official press releases; (2) **Size & Slice Cap**: check `Content-Length` before download (`> 15 MB` skip or search summary), extract ONLY TOC + target-keyword window (`<= 10` pages, never dump 100-page PDFs into context); (3) **Scanned-PDF Guard**: `< 50` chars/page marks a suspected scanned PDF, forbidding negative conclusions (`未见`/`不存在`) before image-layer inspection; (4) **Anti-Version-Shadowing**: whenever penetrating a rule or standard older than `cutoff_date - 18 months`, pair 1 targeted query (`<doc name/number> 修订 OR 废止 OR 最新`) to confirm current validity.
  - **Honest Unfetched Flagging**: If a Stage 3 card reuses a draft URL without successfully fetching its live text (`FETCH_BLOCKED` or `DRAFT_REUSE_UNFETCHED`), append `DRAFT_REUSE_UNFETCHED` or `FETCH_BLOCKED` in column 7 so `merge_ledger.py` records `fetched: false` honestly instead of inflating `fetched_ratio`.
- **Multi-Hop & Turn Cap**: Allow full multi-hop official document retrieval without artificial per-target query caps. Under `antigravity`, enforce hard shard guardrails on `worker-fetch` (`gemini-helium-medium`, `invoke_subagent`: `Gemini Helium (Medium)`, 1 - 3 shards via `tasks` when `>= 4` targets): **`<= 3` targets and `<= 10` turns per shard**, issuing parallel tool calls within each turn. Under `gemini_app` / `codex_cli`, execute the identical Stage 3 target list linearly via cloud Google Search / local search tools and write the same 7-column evidence cards under `audit/supplements/<target_id>.md`.

### Standardized Evidence Cards (`audit/supplements/<target_id>.md`)
Each Stage 3 retrieval writes verified 7-column pipe-delimited cards:
```text
ClaimID | Verdict | Exact Verbatim Quote (<= 60 chars) | Title | Issuer | PubDate (YYYY-MM-DD) | Direct Clickable URL or TERMINAL Metadata
```
- Valid `Verdict` values: `VERIFIED`, `CORRECTED`, `SUPPLEMENTED`, `DROPPED`, `UNVERIFIED` (only `VERIFIED` / `CORRECTED` / `SUPPLEMENTED` enter `verified_sources.json`; `UNVERIFIED` and `DROPPED` are blocked from polluting verified sources).
- **Closed-Source Terminal Research Format (Zero Fake `mcp://` URI)**: When citing a closed brokerage terminal (`gildata_standard_tool/FinancialResearchReport`), never fabricate an `mcp://` URI. Put structured metadata in column 7:
  ```text
  TERMINAL: tool=gildata_standard_tool/FinancialResearchReport; broker=<broker>; report_id=<id>; retrieved_at=YYYY-MM-DD
  ```
  `merge_ledger.py` registers it as `access: "terminal"`, `url_grade: "A-RESEARCH"`, `[机构研报·终端]`, and `validate_report.py` exempts verified `access: "terminal"` records from `DIRECT_URL_RE`.
- Negative conclusions (`未见` / `不存在`) MUST document queries executed, portals checked, cutoff date, and image-layer inspection for scanned PDFs inside the evidence card and `output/audit_diff_log.md`.
- Tool priority: closed structured MCP (`gildata_standard_tool/FinancialResearchReport`, `MacroIndustryData`, `AnnouncementData`) -> targeted primary-domain & `filetype:pdf` web retrieval (`tavily_search` / `tavily_extract` / `search_web`) -> `ego-browser` for JS-rendered portals.

### Auto-Merge, `fetched_ratio` & `GRADE_B_LOG_ONLY` Closure
Confirm all Stage 3 evidence files exist, **kill all `worker-fetch` workers** (under `antigravity`), and execute locally:

```bash
python3 <skill_dir>/scripts/merge_ledger.py --task-dir "<task_dir>"
```

- Idempotently updates `audit/claim_ledger.md` by `ClaimID` (preserving Stage 2 sources across re-runs), appends newly discovered second-order claims, reads standard Markdown table `ClaimID` columns marked `GRADE_B_LOG_ONLY` in `audit/diff_and_targets.md` (intersected with ledger IDs) to clear residual `PENDING` entries without overwriting Stage 3 verdicts, blocks `UNVERIFIED` / `DROPPED` / `D-DOMAIN` / `E-REDIRECT` from `verified_sources.json`, records explicit `fetched: true | false` (`fetched_ratio`) plus `access: "web" | "terminal"` and `is_portal_reprint`, ranks sources by `A-DIRECT` -> `A-RESEARCH` (`[机构研报]` / `[机构研报·终端]` / `[学术与智库]`) -> `B-SECONDARY` -> `C-NOISY`, and writes sequential `R01..Rnn` records into `audit/verified_sources.json`. Confirm `remaining_pending == 0` and check `skipped_malformed_rows == 0` in stdout JSON.
- Dual-draft aligned `A-DIRECT` consensus anchors (`fetched: false`) remain eligible for citation in the executive summary while `fetched_ratio` is transparently disclosed in the report's top metadata line.
- For quantitative or probabilistic topics, run `python3 <task_dir>/audit/supplements/verify_calc.py > <task_dir>/audit/supplements/verify_calc_out.txt` (asserting internal scenario midpoints `sum(mid) == 1.0` and exit `0`).

## 4. Stage 4: 4-Step Sandwich Drafting, Causal-Layer Mermaid & Exit Gate

Execute strictly in the following **4-step sequence**:

### Step 1: Write `output/audit_diff_log.md` First (Audit Decompression & Deduplication Boundary)
Archive all process details cleanly once so they never pollute the main report. **Index every entry strictly by `ClaimID` + raw direct URL** (decoupled from final report `Rxx` numbering after report trimming or reordering):
1. **运行元数据**: topic, cutoff date, `orchestrator_host`, `tab_a_channel`, `run_mode`, `prompt_mode`, `tab_b_input_type`, `stage3_targets_count`, `stage3_overflow_used`, `fetched_ratio`.
2. **底稿覆盖度与 URL 质量对比表**: Draft A vs Draft B (if `Deep Mode`) vs Verified Ledger (`url_summary.md` 6-tier metrics + `portal_reprints_count` + `verified_sources.json`).
3. **Stage 2.5 对抗质询新增二阶发现**: concrete breakthroughs added beyond initial draft(s) (cited by `ClaimID` + raw URL).
4. **重大事实纠偏表**: `ClaimID | 初稿口径 | 定稿口径 | 裁定级别 | 直达一手来源 (Raw URL / Terminal Metadata)`.
5. **全部 B 级跳查 (`GRADE_B_LOG_ONLY`)、次级对账明细、`DROPPED` 清单、`[未查实]` 完整检索范围（已查官网清单、检索词、截止日期）与定量验算复核结果**.

### Step 2: Re-Anchor Original Intent & Draft Thesis Skeleton
Re-read `prompts/intent_brief.md` via `read_file` to restore the user's exact research axes to top context priority. Draft a concise **15 - 25 line《章节与判断句骨架》** listing ONLY top-level section titles and 2 - 4 bold declarative thesis statements per section. Every section MUST map cleanly to `prompts/intent_brief.md`.

### Step 3: Draft `output/<简洁研究标题>.md` from Skeleton + A-Grade Verified Evidence
- **Obsidian-First Filename & H1 Convention**: Name the output file `output/<简洁研究标题>.md` (concise topic title matching `# <简洁研究标题>`, omitting generic `final_report.md` and redundant suffixes like `深度研究报告`, so Obsidian renders it cleanly as the note title). Keep independent technology routes/asset classes in separate chapters with independent, chronologically ascending sample tables.
- **Top Metadata & `fetched_ratio` Disclosure**: Include `- **运行模式**` with `run_mode`, cutoff date, and `fetched_ratio` from `merge_ledger.py`. Dual-draft aligned `A-DIRECT` consensus anchors (`fetched: false`) remain fully citable in the executive summary.
- **Body Audit Invisibility & Negative-Conclusion Boundary Decoupling**: Never repeat reconciliation details already archived in `output/audit_diff_log.md`. Report body (outside top `- **运行模式**` metadata line and `## 研究底稿与稽核追踪索引`) MUST contain **zero** internal stage/worker/script/file tokens or ledger claim IDs. For negative conclusions (`未见` / `不存在`), keep ONLY 1 concise boundary sentence + `[待核验]` in body prose; sink full queried-portal lists and query logs into `output/audit_diff_log.md`.
- **Executive Summary `[待核验]` Inheritance & Bold Thesis-Led Subheadings**: Whenever the executive summary summarizes an unverified or `[待核验]` figure from the body, it MUST inherit the `[待核验]` tag verbatim. Start every secondary analytical block with a **bold declarative conclusion sentence**; never use audit-action phrases as business subheadings.
- **Thesis-Locked Steelman 《对立叙事审视》**: Anchor counter-narrative review tightly to the report's actual main thesis, examining underlying commercial/technical constraints, cross-camp structural consensus, and concrete falsifying counter-explanations; **retain at least 1 Steelman residual uncertainty** and **never conflate `UNVERIFIED` with falsification** (absence of public evidence proves disclosure gap, never disproof).
- **Anti-False-Precision Gate**:
  - Quantitative / probabilistic topics: tag inputs `[实证统计]`, `[市场隐含]`, or `[主观推断]`; normalize internal scenario midpoints to `sum(mid) == 1.0` while displaying external subjective probabilities as **5% step coarse ranges** (e.g., `70% 至 85%`) satisfying `sum(low) <= 1.0 <= sum(high)`; include a real Markdown **`《模型输入来源与敏感性边界表》`**.
  - Qualitative / policy / power-dynamics topics: include a real Markdown **`《核心推断依据与证据层级表》`** tagging claims `[公开实证]`, `[多源交叉]`, or `[分析推演]` alongside counter-evidence.
- **On-Demand Causal-Layer Visualization (`Arch-2` Vertical `flowchart TB` Mermaid Benchmark)**:
  Render a Mermaid diagram **on demand** whenever a multi-actor or cross-time causal chain genuinely benefits from visual synthesis (no mechanical forced trigger merely for `>= 4` dates). Whenever a Mermaid flowchart is drawn, pair it with a 4-column milestone table (`日期 | 主体/法域 | 关键事件与案号/文号 | 对核心结论的边际影响`) and obey 4 layout laws:
  1. **Mandatory Vertical `flowchart TB` (or `flowchart TD`)**: Whenever `node_count > 6` or any `subgraph` swimlane is present, `flowchart TB` is mandatory and `flowchart LR` / `graph LR` is forbidden; `2 - 3` swimlanes stack naturally side-by-side in vertical columns with readable `1:1` to `1:1.5` aspect ratio inside Obsidian.
  2. **Two-Line `<br/>` Node Labels & `<= 36` Visual Units Cap**: Format each node label on two lines via `<br/>` (line 1: date/phase; line 2: concise action phrase), keeping every sub-line `<= 36` visual units (CJK/fullwidth = 2, ASCII = 1, equivalent to `<= 18` Chinese chars or `<= 36` ASCII chars).
  3. **Node & Cross-Lane Restraint**: Cap total flowchart nodes at `<= 14` (recommended `8 - 12` high-leverage skeleton nodes), keep cross-`subgraph` dashed edges (`-.->`) to `<= 4`, and delegate full numeric details to the paired 4-column milestone table.
  4. **Init Header for Crisp Typography**: Start Mermaid code blocks with the standard `%%{init:...}%%` directive below.

  **Benchmark Template (Reuse Structure Across Domains)**:
  ```mermaid
  %%{init: {'flowchart': {'nodeSpacing': 24, 'rankSpacing': 30, 'htmlLabels': true}, 'themeVariables': {'fontSize': '14px'}}}%%
  flowchart TB
    subgraph S1["顶层制度与外生约束"]
      A1["2025-02-09<br/>136号文全面入市"] --> A2["2025-06-17<br/>65号文区域规则V1.0"]
      A2 --> A3["2026-01-30<br/>114号文储能容量电价"]
      A3 --> A4["2026-07-10<br/>1077号第四周期核价"]
      A4 --> A5["2026-10-28<br/>715号复函正式运行"]
    end
    subgraph S2["本地市场传导与资产落地"]
      B1["2025-11-19<br/>广西14市全覆盖入市"] --> B2["2026-03-17<br/>红花独储首入现货"]
      B2 --> B3["2026-04至09<br/>现货飙升与售电亏损"]
      B3 --> B4["2026-10-24<br/>南方区域正式开市"]
    end
    A1 -.-> B1
    A3 -.-> B2
    A4 -.-> B4
    B3 -.-> A5
  ```
- **Prose & Citation Hygiene**: Conclusion-first affirmative Chinese prose; zero contrastive negation inversions; zero tilde characters (波浪号) outside code blocks/spans (use `至` or ` - ` for ranges); zero bare homepage URLs or opaque redirects (`vertexaisearch.cloud.google.com`, `google.com/url`); zero commercial portal reprints as Grade A anchors.
- **Obsidian Bidirectional Block Citations (Draft-Then-Compile) & Mandatory Trailing Chapter Order**:
  - During Step 3 drafting, write clean low-error draft footnotes inline with `[^R01]` (adjacent multi-citations `[^R01][^R06]`) and single-line definitions under `## 参考文献与权威信源全索引` sourced directly from `audit/verified_sources.json` (`R01` through `R{N}`, zero letter-suffixed patch IDs like `R02b`, zero internal `Cxx` IDs):
    ```markdown
    [^R01]: `[主体公告]` **标题** — 发布机构 (`YYYY-MM-DD`) | [原文直达](https://...)
    ```
  - **Second-to-last chapter**: `## 研究底稿与稽核追踪索引` — concise coverage/breakthrough summary table + clickable `file://` links to `output/audit_diff_log.md`, `audit/claim_ledger.md`, `audit/verified_sources.json`, `audit/debate_briefs/{adversary.md, method.md}`, `audit/supplements/verify_calc.py` (when created), `_drafts/draft_neon.md`, and `_drafts/draft_dr.md` (when `Deep Mode`).
  - **Very final chapter (MUST be the last `## ` heading in the entire file)**: `## 参考文献与权威信源全索引`.

### Step 4: Deterministic Obsidian Compilation & Automated Exit Gate (`finalize_obsidian.py` -> `validate_report.py`)
Main Brain executes locally in strict sequence:

```bash
python3 <skill_dir>/scripts/finalize_obsidian.py --report "<task_dir>/output/<简洁研究标题>.md"
python3 <skill_dir>/scripts/validate_report.py --report "<task_dir>/output/<简洁研究标题>.md"
```

- `finalize_obsidian.py` compiles every draft `[^Rxx]` into Obsidian Live Preview / Reading View bidirectional block links (`[[#^Rxx|[Rxx]]]`, table-escaped `[[#^Rxx\|[Rxx]]]`), attaches collision-free `^pNN` (paragraphs/lists/quotes) and blank-line-separated `^tNN` (tables) anchors, and generates exact section-labeled `· ↩ [[#^pNN|...]] ^Rxx` backlink chains atomically.
- `validate_report.py` enforces all 8 exit-gate rules (including URL purity against shorteners/pseudo-homepages/duplicate ref URLs, automatic `../audit/verified_sources.json` provenance validation with `access: "terminal"` exemption, on-demand vertical `flowchart TB` Mermaid readability, and 100% bidirectional block-link closure — zero online HTTP checks). Fix every reported violation and re-run `finalize_obsidian.py` -> `validate_report.py` until `exit 0` (`8/8 rules passed`).
- Inspect non-blocking stdout JSON telemetry (`portal_reprints_count`, `a_direct_count`, `a_research_count`, `b_secondary_count`, `terminal_sources_count`, `fetched_ratio`) to verify source purity.
- Update `research_state.md`: set `stage: "DONE"` and `validation_passed: true`.
