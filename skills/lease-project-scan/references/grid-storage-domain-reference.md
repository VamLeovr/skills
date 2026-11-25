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

## 6. Financial Lease Approval Lens

Assess counterparty credit & contingent debt (40%), project compliance & physical/market viability (30%), external credit enhancement & floor enforceability (20%), and operator/technical execution capability (10%), maintaining source hierarchy: **Official current rules > Project contracts & grid replies > Feasibility/models > Weak references**.
