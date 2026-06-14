# Grid Storage Domain Reference

Purpose: long-form weak-evidence reference for `lease-project-scan` grid-side independent storage projects. Use this file to give agents a richer business and technical frame before project-specific evidence, feasibility reports, contracts, official policy scans, and access approvals.

Evidence level: `reference_only`. This file is an industry reference pack distilled from user-provided materials. Numbers here guide questions, search direction, and sanity checks. Project conclusions must be calibrated by official policy, project documents, contracts, access approvals, and current market rules.

Source files:

| Source ID | File | SHA-256 | Notes |
| :--- | :--- | :--- | :--- |
| SRC-PDF-TRAINING | `/Users/Shared/share/大储参考资料/0529-独立储能电站系统性培训-电子课件.pdf` | `a4e7c2bfa5b7b6b0dadd0a385b72e2c7a18c5ffa40c64513a2bdcb9946796a5a` | 125-page training deck, extracted with `pdftotext -layout`; page anchors use PDF page numbers from extraction. |
| SRC-XLS-BENCHMARK | `/Users/Shared/share/大储参考资料/各省独立储能收益汇总表2026.5.17.xls` | `faa59f4fd2ec515b9db8b9f94f774180296cb977ea8ff665f7033c019bf87734` | Province benchmark workbook, parsed from `Sheet1`; row anchors use original sheet row numbers. |

Runtime use:

| Mode | Use rule |
| :--- | :--- |
| `fast` | Read this file's quick dictionaries and province labels only. Use it to frame the report, while marking policy and revenue modules as partial if no current official scan runs. |
| `standard` | Read this file plus `grid-storage-regional-practice-reference.md` and `grid-storage-quant-evidence.csv`. Use province cards and benchmark rows as weak support, then run current official policy scan. |
| `deep` | Read all reference-pack files. When feasibility assumptions conflict with this pack or official policy, trace to the source page or XLS row and request project-specific evidence or current rules. |

## 1. Core Thesis For Independent Grid-Side Storage

Independent storage should be understood as a market-facing flexibility asset. Its value comes from turning power-system volatility into dispatchable capacity, market arbitrage, and auxiliary services. The financing question is therefore less "does the project have installed capacity?" and more "can this asset reliably convert node, market, and dispatch conditions into cash flow?"

The project scan should always connect four layers:

```text
System need
  *renewable penetration, load curve, grid constraints, peak shortage, curtailment*
-> Physical deliverability
  *access node, transformer, busbar, line, metering, AGC/AVC, available interval*
-> Market monetization
  *spot spread, medium/long-term positions, frequency regulation, capacity payment*
-> Credit conversion
  *operator floor, settlement cycle, deduction terms, guarantors, contingent liabilities*
```

## 2. Policy Migration Frame

### 2.1 136 document and the end of forced co-located storage

Training deck reference: SRC-PDF-TRAINING page 20.

The deck frames 2025 document 136 as the end of mandatory storage as a precondition for new-energy approval, grid connection, or on-grid tariff treatment. The deck's weak-evidence market read is:

| Item | Deck statement | Use in project scan |
| :--- | :--- | :--- |
| Capacity leasing price | Capacity leasing fell from roughly `200-400元/kW·年` to `100-150元/kW·年`. | Treat old feasibility reports relying on high capacity-leasing income as stale until current contract or local policy confirms. |
| IRR pressure | Some projects dropped to `2.2%-3.5%` IRR after forced demand weakened. | Ask whether the project still relies on capacity leasing as a primary revenue item. |
| Sector transition | Storage value returns to real market demand. | Check actual market participation, dispatch, and node value. |

### 2.2 114 document and capacity-price logic

Training deck reference: SRC-PDF-TRAINING pages 22-23.

The deck frames document 114 as establishing a capacity-price path for new storage. The formula in the deck:

```text
容量电价收益 = 当地煤电容量电价标准 × 折算比例
折算比例 = 满功率连续放电时长 / 全年最长净负荷高峰持续时长
最高不超过 1
```

Deck example for Gansu:

```text
100MW / 400MWh project
折算比例 = 4h / 6h = 0.67
容量电费 = 100MW × 0.67 × 330元/kW·年 × 89.53% = 1935万元/年
```

Deck's broad revenue mix after capacity-price formation:

| Revenue bucket | Deck indicative share | Treatment |
| :--- | :--- | :--- |
| Capacity price | `20-30%` | Stable base if local implementation exists. |
| Energy trading | `40-50%` | Needs node or zone price backtest. |
| Auxiliary service | `20-30%` | Needs market rules, qualification, K value, call probability, AGC performance. |

### 2.3 Duration economics

Training deck reference: SRC-PDF-TRAINING page 23.

The deck gives a Gansu duration comparison under `100MW`, `87%` efficiency, `330元/kW·年` capacity-price benchmark:

| Duration | Capacity revenue | Spot arbitrage revenue | Total revenue | Battery incremental spread |
| :--- | :--- | :--- | :--- | :--- |
| 2h | `985万元/年` | `1,588万元/年` | `2,573万元/年` | `250元/MWh` |
| 4h | `1,969万元/年` | `2,821万元/年` | `4,790万元/年` | `230元/MWh` |
| 6h | `2,953万元/年` | `4,077万元/年` | `7,030万元/年` | `214元/MWh` |

Scan implication: long duration raises capacity revenue, while marginal arbitrage efficiency may fall as low-price charging opportunities saturate. Review duration choice against local capacity-price denominator, battery capex, dispatch frequency, and actual node-price distribution.

## 3. Development And Site Selection

### 3.1 Three development elements

Training deck reference: SRC-PDF-TRAINING page 26.

| Element | What to verify | Failure mode |
| :--- | :--- | :--- |
| Access substation and node | Capacity/load data, access interval, project scale, income forecast from operator or consultant. | No available access route, power cannot be delivered, investment loses its grid value. |
| Land acquisition | County/district government, natural resources bureau, planning conditions, site visit, neighboring objections, nearby railway/highway constraints. | Project cannot be built or land defects delay construction. |
| Project filing and inclusion in plan | Provincial energy development plan, solicitation response, expert review, inclusion in construction plan or storage plan. | Project lacks policy qualification and may lose revenue eligibility. |

### 3.2 Node selection method

Training deck reference: SRC-PDF-TRAINING page 26.

| Dimension | Preferred | Watch item |
| :--- | :--- | :--- |
| Grid structure | Mesh grid preferred; radial grid requires assessment; chain structure carries higher risk. | Section margin, N-1, transformer loading, voltage stability. |
| Physical node | New-energy base export end and transmission corridor bottleneck are favored. Load center can work when spread and peak demand are strong. | Shared transformer, shared line, metering boundary, dispatch control. |
| Power market | Spot, frequency regulation, and capacity-price mechanisms raise revenue visibility. | Current official rules and settlement trial status. |

Decision path:

```text
Grid structure
  *mesh, radial, chain, and section constraints*
-> Node position
  *new-energy export end, load center, bottleneck corridor*
-> Market mechanism
  *spot, frequency regulation, capacity payment*
-> Revenue test
  *IRR threshold, debt coverage, operator floor*
```

### 3.3 Site selection five factors

Training deck reference: SRC-PDF-TRAINING page 28.

| Factor | Practical checks for project scan |
| :--- | :--- |
| Section and node | Grid structure, section flow, new-energy-rich area or load center, node price, congestion value, grid-end risk. |
| Substation and interval | Voltage level, load/source condition, available interval, access method, annual load matching. |
| Land and environment | Industrial land preference, land cost, acquisition timeline, geological stability, flat site, transport conditions. |
| Outgoing line distance | Distance to target substation, corridor crossings, railway/highway/river crossings, tower-sharing feasibility. |
| System need survey | Local grid absorption capacity, opinions from economic research institute or electric power research institute, surrounding project pipeline. |

Rule of thumb from deck: selected site should usually be within `3km` of target substation, subject to project-specific route and corridor conditions.

### 3.4 Shared substation and outgoing-line review

Use this section when project files show shared substation, shared main transformer, shared busbar, shared outgoing line, shared metering gateway, or co-located photovoltaic/wind/storage assets. Feasibility reports and access replies often give only the access scheme, so the report should turn the scheme into concrete questions for the customer, grid company, and operator.

| Review dimension | What to extract from files | Practical impact to analyze |
| :--- | :--- | :--- |
| Market-subject boundary | Whether storage is an independent market subject, independent settlement unit, or part of a shared station. | Determines whether spot, frequency regulation, capacity payment, and floor settlement can be measured independently. |
| Physical deliverability | Shared transformer capacity, busbar section, outgoing-line rating, N-1 limits, planned maintenance mode. | When nearby PV or wind is at high output, storage discharge may be curtailed by the same physical export path. |
| Charging source | Grid charging, renewable surplus charging, or mixed charging. | Affects charging cost, green-power/market settlement, SOC planning, and whether midday surplus improves economics. |
| Metering boundary | Gateway meter, storage-side meter, auxiliary power meter, renewable-side meter. | Controls revenue attribution, auxiliary load allocation, efficiency calculation, and operator floor measurement. |
| Dispatch/control path | Independent EMS/AGC/AVC controller or unified station controller. | Determines response speed, AGC independence, K-value, performance assessment, and fault isolation. |
| Constraint history | Past year curtailment, charge limit, discharge limit, section constraint, AGC limit, outage. | Converts theoretical access risk into expected revenue haircut or material request. |
| Floor deduction | Whether shared-facility fault, renewable curtailment, dispatch restriction, or meter dispute is excluded from operator floor. | Affects whether the floor is a true cash-flow support or a conditional performance promise. |

Question list for customers, grid-side contacts, and operators:

```text
储能是否作为独立市场主体参与现货和辅助服务？
储能与光伏/风电是否共用主变、母线、送出线路、计量关口？
光伏或风电满发时，储能放电是否会被送出容量限制？
储能充电电源来自电网、可再生能源余电，还是混合来源？
AGC/AVC 指令下发到储能独立控制器，还是场站统一控制器？
过去一年该节点是否出现限发、限充、限放、断面约束？
共用设施故障、检修、限电时，运营兜底是否扣减？
```

## 4. Equipment Value And Technical Indicators

Training deck references: SRC-PDF-TRAINING pages 28-31.

The deck treats equipment value as a revenue constraint. Report extraction should search feasibility reports, EPC contracts, technical specifications, warranties, performance guarantees, and operation contracts for these indicators.

| Indicator | Why it matters | Deck quantitative hints | Report action |
| :--- | :--- | :--- | :--- |
| Online rate | Determines usable dispatch hours. | Online rate improvement from `95%` to `99%` reduces annual downtime by about `350h`; deck estimates annual gain around `144万元`. | Ask for availability guarantee, downtime history, liquidated damages, spare part response. |
| System efficiency | Directly changes arbitrage margin. | For `400MWh` plant, each `1%` system efficiency uplift may add about `240万元/年` in deck example. | Confirm measurement point at grid connection point and auxiliary load treatment. |
| Depth of discharge, DOD | Determines single-cycle output and usable capacity. | Deck compares `99%`, `95%`, `90%` DOD topologies and cites annual revenue uplift up to `345万元`. | Check BMS/EMS limits, safety margins, contract performance guarantee. |
| Capacity degradation | Determines full-life revenue. | Deck cites project IRR sensitivity to slow vs fast degradation, with gap up to `5.5 percentage points` in one market example. | Check degradation curve, replacement obligation, SOH warranty, augmentation plan. |

Efficiency definition to use in reports:

```text
综合效率 = 放电电量 / (充电容量 + 所有辅助控制电源)
measurement point should be at grid connection point.
```

Training deck reference: SRC-PDF-TRAINING page 31.

## 5. Revenue Dictionary

| Revenue channel | What it means | Key evidence needed |
| :--- | :--- | :--- |
| Spot arbitrage | Charging at low price and discharging at high price under spot or market price signals. | One-year 15min node/zone price, charge/discharge strategy, efficiency, SOC limits, market participation rules. |
| Medium/long-term spread | Contracting across periods or price curves to lock part of revenue. | Contract rules, allowed trading periods, deviation responsibility, settlement path. |
| Primary frequency regulation | Fast response to frequency deviations, often based on performance and mileage. | Qualification, response time, K value, compensation rule, AGC performance, call frequency. |
| Secondary frequency regulation | AGC-based dispatch and mileage compensation. | AGC access, mileage price, regulation depth, K coefficient, settlement rules. |
| Peak shaving or supply guarantee | Dispatch to reduce system peak or ensure power supply. | Current auxiliary service rule and whether market still separately pays peak-shaving. |
| Backup, ramping, black start, reactive compensation | Special auxiliary products when local market recognizes them. | Product definition, qualification, price, call record, settlement rule. |
| Capacity compensation or capacity price | Payment for reliable capacity or effective capacity. | Official implementation rule, applicable storage type, duration requirement, capacity coefficient, settlement body. |
| Capacity leasing | Leasing capacity to new-energy projects or other entities. | Lease contract, counterparty, unit price, term, cancellation risk after 136 document. |
| Local subsidy or reward | Construction, discharge, or operation subsidy. | Official document, eligibility, duration, budget source, payment history. |
| Operator floor or deficit make-up | Contractual cash-flow support from operator or floor obligor. | Floor formula, deduction terms, data confirmation, payment path, obligor credit. |

## 6. Market Practice Signals By Region

Use detailed cards in `grid-storage-regional-practice-reference.md`. This section gives quick labels only.

| Region | Weak-evidence label | Main weak-evidence signal |
| :--- | :--- | :--- |
| Ningxia | `needs_policy_scan_confirmation` | Capacity/spot/auxiliary three-layer model; long-duration and Ningdong/Wuzhong regional advantages appear in the deck. |
| Gansu | `needs_policy_scan_confirmation` | Spot plus frequency regulation plus capacity-price logic; duration and AGC performance are central. |
| Shandong | `needs_policy_scan_confirmation` | Spot arbitrage as core, capacity compensation as base, auxiliary as increment; negative price pressure shows storage value. |
| Shanxi | `needs_policy_scan_confirmation` | Frequency regulation and spot arbitrage are the key deck themes; peak shaving may be stale and needs current rule check. |
| Mengxi | `needs_policy_scan_confirmation` | Discharge-based local compensation, spot spread, long compensation period, and 100MW/400MWh model appear in deck and benchmark. |
| Guangdong | `needs_policy_scan_confirmation` | Benchmark workbook shows strong IRR and large secondary frequency-regulation revenue assumption; official capacity policy must be verified. |
| Zhejiang | `needs_policy_scan_confirmation` | Benchmark shows high spot revenue and moderate capacity component; settlement rules matter. |
| Sichuan/Shaanxi | `needs_policy_scan_confirmation` | Benchmark points to peak-shaving/price-spread/auxiliary mix; official rules decide revenue eligibility. |

## 7. Operator And Floor Structure

Training deck reference: SRC-PDF-TRAINING page 86.

Common floor/operation structures:

| Structure | Meaning | Project-scan focus |
| :--- | :--- | :--- |
| Soft entrusted operation | Operator earns service fee and may share excess revenue; shortfall may be deducted from fee or backed by guarantee. | Fee size, guarantee amount, floor duration, deduction limits, true cash coverage. |
| Hard entrusted operation | Operator participates as shareholder or deeper risk-sharing party. | Capital contribution, dividend rights, service fee waterfall, related-party conflicts. |
| Partial floor plus sharing | Minimum revenue guaranteed, excess split by agreed ratio. | Formula, benchmark revenue, measurement period, exclusions such as policy change or shared-facility fault. |

Operator capability five dimensions:

| Dimension | Evidence to collect |
| :--- | :--- |
| Trading strength | Historical trading performance, project-by-project revenue records, market rankings. |
| Software capability | EMS/AI forecasting/trading system, AGC control, data platform. |
| Forecast accuracy | Price forecast, load forecast, renewable output forecast, strategy backtest. |
| Capital strength | Floor obligation coverage, parent support, cash balance, guarantee line. |
| Brand value | Industry reputation, installed/operated scale, project owners, disputes. |

Portfolio floor exposure check:

```text
Single-project floor promise
  *floor amount and exclusions*
-> Operator portfolio promises
  *number of projects with similar undertakings*
-> Stress event
  *low spread, policy change, shared facility fault, AGC penalty*
-> Payment capacity
  *cash, parent support, guarantee instruments*
```

## 8. Financing Lease Review Lens

Training deck references: SRC-PDF-TRAINING pages 88 and 92.

Due diligence core points:

| Area | What to verify |
| :--- | :--- |
| Subject admission and credit | Legal status, governance documents, shareholder resolution, industry qualification, audit report, credit report. |
| Project compliance and asset title | Feasibility report, filing, plan inclusion, land, planning, construction, asset list, equipment ownership. |
| Transaction structure and legal documents | Lease contract, sale-purchase contract, guarantee, pledge, asset valuation, payment path. |
| Risk mitigation and operation support | Environmental/safety/fire approvals, insurance, O&M plan, grid connection agreement, operation floor. |

Approval four-dimensional model from training deck:

| Dimension | Reference weight | Key fields |
| :--- | :--- | :--- |
| Subject evaluation | `40%` | Credit, track record, funding ability, sponsor strength. |
| Project evaluation | `30%` | Plan inclusion, access condition, revenue model, IRR, payback. |
| External enhancement | `20%` | Operator floor, guarantee, equity pledge, fee-collection pledge, insurance. |
| Professional capability | `10%` | Technical design, equipment selection, trading strategy, market participation, team. |

## 9. Common Feasibility Report Staleness Patterns

| Stale pattern | Why it matters | Handling |
| :--- | :--- | :--- |
| Peak-shaving listed as main revenue in mature spot provinces | Some provinces have folded peak-shaving into spot or changed auxiliary-service products. | Run current official policy scan and classify as `retain`, `remove`, `haircut`, or `needs_backtest`. |
| Province-average spread used as node spread | Node/zone spread may differ materially due to congestion, curtailment, and local load. | Require one-year 15min node/zone price and strategy backtest. |
| Capacity leasing used at pre-136 pricing | Forced storage demand weakened after 136 document. | Ask for signed capacity lease or current local capacity policy. |
| Capacity price assumed from national logic without local implementation | Local rules decide eligibility, coefficient, duration, and settlement. | Require provincial official rule or mark as weak support. |
| Auxiliary-service revenue based on ideal K value or high call frequency | Real revenue depends on AGC, qualification, competition, call probability, and performance penalties. | Request operator history, access test, AGC availability, and settlement samples. |
| Shared substation or outgoing line ignored | Shared facility can limit deliverable discharge, metering independence, AGC independence, and floor liability. | Trigger shared-facility analysis and ask project-specific questions. |

## 10. Report Writing Rules For This Reference

1. Use this file to expand questions and identify blind spots.
2. Use `grid-storage-quant-evidence.csv` for numbers and evidence anchors.
3. Label every number from this pack as `弱证据` or `参考资料提示`.
4. Raise a number to project conclusion only after official policy, project document, or contract evidence supports it.
5. When this pack conflicts with feasibility reports, describe the conflict as a核验方向 and bind it to a requested material or official rule.
6. Keep source hierarchy:

```text
Official policy and exchange rules
  *current binding rules*
-> Project contracts, access approvals, feasibility reports, and operator agreements
  *project-specific binding or expert materials*
-> This reference pack and benchmark workbook
  *weak-evidence practice signals*
-> General industry experience
  *explanation layer*
```
