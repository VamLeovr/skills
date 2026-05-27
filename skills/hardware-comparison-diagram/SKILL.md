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

## Output Contract

```yaml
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

prompt_pack:
  generation_prompt:
  negative_prompt:
  annotation_prompt:

artifacts:
  base_image:
  annotated_image:
  source_index:
  evidence_notes:

adapter_handoff:
  next_adapter: "image-prompt-adapter"
  adapter_input:
    scene_spec: "scene_spec"
    prompt_pack: "prompt_pack"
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
