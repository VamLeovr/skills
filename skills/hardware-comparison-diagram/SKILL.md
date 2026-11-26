---
name: hardware-comparison-diagram
description: Create side-by-side hardware comparison diagram specs. Use when the user needs to compare physical architectures, routes, module placements, packaging choices, cooling layouts, equipment structures, or technology routes such as CPO, NPO, LPO, copper, optics, air cooling, liquid cooling, lithography, or etching variants.
---

# Hardware Comparison Diagram

## Job

Create a comparison diagram spec that shows how several physical routes or architectures differ. Focus on structure, placement, path length, interfaces, and bottlenecks.

## Use For

- CPO / NPO / LPO / XPO comparison.
- Copper vs optical interconnect layouts.
- Cooling route comparison.
- Equipment architecture comparison.
- Packaging, storage, robotics, or vehicle subsystem route comparison.

## Inputs

```yaml
question:
depth: "survey | working | deep"
view_level: "子系统尺度 | 模块尺度"
render_mode: "annotate_existing | compose_from_evidence | generate_synthetic"
materials:
must_include:
must_avoid:
routes:
```

## Comparison Rules

1. Compare 2 to 5 routes.
2. Use the same camera angle and scale for all routes when possible.
3. Align comparable components across lanes.
4. Mark what moves, what disappears, and what gets closer or farther.
5. Add a compact tradeoff table only when it clarifies the visual.
6. Use `hardware-bottleneck-overlay` when the user's question asks where the route fails.

## Contract Profile

Use `comparison.same_coordinate.v1`.

This contract makes route differences comparable by forcing every lane onto the same physical coordinate system.

Required contract details:

- Use the same coordinate system, scale, and camera angle across lanes.
- Preserve common anchors such as ASIC, PCB edge, front panel, optical engine, connector, source, or sink.
- Show path-length evidence with ruler marks, arrow length, boundary crossings, or turn count.
- Keep common components visually consistent across lanes.
- Bind every conclusion label to visible physical evidence.

## Fact-Gated Chain

Produce outputs in this order:

```text
fact_pack -> fact_review -> diagram_plan -> contract_profile -> prompt_pack -> qa_report
```

- Build `fact_pack` first. Define each route, shared components, changed placements, path or boundary differences, confidence, and forbidden claims.
- Run `fact_review` before visual planning. Check concept boundary, scope/example type, parameter source, physical conversion completeness, impossible direct connections, and visible text budget.
- Use `diagram_plan` to map route facts into lanes, aligned components, difference markers, labels, and optional tradeoff table.
- Choose `contract_profile` before writing `prompt_pack`; this locks shared anchors, same-scale lanes, and path-length evidence.
- Use `prompt_pack` only after comparison axes and scale are stable.
- Use `qa_report` to score factual correctness, comparison readability, learning value, and explanation quality.

## Failure Gate Rules

Apply these if-then rules before writing `prompt_pack` and before handoff to `image-prompt-adapter`:

- if fact_pack.topology_or_architecture is empty, set `ready_for_image_model: false`, add `route_architectures` to `missing_facts`, and write `revision_instructions` asking for each route's architecture, shared anchors, and comparison axis.
- if ordered_path is incomplete, set `ready_for_image_model: false`, name the missing source, sink, route lane, path segment, or path-length evidence in `path_gaps`, and write `revision_instructions` for the missing comparison segment.
- if physical_boundaries are incomplete, set `ready_for_image_model: false`, name the missing PCB, package, front-panel, connector, module, rack, tool, or output boundary in `boundary_gaps`, and write `revision_instructions` for the missing boundary evidence.
- If any required gate fails, keep `gate_status: "revise"`, set `revise_before_adapter: true`, and leave enough detail in `missing_facts`, `path_gaps`, `boundary_gaps`, and `revision_instructions` for the adapter to stop cleanly.

## Output Contract

```yaml
fact_pack:
  topic:
  scope_statement:
  comparison_axis:
  route_facts:
    - route:
      physical_layout:
      shared_components:
      changed_components:
      key_tradeoff:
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
  diagram_type: "comparison"
  view_level:
  depth:
  audience_assumption:
  core_claim:

scene_spec:
  comparison_axis:
  routes:
    - name:
      layout_summary:
      key_components:
      path_length_or_boundary_change:
      main_advantage:
      main_tradeoff:
      evidence:
  shared_components:
  changed_components:
  labels:
  annotations:
  inset:
    count:
    targets:
    reason:
  bottleneck_overlay:
    enabled:
    bottlenecks:
      - route:
        location:
        constraint:
        why_it_matters:
  uncertainty_notes:

diagram_plan:
  main_visual:
  contract_profile:
    id: "comparison.same_coordinate.v1"
    reason:
    reference_case:
  lane_layout:
    - route:
      maps_to_fact:
      visual_boundary:
      label_priority: "must | optional"
  alignment_rules:
  anchors:
    - name:
      role:
      required_position:
  visual_measurements:
    - type:
      target:
      expression:
  difference_markers:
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
  id: "comparison.same_coordinate.v1"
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
    stage_rule: "use the same source/sink and comparable path segments across all lanes"
  boundary_contract:
    required_boundaries:
  failure_exclusion:
    avoid:

prompt_pack:
  contract_profile_id: "comparison.same_coordinate.v1"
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
  comparison_readability:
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

## Route Lane Standard

Each route lane must show:

- route name
- physical placement difference
- path or boundary difference
- one advantage
- one tradeoff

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
