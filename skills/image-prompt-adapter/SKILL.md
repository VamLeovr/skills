---
name: image-prompt-adapter
description: Convert a diagram scene_spec and prompt_pack into a complete image generation prompt. Use when the user needs a copy-pasteable final_prompt for manual image-model testing, or when preparing an API/local renderer payload from hardware diagram expert output such as generation_prompt, annotation_prompt, negative_prompt, source_index, and output_policy.
---

# Image Prompt Adapter

## Job

Assemble a complete `final_prompt` from a diagram expert's `fact_pack`, `fact_review`, `diagram_plan`, `prompt_pack`, and `qa_report`.

Default to `manual_chatbox`: produce one prompt the user can paste directly into ChatGPT, Gemini, or another image model. Do not call an image provider unless the user explicitly asks for provider/API execution.

## Inputs

Accept structured or prose input. Normalize it into:

```yaml
adapter_input:
  fact_pack:
    scope_statement:
    topology_or_architecture:
    core_path_or_relationships:
    physical_boundaries:
    must_show:
    allowed_inferences:
    forbidden_claims:
    source_confidence:
  fact_review:
    pass_status:
    checks:
      concept_boundary:
      scope_and_example_type:
      parameter_source:
      physical_conversion_completeness:
      impossible_direct_connection:
      visual_text_budget:
    must_change_before_prompt:
    allowed_simplifications:
    visible_disclosure:
    reviewer_notes:
  diagram_plan:
    main_visual:
    contract_profile:
      id:
      reason:
      reference_case:
    physical_regions:
    anchors:
    visual_measurements:
    path_rendering:
    annotation_budget:
    inset_plan:
    evidence_mapping:
  contract_profile:
    id: "overview.spatial_system.v1 | physical_path.ordered_flow.v1 | comparison.same_coordinate.v1 | anatomy.single_subject.v1 | bottleneck.overlay_physical_location.v1 | process.overview_with_insets.v1"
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
      stage_rule:
    boundary_contract:
      required_boundaries:
    failure_exclusion:
      avoid:
  prompt_pack:
    contract_profile_id:
    fact_lock:
    physical_path_contract:
    boundary_contract:
    failure_exclusion:
    generation_prompt:
    annotation_prompt:
    negative_prompt:
  qa_report:
    factual_correctness:
    path_readability:
    learning_value:
    explanation_quality:
    boundary_clarity:
    visual_execution_risk:
    ready_for_image_model:
    gate_status:
  output_mode: "manual_chatbox | api_payload | local_render_spec"
  output_policy:
    language: "zh-CN"
    target: "learning_diagram"
    aspect_ratio: "16:9 | 4:3 | 1:1"
    label_density: "low | medium | high"
    visual_style:
  source_index:
```

If `output_mode` is missing, use `manual_chatbox`.

If `language` is missing, use `zh-CN`.

If `aspect_ratio` is missing, use `16:9` for overview, physical path, comparison, and bottleneck diagrams; use `4:3` for anatomy diagrams.

If legacy input only provides `scene_spec`, treat it as `diagram_plan` and add a warning that the fact gate is incomplete.

## Output Contract

For `manual_chatbox`, output:

```yaml
adapter_output:
  output_mode: "manual_chatbox"
  final_prompt:
  visible_text_plan:
  copy_target: "复制 final_prompt 到图像模型 chatbox"
  warnings:
  source_index:
```

If `qa_report.ready_for_image_model` is `false`, use `stop_before_final_prompt` and do not output `final_prompt`:

```yaml
adapter_output:
  output_mode: "manual_chatbox"
  stop_before_final_prompt: true
  final_prompt: null
  missing_facts:
  path_gaps:
  boundary_gaps:
  revision_instructions:
  warnings:
  source_index:
```

The stop response must tell the caller exactly what to fix in `fact_pack`, `diagram_plan`, `contract_profile`, or `prompt_pack` before image generation.

For `api_payload`, output a draft payload without inventing provider-specific fields:

```yaml
adapter_output:
  output_mode: "api_payload"
  api_payload:
    prompt:
    negative_prompt:
    aspect_ratio:
    reference_images:
    metadata:
  warnings:
```

For `local_render_spec`, output deterministic rendering instructions:

```yaml
adapter_output:
  output_mode: "local_render_spec"
  local_render_spec:
    renderer: "svg | html_canvas | threejs"
    objects:
    layout:
    labels:
    arrows:
    overlays:
  warnings:
```

## final_prompt Assembly

Build `final_prompt` in this order:

```text
1. Internal generation constraints：说明内部 contract 只控制生成，不作为图上文字
2. Internal facts to preserve：主题、scope、拓扑/架构限定、必须保留事实、参数策略
3. Internal path constraints：有序路径、每段状态变化、真实部件、分支
4. Internal boundary constraints：输入边界、核心变换区、封装/板级/机柜/工艺边界、输出边界
5. Internal failure exclusions：当前 case 的错画法、伪结构、伪参数、主题漂移
6. Visible text plan：短标题、短 lane label、模块标签、info cards、短注脚、forbidden_visible_text
7. 生成目标：要画什么、给谁看、解决什么学习问题
8. 画面结构：主对象、空间布局、观察尺度、视角、anchors、visual_measurements
9. 标注要求：中文标签、每个标签包含名称 / 作用 / 位置 / insight
10. 风格要求：专业工程教学图、立体、干净、可读
11. QA 门禁：把低分项写成生成时的硬约束
12. 证据声明：哪些内容来自材料，哪些是推断
```

Use `fact_pack` for factual scope, topology, physical boundaries, must-show items, allowed inferences, and forbidden claims.

Use `fact_review` for lightweight pre-prompt corrections. If `fact_review.pass_status` is `stop`, stop before final prompt generation. If it is `revise_before_prompt`, carry `must_change_before_prompt` into the prompt constraints before writing visual instructions.

Use `diagram_plan` for visual layout, object placement, arrow ordering, label budget, inset count, and evidence mapping.

Use `generation_prompt` for the generation target, visual structure, and main diagram story.

Use `annotation_prompt` for labels, callouts, inset instructions, and explanation density.

Use `negative_prompt` for avoidances and failure-mode guards.

Use `qa_report` to decide whether to warn, revise, or strengthen constraints. If `gate_status` is `revise`, output warnings and include the required revisions in `final_prompt`.

If `qa_report.ready_for_image_model` is `false`, stop before final prompt generation. Output `missing_facts`, `path_gaps`, `boundary_gaps`, and `revision_instructions`; leave `final_prompt: null`.

## Contract Profiles

Read `contract_profile.id` first, then apply the matching assembly rules.

### `overview.spatial_system.v1`

- Emphasize real physical boundaries and near/far spatial relationships.
- Preserve subsystem positions, resource proximity, distance/latency/capacity cues, and one main spatial axis.
- Require visible boundaries such as die, package, board, chassis, rack, storage bay, fab area, tool frame, chamber, or vehicle body.

### `physical_path.ordered_flow.v1`

- Emphasize source -> intermediate real components -> sink.
- Each stage must show input state, physical component, transformation, output state, and boundary.
- Preserve branch logic, especially AC/DC branches, optical/electrical conversion branches, and power distribution branches.

### `comparison.same_coordinate.v1`

- Use the same coordinate system, same scale, and same camera angle for every lane.
- Preserve anchors such as ASIC, PCB edge, front panel, optical engine, connector, source, and sink.
- Require distance rulers, path-length arrows, boundary-crossing markers, or turn counts when the comparison is about proximity or route length.

### `anatomy.single_subject.v1`

- Make one subject occupy 60-75% of the canvas.
- Keep reference objects below 35% of the canvas.
- Use 5-8 primary labels.
- Preserve layer order, interfaces, vias, dies, bumps, chambers, channels, or other internal structures from the facts.

### `bottleneck.overlay_physical_location.v1`

- Attach every bottleneck to a concrete part, interface, path segment, or local region.
- Keep the hardware body readable under the overlay.
- Use physical cause -> local effect -> system constraint for each bottleneck label.

### `process.overview_with_insets.v1`

- Use one main process chain.
- Use at most two insets.
- Each stage must show input object, action, output object, and physical location.
- Each inset must serve the same top-level question as the main chain.

## Manual Chatbox Template

When `output_mode` is `manual_chatbox`, produce a single copy-pasteable `final_prompt` with this structure:

## Manual Chatbox Completion Invariant

- `final_prompt` must use the complete Manual Chatbox Template below.
- Never replace `final_prompt` with summary prose.
- Never omit `Internal generation constraints`, `Internal facts to preserve`, `Internal path constraints`, `Internal boundary constraints`, `Internal failure exclusions`, or `Visible text plan`.
- Copy the three lines immediately under `Internal generation constraints` exactly as written. These lines are fixed guardrails, not domain-specific content.
- If the caller asks for a shorter answer, preserve the template headings and shorten only the bullet content.
- Keep `qa_report` outside `adapter_output`; the adapter consumes the gate result and then emits `adapter_output`.

```text
请生成一张中文标注的专业工程学习图。

Internal generation constraints
These internal constraints control generation and must not appear as visible image text.
Use them to control facts, paths, boundaries, omissions, and risk handling.
Visible text must follow the Visible text plan only.

Internal facts to preserve
- Subject: ...
- Scope: ...
- Topology / structure: ...
- Required facts: ...
- Parameter policy: ...

Internal path constraints
- Ordered path: ...
- Stage rule: ...
- Branches: ...

Internal boundary constraints
- Required boundaries: ...

Internal failure exclusions
- Avoid: ...

Visible text plan
- Title: ... (18-24 Chinese characters or concise bilingual phrase)
- Lane labels: ...
- Module labels: max ... labels, max 2 lines each
- Info cards: max ... cards, max 2 lines each, mechanism insight only
- Footnote: one short line.
- forbidden_visible_text: FACT LOCK, PHYSICAL PATH CONTRACT, BOUNDARY CONTRACT, FAILURE EXCLUSION, QA HARDENING

COMPOSITION / 构图
- Main subject: ...
- Anchors: ...
- Visual measurements: ...
- Insets: ...

ANNOTATION / 标注
- Label language: zh-CN
- Label budget: ...
- Each label must provide one mechanism insight.

STYLE / 风格
- Professional engineering teaching diagram, clean semi-3D physical object, readable whitespace, device body first.

QA hardening
- Strengthen any fact, path, boundary, or label dimension below gate.
```

## Quality Rules

- Keep `final_prompt` complete enough to paste alone.
- Treat `ready_for_image_model: false` as a hard stop for image generation.
- Preserve physical order for physical path diagrams.
- Include every material intermediate stage that affects understanding.
- Name spatial boundaries such as board, package, module, rack, chamber, tool frame, cabinet, or vehicle body.
- Preserve topology or architecture qualifiers from `fact_pack`; state when the image shows a typical implementation.
- Preserve branch logic from `fact_pack` and `diagram_plan`, especially AC/DC output branches.
- Require Chinese labels unless the user asks for another language.
- Ask for readable label density: fewer large labels beat many unreadable small labels.
- Mark low-confidence or inferred content explicitly through `source_index`, `uncertainty_notes`, or a short evidence statement.
- Keep provider-specific assumptions out of `manual_chatbox` output.
- Keep device body as the visual subject for equipment diagrams; labels should explain the device without becoming the main image.
- Keep internal fact, path, boundary, failure-exclusion, and QA-hardening instructions prompt-only. They must not appear as visible image text.
- Provide `visible_text_plan` in `adapter_output` for manual testing. Visible text should use short titles, short lane labels, concise module labels, short insight cards, and one-line footnotes.

## Hardware Diagram Defaults

When adapting hardware diagram expert output, preserve this intent:

```text
overview        *show what the physical system contains and where major parts sit*
physical_path   *show how electricity, light, heat, fluid, gas, material, or force moves through real parts*
anatomy         *show internal structure, cutaway, exploded view, or local mechanism*
comparison      *show structural differences between hardware routes or layouts*
bottleneck      *overlay constraints such as heat, power, distance, yield, cost, or reliability*
```

For `physical_path`, require a physical source, physical sink, transfer medium, ordered arrows, and per-stage explanation.

For `comparison`, keep every option on the same visual scale unless the user asks otherwise.

For `bottleneck`, attach bottlenecks to concrete locations.

## Manual Testing Examples

### 固态变压器 physical_path

```text
生成一张中文标注的固态变压器（SST）物理路径图。画面是半立体柜体剖面，从左到右展示电能在实体模块中的流动路径：中压 AC 输入端、输入滤波与保护单元、AC/DC 整流级、DC Link 直流母线、高频逆变级、高频隔离变压器、二次侧整流 / 变换级、输出逆变 / DC 输出级、低压 AC / DC 输出端。

用清晰箭头表示电能处理顺序。每个模块都要有中文标签，并在标签下用短句说明作用。重点突出三次形态变化：AC 输入变成 DC，中间 DC 被高频化，高频隔离后再变成目标 AC 或 DC 输出。整体风格为专业工程教学图，干净、立体、空间关系明确，类似设备柜体内部能量路径示意图。

请避免：复杂电路原理图、大量电路符号、公式或波形、软件流程图、逻辑流程图、纯二维方框图、厂商品牌、型号、真实产品外观、无法阅读的小字、把固态变压器画成传统工频变压器。
```

### CPO / NPO / LPO comparison

```text
生成一张中文标注的 CPO / NPO / LPO 硬件路线对比图。画面分成三列，每列用同一观察尺度展示交换芯片、PCB、高速电连接、光引擎或光模块、光纤出口的位置关系。每列必须标出光电转换发生在哪里、电子信号在 PCB 上走多远、光信号从哪里离开系统。

整体风格为专业工程教学图，三列保持同等比例和同等信息密度。每列底部放一个简短 tradeoff 标签，分别说明集成度、距离、功耗、散热或维护性的核心差异。

请避免：营销海报、抽象产业链图、只列优缺点的表格、没有空间位置的二维流程图。
```

## Warnings

Add warnings when:

- `fact_pack` is missing, vague, or lacks topology/scope boundaries.
- `fact_review` has `pass_status: stop` or unresolved `must_change_before_prompt`.
- `diagram_plan` is missing object-to-fact mapping.
- `qa_report` has `gate_status: revise` or any core score below 9 for factual correctness or path readability.
- `scene_spec` lacks a physical path order for a physical_path diagram.
- `source_index` is empty for an evidence-dependent diagram.
- requested label density will likely make the image unreadable.
- internal contract text could be rendered visibly, especially fact, path, boundary, failure-exclusion, or QA-hardening section text.
- user asks for a provider payload without naming a provider.
- user asks for factual product structure and sources are weak.
