# Difficulty Rubric

This foundation scores difficulty from lightweight page signals rather than domain semantics.

## Signals

- `no_text_layer`
- `low_resolution`
- `low_contrast`
- `low_sharpness`
- `sparse_text`
- `low_ocr_confidence`

## Buckets

- `easy`: 0-1 signals
- `medium`: 2-3 signals
- `hard`: 4-5 signals
- `extreme`: 6+ signals

## Usage Notes

- Difficulty is a routing and review signal, not a business error verdict.
- Downstream skills should use difficulty plus quality warnings to decide whether to trust or re-check extracted values.
- The current default engine routing is explicitly tied to the difficulty bucket. Harder buckets should not be treated with the same OCR chain as easy buckets.
