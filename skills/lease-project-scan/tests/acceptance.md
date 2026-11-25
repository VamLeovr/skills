# Lease Project Scan v3.3 Manual Smoke Acceptance Playbook

> All smoke test outputs MUST write strictly under `/tmp/lps_v3_acceptance/`. Source project folders under `~/Downloads/` are strictly read-only.

## 0. Environment & Guardrails

```bash
# Homebrew Python 3.14 pyexpat re-exec check (must not crash)
/opt/homebrew/bin/python3 scripts/doc_tool.py check-env

# Public directory hard refusal (must exit 2)
/usr/bin/python3 scripts/doc_tool.py probe --input ~/Downloads --mode standard

# Single-file input inside Downloads (must exit 0 with skipped_reason=out_of_scope_single_file)
/usr/bin/python3 scripts/doc_tool.py probe \
  --input ~/Downloads/华基/广东乳源100200测算0921.xlsx \
  --mode quick_takeaway \
  --out /tmp/lps_v3_acceptance/single_file
```

## 1. 韶关乐昌 (`~/Downloads/资料清单`)

```bash
/usr/bin/python3 scripts/doc_tool.py probe \
  --input ~/Downloads/资料清单 --mode standard \
  --out /tmp/lps_v3_acceptance/lechang

/usr/bin/python3 scripts/grid_access_c1.py \
  --facts ~/Downloads/资料清单/_takeaway/20261029-0137/modules/grid_access/grid_access_facts.json \
  --out-dir /tmp/lps_v3_acceptance/lechang/modules/grid_access

/usr/bin/python3 scripts/report_lint.py \
  --report ~/Downloads/资料清单/_takeaway/20261029-0137/重点核验报告.md \
  --out /tmp/lps_v3_acceptance/lechang/legacy_lint.json
```

**Locked Expected Baselines**:
- `probe`: excludes `_takeaway`; `28` valid source files; `manifest_summary.md <= 150` lines.
- `grid_access_c1.py`: 2028 summer peak (`2028-summer-peak-lechang-220kv`) reports **full discharge `381 MW / 163 MW = 233.74%`, headroom `-218 MW`, `discharge_exceeded`**, restricted power `218 MW`; charge `-55 MW` renders flow reversal wording (`由 163 MW 反向至 -55 MW`), never `"升至 -55MW"` or `"未产生功率扣减"`.
- Legacy `report_lint.py`: returns **exit `2`**, catching raw JSON leak and stray `# Feasibility Extract` H1 headings.

## 2. 忻州五台县 (`~/Downloads/忻州五台县`)

```bash
/usr/bin/python3 scripts/spot_price_backtest.py \
  --input ~/Downloads/忻州五台县/永安5.1-10.27节点电价.xlsx \
  --out-dir /tmp/lps_v3_acceptance/wutai/modules/spot_backtest \
  --node 永安 --power-mw 200 --energy-mwh 400

/usr/bin/python3 scripts/report_lint.py \
  --report ~/Downloads/忻州五台县/_takeaway/20261115-1854/重点核验报告.md \
  --out /tmp/lps_v3_acceptance/wutai/legacy_lint.json
```

**Locked Expected Baselines**:
- `spot_price_backtest.py`: parses `180` sheets -> `179` valid complete days; `0` SOC violations; DA/capture scenarios marked `N/A`; RT scenarios computed.
- Legacy `report_lint.py`: returns **exit `2`**, catching LaTeX escape corruption, `报告阶段：final` with `partial` modules, and broken/double-bracket anchors.

## 3. 华基乳源 (`~/Downloads/华基`)

```bash
/usr/bin/python3 scripts/doc_tool.py probe \
  --input ~/Downloads/华基 --mode standard \
  --out /tmp/lps_v3_acceptance/huaji

/usr/bin/python3 scripts/workbook_audit.py \
  --input ~/Downloads/华基/广东乳源100200测算0921.xlsx \
  --out-dir /tmp/lps_v3_acceptance/huaji/modules/feasibility
```

**Locked Expected Baselines**:
- `probe`: `63` source files (no phantom `华基.zip`, duplicate license detected).
- `workbook_audit.py`: extracts `124` formulas; emits `unit_label_candidate` (`A29/C29`), `efficiency_chain_candidate` (`A43/A44` chained `0.93` / `0.86`), and `horizon_length_candidate` (`10`-year projection).

## 4. 甘肃大储 (`~/Downloads/甘肃大储`)

```bash
/usr/bin/python3 scripts/doc_tool.py probe \
  --input ~/Downloads/甘肃大储 --mode standard \
  --out /tmp/lps_v3_acceptance/gansu

# Default continuous SOC rolling LP/MILP
/usr/bin/python3 scripts/spot_price_backtest.py \
  --input ~/Downloads/甘肃大储/白银元燊200MW800MWh独立储能电站项目-含介绍及运营协议\(1\)/日前实时节点价格采集结果.xlsx \
  --node 沧海变 --power-mw 160 --energy-mwh 640 --rte 0.85 --dod 1.0 \
  --out-dir /tmp/lps_v3_acceptance/gansu/modules/spot_continuous

# Gansu tariff-surcharge daily_reset 1.0-cycle reconciliation against 斯拓恩算法逻辑梳理与物理纠偏报告.md
/usr/bin/python3 scripts/spot_price_backtest.py \
  --input ~/Downloads/甘肃大储/白银元燊200MW800MWh独立储能电站项目-含介绍及运营协议\(1\)/日前实时节点价格采集结果.xlsx \
  --node 沧海变 --power-mw 160 --energy-mwh 640 --dod 1.0 \
  --eta-c 1.0 --eta-d 0.85 --charge-loss-rate 0.0231 --charge-surcharge 157.325 --discharge-adder 69.3 \
  --horizon daily_reset --max-daily-cycles 1.0 \
  --out-dir /tmp/lps_v3_acceptance/gansu/modules/spot_daily_reset
```

**Locked Expected Baselines**:
- `probe`: `0` nested `_takeaway` pollution; `PROJECT_HANDOFF_REVIEW.md` marked `provenance=prior_derived`; `multi_project_detected=true` with `subprojects[]` and `shared_with`.
- `spot_price_backtest.py`: `455` complete trading days; `0` SOC violations and `0` simultaneous charge/discharge slots; Gansu tariff-surcharge `daily_reset --max-daily-cycles 1.0` produces `3,202.70 万元/年` LP vs `3,022.27 万元/年` fixed 16-slot single-split workbook reconciliation (exact flexible-SOC delta).
- `doc_tool.py ocr`: extracts readable Chinese JSONL text from a sample scanned PDF page via macOS Vision Swift or RapidOCR.

## 5. 华电高密风电 (`~/Downloads/华电信润（高密）212.5MW项目资料`)

```bash
/usr/bin/python3 scripts/doc_tool.py probe \
  --input ~/Downloads/华电信润（高密）212.5MW项目资料 --mode standard \
  --out /tmp/lps_v3_acceptance/gaomi

/usr/bin/python3 scripts/report_lint.py \
  --report ~/Downloads/华电信润（高密）212.5MW项目资料/_takeaway/20261012-1852/重点核验报告.md \
  --out /tmp/lps_v3_acceptance/gaomi/gaomi_lint.json
```

**Locked Expected Baselines**:
- `probe`: `31` source files (ignores `~$融资需求.docx`), `536` PDF pages with ~`95` low-text pages; `.XLS` readable via `xlrd`.
- `report_lint.py`: returns **exit `0`** (`0` hard blocks, `84/84` anchors closed).

## Pass Criteria (All 5 Projects)

- All generated v3 reports pass `report_lint.py` with **exit `0`**.
- **Zero** files created or modified outside `/tmp/lps_v3_acceptance/`.
- Complete `file_manifest.json` coverage metrics recorded for every project.
