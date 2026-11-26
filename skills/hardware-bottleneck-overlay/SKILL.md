---
name: hardware-bottleneck-overlay
description: Add bottleneck overlays to hardware diagram specs. Use when the user asks where a physical system or route gets constrained by power, heat, distance, bandwidth, latency, yield, reliability, manufacturability, cost, packaging, alignment, contamination, or other hardware limits.
---

# Hardware Bottleneck Overlay

## Job

Add a bottleneck layer to an existing hardware diagram spec. This skill marks where the constraint appears, why it matters, and how it limits the system.

Use this as an overlay on `overview`, `physical_path`, `anatomy`, or `comparison` diagrams.

## Inputs

```yaml
base_diagram:
question:
depth: "survey | working | deep"
view_level:
materials:
candidate_bottlenecks:
```

## Bottleneck Types

Use concrete constraints:

- power
- heat
- distance
- bandwidth
- latency
- yield
- manufacturability
- packaging
- alignment
- contamination
- cost
- reliability

## Overlay Rules

1. Mark bottlenecks on physical locations, components, interfaces, or path segments.
2. Explain the constraint in one sentence.
3. Explain what user-visible or system-level outcome it affects.
4. Use severity only when evidence supports it.
5. Keep the overlay sparse enough that the base diagram remains readable.

## Contract Profile

Use `bottleneck.overlay_physical_location.v1`.

This contract keeps bottlenecks physically anchored to the underlying hardware.

Required contract details:

- Attach every bottleneck to a concrete part, interface, path segment, or local region.
- Keep the hardware body visible; overlay is a second layer.
- Explain each bottleneck as physical cause -> local effect -> system constraint.
- Use distinct visual encoding for heat, power, distance, yield, cost, reliability, or manufacturability.
- Keep 3-5 primary bottleneck labels.

## Fact-Gated Chain

Produce outputs in this order:

```text
fact_pack -> fact_review -> diagram_plan -> contract_profile -> prompt_pack -> qa_report
```

- Build `fact_pack` first. Define each bottleneck, physical location, mechanism, evidence strength, affected outcome, and forbidden severity claims.
- Run `fact_review` before visual planning. Check concept boundary, scope/example type, parameter source, physical conversion completeness, impossible direct connections, and visible text budget.
- Use `diagram_plan` to map bottlenecks to overlay markers, heat zones, warning labels, legends, or insets.
- Choose `contract_profile` before writing `prompt_pack`; this locks physical location binding and cause-effect-constraint labels.
- Use `prompt_pack` only after the overlay stays anchored to concrete physical locations.
- Use `qa_report` to score factual correctness, overlay readability, learning value, and explanation quality.

## Failure Gate Rules

Apply these if-then rules before writing `prompt_pack` and before handoff to `image-prompt-adapter`:

- if fact_pack.topology_or_architecture is empty, set `ready_for_image_model: false`, add `base_diagram_or_bottleneck_scope` to `missing_facts`, and write `revision_instructions` asking for the base hardware body, bottleneck scope, and affected architecture.
- if ordered_path is incomplete, set `ready_for_image_model: false`, name the missing constrained path segment, interface, cause-effect step, or affected outcome in `path_gaps`, and write `revision_instructions` for the missing bottleneck chain.
- if physical_boundaries are incomplete, set `ready_for_image_model: false`, name the missing component, interface, package, board, chamber, rack, tool, route lane, or local region in `boundary_gaps`, and write `revision_instructions` for the missing physical anchor.
- If any required gate fails, keep `gate_status: "revise"`, set `revise_before_adapter: true`, and leave enough detail in `missing_facts`, `path_gaps`, `boundary_gaps`, and `revision_instructions` for the adapter to stop cleanly.

## Output Contract

```yaml
fact_pack:
  topic:
  scope_statement:
  base_diagram_ref:
  bottleneck_facts:
    - bottleneck:
      physical_location:
      mechanism:
      affected_outcome:
      evidence_strength: "high | medium | low"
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
  diagram_type: "bottleneck_overlay"
  view_level:
  depth:
  audience_assumption:
  core_claim:

overlay_spec:
  base_diagram_ref:
  bottlenecks:
    - id:
      location:
      component_or_path_segment:
      constraint:
      mechanism:
      affected_outcome:
      severity: "high | medium | low | unknown"
      evidence:
  labels:
  legend:
  uncertainty_notes:

diagram_plan:
  main_visual:
  contract_profile:
    id: "bottleneck.overlay_physical_location.v1"
    reason:
    reference_case:
  overlay_markers:
    - marker:
      maps_to_fact:
      location:
      label_priority: "must | optional"
  anchors:
    - name:
      role:
      required_position:
  visual_measurements:
    - type:
      target:
      expression:
  legend_plan:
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
  id: "bottleneck.overlay_physical_location.v1"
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
    stage_rule: "use only when the bottleneck follows a physical path segment"
  boundary_contract:
    required_boundaries:
  failure_exclusion:
    avoid:

prompt_pack:
  contract_profile_id: "bottleneck.overlay_physical_location.v1"
  fact_lock:
  physical_path_contract:
  boundary_contract:
  failure_exclusion:
  generation_prompt:
  annotation_prompt:
  negative_prompt:

qa_report:
  factual_correctness:
    score:
    issues:
  overlay_readability:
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

Each bottleneck label must include:

- location
- constraint
- mechanism
- affected outcome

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
