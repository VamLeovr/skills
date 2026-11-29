# Grid Storage Domain Reference

Qualitative industry framework for `grid_storage` due diligence. Every quantitative policy rule, tariff, capacity payment, or revenue figure in a project report MUST come from project files, `spot_price_backtest.py`, or live official policy search ([official-source-seeds.md](official-source-seeds.md)) — never from static industry priors.

## 1. Four-Layer Analysis Chain

```text
System need (renewable penetration, load curve, grid congestion, peak shortage)
-> Physical deliverability (access node, transformer, busbar, line, metering, AGC/AVC, N-1)
-> Market monetization (spot spread, medium/long-term, primary/secondary FR, capacity price)
-> Credit conversion (operator floor, deductions, settlement cycle, guarantors, contingent debt)
```

## 2. Policy Migration Frame

- **Notice 136 (发改价格〔2025〕136号)**: Ended mandatory storage allocation as a grid-connection prerequisite, shifting storage from forced capacity leasing toward marketized dispatch and node-value economics. Verify whether feasibility capacity-leasing assumptions have binding signed contracts.
- **Document 114 (发改价格〔2026〕114号)**: Establishes the national capacity-price framework (`当地煤电容量电价标准 × min(1, 满功率连续放电时长 / 全年最长净负荷高峰持续时长)`). Eligibility, denominator hours, and settlement require live provincial implementation rules.

## 3. Site Selection & Shared-Facility Checklist

- **Topology & Node**: Mesh grid preferred over radial/chain; favor new-energy export bottlenecks or strong load centers; check distance to substation, crossings, and nearby pipeline competition.
- **Shared Booster Station / Outgoing Line (7 Dimensions)**:
  1. **Market-subject boundary**: independent market participant & settlement unit vs bundled station.
  2. **Physical deliverability**: shared transformer/bus/outgoing-line rating under co-located PV/wind peak output and N-1 outage.
  3. **Charging source**: grid charging, renewable surplus charging, or mixed (governs charging cost & green settlement).
  4. **Metering boundary**: gateway meter, storage meter, auxiliary-load meter, and renewable meter separation.
  5. **Dispatch/control path**: independent EMS/AGC/AVC controller vs unified station controller (affects K-value & penalties).
  6. **Constraint history**: historical limit-charge, limit-discharge, section congestion, or AGC restriction hours.
  7. **Floor deduction**: whether shared-facility faults, renewable curtailment, or grid limits are carved out from operator floor protection.

## 4. Technical KPIs & Efficiency Formula

- Track **online rate**, **comprehensive system efficiency** (`放电电量 / (充电容量 + 所有辅助控制电源)` at grid gateway), **DOD**, and **capacity degradation / SOH warranty / augmentation plan**. Confirm measurement point is at the grid connection gateway, not DC cell terminals.

## 5. Revenue Dictionary & Staleness Patterns

| Revenue Channel | Required Verification Evidence | Common Staleness Pattern |
|---|---|---|
| Spot arbitrage | 1-year 15-min node/zone prices + `spot_price_backtest.py` | Province-average spread used instead of node price; missing negative-price/SOC constraints |
| Medium/long-term | Trading rules, allowed periods, deviation settlement | Double-counted with spot arbitrage |
| Primary / Secondary FR | Qualification, AGC access, K-value, call frequency, mileage rules | Ideal K-value or unlimited call frequency assumed |
| Peak shaving / reserve | Current provincial ancillary market rules | Historical peak-shaving treated as main revenue after spot transition |
| Capacity price / leasing | Provincial official implementation rule or signed lease contract | Pre-136 capacity-leasing price used without contract; national formula assumed without local rule |
| Operator floor make-up | Contract formula, privity, deduction clauses, obligor credit & portfolio exposure | Two-party contract without lessor direct-claim path; multi-project floor over-commitment |

## 6. Southern Grid 2026 "FM + Spot" Concurrent Rules & Physical Capacity Split

1. **Market Mechanism Shift**: Southern Grid 2026 rules (`总调市场〔2026〕8号` Articles 43, 53, 55, 63 and `总调水新〔2026〕19号`) lift absolute mutual exclusion between frequency modulation (FM) and energy spot in the same interval, clearing sequentially via **Day-Ahead SCUC -> DA FM Pre-Arrangement -> DA SCED -> Intraday FM Formal Clearing -> Real-Time AGC Control**. When an independent storage station clears FM capacity $C$, its DA spot schedule $P_{\text{spot}}$ serves as the baseline power with $\pm C$ as the bidirectional AGC regulation band ($P_{\text{actual}} = P_{\text{spot}} + \Delta P_{\text{AGC}}$).
2. **Three Physical & Market Hard Constraints**:
   - **Bidirectional Power Deduction & SOC Margin**: To keep AGC within equipment limits, spot baseline power narrows to $-P_{\text{ch,max}} + C \le P_{\text{spot}} \le P_{\text{dis,max}} - C$, and charge/discharge SOC margin must be reserved. When FM response causes inability to execute subsequent spot schedules, deviation assessment liability rests with the storage station.
   - **Award Dispersion & Dynamic Mileage Floor Reduction**: The 2026 rules introduce bid-capacity bonus points that dilute concentrated awards purely driven by high K-values (normalizing single-station FM cleared share down toward bid caps or roughly 20%), alongside a dynamic downward adjustment mechanism for FM mileage price floors, creating medium-to-long-term downward pressure on FM clearing prices.
3. **Physical Capacity Split Evaluation Method**:
   - When a feasibility model books both "FM revenue + Spot energy arbitrage revenue", split total power and energy proportionally to verify each ceiling separately:
     - **FM Reserved Unit**: allocate expected FM share (illustrative example: a `100MW / 200MWh` station split at `20%` gives `20MW / 40MWh` reserved for FM), applying current market-trend mileage price discounts and year-by-year price-decline sensitivity.
     - **Spot Arbitrage Unit**: allocate remaining capacity (`80MW / 160MWh`), running `spot_price_backtest.py --fm-reserved-mw 20` (or `--fm-reserved-ratio 0.2`) to derive the post-FM-deduction spot net-revenue ceiling.
   - If a feasibility workbook applies zero capacity/power split deduction while booking 100% full FM mileage and 100% full spot arbitrage simultaneously, diagnose directly as `"物理容量重复计收 + 调频中标率与里程单价双重高估"`.

## 7. Bilateral Four-Item Fee Mapping & Effective Price Formulas

Before running `spot_price_backtest.py`, map retrieved provincial charge/discharge rules across all 4 statutory items into engine parameters:

1. **Transmission & Distribution Tariff (输配电价，含交叉补贴/容需电价)**: Charge-side per-MWh fee maps to `+charge_surcharge`; discharge-side refund maps to `+discharge_adder`, while discharge-side charge maps to `-discharge_adder` (charge-and-refund effectively turns transmission tariff into a grid-loss pass-through cost; also check fixed demand/capacity charges separately).
2. **Grid-Connection Line Loss Fee (上网环节线损费用)**: Charge-side percentage loss rate maps to `--charge-loss-rate` ($\lambda_{\text{chg}}$); discharge-side percentage loss rate maps to `--discharge-loss-rate` ($\lambda_{\text{dis}}$); fixed per-MWh components map to `charge_surcharge` / `discharge_adder`.
3. **System Operation Fee (系统运行费用)**: Charge-side fee maps to `+charge_surcharge`; discharge-side charge maps to `-discharge_adder` and discharge-side refund maps to `+discharge_adder`.
4. **Government Funds & Surcharges (政府性基金及附加)**: Charge-side fee (full or net grid-loss only) maps to `+charge_surcharge`; discharge-side charge maps to `-discharge_adder` and discharge-side refund maps to `+discharge_adder`.

Let $S_{\text{chg}} \ge 0$ (元/MWh) denote total fixed charge surcharge and $A_{\text{dis}} = \text{放电退减合计数} - \text{放电收费合计数}$ (元/MWh, positive for net refund and negative for extra deduction):
- Effective charging price: $p^{\text{eff}}_{\text{chg},t} = p^{\text{raw}}_t \cdot (1 + \lambda_{\text{chg}}) + S_{\text{chg}}$
- Effective discharging price: $p^{\text{eff}}_{\text{dis},t} = p^{\text{raw}}_t \cdot (1 - \lambda_{\text{dis}}) + A_{\text{dis}}$
- Single-cycle gross net profit: $\sum p^{\text{eff}}_{\text{dis},t} p^{\text{dis}}_t \Delta t - \sum p^{\text{eff}}_{\text{chg},t} p^{\text{chg}}_t \Delta t$

Whenever current official provincial rates are verified, retain a bare nodal-spread baseline (all 4 fee parameters at `0`) **and** execute a fee-adjusted executable backtest with retrieved parameters to display net-revenue compression side by side; when latest provincial rates are missing, explicitly disclose bare-nodal-spread upward bias risk.

## 8. Financial Lease Approval Lens

Assess counterparty credit & contingent debt (40%), project compliance & physical/market viability (30%), external credit enhancement & floor enforceability (20%), and operator/technical execution capability (10%), maintaining source hierarchy: **Official current rules > Project contracts & grid replies > Feasibility/models > Weak references**.
