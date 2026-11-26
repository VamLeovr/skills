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

fixture_skills=(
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

for skill in "${fixture_skills[@]}"; do
  prompts="${ROOT}/skills/${skill}/test-prompts.json"
  test -f "${prompts}" || {
    echo "missing golden fixture prompts: ${prompts}" >&2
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

for required in \
  "fact_pack" \
  "fact_review" \
  "diagram_plan" \
  "contract_profile" \
  "prompt_pack" \
  "qa_report"; do
  grep -q "${required}" "${orchestrator}" || {
    echo "orchestrator missing diagram chain term '${required}'" >&2
    exit 1
  }
done

for profile in \
  "overview.spatial_system.v1" \
  "physical_path.ordered_flow.v1" \
  "comparison.same_coordinate.v1" \
  "anatomy.single_subject.v1" \
  "bottleneck.overlay_physical_location.v1" \
  "process.overview_with_insets.v1"; do
  grep -q "${profile}" "${orchestrator}" || {
    echo "orchestrator missing contract profile '${profile}'" >&2
    exit 1
  }
done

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

  for required in \
    "fact_pack" \
    "fact_review" \
    "diagram_plan" \
    "contract_profile" \
    "prompt_pack" \
    "qa_report"; do
    grep -q "${required}" "${expert_md}" || {
      echo "expert missing diagram chain term '${required}': ${expert}" >&2
      exit 1
    }
  done

  grep -q "fact_pack -> fact_review -> diagram_plan -> contract_profile -> prompt_pack -> qa_report" "${expert_md}" || {
    echo "expert missing v1.1 fact-gated chain: ${expert}" >&2
    exit 1
  }

  grep -q "pass_status: \"pass | revise_before_prompt | stop\"" "${expert_md}" || {
    echo "expert missing fact_review pass_status contract: ${expert}" >&2
    exit 1
  }
done

grep -q "fact_pack -> fact_review -> diagram_plan -> contract_profile -> prompt_pack -> qa_report" "${orchestrator}" || {
  echo "orchestrator missing v1.1 fact-gated chain" >&2
  exit 1
}

grep -q "fact_review: \"from expert output\"" "${orchestrator}" || {
  echo "orchestrator missing fact_review adapter handoff" >&2
  exit 1
}

grep -q "## Orchestrator Failure Gate Rules" "${orchestrator}" || {
  echo "orchestrator missing failure gate rules" >&2
  exit 1
}

for required in \
  "depth is missing" \
  "fact_review.pass_status is stop" \
  "qa_report.ready_for_image_model is false" \
  "stop before adapter"; do
  grep -q "${required}" "${orchestrator}" || {
    echo "orchestrator missing failure gate term '${required}'" >&2
    exit 1
  }
done

while IFS="|" read -r expert profile; do
  expert_md="${ROOT}/skills/${expert}/SKILL.md"
  grep -q "${profile}" "${expert_md}" || {
    echo "expert missing expected contract profile '${profile}': ${expert}" >&2
    exit 1
  }
done <<'PROFILES'
hardware-overview-diagram|overview.spatial_system.v1
hardware-physical-path-diagram|physical_path.ordered_flow.v1
hardware-anatomy-diagram|anatomy.single_subject.v1
hardware-comparison-diagram|comparison.same_coordinate.v1
hardware-bottleneck-overlay|bottleneck.overlay_physical_location.v1
PROFILES

for required in \
  "fact_lock" \
  "fact_review" \
  "physical_path_contract" \
  "boundary_contract" \
  "failure_exclusion" \
  "Internal generation constraints" \
  "Internal facts to preserve" \
  "Internal path constraints" \
  "Internal boundary constraints" \
  "Internal failure exclusions" \
  "Visible text plan" \
  "visible_text_plan" \
  "forbidden_visible_text" \
  "ready_for_image_model" \
  "missing_facts" \
  "path_gaps" \
  "boundary_gaps" \
  "revision_instructions"; do
  grep -q "${required}" "${ROOT}/skills/image-prompt-adapter/SKILL.md" || {
    echo "image-prompt-adapter missing v1 contract term '${required}'" >&2
    exit 1
  }
done

for forbidden in \
  "FACT LOCK / 事实锁定" \
  "PHYSICAL PATH CONTRACT / 路径硬约束" \
  "BOUNDARY CONTRACT / 边界硬约束" \
  "FAILURE EXCLUSION / 失败禁区" \
  "QA HARDENING / QA 强化"; do
  if grep -q "${forbidden}" "${ROOT}/skills/image-prompt-adapter/SKILL.md"; then
    echo "image-prompt-adapter still uses visual internal heading '${forbidden}'" >&2
    exit 1
  fi
done

for case_id in \
  "sst_800vdc_physical_path" \
  "gpu_hbm_storage_overview" \
  "logic_folding_engineering_view" \
  "hbm_stack_anatomy" \
  "cpo_npo_lpo_comparison" \
  "semiconductor_process_overview"; do
  if ! grep -R -q "\"id\": \"${case_id}\"" "${ROOT}/skills"/hardware-*/test-prompts.json 2>/dev/null; then
    echo "missing golden fixture case '${case_id}'" >&2
    exit 1
  fi
done

plan="${ROOT}/../thoughts/docs/plans/hardware-diagram-contract-v1.md"
test -f "${plan}" || {
  echo "missing hardware diagram contract plan: ${plan}" >&2
  exit 1
}

grep -q "physical_path.ordered_flow.v1" "${plan}" || {
  echo "plan missing physical_path.ordered_flow.v1 contract profile" >&2
  exit 1
}

physical="${ROOT}/skills/hardware-physical-path-diagram/SKILL.md"
grep -q "逻辑路径" "${physical}" || {
  echo "physical path skill must explicitly guard against logic paths" >&2
  exit 1
}

python3 "${ROOT}/scripts/validate_hardware_diagram_fixtures.py"
python3 "${ROOT}/scripts/validate_hardware_diagram_behavior.py"

echo "hardware diagram skills validation passed"
