#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 1 ]; then
  echo "usage: $0 /absolute/path/to/skill-dir" >&2
  exit 1
fi

SOURCE_DIR="$(cd "$1" && pwd)"
SKILL_NAME="$(basename "$SOURCE_DIR")"
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST_DIR="$REPO_ROOT/skills/$SKILL_NAME"

mkdir -p "$DEST_DIR"

rsync -a --delete \
  --exclude '.DS_Store' \
  --exclude "$SKILL_NAME" \
  "$SOURCE_DIR"/ "$DEST_DIR"/

"$REPO_ROOT/scripts/link-runtime-skills.sh" "$SKILL_NAME"

echo "adopted: $SOURCE_DIR -> $DEST_DIR"
echo "runtime symlink refreshed under ~/.codex/skills/$SKILL_NAME"

