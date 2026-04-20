from __future__ import annotations

import argparse
import csv
import json
import re
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook


TRUTH_LAYOUT = {
    "BS": {"title": "资产负债表", "rows": (4, 74)},
    "IS": {"title": "利润表", "rows": (77, 95)},
    "CFS": {"title": "现金流量表", "rows": (98, 135)},
}

OUTPUT_HEADERS = ["会计科目", "2022年", "2023年", "2024年", "2025年"]


@dataclass
class MatchedValue:
    value: str
    source_name: str
    source_label: str
    match_confidence: float
    used_fallback: bool = False


def matched_value_priority(source_label: str, value: str) -> tuple[float, int]:
    priority = 0.0
    if "（新）" in source_label or "其中：" in source_label:
        priority += 2.0
    if "累计发生额" in source_label:
        priority += 0.5
    normalized = normalize_numeric_text(value)
    digit_count = len(re.sub(r"\D", "", normalized or ""))
    if normalized == "-":
        priority -= 2.0
    if normalized == "0.01":
        priority -= 1.0
    return priority, digit_count


def read_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def clean_text(text: Any) -> str:
    if text is None:
        return ""
    return str(text).strip()


def normalize_numeric_text(text: Any) -> str | None:
    raw = clean_text(text)
    if not raw:
        return None
    if raw in {"-", "—", "–", "_", "一"}:
        return "-"

    candidate = raw.replace(" ", "")
    candidate = (
        candidate.replace("，", ",")
        .replace("、", ",")
        .replace("。", ".")
        .replace("．", ".")
        .replace("：", ":")
        .replace("O", "0")
        .replace("o", "0")
        .replace("I", "1")
        .replace("l", "1")
        .replace("|", "1")
        .replace("$", "8")
    )

    if candidate.startswith("一") and re.search(r"\d", candidate):
        candidate = "-" + candidate[1:]

    if "." not in candidate and candidate.count(",") >= 1:
        parts = candidate.split(",")
        if all(part.lstrip("-").isdigit() for part in parts if part):
            if len(parts[-1]) == 2:
                candidate = ",".join(parts[:-1]) + "." + parts[-1]

    if re.fullmatch(r"-?\d+(?:\.\d+)?", candidate):
        return candidate
    if re.fullmatch(r"-?\d{1,3}(?:,\d{3})+(?:\.\d+)?", candidate):
        return candidate
    return None


def numeric_value(text: Any) -> Decimal | None:
    normalized = normalize_numeric_text(text)
    if not normalized or normalized == "-":
        return None
    try:
        return Decimal(normalized.replace(",", ""))
    except InvalidOperation:
        return None


def format_numeric_with_commas(text: Any) -> str:
    normalized = normalize_numeric_text(text)
    if not normalized:
        return "-"
    if normalized == "-":
        return "-"

    sign = ""
    value = normalized
    if value.startswith("-"):
        sign = "-"
        value = value[1:]

    if "." in value:
        integer, fraction = value.split(".", 1)
    else:
        integer, fraction = value, ""

    grouped = f"{int(integer.replace(',', '')):,}" if integer else "0"
    return f"{sign}{grouped}.{fraction}" if fraction else f"{sign}{grouped}"


def workbook_value_to_text(value: Any) -> str:
    raw = clean_text(value)
    if not raw:
        return "-"
    normalized = normalize_numeric_text(raw)
    if normalized:
        return format_numeric_with_commas(normalized)
    return raw


def label_key(text: str) -> str:
    key = clean_text(text)
    key = key.replace("“", "").replace("”", "").replace('"', "")
    key = key.replace("（", "").replace("）", "").replace("(", "").replace(")", "")
    key = key.replace("：", "").replace(":", "")
    key = key.replace("－", "-").replace("—", "-").replace("–", "-")
    key = key.replace(" ", "")
    return key


def canonicalize_label(statement_kind: str, label: str, *, side: str | None = None) -> str:
    text = clean_text(label)
    if not text:
        return ""
    text = text.replace("“", '"').replace("”", '"').replace("（", "(").replace("）", ")")
    text = text.replace("－", "-").replace("—", "-").replace("–", "-")
    text = text.replace("，", ",").replace("：", "：")
    text = re.sub(r"\s+", "", text)

    direct_map = {
        "BS": {
            "其他范动资产": "其他流动资产",
            "资其他权益工具投": "其他权益工具投资",
            "其他权益工具投": "其他权益工具投资",
            "其他非流动金融": "其他非流动金融资产",
            "资产其他非流动金融": "其他非流动金融资产",
            "长摊待摊费用": "长期待摊费用",
            "周定资产": "固定资产",
            "递廷收益": "递延收益",
            "衍生融负债": "衍生金融负债",
            "负债和所有者(或股东权益)合计": "负债和所有者权益总计",
            "所有者权益(或股东权益)合计": "所有者权益合计",
            "所有者权益（或股东权益）合计": "所有者权益合计",
            "负债和所有者（或股东权益）合计": "负债和所有者权益总计",
            "流动资产一年内到期的非": "一年内到期的非流动资产",
        },
        "IS": {
            "如：营业外收入": "加：营业外收入",
            "域：营业外支出": "减：营业外支出",
            "营业税金及附加": "税金及附加",
            "其他收益": "加：其他收益",
        },
        "CFS": {
            "经营活动现金范出小计": "经营活动现金流出小计",
            "第资活动现金流入小计": "筹资活动现金流入小计",
            "第资活动产生的现金流量净额": "筹资活动产生的现金流量净额",
            "购建圆定资产、无形资产和其他长期资产": "购建固定资产、无形资产和其他长期资产支付的现金",
            "处置调定资产、无形资产和其他": "处置固定资产、无形资产和其他长期资产收回的现金净额",
        },
    }
    if text in direct_map.get(statement_kind, {}):
        return direct_map[statement_kind][text]

    if statement_kind == "BS":
        if text == "一年内到期的非":
            if side == "left":
                return "一年内到期的非流动资产"
            if side == "right":
                return "一年内到期的非流动负债"
        if "所有者权益" in text and ("合计" in text or "股东" in text):
            return "所有者权益合计"
        if "负债和所有者" in text:
            return "负债和所有者权益总计"
        return text

    if statement_kind == "IS":
        if text in {"减：营业成本", "其中：营业成本"}:
            return "二、营业成本"
        if text in {"一、营业总收入", "其中：营业收入"}:
            return "一、营业收入"
        if text in {"销售费用（新）", "销售费用(新)"}:
            return "销售费用"
        if text in {"管理费用（新）", "管理费用(新)"}:
            return "管理费用"
        if "投资收益" in text:
            return "投资收益（损失以“-”号填列）"
        if "公允价值变动" in text:
            return "公允价值变动收益（损失以“-”号填列）"
        if "信用减值损失" in text:
            return "信用减值损失（损失以“-”号填列）"
        if "资产减值损失" in text:
            return "资产减值损失"
        if "资产处置收益" in text:
            return "资产处置收益（损失以“-”号填列）"
        if "营业利润" in text:
            return "三、营业利润"
        if "营业外收入" in text:
            return "加：营业外收入"
        if "营业外支出" in text:
            return "减：营业外支出"
        if "利润总额" in text:
            return "四、利润总额"
        if "所得税费用" in text:
            return "减：所得税费用"
        if "净利润" in text:
            return "五、净利润"
        return text

    if statement_kind == "CFS":
        if "销售商品、提供劳务收到的现金" in text:
            return "销售商品、提供劳务收到的现金"
        if "取得投资收益收到的现金" in text:
            return "取得投资收益收到的现金"
        if "收回投资收到的现金" in text:
            return "收回投资收到的现金"
        if "处置" in text and "无形资产" in text:
            return "处置固定资产、无形资产和其他长期资产收回的现金净额"
        if "购建" in text and "无形资产" in text:
            return "购建固定资产、无形资产和其他长期资产支付的现金"
        if "筹资活动现金流入小计" in text:
            return "筹资活动现金流入小计"
        if "筹资活动产生的现金流量净额" in text:
            return "筹资活动产生的现金流量净额"
        return text

    return text


def match_truth_label(statement_kind: str, candidate_label: str, truth_labels: list[str], *, side: str | None = None) -> tuple[str, float]:
    canonical = canonicalize_label(statement_kind, candidate_label, side=side)
    if canonical in truth_labels:
        return canonical, 1.0

    candidate_key = label_key(canonical)
    best_label = canonical
    best_score = 0.0
    for truth_label in truth_labels:
        truth_key = label_key(truth_label)
        if not candidate_key or not truth_key:
            continue
        score = SequenceMatcher(None, candidate_key, truth_key).ratio()
        if candidate_key in truth_key or truth_key in candidate_key:
            score += 0.15
        if score > best_score:
            best_score = score
            best_label = truth_label
    if best_score >= 0.62:
        return best_label, min(best_score, 1.0)
    return canonical, 0.0


def group_lines_by_y(lines: list[dict[str, Any]], *, tolerance: float = 12.0) -> list[list[dict[str, Any]]]:
    if not lines:
        return []
    sorted_lines = sorted(lines, key=lambda item: (item.get("y", 0.0), item.get("x", 0.0)))
    rows: list[list[dict[str, Any]]] = []
    current: list[dict[str, Any]] = []
    anchor: float | None = None
    for line in sorted_lines:
        y = float(line.get("y", 0.0))
        if current and anchor is not None and abs(y - anchor) > tolerance:
            rows.append(sorted(current, key=lambda item: item.get("x", 0.0)))
            current = [line]
            anchor = y
            continue
        current.append(line)
        anchor = y if anchor is None else (anchor + y) / 2.0
    if current:
        rows.append(sorted(current, key=lambda item: item.get("x", 0.0)))
    return rows


def is_numeric_candidate(text: Any) -> bool:
    normalized = normalize_numeric_text(text)
    return normalized is not None


def extract_year_headers(lines: list[dict[str, Any]], *, pattern: str) -> list[tuple[str, float]]:
    headers: list[tuple[str, float]] = []
    for line in lines:
        text = clean_text(line.get("text"))
        if re.fullmatch(pattern, text):
            headers.append((text[:4], float(line.get("x", 0.0))))
    return sorted(headers, key=lambda item: item[1])


def skip_noise_label(label: str) -> bool:
    if not label:
        return True
    if label in {"项", "目", "项目", "金额单位：元", "金额单位:元", "远景能源有限公司", "企业负责人："}:
        return True
    if "审计报告" in label or "会年企" in label or "金额单位" in label:
        return True
    return False


def merge_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    for record in records:
        label = record["label"]
        if label not in merged:
            merged[label] = {"label": label, "values": dict(record["values"])}
            continue
        for year, value in record["values"].items():
            merged[label]["values"].setdefault(year, value)
    return list(merged.values())


def extract_single_column_statement_rows(lines: list[dict[str, Any]], *, statement_kind: str) -> list[dict[str, Any]]:
    headers = extract_year_headers(lines, pattern=r"20\d{2}(?:年度)?")
    if len(headers) < 2:
        return []
    year_min_x = min(x for _, x in headers)
    rows = group_lines_by_y(lines)
    extracted: list[dict[str, Any]] = []

    for row in rows:
        label_parts = [
            clean_text(item.get("text"))
            for item in row
            if not is_numeric_candidate(item.get("text")) and float(item.get("x", 0.0)) < year_min_x - 30
        ]
        label = "".join(part for part in label_parts if part)
        if skip_noise_label(label):
            continue
        matched_label = canonicalize_label(statement_kind, label)

        values: dict[str, str] = {}
        for item in row:
            normalized = normalize_numeric_text(item.get("text"))
            if not normalized:
                continue
            year = min(headers, key=lambda header: abs(float(item.get("x", 0.0)) - header[1]))[0]
            values[year] = format_numeric_with_commas(normalized)

        if values or matched_label.endswith("现金流量："):
            extracted.append({"label": matched_label, "values": values})
    return merge_records(extracted)


def extract_two_up_balance_rows(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    headers = extract_year_headers(lines, pattern=r"20\d{2}-\d{2}-\d{2}")
    if len(headers) < 4:
        return []
    left_headers = headers[:2]
    right_headers = headers[2:4]
    split_x = (left_headers[1][1] + right_headers[0][1]) / 2.0
    rows = group_lines_by_y(lines)
    extracted: list[dict[str, Any]] = []
    pending_left_label = ""
    pending_right_label = ""

    for row in rows:
        left_label = "".join(
            clean_text(item.get("text"))
            for item in row
            if not is_numeric_candidate(item.get("text")) and float(item.get("x", 0.0)) < left_headers[0][1] - 30
        )
        right_label = "".join(
            clean_text(item.get("text"))
            for item in row
            if not is_numeric_candidate(item.get("text"))
            and split_x - 90 < float(item.get("x", 0.0)) < right_headers[0][1] - 30
        )

        left_values: dict[str, str] = {}
        right_values: dict[str, str] = {}
        for item in row:
            normalized = normalize_numeric_text(item.get("text"))
            if not normalized:
                continue
            x = float(item.get("x", 0.0))
            if x < split_x:
                year = min(left_headers, key=lambda header: abs(x - header[1]))[0]
                left_values[year] = format_numeric_with_commas(normalized)
            else:
                year = min(right_headers, key=lambda header: abs(x - header[1]))[0]
                right_values[year] = format_numeric_with_commas(normalized)

        left_label = canonicalize_label("BS", left_label, side="left")
        right_label = canonicalize_label("BS", right_label, side="right")

        if left_label and not left_values and "：" not in left_label and not left_label.endswith("资产") and not left_label.endswith("负债"):
            pending_left_label = left_label
        elif not left_label and left_values and pending_left_label:
            left_label = pending_left_label
            pending_left_label = ""
        elif left_label:
            pending_left_label = ""

        if right_label and not right_values and "：" not in right_label and not right_label.endswith("资产") and not right_label.endswith("负债"):
            pending_right_label = right_label
        elif not right_label and right_values and pending_right_label:
            right_label = pending_right_label
            pending_right_label = ""
        elif right_label:
            pending_right_label = ""

        if left_label and not skip_noise_label(left_label) and (left_values or "合计" in left_label):
            extracted.append({"label": left_label, "values": left_values})
        if right_label and not skip_noise_label(right_label) and (right_values or "合计" in right_label):
            extracted.append({"label": right_label, "values": right_values})
    return merge_records(extracted)


def extract_table_records(rows: list[list[str]], *, statement_kind: str, year_labels: tuple[str, ...], label_col: int, value_cols: tuple[int, ...], side: str | None = None) -> list[dict[str, Any]]:
    extracted: list[dict[str, Any]] = []
    for row in rows[1:]:
        if label_col >= len(row):
            continue
        label = canonicalize_label(statement_kind, row[label_col], side=side)
        if statement_kind == "IS" and label in {"二：营业总成本", "主营业务收入", "其他业务收入", "主营业务成本", "其他业务成本"}:
            continue
        if skip_noise_label(label):
            continue
        values: dict[str, str] = {}
        for year, col in zip(year_labels, value_cols):
            if col >= len(row):
                continue
            normalized = normalize_numeric_text(row[col])
            if not normalized:
                continue
            values[year] = format_numeric_with_commas(normalized)
        if values or label.endswith("现金流量："):
            extracted.append({"label": label, "values": values})
    return extracted


def extract_original_balance_table(rows: list[list[str]]) -> list[dict[str, Any]]:
    extracted: list[dict[str, Any]] = []
    for row in rows[1:]:
        if not row:
            continue
        if len(row) >= 4:
            left_label = canonicalize_label("BS", row[0], side="left")
            left_values: dict[str, str] = {}
            current_2024 = normalize_numeric_text(row[2]) if len(row) > 2 else None
            current_2025 = normalize_numeric_text(row[3]) if len(row) > 3 else None
            if current_2024:
                left_values["2024"] = format_numeric_with_commas(current_2024)
            if current_2025:
                left_values["2025"] = format_numeric_with_commas(current_2025)
            if left_label and not skip_noise_label(left_label) and left_values:
                extracted.append({"label": left_label, "values": left_values})
        if len(row) >= 8:
            right_label = canonicalize_label("BS", row[4], side="right")
            right_values: dict[str, str] = {}
            current_2024 = normalize_numeric_text(row[6]) if len(row) > 6 else None
            current_2025 = normalize_numeric_text(row[7]) if len(row) > 7 else None
            if current_2024:
                right_values["2024"] = format_numeric_with_commas(current_2024)
            if current_2025:
                right_values["2025"] = format_numeric_with_commas(current_2025)
            if right_label and not skip_noise_label(right_label) and right_values:
                extracted.append({"label": right_label, "values": right_values})
    return extracted


def build_truth_sections(workbook_path: Path) -> dict[str, dict[str, Any]]:
    workbook = load_workbook(workbook_path, data_only=True)
    sheet = workbook["11.实控人财务数据"]
    sections: dict[str, dict[str, Any]] = {}
    for statement_kind, config in TRUTH_LAYOUT.items():
        start, end = config["rows"]
        rows: list[dict[str, str]] = []
        truth_labels: list[str] = []
        for row_index in range(start, end + 1):
            label = clean_text(sheet.cell(row_index, 1).value)
            if not label:
                continue
            truth_labels.append(label)
            rows.append(
                {
                    "会计科目": label,
                    "2022年": workbook_value_to_text(sheet.cell(row_index, 2).value),
                    "2023年": workbook_value_to_text(sheet.cell(row_index, 3).value),
                    "2024年": workbook_value_to_text(sheet.cell(row_index, 4).value),
                    "2025年": workbook_value_to_text(sheet.cell(row_index, 6).value),
                }
            )
        sections[statement_kind] = {"rows": rows, "truth_labels": truth_labels}
    return sections


def find_statement_page(bundle: dict[str, Any], keyword: str) -> dict[str, Any]:
    best_page: dict[str, Any] | None = None
    best_score = -1
    for page in bundle.get("pages", []):
        text = clean_text(page.get("text"))
        line_texts = [clean_text(line.get("text")) for line in page.get("line_candidates", [])]
        score = 0
        if keyword in text:
            score += 1
        if any(line_text == keyword for line_text in line_texts):
            score += 4
        if any(line_text.endswith(keyword) for line_text in line_texts):
            score += 5
        if any("会年企" in line_text for line_text in line_texts):
            score += 2
        if any("金额单位" in line_text for line_text in line_texts):
            score += 1
        if score > best_score:
            best_score = score
            best_page = page
    if best_page is None:
        raise ValueError(f"Could not find page containing keyword: {keyword}")
    return best_page


def table_by_variant(bundle: dict[str, Any], variant: str) -> dict[str, Any]:
    for table in bundle.get("tables", []):
        if clean_text(table.get("variant")) == variant:
            return table
    raise ValueError(f"Could not find table variant: {variant}")


def record_map_for_truth(records: list[dict[str, Any]], statement_kind: str, truth_labels: list[str], *, source_name: str, side: str | None = None) -> dict[str, dict[str, MatchedValue]]:
    record_map: dict[str, dict[str, MatchedValue]] = defaultdict(dict)
    for record in records:
        matched_label, confidence = match_truth_label(statement_kind, record["label"], truth_labels, side=side)
        if confidence <= 0:
            continue
        for year, value in record["values"].items():
            candidate = MatchedValue(
                value=value,
                source_name=source_name,
                source_label=record["label"],
                match_confidence=confidence,
            )
            existing = record_map[matched_label].get(year)
            if existing is None or matched_value_priority(candidate.source_label, candidate.value) > matched_value_priority(existing.source_label, existing.value):
                record_map[matched_label][year] = candidate
    return record_map


def choose_matched_value(
    *candidates: MatchedValue | None,
) -> MatchedValue | None:
    usable = [candidate for candidate in candidates if candidate]
    if not usable:
        return None
    usable.sort(key=lambda item: (not item.used_fallback, item.match_confidence), reverse=True)
    return usable[0]


def assemble_statement(
    statement_kind: str,
    truth_rows: list[dict[str, str]],
    preferred_current: dict[str, dict[str, MatchedValue]],
    preferred_previous: dict[str, dict[str, MatchedValue]],
    base_previous: dict[str, dict[str, MatchedValue]],
    year_2025: dict[str, dict[str, MatchedValue]] | None = None,
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]]]:
    extracted_rows: list[dict[str, str]] = []
    comparison_rows: list[dict[str, str]] = []
    summary_rows: list[dict[str, str]] = []
    summary_counter: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for truth_row in truth_rows:
        label = truth_row["会计科目"]
        matched_2022 = base_previous.get(label, {}).get("2022")
        matched_2023 = preferred_previous.get(label, {}).get("2023")
        if not matched_2023:
            fallback = base_previous.get(label, {}).get("2023")
            if fallback:
                matched_2023 = MatchedValue(
                    value=fallback.value,
                    source_name=fallback.source_name,
                    source_label=fallback.source_label,
                    match_confidence=fallback.match_confidence,
                    used_fallback=True,
                )
        matched_2024 = preferred_current.get(label, {}).get("2024")
        matched_2025 = year_2025.get(label, {}).get("2025") if year_2025 else None

        extracted_row = {
            "会计科目": label,
            "2022年": matched_2022.value if matched_2022 else "-",
            "2023年": matched_2023.value if matched_2023 else "-",
            "2024年": matched_2024.value if matched_2024 else "-",
            "2025年": matched_2025.value if matched_2025 else "-",
        }
        extracted_rows.append(extracted_row)

        comparison_row = {"会计科目": label}
        for year_label, matched in [
            ("2022年", matched_2022),
            ("2023年", matched_2023),
            ("2024年", matched_2024),
            ("2025年", matched_2025),
        ]:
            extracted_value = matched.value if matched else "-"
            truth_value = truth_row[year_label]
            status = compare_values(extracted_value, truth_value)
            summary_counter[year_label][status] += 1
            comparison_row[f"{year_label}_提取值"] = extracted_value
            comparison_row[f"{year_label}_真值"] = truth_value
            comparison_row[f"{year_label}_状态"] = status
            comparison_row[f"{year_label}_来源"] = matched.source_name if matched else "-"
            comparison_row[f"{year_label}_源标签"] = matched.source_label if matched else "-"
        comparison_rows.append(comparison_row)

    for year_label in ["2022年", "2023年", "2024年", "2025年"]:
        counts = summary_counter[year_label]
        total = sum(counts.values()) or 1
        exact = counts.get("exact_match", 0)
        summary_rows.append(
            {
                "报表": TRUTH_LAYOUT[statement_kind]["title"],
                "年份": year_label,
                "精确匹配": str(exact),
                "缺失提取": str(counts.get("missing_extracted", 0)),
                "缺失真值": str(counts.get("missing_truth", 0)),
                "不匹配": str(counts.get("mismatch", 0)),
                "匹配率": f"{exact / total:.4f}",
            }
        )
    return extracted_rows, comparison_rows, summary_rows


def compare_values(extracted: str, truth: str) -> str:
    extracted_clean = extracted or "-"
    truth_clean = truth or "-"
    if extracted_clean == "-" and truth_clean == "-":
        return "exact_match"
    if extracted_clean == "-" and truth_clean != "-":
        return "missing_extracted"
    if extracted_clean != "-" and truth_clean == "-":
        return "missing_truth"

    extracted_numeric = numeric_value(extracted_clean)
    truth_numeric = numeric_value(truth_clean)
    if extracted_numeric is not None and truth_numeric is not None:
        return "exact_match" if abs(extracted_numeric - truth_numeric) <= Decimal("0.5") else "mismatch"
    return "exact_match" if clean_text(extracted_clean) == clean_text(truth_clean) else "mismatch"


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_xlsx(
    workbook_path: Path,
    extracted_sheets: dict[str, list[dict[str, str]]],
    comparison_sheets: dict[str, list[dict[str, str]]],
    summary_rows: list[dict[str, str]],
) -> None:
    workbook = Workbook()
    default_sheet = workbook.active
    workbook.remove(default_sheet)

    for sheet_name, rows in extracted_sheets.items():
        sheet = workbook.create_sheet(title=sheet_name)
        if rows:
            headers = list(rows[0].keys())
            sheet.append(headers)
            for row in rows:
                sheet.append([row.get(header, "") for header in headers])

    for sheet_name, rows in comparison_sheets.items():
        sheet = workbook.create_sheet(title=sheet_name)
        if rows:
            headers = list(rows[0].keys())
            sheet.append(headers)
            for row in rows:
                sheet.append([row.get(header, "") for header in headers])

    summary_sheet = workbook.create_sheet(title="summary")
    if summary_rows:
        headers = list(summary_rows[0].keys())
        summary_sheet.append(headers)
        for row in summary_rows:
            summary_sheet.append([row.get(header, "") for header in headers])

    workbook.save(workbook_path)


def build_outputs(
    *,
    audit2023_bundle_path: Path,
    audit2024_bundle_path: Path,
    balance2025_bundle_path: Path,
    profit2025_bundle_path: Path,
    truth_workbook_path: Path,
    output_dir: Path,
) -> dict[str, Any]:
    truth_sections = build_truth_sections(truth_workbook_path)

    bundle2023 = read_json(audit2023_bundle_path)
    bundle2024 = read_json(audit2024_bundle_path)
    balance2025 = read_json(balance2025_bundle_path)
    profit2025 = read_json(profit2025_bundle_path)

    bs_2023_records = extract_two_up_balance_rows(find_statement_page(bundle2023, "资产负债表")["line_candidates"])
    bs_2024_records = extract_two_up_balance_rows(find_statement_page(bundle2024, "资产负债表")["line_candidates"])
    is_2023_records = extract_single_column_statement_rows(find_statement_page(bundle2023, "利润表")["line_candidates"], statement_kind="IS")
    is_2024_records = extract_single_column_statement_rows(find_statement_page(bundle2024, "利润表")["line_candidates"], statement_kind="IS")
    cfs_2023_records = extract_single_column_statement_rows(find_statement_page(bundle2023, "现金流量表")["line_candidates"], statement_kind="CFS")
    cfs_2024_records = extract_single_column_statement_rows(find_statement_page(bundle2024, "现金流量表")["line_candidates"], statement_kind="CFS")

    bs_2025_records = extract_table_records(
        table_by_variant(balance2025, "two_up_left")["rows"],
        statement_kind="BS",
        year_labels=("2024", "2025"),
        label_col=0,
        value_cols=(2, 3),
        side="left",
    ) + extract_table_records(
        table_by_variant(balance2025, "two_up_right")["rows"],
        statement_kind="BS",
        year_labels=("2024", "2025"),
        label_col=0,
        value_cols=(2, 3),
        side="right",
    ) + extract_original_balance_table(balance2025["tables"][0]["rows"])
    is_2025_records = extract_table_records(
        profit2025["tables"][0]["rows"],
        statement_kind="IS",
        year_labels=("2025",),
        label_col=0,
        value_cols=(3,),
    )

    bs_truth = truth_sections["BS"]["truth_labels"]
    is_truth = truth_sections["IS"]["truth_labels"]
    cfs_truth = truth_sections["CFS"]["truth_labels"]

    bs_2023_map = record_map_for_truth(bs_2023_records, "BS", bs_truth, source_name="2023审计报告")
    bs_2024_map = record_map_for_truth(bs_2024_records, "BS", bs_truth, source_name="2024审计报告")
    bs_2025_map = record_map_for_truth(bs_2025_records, "BS", bs_truth, source_name="2025资产负债表")

    is_2023_map = record_map_for_truth(is_2023_records, "IS", is_truth, source_name="2023审计报告")
    is_2024_map = record_map_for_truth(is_2024_records, "IS", is_truth, source_name="2024审计报告")
    is_2025_map = record_map_for_truth(is_2025_records, "IS", is_truth, source_name="2025利润表")

    cfs_2023_map = record_map_for_truth(cfs_2023_records, "CFS", cfs_truth, source_name="2023审计报告")
    cfs_2024_map = record_map_for_truth(cfs_2024_records, "CFS", cfs_truth, source_name="2024审计报告")

    bs_extracted, bs_comparison, bs_summary = assemble_statement(
        "BS",
        truth_sections["BS"]["rows"],
        preferred_current=bs_2024_map,
        preferred_previous=bs_2024_map,
        base_previous=bs_2023_map,
        year_2025=bs_2025_map,
    )
    is_extracted, is_comparison, is_summary = assemble_statement(
        "IS",
        truth_sections["IS"]["rows"],
        preferred_current=is_2024_map,
        preferred_previous=is_2024_map,
        base_previous=is_2023_map,
        year_2025=is_2025_map,
    )
    cfs_extracted, cfs_comparison, cfs_summary = assemble_statement(
        "CFS",
        truth_sections["CFS"]["rows"],
        preferred_current=cfs_2024_map,
        preferred_previous=cfs_2024_map,
        base_previous=cfs_2023_map,
        year_2025=None,
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    write_csv(output_dir / "BS_extracted.csv", bs_extracted)
    write_csv(output_dir / "IS_extracted.csv", is_extracted)
    write_csv(output_dir / "CFS_extracted.csv", cfs_extracted)
    write_csv(output_dir / "BS_comparison.csv", bs_comparison)
    write_csv(output_dir / "IS_comparison.csv", is_comparison)
    write_csv(output_dir / "CFS_comparison.csv", cfs_comparison)
    summary_rows = bs_summary + is_summary + cfs_summary
    write_csv(output_dir / "comparison_summary.csv", summary_rows)

    workbook_path = output_dir / "financial_statement_validation.xlsx"
    write_xlsx(
        workbook_path,
        extracted_sheets={
            "BS_extracted": bs_extracted,
            "IS_extracted": is_extracted,
            "CFS_extracted": cfs_extracted,
        },
        comparison_sheets={
            "BS_comparison": bs_comparison,
            "IS_comparison": is_comparison,
            "CFS_comparison": cfs_comparison,
        },
        summary_rows=summary_rows,
    )

    return {
        "output_dir": str(output_dir),
        "workbook_path": str(workbook_path),
        "sources": {
            "audit2023_bundle": str(audit2023_bundle_path),
            "audit2024_bundle": str(audit2024_bundle_path),
            "balance2025_bundle": str(balance2025_bundle_path),
            "profit2025_bundle": str(profit2025_bundle_path),
            "truth_workbook": str(truth_workbook_path),
        },
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Assemble financial statement outputs from document-vision bundles and compare against truth workbook.")
    parser.add_argument(
        "--audit2023-bundle",
        type=Path,
        default=Path("/Users/vamlevord/Developer/_document_vision_step4_2023_audit/bundles/2023年审计报告-979905ee.json"),
    )
    parser.add_argument(
        "--audit2024-bundle",
        type=Path,
        default=Path("/Users/vamlevord/Developer/_document_vision_benchmark_financial_4/audit2024-auto/bundles/2024年审计报告-8e9a5d5a.json"),
    )
    parser.add_argument(
        "--balance2025-bundle",
        type=Path,
        default=Path("/Users/vamlevord/Developer/_document_vision_benchmark_financial_4/balance-auto/bundles/远景能源资产负债表202512-b602ed41.json"),
    )
    parser.add_argument(
        "--profit2025-bundle",
        type=Path,
        default=Path("/Users/vamlevord/Developer/_document_vision_benchmark_financial_4/profit-auto/bundles/远景能源利润表202512-51391cce.json"),
    )
    parser.add_argument(
        "--truth-workbook",
        type=Path,
        default=Path("/Users/Shared/share/实控人财务数据-2022-2025.xlsx"),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("/Users/vamlevord/Developer/_document_vision_step4_financial_output"),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    result = build_outputs(
        audit2023_bundle_path=args.audit2023_bundle,
        audit2024_bundle_path=args.audit2024_bundle,
        balance2025_bundle_path=args.balance2025_bundle,
        profit2025_bundle_path=args.profit2025_bundle,
        truth_workbook_path=args.truth_workbook,
        output_dir=args.output_dir,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
