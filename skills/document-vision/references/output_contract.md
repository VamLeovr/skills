# Output Contract

Each processed document emits one normalized JSON bundle.

## Top-Level Fields

- `bundle_version`
- `source_path`
- `document_profile`
- `engine_plan`
- `pages`
- `tables`
- `kv_candidates`
- `quality_report`
- `artifacts`

## `document_profile`

- `file_type`
- `page_count`
- `has_text_layer`
- `difficulty`
- `risk_tags`

## `engine_plan`

- `steps`: every attempted engine step with reason and quick quality stats
- `final_engines`: final chosen engine per page

## `pages`

For each page:

- `page_index`
- `engine`
- `text`
- `text_length`
- `avg_score`
- `warnings`
- `risk_tags`
- `line_candidates`

## `tables`

Best-effort table candidates built from grouped line rows. These are not domain-validated tables.

When `pp_structurev3` or `table_recognition_v2` is selected, table candidates may also include structure-derived metadata such as:

- `source`
- `html`
- `cell_box_count`

## `kv_candidates`

Best-effort key-value candidates inferred from line structure.

## `quality_report`

- `manual_review_pages`
- `bundle_warnings`
- `page_difficulties`

## `artifacts`

Reserved for debug/profile metadata that downstream skills may use when deciding whether to trust the page output.

Current artifacts include:

- page profiles
- structure blocks when a structure-aware engine such as `pp_structurev3` is selected
