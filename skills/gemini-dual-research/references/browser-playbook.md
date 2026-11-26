# Stage 1 & 2b: Resilient `ego-browser` v2.1 Playbook for Gemini App (Reload-First)

Target runtime: `worker-browser` (`gemini-4-hydrogen-medium`) driving `ego-browser nodejs <<'EOF' ... EOF`.

## 1. Verified `ego-browser` v2 API & Anti-Hallucination Invariants

- **Modern Object API (Tested & Verified)**:
  - Use `const ts = await taskSpace(NAME_OR_ID)` (`ts.spaceId`, `ts.pages()`, `ts.newPage()`, `ts.page('p1')`, `ts.tabs()`). Avoid deprecated legacy helpers (`openOrReuseTab`, bare `cdp`).
  - Use `await page.goto(url, { waitUntil: 'load', timeout: 25000 })`, `await page.reload({ waitUntil: 'load', timeout: 25000 })`, `await page.snapshot({ scope })`, `await page.evaluate(String.raw\`(() => { ... })()\`)`, `await page.click(sel, { label })`, `await page.keyboard.type/paste/press`.
  - **Time Units**: `wait(sec)` takes **seconds**; `page.goto(..., { timeout })` and `page.click` retry internals use **milliseconds** (`25000`).
  - **Pure ESM**: Use `import fs from 'node:fs'` when needed inside Node heredocs; never mix `require(...)` with top-level `await`.
- **Short-Pulse Execution Law (`<= 25`s Synchronous Commands)**:
  - Strictly FORBID multi-minute `for` loops (such as `for (let i = 0; i < 36; i++) await wait(5)`) inside `run_command`. Commands running past `WaitMsBeforeAsync` turn into background tasks and frequently induce turn-boundary `<SYSTEM_MESSAGE>` hallucinations in `Hydrogen` workers.
  - Every `ego-browser` heredoc MUST complete synchronously within `<= 25` seconds. Orchestrator owns multi-minute wait cadence via native `schedule`.
- **Verified Screenshot Syntax**:
  - Capture screenshots via the explicit top-level helper only (never call nonexistent Playwright methods on `page`):
    ```javascript
    await switchTab(page.targetId)
    await captureScreenshot('/abs/path/tab_b_error.png')
    ```
- **Auth & Handoff**: Never pre-check `which ego-browser` or bypass login/2FA/CAPTCHA; immediately call `await handOffTaskSpace(ts.spaceId)` on auth gates and resume only with explicit human confirmation via `await takeOverTaskSpace(ts.spaceId)`.

## 2. Dual-Tab Setup, Backdrop Clearing & Native Send Verification

```javascript
const ts = await taskSpace('gemini dual research')
let pages = await ts.pages()
let pageB = pages[0] || await ts.newPage()
await pageB.goto('https://gemini.google.com/app', { waitUntil: 'load', timeout: 25000 })
let pageA = pages[1] || await ts.newPage()
await pageA.goto('https://gemini.google.com/app', { waitUntil: 'load', timeout: 25000 })
await wait(2)
cliLog(JSON.stringify({ spaceId: ts.spaceId, tabB: pageB.targetId, tabA: pageA.targetId, pB: pageB.label, pA: pageA.label }))
```

**Mandatory Pre-Action Backdrop Helper** (prevents `.cdk-overlay-backdrop-showing` pointer interception):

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

**Mandatory Write-Probe + Native Send + 5-Second URL Lock Check**:
1. Focus `const composerSel = 'div[contenteditable="true"][aria-label*="Enter a prompt"], rich-textarea div[contenteditable="true"]'`.
2. Run 1-word write-probe (`type('probe')`, verify DOM `.innerText` contains `'probe'`, clear with `Meta+a` -> `Backspace` + empty fallback).
3. Load prompt file on host via `fs.readFileSync(...)`, paste via `await page.keyboard.paste(promptText)`, verify `.innerText.length >= promptText.length * 0.9`.
4. **Always use native `await page.click('button[aria-label="Send message"]')`** (never synthetic `btn.click()`, which silently fails to submit in Angular).
5. **Wait `5` seconds and lock persisted chat URL**: verify composer `.innerText.trim().length < 20` AND capture `location.href` (`/app/<chatId>`). Save `tab_b_chat_url` (or `tab_a_chat_url`) into `research_state.md`.

## 3. Tab B (`Deep Research`) Reload-First Protocol, 3 / 5.5 / 8 Min Schedule & Fast-Fail Error Rule

Verified UI selectors & full 4-pattern error regex:
- Model picker: `button[aria-label*="Open mode picker"]`; items: `[role="menuitemradio"], [role="menuitem"], .mat-mdc-menu-item`.
- Tools: `button[aria-label="Upload & tools"]` -> `More tools` -> `[role="menuitemcheckbox"], [role="menuitem"]` matching `/Deep\s*research|深度研究/i`; active chip verified via `button[aria-label*="Deselect Deep research"]`.
- **Full 4-Pattern Error Regex**: `/Sorry, something went wrong|I seem to be encountering an error|having a hard time fulfilling|An error occurred|Try again/i`

**3-Attempt Explicit Ladder (Hard Cap = 3 Chats Max, Zero `Auto`)**:
1. Attempt 1: **`4 Neon` + Thinking `High` + `Deep research`**
2. Attempt 2: **`4 Neon` + Thinking `Medium` + `Deep research`**
3. Attempt 3: **`4 Hydrogen` + Thinking `High` + `Deep research`**

Delete each confirmed dead chat from the Gemini sidebar (`More options` -> `Delete` -> confirm) before opening a fresh `/app` page for the next attempt.

**Per-Attempt Plan Hydration Schedule (Applies identically to Attempts 1, 2, and 3)**:
1. **`T = 0` (`+5`s)**: Select the attempt's explicit model + `Deep research`, submit `prompt_dr.md`, wait `5`s to lock `tab_b_chat_url` (`/app/<chatId>`), increment `tab_b_chats_created`, and stagger Tab A (`4 Neon + High`) at `+8 - 10`s.
2. **Pulse 1 (`T = 3.0` min / `+180`s, `schedule DurationSeconds=180`)**: Switch to Tab B. Reload first (`await pageB.goto(tabBChatUrl, { waitUntil: 'load', timeout: 25000 })` + `wait(2)`, skipping reload only if `Start research` / `开始研究` is already visible), then inspect.
3. **Pulse 2 (`T = 5.5` min / `+330`s, `schedule DurationSeconds=150`)**: Reload first -> wait `2`s -> inspect.
4. **Pulse 3 (`T = 8.0` min / `+480`s, `schedule DurationSeconds=150`)**: Reload first -> wait `2`s -> inspect. Whenever `Start research` / `开始研究` appears on any pulse, click it directly (v1 policy: skip `Edit plan`), confirm active crawling state, and enter Section 6 `3.5`-min polling. If `Start research` still has not appeared by `T = 8.0` min, delete the dead chat from the sidebar and advance to the next attempt.

**Explicit Error-Message Handling Rule (Reload-to-Confirm -> Immediate Fast-Fail)**:
Whenever any of the 4 error strings appears on a pulse (even at Pulse 1 `T = 3.0` min or Pulse 2 `T = 5.5` min):
1. Execute `pageB.goto(tabBChatUrl)` / `pageB.reload()` + wait `2`s to distinguish transient SSE disconnects from server-persisted failures:
   - If post-reload reveals `Start research` / `开始研究` -> click immediately.
   - If post-reload restores active planning (`生成研究计划` / `正在生成计划中` with error gone) -> keep waiting on the `3 / 5.5 / 8` min schedule.
2. **Post-Reload Persistent Error = Immediate Fast-Fail**: If any of the 4 error strings **remains after reload**, Google's server has permanently terminated that chat turn. Do NOT wait out the remaining minutes up to `T = 8.0` min; immediately delete that dead chat (`More options -> Delete`) and advance to the next attempt (`Attempt 1 -> Attempt 2 -> Attempt 3`).
3. **Exhaustion After Attempt 3**: Stop creating Gemini chats, confirm `_drafts/draft_neon.md` (`> 500` bytes) is saved on host disk, capture `/abs/path/tab_b_error.png` via `switchTab` + `captureScreenshot`, and escalate to the Orchestrator & user. When post-reload failures repeat `having a hard time fulfilling`, explicitly flag `"possible content/policy refusal or account/proxy block"` so the user can reword or issue `主动降级` (local 3-worker deep-crawl `_drafts/draft_dr_local.md`).

## 4. Tab A (`4 Neon + High`) Parallel Overlap, Reload-First & Zero Deadlock

1. **Parallel Overlap Window**: Submit `prompt_neon.md` on Tab A (`4 Neon + High`) **`8 - 10` seconds after Tab B submits `prompt_dr.md`** (running concurrently inside Tab B's `2 - 3` min plan-generation window rather than blocking until Tab B succeeds).
2. Persist `tab_a_chat_url` after 5s post-send verification; Orchestrator schedules checks at `+45`s and `+90`s.
3. **Reload-First Stall Recovery**: If at `>= 45`s Tab A stays `<= 60` chars (such as `正在搜索网络`) OR shows any of the 4 error strings, **first execute `await pageA.reload({ waitUntil: 'load', timeout: 25000 })`** on `tab_a_chat_url` to pull completed server output before retrying once on a fresh `/app` page (deleting the dead chat if visible).
4. **Zero Deadlock Guarantee**: Harvest `_drafts/draft_neon.md` and `_drafts/draft_neon_urls.json` on host disk as soon as Tab A finishes; Tab B errors must NEVER prevent Draft A harvest before alerting the user.

## 5. Host-Verified Harvest (Shell Redirection + Python Unwrap + Byte Gate)

Use verified shell redirection + host Python extraction for Tab A (`model-response`) and Tab B (`deep-research-immersive-panel, immersive-panel, extended-response-panel` anchored by `button[aria-label="Close panel"]`):

1. Expand collapsed `Sources` / `Learn more` / `参考` drawers inside the response/panel, serialize clean Markdown + collect every `{ anchorText, rawHref, contextSnippet }`, and emit wrapped JSON:
   ```bash
   ego-browser nodejs <<'EOF' > <task_dir>/_drafts/_raw_tab_x.out 2>&1
   // ... print '===BEGIN_JSON===\n' + JSON.stringify({ markdown, anchors, headingCount, meta }) + '\n===END_JSON==='
   EOF
   ```
2. Synchronously run `python3` on host to parse markers, unwrap `google.com/url?q=`, classify URLs (`DIRECT_WEBPAGE`, `DOMAIN_ONLY`, `OPAQUE_REDIRECT`), write `_drafts/draft_{neon,dr}.md` and `_drafts/draft_{neon,dr}_urls.json`, remove `_raw_tab_x.out`, verify `test -s <md> && wc -c <md> <json>` > 500 bytes, and reply to Orchestrator with paths + metrics (`<= 25` lines).
3. Orchestrator independently runs `wc -c` via `run_command` before entering Stage 2a or Stage 2b.

## 6. Silent 3.5-Min Active Polling, Active Degradation & Dedicated Teardown

- **Silent Active Polling (`不截图、不告警，just wait`)**: Once `Start research` / `开始研究` is clicked and Deep Research enters active execution:
  - Schedule polling strictly every **`3.5` minutes (`DurationSeconds=210`)**.
  - **Zero hard wall-clock timeout cap; NO screenshots and NO progress-stall alerts (`just wait`)**.
  - On each `210`s pulse, check completion (`hasCopy=true` / `I've completed your research` / immersive panel ready). If DOM looks disconnected or stale, silently run `await pageB.goto(tabBChatUrl, { waitUntil: 'load', timeout: 25000 })` / `pageB.reload()` to hydrate server state and keep waiting until completion (or explicit human `主动降级`).
- **Sole Hard Stop (Auth Gate)**: If redirected to login / 2FA / CAPTCHA (`accounts.google.com`), call `await handOffTaskSpace(TASK_ID)` for manual authentication.
- **Human-Only Active Degradation (`主动降级`)**: Executed ONLY on explicit human instruction -> record `degraded_mode: true (human-initiated)` and route via local 3-worker multi-hop deep-crawl fallback (`_drafts/draft_dr_local.md`) -> Stage 2b -> Stage 2.5 -> Stage 3 -> Stage 4.
- **Dedicated Final Teardown**: After Stage 4 exit-gate passes, run a standalone heredoc containing only:
  ```javascript
  const res = await completeTaskSpace(TASK_ID, { keep: false })
  cliLog(JSON.stringify(res))
  ```
  Confirm `{"done":true}`.
