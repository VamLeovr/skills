#!/usr/bin/env bash
# Scan all installed skills, extract frontmatter metadata
# Output: JSON array

if [ -n "${CODEX_HOME:-}" ] && [ -d "${CODEX_HOME}/skills" ]; then
  SKILLS_DIR="${CODEX_HOME}/skills"
elif [ -d "${HOME}/.codex/skills" ]; then
  SKILLS_DIR="${HOME}/.codex/skills"
else
  SKILLS_DIR="${HOME}/.claude/skills"
fi

if [ ! -d "$SKILLS_DIR" ]; then
  echo "[]"
  exit 0
fi

first=1
echo "["

for skill_dir in "$SKILLS_DIR"/*/; do
  skill_file="$skill_dir/SKILL.md"
  [ -f "$skill_file" ] || continue
  dir_name=${skill_dir%/}
  dir_name=${dir_name##*/}

  metadata=$(
    awk '
      BEGIN {
        in_frontmatter = 0
        frontmatter_done = 0
        in_description_block = 0
        name = ""
        version = ""
        invocable = ""
        desc = ""
      }
      {
        gsub(/\r/, "")
      }
      /^---$/ {
        if (!in_frontmatter && !frontmatter_done) {
          in_frontmatter = 1
          next
        }
        if (in_frontmatter) {
          frontmatter_done = 1
          in_frontmatter = 0
        }
        next
      }
      !in_frontmatter {
        next
      }
      in_description_block {
        if ($0 ~ /^[a-z_][a-z0-9_]*:[[:space:]]*/) {
          in_description_block = 0
        } else {
          line = $0
          sub(/^[[:space:]]+/, "", line)
          gsub(/"/, "", line)
          if (line != "") {
            if (desc != "") {
              desc = desc " " line
            } else {
              desc = line
            }
          }
          next
        }
      }
      /^name:[[:space:]]*/ {
        line = $0
        sub(/^name:[[:space:]]*/, "", line)
        gsub(/"/, "", line)
        name = line
        next
      }
      /^version:[[:space:]]*/ {
        line = $0
        sub(/^version:[[:space:]]*/, "", line)
        gsub(/"/, "", line)
        version = line
        next
      }
      /^user_invocable:[[:space:]]*/ {
        line = $0
        sub(/^user_invocable:[[:space:]]*/, "", line)
        gsub(/"/, "", line)
        invocable = line
        next
      }
      /^description:[[:space:]]*/ {
        line = $0
        sub(/^description:[[:space:]]*/, "", line)
        if (line ~ /^[>|][[:space:]]*$/ || line ~ /^[>|]-[[:space:]]*$/) {
          in_description_block = 1
        } else {
          gsub(/"/, "", line)
          desc = line
        }
        next
      }
      END {
        printf("name=%s\nversion=%s\ninvocable=%s\ndesc=%s\n", name, version, invocable, desc)
      }
    ' "$skill_file"
  )

  name=$(printf '%s\n' "$metadata" | sed -n 's/^name=//p')
  version=$(printf '%s\n' "$metadata" | sed -n 's/^version=//p')
  invocable=$(printf '%s\n' "$metadata" | sed -n 's/^invocable=//p')
  desc=$(printf '%s\n' "$metadata" | sed -n 's/^desc=//p')

  short=${desc%%. *}
  short=${short%%。*}
  short=${short:0:80}

  : "${name:=$dir_name}"
  : "${version:=-}"
  : "${invocable:=false}"

  if (( first )); then first=0; else echo ","; fi
  short_esc=${short//\\/\\\\}
  short_esc=${short_esc//\"/\\\"}
  printf '  {"name":"%s","version":"%s","invocable":%s,"desc":"%s"}' \
    "$name" "$version" "$invocable" "$short_esc"
done

echo ""
echo "]"
