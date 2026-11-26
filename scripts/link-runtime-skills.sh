#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE_ROOT="$REPO_ROOT/skills"
RUNTIME_ROOT="${HOME}/.codex/skills"
TIMESTAMP="$(date +%Y%m%d-%H%M%S)"

mkdir -p "$RUNTIME_ROOT"

if [ "$#" -gt 0 ]; then
  SKILLS=("$@")
else
  while IFS= read -r skill; do
    SKILLS+=("$skill")
  done < <(find "$SOURCE_ROOT" -mindepth 1 -maxdepth 1 -type d -exec basename {} \; | sort)
fi

for skill in "${SKILLS[@]}"; do
  src="$SOURCE_ROOT/$skill"
  dest="$RUNTIME_ROOT/$skill"

  if [ ! -d "$src" ]; then
    echo "skip: $skill not found in $SOURCE_ROOT" >&2
    continue
  fi

  if [ -L "$dest" ]; then
    rm "$dest"
  elif [ -e "$dest" ]; then
    mv "$dest" "${dest}.pre-codex-skills-${TIMESTAMP}"
  fi

  ln -s "$src" "$dest"
  echo "linked: $dest -> $src"
done
