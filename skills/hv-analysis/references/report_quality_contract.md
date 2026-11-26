# hv-analysis Report Quality Contract

Final reports must satisfy this contract before PDF delivery.

## Heuristic Cards

Use exactly:

```html
<div class="heuristic-card heuristic-judgment">
  <div class="heuristic-label">启发式提问｜判断追问</div>
  <div class="heuristic-body">这里写一个真正的问题，且以问号结尾？</div>
</div>
```

Allowed card type classes:

- `heuristic-judgment`
- `heuristic-market`
- `heuristic-counter`
- `heuristic-practical`

Rules:

- One card contains one question.
- The body ends with `？` or `?`.
- The body contains no declarative tail after the question mark.
- Cards appear near the paragraph that triggers them.

## Term Cross-References

正文首次高摩擦术语使用:

```html
<a class="term-xref" href="#term-e3">SerDes<sup>E3</sup></a>
```

Glossary anchor:

```html
<span id="term-e3">E3 SerDes</span>
```

Rules:

- `href` and glossary `id` must match.
- Superscript code uses `E` + number.
- Reused high-friction terms may repeat the marker when it helps navigation.

## Heading Numbering

Top-level report sections use Arabic numbers:

```markdown
## 1、研究对象与结论预览
## 2、纵向演进
## 3、横向格局
```

Rules:

- `##` headings are monotonic.
- Chinese top-level numbering is a lint error.
- `### 8.1` style subsection numbering is allowed under the relevant Arabic top-level section.

## Extension Reading

`延伸阅读材料` is a learning path. It must include at least:

- 标准/联盟
- 厂商技术文档
- 学术/arXiv/论文
- X/thread/公开讨论
- podcast/interview/talk

Each item includes:

- material link in `doc-ref` format;
- why read it;
- which section to read, listen, or watch;
- which reader question it answers.
