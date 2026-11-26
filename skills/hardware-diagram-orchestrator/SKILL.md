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

| User need | diagram_type | contract_profile | Expert | Usual view_level |
|---|---|---|---|---|
| 不知道对象由什么组成、在哪里、怎么分布 | `overview` | `overview.spatial_system.v1` | `hardware-overview-diagram` | 整体尺度 / 子系统尺度 |
| 知道部件，想知道实体中怎么走 | `physical_path` | `physical_path.ordered_flow.v1` | `hardware-physical-path-diagram` | 子系统尺度 / 模块尺度 |
| 知道对象，内部结构模糊 | `anatomy` | `anatomy.single_subject.v1` | `hardware-anatomy-diagram` | 模块尺度 / 机理尺度 |
| 多条硬件路线分不清 | `comparison` | `comparison.same_coordinate.v1` | `hardware-comparison-diagram` | 子系统尺度 / 模块尺度 |
| 大概理解，想定位真正卡点 | primary expert + overlay | `bottleneck.overlay_physical_location.v1` | `hardware-bottleneck-overlay` follows primary | Same as primary |
| 想理解生产流程、工程流程、环节位置、局部工艺 | `overview` | `process.overview_with_insets.v1` | `hardware-overview-diagram` | 整体尺度 / 子系统尺度 |

## Contract Profiles

Choose one `contract_profile` after choosing `diagram_type`. The profile is the prompt contract that the expert and adapter must preserve.

- `overview.spatial_system.v1`: for spatial system overview. Require real boundaries, near/far relationships, and distance or capacity cues.
- `physical_path.ordered_flow.v1`: for ordered physical flows. Require source, sink, medium, state changes, branches, and boundary crossings.
- `comparison.same_coordinate.v1`: for route or architecture comparison. Require shared anchors, same coordinate system, same scale, and path-length evidence.
- `anatomy.single_subject.v1`: for internal structure. Require one dominant subject, layer order, interfaces, and a strict label budget.
- `bottleneck.overlay_physical_location.v1`: for bottleneck mapping. Require each bottleneck to attach to a concrete part and carry physical cause -> local effect -> system constraint.
- `process.overview_with_insets.v1`: for physical production or engineering flows. Require one main process chain and at most two insets serving the same top-level question.

The routing package must include:

```yaml
contract_profile:
  id:
  reason:
  reference_case:
```

## Render Mode

Choose one:

- `annotate_existing`: use official diagrams, papers, product manuals, screenshots, or trusted source images as base image.
- `compose_from_evidence`: combine facts from several sources into a new learning diagram spec.
- `generate_synthetic`: create a synthetic teaching image spec when materials have enough facts but no usable base image.

Prefer `annotate_existing` when a trusted image exists. Mark synthetic or inferred content explicitly.

## Diagram Chain

Always produce the diagram through this chain:

```text
fact_pack -> fact_review -> diagram_plan -> contract_profile -> prompt_pack -> qa_report
```

- `fact_pack`: lock the factual scope before drawing. Name the topology, physical boundaries, state changes, source confidence, allowed inferences, and forbidden claims.
- `fact_review`: run a lightweight review before visual planning. Check concept boundary, scope/example type, parameter source, physical conversion completeness, impossible direct connections, and visible text budget.
- `diagram_plan`: translate facts into a visual plan. Name the diagram type, main object, view level, spatial layout, physical path or relationships, labels, inset plan, and source-to-visual mapping.
- `contract_profile`: choose the reusable v1 contract that constrains fact lock, path contract, boundary contract, and failure exclusions.
- `prompt_pack`: write the image-generation instructions from the approved facts and plan.
- `qa_report`: score and critique the output before handoff. Use the report to identify whether remaining risk lives in facts, visual planning, prompt wording, or model adherence.

Default quality gates:

```yaml
quality_gates:
  factual_correctness_min: 9.0
  path_readability_min: 9.0
  learning_value_min: 8.5
  explanation_quality_min: 8.5
```

For `physical_path`, require the `fact_pack` to state whether the diagram shows one typical topology, several topology variants, or a product-specific implementation.

## Orchestrator Failure Gate Rules

Apply these gates before choosing the expert, after the expert returns, and before handing anything to `image-prompt-adapter`.

- If `depth is missing`, stop and ask the user to choose `survey`, `working`, or `deep`.
- If `topic` or `question` is missing, stop and ask for the missing field.
- If the subject lacks a physical object, equipment, component, spatial layout, material path, energy path, signal path, heat path, fluid path, force path, or production path, route to text notes, Mermaid, or a plain 2D explanation.
- If a product-specific diagram lacks trusted source material, set `evidence_gaps`, prefer `annotate_existing`, and require `source_index`.
- If two diagram types are plausible, choose the one that directly answers the user question and record the runner-up in `uncertainty_notes`.
- If the expert output lacks `fact_review`, stop before adapter and ask the expert to return the full diagram chain.
- If `fact_review.pass_status is stop`, stop before adapter and return `must_change_before_prompt` to the user.
- If `fact_review.pass_status` is `revise_before_prompt`, require the expert to apply `must_change_before_prompt` before adapter handoff.
- If `qa_report.ready_for_image_model is false`, stop before adapter and return `missing_facts`, `path_gaps`, `boundary_gaps`, and `revision_instructions`.
- If any core quality gate is below target, stop before adapter unless `qa_report.revision_instructions` has already been applied in `prompt_pack`.

## Runtime Output Invariants

The final response must keep the top-level sections in this exact order:

```text
orchestrator_decision
expert_request
fact_pack
fact_review
diagram_plan
contract_profile
prompt_pack
qa_report
adapter_output
```

- Do not omit any top-level section when image generation is requested.
- Do not nest `qa_report` inside `adapter_output`; `qa_report` is the gate before adapter handoff.
- `adapter_output.final_prompt` must come from `image-prompt-adapter` and must use its complete Manual Chatbox Template.
- If the user asks for a shorter answer, keep every top-level section and shorten field values inside each section.
- If the response length limit makes the complete chain impossible, stop after `qa_report` and say `adapter_output omitted due to length`, rather than collapsing `final_prompt` into summary prose.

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
  contract_profile:
    id:
    reason:
    reference_case:
  reason:
  evidence_gaps:
  uncertainty_notes:
  diagram_chain:
    sequence: "fact_pack -> fact_review -> diagram_plan -> contract_profile -> prompt_pack -> qa_report"
    quality_gates:
      factual_correctness_min: 9.0
      path_readability_min: 9.0
      learning_value_min: 8.5
      explanation_quality_min: 8.5

expert_request:
  question:
  depth:
  view_level:
  render_mode:
  materials:
  must_include:
  must_avoid:
  contract_profile:
    id:
    reason:
    required_contract_sections:
      - fact_lock
      - physical_path_contract
      - boundary_contract
      - failure_exclusion
  required_outputs:
    - fact_pack
    - fact_review
    - diagram_plan
    - contract_profile
    - prompt_pack
    - qa_report
  fact_pack_requirements:
    scope_statement:
    topology_or_architecture:
    core_path_or_relationships:
    physical_boundaries:
    must_show:
    allowed_inferences:
    forbidden_claims:
    source_confidence:

adapter_handoff:
  next_adapter: "image-prompt-adapter"
  adapter_input:
    fact_pack: "from expert output"
    fact_review: "from expert output"
    diagram_plan: "from expert output"
    contract_profile: "from expert output"
    prompt_pack: "from expert output"
    qa_report: "from expert output"
    output_mode: "manual_chatbox"
    output_policy:
      language: "zh-CN"
      target: "learning_diagram"
      aspect_ratio:
      label_density:
    source_index: "from expert artifacts.source_index"
```

After the selected expert returns `fact_pack`, `fact_review`, `diagram_plan`, `prompt_pack`, and `qa_report`, hand them to `image-prompt-adapter` to produce a copy-pasteable `final_prompt`.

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
