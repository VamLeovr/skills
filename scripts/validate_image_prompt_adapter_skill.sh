#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNTIME="${HOME}/.codex/skills"
SKILL="image-prompt-adapter"
SKILL_DIR="${ROOT}/skills/${SKILL}"
SKILL_MD="${SKILL_DIR}/SKILL.md"

test -d "${SKILL_DIR}" || {
  echo "missing skill dir: ${SKILL_DIR}" >&2
  exit 1
}

test -f "${SKILL_MD}" || {
  echo "missing SKILL.md: ${SKILL_MD}" >&2
  exit 1
}

grep -q "^name: ${SKILL}$" "${SKILL_MD}" || {
  echo "missing or wrong name frontmatter in ${SKILL_MD}" >&2
  exit 1
}

grep -q "^description: " "${SKILL_MD}" || {
  echo "missing description frontmatter in ${SKILL_MD}" >&2
  exit 1
}

for required in \
  "manual_chatbox" \
  "final_prompt" \
  "scene_spec" \
  "prompt_pack" \
  "generation_prompt" \
  "annotation_prompt" \
  "negative_prompt" \
  "source_index"; do
  grep -q "${required}" "${SKILL_MD}" || {
    echo "missing required contract term '${required}' in ${SKILL_MD}" >&2
    exit 1
  }
done

grep -q "固态变压器" "${SKILL_MD}" || {
  echo "missing SST example coverage in ${SKILL_MD}" >&2
  exit 1
}

grep -q "CPO" "${SKILL_MD}" || {
  echo "missing optical interconnect comparison example coverage in ${SKILL_MD}" >&2
  exit 1
}

runtime_link="${RUNTIME}/${SKILL}"
test -L "${runtime_link}" || {
  echo "runtime entry is not a symlink: ${runtime_link}" >&2
  exit 1
}

resolved="$(readlink "${runtime_link}")"
test "${resolved}" = "${SKILL_DIR}" || {
  echo "runtime symlink points to ${resolved}, expected ${SKILL_DIR}" >&2
  exit 1
}

echo "image-prompt-adapter skill validation passed"
