#!/usr/bin/env python3
import argparse
import json
import re
from pathlib import Path
from typing import Optional


SECTION_RE = re.compile(r"^##\s+(\d+)\.\s+(.+)$", re.M)
CITATION_RE = re.compile(r"\[([FE]-\d{3})\]\(#[fe]-\d{3}\)")
HEADING_RE = re.compile(r"^(?:###\s+|\*\*)?([FE]-\d{3})(?:\*\*)?[：:\s]", re.M)
EVIDENCE_INDEX_RE = re.compile(r"^##\s+(?:证据索引|Evidence Index)\s*$", re.M)
OCR_SPAM_PATTERNS = [
    "待 OCR",
    "待OCR",
    "OCR route failed",
    "vision job failed",
    "vision_jobs.jsonl 全部失败",
    "vision_jobs all fail",
]


def parse_mapping(value: str) -> tuple[str, Path]:
    if "=" not in value:
        raise argparse.ArgumentTypeError(f"expected id=path, got {value!r}")
    case_id, raw_path = value.split("=", 1)
    if not case_id.strip() or not raw_path.strip():
        raise argparse.ArgumentTypeError(f"expected id=path, got {value!r}")
    return case_id.strip(), Path(raw_path).expanduser()


def section_text(report: str, number: int) -> str:
    matches = list(SECTION_RE.finditer(report))
    for index, match in enumerate(matches):
        if int(match.group(1)) != number:
            continue
        start = match.end()
        end = matches[index + 1].start() if index + 1 < len(matches) else len(report)
        return report[start:end]
    return ""


def section_heading(report: str, number: int) -> str:
    for match in SECTION_RE.finditer(report):
        if int(match.group(1)) == number:
            return match.group(2)
    return ""


def check_result(check_id: str, passed: bool, reason: str) -> dict:
    return {
        "check_id": check_id,
        "status": "passed" if passed else "failed",
        "reason": reason,
    }


def is_huilai_profile(case_id: str, report: str) -> bool:
    if "huilai" in case_id.lower():
        return True
    # A mixed-project warning can mention 惠来 inside a Storn report.  Profile
    # selection must follow the report identity, so inspect the title and the
    # Takeaway profile line rather than the complete evidence/risk body.
    identity_text = "\n".join(
        [
            report.splitlines()[0] if report.splitlines() else "",
            section_text(report, 0)[:1200],
        ]
    )
    return "惠来" in identity_text or "陂美站" in identity_text


def pass_when_not_huilai(check_id: str) -> dict:
    return check_result(check_id, True, "not a 惠来 profile gate")


def missing_terms(text: str, terms: list[str]) -> list[str]:
    return [term for term in terms if term not in text]


def check_ocr_execution(status_path: Optional[Path]) -> dict:
    if status_path is None:
        return check_result("ocr_execution_sanity", True, "no run_status supplied")
    if not status_path.exists():
        return check_result("ocr_execution_sanity", False, f"run_status missing: {status_path}")

    status = json.loads(status_path.read_text(encoding="utf-8"))
    ocr = status.get("ocr_execution", {})
    total = int(ocr.get("jobs_total") or 0)
    failed = int(ocr.get("jobs_failed") or 0)
    completed = int(ocr.get("jobs_completed") or 0)
    duration = float(ocr.get("duration_seconds") or 0)

    if total and failed == total and completed == 0:
        return check_result(
            "ocr_execution_sanity",
            False,
            f"OCR execution is {failed}/{total} failed in {duration:g}s",
        )
    return check_result(
        "ocr_execution_sanity",
        True,
        f"OCR execution completed={completed}, failed={failed}, total={total}",
    )


def check_core_sections(report: str) -> dict:
    missing = [number for number in (5, 6, 8) if not section_text(report, number)]
    return check_result(
        "core_sections_present",
        not missing,
        "sections 5/6/8 present" if not missing else f"missing sections: {missing}",
    )


def check_business_readability(report: str) -> dict:
    """Check v2 business-facing readability in addition to section shape."""

    section_0 = section_text(report, 0)
    section_1 = section_text(report, 1)
    section_11 = section_text(report, 11)
    required = [
        ("Section 0 项目画像", "项目画像：", section_0),
        ("Section 0 交易结构", "交易结构：", section_0),
        ("Section 0 现金流", "现金流：", section_0),
        ("Section 0 当前交付结论", "当前交付结论", section_0),
        ("Section 0 关键阻断", "关键阻断", section_0),
        ("Section 0 下一步动作", "下一步动作", section_0),
        ("Section 1 核心资料阅读状态", "核心资料阅读状态", section_1),
        ("Section 1 技术台账说明", "技术台账说明", section_1),
        ("Section 11 readable header", "| 优先级 | 对象/资料包 | 必问问题 | 已有依据 | 影响的判断 | 期望拿到的材料/回答 |", section_11),
    ]
    missing = [label for label, marker, section in required if marker not in section]
    table_rows = [line for line in section_1.splitlines() if line.startswith("|")]
    request_rows = [line for line in section_11.splitlines() if line.startswith("|")]
    if section_1.count("部分形成") > 1:
        missing.append("Section 1 repeats opaque 部分形成 status")
    if len(table_rows) > 36:
        missing.append(f"Section 1 core table too verbose ({len(table_rows) - 2} data rows)")
    if len(request_rows) > 22:
        missing.append(f"Section 11 request table too verbose ({len(request_rows) - 2} data rows)")
    if not re.search(r"核心资料\d+份：主体已读\d+份", section_1):
        missing.append("Section 1 lacks a core-read summary")
    passed = not missing
    return check_result(
        "business_readability",
        passed,
        "v2 business readability markers and table limits present" if passed else f"business readability gaps: {missing}",
    )


def check_floor_section_shape(report: str) -> dict:
    present = {int(match.group(1)) for match in SECTION_RE.finditer(report)}
    missing = [number for number in range(13) if number not in present]
    evidence_index_present = bool(EVIDENCE_INDEX_RE.search(report))
    passed = not missing and evidence_index_present
    reason = (
        "0-12 sections and 证据索引 present"
        if passed
        else (
            "requires 0-12 sections and 证据索引; "
            f"missing_sections={missing}; "
            f"证据索引={'present' if evidence_index_present else 'missing'}"
        )
    )
    return check_result("floor_section_shape", passed, reason)


def check_ocr_spam_gate(report: str) -> dict:
    hits = [pattern for pattern in OCR_SPAM_PATTERNS if pattern.lower() in report.lower()]
    passed = not hits
    reason = (
        "customer report has no OCR technical spam"
        if passed
        else f"OCR technical spam in customer report: {', '.join(hits)}"
    )
    return check_result("ocr_spam_gate", passed, reason)


def check_section_5(report: str) -> dict:
    text = section_text(report, 5)
    keywords = ["接入", "升压站", "线路", "断面", "N-1", "调度", "关口计量"]
    hits = [keyword for keyword in keywords if keyword in text]
    anchors = CITATION_RE.findall(text)
    current_contract_markers = [
        "物理约束（线路、主变、断面限值）",
    ]
    current_flow_markers = [
        "物理约束（线路、主变、断面限值）",
        "调度约束（限充、限放、AGC上下限、SOC预留）",
        "市场约束（现货出清、辅助服务可交付性）",
        "收益约束（价差、调用小时、考核扣减）",
    ]
    current_header_options = [
        "| 项目 | 已定位信息 | 风控含义 | 证据 |",
        "| 项目 | 已定位信息 | 风控含义 | reference |",
    ]
    historical_floor_markers = [
        "| 项目 | 已定位信息 | 风控含义 | 证据索引 |",
        "### 共用升压站/外送线路影响分析",
        "| 共用事项 | 文件定位事实 | 可能影响 | 当前判断 | 需追问/补材料 | 证据索引 |",
    ]
    missing_current = [marker for marker in current_contract_markers if marker not in text]
    missing_current.extend(marker for marker in current_flow_markers if marker not in text)
    if not any(marker in text for marker in current_header_options):
        missing_current.append("Section 5 evidence header (证据/reference)")
    missing_historical = [marker for marker in historical_floor_markers if marker not in text]
    contract_ok = not missing_current or not missing_historical
    passed = bool(text) and len(hits) >= 4 and len(anchors) >= 2 and contract_ok
    contract_reason = (
        "contract markers present"
        if contract_ok
        else f"missing contract markers: current={missing_current}; historical_floor={missing_historical}"
    )
    return check_result(
        "section_5_access_depth",
        passed,
        f"section 5 keyword_hits={len(hits)}, references={len(anchors)}, {contract_reason}",
    )


def check_section_6(report: str) -> dict:
    text = section_text(report, 6)
    keywords = ["收益项", "回测", "模型", "处理", "reference", "证据"]
    hits = [keyword for keyword in keywords if keyword in text]
    anchors = CITATION_RE.findall(text)
    current_header_options = [
        "| 收益项 | 可研是否测算 | 可研金额/公式 | 现行政策/市场规则 | model_treatment | 重算方法/核验动作 | reference |",
        "| 收益项 | 可研是否测算 | 可研金额/公式 | 现行政策/市场规则 | 模型处理 | 重算方法/核验动作 | reference |",
    ]
    historical_floor_markers = [
        "### 6.1 多来源收益对照表",
        "| 收益项 | 文件是否测算 | 文件口径 | 模型处理 | reference |",
        "处理说明：",
        "### 6.3 成本项",
    ]
    missing_current = [] if any(marker in text for marker in current_header_options) and "重算方法/核验动作" in text else ["收益复核表头（model_treatment/模型处理）", "重算方法/核验动作"]
    missing_historical = [marker for marker in historical_floor_markers if marker not in text]
    contract_ok = not missing_current or not missing_historical
    passed = bool(text) and len(hits) >= 3 and len(anchors) >= 2 and contract_ok
    contract_reason = (
        "model_treatment/模型处理 contract present"
        if contract_ok
        else f"missing model_treatment/模型处理 contract markers: current={missing_current}; historical_floor={missing_historical}"
    )
    return check_result(
        "section_6_revenue_depth",
        passed,
        f"section 6 keyword_hits={len(hits)}, references={len(anchors)}, {contract_reason}",
    )


def check_section_8(report: str) -> dict:
    text = section_text(report, 8)
    keywords = ["文件全称", "文号", "发文机关", "发布时间", "链接", "来源", "收益"]
    hits = [keyword for keyword in keywords if keyword in text]
    anchors = CITATION_RE.findall(text)
    current_contract_markers = [
        "| 政策方向 | 现行规则 | 适用项目/收益项 | 文件全称及文号 | 发文机关 | 发布日期 | 官方链接 | reference |",
    ]
    historical_floor_markers = [
        "| 政策方向 | 现行规则/检索结论 | 适用项目/收益项 | 文件全称及文号 | 发文机关 | 发布时间 | 链接/来源 | 证据索引 |",
        "政策模块结论：",
    ]
    missing_current = [marker for marker in current_contract_markers if marker not in text]
    missing_historical = [marker for marker in historical_floor_markers if marker not in text]
    contract_ok = not missing_current or not missing_historical
    passed = bool(text) and len(hits) >= 5 and len(anchors) >= 2 and contract_ok
    contract_reason = (
        "official metadata contract present"
        if contract_ok
        else f"missing official metadata contract markers: current={missing_current}; historical_floor={missing_historical}"
    )
    return check_result(
        "section_8_policy_sources",
        passed,
        f"section 8 official-source keyword_hits={len(hits)}, references={len(anchors)}, {contract_reason}",
    )


def check_section_4_feasibility_timeliness(case_id: str, report: str) -> dict:
    if not is_huilai_profile(case_id, report):
        return pass_when_not_huilai("section_4_feasibility_timeliness")
    text = section_text(report, 4)
    required_markers = [
        "文件全名",
        "出具机构",
        "主题",
        "可研表述",
        "抽取结论",
        "数据类别",
        "引用年份/期间",
        "现行口径",
        "审查结论",
    ]
    required_facts = ["中国能源建设集团广东省电力设计研究院", "200MW/400MWh", "陂美站"]
    missing = missing_terms(text, required_markers + required_facts)
    passed = bool(text) and not missing
    reason = "可研时效表和核心事实 present" if passed else f"可研核心提取/时效性缺失: {missing}"
    return check_result("section_4_feasibility_timeliness", passed, reason)


def check_section_5_powerflow_depth(case_id: str, report: str) -> dict:
    if not is_huilai_profile(case_id, report):
        return pass_when_not_huilai("section_5_powerflow_depth")
    text = section_text(report, 5)
    required_terms = [
        "推荐接入方案",
        "备选方案",
        "近区新能源",
        "N-1/断面",
        "短路/稳定",
        "电能质量",
        "盘陂",
        "盘竹",
        "103%-108%",
    ]
    missing = missing_terms(text, required_terms)
    passed = bool(text) and not missing
    reason = "惠来接入/潮流/断面事实 present" if passed else f"接入系统潮流断面缺失: {missing}"
    return check_result("section_5_powerflow_depth", passed, reason)


def check_section_5_shared_facility_specificity(case_id: str, report: str) -> dict:
    if not is_huilai_profile(case_id, report):
        return pass_when_not_huilai("section_5_shared_facility_specificity")
    text = section_text(report, 5)
    required_terms = ["葵潭农场光伏", "陂美-栗源光伏", "光伏线路", "运营合同", "扣减"]
    missing = missing_terms(text, required_terms)
    passed = "### 共用升压站/外送线路影响分析" in text and not missing
    reason = "惠来近区光伏/备选光伏线路影响 present" if passed else f"共用/近区设施分析缺失: {missing}"
    return check_result("section_5_shared_facility_specificity", passed, reason)


def check_section_6_guangdong_benchmark(case_id: str, report: str) -> dict:
    if not is_huilai_profile(case_id, report):
        return pass_when_not_huilai("section_6_guangdong_benchmark")
    text = section_text(report, 6)
    required_terms = [
        "100MW/200MWh",
        "4,700",
        "二次调频 3,800",
        "容量电费 900",
        "100 元/kW",
        "200 元/kW",
        "南方",
        "5,500",
    ]
    missing = missing_terms(text, required_terms)
    passed = bool(text) and not missing
    reason = "广东 benchmark 和收益处理 present" if passed else f"广东 100MW/200MWh benchmark 缺失: {missing}"
    return check_result("section_6_guangdong_benchmark", passed, reason)


def check_section_8_policy_layering(case_id: str, report: str) -> dict:
    if not is_huilai_profile(case_id, report):
        return pass_when_not_huilai("section_8_policy_layering")
    text = section_text(report, 8)
    required_terms = [
        "南方区域调频",
        "容量电价",
        "现货",
        "建设计划",
        "广电办函",
    ]
    source_layer_terms = [
        "来源等级",
        "official_current",
        "project_file",
        "weak_benchmark",
        "pending_official",
        "本地 PDF",
        "项目文件",
        "未检索到正式文件",
        "待确认",
    ]
    missing = missing_terms(text, required_terms)
    has_source_layer = any(term in text for term in source_layer_terms)
    passed = bool(text) and not missing and has_source_layer
    reason = (
        "official/project/weak policy layering present"
        if passed
        else f"official policy layering 缺失: required_missing={missing}; source_layer={has_source_layer}"
    )
    return check_result("section_8_policy_layering", passed, reason)


def check_section_9_credit_analysis(case_id: str, report: str) -> dict:
    if not is_huilai_profile(case_id, report):
        return pass_when_not_huilai("section_9_credit_analysis")
    text = section_text(report, 9) + "\n" + section_text(report, 10)
    required_terms = ["征信结论", "蔚蓝", "远景", "担保"]
    analysis_terms = ["担保能力", "第二还款来源", "自身信用", "存量保底", "代偿", "追索", "保证"]
    missing = missing_terms(text, required_terms)
    has_analysis = any(term in text for term in analysis_terms)
    passed = bool(text) and not missing and has_analysis
    reason = "担保能力/第二还款来源分析 present" if passed else f"担保/征信分析缺失: required_missing={missing}; analysis={has_analysis}"
    return check_result("section_9_credit_analysis", passed, reason)


def check_section_10_12_actionability(case_id: str, report: str) -> dict:
    if not is_huilai_profile(case_id, report):
        return pass_when_not_huilai("section_10_12_actionability")
    text = "\n".join(section_text(report, number) for number in (10, 11, 12))
    required_terms = ["盘陂", "盘竹", "15min", "葵潭农场光伏", "AGC", "5,500", "远景", "蔚蓝"]
    missing = missing_terms(text, required_terms)
    actionability = any(term in text for term in ["租赁债权影响", "影响的判断", "期望拿到", "用途", "优先级"])
    passed = bool(text) and not missing and actionability
    reason = "Sections 10-12 inherit actionable project facts" if passed else f"10-12 actionable facts 缺失: {missing}; actionability={actionability}"
    return check_result("section_10_12_actionability", passed, reason)


def check_section_12(report: str) -> dict:
    text = f"{section_heading(report, 12)}\n{section_text(report, 12)}"
    passed = bool(text) and ("QA" in text or "访谈" in text or "追问" in text)
    reason = "project QA section present" if passed else "project QA section missing"
    return check_result("section_12_project_qa", passed, reason)


def check_reference_anchors(report: str) -> dict:
    cited = set(CITATION_RE.findall(report))
    defined = set(HEADING_RE.findall(report))
    missing = sorted(cited - defined)
    passed = bool(cited) and not missing
    reason = f"{len(cited)} citations resolve" if passed else f"missing anchors: {missing}"
    return check_result("reference_anchors", passed, reason)


def evaluate_case(case_id: str, report_path: Path, status_path: Optional[Path]) -> dict:
    if not report_path.exists():
        checks = [check_result("report_exists", False, f"report missing: {report_path}")]
        return {"case_id": case_id, "status": "failed", "checks": checks}

    report = report_path.read_text(encoding="utf-8")
    checks = [
        check_result("report_exists", True, f"report exists: {report_path}"),
        check_ocr_execution(status_path),
        check_floor_section_shape(report),
        check_ocr_spam_gate(report),
        check_core_sections(report),
    ]
    if "报告版本：lease_report_fusion.v2" in report:
        checks.append(check_business_readability(report))
    checks.extend([
        check_section_5(report),
        check_section_4_feasibility_timeliness(case_id, report),
        check_section_5_powerflow_depth(case_id, report),
        check_section_5_shared_facility_specificity(case_id, report),
        check_section_6(report),
        check_section_6_guangdong_benchmark(case_id, report),
        check_section_8(report),
        check_section_8_policy_layering(case_id, report),
        check_section_9_credit_analysis(case_id, report),
        check_section_10_12_actionability(case_id, report),
        check_section_12(report),
        check_reference_anchors(report),
    ])
    status = "failed" if any(check["status"] == "failed" for check in checks) else "passed"
    return {"case_id": case_id, "status": status, "checks": checks}


def main() -> int:
    parser = argparse.ArgumentParser(description="Run lease-project-scan golden report quality gates.")
    parser.add_argument("--case", action="append", type=parse_mapping, required=True)
    parser.add_argument("--status", action="append", type=parse_mapping, default=[])
    parser.add_argument("--print-json", action="store_true")
    args = parser.parse_args()

    statuses = {case_id: path for case_id, path in args.status}
    cases = [
        evaluate_case(case_id, report_path, statuses.get(case_id))
        for case_id, report_path in args.case
    ]
    payload = {
        "status": "failed" if any(case["status"] == "failed" for case in cases) else "passed",
        "cases": cases,
    }

    if args.print_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        for case in cases:
            print(f"{case['case_id']}: {case['status']}")
            for check in case["checks"]:
                print(f"  {check['status']} {check['check_id']}: {check['reason']}")

    return 1 if payload["status"] == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
