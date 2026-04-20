# AGENTS.md

## Skill Source Of Truth

- User-developed Codex skills must live in this repository under `skills/<skill-name>/`.
- Runtime discovery still happens through `~/.codex/skills`, but entries there must be symlinks pointing to this repository.
- If a skill is created anywhere else, including from another repo thread using `skill-creator`, move or adopt it into `~/Developer/codex-skills/skills/<skill-name>/` before considering the work complete.
- After any local skill change, refresh the runtime symlink under `~/.codex/skills/` so Codex is executing the repo-managed version.

## Preferred Workflow

1. Edit the skill in this repository.
2. Run any validation or smoke checks needed.
3. Refresh runtime symlinks with `scripts/link-runtime-skills.sh`.
4. Commit and push from this repository, not from `~/.codex/skills`.

