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
  "fact_pack" \
  "fact_review" \
  "diagram_plan" \
  "contract_profile" \
  "manual_chatbox" \
  "final_prompt" \
  "scene_spec" \
  "prompt_pack" \
  "qa_report" \
  "fact_lock" \
  "Internal generation constraints" \
  "Internal facts to preserve" \
  "Internal path constraints" \
  "Internal boundary constraints" \
  "Internal failure exclusions" \
  "Visible text plan" \
  "visible_text_plan" \
  "forbidden_visible_text" \
  "physical_path_contract" \
  "boundary_contract" \
  "failure_exclusion" \
  "ready_for_image_model" \
  "missing_facts" \
  "path_gaps" \
  "boundary_gaps" \
  "revision_instructions" \
  "stop_before_final_prompt" \
  "generation_prompt" \
  "annotation_prompt" \
  "negative_prompt" \
  "source_index"; do
  grep -q "${required}" "${SKILL_MD}" || {
    echo "missing required contract term '${required}' in ${SKILL_MD}" >&2
    exit 1
  }
done

grep -q "These internal constraints control generation and must not appear as visible image text" "${SKILL_MD}" || {
  echo "missing prompt-only visible text guard in ${SKILL_MD}" >&2
  exit 1
}

for forbidden in \
  "FACT LOCK / 事实锁定" \
  "PHYSICAL PATH CONTRACT / 路径硬约束" \
  "BOUNDARY CONTRACT / 边界硬约束" \
  "FAILURE EXCLUSION / 失败禁区" \
  "QA HARDENING / QA 强化"; do
  if grep -q "${forbidden}" "${SKILL_MD}"; then
    echo "adapter still uses visual internal heading '${forbidden}' in ${SKILL_MD}" >&2
    exit 1
  fi
done

for profile in \
  "overview.spatial_system.v1" \
  "physical_path.ordered_flow.v1" \
  "comparison.same_coordinate.v1" \
  "anatomy.single_subject.v1" \
  "bottleneck.overlay_physical_location.v1" \
  "process.overview_with_insets.v1"; do
  grep -q "${profile}" "${SKILL_MD}" || {
    echo "missing contract profile '${profile}' in ${SKILL_MD}" >&2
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
