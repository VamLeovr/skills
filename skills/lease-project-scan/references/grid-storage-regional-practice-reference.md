# Grid Storage Regional Practice Reference

Purpose: province-level weak-evidence practice library for grid-side independent storage project scans. Use it to quickly understand how a province may make money, which revenue assumptions deserve stress testing, and what official policies or project materials to request.

Evidence status: `reference_only` unless an item explicitly says `official_confirmed_by_project_scan`. Current default is `needs_policy_scan_confirmation`.

Primary sources:

- SRC-PDF-TRAINING: `/Users/Shared/share/大储参考资料/0529-独立储能电站系统性培训-电子课件.pdf`
- SRC-XLS-BENCHMARK: `/Users/Shared/share/大储参考资料/各省独立储能收益汇总表2026.5.17.xls`

Use together with:

- `grid-storage-domain-reference.md`
- `grid-storage-quant-evidence.csv`
- `grid-storage-reference-data.json`

## 1. National Benchmarks From Workbook

Source: SRC-XLS-BENCHMARK Sheet1 rows 3-18. Scale: `100MW/200MWh`, EPC price assumption noted as `0.9元/Wh`, system efficiency row uses `0.88`.

| Province | Annual revenue estimate, 万元/年 | IRR | Static payback, years | Main revenue model from workbook | Evidence status |
| :--- | ---: | ---: | ---: | :--- | :--- |
| 江西 | 3559 | 11.48% | 6.71 | 辅助服务市场+现货套利 | needs_policy_scan_confirmation |
| 蒙东 | 3531 | 11.59% | 6.70 | 现货套利+辅助服务市场+容量补偿费用 | needs_policy_scan_confirmation |
| 蒙西 | 3874 | 14.30% | 5.80 | 现货套利+辅助服务市场+容量补偿费用 | needs_policy_scan_confirmation |
| 辽宁 | 3300 | 10.13% | 7.10 | 现货套利+辅助服务市场+容量补偿费用 | needs_policy_scan_confirmation |
| 黑龙江 | 3106 | 9.53% | 7.50 | 现货套利+辅助服务市场+容量补偿费用 | needs_policy_scan_confirmation |
| 吉林 | 2800 | 8.10% | 8.50 | 现货套利+辅助服务市场+容量补偿费用 | needs_policy_scan_confirmation |
| 河北 | 2910 | 8.22% | 8.15 | 现货套利+辅助服务市场+容量补偿费用 | needs_policy_scan_confirmation |
| 甘肃 | 2959 | 8.55% | 8.00 | 现货套利+辅助服务市场+容量补偿费用 | needs_policy_scan_confirmation |
| 宁夏 | 2301 | 6.51% | 9.81 | 现货套利+辅助服务市场+容量补偿费用 | needs_policy_scan_confirmation |
| 山西 | 4284 | 16.69% | 5.20 | 现货套利+辅助服务市场 | needs_policy_scan_confirmation |
| 河南 | 2671 | 8.05% | 8.65 | 现货套利+辅助服务市场+容量补偿费用 | needs_policy_scan_confirmation |
| 广东 | 4700 | 18.45% | 4.80 | 现货套利+辅助服务市场+容量补偿 | needs_policy_scan_confirmation |
| 山东 | 2929 | 8.35% | 8.09 | 现货套利+辅助服务市场+容量补偿 | needs_policy_scan_confirmation |
| 浙江 | 3639 | 12.26% | 6.40 | 现货套利+辅助服务市场+容量补偿 | needs_policy_scan_confirmation |
| 四川 | 3340 | 10.38% | 7.20 | 调峰补偿+电价差套利+辅助服务市场 | needs_policy_scan_confirmation |
| 陕西 | 2665 | 7.98% | 8.78 | 调峰补偿+电价差套利+辅助服务市场+容量租赁 | needs_policy_scan_confirmation |
| 安徽 | 2768 | 7.90% | 8.65 | 现货电价差套利+辅助服务市场+容量电价 | needs_policy_scan_confirmation |
| 福建 | 2500 | 6.80% | 8.91 | 现货电价差套利+辅助服务市场 | needs_policy_scan_confirmation |
| 广西 | 2611 | 7.58% | 8.98 | 现货套利+辅助服务市场 | needs_policy_scan_confirmation |

Interpretation:

1. Workbook ranks Guangdong, Shanxi, Mengxi, Zhejiang, and Mengdong/Jiangxi as attractive on IRR, subject to official policy confirmation.
2. Workbook uses a broad `100MW/200MWh` assumption, so it is a screening benchmark. For 4h or 6h projects, project scan should adjust duration, capacity coefficient, and arbitrage limits.
3. The high Guangdong and Shanxi IRR estimates are driven by auxiliary-service assumptions. Treat operator capability and official market rules as mandatory checks.

## 2. Cross-Province Price And Frequency Signals

Source: SRC-PDF-TRAINING page 35 and SRC-XLS-BENCHMARK Sheet1 rows 6-12.

Training deck 2024 spot spread TOP signals:

| Region | Weak-evidence signal | Source |
| :--- | :--- | :--- |
| 蒙西 | 充放电价差 `465元/MWh` leading in deck's 2024 view. | SRC-PDF-TRAINING p35 |
| 山东 | 充放电价差 `351元/MWh`. | SRC-PDF-TRAINING p35 |
| 甘肃 | 充放电价差 `265元/MWh`. | SRC-PDF-TRAINING p35 |
| 山西 | 充放电价差 `263元/MWh`. | SRC-PDF-TRAINING p35 |
| 甘肃 | 日均充放电频次 `1.71次/日`. | SRC-PDF-TRAINING p35 |
| 广东 | 日均充放电频次 `1.69次/日`. | SRC-PDF-TRAINING p35 |
| 山东 | 日均充放电频次 `1.50次/日`. | SRC-PDF-TRAINING p35 |
| 蒙西 | 日均充放电频次 `1.48次/日`. | SRC-PDF-TRAINING p35 |

Training deck 2025 Q3 2h storage average spread table:

| Region | 2025 Q3 average spread, 元/MWh | Source |
| :--- | ---: | :--- |
| 山西 | 401.32 | SRC-PDF-TRAINING p35 |
| 辽宁 | 379.35 | SRC-PDF-TRAINING p35 |
| 蒙西 | 333.09 | SRC-PDF-TRAINING p35 |
| 湖北 | 266.17 | SRC-PDF-TRAINING p35 |
| 山东 | 253.06 | SRC-PDF-TRAINING p35 |
| 甘肃 | 219.93 | SRC-PDF-TRAINING p35 |
| 安徽 | 214.75 | SRC-PDF-TRAINING p35 |
| 海南 | 204.38 | SRC-PDF-TRAINING p35 |
| 广东 | 104.28 | SRC-PDF-TRAINING p35 |
| 云南 | 54.78 | SRC-PDF-TRAINING p35 |

Workbook spot spread assumptions:

| Province | Spot spread, 元/MWh | Spot revenue, 万元/年 | Evidence |
| :--- | ---: | ---: | :--- |
| 江西 | 260 | 1359 | XLS rows 8-9 |
| 蒙东 | 300 | 1568 | XLS rows 8-9 |
| 蒙西 | 270 | 1411 | XLS rows 8-9 |
| 辽宁 | 270 | 1500 | XLS rows 8-9 |
| 黑龙江 | 250 | 1306 | XLS rows 8-9 |
| 吉林 | 250 | 500 | XLS rows 8-9 |
| 河北 | 300 | 1568 | XLS rows 8-9 |
| 甘肃 | 270 | 1411 | XLS rows 8-9 |
| 宁夏 | 260 | 1359 | XLS rows 8-9 |
| 山西 | 300 | 784 | XLS rows 8-9 |
| 河南 | 350 | 1829 | XLS rows 8-9 |
| 广东 | 200 | 0 | XLS rows 8-9 |
| 山东 | 350 | 1829 | XLS rows 8-9 |
| 浙江 | 350 | 1829 | XLS rows 8-9 |
| 四川 | 220 | 1150 | XLS rows 8-9 |
| 陕西 | 250 | 585 | XLS rows 8-9 |
| 安徽 | 300 | 1568 | XLS rows 8-9 |
| 福建 | 250 | 1200 | XLS rows 8-9 |
| 广西 | 270 | 1411 | XLS rows 8-9 |

## 3. Negative Price And Curtailment Signals

Source: SRC-PDF-TRAINING pages 36-40.

The deck lists 2026 markets with negative-price allowance: Guangdong, Shandong, Jiangxi, Mengdong, Liaoning, Guizhou, Hainan. Report scans should use this as a pointer to inspect current spot-market price caps and floors.

| Region | Deck negative-price evidence | Project-scan meaning |
| :--- | :--- | :--- |
| 山东 | 2025 negative price: day-ahead `5651` times, real-time `5926` times; frequency around `17-18%`; lowest `-100元/MWh`. | Storage value likely tied to midday photovoltaic oversupply and spot-market volatility. Need node/zone 15min data. |
| 蒙东 | 2025 day-ahead negative price `6340` times, frequency `22.14%`, lowest around `-50.05元/MWh`. | Wind-driven randomness matters; strategy should be less simple time-of-use and more forecast-based. |
| 广东 | 2025 day-ahead negative price `69` times, real-time `256` times; real-time frequency much higher than day-ahead. | Real-time volatility and intraday strategy matter. |
| 山东 time distribution | Negative prices concentrated around `11:00-14:00`, with `11:00-14:00` accounting for `51.50%`. | Midday charging opportunity may be strong, but project returns depend on charge/discharge window and local node. |
| 广东 time distribution | Negative prices concentrated around `11:00-14:00`, with noon/13:00/14:00/11:00 share over `76%` in deck. | Photovoltaic midday signal needs current price data. |

## 4. Ningxia Card

Sources: SRC-PDF-TRAINING pages 41-50; SRC-XLS-BENCHMARK Sheet1.

Weak-evidence label: `capacity_spot_auxiliary_three_layer`.

### Key practice signals

| Topic | Weak-evidence content |
| :--- | :--- |
| Dispatch | Deck says 2023 storage dispatch exceeded `300` calls, with equivalent utilization `1006h`. |
| Capacity leasing | Deck states overall capacity lease rate above `83.8%`, 2023 average leasing price `220元/kW`. |
| Resource structure | Deck says new-energy installed share above `50%`, with 2025 detail card showing new-energy installed capacity `5732万kW`, storage `763万kW`, storage/new-energy ratio `13.3%`. |
| Operating metrics | Deck shows utilization `1134h`, conversion efficiency `87.9%`, average annual cycles `284`, new-energy utilization `94.55%`. |
| Policy path | Deck frames 2021 forced storage, 2024 compensation retreat, 2025 capacity price, 2026 spot operation. |
| Revenue structure | Deck page 44: capacity compensation `10-20%`, energy market `50-60%`, auxiliary `30-40%`. |
| Spot price logic | Deck page 45: low `0.04元/kWh`, high `0.80元/kWh`, spread `0.28元/kWh`. |
| Auxiliary | Deck page 45: peak-shaving compensation fell from `0.60元/kWh` to `0.2595元/kWh`; frequency regulation quotation range `5-15元/MW`, K upper limit `2.0`; peak service upper limits `1.2元/kWh` or `1.0元/kWh` based on grid-connection timing. |
| Capacity price | Deck page 46: capacity price `165元/kW·年`, 6h discharge requirement, example `100MW×6h = 1650万元/年`. |
| Local node hints | Deck page 47: Ningdong spot spread +`10%`; Wuzhong frequency calls +`16%`. |
| Technology hint | Deck page 47: supercapacitor configuration can improve frequency-regulation revenue by `30-50%` under the deck's assumptions. |

### Workbook benchmark

| Metric | Value |
| :--- | :--- |
| Annual revenue estimate | `2301万元/年` |
| IRR | `6.51%` |
| Static payback | `9.81年` |
| Capacity fee | `742万元/年` |
| Spot spread | `260元/MWh` |
| Spot revenue | `1359万元/年` |
| Secondary frequency regulation | `200万元/年` |

### Project scan actions

1. Verify current Ningxia capacity-price implementation, duration requirement, and settlement body.
2. Ask for node/zone 15min price data and operating strategy. Deck-level spread should guide the backtest design.
3. Treat legacy peak-shaving revenue as stale if spot-market integration has changed settlement.
4. For projects in Ningdong or Wuzhong, ask whether the project's access node actually benefits from the deck's regional advantage.

## 5. Gansu Card

Sources: SRC-PDF-TRAINING pages 57-64; SRC-XLS-BENCHMARK Sheet1.

Weak-evidence label: `spot_frequency_capacity_duration_sensitive`.

### Key practice signals

| Topic | Weak-evidence content |
| :--- | :--- |
| Market status | Deck says Gansu became the fourth provincial spot market to officially operate, formally operating on `2024-09-05` after long continuous settlement trial. |
| Installed structure | Deck page 57 says total installed capacity `1.24亿kW`, new-energy capacity `8042万kW`, new-energy share `64%`, storage IRR `9.9%+`. |
| Curtailment | Deck page 58 says Hexi wind curtailment `20%+`, Hexi PV curtailment `40%+`. |
| Utilization | Deck page 58 says Hexi grid-side storage daily cycles `1.4次/天`, utilization `2051h`; Hedong grid-side storage `1.0次/天`, utilization `1460h`. |
| Market participation | Deck page 59 says frequency market uses marginal clearing, current price upper limit `12元/MW`, new-rule upper limit `15元/MW`; AGC K current upper limit `1.5`, new-rule upper limit `2.0`. |
| Spot settlement | Deck page 59 says storage can settle discharge as generator and charge as user under real-time spot market. |
| Capacity-price case | Deck page 22 gives a 100MW/400MWh capacity-price example at `1935万元/年`. |
| Duration strategy | Deck page 63 says 6h projects may receive full effective-capacity recognition under the deck's policy assumption. |
| Operational standards | Deck page 63 lists monthly non-planned outage `≤2次`, SOC control `±1%`, AGC availability `≥96%`, regulation accuracy `≥95%`. |

### Workbook benchmark

| Metric | Value |
| :--- | :--- |
| Annual revenue estimate | `2959万元/年` |
| IRR | `8.55%` |
| Static payback | `8.00年` |
| Capacity fee | `748万元/年` |
| Spot spread | `270元/MWh` |
| Spot revenue | `1411万元/年` |
| Secondary frequency regulation | `800万元/年` |

### Project scan actions

1. Verify current Gansu capacity-price rule, capacity supply-demand coefficient, duration denominator, and settlement period.
2. Ask for access node in Hexi or Hedong and price/cycle backtest. The deck's regional difference is material.
3. Check whether the project can satisfy AGC availability and K-value requirements.
4. For feasibility reports, separate capacity-price revenue, real-time spot revenue, and frequency regulation revenue. Use actual duration and efficiency.

## 6. Shandong Card

Sources: SRC-PDF-TRAINING pages 65-66 and 36-40; SRC-XLS-BENCHMARK Sheet1.

Weak-evidence label: `spot_arbitrage_core_capacity_base_auxiliary_increment`.

### Key practice signals

| Topic | Weak-evidence content |
| :--- | :--- |
| System need | Deck page 65 says as of 2025.5 new-energy capacity `1.35亿kW`, share `51%`, PV `5145万kW` and national first in deck's statement. |
| Peak challenge | Deck page 65 says midday generation around `4000万` versus gap `4000万`; evening peak-valley difference `1200万kWh`. |
| Price support | Deck page 65 says five-period tariff and maximum peak-valley spread `0.97元/kWh`; spot average spread `0.45-0.55元/kWh`. |
| Revenue mix | Deck page 66 models `100MW/400MWh` with energy trading as core, capacity compensation as base, auxiliary peak-shaving as increment. |
| Model values | Deck page 66: energy trading revenue `4964.66万元/年` tax after, capacity compensation `424.78万元/年`, auxiliary `233.63万元/年`, efficiency `85%`, daily charge/discharge `2次`, degree cost `0.5元`, tax `420万元`, capacity lease reference `40万元/MW/年`. |
| Negative price | Deck pages 37-38: Shandong 2025 day-ahead negative prices `5651` times and real-time `5926` times; negative prices concentrated around `11:00-14:00`. |

### Workbook benchmark

| Metric | Value |
| :--- | :--- |
| Annual revenue estimate | `2929万元/年` |
| IRR | `8.35%` |
| Static payback | `8.09年` |
| Capacity fee | `500万元/年` |
| Spot spread | `350元/MWh` |
| Spot revenue | `1829万元/年` |
| Secondary frequency regulation | `600万元/年` |

### Project scan actions

1. Require one-year 15min node/zone price data because Shandong negative-price frequency and midday concentration can materially change charge strategy.
2. Split value sources into spot arbitrage, capacity compensation, and auxiliary services. Deck-level capacity compensation is a weak pointer.
3. If feasibility report uses fixed annual cycles or province-average spreads, mark it as needing backtest.
4. Check whether the project is near PV-heavy nodes, load centers, or congestion sections.

## 7. Shanxi Card

Sources: SRC-PDF-TRAINING pages 66-71; SRC-XLS-BENCHMARK Sheet1.

Weak-evidence label: `frequency_plus_spot_high_return_policy_sensitive`.

### Key practice signals

| Topic | Weak-evidence content |
| :--- | :--- |
| Revenue pattern | Deck page 66 states Shanxi core revenue is `spot spread + secondary/primary frequency regulation`. |
| Primary frequency | Deck page 66 says quotation range `5-10元/MW`. |
| Secondary frequency | Deck page 66 says time-block quotation with high-period price `10-15元/MW`. |
| Spot | Deck page 66 cites `山西省电力现货市场交易实施细则V13` as a reference point in the training material. |
| Peak shaving | Deck page 66 says original peak-shaving auxiliary-service market has closed and function has merged into spot market. This is a critical staleness check. |
| Capacity compensation | Deck pages 67-70 repeatedly cite potential `600万元/年` for `100MW/200MWh`, and `600-800万元/年` in one 2026 trend scenario. |
| Spot spread | Deck page 67 says 2025 Shanxi spot spread stable at `0.4-0.5元/kWh`, with some high periods above `0.6元/kWh`; page 35 Q3 average shows `401.32元/MWh`. |
| Project example | Deck page 68: Changzhi Huguan `200MW/400MWh`, access to `国网西庄220kV变电站`, outgoing distance `400m`, land `56亩`, expected IRR `19.3%`. |
| Sample model | Deck page 70 `100MW/200MWh`: spot arbitrage `1788万元`, primary frequency `367万元`, secondary frequency `2194万元`, other auxiliary `128万元`, potential capacity `600万元`, total `4978万元`, net profit `4798万元`, static payback `5年`, IRR `19.3%`, O&M `180万元`. |
| 2026 trend | Deck page 70 expects capacity detail, 2h coefficient `0.5`, 4h `0.8`, 6h `1.0`; response `≤300ms` improves K value; K may reach `2.0` with flywheel hybrid. |
| Market warning | Deck page 71 says frequency regulation share `51%`, while competition and price volatility increase. |

### Workbook benchmark

| Metric | Value |
| :--- | :--- |
| Annual revenue estimate | `4284万元/年` |
| IRR | `16.69%` |
| Static payback | `5.20年` |
| Capacity fee | `0万元/年` in workbook model |
| Spot spread | `300元/MWh` |
| Spot revenue | `784万元/年` |
| Primary frequency regulation | `1500万元/年` |
| Secondary frequency regulation | `2000万元/年` |

### Project scan actions

1. Treat peak-shaving income in Shanxi feasibility reports as a high-priority stale-assumption check.
2. Verify current primary and secondary frequency rules, K coefficient, quotation caps, clearing method, and call saturation.
3. Ask for operator historical settlement samples in Shanxi. Revenue is heavily strategy- and performance-driven.
4. If shared substation or shared outgoing line exists, analyze whether deliverability affects spot discharge, AGC response, and operator floor deductions.
5. Ask for node or zone 15min price and AGC/frequency regulation qualification data.

## 8. Mengxi Card

Sources: SRC-PDF-TRAINING pages 72-75; SRC-XLS-BENCHMARK Sheet1.

Weak-evidence label: `discharge_compensation_plus_spot`.

### Key practice signals

| Topic | Weak-evidence content |
| :--- | :--- |
| Resource base | Deck page 73 says wind resource around `85%` of national share and solar resource around `90%`, with new-energy target `1.5亿kW`. |
| Compensation | Deck page 73 states 2025 standard `0.35元/kWh`, 2026 standard `0.28元/kWh`, compensation period `10年`. |
| Spot market | Deck pages 73-74 say Mengxi spot market formally ran from `2025-02-24`, price adjusts every `15分钟`, average peak-valley spread `0.5279元/kWh`, peak `0.65元/kWh`, low valley can be negative. |
| Policy documents cited by deck | Page 74 cites `内能源字〔2025〕120号` and `内能源字〔2025〕656号`. |
| Typical project model | Deck page 75 `100MW/400MWh`: national capacity price `1650万元`, local discharge compensation `7920万元`, spot arbitrage `9293万元`, auxiliary `2500万元`, total `21363万元`, operating cost `-3500万元`, net `17863万元`, IRR `8-12%`, payback `5-6年`, average net income `6000-8000万元`. |
| Sensitivity | Deck page 75 says when peak-valley spread falls by `20%`, IRR can still reach above `7%` under the deck assumption. |

### Workbook benchmark

| Metric | Value |
| :--- | :--- |
| Annual revenue estimate | `3874万元/年` |
| IRR | `14.30%` |
| Static payback | `5.80年` |
| Capacity fee | `1463万元/年` |
| Spot spread | `270元/MWh` |
| Spot revenue | `1411万元/年` |
| Secondary frequency regulation | `1000万元/年` |

### Project scan actions

1. Separate Mengxi and Mengdong. Workbook and policy notes differ by market and rule.
2. Verify current `0.28元/kWh` compensation, eligible projects, discharge cap, compensation duration, and settlement conditions.
3. Check whether actual project can cycle twice daily and whether node price supports the deck's spread assumption.
4. Because deck and workbook use very different revenue scales for 100MW/400MWh vs 100MW/200MWh, match project duration before comparison.

## 9. Guangdong Card

Source: SRC-XLS-BENCHMARK Sheet1; PDF page 35 and pages 37-39 give price/frequency and negative-price context.

Weak-evidence label: `auxiliary_heavy_high_irr_needs_official_capacity_check`.

Workbook benchmark:

| Metric | Value |
| :--- | :--- |
| Annual revenue estimate | `4700万元/年` |
| IRR | `18.45%` |
| Static payback | `4.80年` |
| Capacity fee | `900万元/年` |
| Spot spread | `200元/MWh` |
| Spot revenue | `0万元/年` in workbook model |
| Secondary frequency regulation | `3800万元/年` |
| Revenue mode | 现货套利+辅助服务市场+容量补偿 |

PDF signals:

| Topic | Weak-evidence content |
| :--- | :--- |
| Frequency | Deck page 35 lists Guangdong among top daily charge/discharge frequency signals with `1.69次/日` in 2024 context. |
| Negative price | Deck page 39 says Guangdong negative prices emerged after price floor opened in November; real-time negative price frequency is `3.6x` day-ahead; noon concentration is high. |

Project scan actions:

1. Verify Guangdong capacity compensation or capacity-price rule from official sources. Workbook explicitly notes rumors or uncertain policy language in policy row.
2. Treat secondary frequency regulation assumption as the dominant benchmark driver and require operator history.
3. Check whether the project qualifies as independent market subject and whether AGC/AVC control is independent.
4. Ask for settlement samples or strategy backtests if feasibility report uses high auxiliary revenue.

## 10. Zhejiang Card

Source: SRC-XLS-BENCHMARK Sheet1.

Weak-evidence label: `spot_plus_capacity_high_spread`.

Workbook benchmark:

| Metric | Value |
| :--- | :--- |
| Annual revenue estimate | `3639万元/年` |
| IRR | `12.26%` |
| Static payback | `6.40年` |
| Capacity fee | `810万元/年` |
| Spot spread | `350元/MWh` |
| Spot revenue | `1829万元/年` |
| Secondary frequency regulation | `1000万元/年` |

Project scan actions:

1. Verify whether storage is inside current capacity-cost allocation or compensation scope.
2. Use local price and settlement rules rather than workbook spread.
3. Check whether the project relies on spot, demand-side, or ancillary products.

## 11. Sichuan And Shaanxi Cards

Source: SRC-XLS-BENCHMARK Sheet1.

Weak-evidence label: `peak_shaving_or_auxiliary_sensitive`.

| Province | Annual revenue | IRR | Payback | Notable workbook assumptions |
| :--- | ---: | ---: | ---: | :--- |
| 四川 | `3340万元/年` | `10.38%` | `7.20年` | 调峰补偿 `2090万元/年`, spot spread `220元/MWh`, spot revenue `1150万元/年`. |
| 陕西 | `2665万元/年` | `7.98%` | `8.78年` | 调峰调用 `1980万元/年`, spot spread `250元/MWh`, spot revenue `585万元/年`, capacity leasing in revenue mode. |

Project scan actions:

1. Verify whether peak-shaving compensation remains available and under which dispatch condition.
2. If feasibility report uses peak-shaving as dominant income, classify as `needs_policy_scan_confirmation`.
3. Check storage qualification in auxiliary service and spot-market rules.

## 12. Anhui, Fujian, Guangxi, Jiangxi, Northeast, Hebei, Henan Cards

Source: SRC-XLS-BENCHMARK Sheet1.

These provinces are lower-confidence entries from the workbook and require official policy scan before report conclusion.

| Province | Weak-evidence revenue profile | Main check |
| :--- | :--- | :--- |
| 安徽 | Annual `2768万元`, IRR `7.90%`, spot `1568万元`, secondary frequency `1200万元`, revenue mode includes capacity price. | Whether storage can choose between spot and frequency markets and how capacity price applies. |
| 福建 | Annual `2500万元`, IRR `6.80%`, spot `1200万元`, primary frequency `200万元`, secondary frequency `500万元`, reserve `100万元`, peak-shaving `500万元`. | Which auxiliary products are active and whether reserve/frequency compensation applies to independent storage. |
| 广西 | Annual `2611万元`, IRR `7.58%`, spot `1411万元`, secondary frequency `1200万元`. | Market participation scope for independent storage and virtual plant aggregation. |
| 江西 | Annual `3559万元`, IRR `11.48%`, spot `1359万元`, secondary frequency `2200万元`. | Official auxiliary-service rules and spot status. |
| 蒙东 | Annual `3531万元`, IRR `11.59%`, capacity `1463万元`, spot `1568万元`, secondary frequency `500万元`. | Separate from Mengxi; verify discharge compensation and market settlement. |
| 辽宁 | Annual `3300万元`, IRR `10.13%`, capacity `800万元`, spot `1500万元`, secondary frequency `1000万元`. | Reliable capacity compensation draft status and spot/frequency interaction. |
| 黑龙江 | Annual `3106万元`, IRR `9.53%`, capacity `800万元`, spot `1306万元`, secondary frequency `1000万元`. | Capacity compensation and frequency/spot mutual exclusion. |
| 吉林 | Annual `2800万元`, IRR `8.10%`, capacity `800万元`, spot `500万元`, secondary frequency `1500万元`. | Spot participation and frequency-market eligibility. |
| 河北 | Annual `2910万元`, IRR `8.22%`, capacity `742万元`, spot `1568万元`, secondary frequency `600万元`. | Capacity-price standard and charging-cost exemptions. |
| 河南 | Annual `2671万元`, IRR `8.05%`, capacity `742万元`, spot `1829万元`, secondary frequency `100万元`. | Capacity compensation and spot-market spread. |

## 13. Provinces With No Reusable Benchmark Card

Some project provinces may have strong project-level policy materials but weak coverage in the current reference pack. Shanghai is the current important example.

### Shanghai

Coverage status: the current PDF/XLS source pack does not provide a reusable Shanghai benchmark card. Use the general framework from `grid-storage-domain-reference.md`, then rely on Shanghai official policy, project feasibility report, operating agreement, and exchange/grid rules.

For Shanghai grid-storage project scans, focus the policy module on:

| Topic | What to locate |
| :--- | :--- |
| Capacity payment | Standard, eligible storage type, duration requirement, payment subject, execution period. |
| Charge/discharge settlement | Coal benchmark linkage, uplift/downward ratio, seasonal peak-supply period treatment, settlement period. |
| Per-kWh reward or subsidy | Standard,退坡比例, eligible discharge quantity, payment budget/source, duration. |
| Guaranteed dispatch or calls | Minimum call count, dispatch period, settlement confirmation, shortfall treatment. |
| Operator floor interaction | Whether policy revenue, dispatch calls, shared-facility limits, or equipment outage can be deducted from floor obligations. |

Report wording:

```text
当前大储参考资料未形成上海定量 benchmark 卡。本项目上海收益测算以官方政策、项目可研、运营合同和结算规则为主，参考包仅用于提示容量电费、充放电结算、度电补贴、保底调用和运营兜底之间的核验关系。
```

## 14. How To Use Province Cards In Reports

When composing the report, write this kind of sentence:

```text
参考资料提示，{省份}独储收益通常需要重点核验{收益项A}/{收益项B}/{收益项C}，其中 benchmark workbook 对100MW/200MWh项目给出年收益{X}万元、IRR {Y}%的弱证据估算。该估算已作为核验方向，最终收益以官方政策、项目可研、运营合同和节点电价回测为准。
```

For a province with conflict:

```text
可研将{收益项}作为主收益，但参考资料和当前政策扫描均提示该项存在时效风险。报告处理为 `{model_treatment}`，下一步需取得{材料/规则/回测数据}。
```
