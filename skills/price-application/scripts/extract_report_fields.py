#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

import yaml
from openpyxl import load_workbook
from openpyxl.utils import get_column_letter

from profile_definitions import MANUAL_FIELDS, OPTIONAL_OVERRIDES, missing_manual_fields

WORD_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def clean_text(value: object) -> str:
    if value is None:
        return ""
    text = str(value).replace("\xa0", " ").replace("\u3000", " ")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def text_compact(value: object) -> str:
    return re.sub(r"\s+", "", clean_text(value))


def format_percent_from_decimal(value: object, digits: int = 2) -> str:
    decimal_value = Decimal(str(value)) * Decimal("100")
    quantized = decimal_value.quantize(Decimal("1." + ("0" * digits)), rounding=ROUND_HALF_UP)
    return f"{quantized}%"


def normalize_percent(value: object, digits: int = 2) -> str:
    text = clean_text(value)
    if not text:
        return ""
    if "%" in text:
        match = re.search(r"(\d+(?:\.\d+)?)%", text)
        if not match:
            raise ValueError(f"Unable to normalize percent value: {text}")
        decimal_value = Decimal(match.group(1)).quantize(
            Decimal("1." + ("0" * digits)),
            rounding=ROUND_HALF_UP,
        )
        return f"{decimal_value}%"
    return format_percent_from_decimal(value, digits=digits)


def format_wan_amount(value: object, digits: int = 2, with_comma: bool = False) -> str:
    decimal_value = Decimal(str(value)).quantize(
        Decimal("1." + ("0" * digits)),
        rounding=ROUND_HALF_UP,
    )
    if with_comma:
        number = f"{decimal_value:,.{digits}f}"
    else:
        number = f"{decimal_value:.{digits}f}" if digits else f"{decimal_value:.0f}"
    if digits == 0:
        number = number.split(".")[0]
    return f"{number}万元"


def format_yuan_to_wan_amount(value: object, digits: int = 2, with_comma: bool = False) -> str:
    decimal_value = (Decimal(str(value)) / Decimal("10000")).quantize(
        Decimal("1." + ("0" * digits)),
        rounding=ROUND_HALF_UP,
    )
    if with_comma:
        number = f"{decimal_value:,.{digits}f}"
    else:
        number = f"{decimal_value:.{digits}f}" if digits else f"{decimal_value:.0f}"
    if digits == 0:
        number = number.split(".")[0]
    return f"{number}万元"


def compact_wan_value(amount_text: str) -> str:
    match = re.search(r"([\d,]+(?:\.\d+)?)", amount_text)
    if not match:
        raise ValueError(f"Unable to compact amount text: {amount_text}")
    amount = Decimal(match.group(1).replace(",", ""))
    if amount == amount.to_integral():
        return f"{int(amount)}万元"
    rendered = f"{amount:.2f}".rstrip("0").rstrip(".")
    return f"{rendered}万元"


def sum_capacities_mw(text: str) -> str:
    capacities = [Decimal(match) for match in re.findall(r"(\d+(?:\.\d+)?)MW", text)]
    if not capacities:
        return ""
    total = sum(capacities)
    return f"{total.quantize(Decimal('1.00'), rounding=ROUND_HALF_UP)}"


def extract_tax_xirr(text: str) -> str:
    match = re.search(r"税后(?:XIRR)?[^\d]{0,10}(\d+(?:\.\d+)?)%", text)
    if not match:
        raise ValueError(f"Unable to extract tax-after XIRR from: {text[:120]}")
    return f"{match.group(1)}%"


def split_numbered_items(text: str) -> list[str]:
    source = clean_text(text)
    if not source:
        return []
    items = []
    current = []
    for line in source.splitlines():
        stripped = line.strip(" \t•")
        if re.match(r"^(?:\d+[、.]|（\d+）)", stripped):
            if current:
                items.append(" ".join(current).strip())
            current = [stripped]
        elif stripped:
            current.append(stripped)
    if current:
        items.append(" ".join(current).strip())
    return items if items else [source]


def load_metadata(metadata_path: Path | None) -> dict:
    if metadata_path is None:
        return {}
    loaded = yaml.safe_load(metadata_path.read_text()) or {}
    if not isinstance(loaded, dict):
        raise ValueError("Metadata file must parse to a dictionary.")
    if isinstance(loaded.get("supplemental_fields"), dict):
        merged = dict(loaded["supplemental_fields"])
        for key, value in loaded.items():
            if key != "supplemental_fields":
                merged.setdefault(key, value)
        loaded = merged
    return {key: value for key, value in loaded.items()}


def extract_labeled_value(text: str, label: str) -> str:
    pattern = rf"{re.escape(label)}[：:]\s*(.+)"
    match = re.search(pattern, clean_text(text))
    return clean_text(match.group(1)) if match else ""


def remove_prefix(text: str, prefix: str) -> str:
    cleaned = clean_text(text)
    if cleaned.startswith(prefix):
        return clean_text(cleaned[len(prefix) :])
    return cleaned


def workbook_cell(workbook, sheet_name: str, cell: str) -> str:
    return clean_text(workbook[sheet_name][cell].value)


def add_xlsx_evidence(bucket: dict, field: str, sheet: str, cell: str, snippet: str) -> None:
    bucket.setdefault(field, []).append(
        {
            "source_type": "xlsx",
            "sheet": sheet,
            "cell": cell,
            "snippet": clean_text(snippet),
        }
    )


def add_docx_evidence(bucket: dict, field: str, paragraph_index: int, snippet: str) -> None:
    bucket.setdefault(field, []).append(
        {
            "source_type": "docx",
            "paragraph_index": paragraph_index,
            "snippet": clean_text(snippet),
        }
    )


def parse_docx_paragraphs(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    paragraphs = []
    for paragraph in root.findall(".//w:p", WORD_NS):
        text = "".join(node.text for node in paragraph.findall(".//w:t", WORD_NS) if node.text)
        cleaned = clean_text(text)
        if cleaned:
            paragraphs.append(cleaned)
    return paragraphs


def find_paragraph(paragraphs: list[str], keyword: str) -> tuple[int, str]:
    for index, paragraph in enumerate(paragraphs):
        if keyword in paragraph:
            return index, paragraph
    raise ValueError(f"Unable to locate paragraph containing: {keyword}")


def is_placeholder_text(value: object) -> bool:
    text = clean_text(value)
    if not text:
        return True
    normalized = text_compact(text)
    placeholder_tokens = {
        "xx",
        "xxxx",
        "xxx项目",
        "项目名称：",
        "承租人名称：",
        "担保人：",
        "租赁额度：",
        "租赁期限：",
        "公司名称：",
        "企业名称",
        "承租人",
        "担保人",
        "epc总包方",
    }
    lowered = normalized.lower()
    if lowered in placeholder_tokens:
        return True
    if re.fullmatch(r"x+项目.*", lowered):
        return True
    return False


def field_has_content(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(clean_text(value)) and not is_placeholder_text(value)
    if isinstance(value, dict):
        return any(field_has_content(item) for item in value.values())
    if isinstance(value, list):
        return any(field_has_content(item) for item in value)
    return True


def build_report_missing_fields(result: dict, required_fields: list[str]) -> list[dict]:
    missing = []
    for field in required_fields:
        if field_has_content(result.get(field)):
            continue
        missing.append(
            {
                "name": field,
                "source": "report",
                "message": f"Unable to extract report-backed field '{field}' from the DD report.",
            }
        )
    return missing


def finalize_result(result: dict, required_fields: list[str], supplemental_fields: dict) -> dict:
    result["supplemental_fields"] = supplemental_fields
    result["missing_fields"] = build_report_missing_fields(result, required_fields) + missing_manual_fields(
        supplemental_fields
    )
    return result


def first_meaningful_row_value(
    workbook,
    sheet_name: str,
    row_number: int,
    start_col: int = 2,
    end_col: int = 8,
    excluded_values: set[str] | None = None,
) -> tuple[str, str]:
    excluded = {text_compact(item) for item in (excluded_values or set())}
    worksheet = workbook[sheet_name]
    for column in range(start_col, end_col + 1):
        cell = worksheet.cell(row=row_number, column=column)
        text = clean_text(cell.value)
        if not text:
            continue
        if text_compact(text) in excluded:
            continue
        if is_placeholder_text(text):
            continue
        return text, cell.coordinate
    return "", f"{get_column_letter(start_col)}{row_number}:{get_column_letter(end_col)}{row_number}"


def extract_guiyang_xlsx(report_path: Path, supplemental_fields: dict) -> dict:
    workbook = load_workbook(report_path, data_only=True, read_only=True)
    sheet_names = set(workbook.sheetnames)
    required_sheets = {"1.项目概况", "13.意见汇总", "8.屋顶业主方情况（适用分布式）"}
    if not required_sheets.issubset(sheet_names):
        missing = sorted(required_sheets - sheet_names)
        raise ValueError(f"Workbook does not match guiyang profile. Missing sheets: {', '.join(missing)}")

    evidence: dict[str, list[dict]] = {}

    lessee = workbook_cell(workbook, "1.项目概况", "B2")
    add_xlsx_evidence(evidence, "lessee", "1.项目概况", "B2", lessee)

    lease_amount_wan = workbook_cell(workbook, "1.项目概况", "B4")
    add_xlsx_evidence(evidence, "lease_amount", "1.项目概况", "B4", lease_amount_wan)
    lease_term = workbook_cell(workbook, "1.项目概况", "B5")
    add_xlsx_evidence(evidence, "lease_term", "1.项目概况", "B5", lease_term)

    annual_rate = format_percent_from_decimal(workbook["1.项目概况"]["E5"].value)
    add_xlsx_evidence(evidence, "annual_rate", "1.项目概况", "E5", workbook["1.项目概况"]["E5"].value)

    prepayment_ratio = format_percent_from_decimal(workbook["1.项目概况"]["E6"].value, digits=0)
    add_xlsx_evidence(evidence, "prepayment", "1.项目概况", "B6", workbook["1.项目概况"]["B6"].value)
    prepayment = format_wan_amount(workbook["1.项目概况"]["B6"].value, digits=0, with_comma=False)
    prepayment_formal = format_wan_amount(workbook["1.项目概况"]["B6"].value, with_comma=True)

    residual_value = format_wan_amount(workbook["1.项目概况"]["B16"].value, with_comma=True)
    residual_value_formal = format_wan_amount(workbook["1.项目概况"]["B16"].value, with_comma=False)
    add_xlsx_evidence(evidence, "residual_value", "1.项目概况", "B16", workbook["1.项目概况"]["B16"].value)

    xirr_text = workbook_cell(workbook, "1.项目概况", "B9")
    tax_xirr = extract_tax_xirr(xirr_text)
    add_xlsx_evidence(evidence, "tax_xirr", "1.项目概况", "B9", xirr_text)

    funds_use = workbook_cell(workbook, "1.项目概况", "B10")
    add_xlsx_evidence(evidence, "funds_use", "1.项目概况", "B10", funds_use)

    capacity_total = sum_capacities_mw(funds_use)
    if not capacity_total:
        raise ValueError("Unable to derive total project capacity from the workbook funds-use field.")

    epc = workbook_cell(workbook, "5.EPC(如需介绍）", "B2")
    add_xlsx_evidence(evidence, "epc", "5.EPC(如需介绍）", "B2", epc)

    rooftop_use_side = workbook_cell(workbook, "8.屋顶业主方情况（适用分布式）", "B2")
    add_xlsx_evidence(
        evidence,
        "counterparties",
        "8.屋顶业主方情况（适用分布式）",
        "B2",
        rooftop_use_side,
    )

    guarantee_measures = split_numbered_items(workbook_cell(workbook, "1.项目概况", "B18"))
    add_xlsx_evidence(evidence, "guarantee_measures", "1.项目概况", "B18", workbook_cell(workbook, "1.项目概况", "B18"))

    highlight_source = workbook_cell(workbook, "13.意见汇总", "C10")
    highlights = split_numbered_items(highlight_source)
    add_xlsx_evidence(evidence, "highlights", "13.意见汇总", "C10", highlight_source)

    conclusion = workbook_cell(workbook, "13.意见汇总", "B12")
    add_xlsx_evidence(evidence, "conclusion", "13.意见汇总", "B12", conclusion)

    lessee_summary = workbook_cell(workbook, "6.项目情况", "B13")
    add_xlsx_evidence(evidence, "counterparties", "6.项目情况", "B13", lessee_summary)

    epc_summary = workbook_cell(workbook, "5.EPC(如需介绍）", "B4")
    add_xlsx_evidence(evidence, "counterparties", "5.EPC(如需介绍）", "B4", epc_summary)

    rooftop_summary = workbook_cell(workbook, "8.屋顶业主方情况（适用分布式）", "B5")
    add_xlsx_evidence(evidence, "counterparties", "8.屋顶业主方情况（适用分布式）", "B5", rooftop_summary)

    guarantor_personal = workbook_cell(workbook, "7.担保人（实际控制人）", "B5")
    guarantor_company = workbook_cell(workbook, "7.担保人（实际控制人）", "B6")
    add_xlsx_evidence(evidence, "counterparties", "7.担保人（实际控制人）", "B5", guarantor_personal)
    add_xlsx_evidence(evidence, "counterparties", "7.担保人（实际控制人）", "B6", guarantor_company)

    project_name = f"{lessee}{capacity_total}MWp工商业分布式光伏设备直租项目"
    project_name_bracket = f"{lessee}{capacity_total}MW工商业分布式光伏设备直租项目"
    lease_amount = format_wan_amount(lease_amount_wan, digits=0, with_comma=False)
    lease_amount_formal = format_wan_amount(lease_amount_wan, digits=2, with_comma=True)

    result = {
        "project_profile": "guiyang-pv-xlsx",
        "report_format": "xlsx",
        "source_report": str(report_path),
        "project_name": project_name,
        "project_name_bracket": project_name_bracket,
        "lessee": lessee,
        "epc": epc,
        "roof_owner": rooftop_use_side,
        "use_side": rooftop_use_side,
        "lease_asset": "光伏电站设备",
        "lease_amount": lease_amount,
        "lease_amount_formal": lease_amount_formal,
        "lease_term": lease_term,
        "annual_rate": annual_rate,
        "prepayment": prepayment,
        "prepayment_formal": prepayment_formal,
        "prepayment_ratio": prepayment_ratio,
        "residual_value": residual_value,
        "residual_value_formal": residual_value_formal,
        "tax_xirr": tax_xirr,
        "funds_use": funds_use,
        "payment_method_display": "按季度指定本金还款",
        "highlights": highlights,
        "counterparties": {
            "lessee": lessee_summary,
            "epc": epc_summary,
            "use_side": rooftop_summary,
            "guarantor_company": guarantor_company,
            "guarantor_personal": guarantor_personal,
        },
        "guarantee_measures": guarantee_measures,
        "conclusion": conclusion,
        "evidence": evidence,
    }
    return finalize_result(
        result,
        [
            "project_profile",
            "report_format",
            "project_name",
            "lessee",
            "epc",
            "lease_amount",
            "lease_term",
            "annual_rate",
            "prepayment",
            "residual_value",
            "tax_xirr",
            "funds_use",
            "highlights",
            "counterparties",
            "guarantee_measures",
            "conclusion",
            "evidence",
        ],
        supplemental_fields,
    )


def extract_huilai_docx(report_path: Path, supplemental_fields: dict) -> dict:
    paragraphs = parse_docx_paragraphs(report_path)
    combined = "\n".join(paragraphs)
    if "蔚能（惠来）储能科技有限公司" not in combined or "惠来200MW/400MWh" not in combined:
        raise ValueError("DOCX does not match the huilai-storage profile.")

    evidence: dict[str, list[dict]] = {}

    project_name_match = re.search(
        r"业务名称[：:]?\s*([\s\S]*?蔚能（惠来）储能科技有限公司惠来200MW/400MWh[^\n]*?项目)",
        combined,
    )
    project_name = clean_text(project_name_match.group(1)) if project_name_match else ""
    if not project_name:
        project_name = "蔚能（惠来）储能科技有限公司惠来200MW/400MWh不超过3.45亿元集中共享储能电站直租项目"
    project_name_bracket = project_name

    lessee_match = re.search(r"客户名称[：:]?\s*([\s\S]*?蔚能（惠来）储能科技有限公司)", combined)
    lessee = clean_text(lessee_match.group(1)) if lessee_match else "蔚能（惠来）储能科技有限公司"

    intro_index, intro_paragraph = find_paragraph(paragraphs, "交易金额为34,500.00万元")
    add_docx_evidence(evidence, "project_name", intro_index, intro_paragraph)
    add_docx_evidence(evidence, "lessee", intro_index, intro_paragraph)
    add_docx_evidence(evidence, "lease_amount", intro_index, intro_paragraph)
    add_docx_evidence(evidence, "lease_term", intro_index, intro_paragraph)
    add_docx_evidence(evidence, "annual_rate", intro_index, intro_paragraph)
    add_docx_evidence(evidence, "prepayment", intro_index, intro_paragraph)
    add_docx_evidence(evidence, "residual_value", intro_index, intro_paragraph)
    add_docx_evidence(evidence, "tax_xirr", intro_index, intro_paragraph)

    lease_amount_match = re.search(r"交易金额为([\d,\.]+万元)", intro_paragraph)
    lease_term_match = re.search(r"租赁期限为(\d+年)", intro_paragraph)
    annual_rate_match = re.search(r"固定利率(\d+(?:\.\d+)?)%", intro_paragraph)
    prepayment_match = re.search(r"保证金([\d,\.]+万元)", intro_paragraph)
    residual_match = re.search(r"资产余值([\d,\.]+元)", intro_paragraph)
    tax_xirr = extract_tax_xirr(intro_paragraph)

    guarantee_intro_index, guarantee_intro = find_paragraph(paragraphs, "增信措施：")
    guarantee_measures = []
    for paragraph in paragraphs[guarantee_intro_index + 1 :]:
        if "资金用途：" in paragraph:
            break
        if paragraph:
            guarantee_measures.append(paragraph.strip("• "))
    add_docx_evidence(
        evidence,
        "guarantee_measures",
        guarantee_intro_index,
        "\n".join(guarantee_measures),
    )

    funds_index, funds_use = find_paragraph(paragraphs, "用于支付蔚能（惠来）储能科技有限公司惠来200MW/400MWh集中共享储能电站示范项目设备款")
    add_docx_evidence(evidence, "funds_use", funds_index, funds_use)

    highlight_keys = [
        "独立储能手续复杂、审核层级高，本项目合规性文件已取得",
        "运维方承诺保底收益",
        "长度仅约0.5km",
        "惠来县336万千瓦的海上风电",
        "全球唯一同时在风电和储能领域位列 S&P Global 2025 Tier 1",
    ]
    highlights = []
    for key in highlight_keys:
        try:
            index, paragraph = find_paragraph(paragraphs, key)
        except ValueError:
            continue
        highlights.append(paragraph)
        add_docx_evidence(evidence, "highlights", index, paragraph)

    lessee_index, lessee_summary = find_paragraph(paragraphs, "承租人于2023年2月13日成立")
    guarantor_index, guarantor_summary = find_paragraph(paragraphs, "蔚蓝（揭阳）储能科技有限公司成立于2023-01-16")
    epc_index, epc_summary = find_paragraph(paragraphs, "广州市哲明惠科技有限责任公司成立于2016年08月08日，注册资金为5000万元")
    operator_index, operator_summary = find_paragraph(paragraphs, "全球唯一同时在风电和储能领域位列 S&P Global 2025 Tier 1")
    add_docx_evidence(evidence, "counterparties", lessee_index, lessee_summary)
    add_docx_evidence(evidence, "counterparties", guarantor_index, guarantor_summary)
    add_docx_evidence(evidence, "counterparties", epc_index, epc_summary)
    add_docx_evidence(evidence, "counterparties", operator_index, operator_summary)

    epc_name = "广州市哲明惠科技有限责任公司"
    add_docx_evidence(evidence, "epc", epc_index, epc_summary)

    conclusion_index, conclusion = find_paragraph(paragraphs, "我部同意将此项目上报风险管理部审查并建议提交项目评审委员会审议")
    add_docx_evidence(evidence, "conclusion", conclusion_index, conclusion)

    result = {
        "project_profile": "huilai-storage-docx",
        "report_format": "docx",
        "source_report": str(report_path),
        "project_name": project_name,
        "project_name_bracket": project_name_bracket,
        "lessee": lessee,
        "epc": epc_name,
        "guarantor": "蔚蓝（揭阳）储能科技有限公司",
        "operator": "远景能源有限公司",
        "lease_asset": "蔚能（惠来）储能科技有限公司惠来200MW/400MWh集中共享储能电站示范项目储能电站设备一批",
        "lease_amount": "3.45亿元" if lease_amount_match else "",
        "lease_amount_formal": lease_amount_match.group(1) if lease_amount_match else "",
        "lease_term": lease_term_match.group(1) if lease_term_match else "",
        "annual_rate": f"{annual_rate_match.group(1)}%" if annual_rate_match else "",
        "prepayment": compact_wan_value(prepayment_match.group(1)) if prepayment_match else "",
        "prepayment_formal": prepayment_match.group(1) if prepayment_match else "",
        "prepayment_ratio": "6%",
        "residual_value": "1.00万元" if residual_match else "",
        "residual_value_formal": "1.00万元" if residual_match else "",
        "tax_xirr": tax_xirr,
        "funds_use": funds_use,
        "payment_method_display": "按季度指定本金还款",
        "highlights": highlights,
        "counterparties": {
            "lessee": lessee_summary,
            "epc": epc_summary,
            "guarantor": guarantor_summary,
            "operator": operator_summary,
        },
        "guarantee_measures": guarantee_measures,
        "conclusion": conclusion,
        "evidence": evidence,
    }
    return finalize_result(
        result,
        [
            "project_profile",
            "report_format",
            "project_name",
            "lessee",
            "epc",
            "lease_amount",
            "lease_term",
            "annual_rate",
            "prepayment",
            "residual_value",
            "tax_xirr",
            "funds_use",
            "highlights",
            "counterparties",
            "guarantee_measures",
            "conclusion",
            "evidence",
        ],
        supplemental_fields,
    )


def extract_storage_workbook_xlsx(report_path: Path, supplemental_fields: dict) -> dict:
    workbook = load_workbook(report_path, data_only=True, read_only=False)
    sheet_names = set(workbook.sheetnames)
    required_sheets = {"说明", "1.项目概况", "4.租金计划表", "8.用电业主方情况", "11.意见汇总"}
    if not required_sheets.issubset(sheet_names):
        missing = sorted(required_sheets - sheet_names)
        raise ValueError(f"Workbook does not match storage-workbook profile. Missing sheets: {', '.join(missing)}")

    description_text = workbook_cell(workbook, "说明", "A2")
    if "储能项目" not in description_text:
        raise ValueError("Workbook does not match storage-workbook profile.")

    evidence: dict[str, list[dict]] = {}

    cover_title = workbook_cell(workbook, "封面及目录", "A1")
    cover_summary = workbook_cell(workbook, "封面及目录", "A2")
    project_name = extract_labeled_value(cover_summary, "项目名称") or clean_text(
        cover_title.replace("横琴华通金融租赁有限公司", "").replace("尽职调查报告", "").strip()
    )
    if project_name:
        add_xlsx_evidence(evidence, "project_name", "封面及目录", "A2", cover_summary)

    project_name_bracket = project_name

    lessee = workbook_cell(workbook, "1.项目概况", "B2") or extract_labeled_value(cover_summary, "承租人名称")
    if lessee:
        add_xlsx_evidence(evidence, "lessee", "1.项目概况", "B2", lessee)

    guarantor = workbook_cell(workbook, "1.项目概况", "B3") or extract_labeled_value(cover_summary, "担保人")
    if guarantor:
        add_xlsx_evidence(evidence, "counterparties", "1.项目概况", "B3", guarantor)

    use_side = workbook_cell(workbook, "8.用电业主方情况", "B2")
    if use_side:
        add_xlsx_evidence(evidence, "counterparties", "8.用电业主方情况", "B2", use_side)

    epc = workbook_cell(workbook, "5.EPC(如需介绍）", "B2")
    if epc:
        add_xlsx_evidence(evidence, "epc", "5.EPC(如需介绍）", "B2", epc)
        add_xlsx_evidence(evidence, "counterparties", "5.EPC(如需介绍）", "B2", epc)

    lease_amount_raw = workbook["4.租金计划表"]["E2"].value
    lease_term = clean_text(workbook["4.租金计划表"]["G2"].value)
    annual_rate = normalize_percent(workbook["4.租金计划表"]["I2"].value)
    prepayment_raw = workbook["4.租金计划表"]["G3"].value
    residual_value_raw = workbook["4.租金计划表"]["K3"].value
    tax_xirr_raw = workbook["4.租金计划表"]["J54"].value or workbook["1.项目概况"]["C28"].value

    add_xlsx_evidence(evidence, "lease_amount", "4.租金计划表", "E2", lease_amount_raw)
    add_xlsx_evidence(evidence, "lease_term", "4.租金计划表", "G2", lease_term)
    add_xlsx_evidence(evidence, "annual_rate", "4.租金计划表", "I2", workbook["4.租金计划表"]["I2"].value)
    add_xlsx_evidence(evidence, "prepayment", "4.租金计划表", "G3", prepayment_raw)
    add_xlsx_evidence(evidence, "residual_value", "4.租金计划表", "K3", residual_value_raw)
    add_xlsx_evidence(
        evidence,
        "tax_xirr",
        "4.租金计划表" if workbook["4.租金计划表"]["J54"].value else "1.项目概况",
        "J54" if workbook["4.租金计划表"]["J54"].value else "C28",
        tax_xirr_raw,
    )

    lease_amount = format_yuan_to_wan_amount(lease_amount_raw, digits=0, with_comma=False)
    lease_amount_formal = format_yuan_to_wan_amount(lease_amount_raw, digits=2, with_comma=True)
    prepayment = format_yuan_to_wan_amount(prepayment_raw, digits=2, with_comma=False)
    prepayment_formal = format_yuan_to_wan_amount(prepayment_raw, digits=2, with_comma=True)
    residual_value = format_yuan_to_wan_amount(residual_value_raw, digits=2, with_comma=False)
    residual_value_formal = format_yuan_to_wan_amount(residual_value_raw, digits=2, with_comma=True)
    prepayment_ratio = format_percent_from_decimal(Decimal(str(prepayment_raw)) / Decimal(str(lease_amount_raw)), digits=0)
    tax_xirr = extract_tax_xirr(tax_xirr_raw) if "税后" in clean_text(tax_xirr_raw) else normalize_percent(tax_xirr_raw)

    payment_method_display = workbook_cell(workbook, "1.项目概况", "B8")
    if payment_method_display:
        add_xlsx_evidence(evidence, "payment_method_display", "1.项目概况", "B8", payment_method_display)

    funds_use = workbook_cell(workbook, "1.项目概况", "B10")
    if funds_use:
        add_xlsx_evidence(evidence, "funds_use", "1.项目概况", "B10", funds_use)

    lease_asset = workbook_cell(workbook, "1.项目概况", "B14")
    if lease_asset:
        add_xlsx_evidence(evidence, "lease_asset", "1.项目概况", "B14", lease_asset)

    guarantee_source = workbook_cell(workbook, "1.项目概况", "B18")
    guarantee_measures = split_numbered_items(guarantee_source)
    if guarantee_source:
        add_xlsx_evidence(evidence, "guarantee_measures", "1.项目概况", "B18", guarantee_source)

    highlight_source = workbook_cell(workbook, "11.意见汇总", "C10")
    highlights = split_numbered_items(highlight_source)
    if highlight_source:
        add_xlsx_evidence(evidence, "highlights", "11.意见汇总", "C10", highlight_source)

    conclusion = workbook_cell(workbook, "11.意见汇总", "B12") or workbook_cell(workbook, "11.意见汇总", "C12")
    if conclusion:
        add_xlsx_evidence(evidence, "conclusion", "11.意见汇总", "B12", conclusion)

    pricing_assessment = workbook_cell(workbook, "1.项目概况", "F9")
    if pricing_assessment:
        add_xlsx_evidence(evidence, "pricing_assessment", "1.项目概况", "F9", pricing_assessment)

    lessee_summary_parts = [
        f"承租人成立于{remove_prefix(workbook_cell(workbook, '6.项目情况', 'B4'), '').replace(' 至 无固定期限', '')}，注册资本{workbook_cell(workbook, '6.项目情况', 'B3')}，注册地址位于{workbook_cell(workbook, '6.项目情况', 'B5')}，由{workbook_cell(workbook, '6.项目情况', 'B6')}。",
        f"工商公示信息查询显示{remove_prefix(workbook_cell(workbook, '6.项目情况', 'B7'), '工商公示信息查询情况：')}。",
        f"{remove_prefix(workbook_cell(workbook, '6.项目情况', 'B8'), '中国裁判文书、执行信息网等重大涉诉案件情况：')}。",
        f"{remove_prefix(workbook_cell(workbook, '6.项目情况', 'B9'), '企业预警信息情况：')}。",
        f"{remove_prefix(workbook_cell(workbook, '6.项目情况', 'B11'), '经查询')}。",
        f"{remove_prefix(workbook_cell(workbook, '6.项目情况', 'B13'), '经查询')}。",
    ]
    lessee_summary = " ".join(part for part in lessee_summary_parts if clean_text(part).strip("。"))
    if lessee_summary:
        add_xlsx_evidence(evidence, "counterparties", "6.项目情况", "B3:B13", lessee_summary)

    epc_summary = " ".join(
        part
        for part in [
            workbook_cell(workbook, "5.EPC(如需介绍）", "B4"),
            f"资质方面：{workbook_cell(workbook, '5.EPC(如需介绍）', 'B5').replace(chr(10), '；')}。",
            f"历史业绩方面：{workbook_cell(workbook, '5.EPC(如需介绍）', 'B6').replace(chr(10), '；')}。",
            f"合作情况：{workbook_cell(workbook, '5.EPC(如需介绍）', 'B9')}",
        ]
        if part and not part.endswith("：")
    )
    if epc_summary:
        add_xlsx_evidence(evidence, "counterparties", "5.EPC(如需介绍）", "B4:B9", epc_summary)

    use_side_company_intro = workbook_cell(workbook, "8.用电业主方情况", "B4")
    use_side_summary_parts = [
        use_side_company_intro,
        f"租赁期限为{workbook_cell(workbook, '8.用电业主方情况', 'B6')}，土地情况为{workbook_cell(workbook, '8.用电业主方情况', 'B7')}，收益分享模式为{workbook_cell(workbook, '8.用电业主方情况', 'B9')}。",
        f"最近一年电费及电量情况：{workbook_cell(workbook, '8.用电业主方情况', 'B10')}",
        workbook_cell(workbook, "8.用电业主方情况", "B11"),
        f"重大涉诉情况：{workbook_cell(workbook, '8.用电业主方情况', 'C13')}",
        f"预警信息情况：{workbook_cell(workbook, '8.用电业主方情况', 'C14')}",
        f"媒体负面披露情况：{workbook_cell(workbook, '8.用电业主方情况', 'C15')}",
    ]
    use_side_summary = " ".join(part for part in use_side_summary_parts if part)
    if use_side_summary:
        add_xlsx_evidence(evidence, "counterparties", "8.用电业主方情况", "B4:C14", use_side_summary)

    guarantor_summary_parts = [
        workbook_cell(workbook, "7.担保人（实际控制人）", "B4"),
        workbook_cell(workbook, "7.担保人（实际控制人）", "B5"),
        workbook_cell(workbook, "7.担保人（实际控制人）", "B7"),
        workbook_cell(workbook, "7.担保人（实际控制人）", "B9"),
        f"征信情况：{workbook_cell(workbook, '7.担保人（实际控制人）', 'B10')}",
        f"企业预警情况：{workbook_cell(workbook, '7.担保人（实际控制人）', 'B12')}",
        f"诉讼情况：{workbook_cell(workbook, '7.担保人（实际控制人）', 'B13')}",
    ]
    guarantor_summary = " ".join(part for part in guarantor_summary_parts if part)
    if guarantor_summary:
        add_xlsx_evidence(evidence, "counterparties", "7.担保人（实际控制人）", "B4:B13", guarantor_summary)

    counterparties = {
        "lessee_name": lessee,
        "epc_name": epc,
        "use_side_name": use_side,
        "guarantor_name": guarantor,
        "lessee_summary": lessee_summary,
        "epc_summary": epc_summary,
        "use_side_summary": use_side_summary,
        "guarantor_summary": guarantor_summary,
    }

    result = {
        "project_profile": "storage-workbook-xlsx",
        "report_format": "xlsx",
        "source_report": str(report_path),
        "project_name": project_name,
        "project_name_bracket": project_name_bracket,
        "lessee": lessee,
        "epc": epc,
        "guarantor": guarantor,
        "use_side": use_side,
        "lease_asset": lease_asset or "储能电站设备",
        "lease_amount": lease_amount,
        "lease_amount_formal": lease_amount_formal,
        "lease_term": lease_term,
        "annual_rate": annual_rate,
        "prepayment": prepayment,
        "prepayment_formal": prepayment_formal,
        "prepayment_ratio": prepayment_ratio,
        "residual_value": residual_value,
        "residual_value_formal": residual_value_formal,
        "tax_xirr": tax_xirr,
        "funds_use": funds_use,
        "payment_method_display": payment_method_display or "按季度不规则还款",
        "pricing_assessment": pricing_assessment,
        "highlights": highlights,
        "counterparties": counterparties,
        "guarantee_measures": guarantee_measures,
        "conclusion": conclusion,
        "evidence": evidence,
    }
    return finalize_result(
        result,
        [
            "project_profile",
            "report_format",
            "project_name",
            "lessee",
            "epc",
            "lease_amount",
            "lease_term",
            "annual_rate",
            "prepayment",
            "residual_value",
            "tax_xirr",
            "funds_use",
            "highlights",
            "counterparties",
            "guarantee_measures",
            "conclusion",
            "evidence",
        ],
        supplemental_fields,
    )


def detect_and_extract(report_path: Path, supplemental_fields: dict) -> dict:
    suffix = report_path.suffix.lower()
    if suffix == ".xlsx":
        workbook = load_workbook(report_path, data_only=True, read_only=False)
        sheet_names = set(workbook.sheetnames)
        if {"1.项目概况", "13.意见汇总", "8.屋顶业主方情况（适用分布式）"}.issubset(sheet_names):
            return extract_guiyang_xlsx(report_path, supplemental_fields)
        if {"说明", "1.项目概况", "4.租金计划表", "8.用电业主方情况", "11.意见汇总"}.issubset(sheet_names):
            description_text = workbook_cell(workbook, "说明", "A2")
            if "储能项目" in description_text:
                return extract_storage_workbook_xlsx(report_path, supplemental_fields)
        raise ValueError("XLSX report family is not implemented for this workbook.")
    if suffix == ".docx":
        return extract_huilai_docx(report_path, supplemental_fields)
    raise ValueError(f"Unsupported report format '{suffix}'. Only .xlsx and .docx are supported.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract fields from supported DD report families.")
    parser.add_argument("--report", required=True, help="Absolute path to the source report.")
    parser.add_argument("--metadata", help="Optional JSON or YAML file with supplemental fields.")
    parser.add_argument("--pretty", action="store_true", help="Pretty-print the JSON output.")
    args = parser.parse_args()

    report_path = Path(args.report).expanduser().resolve()
    if not report_path.exists():
        print(f"[ERROR] Report not found: {report_path}", file=sys.stderr)
        return 1

    metadata_path = Path(args.metadata).expanduser().resolve() if args.metadata else None
    if metadata_path and not metadata_path.exists():
        print(f"[ERROR] Metadata file not found: {metadata_path}", file=sys.stderr)
        return 1

    try:
        supplemental_fields = load_metadata(metadata_path)
        for field in MANUAL_FIELDS:
            if field["name"] == "addressee":
                supplemental_fields.setdefault("addressee", "王总")
        for key in OPTIONAL_OVERRIDES:
            if key in supplemental_fields and supplemental_fields[key] is not None:
                supplemental_fields[key] = clean_text(supplemental_fields[key])
        result = detect_and_extract(report_path, supplemental_fields)
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    indent = 2 if args.pretty else None
    print(json.dumps(result, ensure_ascii=False, indent=indent))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
