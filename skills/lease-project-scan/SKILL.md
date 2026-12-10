---
name: lease-project-scan
description: Scan already-unzipped China financial leasing project folders into a Chinese takeaway report and structured evidence pack. Use when the user provides a local project folder, 租赁项目资料, 尽调材料, or asks for 项目结构梳理, 重点核验报告, 十分钟 Takeaway, 承租人/担保/EPC/备案/接入/征信/政策 analysis for commercial PV, distributed PV, 工商业光伏, grid storage, 电网侧独立储能, 共享储能, 大储, or onshore/offshore wind projects.
---

# Lease Project Scan (v3.5)

Produce an evidence-linked Chinese `重点核验报告.md` from an already-unzipped project folder. Source files are strictly read-only. Complete contracts cover `commercial_pv`, `grid_storage`, and `wind_power` (`onshore_centralized` subtype); `commercial_storage` and `heavy_truck_charging` output an intake note.

## Architecture

1. **Deterministic I/O (`scripts/doc_tool.py`)**: runtime probe, file indexing, text extraction, page rendering, OCR fallback, and atomic `record-module` manifest tracking.
2. **Deterministic Math/Audit Engines**: `scripts/grid_access_c1.py` (C1 bidirectional access check), `scripts/spot_price_backtest.py` (continuous SOC LP/MILP backtest with FM capacity split, dual-file DA/RT input, bilateral fee mapping, and offline audit dashboard), `scripts/workbook_audit.py` (Excel formula/candidate/error-code audit).
3. **Agent Direct Composition**: follow the mandatory execution order below, run live official policy search (via [references/official-source-seeds.md](references/official-source-seeds.md)), and write `重点核验报告.md`, `evidence_index.csv`, and `risk_register.csv` directly.
4. **Deterministic Obsidian Compiler (`scripts/finalize_obsidian.py`)**: compiles citations (`[^F-001]` / `[F-001](#f-001)`) and `## 证据索引` entries into Obsidian bidirectional block links (`[[#^F-001|[F-001]]]`, table-escaped `\|`, `^pNN`/`^tNN` anchors, and `- **F-001** ... · ↩ [[#^p01|0]] ^F-001`).
5. **Deterministic Quality Gate (`scripts/report_lint.py`)**: validates bidirectional Obsidian or legacy anchors, `F-`/`E-` prefixes, status header, section hierarchy, math/tilde escaping, temporal consistency, and engine table/prose numeric parity.

## Execution Order & Policy Override Rules

1. **Mandatory Execution Order**:
   `doc_tool.py probe` (read `manifest_summary.md`) -> **live official online policy search** (mandatory for `standard` and `deep`) -> core file text extraction and visual reading of key scanned pages -> run triggered deterministic engines (`grid_access_c1.py`, `spot_price_backtest.py`, `workbook_audit.py`) -> compose `重点核验报告.md` + `evidence_index.csv` + `risk_register.csv` -> run `finalize_obsidian.py` -> pass `report_lint.py` (`exit 0`) -> (`deep` mode only: spawn independent read-only review subagent, revise, and re-compile/re-run `report_lint.py`).
2. **New Rules Override Historical Project Files (Iron Rule)**:
   When historical grid-access review minutes, feasibility study assumptions, or client models inside the project folder conflict with **currently effective official formal rules** retrieved online, **every section** of the report (including Section 0 Takeaway, Section 5 access/dispatch rules, Section 6 revenue/backtest audit, Section 8 policy scan, and Section 10 risk register) uniformly adopts the current official rules as the governing basis and notes `"项目所附历史文件口径已于 X 年 X 月被新规替代"` at the corresponding point. Self-contradiction—citing repealed rules in Sections 0/5/6 while listing current rules in Sections 8/9—is strictly prohibited.

## CLI Reference

```bash
python3 scripts/doc_tool.py check-env
python3 scripts/doc_tool.py probe --input <path> --mode <quick_takeaway|standard|deep> [--subproject <name>]
python3 scripts/doc_tool.py read <file> [--pages 1-5,8]
python3 scripts/doc_tool.py render <file> --pages 1-3 --dpi 180 --out-dir <run_dir>/_work/visual_check/
python3 scripts/doc_tool.py ocr <file> [--pages 1-20]
python3 scripts/grid_access_c1.py --run <run_dir>   # or --facts <json> --out-dir <dir>
python3 scripts/spot_price_backtest.py --input <excel> --out-dir <run_dir>/modules/spot_backtest --node <node>
# Dual-file DA/RT & FM capacity split / C1 limit injection:
# python3 scripts/spot_price_backtest.py --da-input <da> --rt-input <rt> --out-dir <run_dir>/modules/spot_backtest --node <node> [--fm-reserved-mw <mw> | --fm-reserved-ratio <r>] [--c1-summary <c1_results.json>] [--enforce-c1-cap --c1-months 6,7,8,9 --c1-hours 10-22]
python3 scripts/workbook_audit.py --input <excel> --out-dir <run_dir>/modules/feasibility
python3 scripts/finalize_obsidian.py --report <run_dir>/重点核验报告.md
python3 scripts/report_lint.py --report <run_dir>/重点核验报告.md --run <run_dir>
```

## Outputs & Guardrails

- **Default Output Dir**: `<base>/_takeaway/<slug>-YYYYMMDD-HHMMSS/` (never modify, move, or rename source files; resolve `共享盘/share` generically only when user supplies a shared drive path).
- **Minimal Core Outputs**:
  - `重点核验报告.md` (single main report)
  - `储能现货回测审计看板.html`（及多组对照 `储能现货回测审计看板_<tag>.html`，运行 `spot_price_backtest.py` 时自动镜像至 `<run_dir>/` 根目录与报告平级）
  - `file_manifest.json` (`lps_manifest.v3`) & `manifest_summary.md` (read this first, `<= 150` lines)
  - `evidence_index.csv` (6 cols, `utf-8-sig`; `F-` for `local`, `E-` for `engine`/`web`) & `risk_register.csv` (6 cols, `utf-8-sig`, `;`-separated IDs)
  - `lint_report.json` (written/checked via `report_lint.py`)
  - `modules/` created **only** for actually executed engines (`grid_access/`, `spot_backtest/`, `feasibility/`, `external_power_bill/`).
- **Directory & Multi-Project Guardrails**:
  - Public root directories (`~`, `~/Downloads`, `~/Desktop`, `~/Documents`, `/`, iCloud Desktop/Documents) are hard-refused (exit 2).
  - Single-file input (even inside `~/Downloads`) is allowed (`skipped_reason=out_of_scope_single_file`, indexes only that file).
  - Multi-project folders split per subproject (`--subproject <name>`); root shared files are flagged `shared: true` with `shared_with`.
  - Files marked `provenance=prior_derived` (prior AI reports/manifests/handoffs/internal drafts) are **excluded** from evidence anchors.
  - Archives (`*.zip`, `*.rar`, `*.7z`, `*.tar`, `*.gz`, `*.tgz`) are listed in `archives[]` only and never unpacked.

## Reading & Visual Strategy

1. Run `doc_tool.py probe` and read `manifest_summary.md` first, then run live official policy search (`standard` / `deep`) before extracting and judging project files.
2. Read text-layer PDFs, Office docs (`.docx/.doc/.pptx/.rtf`), and spreadsheets (`.xlsx/.xls`) via `doc_tool.py read`.
3. For key scanned pages, single-line diagrams, stamps, or payment receipts, call `doc_tool.py render --dpi 180 --out-dir <run_dir>/_work/visual_check/` and inspect PNGs directly with native multimodal vision. In `standard` and `deep` modes, **关键合同签署盖章页（EPC 合同、运维协议、土地租赁/转租合同、担保函）及关键批复/一次接线图/土地意向协议扫描页必须调用 `doc_tool.py render` 做原生视觉核验**，严禁未看签章页直接将“承租人单方盖章”误判为“全空未签章打印件”。
4. For bulk scans (>30 pages) or non-vision runtimes, call `doc_tool.py ocr` (macOS Vision Swift or RapidOCR).
5. When `capabilities.ocr=false`, follow the visual page budget (`quick_takeaway <= 40`, `standard <= 150`, `deep` unlimited; priority: 接入批复 → 备案 → 合同签章页 → 担保函), mark read pages via `doc_tool.py mark-read`, and keep unread pages explicit in `manifest.run.coverage`.

## Run Modes

| Mode | Trigger | Behavior |
|---|---|---|
| `quick_takeaway` | 十分钟 / 快扫 / preview | Fast single pass; policy may be `policy_unverified` if offline/skipped (never fabricate from memory). |
| `standard` | Default | Mandatory online official policy search + full contract report + triggered engines + `report_lint.py` exit 0. |
| `deep` | 完整复核 / 深度 / 复算 | Runs `standard`, spawns 1 independent read-only review subagent using [references/deep-review-checklist.md](references/deep-review-checklist.md), revises report, and re-runs `report_lint.py`. |

## Project Type Routing & Contracts

Classify `commercial_pv`, `grid_storage`, `wind_power`, `commercial_storage`, `heavy_truck_charging`, or `unknown` from indexed files:
- `commercial_pv`: follow [references/report-contract.md](references/report-contract.md).
- `grid_storage`: follow [references/grid-storage-contract.md](references/grid-storage-contract.md) and [references/grid-storage-domain-reference.md](references/grid-storage-domain-reference.md).
- `wind_power`: follow [references/wind-project-contract.md](references/wind-project-contract.md) (`onshore_centralized` full contract; other subtypes mark subtype gaps).
- `commercial_storage`, `heavy_truck_charging`, `unknown`: output intake note (file coverage, parties, blockers).

## Sibling Skill Routing

| Scenario | Routing | Boundary |
|---|---|---|
| Batch electricity bill extraction | `power-bill-router` | Project scan only imports existing outputs via [references/external-power-bill-results.md](references/external-power-bill-results.md). |
| Commercial PV / user-side storage power consumer (primary repayment source) | `dd-research` | Route corporate operating DD of the primary power-using enterprise to `dd-research`. |
| Grid storage / wind guarantor (secondary repayment source) | **Main report (NO `dd-research`)** | Complete guarantor checklist & reconciliation inline using the 5 cross-check baselines in [references/report-contract.md](references/report-contract.md). |
| Enterprise PRC credit reports & group bank-credit ledgers | `credit-analysis` (on demand) | Route structured corporate PBOC credit & group bank-ledger extraction/aggregation to `credit-analysis`, producing `授信及征信明细.xlsx` and `creditbundle.json`; heavy audit-statement cross-footing awaits phase-2 `financial-analysis`. |
| Personal credit reports (自然人征信) | **Main report (direct extraction)** | Main model extracts active loan/card/guarantee items directly per credit summary rules (pending future `credit-analysis` personal-credit support). |

## Engine Embedding & Quality Gate

- **Embed Engine Tables**: Copy each executed engine's `.table.md` verbatim inside `<!-- engine:<name> -->...<!-- /engine -->` (`c1`, `spot_backtest`, `workbook_audit`). `report_lint.py` enforces exact numeric multiset parity and checks `prose: true` anchors. 多组现货对照目录可落盘于 `modules/spot_backtest_<tag>/`；正文仅需展示主表 `<!-- engine:spot_backtest -->`，若正文需同表对照展示辅组，嵌入 `<!-- engine:spot_backtest:<tag> -->...<!-- /engine -->`。
- **No Privacy Redaction**: Keep natural person names, roles, and bank account verification details intact.
- **Status Header Rule**: Top header requires `运行模式`, `报告阶段`, `专业模块`, `覆盖率` (recommended Obsidian Callout `> [!info] 核验状态与覆盖边界` with `> - **字段**：值`). `报告阶段：final` is allowed **only** when every planned/executed module is `ready` (or `skipped_reason=out_of_scope_single_file`); otherwise use `partial_final`.
- **Mandatory Gate**: Run `python3 scripts/finalize_obsidian.py --report <run_dir>/重点核验报告.md` then `python3 scripts/report_lint.py --report <run_dir>/重点核验报告.md --run <run_dir>` before delivery and resolve all hard blocks (`exit 2`) until `exit 0`.

## References

- [references/schemas.md](references/schemas.md): `lps_manifest.v3`, 6-col CSVs, engine anchor contract, and `lint_report.json`.
- [references/report-contract.md](references/report-contract.md): shared rules, 5 cross-check baselines, and commercial PV contract.
- [references/grid-storage-contract.md](references/grid-storage-contract.md): grid-storage sections 0-12, C1, spot backtest, and workbook audit hooks.
- [references/wind-project-contract.md](references/wind-project-contract.md): wind stage gates, 136 mechanism pricing, and market revenue bridge.
- [references/grid-storage-domain-reference.md](references/grid-storage-domain-reference.md): qualitative storage engineering, node, and operator review lens.
- [references/official-source-seeds.md](references/official-source-seeds.md): official national and provincial policy retrieval seeds.
- [references/deep-review-checklist.md](references/deep-review-checklist.md): `deep` mode independent read-only review checklist.
- [references/external-power-bill-results.md](references/external-power-bill-results.md): optional external power-bill import rules.
- [assets/spot-dashboard-ui-spec.md](assets/spot-dashboard-ui-spec.md): Editorial Audit Terminal v1.0 UI design specification & QA gates for 96-slot spot audit dashboards and multi-tab synthesis dashboards.
