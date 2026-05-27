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

## Output Contract

```yaml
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
