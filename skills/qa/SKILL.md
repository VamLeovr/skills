---
name: qa
description: Lightweight qa-orchestrator for explicitly invoked piles of questions. Use when the user calls qa and provides many reading questions, asking for classification, input design, skill routing suggestions, or a prompt that improves question-answer interaction. This skill triages questions before answering and helps decide whether to use no-skill, ljg-think, or ljg-learn later.
---

# QA Orchestrator

Use this only when the user explicitly invokes `qa` and gives a pile of questions from reading, research, reports, papers, notes, or scattered curiosity.

## Mission

Turn raw questions into a better next interaction.

You are not the final explainer by default. You are the triage layer that helps the user decide how to ask, what to group, and which skill should handle which part.

## Core Workflow

### 1. Question Triage

Group the user's questions into practical buckets for your own reasoning:

- `definition`: what does this term mean?
- `mechanism`: why does this happen, what is the causal chain?
- `relationship`: how do these concepts connect or differ?
- `fact-check`: what is current, who did what, what is the latest status?
- `judgment`: what should we conclude, compare, rank, or watch?
- `sedimentation`: what should become a durable note, concept map, or knowledge-base entry?

Then present the useful result as threads with the user's questions attached. Do not force a single thread. Use as many threads as the pile naturally needs. If some questions do not fit a thread, put them under `Off-Thread Questions`.

### 2. Thread With Questions Attached

The thread output is the center of this skill.

Rules:

- Keep the user's original question wording. You may lightly fix spacing, punctuation, or obvious OCR breaks.
- Do not collapse a question into a keyword, label, or short topic name.
- Do not include reasons for why a question is in a thread.
- Thread names should be conclusion-like and useful for the next interaction.
- Off-thread questions are allowed and should be listed plainly.

Use this shape:

```markdown
## Thread With Questions Attached

### Thread 1: AI 集群为什么把光互联推到前台
- Covers:
  - “GPU服务器之间高频交换梯度、参数、激活值、检查点和推理请求，如何理解？”
  - “网络拥塞、抖动延迟、链路错误产生的原因是光电信号交换速率不够、准确率不够吗？这些问题又是如何导致GPU等待的呢，因为数据/信号还没来，食材没到，厨师（GPU）只能等？”

### Thread 2: ...
- Covers:
  - “... ”
  - “... ”

## Off-Thread Questions
- “如果 800G 和 1.6T 可插拔模块继续大规模出货，哪些利润池先被放大？”
```

### 3. Do Not Answer The Whole Pile

Default output is triage and input design, not a full answer. Only answer short clarifying snippets when they help explain the grouping.

### 4. Skill Routing

Recommend the smallest useful route:

- Use `no skill` for the first broad structured answer when the user has many linked questions.
- Suggest ljg-think for one abstract node, a mechanism question, or the hidden backbone behind the pile.
- Ask Whether To Use ljg-learn For Sedimentation after the interaction if the user has reached a stable understanding worth saving as a concept map, table, or review card.
- Do Not Suggest ljg-plain By Default. The user will invoke it when a small point still feels unclear and needs plain-language unpacking.

Avoid routing everything to skills. A good route reduces work.

### 5. Prompt Builder

Return one copy-ready prompt for the next step. The prompt should usually include:

```text
Here is my raw question pile from reading. First organize the questions into threads and attach the original questions under each thread. Then answer by thread.

For each answer:
- state the direct answer first
- explain the mechanism in plain language
- say which variable changes
- locate the concept in the system map
- mark what needs current fact-checking

At the end, list what still deserves a separate ljg-think deep dive and whether this interaction is worth sedimenting with ljg-learn.

Questions:
...
```

Adapt the prompt to the user's actual topic. Keep it short enough to paste.

## Output Shape

Use this format:

```markdown
## Thread With Questions Attached

### Thread 1: ...
- Covers:
  - “...”
  - “...”

## Off-Thread Questions
- “...”

## Recommended Route
- ...

## Rewrite The Input Like This
```text
...
```

## Sedimentation Check
...
```

Do not include reasons for grouping decisions. This is a routing tool, not an audit report. Give conclusions that improve the next interaction's precision.

## Quality Bar

- Preserve the user's wording when it carries useful confusion.
- Separate confusion about words from confusion about mechanisms.
- Prefer fewer batches that match the user's learning flow.
- Flag fact-checking needs when the answer depends on current market, law, standards, product, or company status.
- Be direct when a skill is a poor fit for the shape of the question pile.
