#!/usr/bin/env bash
set -euo pipefail

skill_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
skill_file="$skill_dir/SKILL.md"
runtime_link="$HOME/.codex/skills/qa"

test -f "$skill_file"
grep -q '^name: qa$' "$skill_file"
grep -q 'qa-orchestrator' "$skill_file"
grep -q 'Question Triage' "$skill_file"
grep -q 'Do Not Answer The Whole Pile' "$skill_file"
grep -q 'Thread With Questions Attached' "$skill_file"
grep -q 'Off-Thread Questions' "$skill_file"
grep -q 'Suggest ljg-think' "$skill_file"
grep -q 'Do Not Suggest ljg-plain By Default' "$skill_file"
grep -q 'Ask Whether To Use ljg-learn For Sedimentation' "$skill_file"
grep -q 'Prompt Builder' "$skill_file"
grep -q 'Do not include reasons' "$skill_file"
! grep -q 'Thread Detection' "$skill_file"

test -L "$runtime_link"
test "$(readlink "$runtime_link")" = "$skill_dir"
