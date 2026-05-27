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

## Output Contract

```yaml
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

prompt_pack:
  annotation_prompt:
  negative_prompt:

artifacts:
  base_image:
  annotated_image:
  source_index:
  evidence_notes:

adapter_handoff:
  next_adapter: "image-prompt-adapter"
  adapter_input:
    scene_spec: "overlay_spec"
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
