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

## Depth Rules

- `survey`: 5 to 7 labels, low label density, one core claim.
- `working`: 7 to 12 labels, include role and spatial boundary for each major part.
- `deep`: up to 3 views when the system is too large for one image; include 1 or 2 insets and bottleneck candidates.

## Output Contract

```yaml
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
