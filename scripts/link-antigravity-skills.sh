#!/usr/bin/env bash
set -euo pipefail

# Link repo-managed skills into the cold repository (~/.skills-manager/skills/)
# and optionally into the Antigravity hot list (~/.gemini/config/skills/).
# Usage:
#   scripts/link-antigravity-skills.sh [--hot] <skill-name> [skill-name ...]
# Without --hot, updates cold-repo symlinks only (and refreshes existing hot symlinks).

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE_ROOT="$REPO_ROOT/skills"
COLD_ROOT="${HOME}/.skills-manager/skills"
HOT_ROOT="${HOME}/.gemini/config/skills"

ADD_HOT=false
SKILLS=()
for arg in "$@"; do
  if [ "$arg" = "--hot" ]; then
    ADD_HOT=true
  else
    SKILLS+=("$arg")
  fi
done

mkdir -p "$COLD_ROOT" "$HOT_ROOT"

if [ "${#SKILLS[@]}" -eq 0 ]; then
  while IFS= read -r skill; do
    SKILLS+=("$skill")
  done < <(find "$SOURCE_ROOT" -mindepth 1 -maxdepth 1 -type d -exec basename {} \; | sort)
fi

for skill in "${SKILLS[@]}"; do
  src="$SOURCE_ROOT/$skill"
  cold_dest="$COLD_ROOT/$skill"
  hot_dest="$HOT_ROOT/$skill"

  if [ ! -d "$src" ]; then
    echo "skip: $skill not found in $SOURCE_ROOT" >&2
    continue
  fi

  if [ -e "$cold_dest" ] && [ ! -L "$cold_dest" ]; then
    echo "warn: $cold_dest is a real directory (not a symlink); skipping to avoid overwrite" >&2
    continue
  fi
  ln -sfn "$src" "$cold_dest"
  echo "linked cold: $cold_dest -> $src"

  if [ "$ADD_HOT" = true ] || [ -L "$hot_dest" ]; then
    if [ -e "$hot_dest" ] && [ ! -L "$hot_dest" ]; then
      echo "warn: $hot_dest is a real directory (not a symlink); skipping hot link" >&2
      continue
    fi
    ln -sfn "$cold_dest" "$hot_dest"
    echo "linked hot:  $hot_dest -> $cold_dest"
  fi
done
