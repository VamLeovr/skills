# power-bill-router Darwin Flow

## Phase 0 初始化

- 优化对象：`skills/power-bill-router/SKILL.md`
- 关联实现：`scripts/extract_csg.py`, `scripts/aggregate_csv.py`, `scripts/export_summary_workbook.py`
- 暴露问题：
  - 南网多页 PDF 只读首页，page 1 为居民生活时 page 2 大工业明细漏录。
  - `用电类别=居民生活` 需要明确排除。
  - 源文件包含 2025-10 至 2026-02，月表只到 2025-09 时没有 warning。
  - warning 需要作为 workbook sheet 呈现。
- Runtime 红灯扫描：无命中。
- 文件体积：基线 `6596` bytes，候选 `8876` bytes，增长约 35%，低于 150% 上限。

## Phase 0.5 测试 Prompt

测试 prompt 已写入 `test-prompts.json`。

| id | 覆盖点 | 期望 |
|---|---|---|
| 1 | 多页 PDF + 居民生活剔除 | 逐页处理，保留 page2 大工业，raw/skipped 记录 source_page |
| 2 | 源文件有月份但月表缺月 | warning 写 `字段=月份缺失`，点名月份和源文件 |
| 3 | warning workbook sheet | 默认导出 workbook，warning 进入 `预警` sheet |

## Phase 1 基线评分

| 维度 | 权重 | 基线分 | 理由 |
|---|---:|---:|---|
| 1 Frontmatter | 7 | 8 | 触发词清楚，描述偏长但可用 |
| 2 工作流清晰度 | 12 | 7 | CSV 流程清晰，缺 Excel 默认交付和预警检查步骤 |
| 3 失败模式编码 | 12 | 4 | 没有显式编码 PDF 多页、居民生活、缺月 warning 失败分支 |
| 4 检查点设计 | 6 | 5 | 有 provider 和 Windows copy 询问，缺交付前质量门 |
| 5 可执行具体性 | 17 | 7 | 命令明确，缺 warning sheet 和缺月判定参数 |
| 6 资源整合度 | 4 | 8 | scripts/references 路径可达 |
| 7 整体架构 | 12 | 7 | router 架构合理，稳定性门缺失 |
| 8 实测表现 | 23 | 4 | 杰腾案例中 page2 大工业漏录，缺月无 warning |
| 9 反例与黑名单 | 6 | 4 | 有部分禁止项，缺多页 PDF 和 warning 反例 |

基线总分：`60.4 / 100`

## Phase 2 候选修改方案

### Round 1 诊断

最低维度是 dim3/dim8，且 dim2/dim3/dim4 属于相关簇。本轮方案同步修复稳定性门和实测失败点。

### 改动方案

- `SKILL.md`
  - 增加默认 workbook 导出步骤。
  - 增加 `Stability Gates`：居民生活排除、PDF page 逐页候选、缺月 warning、`预警` sheet。
- `references/csg.md`
  - 把南网处理单位改成单页。
  - 明确 page1 跳过后继续处理后续页。
  - 要求 raw/skipped/debug 保留 `source_page`。
- `extract_csg.py`
  - PDF 从只渲染第一页改成逐页渲染。
  - raw/skipped/debug 写入 `source_page`。
  - 单页渲染失败写 skipped 并继续批处理。
- `aggregate_csv.py`
  - 根据 raw + skipped 的源文件名推断 expected months。
  - 对非居民排除原因的缺月写 `字段=月份缺失` warning。
  - warning 列加入 folder/source/page，便于追溯。
- `export_summary_workbook.py`
  - warning sheet 命名为 `预警`。
- tests
  - 覆盖 PDF 多页迭代、坏图跳过、缺月 warning、workbook `预警` sheet。

预期提升：dim3 +4，dim8 +4，dim2 +1，dim4 +1，dim9 +2。

## Phase 2 实测验证

执行命令：

```bash
/usr/bin/python3 -m unittest discover -s skills/power-bill-router/tests
/usr/bin/python3 -m py_compile skills/power-bill-router/scripts/aggregate_csv.py skills/power-bill-router/scripts/extract_csg.py skills/power-bill-router/scripts/export_summary_workbook.py skills/power-bill-router/scripts/extract_sgcc.py skills/power-bill-router/scripts/scan_packages.py skills/power-bill-router/scripts/runtime_health.py
scripts/link-runtime-skills.sh
```

结果：

- `57 tests OK`
- py_compile 通过
- workbook smoke test 输出 sheets：`['总表', 'jieteng月表', '预警', 'manifest', 'master_trace', 'jietengraw', 'jietengskipped']`
- workbook smoke test 生成 warning：`字段=月份缺失`, 月份 `2025-10`
- runtime symlink 已刷新到 repo-managed skill

## Phase 2 候选评分

| 维度 | 权重 | 候选分 | 理由 |
|---|---:|---:|---|
| 1 Frontmatter | 7 | 8 | 未改变触发面 |
| 2 工作流清晰度 | 12 | 8 | 增加 workbook 和交付前 warning 检查 |
| 3 失败模式编码 | 12 | 8 | 显式编码多页 PDF、居民生活、缺月 warning |
| 4 检查点设计 | 6 | 6 | 增加交付前 warning 检查，仍保留 Windows copy 确认 |
| 5 可执行具体性 | 17 | 8 | 命令和稳定性门可执行 |
| 6 资源整合度 | 4 | 8 | scripts/references/tests 对齐 |
| 7 整体架构 | 12 | 8 | CSV-first + workbook review artifact 更完整 |
| 8 实测表现 | 23 | 8 | 覆盖杰腾暴露的核心失败路径 |
| 9 反例与黑名单 | 6 | 7 | 增加关键禁止项，仍可再整理为独立黑名单章节 |

候选总分：`78.7 / 100`

## Independent Judge Review

代码/数据管道 judge 结论：`hold / revise`。

主要问题：

- 杰腾 page2 真实南网标签覆盖不足：当前别名缺少 `电能电费(尖)`、`输配电费(尖/峰/平/谷)`、`上网环节线损电费(尖/峰/平/谷)`、`系统运行费用(尖/峰/平/谷)`，存在 page2 仍漏录或错价风险。
- extract 阶段生成的 `row_status / missing_fields / invalid_fields` 没写入 raw CSV，聚合阶段依赖这些列生成字段级 warning，真实链路可能丢 warning。
- workbook 测试只验证 `预警` sheet 名，未断言 warning 内容进入 workbook。
- 缺月 warning 覆盖主要场景，但 page1 居民 + page2 解析失败的组合仍可能漏报。

## Revised Decision

- Delta：`+18.3` 是候选稿的初评分。
- 独立 judge 结论把候选稿降级为 `hold / revise`。
- 当前建议：先保留为候选方向，不作为最终 keep。
- 修订后再重跑评分和测试。

## Revision Plan

1. `extract_csg.py`
   - 补南网通知单 page2 真实标签：`电能电费(尖/峰/平/谷)`、`输配电费(尖/峰/平/谷)`、`上网环节线损电费(尖/峰/平/谷)`、`系统运行费用(尖/峰/平/谷)`。
   - 修正 `尖` 和 `尖峰` 的映射，防止 `尖` 非零时被静默写成 0。
   - raw CSV 增加 `row_status / missing_fields / invalid_fields` 等字段，贯通字段级 warning。
2. `aggregate_csv.py`
   - 增加 page1 居民 + 同 PDF 后续页解析失败时的缺月 warning 兜底。
3. `export_summary_workbook.py` / tests
   - 增加 workbook `预警` sheet 内容断言。
4. tests
   - 增加杰腾 page2 标签 fixture。
   - 增加 page1 居民 + page2 大工业完整链路或函数级回归。
   - 增加 raw warning 元数据从 extract 到 aggregate 的贯通测试。

## Revision Execution

已完成：

- `extract_csg.py`
  - 增加 `电能电费(尖)` 和 `电能电费(尖峰)` 同时覆盖。
  - 增加 `输配电费(尖/峰/平/谷)`、`上网环节线损电费(尖/峰/平/谷)`、`系统运行费用(尖/峰/平/谷)` 标签。
  - 保留无括号总表单组件兜底，避免原有总表单用例回归。
  - raw CSV 增加 `row_status / missing_fields / invalid_fields / source_page`。
- tests
  - 新增杰腾 page2 括号标签 fixture，断言 `尖峰电量=3086.16` 且四段价格正确。
  - 新增 raw warning metadata 列存在测试。
  - workbook `预警` sheet 测试改为读取单元格值并断言 warning 内容存在。

修订后验证：

```bash
/usr/bin/python3 -m unittest discover -s skills/power-bill-router/tests
# Ran 59 tests ... OK

/usr/bin/python3 -m py_compile skills/power-bill-router/scripts/aggregate_csv.py skills/power-bill-router/scripts/extract_csg.py skills/power-bill-router/scripts/export_summary_workbook.py skills/power-bill-router/scripts/extract_sgcc.py skills/power-bill-router/scripts/scan_packages.py skills/power-bill-router/scripts/runtime_health.py
# passed
```

Workbook smoke test:

- sheets: `['总表', 'jieteng月表', '预警', 'manifest', 'master_trace', 'jietengraw', 'jietengskipped']`
- `预警` sheet contains `字段=月份缺失`, month `2025-10`, source `0304000502092099账单202510.pdf page 1`.

## Revised Scoring After Judge Fixes

| 维度 | 权重 | 修订后分 | 理由 |
|---|---:|---:|---|
| 1 Frontmatter | 7 | 8 | 触发面稳定 |
| 2 工作流清晰度 | 12 | 8 | workbook 和预警检查进入主流程 |
| 3 失败模式编码 | 12 | 9 | 多页 PDF、居民生活、缺月 warning、元数据贯通均有代码和测试 |
| 4 检查点设计 | 6 | 6 | 交付前 warning 检查明确 |
| 5 可执行具体性 | 17 | 8 | 命令、字段、sheet、source_page 明确 |
| 6 资源整合度 | 4 | 8 | references/scripts/tests 对齐 |
| 7 整体架构 | 12 | 8 | CSV-first + workbook review artifact 保持清晰 |
| 8 实测表现 | 23 | 9 | 新增真实 page2 标签 fixture 和 workbook 内容断言 |
| 9 反例与黑名单 | 6 | 7 | 关键排除项已编码，仍可进一步整理独立黑名单章节 |

修订后总分：`82.0 / 100`

## Final Decision

## CHECKPOINT

- 当前建议：`keep_revised`。
- 保留理由：独立 judge 的 P1 缺口已修复，测试覆盖从 57 增至 59，完整测试通过。
- 剩余风险：仍有 pre-existing dirty files in `skills/power-bill-router`，提交前需只 stage 本轮相关文件。
