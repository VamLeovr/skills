---
name: hardware-overview-diagram
description: Create spatial overview diagram specs for tangible hardware systems. Use when the user needs to understand what a physical system contains, where major subsystems sit, and how equipment-level parts relate, such as AIDC racks, AI factories, servers, lithography tools, etchers, robots, trucks, storage arrays, or cooling systems.
---

# Hardware Overview Diagram

## Job

Create a framework diagram spec for a physical system. The output should help the user see the whole object, its main parts, and the spatial relationship between those parts.

## Use For

- AIDC / AI Factory / rack / server overview.
- Equipment-level structure such as lithography, etching, deposition, inspection, robots, or trucks.
- BOM-style visual maps.
- Exploded views and spatial block diagrams.

## Inputs

```yaml
question:
depth: "survey | working | deep"
view_level: "整体尺度 | 子系统尺度"
render_mode: "annotate_existing | compose_from_evidence | generate_synthetic"
materials:
must_include:
must_avoid:
```

## Build The Scene

1. Name the whole object.
2. Identify the 5 to 12 major subsystems.
3. Place each subsystem in a rough spatial location.
4. Mark hard boundaries such as rack, tray, board, cabinet, chamber, vehicle body, or tool frame.
5. Add arrows only for relationships that affect understanding.
6. Add one `inset` only when one subsystem is the key to the user's question.

## Contract Profile

Default to `overview.spatial_system.v1`.

Use `process.overview_with_insets.v1` when the user's question is about a physical production chain, engineering process, semiconductor manufacturing flow, or where lithography, etch, advanced process, advanced packaging, wafer sort, final test, or system assembly sits.

### `overview.spatial_system.v1`

- Show real physical boundaries such as die, package, interposer, board, chassis, rack, storage bay, fab area, tool frame, chamber, or vehicle body.
- Use near/far, on-package/on-board/in-chassis/rack-level, or equivalent spatial cues.
- Use arrows only when they explain a physical relationship.
- Keep one main spatial axis or one main process axis.

### `process.overview_with_insets.v1`

- Show one main process chain.
- Limit inset count to 0-2.
- Make every inset serve the same top-level question.
- Each process stage must show input object, action, output object, and physical location.

## Depth Rules

- `survey`: 5 to 7 labels, low label density, one core claim.
- `working`: 7 to 12 labels, include role and spatial boundary for each major part.
- `deep`: up to 3 views when the system is too large for one image; include 1 or 2 insets and bottleneck candidates.

## Fact-Gated Chain

Produce outputs in this order:

```text
fact_pack -> fact_review -> diagram_plan -> contract_profile -> prompt_pack -> qa_report
```

- Build `fact_pack` first. Define the system boundary, subsystem list, known spatial relationships, inferred layout choices, and forbidden precision.
- Run `fact_review` before visual planning. Check concept boundary, scope/example type, parameter source, physical conversion completeness, impossible direct connections, and visible text budget.
- Use `diagram_plan` to map each subsystem into a region, label priority, relationship arrow, or inset.
- Choose `contract_profile` before writing `prompt_pack`; this locks the reusable v1 constraints for adapter assembly.
- Use `prompt_pack` only after the visual plan is stable.
- Use `qa_report` to score factual correctness, spatial readability, learning value, and explanation quality.

## Failure Gate Rules

Apply these if-then rules before writing `prompt_pack` and before handoff to `image-prompt-adapter`:

- if fact_pack.topology_or_architecture is empty, set `ready_for_image_model: false`, add `system_boundary_or_process_scope` to `missing_facts`, and write `revision_instructions` asking for the system boundary, process scope, or architecture being shown.
- if ordered_path is incomplete, set `ready_for_image_model: false`, name the missing relationship, process stage, or spatial sequence in `path_gaps`, and write `revision_instructions` for the missing overview path or process segment.
- if physical_boundaries are incomplete, set `ready_for_image_model: false`, name the missing package, board, chassis, rack, storage bay, fab area, tool frame, chamber, process area, or output boundary in `boundary_gaps`, and write `revision_instructions` for the missing boundary evidence.
- If any required gate fails, keep `gate_status: "revise"`, set `revise_before_adapter: true`, and leave enough detail in `missing_facts`, `path_gaps`, `boundary_gaps`, and `revision_instructions` for the adapter to stop cleanly.

## Output Contract

```yaml
fact_pack:
  topic:
  scope_statement:
  system_boundary:
  subsystem_facts:
    - subsystem:
      role:
      known_position:
      confidence: "high | medium | low"
  must_show:
  allowed_inferences:
  forbidden_claims:
  source_confidence:

fact_review:
  pass_status: "pass | revise_before_prompt | stop"
  checks:
    concept_boundary:
      status: "pass | issue"
      issues:
    scope_and_example_type:
      status: "pass | issue"
      issues:
    parameter_source:
      status: "pass | issue"
      issues:
    physical_conversion_completeness:
      status: "pass | issue"
      issues:
    impossible_direct_connection:
      status: "pass | issue"
      issues:
    visual_text_budget:
      status: "pass | issue"
      issues:
  must_change_before_prompt:
  allowed_simplifications:
  visible_disclosure:
  reviewer_notes:

diagram_brief:
  title:
  question:
  diagram_type: "overview"
  view_level:
  depth:
  audience_assumption:
  core_claim:

scene_spec:
  whole_object:
  main_objects:
    - name:
      role:
      spatial_position:
      boundary:
      evidence:
  spatial_layout:
  relationships:
    - from:
      to:
      relationship:
      why_it_matters:
  labels:
  annotations:
  inset:
    count:
    targets:
    reason:
  bottleneck_overlay:
    enabled:
    bottlenecks:
      - location:
        constraint:
        why_it_matters:
  uncertainty_notes:

diagram_plan:
  main_visual:
  contract_profile:
    id: "overview.spatial_system.v1 | process.overview_with_insets.v1"
    reason:
    reference_case:
  physical_regions:
    - region:
      maps_to_fact:
      visual_boundary:
      label_priority: "must | optional"
  anchors:
    - name:
      role:
      required_position:
  visual_measurements:
    - type:
      target:
      expression:
  relationship_rendering:
  annotation_budget:
    max_primary_labels:
    max_insight_callouts:
    label_rule:
  inset_plan:
    count:
    targets:
    reason:
  evidence_mapping:

contract_profile:
  id: "overview.spatial_system.v1 | process.overview_with_insets.v1"
  reason:
  fact_lock:
    subject:
    scope:
    topology_or_structure:
    required_facts:
    parameter_policy:
  physical_path_contract:
    ordered_path:
    branches:
    stage_rule: "stage must show input object, physical component or process area, action, output object, and boundary when a path/process exists"
  boundary_contract:
    required_boundaries:
  failure_exclusion:
    avoid:

prompt_pack:
  contract_profile_id: "overview.spatial_system.v1 | process.overview_with_insets.v1"
  fact_lock:
  physical_path_contract:
  boundary_contract:
  failure_exclusion:
  generation_prompt:
  negative_prompt:
  annotation_prompt:

qa_report:
  factual_correctness:
    score:
    issues:
  spatial_readability:
    score:
    issues:
  learning_value:
    score:
    issues:
  explanation_quality:
    score:
    issues:
  boundary_clarity:
    score:
    issues:
  visual_execution_risk:
    score:
    issues:
  ready_for_image_model:
  missing_facts:
  path_gaps:
  boundary_gaps:
  revision_instructions:
  gate_status: "pass | revise"
  revise_before_adapter:

artifacts:
  base_image:
  annotated_image:
  source_index:
  evidence_notes:

adapter_handoff:
  next_adapter: "image-prompt-adapter"
  adapter_input:
    fact_pack: "fact_pack"
    fact_review: "fact_review"
    diagram_plan: "diagram_plan"
    contract_profile: "contract_profile"
    prompt_pack: "prompt_pack"
    qa_report: "qa_report"
    output_mode: "manual_chatbox"
    output_policy:
      language: "zh-CN"
      target: "learning_diagram"
      aspect_ratio: "16:9"
      label_density: "low | medium | high"
    source_index: "artifacts.source_index"
```

Use `adapter_handoff` when the user needs a copy-pasteable image prompt.

## Label Standard

Every major node must include:

- name
- role
- spatial position
- boundary

## source_index

Include:

```yaml
source_index:
  - id:
    type: "official_manual | paper | article | user_note | image | inferred"
    title:
    path_or_url:
    used_for:
    confidence: "high | medium | low"
```

Mark inferred layout choices in `uncertainty_notes`.
