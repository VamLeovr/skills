---
name: hardware-diagram-orchestrator
description: Route entity-based hardware learning questions to the right diagram expert. Use when the user wants a concrete, spatial, 3D-ish learning diagram for physical systems, equipment, modules, PCB paths, optical/electrical/thermal/material flows, hardware route comparisons, or bottleneck mapping in domains such as AIDC, optical interconnect, GPU, storage, lithography, etching, robotics, trucks, or other tangible systems.
---

# Hardware Diagram Orchestrator

## Job

Select the right hardware diagram expert and produce a complete diagram request. Use this only for tangible systems with physical parts, spatial layout, and real flows.

If the topic is a software call chain, token/KV-cache process, business framework, or abstract industry logic, route away to text notes, Mermaid, or a plain 2D flow explanation.

## Required User Inputs

Require these fields before routing:

```yaml
topic:
question:
depth: "survey | working | deep"
```

Carry optional fields when present:

```yaml
optional_focus:
materials:
reference_style:
must_include:
must_avoid:
```

Ask for `depth` every run when it is missing. Use:

- `survey`: one low-friction orientation diagram.
- `working`: one detailed diagram the user can explain from.
- `deep`: one to three diagrams with denser labels, insets, evidence, and bottleneck checks.

## Route Experts

```text
hardware-diagram-orchestrator
-> hardware-overview-diagram        *整体框架图；系统、机柜、整机、产线、整车*
-> hardware-physical-path-diagram   *物理路径图；光、电、热、信号、物料在实体中的流动*
-> hardware-anatomy-diagram         *解剖图；模块内部、切面、爆炸拆解、机理局部*
-> hardware-comparison-diagram      *对比图；多条硬件路线、结构方案、布局方式*
-> hardware-bottleneck-overlay      *瓶颈叠加层；功耗、热、距离、良率、成本等约束*
```

## View Level

Choose exactly one main `view_level`:

```text
整体尺度     *整套系统，如 AIDC、机柜、整机、产线、整车*
-> 子系统尺度 *系统里的功能分区，如计算托盘、交换托盘、光互连子系统、液冷系统*
-> 模块尺度   *可独立命名和采购的模块，如光模块、GPU 封装、HBM、冷板、刻蚀腔体*
-> 机理尺度   *更底层的工作机理，如光电转换、调制、热传导、刻蚀反应、存储读写*
```

The main image may mention adjacent levels, but the visual story must stay anchored to one level.

## Diagram Selection Rules

| User need | diagram_type | Expert | Usual view_level |
|---|---|---|---|
| 不知道对象由什么组成 | `overview` | `hardware-overview-diagram` | 整体尺度 / 子系统尺度 |
| 知道部件，想知道实体中怎么走 | `physical_path` | `hardware-physical-path-diagram` | 子系统尺度 / 模块尺度 |
| 知道对象，内部结构模糊 | `anatomy` | `hardware-anatomy-diagram` | 模块尺度 / 机理尺度 |
| 多条硬件路线分不清 | `comparison` | `hardware-comparison-diagram` | 子系统尺度 / 模块尺度 |
| 大概理解，想定位真正卡点 | primary expert + `hardware-bottleneck-overlay` | Overlay follows primary | Same as primary |

## Render Mode

Choose one:

- `annotate_existing`: use official diagrams, papers, product manuals, screenshots, or trusted source images as base image.
- `compose_from_evidence`: combine facts from several sources into a new learning diagram spec.
- `generate_synthetic`: create a synthetic teaching image spec when materials have enough facts but no usable base image.

Prefer `annotate_existing` when a trusted image exists. Mark synthetic or inferred content explicitly.

## Inset Rules

An `inset` is a local zoom window serving the same main question.

- Default: 0 or 1 inset.
- `deep`: up to 2 insets.
- Each inset must name one target object.
- Each inset may go one `view_level` deeper.
- Each inset must explain why this local zoom matters.

## Output Contract

Return a routing package:

```yaml
orchestrator_decision:
  topic:
  question:
  depth:
  subject_type: "physical_system | subsystem | module | mechanism | route_family"
  diagram_type: "overview | physical_path | anatomy | comparison"
  expert_skill:
  view_level: "整体尺度 | 子系统尺度 | 模块尺度 | 机理尺度"
  render_mode: "annotate_existing | compose_from_evidence | generate_synthetic"
  diagram_count:
  inset_plan:
    count:
    targets:
    reason:
  bottleneck_overlay:
    enabled:
    targets:
  reason:
  evidence_gaps:
  uncertainty_notes:

expert_request:
  question:
  depth:
  view_level:
  render_mode:
  materials:
  must_include:
  must_avoid:

adapter_handoff:
  next_adapter: "image-prompt-adapter"
  adapter_input:
    scene_spec: "from expert output"
    prompt_pack: "from expert output"
    output_mode: "manual_chatbox"
    output_policy:
      language: "zh-CN"
      target: "learning_diagram"
      aspect_ratio:
      label_density:
    source_index: "from expert artifacts.source_index"
```

After the selected expert returns `scene_spec` and `prompt_pack`, hand them to `image-prompt-adapter` to produce a copy-pasteable `final_prompt`.

## Evidence Rules

Every expert request must require `source_index`:

```yaml
source_index:
  - id:
    type: "official_manual | paper | article | user_note | image | inferred"
    title:
    path_or_url:
    used_for:
    confidence: "high | medium | low"
```

Use official manuals, papers, vendor materials, and user-provided images first. Put low-confidence claims in `uncertainty_notes`.

## Learning Loop

When the user mentions KnowledgeBase, Obsidian, wiki, process skill, or grill, place outputs in this flow:

```text
raw / captures / web / sources
-> process skill       *整理材料，生成专题候选和证据包*
-> hardware-diagram-orchestrator
-> expert skill
-> workbench/process-runs
-> workbench/inbox
-> wiki/assets + 对应专题页
-> grill-me
```
