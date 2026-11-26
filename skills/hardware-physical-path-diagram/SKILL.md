---
name: hardware-physical-path-diagram
description: Create physical path diagram specs for tangible flows through hardware. Use when the user asks how light, electricity, heat, signal, gas, liquid, material, or mechanical force moves through real components, boards, modules, packages, racks, tools, chambers, vehicles, or equipment. Guard against logical path diagrams.
---

# Hardware Physical Path Diagram

## Job

Create a physical path diagram spec. The path must describe movement through real components and boundaries.

This skill is for physical paths. Token flow, software calls, query processing, and other 逻辑路径 belong in text, Mermaid, or another logic-flow skill.

## Use For

- 光电转换在 PCB、光模块、CPO / NPO / LPO 中怎么走。
- 高速电信号从 ASIC 到光 I/O 怎么走。
- 冷却液、热量、气体、材料在设备中怎么走。
- 刻蚀、光刻、存储、机器人、车辆里的实体路径。

## Inputs

```yaml
question:
depth: "survey | working | deep"
view_level: "子系统尺度 | 模块尺度 | 机理尺度"
render_mode: "annotate_existing | compose_from_evidence | generate_synthetic"
materials:
must_include:
must_avoid:
```

## Path Rules

1. Start with a physical source and end with a physical sink.
2. Preserve order.
3. Include every material intermediate stage that affects understanding.
4. Mark the transfer medium: electrical signal, optical signal, heat, liquid, gas, wafer, force, or material.
5. Mark boundaries: board, package, module, rack, chamber, tool frame, vehicle body.
6. Explain what happens at every stage.

## Contract Profile

Use `physical_path.ordered_flow.v1`.

This contract exists to keep path diagrams physical. It must show the actual objects the flow passes through, the state change at each object, and every boundary crossing that affects understanding.

Required contract details:

- `fact_lock`: name whether this is a typical topology, topology family, product-specific implementation, or inferred teaching layout.
- `physical_path_contract`: each stage must include input state, physical component, transformation, output state, and boundary.
- `boundary_contract`: show source boundary, conversion zone, isolation/package/board/rack/tool boundary, and output boundary.
- `failure_exclusion`: exclude software logic flows, generic boxes, missing branches, traditional lookalikes, pseudo-parameters, and path segments that float away from real parts.

## Fact-Gated Chain

Produce outputs in this order:

```text
fact_pack -> fact_review -> diagram_plan -> contract_profile -> prompt_pack -> qa_report
```

- Build `fact_pack` before any visual wording. State whether this is one typical implementation, a topology family, or a product-specific layout.
- Run `fact_review` before visual planning. Check concept boundary, scope/example type, parameter source, physical conversion completeness, impossible direct connections, and visible text budget.
- Use `diagram_plan` to map each fact to a physical object, region, boundary, arrow, label, or inset.
- Choose `contract_profile` before writing `prompt_pack`; this locks ordered physical flow, branches, and boundaries.
- Use `prompt_pack` to describe the image only after facts and visual mapping are locked.
- Use `qa_report` to score factual correctness, path readability, learning value, and explanation quality. Flag any score under the gate and name the failing layer.

For physical path diagrams, `fact_pack` must include the exact state changes and branches. Example: "secondary-side DC may either stay DC through filtering/DC-DC or go through DC/AC inversion for AC output."

## Failure Gate Rules

Apply these if-then rules before writing `prompt_pack` and before handoff to `image-prompt-adapter`:

- if fact_pack.topology_or_architecture is empty, set `ready_for_image_model: false`, add `topology_or_architecture` to `missing_facts`, and write `revision_instructions` asking for the typical topology, topology family, product-specific implementation, or inferred teaching layout.
- if ordered_path is incomplete, set `ready_for_image_model: false`, name the missing source, stage, state change, branch, or sink in `path_gaps`, and write `revision_instructions` for the missing path segment.
- if physical_boundaries are incomplete, set `ready_for_image_model: false`, name the missing source, conversion, isolation, package, board, rack, tool, or output boundary in `boundary_gaps`, and write `revision_instructions` for the missing boundary evidence.
- If any required gate fails, keep `gate_status: "revise"`, set `revise_before_adapter: true`, and leave enough detail in `missing_facts`, `path_gaps`, `boundary_gaps`, and `revision_instructions` for the adapter to stop cleanly.

## Output Contract

```yaml
fact_pack:
  topic:
  scope_statement:
  topology_or_architecture:
  source_kind: "typical_topology | topology_family | product_specific | inferred"
  core_path:
    - order:
      stage:
      energy_or_material_state:
      physical_component:
      boundary:
      confidence: "high | medium | low"
  branches:
    - branch_name:
      from_stage:
      to_stage:
      condition:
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
  diagram_type: "physical_path"
  view_level:
  depth:
  audience_assumption:
  core_claim:

scene_spec:
  path_start:
  path_end:
  main_objects:
    - name:
      role:
      spatial_position:
      boundary:
      evidence:
  path_or_relationships:
    - order:
      from:
      to:
      medium:
      what_happens:
      boundary:
      why_next:
  spatial_layout:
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
    id: "physical_path.ordered_flow.v1"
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
  path_rendering:
    arrow_order:
    medium_style:
    branch_style:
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
  id: "physical_path.ordered_flow.v1"
  reason:
  fact_lock:
    subject:
    scope:
    topology_or_structure:
    required_facts:
    parameter_policy:
  physical_path_contract:
    ordered_path:
      - stage:
        input_state:
        physical_component:
        transformation:
        output_state:
        boundary:
    branches:
    stage_rule: "every stage must show input state, physical component, transformation, output state, and boundary"
  boundary_contract:
    required_boundaries:
  failure_exclusion:
    avoid:

prompt_pack:
  contract_profile_id: "physical_path.ordered_flow.v1"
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
  path_readability:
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

## Annotation Pattern

Use ordered path lines like:

```text
Host ASIC / Switch ASIC   *电信号源头；位于主板或交换板上，输出高速电信号*
-> Driver / TIA           *电信号驱动与放大；把信号调整到可驱动光器件的状态*
-> DSP                    *信号处理；补偿高速传输中的损耗、噪声和失真*
-> Modulator              *调制器；把电信号加载到光载波上*
-> Laser / Light Source   *光源；提供可被调制的连续光*
-> Fiber / Optical I/O    *光输出接口；把信号送出模块或板级边界*
```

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
