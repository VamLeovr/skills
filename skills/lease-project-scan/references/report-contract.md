# PV Report Contract

Use this contract when `project_type=commercial_pv`. Use one main report: `重点核验报告.md`.

For grid-side independent storage, use [grid-storage-contract.md](grid-storage-contract.md).

## PV Required Sections

```text
0. 十分钟 Takeaway
1. 文件读取情况
2. 交易主体与关系
3. 项目资产与建设条件
4. 现金流来源与合同约束
5. 专业模块结果
6. 风险提示与待核验项
7. 补材料清单
```

## Shared Report Rules

- Use Chinese and write for a 中国大陆金融租赁公司客户经理.
- Put `[F-001]` or `[E-001]` near material claims.
- Section 1 only shows files still unreadable after text extraction plus OCR/vision/page-image attempts, suspected duplicates, and suspected mixed-project files.
- Give full file names for every exception in Section 1.
- Transaction parties use `角色 | 法人或自然人全称 | 备注`.
- Omit the lessor from the party table when source files only imply the user's company context.
- Split multiple guarantors into separate rows.
- Infer guarantors from folder names, credit reports, shareholder/asset folders, and guarantee-material folders.
- PV lessee normally matches the filing subject; surface conflicts.
- Project assets use `类别 | 详细介绍 | 备注`.
- Split multiple 四证、不动产权证、土地证、租赁协议, or 场地权属文件 into separate rows.
- Risk prompts should name exact files, clauses, subjects, amounts, periods, or missing sources.
- Supplement list includes gaps that affect current judgment.
- Final guarantee contracts and financial lease contracts are usually closing documents in early-stage scans.

## 0. 十分钟 Takeaway

Use three short lines:

```text
项目画像：project name, location, capacity, filing subject, and unusual operating model when relevant.
交易结构：lessee, guarantors, EPC/operation parties, user/roof/land parties.
现金流：settlement price/mechanism, cost items, rent terms, main verification point.
```

For annual electricity, annual bill amount, and weighted average price, quote them only from a ready 外部电费结果导入.

## 1. 文件读取情况

Only show:

- files that remain unreadable after text extraction plus OCR/vision/page-image attempts
- suspected duplicates or suspected mixed-project files
- same-calendar-month bill groups only when imported bill results flag aggregation or inclusion issues

If same-calendar-month bill groups are reported from imported results, add:

```text
自然月 | 账单周期 | 用电主体 | 文件全名 | 纳入口径 | 备注
```

Use the bill period shown on the first page/image as the primary period. Same calendar month with different bill periods is a grouping item before it is a duplicate warning.

## 2. 交易主体与关系

Table columns:

```text
角色 | 法人或自然人全称 | 备注
```

Common roles: 承租人、担保人、EPC、运维方、运营方、用电方、屋顶方、土地方、业主方、售电/购电合同相对方.

## 3. 项目资产与建设条件

Table columns:

```text
类别 | 详细介绍 | 备注
```

Required rows:

```text
备案证 | 项目名称、备案主体、备案编号、备案时间、建设地点、装机容量、总投资 | [F/E索引]
接入批复 | 批复主体、接入容量、电压等级、接入点、批复时间、有效期 | [F/E索引]
EPC/建设文件 | EPC 方、合同金额、单瓦造价、建设范围、工期 | [F/E索引]
屋顶/土地/场地 | 逐项列示每份四证、不动产权证、土地证、租赁协议或场地权属文件：证号/坐落/权利人/用途/面积/期限/抵押或限制 | [F/E索引]
可研/设计文件 | 出具机构、出具时间、关键技术结论 | [F/E索引]
```

If a required row has no source, mark it as `未在已读文件中定位` and decide whether it belongs in Section 7.

## 4. 现金流来源与合同约束

For PV, focus on:

- pricing mechanism: fixed electricity price, market average discount, time-of-use link, export tariff
- settlement parties and billing path
- cost items: roof/land/site rent, O&M cost, taxes/fees, insurance if present
- cashflow floor or adjustment triggers

For ordinary EMC-backed C&I PV, report space belongs to pricing mechanism and cost items. Mention operating model when it is all-export, materially unusual, or directly changes cashflow risk. Always check whether the EMC contract or a separate rooftop/site lease agreement sets rent, free-use terms, rent escalation, or other cost sharing.

## 5. 专业模块结果

Include subsections:

- 外部电费结果导入
- 征信债务模块
- 省级政策模块

Each subsection starts with dispatch state, result status, and coverage. If result status is not `ready`, report the limitation before any data.

### 外部电费结果导入

Use only when the project folder or user-provided path contains external bill outputs. Follow [external-power-bill-results.md](external-power-bill-results.md). Annual electricity, annual bill amount, and weighted average price require import status `ready`.

### 征信债务模块

Write a short conclusion paragraph before tables. The conclusion states report subject, report date, overdue/default status, direct debt balance, debt type split, credit-card balance and limit, contingent liability balance, guaranteed party, lender, count, and business type where available. Use 万元 and keep direct debt separate from contingent liabilities.

### 省级政策模块

Use this structure inside the subsection:

```text
第一部分：{省份} 工商业分时电价梳理（已合并尖峰规则）
第二部分：光伏出力时段（08:00-18:00）消纳折扣系数表
第三部分：{省份} 光伏 区域政策分析（基于136号文）
```

The first part must list policy full name, document number, publish date, and official URL. The second part must show month groups and coefficients for 尖峰、峰段、平段、谷段、深谷. The third part must list stock/incremental rules, mechanism price, mechanism electricity, duration, bidding floor/ceiling, and latest bidding result from official or exchange-center sources.

## 6. 风险提示与待核验项

List concrete risk prompts and verification points. Keep generic PV observations out of this section. Do not list final guarantee contract, financing lease contract, or ordinary C&I PV operating model as default risk points.

## 7. 补材料清单

Only include materials that affect current judgment. Do not request 12-month power bills when source files or imported results already include them. Do not request readable credit reports when the source folder contains credit reports; when parsing is incomplete, name the missing structured output such as `征信债务余额表`, `或有负债明细`, or `逾期关注明细`.

## PV regression lock

The PV line is stable and should keep these boundaries during future grid-storage work:

- Section 1 only shows files still unreadable after text extraction plus OCR/vision/page-image attempts, suspected duplicates, suspected mixed-project files, and imported bill grouping issues.
- Section 5 keeps `外部电费结果导入`, `征信债务模块`, and `省级政策模块` as separate subsections with dispatch state, result status, and coverage.
- `external_power_bill` imports existing bill-result files only; the project scan boundary is defined in `SKILL.md` and `external-power-bill-results.md`.
- The `power-bill-router` integration remains an external upstream workflow whose outputs may be imported when already available.
