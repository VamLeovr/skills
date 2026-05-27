---
name: image-prompt-adapter
description: Convert a diagram scene_spec and prompt_pack into a complete image generation prompt. Use when the user needs a copy-pasteable final_prompt for manual image-model testing, or when preparing an API/local renderer payload from hardware diagram expert output such as generation_prompt, annotation_prompt, negative_prompt, source_index, and output_policy.
---

# Image Prompt Adapter

## Job

Assemble a complete `final_prompt` from a diagram expert's `scene_spec` and `prompt_pack`.

Default to `manual_chatbox`: produce one prompt the user can paste directly into ChatGPT, Gemini, or another image model. Do not call an image provider unless the user explicitly asks for provider/API execution.

## Inputs

Accept structured or prose input. Normalize it into:

```yaml
adapter_input:
  scene_spec:
  prompt_pack:
    generation_prompt:
    annotation_prompt:
    negative_prompt:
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

## Output Contract

For `manual_chatbox`, output:

```yaml
adapter_output:
  output_mode: "manual_chatbox"
  final_prompt:
  copy_target: "复制 final_prompt 到图像模型 chatbox"
  warnings:
  source_index:
```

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
1. 生成目标：要画什么、给谁看、解决什么学习问题
2. 画面结构：主对象、空间布局、观察尺度、视角
3. 路径 / 关系：箭头顺序、物理边界、中间部件
4. 标注要求：中文标签、每个标签包含名称 / 作用 / 位置
5. 风格要求：专业工程教学图、立体、干净、可读
6. 重点约束：必须突出什么、允许几个 inset、哪些地方放大
7. 避错约束：避免画成流程图、电路原理图、品牌宣传图、纯概念图
8. 证据声明：哪些内容来自材料，哪些是推断
```

Use `generation_prompt` for the generation target, visual structure, and main diagram story.

Use `annotation_prompt` for labels, callouts, inset instructions, and explanation density.

Use `negative_prompt` for avoidances and failure-mode guards.

Use `scene_spec` to fill missing ordering, spatial boundaries, medium, key objects, and evidence notes.

## Quality Rules

- Keep `final_prompt` complete enough to paste alone.
- Preserve physical order for physical path diagrams.
- Include every material intermediate stage that affects understanding.
- Name spatial boundaries such as board, package, module, rack, chamber, tool frame, cabinet, or vehicle body.
- Require Chinese labels unless the user asks for another language.
- Ask for readable label density: fewer large labels beat many unreadable small labels.
- Mark low-confidence or inferred content explicitly through `source_index`, `uncertainty_notes`, or a short evidence statement.
- Keep provider-specific assumptions out of `manual_chatbox` output.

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

- `scene_spec` lacks a physical path order for a physical_path diagram.
- `source_index` is empty for an evidence-dependent diagram.
- requested label density will likely make the image unreadable.
- user asks for a provider payload without naming a provider.
- user asks for factual product structure and sources are weak.
