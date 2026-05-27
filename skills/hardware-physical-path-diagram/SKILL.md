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

## Output Contract

```yaml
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
