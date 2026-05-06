# Operability and Diagnostics

Use this file to verify that `web-access` is configured correctly and that a query session is actually working.

## What `web-access` Is

`web-access` drives the user's Chrome via Chrome DevTools Protocol.

- It usually works in a background tab.
- It can read DOM, navigate, click, scroll, screenshot, and close its own tabs.
- It is not a visible OS macro like 按键精灵.

Therefore, “is it working?” should be judged by browser-state evidence, not by watching the mouse move.

## Preflight

Run:

```bash
bash ~/.codex/skills/web-access/scripts/check-deps.sh
```

Expected success markers:

- `node: ok`
- `chrome: ok (port 9222)`
- `proxy: ready`

If any of these are missing, fix them before attempting authenticated-site work.

## Health Check

Run:

```bash
curl -s http://127.0.0.1:3456/health
```

Expected:

- JSON contains `"connected": true`

This proves the local proxy is talking to Chrome.

## Smoke Test

Run the bundled helper:

```bash
~/.codex/skills/dd-research/scripts/smoke-check.sh
```

What it verifies:

1. preflight succeeds
2. proxy health is connected
3. a background tab can be created
4. page title can be read through `/info` and `/eval`
5. a screenshot can be captured
6. the created tab can be closed cleanly

## Smoke Check Use Policy

- `public-web` static search only: smoke check optional
- dynamic page extraction: smoke check recommended
- `authenticated-web`: smoke check required once per session before first extraction
- if a successful smoke check already exists in-session, do not rerun unless browser health changed:
  - Chrome restarted
  - proxy restarted
  - login state changed
  - `/health` failed

## Public-Web Fallback Policy

When runtime `web-access` is unavailable for `public-web` live-page extraction:

- report the dependency failure clearly in the working notes or user-facing status
- continue with the standard approved public-web search path for source discovery
- use non-runtime public-web fetching only for directly reachable static pages that support source discovery or non-live verification without login or browser interaction
- if the needed fact depends on rendered DOM, gated interaction, or browser-state evidence, keep it as a documented gap instead of simulating extraction
- do not upgrade unsupported live-page claims into `主结论区` until runtime extraction is restored

## Task-Level Trace

For meaningful authenticated-site queries, keep at least:

- site entry URL or page path
- page title
- one screenshot or serialized DOM snippet
- blocker status, if any

This is how to tell whether the process actually worked.

## Standard Diagnostics for Logged-in Sites

Before blaming the automation, check:

1. Is the user already logged into the site in local Chrome?
2. If the user opens the target page manually, is the data visible?
3. When a background tab is created by `web-access`, does it inherit the session?
4. Does the site present captcha, slider, second-factor verification, or rate limiting?
5. If blocked, can the user clear the gate manually and let extraction resume?

## Failure Signatures

### `check-deps.sh` fails

Likely causes:

- Chrome not running
- remote debugging not enabled
- proxy not connected

### `/health` not connected

Likely causes:

- Chrome debugging port not reachable
- proxy crashed or never attached

### tab creation works, but page is logged out

Likely causes:

- user is not logged in
- site binds session to special interaction state
- site rejects background-tab session reuse

### page opens, but content is gated

Likely causes:

- captcha / slider / second-factor verification
- site-specific anti-bot controls

Default response:

- report the blocker
- ask the user to complete it in Chrome
- resume after the gate is cleared

## Low-Level Reference

If you need endpoint syntax, also read:

- [/Users/vamlevord/.codex/skills/web-access/references/cdp-api.md](/Users/vamlevord/.codex/skills/web-access/references/cdp-api.md)
