#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNTIME="${HOME}/.codex/skills"

skills=(
  "hardware-diagram-orchestrator"
  "hardware-overview-diagram"
  "hardware-physical-path-diagram"
  "hardware-anatomy-diagram"
  "hardware-comparison-diagram"
  "hardware-bottleneck-overlay"
)

for skill in "${skills[@]}"; do
  skill_dir="${ROOT}/skills/${skill}"
  skill_md="${skill_dir}/SKILL.md"

  test -d "${skill_dir}" || {
    echo "missing skill dir: ${skill_dir}" >&2
    exit 1
  }

  test -f "${skill_md}" || {
    echo "missing SKILL.md: ${skill_md}" >&2
    exit 1
  }

  grep -q "^name: ${skill}$" "${skill_md}" || {
    echo "missing or wrong name frontmatter in ${skill_md}" >&2
    exit 1
  }

  grep -q "^description: " "${skill_md}" || {
    echo "missing description frontmatter in ${skill_md}" >&2
    exit 1
  }

  grep -q "source_index" "${skill_md}" || {
    echo "missing source_index contract in ${skill_md}" >&2
    exit 1
  }

  runtime_link="${RUNTIME}/${skill}"
  test -L "${runtime_link}" || {
    echo "runtime entry is not a symlink: ${runtime_link}" >&2
    exit 1
  }

  resolved="$(readlink "${runtime_link}")"
  test "${resolved}" = "${skill_dir}" || {
    echo "runtime symlink points to ${resolved}, expected ${skill_dir}" >&2
    exit 1
  }
done

orchestrator="${ROOT}/skills/hardware-diagram-orchestrator/SKILL.md"
for expert in \
  "hardware-overview-diagram" \
  "hardware-physical-path-diagram" \
  "hardware-anatomy-diagram" \
  "hardware-comparison-diagram" \
  "hardware-bottleneck-overlay"; do
  grep -q "${expert}" "${orchestrator}" || {
    echo "orchestrator does not mention expert: ${expert}" >&2
    exit 1
  }
done

grep -q "image-prompt-adapter" "${orchestrator}" || {
  echo "orchestrator does not mention image-prompt-adapter handoff" >&2
  exit 1
}

test -f "${ROOT}/skills/image-prompt-adapter/SKILL.md" || {
  echo "missing image-prompt-adapter skill" >&2
  exit 1
}

for expert in \
  "hardware-overview-diagram" \
  "hardware-physical-path-diagram" \
  "hardware-anatomy-diagram" \
  "hardware-comparison-diagram" \
  "hardware-bottleneck-overlay"; do
  expert_md="${ROOT}/skills/${expert}/SKILL.md"

  grep -q "next_adapter: \"image-prompt-adapter\"" "${expert_md}" || {
    echo "expert missing next_adapter handoff: ${expert}" >&2
    exit 1
  }

  grep -q "adapter_input:" "${expert_md}" || {
    echo "expert missing adapter_input contract: ${expert}" >&2
    exit 1
  }

  grep -q "output_mode: \"manual_chatbox\"" "${expert_md}" || {
    echo "expert missing manual_chatbox adapter mode: ${expert}" >&2
    exit 1
  }
done

physical="${ROOT}/skills/hardware-physical-path-diagram/SKILL.md"
grep -q "逻辑路径" "${physical}" || {
  echo "physical path skill must explicitly guard against logic paths" >&2
  exit 1
}

echo "hardware diagram skills validation passed"
