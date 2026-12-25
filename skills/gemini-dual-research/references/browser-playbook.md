# Stage 1: Tab A `/gemini-app` Dispatch, `ego-browser` Fallback & Deep Mode Harvest Playbook (v3.2.1)

v3.2.1 defaults Tab A under `antigravity` and `codex_cli` to local macOS **`/gemini-app`** (`gemini-app` MCP `dispatch` or `gemini-app-run` CLI driving `/Applications/Gemini.app` Task Mode) so Tab A runs with zero browser automation overhead, zero `worker-browser` tokens, and deterministic local `result.md` ingestion. `ego-browser` Task Mode (`worker-browser` on `gemini-helium-medium` + `scripts/harvest_gemini_url.py --mode tab-a-task`) stays intact as the controlled fallback when `/gemini-app` is unavailable or the target directory is unmounted, and as the 5-second Tab B URL harvester.

## 0. Host Pre-Routing Boundary

- **`orchestrator_host == "gemini_app"`**: **Skip Sections 1 and 2 entirely.** Execute Tab A natively in cloud Gemini Task Mode and write clean prose directly to `<task_dir>/_drafts/draft_neon.md` (zero thinking stream) plus `<task_dir>/_drafts/draft_neon_urls.json` (4 keys per entry: `rawHref`, `unwrappedHref`, `anchorText`, `contextSnippet`). Record `tab_a_channel: "cloud_native"` in `research_state.md`. Only enter Section 3.2 (single 5s read-only `--mode tab-b` call via `@mac`) when `--deep` is explicitly active and the user returns a Tab B `/app/<chatId>` URL.
- **`orchestrator_host in ("antigravity", "codex_cli")`**: Execute **Section 1 (Primary: `/gemini-app` Task Mode Dispatch)** first. Fall back to **Section 2 (`ego-browser` Task Mode)** ONLY when `/gemini-app` cannot run (e.g., non-macOS host, missing Accessibility permission `exit 10`, or unmounted directory `exit 13` that the user chooses not to connect).

## 1. Primary Tab A Channel — `/gemini-app` Desktop Task Mode Dispatch (`gemini_app_dispatch`)

### Step 1.1: Pre-Check Directory Mount & Write Dispatch Brief
1. Confirm `<task_dir>` (or its connected parent workspace) is mounted in `/Applications/Gemini.app`:
   ```bash
   gemini-app-run resolve-mount --dir "<task_dir>"
   ```
   - If the command confirms a connected mount, proceed directly to Step 1.2.
   - If unmounted (`exit 13`), either instruct the user to add the parent folder under Gemini App「设置 → 已连接的文件夹」 (or run `gemini-app-run prepare-pool --dir "<mounted_parent>" --count 2`), OR fall back immediately to Section 2 (`ego-browser`).
2. Write `<task_dir>/prompts/brief_tab_a.md` wrapping the verbatim text of `<task_dir>/prompts/prompt_neon.md` with explicit delivery rules:
   - Use Gemini App's built-in Google Search / Task Mode to conduct grounded research (no local `curl`/`pip` commands required);
   - Write clean, publication-grade Markdown prose directly into `result.md` inside `<task_dir>` (zero thinking-stream preamble);
   - Embed direct clickable Markdown links `[标题](https://...)` for every official filing, institutional report, and disclosure cited;
   - End `result.md` with a standalone `DONE` line on the very last line.

### Step 1.2: Dispatch via `/gemini-app` & Normalize Locally (`harvest_gemini_url.py`)
1. Prefer the `gemini-app` MCP tool when available (`dispatch(dir="<task_dir>", brief_text=<brief_tab_a_text>, timeout=15)`), or invoke the CLI:
   ```bash
   gemini-app-run --dir "<task_dir>" --brief "<task_dir>/prompts/brief_tab_a.md" --timeout 15
   ```
2. Route strictly by exit code / MCP outcome:
   - **`exit 0` (PASS)**: Read the returned `result.md` path (last stdout line or MCP return payload) and run local zero-token normalization & quality gate:
     ```bash
     python3 <skill_dir>/scripts/harvest_gemini_url.py \
       --mode tab-a-task \
       --input "<result_md_path>" \
       --out-dir "<task_dir>"
     ```
     The script strips the trailing `DONE` sentinel and any leaked thinking preamble, extracts every Markdown & bare URL into `_drafts/draft_neon_urls.json`, enforces the `> 500B` + `CANNED_REFUSAL` gate, and writes `_drafts/draft_neon.md`.
   - **`exit 16` / `17` / `124` (Incomplete `DONE` / Wait-Confirm / Timeout)**: Read partial `result.md` to verify progress, extract `conv_id` via `gemini-app-run status --all`, and execute **at most 1** continuation via `followup(conv_id="<conv_id>", dir="<task_dir>", text="请继续完成剩余章节并直接写入 result.md，最后一行写 DONE。", timeout=15)` (or `gemini-app-run --dir "<task_dir>" --conv-id "<conv_id>" --brief ...`). If partial `result.md` already passes `harvest_gemini_url.py` after continuation, proceed; otherwise escalate or fall back once to Section 2.
   - **`exit 10` (macOS Accessibility Missing)**: Report to user to enable Terminal & `gemini-ax-helper` under macOS「系统设置 → 隐私与安全性 → 辅助功能」, or fall back to Section 2 (`ego-browser`).
   - **`exit 13` (Unmounted Directory / No Slot)**: Guide user to mount parent folder / run `prepare-pool`, or fall back to Section 2 (`ego-browser`).
3. Record `tab_a_channel: "gemini_app_dispatch"`, `tab_a_chat_url: "<conv_id or result_md_path>"`, and `ego_space_id: null` in `research_state.md`.

## 2. `ego-browser` Fallback Channel & Verified v2 Invariants

Use this section ONLY when `/gemini-app` is unavailable/unmounted for Tab A, or when Tab B `exit 30` requires live DOM inspection.

### Verified `ego-browser` v2 Invariants
- **Modern Object API**: Use `const ts = await taskSpace(NAME_OR_ID)` (`ts.spaceId`, `ts.pages()`, `ts.newPage()`), `await page.goto(url, { waitUntil: 'load', timeout: 25000 })`, `await page.reload({ waitUntil: 'load', timeout: 25000 })`, `await page.evaluate(String.raw\`(() => { ... })()\`)`, `await page.click(sel, { label })`, and `await page.keyboard.type/paste/press`. Avoid deprecated helpers (`openOrReuseTab`, bare `cdp`).
- **Time Units & Pure ESM**: `wait(sec)` takes seconds; `goto`/`reload` timeouts take milliseconds (`25000`). Use dynamic `const fs = await import('node:fs')` inside heredocs; never mix `require(...)` with top-level `await`.
- **Short-Pulse Command Law (`<= 25`s Synchronous)**: Every `ego-browser nodejs` call MUST complete synchronously within `<= 25` seconds. Never run multi-minute loops inside an LLM turn; all multi-minute waits belong exclusively inside `scripts/harvest_gemini_url.py`.
- **Auth & CAPTCHA Boundary**: Never bypass login, 2FA, or CAPTCHA. On `accounts.google.com` or challenge forms, call `await handOffTaskSpace(ts.spaceId)` immediately, keep the browser space open, and wait for explicit user confirmation.

### Step 2.1: Submit Tab A Fallback & Lock URL (`antigravity` Short-Lived `worker-browser` / `codex_cli` Linear)
Under `antigravity`, Main Brain spawns `worker-browser` (`gemini-helium-medium`, `workspace="inherit"`; `invoke_subagent`: `Gemini Helium (Medium)`), verifies model via `swarm(action="status")`, and delegates ONLY submission + URL lock (2 - 5 turns, kill immediately). Under `codex_cli`, execute Steps 1 - 5 linearly in the local session without spawning Swarm workers:

1. Open fresh `https://gemini.google.com/app` inside a dedicated `taskSpace`.
2. Clear any Angular Material backdrop before every UI click:
   ```javascript
   async function clearOverlay(page) {
     const hasBackdrop = await page.evaluate(String.raw`!!document.querySelector('.cdk-overlay-backdrop-showing')`)
     if (hasBackdrop) {
       await page.keyboard.press('Escape').catch(() => {})
       await page.evaluate(String.raw`document.querySelector('.cdk-overlay-backdrop')?.click()`).catch(() => {})
       await wait(0.4)
     }
   }
   ```
3. **Switch to Native `Task` Mode**: Locate the segmented mode toggle `button.gem-segmented-button-action` whose text matches `Task`, click it cleanly, confirm `Task` active state (`aria-pressed="true"` / selected class), and verify the mode picker displays `Neon`.
4. **Zero `write-probe` + Human-Like Pause Submission**:
   - Focus composer (`div[contenteditable="true"][aria-label*="Enter a prompt"], rich-textarea div[contenteditable="true"]`) and assert empty state (zero `write-probe` typing/erasing);
   - Load `<task_dir>/prompts/prompt_neon.md` via `fs.readFileSync`;
   - Paste via `await page.keyboard.paste(promptText)` and assert `.innerText.length >= promptText.length * 0.9`;
   - **Mandatory human-like pause**: `await wait(1.0)`;
   - Click native **`await page.click('button[aria-label="Send message"]')`** (never synthetic `btn.click()`).
5. Wait `5` seconds, confirm composer `.innerText.trim().length < 20`, capture `location.href` (`/app/<chatId>`), and report `{ spaceId, tabAUrl, channel: "task_mode" }` back to Main Brain (`<= 10` lines).
6. Main Brain records `ego_space_id`, `tab_a_chat_url`, and `tab_a_channel: "task_mode"` in `research_state.md` and **immediately calls `swarm(action="kill", name="worker-browser")`** before starting harvest.

### Step 2.2: Pure-Local Tiered Wait, 3-Layer Thinking Strip & Teardown (`harvest_gemini_url.py`)
Main Brain executes a single local command (zero LLM polling turns, zero cache refill):

```bash
python3 <skill_dir>/scripts/harvest_gemini_url.py \
  --mode tab-a-task \
  --input "<tab_a_chat_url>" \
  --out-dir "<task_dir>" \
  --wait 420 \
  --space-id "<ego_space_id>"
```

- The script executes pure-local tiered sleeps `TASK_POLL_STEPS = (60, 60, 90, 90, 120)` truncated to `--wait` (default `420`s), running a short-pulse (`<= 35`s) `ego-browser` probe per step. It locates the tab matching `chatId`, tracks `has_navigated` and live `page.url()` so it only reloads once on the target chat (preventing `about:blank` reload loops), and assigns a process-unique fallback space name with `SIGTERM`/`SIGINT` handlers so `finally` always cleans up on interruption.
- Source-drawer expansion runs strictly inside `root`, excludes overly broad `learn more`, and checks `aria-expanded !== 'true'` so repeated polls never toggle drawers shut. Each probe applies **3-layer `spark-thinking-steps` stripping** (`contentRoot` narrowing -> `toMd()` process-UI blacklist -> Python 12,000-char `strip_thinking_preamble()` with legitimate-heading guard) while preserving `link-block` / `sources-list` / `sources-carousel-inline` anchors.
- Completion is detected strictly inside main content scope (`respEl || main`): `!hasSpinner && !hasStopBtn && (hasRemyFooter || hasCopyBtn)` where `hasCopyBtn` is restricted to message action bars (`aria-label*="Copy" i` / `复制`, excluding `pre`/`code-block`) and `hasStopBtn` negatively guards active `Stop`/`停止` buttons, with stripped `md_bytes > 500`. Exits immediately with `exit 20` on auth redirect (keeping space open), or `exit 30` on visible non-empty `spark-waiting-for-user-banner` (`TASK_WAITING_FOR_USER`), canned refusal (`CANNED_REFUSAL`), or timeout while still running (`TASK_STILL_RUNNING`).
- Destroys `taskSpace` in `finally` (except `exit 20`) and emits `===CLOSE_OK===` verification. Confirm stdout JSON shows `"ok": true`, `"space_closed": true`, `grounded_detected`, `task_completed`, and `md_bytes`; update `ego_space_id: null` in `research_state.md`.

### Step 2.3: Anti-Spam 1-Chat Hard Cap + `Chat + Search Google` Secondary Backup
- **Hard Cap**: Default to at most **1** new Tab A chat per task.
- **Controlled Single Backup Retry**: ONLY when `ego-browser` `--mode tab-a-task` exits `30` (`CANNED_REFUSAL`, `TASK_WAITING_FOR_USER`, `TASK_STILL_RUNNING`, or Task quota exhaustion), allow **at most 1** controlled downgrade retry:
  1. **Precision Anti-Accidental-Delete Rule**: Removing the failed chat from the sidebar is permitted **ONLY** after matching the exact `chatId` via `a[href*="<chatId>"]` belonging to the newly created `tab_a_chat_url`. If unmatched or ambiguous, leave the sidebar completely untouched and record the failed URL in `research_state.md`.
  2. Open a fresh `/app` page keeping the **`Chat`** segmented button selected; explicitly lock **`4 Neon` + Thinking `High`**; click **`Upload & tools`**, explicitly toggle **`Search Google`**, and verify the active `Search Google` chip is visible.
  3. Paste `prompt_neon.md` with zero `write-probe` + `await wait(1.0)` + native `Send message`, wait 5s to lock `/app/<chatId>`, kill `worker-browser`, record `tab_a_channel: "chat_search_google"`, and run:
     ```bash
     python3 <skill_dir>/scripts/harvest_gemini_url.py \
       --mode tab-a \
       --input "<backup_chat_url>" \
       --out-dir "<task_dir>" \
       --wait 90 \
       --space-id "<ego_space_id>"
     ```
  4. If the secondary backup also fails, stop immediately and escalate to the user with `reason` and `preview_head_300` (never loop retries or downgrade silently to unspecified modes).

## 3. Deep Mode Pause (`WAITING_FOR_TAB_B`) & 5-Second Direct Harvest

### Step 3.1: Clean Pause After Tab A (`Deep Mode` Only)
Once Tab A is saved to `_drafts/draft_neon.md` (`gemini_app_dispatch`, `cloud_native`, or `ego-browser` with `space_closed: true`):
1. Update `research_state.md` to `stage: "WAITING_FOR_TAB_B"` and `ego_space_id: null`.
2. Confirm zero active `swarm` workers remain (do **NOT** start Stage 2a early).
3. End the turn cleanly and instruct the user:
   - Tab A is saved (`md_bytes` reported) and any browser space is closed;
   - `prompt_dr.md` is already copied to clipboard (and printed above) for manual Gemini Deep Research execution;
   - When Deep Research finishes, reply with any one of three inputs (in this session or in a fresh session via `--resume <task_dir> <tab_b_input>`):
     1. The completed Gemini chat URL (`https://gemini.google.com/app/<chatId>`);
     2. A local exported `.docx` or `.md` file path;
     3. Copy the Deep Research report to clipboard and reply `"已复制"` (passed as `--input clipboard`).

### Step 3.2: 5-Second Direct Harvest & Exit-Code Routing
Upon receiving the user's Tab B input, Main Brain sets `stage: "STAGE_1_TAB_B"`, records `tab_b_input_type` & `tab_b_source_ref` in `research_state.md`, and runs:

```bash
python3 <skill_dir>/scripts/harvest_gemini_url.py \
  --mode tab-b \
  --input "<gemini_url|local_docx_or_md_path|clipboard>" \
  --out-dir "<task_dir>"
```

Route strictly by exact exit code:
- **`exit 0` (PASS)**: `_drafts/draft_dr.md` & `_drafts/draft_dr_urls.json` passed the triple quality gate (`URL` mode: `panel_matched == true`, `md_bytes > 4000` or `heading_count >= 3`, usable anchors `>= 5`; local `.docx`/`.md`/`clipboard`: `md_bytes > 1500`, optional `warning: "LOW_ANCHOR_COUNT"` non-blocking) and `taskSpace` is closed. Advance directly to Stage 2.
- **`exit 10` (`ARG_OR_ENV`)**: Fix invalid path, file extension, or missing local binary and rerun.
- **`exit 20` (`AUTH_REQUIRED`)**: Script already called `handOffTaskSpace(space_id)` and kept the window open. Ask the user to complete sign-in in that `ego-browser` window, then rerun the exact same command.
- **`exit 30` (`DOM_OR_GATE_FAILED`)**: Inspect `reason`, `md_bytes`, `panel_matched`, `anchors_count`, and `preview_head_300` from stdout JSON:
  - If `reason == "STALE_CLIPBOARD_PROMPT"`, the clipboard still contains `prompts/prompt_dr.md`; ask the user to copy the completed Deep Research report body and retry.
  - If the page shows a soft refusal or incomplete research plan, report `preview_head_300` to the user and ask for a completed URL or `.docx` export.
  - If DOM selectors drifted on a completed report (under `antigravity`), spawn **1 short-lived `worker-browser`** (`gemini-helium-medium`, 3 - 5 turns) to inspect the live page, extract the immersive panel into `_drafts/draft_dr.md` & `_drafts/draft_dr_urls.json`, verify `md_bytes > 4000` and `completeTaskSpace(spaceId, { keep: false })`, and **kill `worker-browser` immediately**.

## 4. Dedicated Teardown Invariant

Every browser session opened during Stage 1 fallback or Tab B harvest MUST be closed before entering Stage 2. When `worker-browser` is invoked for `exit 30` fallback, confirm its final standalone heredoc executes:

```javascript
try {
  const res = await completeTaskSpace(SPACE_ID, { keep: false })
  cliLog('===CLOSE_OK=== ' + JSON.stringify(res || { done: true }))
} catch (e) {
  if (/not found/i.test(String(e && e.message || e))) cliLog('===CLOSE_OK=== {"alreadyClosed":true}')
  else throw e
}
```

and prints `===CLOSE_OK===` before advancing to Stage 2.
