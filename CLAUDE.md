# CLAUDE.md

## Local Skill Management

- Treat `~/Developer/codex-skills` as the git source of truth for user-developed Codex skills.
- Treat `~/.codex/skills` as runtime-only. Entries there should be symlinks into this repository.
- Do not leave newly created or modified local skills only under `~/.codex/skills` or random working directories.
- If a skill is created elsewhere, adopt it into `skills/<skill-name>/` here, then relink `~/.codex/skills/<skill-name>`.

