# AGENTS.md

> Note: `GEMINI.md` in this repository is a relative symlink to this file (`GEMINI.md -> AGENTS.md`).

## Skill Directory Architecture (Source of Truth)

All user-developed or user-modified skills have **one canonical source of truth**:

```text
[1. 唯一真身 / 写代码与 Git 备份目录]
~/Developer/codex-skills/skills/<skill-name>/
        │
        ├──▶ symlink ──▶ [2. 冷仓库 / 全量总陈列柜]
        │                 ~/.skills-manager/skills/<skill-name>
        │                         │
        │                         ├──▶ symlink ──▶ [3. Antigravity 热列表（仅高频）]
        │                         │                 ~/.gemini/config/skills/<skill-name>
        │                         │
        │                         └──▶ symlink ──▶ [4. Codex 读取目录]
        │                                           ~/.codex/skills/<skill-name>
        └──────────▶ 也可直接软链到 ─────────────────┘
```

### Daily Cheat Sheet

| Scenario | Where to Create / Edit the Real Files | How Other Directories Point to It |
| :--- | :--- | :--- |
| **1. Build a new self-authored skill** | Create under `~/Developer/codex-skills/skills/<new-skill>/` | Symlink from `~/.skills-manager/skills/<new-skill>` to the repo dir; symlink `~/.gemini/config/skills/<new-skill>` to the cold repo if high-frequency auto-trigger is needed; symlink `~/.codex/skills/<new-skill>` for Codex. |
| **2. Modify an existing self-authored skill** | Edit directly inside `~/Developer/codex-skills/skills/<skill-name>/` | Do nothing else; cold repo, Antigravity hot list, and Codex all follow symlinks and immediately pick up changes. |
| **3. Install an unmodified third-party skill** | Place real files in cold repo `~/.skills-manager/skills/<skill-name>/` | Symlink from `~/.gemini/config/skills/` or `~/.codex/skills/` when needed; move into `~/Developer/codex-skills/skills/` only if you fork/customize it for versioned backup. |

### Guardrails

- **Never place edited real copies inside `~/.gemini/config/skills/` or `~/.codex/skills/`**; both directories store symlinks only.
- If a self-authored skill is created elsewhere (for example via `skill-creator`), move it into `~/Developer/codex-skills/skills/<skill-name>/` and replace runtime entries with symlinks before finishing.
- Commit and push exclusively from `~/Developer/codex-skills` (never from `~/.codex/skills`, `~/.skills-manager/skills`, or `~/.gemini/config/skills`).

## Preferred Workflow

1. Edit the skill under `skills/<skill-name>/` in this repository.
2. Run validation and unit tests.
3. Refresh symlinks when adding a new skill:
   - Cold repo & Antigravity hot list: `scripts/link-antigravity-skills.sh [--hot] <skill-name>`
   - Codex runtime symlinks: `scripts/link-runtime-skills.sh <skill-name>`
4. Commit and push from this repository.
5. For upstream-hosted external skills excluded via Scheme B `.gitignore`, follow [docs/external-skills-redeploy.md](docs/external-skills-redeploy.md) when setting up a new machine.
