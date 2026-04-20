# Site Capability Matrix

Use this file when deciding what `web-access` can realistically do for each site.

## Operating Model

`web-access` is a browser-driving skill built on Chrome DevTools Protocol. It controls the same Chrome instance the user uses, usually through a background tab. It is not an OS-level mouse macro and it does not promise human-equivalent anti-bot evasion.

## Feasibility Scale

- `High`: usually workable for single-entity, low-frequency lookups
- `Medium`: often workable, but may require user assistance
- `Conditional`: can be attempted, but blockers are common and should be expected

## Matrix

| Site / Source | Typical Mode | Feasibility | Best Use | Common Blockers | Default Behavior |
| --- | --- | --- | --- | --- | --- |
| 企业官网 / 政府站 / 招投标站 / PDF公告 | public-web | High | facts, capacities, announcements, projects | dynamic pages, PDF structure | query directly and cite |
| 微信公众号文章 / 地方公众号文章 | public-web | Medium | news, recruitment, park updates | anti-scraping, truncated mirrors | use `web-access`, capture article text or screenshot |
| 企查查 | authenticated-web | High | single-entity structured lookup, visible fields, screenshots | login expiry, slider, anti-bot | attempt once, keep evidence, downgrade on block |
| 企业预警通 | authenticated-web | High | single-entity profile, risk/news discovery | login expiry, anti-bot, site-specific rendering | attempt once, keep evidence, downgrade on block |
| 中国执行信息公开网 | authenticated-web | Conditional | targeted lookup if user already has access | captcha, frequent verification, unstable result flows | assistive mode only; user clears gates if needed |
| 裁判文书网 | authenticated-web | Conditional | targeted case search if login/session works | captcha, second-factor, query limits, dynamic loading | assistive mode only; no bypass promises |
| 交易所 / 巨潮 / 港交所 / 官方公告平台 | public-web | High | filings, prospectuses, official disclosures | PDF parsing, redirects | preferred when available |

## Rules By Site Class

### High-feasibility sites

- Use normal background-tab browsing.
- Extract visible structured fields and preserve a screenshot when the result matters.
- Do not batch-query.

### Conditional sites

- Treat them as `assisted lookup`, not autonomous scraping.
- Attempt the query only if:
  - the site is allowed
  - the user is already logged in or can log in
  - the query is narrow and necessary
- If blocked:
  - stop
  - report the blocker precisely
  - ask the user to clear it in Chrome
  - continue only after access is restored

## Safety and Compliance

- Use only the user's own logged-in session.
- Do not perform bulk crawling or high-frequency extraction.
- Do not promise captcha solving, risk-control bypass, or hidden API exploitation.
- Keep the report explicit about which claims came from:
  - public sources
  - logged-in professional sites
  - user-supplied materials
