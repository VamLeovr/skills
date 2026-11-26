---
name: gemini-dual-research
description: Heavy retrieval and deep-inference orchestrator combining Antigravity, ego-browser v2 Reload-First automation, and Gemini App dual drafts (Neon High + Deep Research with 3-chat cap, post-reload fast-fail, silent 3.5-min active polling, and local 3-worker deep-crawl fallback on human degradation), followed by Hydrogen static claim auditing, Stage 2.5 parallel Neon High adversarial deepening debate, consolidated primary-source supplementation, anti-false-precision modeling, and verified-ledger synthesis with visual timelines and full reference/working-draft appendices. Triggers on "gemini-dual-research", "双初稿研究", "Gemini协同研究", "深度检索与分析", or heavy multi-hop research and inference tasks. Do NOT use for quick 1 - 2 lookup Q&A, pure coding, file-format conversion, or domain-locked template skills when explicitly requested (hv-analysis, dd-research, financial-analysis, lease-project-scan, price-application, credit-analysis).
---

# Gemini Dual Research

Single-topology workflow built exclusively for heavy retrieval, adversarial second-order deepening, and high-rigor synthesis.

## Activation & Non-Trigger Boundaries

- **Activate when**: the task demands broad primary retrieval, multi-angle falsification, second-order deepening, and traceable synthesis where Gemini App (`Neon High` + `Deep Research`) plus Antigravity local critique and supplementation outperform single-pass search.
- **Yield immediately when**:
  - The request is a 1 - 2 step factual lookup or quick Q&A (answer directly without spawning tabs or swarm).
  - The primary goal is coding, refactoring, or document conversion (`docx`, `xlsx`, `pptx`, `pdf`).
  - The user invokes or clearly targets a domain-locked template skill: `hv-analysis`, `dd-research`, `financial-analysis`, `lease-project-scan`, `credit-analysis`, or `price-application`.

## Three-Tier Topology & Token Isolation Iron Law

Separate high-leverage cognitive arbitration, adversarial critique, and mechanical execution cleanly across pinned models:

| Role | Executor / Model | Owned Scope | Strict Context & Execution Boundary |
| :--- | :--- | :--- | :--- |
| **Orchestrator (Main Brain)** | `gemini-4-neon-xhigh` | Owns ONLY 3 cognitive gates: Stage 0 prompt compilation, Stage 2.5 debate arbitration & Stage 3 budget allocation, Stage 4 final modeling & synthesis | Never runs raw `ego-browser` snapshots; never performs mechanical copy-checking or reads 20+ raw supplement files directly |
| **`worker-browser`** | `swarm` (`gemini-4-hydrogen-medium`, `workspace="inherit"`) | Stage 1 & 2b short-pulse `ego-browser` v2 actions and shell-redirection host harvest | Writes Markdown & URL JSON to host disk (`wc -c` checked); replies `<= 25` lines |
| **`worker-audit`** | `swarm` (`gemini-4-hydrogen-medium`, `workspace="inherit"`) | Stage 2a static claim extraction (`audit/claim_ledger.md`, zero open-web search) & Stage 2b mechanical Diff + URL grading (`audit/mechanical_diff.md`) | Absorbs full raw draft reads; sends compact dual-draft digest (`<= 30` lines) + file paths to Orchestrator & Stage 2.5 critics |
| **`critic-adversary` & `critic-method`** | 2 parallel `swarm` workers (`gemini-4-neon-high`, `workspace="inherit"`) | Stage 2.5 single-round adversarial challenge (counter-thesis, safe-zone attack, base-rate/regime/signal audit) | Read compact dual-draft digest + `mechanical_diff.md`; output executable Stage 3 work-orders to `audit/debate_briefs/` |
| **`worker-fetch`** | `swarm` (`gemini-4-hydrogen-medium`, `workspace="inherit"`; shard `1` - `3` via `tasks` when `>= 6` targets) | Stage 3 consolidated retrieval strictly against Orchestrator's prioritized Target List | Writes full source notes to `audit/supplements/`; returns 1-line structured cards (`ClaimID \| Verdict \| Quote \| Title \| Issuer \| Date \| Direct URL`) |

**Governance Rules**:
1. **Model Verification**: Immediately after spawning any `swarm` worker, call `swarm(action="status")` to verify exact model pinning (`gemini-4-hydrogen-medium` for mechanical workers; `gemini-4-neon-high` for Stage 2.5 critics).
2. **Host-Disk Byte Gate**: Whenever `worker-browser` reports Stage 1 or Stage 2b complete, Orchestrator MUST run synchronous `test -s <file> && wc -c <file>` via `run_command` confirming `> 500` bytes exist on host disk before advancing stages.
3. **Lifecycle Hygiene**: Terminate workers with `swarm(action="kill", ...)` only after confirming their disk outputs exist.
4. **Non-Swarm Fallback**: Outside Antigravity swarm (such as Codex CLI), preserve the identical disk state machine, short-pulse redirection harvest, host byte gate, and single-round adversarial critique sequentially.

## Disk Workspace Structure

Place under `<workspace>/research/<task_slug>_<YYYYMMDD>/` inside an active workspace, `/Users/vamlevord/.gemini/antigravity/scratch/<task_slug>_<YYYYMMDD>/` otherwise, or user-specified path:

```text
<task_dir>/
├── research_state.md                 # Stage, task.id, tab targetIds, UI & fallback model logs, poll_log, degraded_mode
├── prompts/
│   ├── intent_brief.md               # 5-slot intent + universal zero-prior epistemic probes
│   ├── prompt_neon.md                # Analytical deduction & falsification prompt for Tab A (Neon High)
│   └── prompt_dr.md                  # Research Brief prompt for Tab B (Deep Research, direct-URL strict)
├── _drafts/
│   ├── draft_neon.md                 # Tab A Markdown harvested via shell redirection + host byte gate
│   ├── draft_neon_urls.json          # Unwrapped + graded Tab A URLs
│   ├── draft_dr.md                   # Tab B Markdown harvested via shell redirection + host byte gate
│   └── draft_dr_urls.json            # Unwrapped + graded Tab B URLs
├── audit/
│   ├── claim_ledger.md               # Atomic Claim Ledger (Stage 2a init -> Stage 2b match -> Stage 3 verdicts)
│   ├── mechanical_diff.md            # Stage 2b Draft A vs B surface discrepancies & compact digest
│   ├── debate_briefs/                # Stage 2.5 adversary.md & method.md executable deepening work-orders
│   ├── diff_and_targets.md           # Orchestrator-arbitrated Stage 3 Target List (约 70% deepening / 约 30% P0 fixes)
│   └── supplements/                  # Per-target primary evidence + optional verify_calc.py & verify_calc_out.txt
└── output/
    ├── final_report.md               # Report + visual timeline + anti-false-precision + References + Working Drafts index
    └── audit_diff_log.md             # Metadata, fallback logs, Stage 2.5 deepening gains, corrections, math checks
```

## Execution State Machine

Execute all 6 stages in strict order. Read the linked reference manual before running each stage.

### Stage 0 — Zero-Prior Prompt Compilation ([prompt-compiler.md](./references/prompt-compiler.md))
- **Inputs**: Raw user request, current system date (`YYYY-MM-DD`), optional `--raw` flag or user-attached files.
- **Actions**:
  1. **Default Direct Run (`默认直跑`)**: Compile immediately without pausing for approval. Ask 1 minimal clarification question ONLY if the core subject is absent or admits mutually exclusive interpretations.
  2. **`--raw` Zero-Shot Mode (`零样本对照`)**: Copy user text verbatim to `prompts/prompt_neon.md` and `prompts/prompt_dr.md`, marking `prompt_mode: "raw"` in `research_state.md`.
  3. **Compiled Mode (Zero User Prior + Zero Fact Injection)**: Assume the user knows nothing about the subject's background mechanics. Without inventing unverified facts, dynamically instantiate the **4 domain-agnostic universal epistemic probes** in `prompts/intent_brief.md`:
     - Actors & Structural Constraints;
     - External Anchors & Revealed-Preference Signals;
     - Recent 12-Month Regime/Rule Shifts & Second-Order Cliffs;
     - Counter-Narratives & Falsification.
  4. Compile two differentiated target prompts:
     - `prompts/prompt_neon.md` (200 - 400 Chinese chars): `截至 YYYY-MM-DD`, structured deduction, falsification criteria, `[待核验]` flagging;
     - `prompts/prompt_dr.md` (350 - 600 Chinese chars): Research Brief with `截至 YYYY-MM-DD`, 3 - 6 MECE axes, primary-source whitelist, conflict retention, and mandatory direct clickable URLs.
- **Outputs & Exit Gate**: `prompts/{intent_brief.md, prompt_neon.md, prompt_dr.md}` pass the 4-point Anti-Drift Check; `research_state.md` initialized.

### Stage 1 — Resilient Dual-Tab Fire-and-Collect ([browser-playbook.md](./references/browser-playbook.md))
- **Inputs**: `prompts/prompt_dr.md`, `prompts/prompt_neon.md`.
- **Actions**:
  1. Spawn `worker-browser` (`gemini-4-hydrogen-medium`); verify model via `swarm(action="status")`.
  2. Enforce **Short-Pulse Scripts (`<= 25`s synchronous per command)** with modern `taskSpace` v2 APIs and explicit `.cdk-overlay-backdrop` cleanup before clicks.
  3. Open **Tab B (`Deep Research`) FIRST** on fresh `/app` using the **3-attempt explicit ladder (3-chat hard cap, zero `Auto`)**: Attempt 1 (`4 Neon + High`) -> Attempt 2 (`4 Neon + Medium`) -> Attempt 3 (`4 Hydrogen + High`), deleting each dead chat (`More options` -> `Delete`) before switching attempts.
  4. On every attempt, lock `tab_b_chat_url` (`/app/<chatId>`) at `+5`s and check Research Plan hydration on a **`3 / 5.5 / 8` min Reload-First schedule (`T = 180`s / `330`s / `480`s)**: run `page.reload()` before inspecting; click **`Start research` / `开始研究`** directly when ready (skip `Edit plan`). If any 4-pattern error persists **after reload**, fast-fail immediately to the next attempt without waiting out `8` min.
  5. Overlap **Tab A (`4 Neon + High`)** **`8 - 10`s after Tab B submission** inside Tab B's plan-generation window: lock `tab_a_chat_url`, apply Reload-First on `>= 45`s stalls, and harvest `_drafts/draft_neon.md` + `_drafts/draft_neon_urls.json` (`wc -c > 500` gate) before any Tab B escalation.
- **Polling & Human-Only Active Degradation (`主动降级`)**:
  - **Silent Active Polling (`不截图、不告警，just wait`)**: Once `Start research` starts, poll every **`3.5` minutes (`210`s)** via Orchestrator native `schedule` (NEVER shell `sleep`), using silent `page.reload()` if DOM stalls, with **zero hard timeout cap, zero screenshots, and zero stall alerts**.
  - Auth/CAPTCHA -> `handOffTaskSpace(task.id)` for manual login. Only when Attempt 3 fails after reload does `worker-browser` ensure Draft A is on disk, call `captureScreenshot`, and escalate (flagging repeated `having a hard time fulfilling` as possible refusal/block).
  - Execute **`主动降级` ONLY on explicit human instruction**: record `degraded_mode: true (human-initiated)` and dispatch 3 parallel local `worker-fetch` (`gemini-4-hydrogen-medium`) workers across `prompts/prompt_dr.md`'s MECE axes (`tavily_search`/`tavily_extract`/`search_web`) to write `_drafts/draft_dr_local.md` & `_drafts/draft_dr_urls.json`.
- **Outputs & Exit Gate**: Host `wc -c` > 500 confirmed on `_drafts/draft_neon.md`; Tab B running (or `degraded_mode: true` with local 3-worker fallback running).

### Stage 2a — Hidden-Window Static Claim Audit ([audit-protocol.md](./references/audit-protocol.md))
- **Inputs**: `_drafts/draft_neon.md`, `_drafts/draft_neon_urls.json`.
- **Actions**:
  1. Spawn `worker-audit` (`gemini-4-hydrogen-medium`) while Tab B crawls to decompose `_drafts/draft_neon.md` into `audit/claim_ledger.md` (`NUM`, `DATE`, `RULE`, `ENTITY`, `LOGIC`) and grade URLs (`A-DIRECT` to `F-NONE`).
  2. **Rule (`静态稽核，零开放网搜`)**: Perform zero open-web searches in Stage 2a. Narrow exception: inspect closed user-attached files or paid closed terminals (`gildata_standard_tool`) unreachable by Google.
- **Outputs & Exit Gate**: Initialized `audit/claim_ledger.md` with Draft A atomic claims.

### Stage 2b — Tab B Harvest & Mechanical Diff ([browser-playbook.md](./references/browser-playbook.md), [audit-protocol.md](./references/audit-protocol.md))
- **Inputs**: Completed Tab B Deep Research session (or `_drafts/draft_dr_local.md` under human-initiated `主动降级`).
- **Actions**:
  1. `worker-browser` harvests Tab B via shell redirection -> Orchestrator confirms host `wc -c > 500` bytes on `_drafts/draft_dr.md` (or `_drafts/draft_dr_local.md`) & URL JSON.
  2. `worker-audit` updates `audit/claim_ledger.md`, writes `audit/mechanical_diff.md`, and returns a compact dual-draft digest (`<= 30` lines) + file paths.
- **Outputs & Exit Gate**: Verified host files `_drafts/draft_dr*`, completed `audit/mechanical_diff.md`.

### Stage 2.5 — Adversarial Deepening Debate ([audit-protocol.md](./references/audit-protocol.md))
- **Inputs**: Compact dual-draft digest, `prompts/intent_brief.md`, `audit/mechanical_diff.md`.
- **Actions**:
  1. Orchestrator spawns `critic-adversary` and `critic-method` (`gemini-4-neon-high`, parallel single round) over the compact digest and `audit/mechanical_diff.md`.
  2. Both critics output concrete executable work-orders (`OrderID | Weakness | Falsification Hypothesis | Decision Impact | Exact Query or Tool`) to `audit/debate_briefs/{adversary.md, method.md}`.
  3. Orchestrator (`gemini-4-neon-xhigh`) arbitrates `audit/diff_and_targets.md`, allocating 约 70% of Stage 3 retrieval budget to Stage 2.5 high-leverage second-order deepening and 约 30% to P0 conflicts & primary URL repair, tagging low-impact typos `LOW_IMPACT_SKIP`.
- **Outputs & Exit Gate**: Signed-off `audit/diff_and_targets.md` Target List.

### Stage 3 — Consolidated Local Verification & Unified Supplementation ([audit-protocol.md](./references/audit-protocol.md))
- **Inputs**: `audit/diff_and_targets.md` (single consolidated `统一补源` batch).
- **Actions**:
  1. Dispatch `worker-fetch` (`gemini-4-hydrogen-medium`; shard `1` - `3` via `tasks` when `>= 6` targets) strictly against the prioritized Target List in `audit/diff_and_targets.md`.
  2. Enforce per-target retrieval cascade: closed structured MCP (`gildata_standard_tool` where applicable) -> targeted primary-domain web search (`tavily_search` / `tavily_extract` / `search_web`) -> `ego-browser` for JS-rendered portals.
  3. Unwrap or replace all redirect shells (`vertexaisearch.cloud.google.com`, `google.com/url`) and reject bare domain links.
  4. When quantitative or probabilistic modeling applies, execute Python `audit/supplements/verify_calc.py` saving stdout to `audit/supplements/verify_calc_out.txt`.
  5. Adjudicate final claim statuses in `audit/claim_ledger.md` (`VERIFIED`, `CORRECTED`, `SUPPLEMENTED`, `DROPPED`, `UNVERIFIED`).
- **Outputs & Exit Gate**: Verified `audit/claim_ledger.md`, evidence notes in `audit/supplements/`, and clean exit `0` of `verify_calc.py` (when created).

### Stage 4 — Verified Synthesis, Anti-False-Precision & Teardown ([audit-protocol.md](./references/audit-protocol.md))
- **Inputs**: Finalized `audit/claim_ledger.md`, `audit/debate_briefs/*`, `audit/supplements/*`, `research_state.md`.
- **Actions**:
  1. Orchestrator (`gemini-4-neon-xhigh`) writes `output/final_report.md` and `output/audit_diff_log.md` synthesizing verified ledger records + Stage 2.5 deepening insights.
  2. Enforce **反伪精确门禁 (Anti-False-Precision Gate)**: tag all parameters `[实证统计]` / `[市场隐含]` / `[主观推断]`; lock subjective headline probabilities to **5% step coarse ranges** + external anchors; include `《模型输入来源与敏感性边界表》` or qualitative evidence hierarchy table.
  3. Enforce **Dual-Layer Timeline Visualization**: `Mermaid` swimlane `flowchart LR` + 4-column milestone table whenever `>= 4` dated events or multi-actor causal chains appear.
  4. Append mandatory trailing chapters in `output/final_report.md`: `## 参考文献与权威信源全索引` AND `## 研究底稿与稽核追踪索引`.
  5. Enforce strict citation & prose rules: Title + Issuer + Date + direct clickable URL; scoped negative findings; derived stats citing path/window/formula; direct affirmative prose without contrastive inversions; zero tilde characters.
  6. Pass the automated Stage 4 Python verification check on `output/final_report.md` before cleanup.
  7. Run dedicated `completeTaskSpace(task.id, { keep: false })` heredoc (`{"done":true}`), kill workers, and set `research_state.md` to `DONE`.
- **Outputs & Exit Gate**: Validated `output/{final_report.md, audit_diff_log.md}`, confirmed browser closure, `research_state.md` state `DONE`.

## Templates: `research_state.md` & Swarm Briefs

```yaml
topic: "<subject>"
cutoff_date: "<YYYY-MM-DD>"
prompt_mode: "compiled | raw"
stage: "STAGE_0 | STAGE_1 | STAGE_2A | STAGE_2B | STAGE_2_5 | STAGE_3 | STAGE_4 | DONE"
degraded_mode: false
ego_task_id: null
tab_b_target_id: null
tab_a_target_id: null
tab_b_chat_url: ""
tab_a_chat_url: ""
tab_b_chats_created: 0
tab_b_model_actual: ""
tab_b_model_fallback: ""
ui_models:
  tab_a: "Neon High"
  tab_b: ""
poll_log: []
```

- **`worker-browser` (`gemini-4-hydrogen-medium`)**: Enforce [browser-playbook.md](./references/browser-playbook.md) short pulses (`<= 25`s), Tab B 3-attempt ladder (`4 Neon + High -> 4 Neon + Medium -> 4 Hydrogen + High`, `3 / 5.5 / 8` min Reload-First pulses, post-reload fast-fail, `Delete` dead chat), silent `3.5`-min (`210`s) active polling (`just wait`), parallel Tab A (`draft_neon.md` before any Tab B escalation), shell-redirection write + host `wc -c` check, `<= 25`-line report.
- **`worker-audit` (`gemini-4-hydrogen-medium`)**: Execute Stage 2a static decomposition (zero open search) + Stage 2b `mechanical_diff.md` & URL grading; reply `<= 30` lines with compact dual-draft digest.
- **`critic-adversary` / `critic-method` (`gemini-4-neon-high`)**: Challenge digest + `mechanical_diff.md` in one parallel pass; output strictly executable work-orders (`audit/debate_briefs/`).
- **`worker-fetch` (`gemini-4-hydrogen-medium`)**: Verify assigned `TargetID`s from `audit/diff_and_targets.md`, write evidence to `audit/supplements/`, return 1-line verified cards with direct non-homepage URLs.

## Final Verification Checklist

- [ ] Host `wc -c` verified `_drafts/{draft_neon, draft_dr}.md` > 500 bytes before Stage 2a/2b handoff.
- [ ] `audit/debate_briefs/{adversary.md, method.md}` generated by `gemini-4-neon-high` and arbitrated into `diff_and_targets.md`.
- [ ] Quantitative probabilities carry parameter source tags, 5% step headline ranges, and `verify_calc.py` exit `0`.
- [ ] `output/final_report.md` contains Mermaid timeline (if `>= 4` events), `参考文献与权威信源全索引`, `研究底稿与稽核追踪索引`, zero opaque redirects/homepages, zero tildes.
- [ ] `completeTaskSpace(task.id, { keep: false })` returned `{ done: true }` in its own final heredoc; `research_state.md` marks `DONE`.
