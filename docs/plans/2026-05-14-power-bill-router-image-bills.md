# power-bill-router 图片账单支持与南网通知单约束

日期：2026-05-14

## 背景

`skills/power-bill-router/` 当前正在补两类能力：

1. 正式支持图片格式电费账单输入：`.jpg` / `.jpeg` / `.png`
2. 补齐南网电费通知单的边界约束，修正此前把用户级页眉总账误当成正式统计值的问题

这项工作由 `execution` 仓库里的设计与实现计划驱动，但技能源码的真实落点在本仓库：

- `skills/power-bill-router/`
- `~/.codex/skills/power-bill-router` 应始终链接到这里

## 已确认的业务约束

- 最终输出合同不变，仍然是“主体-月份”汇总表
- 图片账单是正式输入类型，不再视为例外
- `计量点编号` 是页面级分表主键，只用于内部抽取与 trace，不进入最终月表
- `计量点电费小计` 是数值锚点，不是分组依据
- 左上角 `用户电量合计 / 用户电费合计 / 电量合计 / 电费合计` 一律禁用
- 页面总电量正式统计值必须由分时电量求和得到
- 带 `（总）` 的分项电量只做 cross check
- 居民 / 居民合表页面自动 `skipped`
- OCR 质量差页面直接 `skipped`
- 禁止数字推导、补平、倒推、用页眉总账回填

## 当前实现状态

截至这次同步，TDD 已完成并通过的闭环：

- `scripts/scan_packages.py`
  - 新增图片输入扫描测试
  - 已支持 `.pdf/.jpg/.jpeg/.png` 作为正式账单输入
- `scripts/runtime_health.py`
  - 新增运行时依赖健康检查
  - 约束 OCR 主链路依赖：
    - `Pillow`
    - `rapidocr-onnxruntime`
    - `pypdfium2`
- `scripts/extract_csg.py`
  - 新增南网通知单约束测试
  - 已补：
    - 居民页跳过
    - 页面总费锚点家族
    - 通知单型明细页不再误判成汇总单
    - 通知单分时标签别名

当前已通过的测试：

```bash
python3 skills/power-bill-router/tests/test_scan_packages.py
python3 skills/power-bill-router/tests/test_runtime_health.py
python3 skills/power-bill-router/tests/test_extract_csg.py
```

## 尚未完成

- `extract_csg.py` 尚未完整接入图片文件提取主路径
- `require_runtime_dependencies()` 尚未接到正式提取入口
- `references/csg.md` 与 `skills/power-bill-router/SKILL.md` 还未同步这批新约束
- 聚合层 fixture / trace 约束测试还没补
- 国网图片账单本轮只明确了范围边界，规则补齐还未开始

## 相关计划文档

当前完整设计和实现计划保存在：

- `/Users/vamlevord/Developer/execution/docs/plans/2026-05-14-power-bill-router-image-bills-and-csg-notice-design.md`
- `/Users/vamlevord/Developer/execution/docs/plans/2026-05-14-power-bill-router-image-bills-implementation-plan.md`

如果后续继续在本仓库推进，建议把执行中的最新进度继续回写到这里，而不是只留在会话记录里。
