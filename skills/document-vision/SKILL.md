---
name: document-vision
description: Reusable LLM-invoked foundation for profiling PDFs/images, routing OCR/text extraction, and emitting normalized table/key-value bundles for downstream workflow skills.
---

# Document Vision

Use this skill when a workflow needs reusable document parsing rather than domain-specific extraction logic. This skill is the bottom layer for PDFs and image-like documents, including scanned pages and photographed paperwork.

## When to Use

- The user wants OCR or document parsing that should be reusable across future workflows.
- A workflow needs tables, key-value candidates, or page-level quality/risk signals from PDFs or image documents.
- A downstream skill should consume normalized parsing bundles instead of re-implementing OCR/tool routing itself.

## Workflow

1. Expand the input into supported files:
   - `.pdf`
   - `.png`
   - `.jpg`
   - `.jpeg`
   - `.tif`
   - `.tiff`
2. Run the foundation parser through the stable repo-owned CLI:

```bash
python3 /Users/vamlevord/Developer/document-vision/scripts/run_document_vision_foundation.py \
  --input "<input-path>" \
  --output-dir "<workdir>/document-vision-output" \
  --adapter generic
```

3. Read the bundle manifest at `<workdir>/document-vision-output/manifest.json`.
4. For each bundle in `<workdir>/document-vision-output/bundles/`, inspect:
   - `document_profile`
   - `engine_plan`
   - `tables`
   - `kv_candidates`
   - `quality_report`
5. Pass the normalized bundle into the downstream skill's domain logic. Do not redo OCR unless the downstream validation proves this bundle insufficient.

## Output Contract

Each bundle contains:

- `document_profile`
- `engine_plan`
- `pages`
- `tables`
- `kv_candidates`
- `quality_report`
- `artifacts`

Read the detailed contract in [references/output_contract.md](references/output_contract.md).

## Rules

- Keep business semantics out of this layer.
- Use `--adapter audit_report` only when a downstream finance workflow explicitly asks for the audit adapter.
- Prefer using the bundle in downstream skills rather than re-running raw OCR.
- If quality is weak, inspect `quality_report` and escalate only the flagged pages or files.
- Treat this as a reusable base layer, not a final extraction workflow.
- Default engines in the current foundation are:
  - `native_pdf_text`
  - `rapidocr`
  - `paddleocr`
  - `table_recognition_v2`
  - `pp_structurev3`
  - `macos_vision`
