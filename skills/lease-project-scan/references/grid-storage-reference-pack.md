# 大储参考资料蒸馏稿

用途：作为 `lease-project-scan` 处理电网侧独立储能、共享储能、大储项目时的弱支撑参考包。它帮助 agent 快速建立行业框架、省份收益结构、可研过时点和定量 benchmark，但项目结论仍以官方政策、项目文件、合同、接入批复、运营协议和节点电价回测为准。

证据等级：`reference_only` 或 `needs_policy_scan_confirmation`。报告中引用本参考包的数字时，必须标注为 `参考资料提示`、`弱证据` 或 `benchmark 估算`。

## 1. 源文件与可追溯性

| Source ID | 源文件 | SHA-256 | 锚点规则 | 用途 |
| :--- | :--- | :--- | :--- | :--- |
| SRC-PDF-TRAINING | `/Users/Shared/share/大储参考资料/0529-独立储能电站系统性培训-电子课件.pdf` | `a4e7c2bfa5b7b6b0dadd0a385b72e2c7a18c5ffa40c64513a2bdcb9946796a5a` | PDF 页码 | 行业框架、省份实践、收益结构、设备指标、审批视角 |
| SRC-XLS-BENCHMARK | `/Users/Shared/share/大储参考资料/各省独立储能收益汇总表2026.5.17.xls` | `faa59f4fd2ec515b9db8b9f94f774180296cb977ea8ff665f7033c019bf87734` | Sheet1 行号 | 各省 100MW/200MWh 收益、IRR、回收期、收益项拆分 |

配套文件：

| 文件 | 作用 |
| :--- | :--- |
| `grid-storage-domain-reference.md` | 通用分析框架，覆盖开发要素、节点选择、选址、设备、收益词典、运营方能力、金租审批视角。 |
| `grid-storage-regional-practice-reference.md` | 省份区域实践库，按省份卡呈现收益结构、价差、调用、容量补偿、调频收益和常见可研过时点。 |
| `grid-storage-quant-evidence.csv` | v2 定量证据表，字段固定、可被脚本或 agent 检索，含源文件 hash、页码/行号/列名、模型口径、冲突标记、状态和使用方式。 |
| `grid-storage-reference-data.json` | 机器可读摘要，供运行时快速定位省份 benchmark、高优先级核验项和多来源收益对照。 |
| `grid-storage-province-revenue-structure.md` | 从 v2 证据表派生的省份收益结构审阅视图。 |
| `grid-storage-evidence-audit.md` | 从 v2 证据表派生的覆盖率、字段、source_conflict 审阅视图。 |

## 2. 四层框架

### 2.1 第一层：通用分析框架

这层解决“独储项目该从哪里看”的问题。运行时优先读取 `grid-storage-domain-reference.md`。

| 模块 | 核心问题 | 报告里的落点 |
| :--- | :--- | :--- |
| 开发三要素 | 接入节点是否有价值，土地是否可建设，项目是否纳规/入库/具备开发资格。 | 项目资产与合规建设条件、接入系统分析、补材料清单 |
| 节点选择 | 项目位于新能源基地外送端、负荷中心、阻塞断面、径向末端还是网架强节点。 | 接入系统、潮流与断面分析 |
| 选址五要素 | 断面与节点、变电站与间隔、土地环境、外送线路距离、系统需求调研。 | 资产条件、接入条件、风险提示 |
| 设备四指标 | 在线率、系统效率、DOD、容量衰减对收入和债务覆盖的影响。 | 收益测算复核、设备文件核验、运营合同扣减 |
| 收益项词典 | 现货、中长期、一次调频、二次调频、调峰/保供、备用/爬坡、容量电费、容量租赁、补贴、运营兜底。 | 收益模式与测算复核、省级政策扫描 |
| 运营方能力 | 交易能力、软件能力、预测准确率、资金实力、品牌和历史履约。 | 运营合同与现金流兜底 |
| 金租审批视角 | 主体、项目、增信、专业能力四个维度转化成审批可读风险点。 | 十分钟 Takeaway、担保征信、风险提示 |

### 2.2 第二层：省份区域实践库

这层解决“这个省的大储通常靠什么赚钱”的问题。运行时读取 `grid-storage-regional-practice-reference.md`。

每个省份卡使用固定结构：

```text
省份
  *证据状态：reference_only / needs_policy_scan_confirmation*
-> 收益结构
  *现货、辅助服务、容量补偿、容量租赁、补贴、运营兜底中的主要来源*
-> 价差信号
  *现货价差、峰谷价差、负电价、节点/分区差异*
-> 调用与频次
  *日均充放电次数、调频调用、保供/调峰调用*
-> 容量补偿/容量电费
  *标准、时长要求、折算系数、结算主体*
-> 调频收益
  *一次/二次调频、报价上限、K 值、AGC 要求、调用饱和风险*
-> 典型规模与收益
  *100MW/200MWh 或 100MW/400MWh benchmark*
-> 可研常见过时点
  *调峰、容量租赁、全省均价、旧版政策、理想 K 值*
-> project-scan 动作
  *该省最该向客户、电网、运营方要什么*
```

### 2.3 第三层：定量证据表

这层解决“数字从哪里来、能怎样用”的问题。运行时读取 `grid-storage-quant-evidence.csv`。

固定字段：

```text
evidence_id,source_id,source_hash,source_file,source_type,source_anchor,source_sheet,source_row,source_column,province,evidence_domain,evidence_subdomain,metric,metric_label_cn,value_raw,value_num,value_min,value_max,unit,scale_mw,duration_mwh,duration_hours,model_context,evidence_context,assumption,evidence_status,needs_official_confirmation,source_conflict,project_scan_use,report_phrase_hint,confidence,notes
```

使用规则：

| 字段 | 使用要求 |
| :--- | :--- |
| `source_hash` | 对 XLS、PDF 等原始来源做 SHA-256 锁定；来源文件变化时派生产物需要重建。 |
| `source_anchor/source_sheet/source_row/source_column` | PDF 写页码，XLS 写 Sheet、row、column；deep 模式发生冲突时按此回看源文件。 |
| `value_raw/value_num/value_min/value_max` | `value_raw` 保留原始表达，可计算字段从原始值解析。 |
| `scale_mw/duration_mwh/duration_hours/model_context` | 必须结构化规模和模型口径，例如 100MW/200MWh、100MW/400MWh、PDF training case、XLS province benchmark。 |
| `evidence_status` | `reference_only` 只能做 benchmark；`needs_policy_scan_confirmation` 需要官方政策扫描后才能进入结论；`training_case_model` 用于 PDF/蒸馏稿案例模型。 |
| `source_conflict` | 同省同指标在 XLS、PDF、蒸馏稿或项目文件之间存在差异时标 `true`，报告应输出口径差异。 |
| `project_scan_use` | 固定枚举，用来生成核验动作，避免把 benchmark 写成项目真实收益。 |

多来源收益对照触发规则：

```text
同省命中 XLS benchmark 与 PDF/蒸馏稿 case model
  *例如山西 XLS 年收益 4284 万元/年，PDF 山西案例总收益 4978 万元/年*
-> standard/deep 报告固定输出多来源收益对照表
  *分别展示参考来源、口径类型、规模口径、总收益、收益结构、关键假设、使用方式和证据索引*
```

### 2.4 第四层：运行时使用规则

| Mode | 读取范围 | 输出要求 |
| :--- | :--- | :--- |
| `quick_takeaway` | 读取本文件、`grid-storage-domain-reference.md` 的快速框架、省份标签。 | 只输出项目结构、主要收益方向、明显缺口；政策和 benchmark 可标记 partial。 |
| `standard` | 读取本文件、domain reference、省份卡、v2 quant evidence、reference data、province revenue structure；同步做当前官方政策检索。 | 报告必须写出省份收益结构、benchmark 弱证据、官方政策校准结果、可研收益项处理建议；命中同省 XLS/PDF/蒸馏稿 case 时输出多来源收益对照。 |
| `deep` | 在 standard 基础上，针对冲突数字回看 PDF 页码、XLS 行号/列名或蒸馏稿原始锚点，并扩大官方政策、交易规则、运营方公开检索。 | 对可研过时项给出 `保留/剔除/折减/需回测`，并说明重算所需数据和公式方向。 |

## 3. 覆盖范围与缺省处理

当前蒸馏稿覆盖强度最高的省份：宁夏、甘肃、山东、山西、蒙西、广东、浙江。

当前蒸馏稿覆盖中等或较弱的省份：江西、蒙东、辽宁、黑龙江、吉林、河北、河南、四川、陕西、安徽、福建、广西。

上海覆盖状态：当前源文件未形成可复用的上海省份 benchmark 卡。上海项目扫描时，参考包只提供通用框架；收益结论应直接依赖上海官方政策、项目可研、运营协议和电网/交易中心规则。报告需要重点锁定容量电费、充放电收益机制、度电补贴或奖励、保底调用次数、结算主体、政策有效期和退坡安排。

省份缺省规则：

1. 项目省份存在省份卡：standard 模式必须引用对应省份卡和定量证据表。
2. 项目省份只有 workbook 低置信度行：standard 模式可引用 benchmark，但必须写明 `弱证据` 和官方校准状态。
3. 项目省份缺少卡片和 workbook 行：使用通用框架提出核验清单，避免输出省份 benchmark 数字。
4. 可研、运营合同、官方政策与参考包冲突：以官方政策和项目合同为项目结论，参考包用于说明核验方向和过时风险。

## 4. 报告引用模板

省份 benchmark 引用：

```text
参考资料提示，{省份}独储收益通常需要重点核验{收益项A}/{收益项B}/{收益项C}。benchmark workbook 对 100MW/200MWh 项目给出年收益 {X} 万元、IRR {Y}% 的弱证据估算。该估算仅作为收益结构和敏感项定位，最终以官方政策、项目可研、运营合同和节点电价回测为准。
```

可研过时项引用：

```text
可研将{收益项}列为主要收入来源。参考资料提示该省该收益项存在时效核验需求，当前政策扫描结果为{现行规则摘要}。报告处理为 `{保留/剔除/折减/需回测}`，下一步需取得{具体材料}。
```

缺少节点数据引用：

```text
参考资料提示，{省份}收益对节点/分区价差敏感。当前资料未提供接入节点过去 1 年 15min 电价数据和运营策略回测，现货套利收入暂按需回测处理；需要客户补充节点/分区价格、充放电策略、效率、SOC 限制和偏差考核规则。
```

## 5. 质量验收标准

蒸馏稿成为运行时主参考源前，需要同时满足：

1. 源文件 SHA-256 已记录。
2. PDF 页码和 XLS Sheet/row/column 可追溯。
3. 省份卡包含收益结构、主要收入项、价差或调用信号、容量补偿/容量电费、调频收益、典型规模、可研常见过时点。
4. 定量表包含 v2 schema、`source_hash`、`model_context`、`source_conflict`、`evidence_status` 和 `project_scan_use` 字段。
5. standard 模式能在不回看原始 PDF 的情况下完成省份 benchmark 引用和多来源收益对照。
6. deep 模式能按页码/行号回看原始材料。
7. 报告中所有 reference-pack 数字均标注弱证据状态。
8. 官方政策检索结果可以覆盖、修正或否定参考包提示。

## 6. 生产使用红线

- 禁止将本参考包数字直接写成项目收入结论。
- 禁止用参考包替代官方政策、交易规则、接入批复、运营合同、节点电价回测。
- 禁止在省份缺省时编造 benchmark。
- 禁止忽略规模差异；100MW/200MWh 与 100MW/400MWh 必须分开比较。
- 禁止把旧可研里的调峰、容量租赁、理想调频收益自动保留进现金流测算。
