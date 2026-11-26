from __future__ import annotations

import argparse
import csv
import re
import shutil
import subprocess
import tempfile
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP, getcontext
from pathlib import Path
from typing import Iterable

getcontext().prec = 18

SEGMENTS = ("尖峰", "峰段", "平段", "谷段", "深谷")
SEGMENT_SEQUENCE = list(SEGMENTS)
SUPPORTED_SUFFIXES = {".pdf", ".jpg", ".jpeg", ".png"}
TEXT_PDF_MAX_WORD_HEIGHT = 12.5
TEXT_PDF_Y_TOLERANCE = 3.0

SEGMENT_ALIASES = (
    ("尖峰", ("尖峰", "尖")),
    ("峰段", ("峰段", "峰")),
    ("平段", ("平段", "平")),
    ("深谷", ("深谷", "深")),
    ("谷段", ("谷段", "谷")),
)

HEADER_COMPONENTS = {
    "零售交易电费": "energy",
    "市场化购电电费": "energy",
    "购电费": "energy",
    "上网环节线损费用": "line_loss",
    "输配电量电费": "transmission",
    "输配电费": "transmission",
    "系统运行费用": "system",
    "系统运行费": "system",
    "目录电费": "directory",
    "政府性基金及附加": "government",
    "政府基金及附加": "government",
}

COMMON_COMPONENT_LABELS = {
    "农网还贷",
    "重大水利工程建设基金",
    "国家重大水利工程建设基金",
    "可再生能源附加",
    "大中型水库移民后期扶持资金（中央）",
    "大中型水库移民后期扶持资金",
    "库区移民基金",
    "目录电费",
}

TOTAL_ROW_COMMON_LABELS = (
    "零售交易电费",
    "费用、阻塞费用",
    "电量电费",
    "上网环节线损代理采购损益",
    "电价交叉补贴新增损益",
    "容量补偿电价峰谷损益",
    "可再生能源附加",
    "国家重大水利工程建设基金",
    "大中型水库移民后期扶持资金",
)

TOTAL_ROW_SEGMENT_COMPONENTS = (
    "容量补偿电费",
    "上网环节线损费用",
    "抽水蓄能容量电费",
    "煤电容量电费",
)

TOTAL_ROW_TRIGGER_LABELS = (
    "费用、阻塞费用",
    "上网环节线损代理采购损益",
    "电价交叉补贴新增损益",
    "容量补偿电价峰谷损益",
)

RATE_COMPONENTS = {"energy", "line_loss", "transmission", "system", "directory"}
NON_QUANTITY_COMPONENTS = {"system"}

IGNORE_ROW_KEYWORDS = (
    "输配容（需）量电费",
    "功率因数调整电费",
    "折扣需量电费",
    "基本电费",
    "差别电价",
    "绿色环境价值",
    "系统备用费",
    "退市代购惩罚电费",
    "备注",
)

METER_MARKER_PATTERNS = (
    re.compile(r"电能表编号[:：]?\s*(\d{6,})"),
    re.compile(r"表号[:：]?\s*(\d{6,})"),
    re.compile(r"计量点\d+[（(]表号[:：]?\s*(\d{6,})"),
    re.compile(r"上级电能表编号[:：]?\s*(\d{6,})"),
)

METER_BLOCK_HEADER_RE = re.compile(
    r"(?:^|[>、\s])电能表编号[:：]\s*(\d{6,})[，,]?\s*电价[:：]?\s*([^|]+)"
)
LEGACY_METER_BLOCK_HEADER_RE = re.compile(r"计量点.*?[（(]表号[:：]?\s*(\d{6,})[)）]?")

LABEL_NORMALIZATION = {
    "（": "(",
    "）": ")",
    "优发优购曲线匹配偏差、发电侧返还": "费用、阻塞费用",
    "优发优购曲线匹配偏差": "费用、阻塞费用",
    "抽水器能容量电费": "抽水蓄能容量电费",
    "抽水蓄能容景电费": "抽水蓄能容量电费",
    "大中型水库移民后期技持资金": "大中型水库移民后期扶持资金",
    "大中型水库移民后期扶持资金（中央）": "大中型水库移民后期扶持资金",
    "大中型水库移民后期扶持资金(中央)": "大中型水库移民后期扶持资金",
    "大中型水库移民后期扶持资金（中央": "大中型水库移民后期扶持资金",
    "大中型水库移民后期扶持资金(中央": "大中型水库移民后期扶持资金",
}


@dataclass(frozen=True)
class OCRLine:
    text: str
    x: float
    y: float


@dataclass
class MeterAccumulator:
    detail_quantities: dict[str, Decimal] = field(
        default_factory=lambda: {segment: Decimal("0") for segment in SEGMENTS}
    )
    component_quantities: dict[str, Decimal] = field(
        default_factory=lambda: {segment: Decimal("0") for segment in SEGMENTS}
    )
    segment_rates: dict[str, Decimal] = field(
        default_factory=lambda: {segment: Decimal("0") for segment in SEGMENTS}
    )
    common_rate: Decimal = Decimal("0")
    current_component: str | None = None
    total_quantity_hint: Decimal = Decimal("0")

    def chosen_quantities(self) -> dict[str, Decimal]:
        detail_total = sum(self.detail_quantities.values(), Decimal("0"))
        component_total = sum(self.component_quantities.values(), Decimal("0"))

        if detail_total > 0 and component_total > 0 and self.total_quantity_hint > 0:
            detail_distance = abs(detail_total - self.total_quantity_hint)
            component_distance = abs(component_total - self.total_quantity_hint)
            if detail_distance <= component_distance:
                return self.detail_quantities
            return self.component_quantities

        if any(value != 0 for value in self.component_quantities.values()):
            return self.component_quantities
        return self.detail_quantities


@dataclass
class MeterBlock:
    meter_id: str
    tariff: str = ""
    rows: list[str] = field(default_factory=list)


@dataclass
class SegmentEvidence:
    quantity_candidates: dict[str, list[Decimal]] = field(
        default_factory=lambda: {segment: [] for segment in SEGMENTS}
    )
    has_direct_quantity_rows: bool = False
    component_rate_candidates: dict[str, dict[str, list[Decimal]]] = field(
        default_factory=lambda: {
            component: {segment: [] for segment in SEGMENTS}
            for component in TOTAL_ROW_SEGMENT_COMPONENTS
        }
    )
    common_rate_candidates: dict[str, list[Decimal]] = field(default_factory=lambda: defaultdict(list))


def coerce_ocr_lines(lines: Iterable[dict[str, float | str] | OCRLine]) -> list[OCRLine]:
    coerced: list[OCRLine] = []
    for line in lines:
        if isinstance(line, OCRLine):
            coerced.append(line)
            continue
        coerced.append(
            OCRLine(
                text=str(line["text"]),
                x=float(line["x"]),
                y=float(line["y"]),
            )
        )
    return sorted(coerced, key=lambda item: (item.y, item.x))


def decimal_to_str(value: Decimal, places: int | None = None) -> str:
    quantized = value
    if places is not None:
        quantized = value.quantize(Decimal(10) ** -places, rounding=ROUND_HALF_UP)
    rendered = format(quantized, "f")
    if "." in rendered:
        rendered = rendered.rstrip("0").rstrip(".")
    return rendered or "0"


def render_csv_month(value: str) -> str:
    cleaned = value.strip()
    if cleaned.startswith("'"):
        return cleaned
    return f"'{cleaned}"


def parse_decimal_token(token: str) -> Decimal | None:
    cleaned = token.strip().replace("￥", "").replace("¥", "").replace(" ", "")
    cleaned = cleaned.removesuffix("元").removesuffix("千瓦时")
    if not cleaned:
        return None
    if not re.fullmatch(r"[-+]?\d+(?:\.\d+)?", cleaned):
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def trailing_decimal(token: str) -> Decimal | None:
    match = re.search(r"([-+]?\d+(?:\.\d+)?)\s*$", token.replace(" ", ""))
    if not match:
        return None
    try:
        return Decimal(match.group(1))
    except InvalidOperation:
        return None


def row_tokens(row: str) -> list[str]:
    return [token.strip() for token in row.split("|") if token.strip()]


def row_numbers(tokens: list[str]) -> list[Decimal]:
    numbers: list[Decimal] = []
    for index, token in enumerate(tokens):
        if index == 0:
            direct_value = parse_decimal_token(token)
            if direct_value is not None:
                numbers.append(direct_value)
                continue
            value = trailing_decimal(token)
            if value is not None:
                numbers.append(value)
            continue
        value = parse_decimal_token(token)
        if value is not None:
            numbers.append(value)
    return numbers


def month_from_source_name(source_name: str) -> str:
    match = re.search(r"(20\d{2})[\-_年]?(\d{1,2})", source_name)
    if not match:
        raise ValueError(f"Unable to infer month from source file: {source_name}")
    year = match.group(1)
    month = int(match.group(2))
    return f"{year}-{month:02d}"


def safe_month_from_source_name(source_name: str) -> tuple[str | None, str | None]:
    try:
        return month_from_source_name(source_name), None
    except ValueError:
        return None, "文件名缺失月份"


def overview_billing_period_month(rows: list[str]) -> str | None:
    flattened = " ".join(rows).replace("|", " ")
    if "账单周期" not in flattened:
        return None
    suffix = flattened.split("账单周期", 1)[1]
    dates = re.findall(r"20\d{2}[-./]\d{1,2}[-./]\d{1,2}", suffix)
    if len(dates) >= 1:
        start = dates[0]
        parts = re.split(r"[-./]", start)
        if len(parts) >= 2:
            return f"{parts[0]}-{int(parts[1]):02d}"
    return None


def overview_customer_name(rows: list[str]) -> str | None:
    for row in rows:
        tokens = row_tokens(row)
        for index, token in enumerate(tokens):
            if normalize_label(token) != "户名":
                continue
            for next_token in tokens[index + 1 :]:
                if next_token.strip():
                    return next_token.strip()
    flattened = " ".join(rows).replace("|", " ")
    match = re.search(r"户名[:：]?\s*([^\s]+)", flattened)
    if match:
        return match.group(1).strip()
    return None


def strip_service_website_tail(tokens: list[str]) -> list[str]:
    for index, token in enumerate(tokens):
        normalized = token.strip().replace(" ", "")
        if "网站" not in normalized and "95598" not in normalized and "www.95598" not in normalized:
            continue

        cutoff = index
        previous_digits = "".join(item.strip() for item in tokens[max(0, index - 5) : index])
        if previous_digits == "95598":
            cutoff = max(0, index - 5)
        return tokens[:cutoff]
    return tokens


def numeric_groups_from_row(row: str) -> list[Decimal]:
    groups: list[Decimal] = []
    pending = ""
    for token in strip_service_website_tail(row_tokens(row)):
        cleaned = token.strip().replace(",", "").replace("￥", "").replace("¥", "")
        cleaned = cleaned.removesuffix("元").removesuffix("千瓦时")
        if re.fullmatch(r"[-+]?\d|\.", cleaned):
            pending += cleaned
            continue
        if re.fullmatch(r"[-+]?\d+(?:\.\d+)?", cleaned):
            if pending:
                groups.append(parse_decimal_token(pending) or Decimal("0"))
                pending = ""
            value = parse_decimal_token(cleaned)
            if value is not None:
                groups.append(value)
            continue
        if pending:
            value = parse_decimal_token(pending)
            if value is not None:
                groups.append(value)
            pending = ""
    if pending:
        value = parse_decimal_token(pending)
        if value is not None:
            groups.append(value)
    return groups


def trim_analysis_suffix(row: str) -> str:
    trimmed = row
    for marker in (
        "本期您",
        "上期峰谷",
        "较上期",
        "3 | . | 功率因数",
        "2 | . | 峰谷比例",
        "1 | . | 本期电量",
    ):
        index = trimmed.find(marker)
        if index >= 0:
            trimmed = trimmed[:index]
    return trimmed


def overview_amount(row: str) -> Decimal | None:
    groups = numeric_groups_from_row(trim_analysis_suffix(row))
    if not groups:
        return None
    return groups[-1]


def overview_amount_for_label(rows: list[str], *labels: str) -> Decimal | None:
    normalized_labels = [normalize_label(label) for label in labels]
    for row in rows:
        normalized_row = normalize_label(row)
        if all(label in normalized_row for label in normalized_labels):
            value = overview_amount(row)
            if value is not None:
                return value
    return None


def overview_total_quantity(rows: list[str]) -> Decimal | None:
    for row in rows:
        if "本期电量" not in row or "本期电费" not in row:
            continue
        before_fee = row.split("本期电费", 1)[0]
        groups = numeric_groups_from_row(before_fee)
        if groups:
            return groups[-1]
    return None


def overview_total_fee(rows: list[str]) -> Decimal | None:
    for row in rows:
        if "本期电费" not in row:
            continue
        suffix = row.split("本期电费", 1)[1].split("账单发行日期", 1)[0]
        groups = numeric_groups_from_row(suffix)
        if groups:
            return groups[0]

    for row in rows:
        if normalize_label(row).startswith("合计"):
            value = overview_amount(row)
            if value is not None:
                return value
    return None


def overview_segment_quantities(rows: list[str]) -> dict[str, Decimal]:
    output = {segment: Decimal("0") for segment in SEGMENTS}
    blob = "".join(rows)
    blob = re.sub(r"\s+", "", blob.replace("|", ""))
    start = blob.find("峰谷电量为")
    if start >= 0:
        end = blob.find("峰谷分时比例", start)
        segment_blob = blob[start:end if end >= 0 else None]
    else:
        segment_blob = blob

    patterns = {
        "尖峰": r"尖峰([-+]?\d+(?:\.\d+)?)千瓦时",
        "峰段": r"(?<!尖)峰([-+]?\d+(?:\.\d+)?)千瓦时",
        "平段": r"平([-+]?\d+(?:\.\d+)?)千瓦时",
        "谷段": r"(?<!深)谷([-+]?\d+(?:\.\d+)?)千瓦时",
        "深谷": r"深谷([-+]?\d+(?:\.\d+)?)千瓦时",
    }
    for segment, pattern in patterns.items():
        match = re.search(pattern, segment_blob)
        if match:
            output[segment] = parse_decimal_token(match.group(1)) or Decimal("0")
    return output


def flatten_page_rows(page_rows: list[list[str]]) -> list[str]:
    return [row for page in page_rows for row in page]


def normalize_label(text: str) -> str:
    normalized = text.strip()
    for source, target in LABEL_NORMALIZATION.items():
        normalized = normalized.replace(source, target)
    normalized = re.sub(r"\s+", "", normalized)
    return normalized


def detect_segment(text: str) -> str | None:
    return detect_segment_from_tokens(row_tokens(text))


def detect_segment_from_tokens(tokens: list[str]) -> str | None:
    for token in tokens:
        if parse_decimal_token(token) is not None:
            continue
        normalized = normalize_label(token)
        if "(尖峰" in normalized or normalized in {"尖峰", "尖"}:
            return "尖峰"
        if "(深谷" in normalized or normalized in {"深谷", "深"}:
            return "深谷"
        if "(谷" in normalized or normalized in {"谷段", "谷"}:
            return "谷段"
        if ("(峰" in normalized and "峰谷" not in normalized) or normalized in {"峰段", "峰"}:
            return "峰段"
        if "(平" in normalized or normalized in {"平段", "平"}:
            return "平段"
    return None


def detect_header_component(text: str) -> str | None:
    for needle, component in HEADER_COMPONENTS.items():
        if needle in text:
            return component
    return None


def row_has_total_token(tokens: list[str]) -> bool:
    return any(normalize_label(token) == "总" for token in tokens)


def is_total_quantity_row(text: str) -> bool:
    normalized = text.replace("（", "(").replace("）", ")")
    return "正向有功" in normalized and "总" in normalized and "正向无功" not in normalized


def extract_meter_key(text: str) -> str | None:
    for pattern in METER_MARKER_PATTERNS:
        match = pattern.search(text)
        if match:
            return match.group(1)
    return None


def parse_meter_block_header(row: str) -> tuple[str, str] | None:
    match = METER_BLOCK_HEADER_RE.search(row)
    if match:
        return match.group(1), match.group(2).strip()

    legacy_match = LEGACY_METER_BLOCK_HEADER_RE.search(row)
    if legacy_match:
        return legacy_match.group(1), ""

    return None


def extract_quantity_rate_amount(tokens: list[str]) -> tuple[Decimal | None, Decimal | None, Decimal | None]:
    numbers = row_numbers(tokens)
    quantity: Decimal | None = None
    rate: Decimal | None = None
    amount: Decimal | None = None

    if len(numbers) >= 3:
        if abs(numbers[1]) <= 5:
            quantity, rate, amount = numbers[0], numbers[1], numbers[2]
        elif abs(numbers[0]) <= 5:
            rate, amount = numbers[0], numbers[1]
    elif len(numbers) == 2:
        if numbers[0] > 10 and abs(numbers[1]) <= 5:
            quantity, rate = numbers[0], numbers[1]
        elif abs(numbers[0]) <= 5 and numbers[1] > 10:
            rate, amount = numbers[0], numbers[1]
        elif numbers[0] > 10 and numbers[1] > 10:
            quantity = numbers[0]
    elif len(numbers) == 1:
        if numbers[0] > 10:
            quantity = numbers[0]
        else:
            rate = numbers[0]

    return quantity, rate, amount


def row_is_segment_quantity_candidate(
    tokens: list[str],
    *,
    row_text: str,
    current_component: str | None,
) -> bool:
    if current_component not in TOTAL_ROW_SEGMENT_COMPONENTS:
        return False
    if "本期电量" in row_text or "总电量" in row_text:
        return False
    if any(keyword in row_text for keyword in IGNORE_ROW_KEYWORDS):
        return False

    numbers = row_numbers(tokens)
    if not numbers:
        return False

    if len(numbers) >= 2:
        return True

    labels = [normalize_label(token) for token in tokens if parse_decimal_token(token) is None]
    if len(numbers) == 1 and len(labels) == 1 and labels[0] in {"尖峰", "尖", "峰段", "峰", "平段", "平", "谷段", "谷", "深谷", "深"}:
        return True

    return False


def derive_quantity_candidates(
    quantity: Decimal | None,
    rate: Decimal | None,
    amount: Decimal | None,
) -> list[Decimal]:
    candidates: list[Decimal] = []
    if quantity is not None and quantity > 0:
        candidates.append(quantity)
    if rate is not None and amount is not None and rate != 0 and abs(rate) <= 5:
        derived = (amount / rate).copy_abs().quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        if derived > 0:
            candidates.append(derived)
    return candidates


def derive_rate_candidates(
    quantity: Decimal | None,
    rate: Decimal | None,
    amount: Decimal | None,
) -> list[Decimal]:
    candidates: list[Decimal] = []
    if rate is not None and abs(rate) <= 2:
        candidates.append(rate)
    if quantity is not None and amount is not None and quantity > 0:
        derived = (amount / quantity).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
        if derived <= 2:
            candidates.append(derived)
    return candidates


def choose_representative_quantity(values: list[Decimal]) -> Decimal:
    integers = [int(value) for value in values if value > 0]
    if not integers:
        return Decimal("0")

    integers.sort()
    clusters: list[list[int]] = []
    for value in integers:
        placed = False
        for cluster in clusters:
            center = cluster[len(cluster) // 2]
            if abs(value - center) <= max(5000, int(center * 0.03)):
                cluster.append(value)
                placed = True
                break
        if not placed:
            clusters.append([value])

    clusters.sort(key=lambda cluster: (len(cluster), sum(cluster) / len(cluster)), reverse=True)
    best = sorted(clusters[0])
    return Decimal(best[len(best) // 2])


def choose_representative_rate(values: list[Decimal]) -> Decimal:
    filtered = [value for value in values if abs(value) <= 2]
    if not filtered:
        return Decimal("0")

    scaled = [int((value * Decimal("1000000")).to_integral_value(rounding=ROUND_HALF_UP)) for value in filtered]
    scaled.sort()
    clusters: list[list[int]] = []
    for value in scaled:
        placed = False
        for cluster in clusters:
            center = cluster[len(cluster) // 2]
            if abs(value - center) <= max(5000, int(abs(center) * 0.1)):
                cluster.append(value)
                placed = True
                break
        if not placed:
            clusters.append([value])

    clusters.sort(key=lambda cluster: (len(cluster), sum(cluster) / len(cluster)), reverse=True)
    best = sorted(clusters[0])
    selected = Decimal(best[len(best) // 2]) / Decimal("1000000")
    return selected.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


def infer_next_segment(previous_segment: str | None) -> str | None:
    if previous_segment is None:
        return None

    index = SEGMENT_SEQUENCE.index(previous_segment)
    if index + 1 >= len(SEGMENT_SEQUENCE):
        return None
    return SEGMENT_SEQUENCE[index + 1]


def split_meter_blocks(flat_rows: list[str]) -> list[MeterBlock]:
    blocks: list[MeterBlock] = []
    current: MeterBlock | None = None

    for row in flat_rows:
        if "受电点" in row and "电能表编号" not in row and "表号" not in row:
            continue

        header = parse_meter_block_header(row)
        if header is not None:
            meter_id, tariff = header
            current = MeterBlock(meter_id=meter_id, tariff=tariff, rows=[row])
            blocks.append(current)
            continue

        if current is not None:
            current.rows.append(row)

    return blocks


def has_total_row_label(tokens: list[str], label: str) -> bool:
    text = normalize_label("".join(tokens))
    return row_has_total_token(tokens) and normalize_label(label) in text


def classify_meter_pricing_model(block: MeterBlock) -> str:
    has_retail_total = False
    has_trigger_total = False
    has_capacity_segment = False

    for row in block.rows:
        tokens = row_tokens(row)
        if not tokens:
            continue
        text = normalize_label("".join(tokens))
        segment = detect_segment_from_tokens(tokens)

        if has_total_row_label(tokens, "零售交易电费"):
            has_retail_total = True
        if any(has_total_row_label(tokens, label) for label in TOTAL_ROW_TRIGGER_LABELS):
            has_trigger_total = True
        if segment is not None and normalize_label("容量补偿电费") in text:
            has_capacity_segment = True

    if has_retail_total and has_trigger_total and has_capacity_segment:
        return "total_row_allocated"
    return "standard_segmented"


def likely_summary_only(page_rows: list[list[str]]) -> bool:
    flat_rows = " ".join(row for page in page_rows for row in page)
    return "账单概况" in flat_rows and "电费明细" not in flat_rows


def parse_total_fee(page_rows: list[list[str]]) -> Decimal | None:
    flat_rows = flatten_page_rows(page_rows)

    overview_fee = overview_total_fee(flat_rows)
    if overview_fee is not None:
        return overview_fee

    for index, row in enumerate(flat_rows):
        tokens = row_tokens(row)
        numbers = row_numbers(tokens)
        if "合计" in row and numbers:
            return numbers[-1]
        if "本期电费" in row and numbers:
            return numbers[-1]
        if "=总电费" in row and index + 1 < len(flat_rows):
            next_numbers = row_numbers(row_tokens(flat_rows[index + 1]))
            if next_numbers:
                return next_numbers[-1]

    return None


def ensure_meter(
    meters: dict[str, MeterAccumulator],
    current_meter_key: str | None,
    counter: list[int],
) -> str:
    if current_meter_key is not None:
        meters.setdefault(current_meter_key, MeterAccumulator())
        return current_meter_key

    counter[0] += 1
    synthetic_key = f"implicit-{counter[0]}"
    meters.setdefault(synthetic_key, MeterAccumulator())
    return synthetic_key


def parse_common_rate_row(
    meter: MeterAccumulator,
    *,
    tokens: list[str],
    row_text: str,
) -> bool:
    label_tokens = [token for token in tokens if not parse_decimal_token(token)]
    label_text = "".join(normalize_label(token) for token in label_tokens)
    if any(keyword in row_text for keyword in IGNORE_ROW_KEYWORDS):
        return False
    if "正向有功" in row_text or "正向无功" in row_text:
        return False

    if not any(normalize_label(candidate) in label_text for candidate in COMMON_COMPONENT_LABELS):
        return False

    numbers = row_numbers(tokens)
    if len(numbers) < 2:
        return False
    if len(numbers) > 4:
        return False

    rate = numbers[-2] if len(numbers) >= 3 else numbers[-1]
    meter.common_rate += rate
    return True


def parse_total_quantity_hint_row(meter: MeterAccumulator, *, tokens: list[str], row_text: str) -> bool:
    if "正向有功" in row_text or "正向无功" in row_text:
        return False
    if not row_has_total_token(tokens):
        return False

    numbers = row_numbers(tokens)
    if not numbers:
        return False

    candidate = numbers[0]
    if candidate <= 10:
        return False

    meter.total_quantity_hint = max(meter.total_quantity_hint, candidate)
    return True


def parse_segment_rate_row(
    meter: MeterAccumulator,
    *,
    tokens: list[str],
    row_text: str,
) -> bool:
    if any(keyword in row_text for keyword in IGNORE_ROW_KEYWORDS):
        return False
    if "正向有功" in row_text:
        return False
    if meter.current_component not in RATE_COMPONENTS:
        return False

    segment = detect_segment_from_tokens(tokens)
    if segment is None:
        return False

    numbers = row_numbers(tokens)
    if len(numbers) < 2:
        return False
    if len(numbers) > 4:
        return False

    quantity = numbers[0]
    rate = numbers[-2] if len(numbers) >= 3 else numbers[-1]
    meter.segment_rates[segment] += rate
    if meter.current_component not in NON_QUANTITY_COMPONENTS:
        meter.component_quantities[segment] = max(meter.component_quantities[segment], quantity)
    return True


def parse_detail_quantity_row(meter: MeterAccumulator, *, tokens: list[str], row_text: str) -> bool:
    if "正向有功" not in row_text:
        return False

    segment = detect_segment_from_tokens(tokens)
    if segment is None:
        return False

    numbers = row_numbers(tokens)
    if not numbers:
        return False

    quantity = numbers[-1]
    meter.detail_quantities[segment] += quantity
    return True


def extract_legacy_bill_record(
    *,
    folder_name: str,
    folder_path: str,
    source_pdf: str,
    page_rows: list[list[str]],
) -> tuple[dict[str, str] | None, str | None]:
    total_fee = parse_total_fee(page_rows)
    if total_fee is None:
        return None, "缺失应付电费"

    if likely_summary_only(page_rows):
        return None, "缺失分时电价明细"

    month, month_reason = safe_month_from_source_name(source_pdf)
    if month is None:
        return None, month_reason
    meters: dict[str, MeterAccumulator] = {}
    current_meter_key: str | None = None
    synthetic_counter = [0]
    pending_component: str | None = None

    for page in page_rows:
        for row in page:
            if not row.strip():
                continue

            tokens = row_tokens(row)

            meter_key = extract_meter_key(row)
            if meter_key is not None:
                current_meter_key = ensure_meter(meters, meter_key, synthetic_counter)
                meters[current_meter_key].current_component = pending_component
                continue

            component = detect_header_component(row)
            if component is not None:
                numbers = row_numbers(tokens)
                if current_meter_key is None and len(numbers) > 1:
                    continue
                pending_component = component
                if current_meter_key is not None:
                    current_meter_key = ensure_meter(meters, current_meter_key, synthetic_counter)
                    meters[current_meter_key].current_component = component

            if current_meter_key is None:
                continue

            meter = meters[current_meter_key]

            parse_total_quantity_hint_row(meter, tokens=tokens, row_text=row)

            if parse_detail_quantity_row(meter, tokens=tokens, row_text=row):
                continue

            if parse_segment_rate_row(meter, tokens=tokens, row_text=row):
                pending_component = None
                continue
            if parse_common_rate_row(meter, tokens=tokens, row_text=row):
                pending_component = None
                continue

    bill_quantities = {segment: Decimal("0") for segment in SEGMENTS}
    bill_costs = {segment: Decimal("0") for segment in SEGMENTS}

    for meter in meters.values():
        has_rate_info = bool(meter.common_rate) or any(bool(value) for value in meter.segment_rates.values())
        if not has_rate_info:
            continue
        quantities = meter.chosen_quantities()
        if not any(value != 0 for value in quantities.values()):
            continue

        for segment in SEGMENTS:
            quantity = quantities[segment]
            if quantity == 0:
                continue
            rate = meter.common_rate + meter.segment_rates[segment]
            if rate == 0:
                return None, "缺失分时电价明细"
            bill_quantities[segment] += quantity
            bill_costs[segment] += quantity * rate

    if not any(value != 0 for value in bill_quantities.values()):
        return None, "缺失分时电价明细"

    record: dict[str, str] = {
        "folder_name": folder_name,
        "folder_path": folder_path,
        "provider": "sgcc",
        "month": month,
        "source_pdf": source_pdf,
        "total_fee": decimal_to_str(total_fee),
        "total_quantity": decimal_to_str(sum(bill_quantities.values(), Decimal("0"))),
    }

    for segment in SEGMENTS:
        quantity = bill_quantities[segment]
        if quantity == 0:
            record[f"{segment}电量"] = "0"
            record[f"{segment}电价"] = "0"
            continue
        merged_rate = bill_costs[segment] / quantity
        record[f"{segment}电量"] = decimal_to_str(quantity)
        record[f"{segment}电价"] = decimal_to_str(merged_rate, places=6)

    return record, None


def extract_standard_meter(
    block: MeterBlock,
) -> tuple[dict[str, Decimal] | None, dict[str, Decimal] | None, str | None]:
    meter = MeterAccumulator()

    for row in block.rows:
        if not row.strip():
            continue

        tokens = row_tokens(row)
        component = detect_header_component(row)
        if component is not None:
            meter.current_component = component

        parse_total_quantity_hint_row(meter, tokens=tokens, row_text=row)

        if parse_detail_quantity_row(meter, tokens=tokens, row_text=row):
            continue
        if parse_segment_rate_row(meter, tokens=tokens, row_text=row):
            continue
        if parse_common_rate_row(meter, tokens=tokens, row_text=row):
            continue

    quantities = meter.chosen_quantities()
    rates = {segment: Decimal("0") for segment in SEGMENTS}

    if not any(value != 0 for value in quantities.values()):
        if not meter.common_rate and not any(value != 0 for value in meter.segment_rates.values()):
            return quantities, rates, None
        return None, None, "缺失分时电价明细"

    for segment in SEGMENTS:
        quantity = quantities[segment]
        if quantity == 0:
            continue
        rate = meter.common_rate + meter.segment_rates[segment]
        if rate == 0:
            return None, None, "缺失分时电价明细"
        rates[segment] = rate.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)

    return quantities, rates, None


def collect_block_evidence(block: MeterBlock) -> SegmentEvidence:
    evidence = SegmentEvidence()
    current_component: str | None = None
    previous_segment: str | None = None
    pending_common_label: str | None = None

    for row in block.rows:
        tokens = row_tokens(row)
        if not tokens:
            continue
        text = normalize_label("".join(tokens))
        matched_common_row = False
        quantity, rate, amount = extract_quantity_rate_amount(tokens)

        if "正向有功" in row and not is_total_quantity_row(row):
            segment = detect_segment_from_tokens(tokens)
            numbers = row_numbers(tokens)
            if segment is not None and numbers:
                evidence.has_direct_quantity_rows = True
                evidence.quantity_candidates[segment].append(numbers[-1])
            continue

        direct_common_label: str | None = None

        for label in TOTAL_ROW_COMMON_LABELS:
            normalized_label = normalize_label(label)
            if normalized_label not in text:
                continue
            direct_common_label = normalized_label
            if not row_has_total_token(tokens):
                continue
            if normalized_label == normalize_label("电量电费") and normalize_label("输配电量电费") not in text:
                continue

            for candidate in derive_rate_candidates(quantity, rate, amount):
                evidence.common_rate_candidates[normalized_label].append(candidate)
            matched_common_row = True
            break

        if matched_common_row:
            pending_common_label = None
            continue

        if direct_common_label is not None:
            pending_common_label = direct_common_label
            continue

        if pending_common_label is not None and row_has_total_token(tokens):
            for candidate in derive_rate_candidates(quantity, rate, amount):
                evidence.common_rate_candidates[pending_common_label].append(candidate)
            pending_common_label = None
            continue

        pending_common_label = None

        for component in TOTAL_ROW_SEGMENT_COMPONENTS:
            normalized_component = normalize_label(component)
            if normalized_component in text and "峰谷损益" not in text:
                current_component = component
                previous_segment = None
                break

        segment = detect_segment_from_tokens(tokens)

        if current_component is None:
            continue

        if (
            segment is None
            and tokens
            and parse_decimal_token(tokens[0]) is not None
            and (quantity is not None or rate is not None or amount is not None)
        ):
            segment = infer_next_segment(previous_segment)
        if segment is None:
            continue

        if not evidence.has_direct_quantity_rows:
            for candidate in derive_quantity_candidates(quantity, rate, amount):
                evidence.quantity_candidates[segment].append(candidate)
        for candidate in derive_rate_candidates(quantity, rate, amount):
            evidence.component_rate_candidates[current_component][segment].append(candidate)
        previous_segment = segment

    return evidence


def build_fallback_component_rates(evidences: list[SegmentEvidence]) -> dict[str, dict[str, Decimal]]:
    aggregate: dict[str, dict[str, list[Decimal]]] = {
        component: {segment: [] for segment in SEGMENTS} for component in TOTAL_ROW_SEGMENT_COMPONENTS
    }

    for evidence in evidences:
        for component in TOTAL_ROW_SEGMENT_COMPONENTS:
            for segment in SEGMENTS:
                aggregate[component][segment].extend(evidence.component_rate_candidates[component][segment])

    return {
        component: {
            segment: choose_representative_rate(aggregate[component][segment]) for segment in SEGMENTS
        }
        for component in TOTAL_ROW_SEGMENT_COMPONENTS
    }


def build_fallback_common_rates(evidences: list[SegmentEvidence]) -> dict[str, Decimal]:
    aggregate: dict[str, list[Decimal]] = defaultdict(list)
    for evidence in evidences:
        for label, values in evidence.common_rate_candidates.items():
            aggregate[label].extend(values)
    return {label: choose_representative_rate(values) for label, values in aggregate.items()}


def meter_quantities(evidence: SegmentEvidence) -> dict[str, Decimal]:
    return {
        segment: choose_representative_quantity(evidence.quantity_candidates[segment]) for segment in SEGMENTS
    }


def meter_common_rate(evidence: SegmentEvidence, fallback_common: dict[str, Decimal]) -> Decimal:
    total = Decimal("0")
    for label in TOTAL_ROW_COMMON_LABELS:
        normalized_label = normalize_label(label)
        values = evidence.common_rate_candidates.get(normalized_label, [])
        rate = choose_representative_rate(values) if values else fallback_common.get(normalized_label, Decimal("0"))
        total += rate
    return total.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)


def meter_segment_rates(
    evidence: SegmentEvidence,
    fallback_component_rates: dict[str, dict[str, Decimal]],
) -> dict[str, Decimal]:
    output: dict[str, Decimal] = {}
    for segment in SEGMENTS:
        total = Decimal("0")
        for component in TOTAL_ROW_SEGMENT_COMPONENTS:
            values = evidence.component_rate_candidates[component][segment]
            fallback_rate = fallback_component_rates.get(component, {}).get(segment, Decimal("0"))
            rate = choose_representative_rate(values) if values else fallback_rate
            total += rate
        output[segment] = total.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    return output


def extract_total_row_allocated_meter(
    block: MeterBlock,
    *,
    fallback_component_rates: dict[str, dict[str, Decimal]],
    fallback_common: dict[str, Decimal],
) -> tuple[dict[str, Decimal] | None, dict[str, Decimal] | None, str | None]:
    evidence = collect_block_evidence(block)
    quantities = meter_quantities(evidence)
    rates = {segment: Decimal("0") for segment in SEGMENTS}

    if not any(value != 0 for value in quantities.values()):
        return quantities, rates, None

    common_rate = meter_common_rate(evidence, fallback_common)
    component_rates = meter_segment_rates(evidence, fallback_component_rates)

    for segment in SEGMENTS:
        quantity = quantities[segment]
        if quantity == 0:
            continue
        rate = common_rate + component_rates[segment]
        if rate == 0:
            return None, None, "缺失分时电价明细"
        rates[segment] = rate.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)

    return quantities, rates, None


def text_pdf_segment_from_overview(
    rows: list[str],
    total_quantity: Decimal,
) -> str | None:
    segment_quantities = overview_segment_quantities(rows)
    non_zero = [segment for segment, quantity in segment_quantities.items() if quantity != 0]
    if len(non_zero) == 1 and segment_quantities[non_zero[0]] == total_quantity:
        return non_zero[0]
    return None


def text_pdf_market_cumulative_quantity(rows: list[str]) -> Decimal | None:
    candidates: list[Decimal] = []
    for row in rows:
        normalized = normalize_label(row)
        if "市场化交易电费" not in normalized and "零售交易电费" not in normalized:
            continue
        groups = numeric_groups_from_row(trim_analysis_suffix(row))
        if len(groups) < 3 or abs(groups[1]) > 5:
            continue
        quantity = groups[0]
        if quantity > 0:
            candidates.append(quantity)
    if not candidates:
        for index, row in enumerate(rows):
            normalized = normalize_label(row)
            if "总" not in normalized:
                continue
            if "线损费用" not in normalized and "市场化交易电费" not in normalized and "零售交易电费" not in normalized:
                continue
            window = rows[max(0, index - 1) : min(len(rows), index + 2)]
            for item in window:
                groups = numeric_groups_from_row(trim_analysis_suffix(item))
                for value in groups:
                    if value > 0:
                        candidates.append(value)
    if not candidates:
        return None
    return max(candidates)


def text_pdf_rate_amount_total(
    rows: list[str],
    total_quantity: Decimal,
) -> Decimal | None:
    core_components = [
        overview_amount_for_label(rows, "市场化交易电费"),
        overview_amount_for_label(rows, "上网环节线损费用"),
        overview_amount_for_label(rows, "电度输配电费"),
        overview_amount_for_label(rows, "政府性基金及附加"),
    ]
    system_total = overview_amount_for_label(rows, "系统运行费")
    if system_total is None:
        system_components = [
            overview_amount_for_label(rows, "抽水蓄能容量电费折合度电水平"),
            overview_amount_for_label(rows, "上网环节线损代理采购损益折合度电水平"),
            overview_amount_for_label(rows, "电价交叉补贴新增损益折合度电水平"),
            overview_amount_for_label(rows, "煤电容量电费折合度电水平"),
            overview_amount_for_label(rows, "辅助服务费用折合度电水平"),
            overview_amount_for_label(rows, "新能源机制电量差价电费折合度电水平"),
            overview_amount_for_label(rows, "其他费用折合度电水平"),
            overview_amount_for_label(rows, "峰谷分时电价损益折合度电水平"),
        ]
        present_system_components = [value for value in system_components if value is not None]
        if present_system_components:
            system_total = sum(present_system_components, Decimal("0"))

    if total_quantity == 0 or system_total is None or any(value is None for value in core_components):
        return None
    return sum((value for value in core_components if value is not None), system_total)


def extract_text_pdf_overview_bill_record(
    *,
    folder_name: str,
    folder_path: str,
    source_pdf: str,
    page_rows: list[list[str]],
) -> tuple[dict[str, str] | None, str | None]:
    flat_rows = flatten_page_rows(page_rows)
    flat_text = normalize_label("".join(flat_rows))
    if (
        "电费账单" not in flat_text
        and ("本期电量" not in flat_text or "本期电费" not in flat_text)
    ):
        return None, "not_text_pdf_overview"

    total_quantity = overview_total_quantity(flat_rows)
    total_fee = overview_total_fee(flat_rows)
    if total_quantity is None:
        return None, "not_text_pdf_overview"
    if total_fee is None:
        return None, "not_text_pdf_overview"

    segment = text_pdf_segment_from_overview(flat_rows, total_quantity)
    if segment is None:
        return None, "not_text_pdf_overview"

    rate_amount_total = text_pdf_rate_amount_total(flat_rows, total_quantity)
    if rate_amount_total is None:
        return None, "缺失分时电价明细"

    month = overview_billing_period_month(flat_rows)
    month_reason = None
    if month is None:
        month, month_reason = safe_month_from_source_name(source_pdf)
    if month is None:
        return None, month_reason

    record: dict[str, str] = {
        "folder_name": folder_name,
        "folder_path": folder_path,
        "provider": "sgcc",
        "month": month,
        "source_pdf": source_pdf,
        "customer_name": overview_customer_name(flat_rows) or "",
        "total_fee": decimal_to_str(total_fee),
        "total_quantity": decimal_to_str(total_quantity),
        "market_cumulative_quantity": decimal_to_str(text_pdf_market_cumulative_quantity(flat_rows) or Decimal("0")),
    }

    for current_segment in SEGMENTS:
        if current_segment != segment:
            record[f"{current_segment}电量"] = "0"
            record[f"{current_segment}电价"] = "0"
            continue
        record[f"{current_segment}电量"] = decimal_to_str(total_quantity)
        record[f"{current_segment}电价"] = decimal_to_str(rate_amount_total / total_quantity, places=6)

    return record, None


def extract_bill_record(
    *,
    folder_name: str,
    folder_path: str,
    source_pdf: str,
    page_rows: list[list[str]],
) -> tuple[dict[str, str] | None, str | None]:
    text_pdf_record, text_pdf_reason = extract_text_pdf_overview_bill_record(
        folder_name=folder_name,
        folder_path=folder_path,
        source_pdf=source_pdf,
        page_rows=page_rows,
    )
    if text_pdf_record is not None or text_pdf_reason != "not_text_pdf_overview":
        return text_pdf_record, text_pdf_reason

    total_fee = parse_total_fee(page_rows)
    if total_fee is None:
        return None, "缺失应付电费"

    if likely_summary_only(page_rows):
        return None, "缺失分时电价明细"

    month, month_reason = safe_month_from_source_name(source_pdf)
    if month is None:
        return None, month_reason
    flat_rows = [row for page in page_rows for row in page]
    blocks = split_meter_blocks(flat_rows)
    if not blocks:
        return extract_legacy_bill_record(
            folder_name=folder_name,
            folder_path=folder_path,
            source_pdf=source_pdf,
            page_rows=page_rows,
        )

    block_models = [(block, classify_meter_pricing_model(block)) for block in blocks]
    allocated_evidences = [
        collect_block_evidence(block)
        for block, model in block_models
        if model == "total_row_allocated"
    ]
    fallback_component_rates = build_fallback_component_rates(allocated_evidences)
    fallback_common = build_fallback_common_rates(allocated_evidences)

    bill_quantities = {segment: Decimal("0") for segment in SEGMENTS}
    bill_costs = {segment: Decimal("0") for segment in SEGMENTS}
    processed_blocks = 0

    for block, model in block_models:
        if model == "total_row_allocated":
            quantities, rates, reason = extract_total_row_allocated_meter(
                block,
                fallback_component_rates=fallback_component_rates,
                fallback_common=fallback_common,
            )
        else:
            quantities, rates, reason = extract_standard_meter(block)

        if reason is not None:
            return None, reason
        assert quantities is not None
        assert rates is not None
        if not any(value != 0 for value in quantities.values()):
            continue

        processed_blocks += 1
        for segment in SEGMENTS:
            quantity = quantities[segment]
            if quantity == 0:
                continue
            bill_quantities[segment] += quantity
            bill_costs[segment] += quantity * rates[segment]

    if processed_blocks == 0:
        return extract_legacy_bill_record(
            folder_name=folder_name,
            folder_path=folder_path,
            source_pdf=source_pdf,
            page_rows=page_rows,
        )

    record: dict[str, str] = {
        "folder_name": folder_name,
        "folder_path": folder_path,
        "provider": "sgcc",
        "month": month,
        "source_pdf": source_pdf,
        "total_fee": decimal_to_str(total_fee),
        "total_quantity": decimal_to_str(sum(bill_quantities.values(), Decimal("0"))),
    }

    for segment in SEGMENTS:
        quantity = bill_quantities[segment]
        if quantity == 0:
            record[f"{segment}电量"] = "0"
            record[f"{segment}电价"] = "0"
            continue
        merged_rate = bill_costs[segment] / quantity
        record[f"{segment}电量"] = decimal_to_str(quantity)
        record[f"{segment}电价"] = decimal_to_str(merged_rate, places=6)

    return record, None


def build_ocr_engine():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def render_text_pdf_page_rows(path: Path) -> list[list[str]]:
    if shutil.which("pdftotext") is None:
        return []

    with tempfile.NamedTemporaryFile(suffix=".tsv") as handle:
        result = subprocess.run(
            ["pdftotext", "-tsv", str(path), handle.name],
            check=False,
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            return []

        pages: dict[int, list[OCRLine]] = defaultdict(list)
        with Path(handle.name).open(newline="", encoding="utf-8") as tsv_handle:
            reader = csv.DictReader(tsv_handle, delimiter="\t")
            for row in reader:
                if row.get("level") != "5":
                    continue
                text = (row.get("text") or "").strip()
                if not text or text == "###PAGE###":
                    continue
                try:
                    page_num = int(row["page_num"])
                    x = float(row["left"])
                    y = float(row["top"])
                    height = float(row["height"])
                except (KeyError, ValueError):
                    continue
                if y < 0 or height > TEXT_PDF_MAX_WORD_HEIGHT:
                    continue
                pages[page_num].append(OCRLine(text=text, x=x, y=y))

    page_rows = [
        merge_rows(lines, y_tolerance=TEXT_PDF_Y_TOLERANCE)
        for _page_num, lines in sorted(pages.items())
        if lines
    ]
    flat_text = "".join(flatten_page_rows(page_rows))
    normalized_flat_text = normalize_label(flat_text)
    if (
        "电费账单" not in normalized_flat_text
        and "账单详情" not in normalized_flat_text
        and "电费明细" not in normalized_flat_text
        and ("本期电量" not in normalized_flat_text or "本期电费" not in normalized_flat_text)
    ):
        return []
    return page_rows


def merge_rows(lines: Iterable[OCRLine], *, y_tolerance: float) -> list[str]:
    grouped: list[list[OCRLine]] = []
    for line in sorted(lines, key=lambda item: (item.y, item.x)):
        if not grouped or abs(grouped[-1][-1].y - line.y) > y_tolerance:
            grouped.append([line])
            continue
        grouped[-1].append(line)

    return [" | ".join(item.text for item in sorted(group, key=lambda item: item.x)) for group in grouped]


def render_ocr_lines_for_image(image, ocr_engine) -> list[OCRLine]:
    result, _ = ocr_engine(image)
    rows: list[OCRLine] = []
    for item in result or []:
        box, text, _score = item
        xs = [point[0] for point in box]
        ys = [point[1] for point in box]
        rows.append(OCRLine(text=text, x=sum(xs) / len(xs), y=sum(ys) / len(ys)))
    return rows


def render_page_rows(path: Path, *, scale: float, ocr_engine) -> list[list[str]]:
    suffix = path.suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValueError(f"Unsupported input file: {path}")

    if suffix == ".pdf":
        text_rows = render_text_pdf_page_rows(path)
        if text_rows:
            return text_rows

        import pypdfium2 as pdfium

        if ocr_engine is None:
            ocr_engine = build_ocr_engine()

        document = pdfium.PdfDocument(str(path))
        pages: list[list[str]] = []
        for index in range(len(document)):
            image = document[index].render(scale=scale).to_pil()
            lines = render_ocr_lines_for_image(image, ocr_engine)
            pages.append(merge_rows(lines, y_tolerance=16))
        return pages

    from PIL import Image

    image = Image.open(path)
    lines = render_ocr_lines_for_image(image, ocr_engine)
    return [merge_rows(lines, y_tolerance=12)]


def read_manifest(manifest_path: Path) -> list[dict[str, str]]:
    with manifest_path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        serialized_rows: list[dict[str, str]] = []
        for row in rows:
            serialized = {field: row.get(field, "") for field in fieldnames}
            if "month" in serialized and serialized["month"]:
                serialized["month"] = render_csv_month(serialized["month"])
            serialized_rows.append(serialized)
        writer.writerows(serialized_rows)


def iter_supported_files(folder_path: Path) -> Iterable[Path]:
    for child in sorted(folder_path.iterdir()):
        if child.is_file() and child.suffix.lower() in SUPPORTED_SUFFIXES:
            yield child


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract State Grid bill rows into CSV files.")
    parser.add_argument("--manifest", required=True, help="Manifest CSV generated by scan_packages.py")
    parser.add_argument("--raw-output", required=True, help="Where to write raw extracted rows CSV")
    parser.add_argument("--skipped-output", required=True, help="Where to write skipped rows CSV")
    parser.add_argument("--scale", type=float, default=4.0, help="PDF render scale for OCR")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    manifest_rows = read_manifest(Path(args.manifest))
    raw_output_path = Path(args.raw_output).expanduser().resolve()
    ocr_engine = None

    raw_rows: list[dict[str, str]] = []
    skipped_rows: list[dict[str, str]] = []
    raw_columns = [
        "folder_name",
        "folder_path",
        "provider",
        "month",
        "source_pdf",
        "customer_name",
        "total_fee",
        "total_quantity",
        "market_cumulative_quantity",
    ] + [item for segment in SEGMENTS for item in (f"{segment}电量", f"{segment}电价")]
    skipped_columns = ["folder_name", "folder_path", "source_pdf", "reason"]

    for package in manifest_rows:
        folder_name = package["folder_name"]
        folder_path = Path(package["folder_path"])
        for source_path in iter_supported_files(folder_path):
            if ocr_engine is None and source_path.suffix.lower() != ".pdf":
                ocr_engine = build_ocr_engine()
            pages = render_page_rows(source_path, scale=args.scale, ocr_engine=ocr_engine)
            record, reason = extract_bill_record(
                folder_name=folder_name,
                folder_path=str(folder_path),
                source_pdf=source_path.name,
                page_rows=pages,
            )
            if reason is None:
                assert record is not None
                raw_rows.append(record)
            else:
                skipped_rows.append(
                    {
                        "folder_name": folder_name,
                        "folder_path": str(folder_path),
                        "source_pdf": source_path.name,
                        "reason": reason,
                    }
                )

    write_csv(raw_output_path, raw_columns, raw_rows)
    write_csv(Path(args.skipped_output), skipped_columns, skipped_rows)


if __name__ == "__main__":
    main()
