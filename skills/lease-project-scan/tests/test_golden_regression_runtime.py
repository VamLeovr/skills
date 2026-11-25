import json
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
GOLDEN_REGRESSION = SKILL_DIR / "scripts" / "golden_regression.py"

HUILAI_REPORT = Path("/Users/vamlevord/KnowledgeBase/重点核验报告 14.md")
CHANGZHI_REPORT = Path("/Users/Shared/share/长治项目基本资料/_takeaway/20260615-2303/重点核验报告.md")
CHANGZHI_STATUS = Path("/Users/Shared/share/长治项目基本资料/_takeaway/20260615-2303/run_status.json")
GUANGXI_REPORT = Path(
    "/Users/Shared/share/广西兴业储能项目/广西兴业储能项目(2)(1)(3)/"
    "广西兴业储能项目/_takeaway/20260615-2234/重点核验报告.md"
)
GUANGXI_STATUS = GUANGXI_REPORT.parent / "run_status.json"


def load_golden_regression_module():
    spec = importlib.util.spec_from_file_location("lease_project_golden_regression", GOLDEN_REGRESSION)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def run_golden_regression() -> subprocess.CompletedProcess:
    return subprocess.run(
        [
            sys.executable,
            str(GOLDEN_REGRESSION),
            "--case",
            f"huilai={HUILAI_REPORT}",
            "--case",
            f"changzhi={CHANGZHI_REPORT}",
            "--status",
            f"changzhi={CHANGZHI_STATUS}",
            "--case",
            f"guangxi={GUANGXI_REPORT}",
            "--status",
            f"guangxi={GUANGXI_STATUS}",
            "--print-json",
        ],
        cwd=str(SKILL_DIR),
        text=True,
        capture_output=True,
        check=False,
    )


class GoldenRegressionStaticQualityTest(unittest.TestCase):
    def test_profile_gate_uses_report_identity_when_mixed_project_warning_mentions_huilai(self):
        module = load_golden_regression_module()
        report = "# 斯拓恩碧山站重点核验报告\n\n## 0. 十分钟 Takeaway\n\n项目画像：斯拓恩碧山站；地点/省份：广东省广州市。\n\n## 10. 风险提示与待核验项\n\n误标工作簿显示惠来200MW/400MWh，已隔离。"

        self.assertFalse(module.is_huilai_profile("storn-bishan", report))

    def test_golden_gate_rejects_huilai_like_thin_report_with_contract_headers_only(self):
        module = load_golden_regression_module()
        report = """# 惠来薄报告

## 0. 十分钟 Takeaway

项目画像：惠来200MW/400MWh储能项目，已定位备案和接入批复。[F-001](#f-001)

交易结构：项目公司和运营合同已定位。[F-002](#f-002)

现金流：5,500万元保底待复核。[F-003](#f-003)

## 1. 文件读取情况

关键文件读取完成。[F-001](#f-001)

## 2. 交易主体与关系

| 角色 | 法人或自然人全称 | 备注 |
| :--- | :--- | :--- |
| 项目公司 | 蔚能（惠来）储能科技有限公司 | 已定位。[F-001](#f-001) |

## 3. 项目资产与合规建设条件

| 类别 | 详细介绍 | 备注 |
| :--- | :--- | :--- |
| 备案证 | 200MW/400MWh，备案延期至2027-02-20。 | [F-001](#f-001) |

## 4. 可研报告核心提取与时效性校验

可研由中国能建广东院编制，PDF元数据CreationDate 2026-02-28，200MW/400MWh。具体章节、投资表、收益假设、财务评价未在本轮直接提取。[F-004](#f-004)

时效性判断：文件均为2025-2026年间生成，在当前审核期内时效可接受。

## 5. 接入系统、潮流与断面分析

| 项目 | 已定位信息 | 风控含义 | 证据索引 |
| :--- | :--- | :--- | :--- |
| 接入电压等级 | 220kV，接入、升压站、线路、断面、N-1、调度、关口计量。 | 与项目规模匹配。 | [F-005](#f-005)[F-006](#f-006) |
| 批复接入方案 | 新建升压站至220kV陂美站1回线路。 | 接入路径清晰。 | [F-005](#f-005) |

### 共用升压站/外送线路影响分析

| 共用事项 | 文件定位事实 | 可能影响 | 当前判断 | 需追问/补材料 | 证据索引 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 共用升压站 | 接入批复显示新建独立升压站至陂美站，未提及共用。 | 无共用则无冲突。 | 当前未发现共用信号。 | 接入示意图高清版确认。 | [F-005](#f-005) |

## 6. 收益模式与测算复核

### 6.1 多来源收益对照表

| 来源性质 | 当前状态 | 与项目关系 | 冲突点 | reference |
| :--- | :--- | :--- | :--- | :--- |
| 运营合同 | 5,500万元保底 | 项目现金流抓手 | 附件二待补 | [F-003](#f-003) |

### 6.2 收益假设处理表

| 收益项 | 文件是否测算 | 文件口径 | 模型处理 | reference |
| :--- | :--- | :--- | :--- | :--- |
| 现货套利 | ✓ | 运营合同提电力交易收益 | 待材料回测 | [F-003](#f-003) |

处理说明：

### 6.3 成本项

成本待复核。[F-003](#f-003)

## 7. 运营合同与现金流兜底

运营合同约定年保障基准值5,500万元。[F-003](#f-003)

## 8. 省级政策与市场机制扫描

| 政策方向 | 现行规则/检索结论 | 适用项目/收益项 | 文件全称及文号 | 发文机关 | 发布时间 | 链接/来源 | 证据索引 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 接入系统批复 | 广电办函〔2026〕61号。 | 接入条件 | 广电办函〔2026〕61号 | 广东电网 | 2026 | 本地PDF | [F-005](#f-005)[F-006](#f-006) |

政策模块结论：政策端主要缺口是容量电价正式文件。

## 9. 担保、征信与主体实力

| 指标 | 数值 | 判断 |
| :--- | :--- | :--- |
| 借贷交易余额 | 0 | 无债务 |
| 担保交易余额 | 0 | 无担保 |

## 10. 风险提示与待核验项

风险事实 -> 租赁债权影响 -> 可执行核验动作。[F-003](#f-003)

## 11. 补材料清单

补广东容量电价文件。[F-003](#f-003)

## 12. 项目级访谈 QA 与补材料清单

QA：请补材料。[F-003](#f-003)

## 证据索引

### F-001

备案证。

### F-002

主体文件。

### F-003

运营合同。

### F-004

可研报告。

### F-005

广电办函。

### F-006

接入系统资料。
"""
        with tempfile.TemporaryDirectory() as tmp:
            report_path = Path(tmp) / "惠来薄报告.md"
            report_path.write_text(report, encoding="utf-8")
            result = module.evaluate_case("huilai-thin", report_path, None)

        checks = {check["check_id"]: check for check in result["checks"]}
        self.assertEqual(result["status"], "failed")
        for check_id in [
            "section_4_feasibility_timeliness",
            "section_5_powerflow_depth",
            "section_5_shared_facility_specificity",
            "section_6_guangdong_benchmark",
            "section_8_policy_layering",
            "section_9_credit_analysis",
            "section_10_12_actionability",
        ]:
            self.assertIn(check_id, checks)
            self.assertEqual(checks[check_id]["status"], "failed", checks[check_id])
        self.assertIn("可研", checks["section_4_feasibility_timeliness"]["reason"])
        self.assertIn("盘陂", checks["section_5_powerflow_depth"]["reason"])
        self.assertIn("100MW/200MWh", checks["section_6_guangdong_benchmark"]["reason"])
        self.assertIn("official", checks["section_8_policy_layering"]["reason"])
        self.assertIn("担保", checks["section_9_credit_analysis"]["reason"])

    def test_golden_gate_requires_floor_section_shape_and_evidence_index(self):
        module = load_golden_regression_module()
        report = """# 缺章报告

## 5. 接入系统、潮流与断面分析

| 项目 | 已定位信息 | 风控含义 | 证据索引 |
| :--- | :--- | :--- | :--- |
| 接入节点 | 已定位接入信息、升压站、线路、断面、N-1、调度、关口计量 | 影响调频与现货收益 | [F-001](#f-001)[F-002](#f-002) |

### 共用升压站/外送线路影响分析

| 共用事项 | 文件定位事实 | 可能影响 | 当前判断 | 需追问/补材料 | 证据索引 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 共用升压站 | 已定位 | 影响调度边界 | 需复核 | 补接入意见 | [F-001](#f-001) |

## 6. 收益模式与测算复核

### 6.1 多来源收益对照表

收益项 回测 模型 处理 reference 证据。[E-001](#e-001)[E-002](#e-002)

### 6.2 收益假设处理表

| 收益项 | 文件是否测算 | 文件口径 | 模型处理 | reference |
| :--- | :--- | :--- | :--- | :--- |
| 现货套利 | ✓ | 可研口径 | 待材料回测 | [E-001](#e-001) |

处理说明：

### 6.3 成本项

## 8. 省级政策与市场机制扫描

| 政策方向 | 现行规则/检索结论 | 适用项目/收益项 | 文件全称及文号 | 发文机关 | 发布时间 | 链接/来源 | 证据索引 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 现货市场 | 已定位规则 | 现货收益 | 文件全称及文号 | 发文机关 | 发布时间 | 链接/来源 | [E-001](#e-001)[E-002](#e-002) |

政策模块结论：

## 12. 项目级访谈 QA 与补材料清单

QA：请补材料。

## 证据索引

### F-001

页级证据。

### F-002

页级证据。

### E-001

政策证据。

### E-002

政策证据。
"""
        with tempfile.TemporaryDirectory() as tmp:
            report_path = Path(tmp) / "缺章报告.md"
            report_path.write_text(report, encoding="utf-8")
            result = module.evaluate_case("missing-shape", report_path, None)

        checks = {check["check_id"]: check for check in result["checks"]}
        self.assertEqual(result["status"], "failed")
        self.assertEqual(checks["floor_section_shape"]["status"], "failed")
        self.assertIn("0-12", checks["floor_section_shape"]["reason"])
        self.assertIn("证据索引", checks["floor_section_shape"]["reason"])

    def test_golden_gate_rejects_ocr_spam_in_customer_report(self):
        module = load_golden_regression_module()
        report = """# OCR 噪音报告

## 0. 十分钟 Takeaway

vision job failed，待 OCR 后再判断。[F-001](#f-001)

## 1. 文件读取情况

OCR route failed，vision_jobs.jsonl 全部失败。

## 2. 交易主体与关系

主体已定位。[F-001](#f-001)

## 3. 项目资产与合规建设条件

资产已定位。[F-001](#f-001)

## 4. 可研报告核心提取与时效性校验

可研已定位。[F-001](#f-001)

## 5. 接入系统、潮流与断面分析

| 项目 | 已定位信息 | 风控含义 | 证据索引 |
| :--- | :--- | :--- | :--- |
| 接入节点 | 接入、升压站、线路、断面、N-1、调度、关口计量 | 影响收益 | [F-001](#f-001)[F-002](#f-002) |

### 共用升压站/外送线路影响分析

| 共用事项 | 文件定位事实 | 可能影响 | 当前判断 | 需追问/补材料 | 证据索引 |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 共用升压站 | 已定位 | 影响调度 | 需复核 | 补接入意见 | [F-001](#f-001) |

## 6. 收益模式与测算复核

### 6.1 多来源收益对照表

收益项 回测 模型 处理 reference 证据。[E-001](#e-001)[E-002](#e-002)

### 6.2 收益假设处理表

| 收益项 | 文件是否测算 | 文件口径 | 模型处理 | reference |
| :--- | :--- | :--- | :--- | :--- |
| 现货套利 | ✓ | 可研口径 | 待材料回测 | [E-001](#e-001) |

处理说明：

### 6.3 成本项

## 7. 运营合同与现金流兜底

运营兜底已定位。[F-002](#f-002)

## 8. 省级政策与市场机制扫描

| 政策方向 | 现行规则/检索结论 | 适用项目/收益项 | 文件全称及文号 | 发文机关 | 发布时间 | 链接/来源 | 证据索引 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 现货市场 | 已定位规则 | 现货收益 | 文件全称及文号 | 发文机关 | 发布时间 | 链接/来源 | [E-001](#e-001)[E-002](#e-002) |

政策模块结论：

## 9. 担保、征信与主体实力

担保已定位。[F-002](#f-002)

## 10. 风险提示与待核验项

风险事实 -> 租赁债权影响 -> 可执行核验动作。[F-002](#f-002)

## 11. 补材料清单

补接入材料。[F-002](#f-002)

## 12. 项目级访谈 QA 与补材料清单

QA：请补充节点电价。

## 证据索引

### F-001

页级证据。

### F-002

页级证据。

### E-001

政策证据。

### E-002

政策证据。
"""
        with tempfile.TemporaryDirectory() as tmp:
            report_path = Path(tmp) / "OCR噪音报告.md"
            report_path.write_text(report, encoding="utf-8")
            result = module.evaluate_case("ocr-spam", report_path, None)

        checks = {check["check_id"]: check for check in result["checks"]}
        self.assertEqual(result["status"], "failed")
        self.assertEqual(checks["ocr_spam_gate"]["status"], "failed")
        self.assertIn("vision job failed", checks["ocr_spam_gate"]["reason"])


@unittest.skipUnless(
    HUILAI_REPORT.exists()
    and CHANGZHI_REPORT.exists()
    and CHANGZHI_STATUS.exists()
    and GUANGXI_REPORT.exists()
    and GUANGXI_STATUS.exists(),
    "golden project reports are local machine fixtures",
)
class GoldenRegressionRuntimeTest(unittest.TestCase):
    def test_golden_gate_rejects_keyword_rich_but_contract_thin_core_sections(self):
        module = load_golden_regression_module()
        thin_report = """# 薄报告

## 5. 接入系统、潮流与断面分析

接入 升压站 线路 断面 N-1 调度 关口计量。[F-001](#f-001)[F-002](#f-002)

## 6. 收益模式与测算复核

收益项 回测 模型 处理 reference 证据。[E-001](#e-001)[E-002](#e-002)

## 8. 省级政策与市场机制扫描

文件全称 文号 发文机关 发布时间 链接 来源 收益。[E-001](#e-001)[E-002](#e-002)

## 12. 项目级访谈 QA 与补材料清单

QA：请补材料。

## 证据索引

### F-001

页级证据。

### F-002

页级证据。

### E-001

政策证据。

### E-002

政策证据。
"""
        with tempfile.TemporaryDirectory() as tmp:
            report_path = Path(tmp) / "薄报告.md"
            report_path.write_text(thin_report, encoding="utf-8")

            result = module.evaluate_case("thin", report_path, None)

        self.assertEqual(result["status"], "failed")
        checks = {check["check_id"]: check for check in result["checks"]}
        self.assertEqual(checks["section_5_access_depth"]["status"], "failed")
        self.assertEqual(checks["section_6_revenue_depth"]["status"], "failed")
        self.assertEqual(checks["section_8_policy_sources"]["status"], "failed")
        self.assertIn("contract", checks["section_5_access_depth"]["reason"])
        self.assertIn("model_treatment", checks["section_6_revenue_depth"]["reason"])
        self.assertIn("official metadata", checks["section_8_policy_sources"]["reason"])

    def test_golden_regression_reports_quality_gaps_for_current_outputs(self):
        result = run_golden_regression()

        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["status"], "failed")

        cases = {case["case_id"]: case for case in payload["cases"]}
        self.assertEqual(cases["huilai"]["status"], "passed")
        self.assertEqual(cases["changzhi"]["status"], "failed")
        self.assertEqual(cases["guangxi"]["status"], "failed")

        changzhi_checks = {check["check_id"]: check for check in cases["changzhi"]["checks"]}
        guangxi_checks = {check["check_id"]: check for check in cases["guangxi"]["checks"]}
        self.assertEqual(changzhi_checks["ocr_execution_sanity"]["status"], "failed")
        self.assertEqual(guangxi_checks["ocr_execution_sanity"]["status"], "failed")
        self.assertEqual(changzhi_checks["section_12_project_qa"]["status"], "failed")
        self.assertEqual(guangxi_checks["section_12_project_qa"]["status"], "failed")

        changzhi_reasons = "\n".join(check["reason"] for check in cases["changzhi"]["checks"])
        guangxi_reasons = "\n".join(check["reason"] for check in cases["guangxi"]["checks"])
        self.assertIn("30/30", changzhi_reasons)
        self.assertIn("9/9", guangxi_reasons)
        self.assertIn("project QA", changzhi_reasons)
        self.assertIn("project QA", guangxi_reasons)


if __name__ == "__main__":
    unittest.main()
