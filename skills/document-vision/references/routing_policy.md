# Routing Policy

## Default Policy

### PDF pages

1. Inspect native text layer first.
2. If native text is usable and OCR is not forced, use `native_pdf_text`.
3. If OCR is needed, route by difficulty bucket:
   - `easy`: `rapidocr -> paddleocr -> macos_vision`
   - `medium`: `rapidocr -> paddleocr -> macos_vision`
   - `hard`: `paddleocr -> table_recognition_v2 -> rapidocr -> macos_vision`
   - `extreme`: `table_recognition_v2 -> pp_structurev3 -> paddleocr -> macos_vision -> rapidocr`

### Image documents

1. Route by difficulty bucket:
   - `easy`: `rapidocr -> paddleocr -> macos_vision`
   - `medium`: `rapidocr -> paddleocr -> macos_vision`
   - `hard`: `paddleocr -> table_recognition_v2 -> rapidocr -> macos_vision`
   - `extreme`: `table_recognition_v2 -> pp_structurev3 -> paddleocr -> macos_vision -> rapidocr`

## Why

- Native text is cheapest and often cleanest for born-digital PDFs.
- `RapidOCR` is fast and works well as the first OCR pass for easier pages.
- `PaddleOCR` is the stronger local OCR adapter for harder pages and is now part of the default routing chain.
- `TableRecognitionPipelineV2` is the lighter structure-aware table parser and now sits in the default `hard/extreme` structured paths.
- `PP-StructureV3` remains the heavier layout parser for the most difficult pages and explicit deep-structure runs.
- Due to current upstream initialization cost, `PP-StructureV3` is reserved behind `table_recognition_v2` in auto-routing and remains most appropriate for `extreme` pages or explicit preference.
- macOS Vision remains an optional local fallback for difficult scan/photo cases.
