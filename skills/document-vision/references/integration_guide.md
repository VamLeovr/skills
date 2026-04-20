# Integration Guide

Downstream skills should consume this foundation in three steps:

1. Run `document-vision` on the raw files.
2. Load the normalized bundle JSON.
3. Apply domain references and business validation on top of:
   - `tables`
   - `kv_candidates`
   - `pages[].text`
   - `quality_report`

## Recommended Consumption Pattern

- Use `tables` for row/column-like source material.
- Use `--prefer-engine table_recognition_v2` when the downstream workflow mainly cares about table reconstruction but does not need full layout parsing.
- Use `--prefer-engine pp_structurev3` when the downstream workflow explicitly values layout/table reconstruction over lightweight OCR speed.
- Use `kv_candidates` for bill headers, amounts, dates, IDs, or labels.
- Use `pages[].text` as fallback context.
- Use `quality_report` to decide where downstream validation or manual review is needed.

## What Not to Do

- Do not duplicate OCR logic in the downstream skill.
- Do not put domain-specific mapping rules into `document-vision`.
- Do not treat `tables` or `kv_candidates` as already validated business facts.
