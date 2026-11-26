#!/usr/bin/env python3
"""Rename travel reimbursement PDFs using fixed Chinese naming rules."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple


SCRIPT_DIR = Path(__file__).resolve().parent
SWIFT_SOURCE = SCRIPT_DIR / "extract_pdf_text.swift"
SWIFT_BINARY = SCRIPT_DIR / ".extract_pdf_text_bin"

TRAVEL_TYPES = {"滴滴", "地铁", "通行费", "机票", "行程单", "个人登机凭证", "高铁"}
CITY_LIKE_TYPES = {"酒店", "酒店-专票", "水单"}

CITY_ALIASES = {
    "北京": ["北京", "北京市", "首都机场", "大兴机场", "PEK", "PKX"],
    "上海": ["上海", "上海市", "虹桥", "浦东", "SHA", "PVG"],
    "广州": ["广州", "广州市", "白云机场", "CAN"],
    "深圳": [
        "深圳",
        "深圳市",
        "福田",
        "福田区",
        "宝安",
        "宝安区",
        "福永",
        "景田",
        "东门",
        "深圳宝安国际机场",
        "南头",
        "鹤洲",
        "鹤洲B",
        "SZX",
    ],
    "珠海": ["珠海", "珠海市", "横琴", "ZUH"],
    "西宁": ["西宁", "西宁市", "西宁站", "西宁曹家堡", "曹家堡", "XNN"],
    "德令哈": ["德令哈", "德令哈市", "德令哈站", "Delingha"],
    "成都": ["成都", "成都市", "双流", "天府机场", "CTU", "TFU"],
    "杭州": ["杭州", "杭州市", "萧山机场", "HGH"],
    "南京": ["南京", "南京市", "禄口机场", "NKG"],
    "武汉": ["武汉", "武汉市", "天河机场", "WUH"],
    "长沙": ["长沙", "长沙市", "黄花机场", "CSX"],
    "厦门": ["厦门", "厦门市", "高崎机场", "XMN"],
    "青岛": ["青岛", "青岛市", "胶东机场", "TAO"],
    "郑州": ["郑州", "郑州市", "新郑机场", "CGO"],
    "昆明": ["昆明", "昆明市", "长水机场", "KMG"],
    "海口": ["海口", "海口市", "美兰机场", "HAK"],
    "三亚": ["三亚", "三亚市", "凤凰机场", "SYX"],
    "重庆": ["重庆", "重庆市", "江北机场", "CKG"],
    "拉萨": ["拉萨", "拉萨市", "贡嘎机场", "LXA"],
    "乌鲁木齐": ["乌鲁木齐", "乌鲁木齐市", "地窝堡", "URC"],
}

ALIAS_TO_CANONICAL: List[Tuple[str, str]] = sorted(
    [(alias, canonical) for canonical, aliases in CITY_ALIASES.items() for alias in aliases],
    key=lambda item: len(item[0]),
    reverse=True,
)

EXCLUDED_HOTEL_LINE_MARKERS = (
    "购买方地址",
    "购方开户银行",
    "购买方信息",
    "买 名称",
    "销售方地址",
    "销方开户银行",
    "公司地址",
    "开户地址",
    "开户银行",
    "销售方信息",
)


class DocumentInfo:
    def __init__(
        self,
        path: Path,
        text: str,
        invoice_type: Optional[str],
        confidence: float,
        place1: Optional[str],
        place2: Optional[str],
        travel_date: Optional[str],
    ) -> None:
        self.path = path
        self.text = text
        self.invoice_type = invoice_type
        self.confidence = confidence
        self.place1 = place1
        self.place2 = place2
        self.travel_date = travel_date


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def compact_text(text: str) -> str:
    return re.sub(r"\s+", "", text)


def canonicalize_place(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None

    text = str(raw).strip()
    if not text:
        return None

    for alias, canonical in ALIAS_TO_CANONICAL:
        if alias.isascii():
            if alias.upper() in text.upper():
                return canonical
        elif alias in text:
            return canonical

    match = re.search(r"([\u4e00-\u9fff]{2,8})(?:市|站|机场)", text)
    if match:
        return match.group(1)

    match = re.search(r"([\u4e00-\u9fff]{2,8})", text)
    if match:
        return match.group(1)

    return None


def find_places_in_text(text: str) -> List[str]:
    matches: List[Tuple[int, str]] = []
    for alias, canonical in ALIAS_TO_CANONICAL:
        position = text.upper().find(alias.upper()) if alias.isascii() else text.find(alias)
        if position >= 0:
            matches.append((position, canonical))

    ordered: List[str] = []
    seen: Set[str] = set()
    for _, canonical in sorted(matches, key=lambda item: item[0]):
        if canonical not in seen:
            seen.add(canonical)
            ordered.append(canonical)
    return ordered


def extract_filename_places(filename: str) -> List[str]:
    return find_places_in_text(Path(filename).stem)


def find_stations_in_text(text: str) -> List[str]:
    ordered: List[str] = []
    seen: Set[str] = set()

    for match in re.finditer(r"([\u4e00-\u9fff]{2,12})站", text):
        station = match.group(1).strip()
        if station and station not in seen:
            seen.add(station)
            ordered.append(station)

    return ordered


def detect_invoice_type(filename: str, text: str) -> Tuple[Optional[str], float]:
    stem = Path(filename).stem
    compact = compact_text(text)
    merged = f"{stem}\n{text}"

    if "酒店-专票" in stem or ("专用发票" in compact and ("住宿" in compact or "代订住宿" in compact)):
        return "酒店-专票", 0.95

    if "电子发票（铁路电子客票）" in compact or "铁路电子客票" in compact or "电子客票号" in compact:
        return "高铁", 0.98

    if "电子登机凭证" in compact or "BOARDINGPASS" in compact or "登机牌" in compact:
        return "个人登机凭证", 0.96

    if "滴滴出行-行程单" in compact or ("滴滴出行" in compact and "行程单" in compact):
        return "行程单", 0.96

    if "航空运输电子客票行程单" in compact:
        return "行程单", 0.94

    if "代订机票" in compact or ("机票" in stem and re.search(r"[\u4e00-\u9fff]{2,8}-[\u4e00-\u9fff]{2,8}", merged)):
        return "机票", 0.94

    if "滴滴" in merged or "客运服务费" in compact:
        return "滴滴", 0.92

    if "城市轨道交通" in compact or ("地铁" in stem and "酒店" not in stem):
        return "地铁", 0.9

    if "通行费" in compact or "ETC" in compact or re.search(r"代收通行.{0,30}费", compact):
        return "通行费", 0.9

    folio_keywords = (
        "水单",
        "结账单",
        "宾客账单",
        "账单明细",
        "消费明细",
        "入住日期",
        "离店日期",
        "房号",
    )
    if (
        "水单" in stem
        or "结账单" in compact
        or ("付款合计" in compact and "消费合计" in compact)
        or (any(keyword in compact for keyword in folio_keywords) and "发票号码" not in compact)
        or (re.search(r"\d+(?:\.\d{1,2})?[\u4e00-\u9fff]*酒店管理有限公司", stem) and "发票号码" not in compact)
    ):
        return "水单", 0.9

    if "住宿" in compact or "酒店" in compact:
        return "酒店", 0.9

    return None, 0.0


def _find_route(text: str) -> Tuple[Optional[str], Optional[str]]:
    compact = compact_text(text)

    match = re.search(r"出发地[:：]?([\u4e00-\u9fffA-Za-z]{2,20}).{0,80}?到达地[:：]?([\u4e00-\u9fffA-Za-z]{2,20})", compact)
    if match:
        return canonicalize_place(match.group(1)), canonicalize_place(match.group(2))

    match = re.search(r"([\u4e00-\u9fffA-Za-z]{2,20})-([\u4e00-\u9fffA-Za-z]{2,20})", text)
    if match:
        return canonicalize_place(match.group(1)), canonicalize_place(match.group(2))

    return None, None


def _extract_mmdd(text: str) -> Optional[str]:
    matches = re.findall(r"(\d{4})年(\d{2})月(\d{2})日", text)
    if matches:
        _, month, day = matches[-1]
        return f"{month}{day}"

    match = re.search(r"(\d{2})-(\d{2})", text)
    if match:
        return f"{match.group(1)}{match.group(2)}"

    return None


def _extract_stay_mmdd(text: str, filename: str) -> Optional[str]:
    merged = f"{filename}\n{text}"
    compact = compact_text(merged)

    marker_patterns = (
        r"(?:入住|抵店|到店|入店|入离日期|住宿日期|住店日期|营业日期|房费日期|账单日期)[^\d]{0,20}(\d{4})[年./-]?(\d{1,2})[月./-]?(\d{1,2})",
        r"(?:入住|抵店|到店|入店|入离日期|住宿日期|住店日期|营业日期|房费日期|账单日期)[^\d]{0,20}(\d{2})[./-](\d{1,2})",
    )
    for pattern in marker_patterns:
        match = re.search(pattern, compact)
        if not match:
            continue
        if len(match.groups()) == 3:
            _, month, day = match.groups()
        else:
            month, day = match.groups()
        return f"{int(month):02d}{int(day):02d}"

    context_patterns = (
        r"结账单(\d{4})(\d{2})(\d{2})",
        r"水单[-_]?[\u4e00-\u9fff]{0,8}[-_]?(\d{2})(\d{2})",
        r"酒店[-_]?[\u4e00-\u9fff]{0,8}[-_]?(\d{2})(\d{2})",
        r"(\d{4})年(\d{1,2})月(\d{1,2})日",
        r"(\d{4})[./-](\d{1,2})[./-](\d{1,2})",
        r"(\d{4})(\d{2})(\d{2})",
    )
    for pattern in context_patterns:
        match = re.search(pattern, compact)
        if not match:
            continue
        groups = match.groups()
        if len(groups) == 3:
            _, month, day = groups
        else:
            month, day = groups
        return f"{int(month):02d}{int(day):02d}"

    return None


def _extract_rail_details(text: str, filename: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    stations = find_stations_in_text(text)
    if len(stations) >= 2:
        return stations[0], stations[1], _extract_mmdd(text)

    filename_places = extract_filename_places(filename)
    if len(filename_places) >= 2:
        return filename_places[0], filename_places[1], _extract_mmdd(text)

    return None, None, _extract_mmdd(text)


def _extract_didi_departure(text: str, filename: str) -> Optional[str]:
    section = text
    for marker in ("出行人", "序号"):
        if marker in text:
            section = text.split(marker, 1)[1]
            break

    places = find_places_in_text(section)
    if places:
        return places[0]

    filename_places = extract_filename_places(filename)
    return filename_places[0] if filename_places else None


def _extract_subway_city(text: str, filename: str) -> Optional[str]:
    for line in text.splitlines():
        if "地铁集团" in line or "税务局" in line:
            city = canonicalize_place(line)
            if city:
                return city

    places = find_places_in_text(text)
    if places:
        return places[0]

    filename_places = extract_filename_places(filename)
    return filename_places[0] if filename_places else None


def _extract_toll_departure(text: str, filename: str) -> Optional[str]:
    compact = compact_text(text)
    for pattern in (
        r"入口[:：]([\u4e00-\u9fffA-Za-z0-9-]{2,40}?站)",
        r"\d{4}-\d{2}-\d{2}\d{2}:\d{2}:\d{2}([\u4e00-\u9fffA-Za-z0-9-]{2,40}?站)",
    ):
        match = re.search(pattern, compact)
        if match:
            city = canonicalize_place(match.group(1))
            if city:
                return city

    match = re.search(r"通行费([\u4e00-\u9fff]{2,12})-", compact)
    if match:
        return canonicalize_place(match.group(1))

    match = re.search(r"\[([\u4e00-\u9fff]{2,12})\d{8,}", compact)
    if match:
        return canonicalize_place(match.group(1))

    for line in text.splitlines():
        stripped = line.strip()
        if ("入口" in stripped or "出口" in stripped or "站入" in stripped or "站出" in stripped) and "站" in stripped:
            places = find_places_in_text(stripped)
            if places:
                return places[0]

    for line in text.splitlines():
        if "通行费" in line or "流水号" in line:
            match = re.search(r"([\u4e00-\u9fff]{2,12})-", line)
            if match:
                return canonicalize_place(match.group(1))

    places = find_places_in_text(text)
    if places:
        return places[0]

    filename_places = extract_filename_places(filename)
    return filename_places[0] if filename_places else None


def _extract_hotel_city(invoice_type: str, filename: str, text: str) -> Optional[str]:
    filename_places = extract_filename_places(filename)

    priority_lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if any(marker in stripped for marker in EXCLUDED_HOTEL_LINE_MARKERS):
            continue
        if any(keyword in stripped for keyword in ("酒店", "住宿", "入住", "离店", "结账单", "订单", "入离日期")):
            priority_lines.append(stripped)

    for line in priority_lines:
        places = find_places_in_text(line)
        if places:
            return places[0]

    compact = compact_text(text)
    match = re.search(r"([\u4e00-\u9fff]{2,12})酒店", compact)
    if match:
        city = canonicalize_place(match.group(1))
        if city:
            return city

    if filename_places:
        return filename_places[0]

    if invoice_type == "酒店-专票":
        return None

    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not any(marker in stripped for marker in EXCLUDED_HOTEL_LINE_MARKERS):
            city = canonicalize_place(stripped)
            if city:
                return city

    return None


def extract_details(invoice_type: str, filename: str, text: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
    if invoice_type == "高铁":
        return _extract_rail_details(text, filename)

    if invoice_type == "机票":
        departure, destination = _find_route(text)
        if departure:
            return departure, destination, None
        filename_places = extract_filename_places(filename)
        if len(filename_places) >= 2:
            return filename_places[0], filename_places[1], None
        return (filename_places[0], None, None) if filename_places else (None, None, None)

    if invoice_type == "个人登机凭证":
        departure, _ = _find_route(text)
        if departure:
            return departure, None, None
        filename_places = extract_filename_places(filename)
        return (filename_places[0], None, None) if filename_places else (None, None, None)

    if invoice_type in {"滴滴", "行程单"}:
        return _extract_didi_departure(text, filename), None, None

    if invoice_type == "地铁":
        return _extract_subway_city(text, filename), None, None

    if invoice_type == "通行费":
        return _extract_toll_departure(text, filename), None, None

    if invoice_type in CITY_LIKE_TYPES:
        return _extract_hotel_city(invoice_type, filename, text), None, _extract_stay_mmdd(text, filename)

    filename_places = extract_filename_places(filename)
    return (filename_places[0], None, None) if filename_places else (None, None, None)


def build_target_name(
    invoice_type: str,
    place1: Optional[str],
    place2: Optional[str],
    travel_date: Optional[str],
    used_names: Set[str],
) -> str:
    if invoice_type == "高铁":
        if not place1 or not place2 or not travel_date:
            raise ValueError("高铁 requires departure station, destination station, and mmdd travel date")
        base = f"{invoice_type}-{place1}-{place2}-{travel_date}"
    elif invoice_type in CITY_LIKE_TYPES:
        if not travel_date:
            raise ValueError(f"{invoice_type} requires check-in mmdd")
        base = f"{invoice_type}-{place1}-{travel_date}"
    else:
        if not place1:
            raise ValueError("place1 is required to build a target filename")
        base = f"{invoice_type}-{place1}"
        if invoice_type == "机票" and place2:
            base = f"{base}-{place2}"

    candidate = f"{base}.pdf"
    suffix = 2
    while candidate in used_names:
        candidate = f"{base}-{suffix}.pdf"
        suffix += 1
    used_names.add(candidate)
    return candidate


def compile_swift_helper() -> Path:
    if SWIFT_BINARY.exists() and SWIFT_BINARY.stat().st_mtime >= SWIFT_SOURCE.stat().st_mtime:
        return SWIFT_BINARY

    subprocess.run(["swiftc", str(SWIFT_SOURCE), "-o", str(SWIFT_BINARY)], check=True)
    return SWIFT_BINARY


def extract_text_batch(paths: Sequence[Path]) -> Dict[Path, str]:
    if not paths:
        return {}

    binary = compile_swift_helper()
    command = [str(binary), *[str(path) for path in paths]]
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    payload = json.loads(result.stdout)
    texts = {Path(item["path"]): item["text"] for item in payload}

    for path, text in list(texts.items()):
        if len(compact_text(text)) >= 24:
            continue
        try:
            fallback = subprocess.run(
                ["pdftotext", str(path), "-"],
                check=True,
                capture_output=True,
                text=True,
            ).stdout
        except (FileNotFoundError, subprocess.CalledProcessError):
            continue
        if len(compact_text(fallback)) > len(compact_text(text)):
            texts[path] = fallback

    return texts


def _fallback_city_from_context(documents: Iterable[DocumentInfo]) -> Optional[str]:
    counts = Counter(
        doc.place1
        for doc in documents
        if doc.place1 and doc.invoice_type != "高铁" and (doc.invoice_type in CITY_LIKE_TYPES or doc.invoice_type in TRAVEL_TYPES)
    )
    if not counts:
        return None
    city, count = counts.most_common(1)[0]
    return city if count >= 2 else None


def _fallback_stay_date_from_context(documents: Iterable[DocumentInfo]) -> Optional[str]:
    counts = Counter(
        doc.travel_date
        for doc in documents
        if doc.travel_date and doc.invoice_type in CITY_LIKE_TYPES
    )
    if not counts:
        return None
    date, count = counts.most_common(1)[0]
    return date if count >= 1 else None


def discover_documents(root: Path) -> List[DocumentInfo]:
    pdf_paths = sorted(path for path in root.rglob("*.pdf") if path.is_file())
    texts = extract_text_batch(pdf_paths)

    documents: List[DocumentInfo] = []
    for path in pdf_paths:
        text = texts.get(path, "")
        invoice_type, confidence = detect_invoice_type(path.name, text)
        place1 = place2 = travel_date = None
        if invoice_type:
            context_name = f"{path.parent.name} {path.name}"
            place1, place2, travel_date = extract_details(invoice_type, context_name, text)
        documents.append(
            DocumentInfo(
                path=path,
                text=text,
                invoice_type=invoice_type,
                confidence=confidence,
                place1=place1,
                place2=place2,
                travel_date=travel_date,
            )
        )

    fallback_by_directory: Dict[Path, Optional[str]] = {}
    grouped: Dict[Path, List[DocumentInfo]] = defaultdict(list)
    for doc in documents:
        grouped[doc.path.parent].append(doc)
    for directory, docs in grouped.items():
        fallback_by_directory[directory] = _fallback_city_from_context(docs)
    fallback_date_by_directory = {
        directory: _fallback_stay_date_from_context(docs)
        for directory, docs in grouped.items()
    }

    for doc in documents:
        if doc.invoice_type in CITY_LIKE_TYPES and not doc.place1:
            doc.place1 = fallback_by_directory.get(doc.path.parent)
        if doc.invoice_type in CITY_LIKE_TYPES and not doc.travel_date:
            doc.travel_date = fallback_date_by_directory.get(doc.path.parent)

    return documents


def plan_renames(documents: Sequence[DocumentInfo]) -> List[Tuple[Path, Optional[Path], str]]:
    used_names_by_directory: Dict[Path, Set[str]] = defaultdict(set)
    for doc in documents:
        used_names_by_directory[doc.path.parent].add(doc.path.name)

    plan: List[Tuple[Path, Optional[Path], str]] = []
    for doc in documents:
        reason = ""
        if not doc.invoice_type:
            plan.append((doc.path, None, "skip: unable to identify invoice type"))
            continue

        if not doc.place1:
            plan.append((doc.path, None, f"skip: unable to determine place for {doc.invoice_type}"))
            continue

        used_names = used_names_by_directory[doc.path.parent]
        used_names.discard(doc.path.name)
        try:
            target_name = build_target_name(doc.invoice_type, doc.place1, doc.place2, doc.travel_date, used_names)
        except ValueError as exc:
            plan.append((doc.path, None, f"skip: {exc}"))
            continue
        target_path = doc.path.with_name(target_name)
        if target_path == doc.path:
            reason = "unchanged"
        else:
            reason = f"{doc.invoice_type} -> {target_name}"
        plan.append((doc.path, target_path, reason))
    return plan


def execute_plan(plan: Sequence[Tuple[Path, Optional[Path], str]], dry_run: bool) -> Tuple[int, int]:
    renamed = 0
    skipped = 0

    for source, target, reason in plan:
        if target is None:
            skipped += 1
            print(f"SKIP  {source.name}  [{reason}]")
            continue

        if target == source:
            print(f"KEEP  {source.name}")
            continue

        if dry_run:
            print(f"PLAN  {source.name}  ->  {target.name}")
        else:
            source.rename(target)
            print(f"RENAME {source.name}  ->  {target.name}")
        renamed += 1

    return renamed, skipped


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Rename travel reimbursement PDFs by type and city.")
    parser.add_argument("folder", help="Folder to scan recursively for PDF files.")
    parser.add_argument("--dry-run", action="store_true", help="Preview renames without modifying files.")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = parse_args(argv)
    root = Path(args.folder).expanduser().resolve()

    if not root.exists() or not root.is_dir():
        print(f"Folder not found: {root}", file=sys.stderr)
        return 2

    documents = discover_documents(root)
    plan = plan_renames(documents)
    renamed, skipped = execute_plan(plan, args.dry_run)
    total = len(plan)
    print(f"\nProcessed {total} PDF(s): {renamed} rename(s), {skipped} skipped.")
    if args.dry_run:
        print("Dry run only. Re-run without --dry-run to apply changes.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
