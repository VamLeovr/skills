---
name: hardware-anatomy-diagram
description: Create anatomy, cutaway, exploded teardown, and internal structure diagram specs for hardware modules or mechanisms. Use when the user knows the object name but needs to understand internal components, layering, packaging, chambers, flow channels, optical/electrical elements, or mechanism-level structure.
---

# Hardware Anatomy Diagram

## Job

Create an internal structure diagram spec for one hardware object. Show what is inside, how parts are layered, and what each internal component does.

## Use For

- 光模块内部结构。
- GPU package, HBM, interposer, substrate, die layout.
- 冷板、风道、液冷模块内部。
- 刻蚀腔体、光刻系统局部、机器人关节、存储器件。

## Inputs

```yaml
question:
depth: "survey | working | deep"
view_level: "模块尺度 | 机理尺度"
render_mode: "annotate_existing | compose_from_evidence | generate_synthetic"
materials:
must_include:
must_avoid:
```

## Build The Anatomy

1. Name the object being opened.
2. Choose a view style: cutaway, exploded teardown, layered stack, or local zoom.
3. Identify internal parts and their spatial order.
4. Mark interfaces to the outside world.
5. Explain what each internal part contributes.
6. Include an `inset` for the hardest mechanism when `depth` is `working` or `deep`.

## Contract Profile

Use `anatomy.single_subject.v1`.

This contract keeps anatomy diagrams centered on one dominant object.

Required contract details:

- Main subject occupies 60-75% of the canvas.
- Reference objects occupy 25-35% at most.
- Use 5-8 primary labels.
- Show real layers, interfaces, connectors, vias, bumps, channels, chambers, dies, or other internal structures relevant to the subject.
- Keep external systems as scale or position reference.

## Fact-Gated Chain

Produce outputs in this order:

```text
fact_pack -> fact_review -> diagram_plan -> contract_profile -> prompt_pack -> qa_report
```

- Build `fact_pack` first. Define the opened object, internal parts, layer order, interfaces, confidence, and forbidden precision.
- Run `fact_review` before visual planning. Check concept boundary, scope/example type, parameter source, physical conversion completeness, impossible direct connections, and visible text budget.
- Use `diagram_plan` to map each internal fact to a cutaway, exploded layer, stack level, label, or inset.
- Choose `contract_profile` before writing `prompt_pack`; this locks the subject dominance, layer order, and label budget.
- Use `prompt_pack` only after the anatomy mapping is stable.
- Use `qa_report` to score factual correctness, internal-structure readability, learning value, and explanation quality.

## Failure Gate Rules

Apply these if-then rules before writing `prompt_pack` and before handoff to `image-prompt-adapter`:

- if fact_pack.topology_or_architecture is empty, set `ready_for_image_model: false`, add `opened_object_structure` to `missing_facts`, and write `revision_instructions` asking for the opened object, layer order, interfaces, and internal structure being shown.
- if ordered_path is incomplete, set `ready_for_image_model: false`, name the missing internal signal, heat, fluid, material path, layer order, or interface sequence in `path_gaps`, and write `revision_instructions` for the missing anatomy sequence.
- if physical_boundaries are incomplete, set `ready_for_image_model: false`, name the missing die, layer, via, bump, interposer, substrate, connector, chamber, channel, package, or output boundary in `boundary_gaps`, and write `revision_instructions` for the missing boundary evidence.
- If any required gate fails, keep `gate_status: "revise"`, set `revise_before_adapter: true`, and leave enough detail in `missing_facts`, `path_gaps`, `boundary_gaps`, and `revision_instructions` for the adapter to stop cleanly.

## Output Contract

```yaml
fact_pack:
  topic:
  scope_statement:
  opened_object:
  internal_structure_facts:
    - part:
      role:
      spatial_order:
      interface:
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
  diagram_type: "anatomy"
  view_level:
  depth:
  audience_assumption:
  core_claim:

scene_spec:
  opened_object:
  view_style: "cutaway | exploded | layered_stack | local_zoom"
  main_objects:
    - name:
      role:
      spatial_position:
      boundary:
      evidence:
  internal_layers:
    - order:
      name:
      role:
      above_or_below:
      connected_to:
  external_interfaces:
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
    id: "anatomy.single_subject.v1"
    reason:
    reference_case:
  anatomy_rendering: "cutaway | exploded | layered_stack | local_zoom"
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
  id: "anatomy.single_subject.v1"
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
    stage_rule: "use only when internal signal, heat, fluid, or material path is central to the anatomy"
  boundary_contract:
    required_boundaries:
  failure_exclusion:
    avoid:

prompt_pack:
  contract_profile_id: "anatomy.single_subject.v1"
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
  structure_readability:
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
      aspect_ratio: "4:3"
      label_density: "low | medium | high"
    source_index: "artifacts.source_index"
```

Use `adapter_handoff` when the user needs a copy-pasteable image prompt.

## Label Standard

Each internal part must include:

- role
- spatial order or position
- interface or connection
- reason it matters to the user's question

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
