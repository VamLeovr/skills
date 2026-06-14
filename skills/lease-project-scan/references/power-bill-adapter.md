# Power Bill Adapter Boundary

This file is retained as a historical boundary note. `lease-project-scan` no longer dispatches electricity-bill OCR or extraction.

Current rule:

- Run bill extraction as an independent workflow.
- Feed finished bill outputs back into project scan through [external-power-bill-results.md](external-power-bill-results.md).
- Treat imported bill data as source material with coverage, status, and evidence links.
- Quote annual electricity, annual bill amount, and weighted average price only from a ready imported result.
- Do not output meter numbers.
