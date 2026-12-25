---
name: gemini-dual-research
description: Host-aware (antigravity / gemini_app / codex_cli) dual-mode (Standard default / Deep explicit) heavy research pipeline: Tab A via /gemini-app Task Mode dispatch (with ego-browser fallback or cloud-native Tab A under gemini_app), 5s Tab B handoff, zero-token URL pre-wash (A-DIRECT / A-RESEARCH / portal-reprint audit), single-pass Helium mechanical audit, Stage 2.5 parallel Gemini 4 Neon (XHigh) debate and A/B grading, elastic Stage 3 A-DIRECT + A-RESEARCH (FinancialResearchReport / PE-VC / PDFs) supplementation with auto-merge, and Stage 4 vertical flowchart TB Mermaid plus finalize_obsidian.py bidirectional block-link compilation. Triggers on "gemini-dual-research", "双初稿研究", "Gemini协同研究", "深度检索与分析", "--deep", "--resume", "--host", or heavy multi-hop research. Yield on quick 1 - 2 step lookups, coding, format conversion, or domain-locked skills (hv-analysis, dd-research, financial-analysis, lease-project-scan, credit-analysis, price-application).
---

# Gemini Dual Research (v3.2.1)

Host-aware, dual-mode (`Standard` / `Deep`) high-rigor research pipeline combining `/gemini-app` Task Mode Tab A dispatch, local zero-token deterministic Python scripts, `Helium (Medium)` mechanical Swarm/subagent workers, parallel `Gemini 4 Neon (XHigh)` adversarial critique with A/B materiality grading, institutional `A-RESEARCH` sourcing, and Obsidian-ready verified synthesis.

## 0. Host Fingerprint Self-Detection & Dual-Entry Topology

Detect `orchestrator_host` silently at Step 0 with zero extra tool calls (override anytime via `--host antigravity|gemini_app|codex_cli`):

| Tool Fingerprint | `orchestrator_host` | Dual-Entry Positioning & Stage 1 - 4 Runtime |
| :--- | :--- | :--- |
| Native `swarm` + `invoke_subagent` available | `antigravity` | **`Deep` / quality-optimal entry**: Tab A dispatched via `/gemini-app` (`dispatch` / `gemini-app-run`, `ego-browser` fallback), full isolated multi-model Swarm (`gemini-helium-medium` workers + `gemini-4-neon-xhigh` critics), local `gildata_standard_tool` brokerage reports, primary PDF & financial-filing penetration. |
| No `swarm`; local shell/file access via external MCP (e.g., `@mac`) + cloud-native Google Search | `gemini_app` | **`Standard` / cost-optimal entry**: zero local tokens for Tab A; runs Tab A natively in cloud Task Mode (zero nested `gemini-app` or `ego-browser`), invokes local `./scripts/*.py` via `@mac` for Stages 2 - 4 gates. |
| No `swarm` and no cloud-native search; direct local shell available | `codex_cli` | **Linear local fallback**: executes identical disk state machine, `/gemini-app` Tab A dispatch (`ego-browser` fallback) + local scripts, and sequential stage gates without Swarm. |

**Hard Rules under `orchestrator_host: "gemini_app"`**:
1. Prefix every `@mac` shell command with `PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"`.
2. **Never invoke `/gemini-app` or `ego-browser` for Stage 1 Tab A**: execute Tab A natively in cloud Gemini Task Mode and write clean prose directly to `<task_dir>/_drafts/draft_neon.md` (zero thinking stream) plus `<task_dir>/_drafts/draft_neon_urls.json` (each item containing `rawHref`, `unwrappedHref`, `anchorText`, `contextSnippet`), recording `tab_a_channel: "cloud_native"`.
3. Call `harvest_gemini_url.py --mode tab-b` (5s read-only) via `@mac` solely when `--deep` is explicitly enabled and the user supplies a Tab B `/app/<chatId>` URL.
4. Run local `prep_audit.py`, `merge_ledger.py`, `finalize_obsidian.py`, and `validate_report.py` via `@mac` across Stages 2 - 4. Stage 3 supplementation MUST penetrate `.gov`, official, exchange, or institutional research PDFs; **forbid citing commercial portal reprints (Sina, Sohu, 163, Tencent, Ifeng, Eastmoney news) as `Grade A` verdict evidence**.

## 1. Activation, Modes & Non-Trigger Boundaries

- **Activate when**: the task requires broad primary-source and institutional-research verification, adversarial second-order deepening, anti-false-precision modeling, and traceable citation synthesis.
- **Dual Mode Selection**:
  - **`Standard Mode` (default)**: Compiles `intent_brief.md` + `prompt_neon.md`, runs Tab A (`gemini_app_dispatch` via `/gemini-app` default under `antigravity`/`codex_cli`, `ego-browser` `task_mode` fallback if unmounted/unavailable, or `cloud_native` under `gemini_app`), and advances straight through Stages 2 - 4.
  - **`Deep Mode` (explicit)**: Triggered by `deep mode`, `--deep`, `走深度研究`, or `双初稿`. Compiles `intent_brief.md`, `prompt_neon.md`, and `prompt_dr.md`, copies `prompt_dr.md` via `pbcopy` and prints it verbatim in chat, completes Tab A, pauses cleanly at `WAITING_FOR_TAB_B` (zero idle workers), then harvests the user-returned Deep Research URL / `.docx` / `.md` / clipboard in 5 seconds before Stages 2 - 4.
  - **Control Flags**: `--raw` copies user text verbatim (`prompt_mode: "raw"`); `--resume <task_dir> <tab_b_input>` resumes a paused `Deep Mode` task across sessions; `--host <name>` overrides host detection.
- **Yield immediately when**: the request is a 1 - 2 step lookup, coding/refactoring, file format conversion (`docx`/`xlsx`/`pptx`/`pdf`), or invokes a domain-locked skill (`hv-analysis`, `dd-research`, `financial-analysis`, `lease-project-scan`, `credit-analysis`, `price-application`).

## 2. Runtime Roles, Model Pinning & Token Isolation

Enforce **1 Task = 1 Fresh Session**. All heavy extraction, URL grading, ledger merging, Obsidian block-link compilation, and exit-gate checks run via five local Python 3 stdlib scripts (`./scripts/`).

| Runtime Role | Model Pin & Lifecycle (`antigravity` Swarm / Subagent) | Strict Responsibility & Context Boundary |
| :--- | :--- | :--- |
| **Main Brain** | Active primary model (`Neon XHigh` / `Neon High`) | Enforces disk-artifact handoffs across stages: owns Step 0 host detection, Stage 0 compilation, Stage 1 `/gemini-app` dispatch, local `./scripts/*.py` runs, Stage 2.5 sole final A/B arbitration, and Stage 4 sandwich drafting (under `antigravity`, delegates raw draft reading to `worker-audit`; under `gemini_app`/`codex_cli`, reads drafts in bounded slices linearly). |
| **`worker-browser`** | `swarm` (`gemini-helium-medium`, `workspace="inherit"`; `invoke_subagent`: `Gemini Helium (Medium)`), 2 - 5 turns, kill immediately | Fallback only under `antigravity`: (1) Stage 1 `ego-browser` Tab A fallback solely when `/gemini-app` is unavailable or directory is unmounted; (2) live DOM fallback solely on Tab B `exit 30`. Each `ego-browser` call `<= 25`s. |
| **`worker-audit`** | `swarm` (`gemini-helium-medium`, `workspace="inherit"`; `invoke_subagent`: `Gemini Helium (Medium)`), **single-pass kill** | Pure mechanical extraction & surface Diff: reads raw draft(s) + `audit/url_summary.md`, writes `audit/claim_ledger.md`, `audit/mechanical_diff.md`, and `<= 30`-line digest. **Strictly forbidden from A/B grading; never re-woken after Stage 3.** |
| **`critic-adversary`** | `swarm` (`gemini-4-neon-xhigh`, `workspace="inherit"`), parallel 1 round (3 - 5 turns, kill) | Reads `<= 30`-line digest, `prompts/intent_brief.md`, and `audit/mechanical_diff.md`; executes bidirectional pressure-test (counter-mechanism + attacking "safe/settled" pillars); writes work-orders to `audit/debate_briefs/adversary.md`. |
| **`critic-method`** | `swarm` (`gemini-4-neon-xhigh`, `workspace="inherit"`), parallel 1 round (3 - 5 turns, kill) | Audits base rates, regime shifts, false precision, and missing institutional research (`1 - 2` `A-RESEARCH` orders); emits full A/B grade table for every item in `mechanical_diff.md` to `audit/debate_briefs/method.md`. |
| **`worker-fetch`** | `swarm` (`gemini-helium-medium`, `workspace="inherit"`; `invoke_subagent`: `Gemini Helium (Medium)`; 1 - 3 shards via `tasks` when `>= 4` targets), kill when done | Runs **once in Stage 3** (`<= 3` targets and `<= 10` turns per shard, parallel tool calls/turn); penetrates `A-DIRECT` + `A-RESEARCH` (`FinancialResearchReport`, `filetype:pdf` think-tank/PE-VC); writes 7-column cards to `audit/supplements/<target_id>.md`. |

**Governance Rules**:
1. **Model Verification**: Run `swarm(action="status")` right after spawning workers to confirm exact pins (`gemini-helium-medium` for mechanical workers; `gemini-4-neon-xhigh` for Stage 2.5 critics; when invoking subagents directly, pass `Model="Gemini Helium (Medium)"` for mechanical roles).
2. **Immediate Teardown**: Verify disk artifacts, then call `swarm(action="kill", ...)` immediately so zero idle workers linger across stages or pauses.

## 3. Disk Workspace & Local Script Suite

Create `<task_dir>` at `<workspace>/research/<task_slug>_<YYYYMMDD>/` (or `<appDataDir>/scratch/<task_slug>_<YYYYMMDD>/` when no workspace is active, or a user-specified path) for heavy intermediate artifacts (`prompts/`, `_drafts/`, `audit/`, `output/audit_diff_log.md`).
- **Obsidian Light Delivery Layer (for `[[wikilink]]` annotation)**: after `finalize_obsidian.py` + `validate_report.py` pass (`exit 0`), copy/mirror the final `<简洁研究标题>.md` (+ lightweight `assets/*.png` if any, using standard relative Markdown image links) into `$HOME/KnowledgeBase/00_Inbox/Reports/Research/<主题简称>-<YYYYMMDD>/` while keeping heavy audit drafts and logs in `<task_dir>`.

```text
<task_dir>/
├── research_state.md                 # v3.2.1 state machine metadata (host + channel)
├── prompts/
│   ├── intent_brief.md               # 5-slot intent + 4 universal zero-prior epistemic probes
│   ├── prompt_neon.md                # Tab A deduction prompt (zero micro-term degradation)
│   ├── brief_tab_a.md                # /gemini-app Task Mode dispatch brief wrapping prompt_neon.md
│   └── prompt_dr.md                  # Deep Mode only: Research Brief (auto-pbcopy + chat)
├── _drafts/
│   ├── draft_neon.md                 # Tab A Markdown (DONE & thinking stripped / cloud native)
│   ├── draft_neon_urls.json          # Unified Tab A URL records (4 keys)
│   ├── draft_dr.md                   # Deep Mode only: Tab B Markdown harvested in 5s
│   └── draft_dr_urls.json            # Deep Mode only: unified Tab B URL records
├── audit/
│   ├── url_summary.md                # Compact 2 - 6 KB 6-tier + portal-reprint summary
│   ├── urls_normalized.json          # Full deduped normalized URL registry
│   ├── claim_ledger.md               # Atomic claims -> auto-merged + GRADE_B_LOG_ONLY synced
│   ├── mechanical_diff.md            # Pure mechanical diff & <= 30-line executive digest
│   ├── debate_briefs/                # Stage 2.5 adversary.md & method.md (Neon XHigh)
│   ├── diff_and_targets.md           # Main Brain final A/B verdict & Stage 3 Target List
│   ├── verified_sources.json         # Sequential R01..Rnn verified sources (A-DIRECT/A-RESEARCH/B)
│   └── supplements/                  # Stage 3 evidence cards + optional verify_calc.py / _out.txt
└── output/
    ├── audit_diff_log.md             # Written first in Stage 4: full audit trail & B-grade items
    └── <简洁研究标题>.md               # Validated Obsidian-ready report (never generic final_report.md)
```

**Local Zero-Token Python 3 Stdlib Scripts** (resolve relative to this skill directory; shared [url_policy.py](./scripts/url_policy.py) centralizes URL normalization, purity, portal-reprint & 6-tier grading):
- [harvest_gemini_url.py](./scripts/harvest_gemini_url.py): Unified `tab-a-task` (ingests `/gemini-app` local `result.md` with trailing `DONE` & thinking-preamble stripping + URL extraction, or runs `ego-browser` fallback `420`s tiered poll) / `tab-a` / `tab-b` 5s harvester (strips Gemini collapsed sources drawers from `draft_dr.md` and tags `citationScope`: `body_cited` / `used_drawer` / `browsed_unused`; `exit 0` / `10` / `20` / `30`).
- [prep_audit.py](./scripts/prep_audit.py): Unwraps redirects, blocks site-search/listing pages from `A-DIRECT`/`A-RESEARCH`, isolates `browsed_unused` drawer noise, ranks by domain-agnostic `(scope, cross-draft, host-depth, recency)` with per-domain cap `<= 3`, and emits compact `url_summary.md` (`30`/`25`/`15` quotas + portal-reprint audit).
- [merge_ledger.py](./scripts/merge_ledger.py): Idempotently merges Stage 3 cards (blocking `UNVERIFIED`/`DROPPED`/listing URLs from `verified_sources.json`), honors `DRAFT_REUSE_UNFETCHED`/`FETCH_BLOCKED` for honest `fetched_ratio`, registers closed-terminal `access: "terminal"` (`[机构研报·终端]`), flags `is_portal_reprint`, and syncs `GRADE_B_LOG_ONLY` rows.
- [finalize_obsidian.py](./scripts/finalize_obsidian.py): Deterministic, idempotent, atomic compiler converting draft `[^Rxx]` footnotes into Obsidian Live Preview / Reading View bidirectional block links (`[[#^Rxx|[Rxx]]]` / table `\|` escape, `^pNN` / blank-line `^tNN` anchors, and exact `↩` backlink chains; `exit 0` / `10` / `20`).
- [validate_report.py](./scripts/validate_report.py): Automated 8-rule Stage 4 exit-gate validator (`exit 0` PASS, `exit 1` FAIL) enforcing URL purity (incl. shorteners, pseudo-homepages, duplicate ref URLs), `--verified-sources` provenance + `access: "terminal"` exemption, on-demand vertical `flowchart TB` Mermaid readability, compiled bidirectional block-link closure, and source-tier telemetry.

## 4. Execution State Machine

Read each linked reference manual before executing its stage.

### Stage 0 — Zero-Prior Compilation & Micro-Term Protection ([prompt-compiler.md](./references/prompt-compiler.md))
1. **Direct Run**: Compile immediately without approval pause (ask at most 1 question only when core subject is absent or mutually exclusive); support `--raw` verbatim passthrough.
2. **Zero Fact Injection + 4 Universal Probes + Micro-Term Zero-Degradation**: Anchor `截至 YYYY-MM-DD`, instantiate topic-relevant probes, preserve domain technical nouns verbatim, front-anchor public-disclosure research framing, and tune only non-technical recon verbs.
3. **Mode Branch**: `Standard Mode` writes `intent_brief.md` + `prompt_neon.md`; `Deep Mode` also writes `prompt_dr.md`, runs `pbcopy`, and prints it verbatim in chat. Initialize `research_state.md` (`stage: "STAGE_0"`).

### Stage 1 — Tab A `/gemini-app` Task Mode Dispatch & Deep Mode Handoff ([browser-playbook.md](./references/browser-playbook.md))
1. **Host Split**:
   - **`gemini_app` host**: Execute Tab A natively in cloud Task Mode, write `_drafts/draft_neon.md` & `_drafts/draft_neon_urls.json`, record `tab_a_channel: "cloud_native"`, skip `/gemini-app` dispatch and `ego-browser`.
   - **`antigravity` / `codex_cli` host (Default: `/gemini-app` Task Mode)**: Check mount via `gemini-app-run resolve-mount --dir "<task_dir>"`; write `prompts/brief_tab_a.md` wrapping `prompt_neon.md` verbatim (requiring clean prose, full `[title](url)` direct URLs, and trailing `DONE` into `result.md`); dispatch via `gemini-app` MCP `dispatch(dir="<task_dir>", brief_text=..., timeout=15)` (or CLI `gemini-app-run --dir "<task_dir>" --brief "<task_dir>/prompts/brief_tab_a.md" --timeout 15`); allow at most 1 `followup(conv_id, ...)` on `exit 16`/`17`/`124`; record `tab_a_channel: "gemini_app_dispatch"` and normalize `result.md` via `harvest_gemini_url.py --mode tab-a-task --input "<result_md_path>" --out-dir "<task_dir>"`. Only when `/gemini-app` is unavailable or target directory is unmounted, fall back to `ego-browser` (`worker-browser` on `gemini-helium-medium` + `harvest_gemini_url.py --mode tab-a-task --wait 420 --space-id <spaceId>`, plus at most 1 `Chat + Search Google` backup on `exit 30`).
2. **Mode Branch**: `Standard Mode` advances straight to Stage 2. `Deep Mode` sets `stage: "WAITING_FOR_TAB_B"`, confirms zero idle workers, pauses cleanly, then runs 5s `harvest_gemini_url.py --mode tab-b` upon user reply (`exit 0` advance; `exit 20` user sign-in; `exit 30` inspect `reason`/`preview_head_300` incl. `STALE_CLIPBOARD_PROMPT`, or 1 short-lived `worker-browser` on `gemini-helium-medium` under `antigravity`).

### Stage 2 — Zero-Token Pre-Wash & Single-Pass Mechanical Audit ([audit-protocol.md](./references/audit-protocol.md))
1. Run `prep_audit.py --task-dir <task_dir>` to emit per-tier `audit/url_summary.md` (`A-DIRECT` / `A-RESEARCH` / `B-SECONDARY` / portal-reprint audit) and `audit/urls_normalized.json`.
2. Under `antigravity`, spawn single-pass `worker-audit` (`gemini-helium-medium`) to write `audit/claim_ledger.md`, `audit/mechanical_diff.md` (including `UNSUPPORTED_LEAP` & `HIGH_CONVICTION_PILLAR` for `Standard Mode`), and `<= 30`-line digest with zero A/B grading, then **kill immediately**. Under `gemini_app`/`codex_cli`, follow the `Non-Swarm` bounded-slice linear branch in `audit-protocol.md`.

### Stage 2.5 — Adversarial Debate & A/B Arbitration ([audit-protocol.md](./references/audit-protocol.md))
1. Under `antigravity`, spawn parallel `critic-adversary` and `critic-method` (`gemini-4-neon-xhigh`, 1 round, 3 - 5 turns) over `<= 30`-line digest, `prompts/intent_brief.md`, and `audit/mechanical_diff.md`; kill both critics; Main Brain signs off `audit/diff_and_targets.md`.
2. Under `gemini_app` / `codex_cli`, execute the `Non-Swarm` single-file branch writing `audit/self_critique_and_targets.md` (counter-arguments + methodology/`A-RESEARCH` gaps + full A/B table + final target list).

### Stage 3 — Elastic `A-DIRECT` + `A-RESEARCH` Supplementation & Auto-Merge ([audit-protocol.md](./references/audit-protocol.md))
1. Budget: `6 - 8` high-leverage A-grade targets + up to `+2` emergency overflow (hard cap `10`) + 1 packed `URL_BATCH`. Keep Stage 2.5 counter-evidence, blank-jurisdiction primary sources, and `gildata_standard_tool/FinancialResearchReport` (`TERMINAL:` metadata, zero `mcp://`) + `filetype:pdf` think-tank/PE-VC reports top priority; use Tab B's `body_cited`/`used_drawer` pool strictly as an in-target first hop with 4 circuit breakers (`<= 15s`, `> 15 MB` skip/`<= 10`p slice, scanned-PDF guard, `> 18m` version check) and honest `DRAFT_REUSE_UNFETCHED` flagging; forbid commercial portal reprints as sole Grade A basis.
2. Under `antigravity`, dispatch `worker-fetch` shards (`gemini-helium-medium`, `<= 3` targets, `<= 10` turns/shard) and kill on completion; under `gemini_app`/`codex_cli`, run cloud/local retrieval linearly to write 7-column cards. Run `merge_ledger.py --task-dir <task_dir>` (confirming `remaining_pending == 0` and noting `fetched_ratio`) plus optional `verify_calc.py`.

### Stage 4 — Sandwich Drafting, On-Demand Causal Mermaid & Exit Gate ([audit-protocol.md](./references/audit-protocol.md))
1. Write `output/audit_diff_log.md` first (indexed strictly by `ClaimID` + raw URL, decoupled from final `Rxx` numbering); re-read `prompts/intent_brief.md` to draft a 15 - 25 line《章节与判断句骨架》.
2. Draft `output/<简洁研究标题>.md` (use a clean, concise topic title without redundant `深度研究报告` suffix or generic `final_report.md` so Obsidian displays it directly as the note title) disclosing `fetched_ratio` in the top metadata line, with body audit invisibility, bold thesis-led subheadings, executive summary inheriting `[待核验]`, distinct chapters and chronologically ascending sample tables per independent technology route/entity, thesis-locked Steelman 《对立叙事审视》, real anti-false-precision Markdown table, on-demand vertical `flowchart TB` causal Mermaid (`<= 14` nodes, `<br/>` labels `<= 36` visual units/line) when multi-actor/cross-time causal chains benefit from visualization, clean draft `[^R01]` citations, `## 研究底稿与稽核追踪索引` second-to-last, and `## 参考文献与权威信源全索引` as the final `## ` heading.
3. Run `finalize_obsidian.py --report <task_dir>/output/<简洁研究标题>.md`, then `validate_report.py --report <task_dir>/output/<简洁研究标题>.md` (auto-probing `../audit/verified_sources.json` for URL provenance and `access: "terminal"` exemption), verify `exit 0` (8/8 rules), and set `stage: "DONE"` and `validation_passed: true`.

## 5. `research_state.md` v3.2.1 Template & Script CLI Quick Reference

```yaml
topic: "<subject>"
cutoff_date: "<YYYY-MM-DD>"
orchestrator_host: "antigravity | gemini_app | codex_cli"
tab_a_channel: "gemini_app_dispatch | task_mode | chat_search_google | cloud_native"
run_mode: "standard | deep"
prompt_mode: "compiled | raw"
stage: "STAGE_0 | STAGE_1_TAB_A | WAITING_FOR_TAB_B | STAGE_1_TAB_B | STAGE_2 | STAGE_2_5 | STAGE_3 | STAGE_4 | DONE"
ego_space_id: null
tab_a_chat_url: ""
tab_b_input_type: "url | docx | markdown | clipboard | none"
tab_b_source_ref: ""
stage3_targets_count: 0
stage3_overflow_used: 0
validation_passed: false
```

```bash
# Stage 1 Tab A primary (/gemini-app result.md -> _drafts/draft_neon.md + _urls.json)
python3 <skill_dir>/scripts/harvest_gemini_url.py --mode tab-a-task --input "<result_md_path>" --out-dir "<task_dir>"

# Stage 1 Tab A ego-browser fallback (--wait 420) / Tab B 5s harvest (--mode tab-b)
python3 <skill_dir>/scripts/harvest_gemini_url.py --mode tab-b --input "<url|path|clipboard>" --out-dir "<task_dir>"

# Stage 2 pre-wash (6 tiers + portal-reprint warning) & Stage 3 auto-merge (GRADE_B_LOG_ONLY sync)
python3 <skill_dir>/scripts/prep_audit.py --task-dir "<task_dir>"
python3 <skill_dir>/scripts/merge_ledger.py --task-dir "<task_dir>"

# Stage 4 deterministic Obsidian bidirectional block-link compilation + 8-rule exit gate
python3 <skill_dir>/scripts/finalize_obsidian.py --report "<task_dir>/output/<简洁研究标题>.md"
python3 <skill_dir>/scripts/validate_report.py --report "<task_dir>/output/<简洁研究标题>.md"
```

**Swarm / Subagent Worker Brief Contracts (`antigravity` Host)**:
- **`worker-browser` (`gemini-helium-medium` / `Gemini Helium (Medium)`, 2 - 5 turns)**: Fallback only — follow [browser-playbook.md](./references/browser-playbook.md) short pulses (`<= 25`s) when `/gemini-app` is unavailable/unmounted (Task Mode or single `Chat + Search Google` backup) or on Tab B `exit 30` DOM drift; return compact JSON (`<= 10` lines) and await immediate kill.
- **`worker-audit` (`gemini-helium-medium` / `Gemini Helium (Medium)`, single-pass kill)**: Read `_drafts/draft_neon.md`, `_drafts/draft_dr.md` (if present), and `audit/url_summary.md`; write `audit/claim_ledger.md` and `audit/mechanical_diff.md` with zero open-web search and zero A/B grading; return `<= 30`-line digest and await immediate kill.
- **`critic-adversary` (`gemini-4-neon-xhigh`, parallel 1 round)**: Pressure-test the `<= 30`-line digest, `prompts/intent_brief.md`, and `audit/mechanical_diff.md` bidirectionally; write executable work-orders to `audit/debate_briefs/adversary.md`.
- **`critic-method` (`gemini-4-neon-xhigh`, parallel 1 round)**: Audit base rates, regime shifts, false precision, and missing institutional research (`1 - 2` `A-RESEARCH` orders) plus emit the full A/B grade table covering every item in `audit/mechanical_diff.md` to `audit/debate_briefs/method.md`.
- **`worker-fetch` (`gemini-helium-medium` / `Gemini Helium (Medium)`, 1 - 3 shards, `<= 3` targets & `<= 10` turns/shard)**: Verify A-grade targets, `FinancialResearchReport`, `filetype:pdf` think-tank/PE-VC reports, and `URL_BATCH` items (zero commercial portal reprints as Grade A); write 7-column evidence cards to `audit/supplements/<target_id>.md`.

## 6. Final Verification Checklist

### Common Gates (All Hosts)
- [ ] Step 0 recorded `orchestrator_host` and `tab_a_channel` (`antigravity`/`codex_cli` defaulted to `/gemini-app` `gemini_app_dispatch`, or fell back to `tab-a-task` with `space_closed: true`; `gemini_app` host used `cloud_native`).
- [ ] `prep_audit.py` emitted per-tier `A-DIRECT`/`A-RESEARCH`/`B-SECONDARY` quotas & `portal_reprints_count`; `merge_ledger.py` blocked `UNVERIFIED`/`DROPPED`, recorded `fetched_ratio`, and reported `remaining_pending == 0`.
- [ ] Stage 3 penetrated `A-DIRECT` + `A-RESEARCH` with zero commercial portal reprints as sole Grade A basis; `output/audit_diff_log.md` indexes entries by `ClaimID` + raw URL.
- [ ] Stage 4 disclosed `fetched_ratio`, compiled bidirectional block links via `finalize_obsidian.py`, passed `validate_report.py` (`exit 0`, provenance & on-demand `flowchart TB` Mermaid checks), and set `DONE` + `validation_passed: true`.

### Antigravity Swarm-Specific Gates
- [ ] Single-pass `worker-audit` (`gemini-helium-medium`) killed right after disk write with zero A/B grading.
- [ ] Parallel `critic-adversary` & `critic-method` (`gemini-4-neon-xhigh`) completed debate + A/B table and killed; `worker-fetch` (`gemini-helium-medium`) queried `FinancialResearchReport` / `filetype:pdf` and all workers torn down cleanly.
