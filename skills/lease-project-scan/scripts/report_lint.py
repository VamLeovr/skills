from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import posixpath
import re
import sys
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

try:
    import _runtime  # type: ignore
except ImportError:
    try:
        from . import _runtime  # type: ignore
    except ImportError:
        _runtime = None  # type: ignore


@dataclass
class Segment:
    """Typed non-overlapping Markdown region."""

    kind: str  # fenced_code | engine_block | inline_code | math_block | prose
    text: str
    start_line: int
    end_line: int
    meta: Dict[str, Any]


@dataclass
class LintIssue:
    """Single hard block or soft warning finding."""

    rule_id: str
    rule_name: str
    line: int
    message: str
    detail: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "rule_id": self.rule_id,
            "rule_name": self.rule_name,
            "line": self.line,
            "message": self.message,
            "detail": self.detail,
        }


_FENCE_OPEN_RE = re.compile(r"^\s*(`{3,}|~{3,})(.*)$")
_ENGINE_BLOCK_RE = re.compile(
    r"<!--\s*engine:([a-zA-Z0-9_-]+(?::[a-zA-Z0-9_-]+)?)\s*-->(.*?)<!--\s*/engine\s*-->",
    re.DOTALL,
)
_ENGINE_TAG_RE = re.compile(r"<!--\s*/?engine(?::[a-zA-Z0-9_-]+(?::[a-zA-Z0-9_-]+)?)?\s*-->")
_CANONICAL_ENGINE_DIR = {"c1": "grid_access", "spot_backtest": "spot_backtest", "workbook_audit": "feasibility"}

_DOUBLE_BRACKET_RE = re.compile(r"\[\[([FE]-\d+)\]\](?:\(#[^)]*\))?", re.IGNORECASE)
_CITE_RE = re.compile(r"(?<!\[)\[([FE]-\d+)\]\(#([fe]-\d+)\)", re.IGNORECASE)
_RAW_FOOTNOTE_RE = re.compile(r"\[\^([FE]-\d+)\](?!:)", re.IGNORECASE)
_RAW_DEF_RE = re.compile(r"^\[\^([FE]-\d+)\]:", re.IGNORECASE)
_OBSIDIAN_CITE_RE = re.compile(r"\[\[#\^([FE]-\d+)(\\)?\|\[([FE]-\d+)\]\]\]", re.IGNORECASE)
_OBSIDIAN_DEF_RE = re.compile(r"^\s*[-*]\s+\*\*([FE]-\d+)\*\*\s+(.+?)\s+\^\1\s*$", re.IGNORECASE)
_OBSIDIAN_DEF_PREFIX_RE = re.compile(r"^\s*[-*]\s+\*\*([FE]-\d+)\*\*\s+", re.IGNORECASE)
_TRAILING_BLOCK_ID_RE = re.compile(r"\s+\^([A-Za-z0-9-]+)\s*$")
_STANDALONE_BLOCK_ID_RE = re.compile(r"^\^([A-Za-z0-9-]+)\s*$")
_BACKLINK_BID_RE = re.compile(r"\[\[#\^((?:p|t)\d+)\|[^\]]+\]\]")
_HTML_ID_RE = re.compile(r"""\bid\s*=\s*["']([fe]-\d+)["']""", re.IGNORECASE)
_HEADING_DEF_RE = re.compile(r"^#{2,6}\s+(?:\*\*)?([FE]-\d+)\b", re.IGNORECASE)
_EVIDENCE_H2_RE = re.compile(r"^##\s+.*证据")
_H2_ANY_RE = re.compile(r"^##\s+(.+?)\s*$")
_ATX_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_TABLE_DEF_RE = re.compile(r"^\|\s*(?:\*\*)?([FE]-\d+)(?:\*\*)?\s*\|", re.IGNORECASE)
_LIST_DEF_RE = re.compile(r"^\s*[-*]\s+(?:\*\*)?([FE]-\d+)(?:\*\*)?\b", re.IGNORECASE)

_HEADER_FIELD_RE = re.compile(
    r"^[>\s*-]*(?:\*\*)?(运行模式|报告阶段|专业模块|覆盖率)(?:\*\*)?\s*[：:]\s*(?:\*\*\s*)?(.*)$"
)
_BAD_MODULE_STATUS_WORD_RE = re.compile(
    r"\b(partial|failed|blocked|blocked_by_classification|blocked_by_missing_input)\b",
    re.IGNORECASE,
)
_BAD_MODULE_STATUSES = {
    "partial",
    "failed",
    "blocked",
    "blocked_by_classification",
    "blocked_by_missing_input",
}
_READY_MODULE_SPECS = tuple(
    (
        k,
        re.compile(
            rf"(?<![A-Za-z0-9_]){p}\s*(?:[(（]\s*ready\s*[)）]|[:：]\s*ready(?![A-Za-z0-9_])|\s+ready(?![A-Za-z0-9_]))",
            re.IGNORECASE,
        ),
        j,
    )
    for k, p, j in (
        ("grid_access", "(?:grid_access|c1)", "modules/grid_access/c1_results.json"),
        ("spot_backtest", "spot_backtest", "modules/spot_backtest/backtest_summary.json"),
        ("feasibility", "feasibility", "modules/feasibility/workbook_audit.json"),
    )
)
_GRID_STORAGE_H2_CHECKS = (
    ("文件读取", re.compile(r"文件读取|覆盖边界")),
    ("交易主体", re.compile(r"交易主体|项目全貌")),
    ("资产/合规", re.compile(r"项目资产|合规|建设条件")),
    ("可研核验", re.compile(r"可研|可行性|时效性")),
    ("接入与C1", re.compile(r"接入|潮流|C1", re.IGNORECASE)),
    ("收益与回测", re.compile(r"收益|测算|回测")),
    ("运营兜底", re.compile(r"运营|运维|兜底")),
    ("政策扫描", re.compile(r"政策|市场机制")),
    ("担保与征信", re.compile(r"担保|征信|主体实力")),
    ("补材料", re.compile(r"补材料|待核验|前置条件")),
    ("访谈QA", re.compile(r"访谈|QA", re.IGNORECASE)),
)

_RAW_JSON_RE = re.compile(r"""\{["'][^"'\n]{1,60}["']\s*:""")

_CTRL_LATEX_RE = re.compile(
    r"[\x07\x08\x09\x0b\x0c\x0d](?:ext\{|rac\{|egin\{|lpha\b|ight\b|imes\b|extbf\{|extit\{)"
)
_BARE_LATEX_RE = re.compile(r"(?<![a-zA-Z\\])(?:ext|rac|imes|extbf)\{")
_PROSE_TILDE_RE = re.compile(
    r"(?:\d|[0-9](?:[年月日点时分秒%万亿]|MW|MWh|kW|kWh|MVA|kV|万元|亿元|小时))\s*(?<!~)~(?!~)\s*\d"
)
_CJK_TILDE_RE = re.compile(r"[\u4e00-\u9fff]\s*(?<!~)~(?!~)\s*[\u4e00-\u9fff]")
_URL_RE = re.compile(r"https?://\S+")
_TILDE_PATH_RE = re.compile(r"(?<![A-Za-z0-9_])~/[^\s),;'\"`]*")
_STALE_REL_DATE_RE = re.compile(
    r"(?:距|距离)\s*(20\d{2})[-/年](\d{1,2})[-/月](\d{1,2})日?[^。；\n]{0,16}(?:仅剩|尚余|还有|不足|未到期)"
)
_ISO_DATE_RE = re.compile(r"(?<!\d)(20\d{2})-(\d{2})-(\d{2})(?!\d)")
_DIR_DATE_RE = re.compile(r"(20\d{2})(\d{2})(\d{2})(?:[-_]\d{4,6})?$")

_NUM_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9_.])([+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?|[+-]?\d+(?:\.\d+)?)(%?)"
)
_PROSE_NUM_RE = re.compile(r"(?<![A-Za-z0-9_.])([+-]?\d+(?:\.\d+)?)")

_NEG_CLAIM_WORDS = ("未见", "不存在", "未取得", "未提供", "无相关")
_SCOPE_QUALIFIERS = (
    "已读",
    "文本层",
    "抽检",
    "当前目录",
    "已收",
    "暂未",
    "已阅",
    "可读文件",
    "扫描页未读",
    "本目录",
    "已核",
    "已提供资料",
    "未在已读",
)
_TABLE_SEP_RE = re.compile(r"^\|\s*:?-{2,}:?\s*(?:\|\s*:?-{2,}:?\s*)*\|?\s*$")
_EMPTY_CELLS_RE = re.compile(r"\|\s*\|\s*\|")
_PLACEHOLDER_RE = re.compile(r"\b(?:TBD|TODO|None|null)\b|未形成|待补充")


def _normalize_newlines(text: str) -> str:
    # Preserve \x0c (\f), \x0b (\v), and \x09 (\t) inside lines for LaTeX corruption checks.
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _norm_rel_path(path_str: str) -> str:
    s = path_str.strip().replace("\\", "/")
    if not s:
        return ""
    s = posixpath.normpath(s)
    if s.startswith("./"):
        s = s[2:]
    return "" if s == "." else s


def _scan_inline_and_math(text: str, start_line: int) -> List[Segment]:
    """Split a non-fenced, non-engine text chunk into inline_code, math_block, and prose."""
    segments: List[Segment] = []
    n = len(text)
    i = 0
    cur_line = start_line
    buf_start = 0
    buf_line = start_line

    def flush_prose(end_idx: int, end_line: int) -> None:
        if end_idx > buf_start:
            segments.append(
                Segment(
                    kind="prose",
                    text=text[buf_start:end_idx],
                    start_line=buf_line,
                    end_line=end_line,
                    meta={},
                )
            )

    while i < n:
        ch = text[i]

        # Inline code (`...` or ``...``)
        if ch == "`":
            tick_len = 1
            while i + tick_len < n and text[i + tick_len] == "`":
                tick_len += 1
            closer = "`" * tick_len
            search_from = i + tick_len
            close_idx = text.find(closer, search_from)
            # Keep inline code within paragraph (no blank line)
            if close_idx != -1:
                between = text[search_from:close_idx]
                if "\n\n" not in between:
                    flush_prose(i, cur_line)
                    span_end = close_idx + tick_len
                    span_text = text[i:span_end]
                    end_line = cur_line + span_text.count("\n")
                    segments.append(
                        Segment(
                            kind="inline_code",
                            text=span_text,
                            start_line=cur_line,
                            end_line=end_line,
                            meta={},
                        )
                    )
                    cur_line = end_line
                    i = span_end
                    buf_start = i
                    buf_line = cur_line
                    continue
            i += tick_len
            continue

        # Escaped dollar \$
        if ch == "\\" and i + 1 < n and text[i + 1] == "$":
            i += 2
            continue

        # Math blocks: $$...$$ or $...$
        if ch == "$":
            is_block = i + 1 < n and text[i + 1] == "$"
            if is_block:
                j = i + 2
                found = -1
                while j < n - 1:
                    if text[j] == "\\" and j + 1 < n:
                        j += 2
                        continue
                    if text[j] == "$" and text[j + 1] == "$":
                        found = j
                        break
                    j += 1
                if found != -1:
                    flush_prose(i, cur_line)
                    span_end = found + 2
                    span_text = text[i:span_end]
                    end_line = cur_line + span_text.count("\n")
                    segments.append(
                        Segment(
                            kind="math_block",
                            text=span_text,
                            start_line=cur_line,
                            end_line=end_line,
                            meta={"display": True},
                        )
                    )
                    cur_line = end_line
                    i = span_end
                    buf_start = i
                    buf_line = cur_line
                    continue
                i += 2
                continue
            else:
                # Single-line inline math $...$; opening $ must not be followed by space
                if i + 1 < n and text[i + 1] not in (" ", "\t", "\n"):
                    j = i + 1
                    found = -1
                    while j < n and text[j] != "\n":
                        if text[j] == "\\" and j + 1 < n:
                            j += 2
                            continue
                        if text[j] == "$":
                            # Closing $ must not be preceded by whitespace and not followed by digit
                            if text[j - 1] not in (" ", "\t") and not (
                                j + 1 < n and text[j + 1].isdigit()
                            ):
                                found = j
                                break
                        j += 1
                    if found != -1:
                        flush_prose(i, cur_line)
                        span_end = found + 1
                        span_text = text[i:span_end]
                        segments.append(
                            Segment(
                                kind="math_block",
                                text=span_text,
                                start_line=cur_line,
                                end_line=cur_line,
                                meta={"display": False},
                            )
                        )
                        i = span_end
                        buf_start = i
                        buf_line = cur_line
                        continue
                i += 1
                continue

        if ch == "\n":
            cur_line += 1
        i += 1

    flush_prose(n, cur_line)
    return segments


def _split_engine_and_inline(text: str, start_line: int) -> List[Segment]:
    """Split a non-fenced text chunk into engine_block and inline/math/prose segments."""
    segments: List[Segment] = []
    pos = 0
    cur_line = start_line
    for m in _ENGINE_BLOCK_RE.finditer(text):
        if m.start() > pos:
            pre = text[pos:m.start()]
            segments.extend(_scan_inline_and_math(pre, cur_line))
            cur_line += pre.count("\n")
        block_text = m.group(0)
        end_line = cur_line + block_text.count("\n")
        segments.append(
            Segment(
                kind="engine_block",
                text=block_text,
                start_line=cur_line,
                end_line=end_line,
                meta={"engine_name": m.group(1), "inner_text": m.group(2)},
            )
        )
        cur_line = end_line
        pos = m.end()
    if pos < len(text):
        segments.extend(_scan_inline_and_math(text[pos:], cur_line))
    return segments


def segment_markdown(raw_text: str) -> List[Segment]:
    """Segment Markdown into non-overlapping typed regions preserving 1-indexed line numbers."""
    text = _normalize_newlines(raw_text)
    lines = text.split("\n")
    segments: List[Segment] = []

    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_start_line = 1
    fence_lines: List[str] = []

    non_fence_start_line = 1
    non_fence_lines: List[str] = []

    def flush_non_fence() -> None:
        if non_fence_lines:
            chunk = "\n".join(non_fence_lines)
            segments.extend(_split_engine_and_inline(chunk, non_fence_start_line))
            non_fence_lines.clear()

    for idx, line in enumerate(lines, start=1):
        if not in_fence:
            m = _FENCE_OPEN_RE.match(line)
            if m:
                marker = m.group(1)
                info = m.group(2)
                # CommonMark: backtick info strings cannot contain backticks
                if not (marker[0] == "`" and "`" in info):
                    flush_non_fence()
                    in_fence = True
                    fence_char = marker[0]
                    fence_len = len(marker)
                    fence_start_line = idx
                    fence_lines = [line]
                    continue
            if not non_fence_lines:
                non_fence_start_line = idx
            non_fence_lines.append(line)
        else:
            fence_lines.append(line)
            close_m = re.match(
                rf"^\s*{re.escape(fence_char)}{{{fence_len},}}\s*$", line
            )
            if close_m:
                segments.append(
                    Segment(
                        kind="fenced_code",
                        text="\n".join(fence_lines),
                        start_line=fence_start_line,
                        end_line=idx,
                        meta={},
                    )
                )
                in_fence = False
                fence_lines = []

    if in_fence and fence_lines:
        segments.append(
            Segment(
                kind="fenced_code",
                text="\n".join(fence_lines),
                start_line=fence_start_line,
                end_line=len(lines),
                meta={},
            )
        )
    else:
        flush_non_fence()

    return segments


def _iter_segment_lines(seg: Segment) -> List[Tuple[int, str]]:
    lines = seg.text.split("\n")
    return [(seg.start_line + offset, line) for offset, line in enumerate(lines)]


def _load_json(path: Path) -> Optional[Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _load_csv_rows(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        return [dict(row) for row in reader]


def _check_hb1_evidence_anchors(
    segments: List[Segment],
    run_dir: Optional[Path],
    manifest: Optional[Dict[str, Any]],
) -> Tuple[List[LintIssue], Dict[str, int]]:
    issues: List[LintIssue] = []
    cited_ids: Set[str] = set()
    citations_total = 0
    defined_ids: Set[str] = set()
    obsidian_defined_ids: Set[str] = set()
    body_block_ids: Dict[str, int] = {}
    pending_backlinks: List[Tuple[int, str, str]] = []
    used_obsidian_cites = False

    # Reconstruct full and inline-code-masked logical lines so backticks/math on a line
    # never fragment table-row detection, `- **F-001** ... ^F-001` defs, or trailing ^pNN IDs.
    line_parts_full: Dict[int, List[str]] = {}
    line_parts_masked: Dict[int, List[str]] = {}
    for seg in segments:
        if seg.kind == "fenced_code":
            continue
        for lno, ltxt in _iter_segment_lines(seg):
            line_parts_full.setdefault(lno, []).append(ltxt)
            line_parts_masked.setdefault(lno, []).append(
                " " * len(ltxt) if seg.kind == "inline_code" else ltxt
            )

    sorted_linenos = sorted(line_parts_full)
    full_by_no = {lno: "".join(line_parts_full[lno]) for lno in sorted_linenos}
    masked_by_no = {lno: "".join(line_parts_masked[lno]) for lno in sorted_linenos}

    # Track whether we are inside an evidence section for table/list row definitions
    in_evidence_section = False
    for line_no in sorted_linenos:
        full_line = full_by_no[line_no]
        line = masked_by_no[line_no]
        if _H2_ANY_RE.match(full_line):
            in_evidence_section = bool(_EVIDENCE_H2_RE.match(full_line))

        if in_evidence_section:
            rm_def = _RAW_DEF_RE.match(line)
            if rm_def:
                issues.append(
                    LintIssue(
                        rule_id="HB1",
                        rule_name="evidence_anchor_integrity",
                        line=line_no,
                        message=f"发现未编译的草稿脚注定义 [^{rm_def.group(1).upper()}]:",
                        detail="请先运行 scripts/finalize_obsidian.py 编译为 Obsidian 双向块链",
                    )
                )
        else:
            for rm in _RAW_FOOTNOTE_RE.finditer(line):
                issues.append(
                    LintIssue(
                        rule_id="HB1",
                        rule_name="evidence_anchor_integrity",
                        line=line_no,
                        message=f"发现未编译的草稿脚注 [^{rm.group(1).upper()}]",
                        detail="请先运行 scripts/finalize_obsidian.py 编译为 Obsidian 双向块链",
                    )
                )

        # 1) Double brackets [[F-001]] or [[F-001]](#f-001)
        for m in _DOUBLE_BRACKET_RE.finditer(line):
            issues.append(
                LintIssue(
                    rule_id="HB1",
                    rule_name="evidence_anchor_integrity",
                    line=line_no,
                    message=f"发现双括号异常证据链接 `{m.group(0)}`",
                    detail=f"应使用 Obsidian 双向块链 [[#^{m.group(1).upper()}|[{m.group(1).upper()}]]] 或单括号格式",
                )
            )

        # 2a) Legacy citations [F-001](#f-001)
        for m in _CITE_RE.finditer(line):
            cid = m.group(1).upper()
            tid = m.group(2).upper()
            citations_total += 1
            cited_ids.add(cid)
            if cid != tid:
                issues.append(
                    LintIssue(
                        rule_id="HB1",
                        rule_name="evidence_anchor_integrity",
                        line=line_no,
                        message=f"证据引用编号与锚点目标不一致: {m.group(0)}",
                        detail=f"{cid} != #{tid.lower()}",
                    )
                )

        # 2b) Obsidian compiled citations [[#^F-001|[F-001]]] / [[#^F-001\|[F-001]]]
        is_table_line = full_line.lstrip().startswith("|")
        if not in_evidence_section:
            for m in _OBSIDIAN_CITE_RE.finditer(line):
                cid = m.group(1).upper()
                has_esc = bool(m.group(2))
                disp_id = m.group(3).upper()
                used_obsidian_cites = True
                citations_total += 1
                cited_ids.add(cid)
                if cid != disp_id:
                    issues.append(
                        LintIssue(
                            rule_id="HB1",
                            rule_name="evidence_anchor_integrity",
                            line=line_no,
                            message=f"Obsidian 引用目标与显示编号不一致: {m.group(0)}",
                            detail=f"^{cid} != [{disp_id}]",
                        )
                    )
                if is_table_line and not has_esc:
                    issues.append(
                        LintIssue(
                            rule_id="HB1",
                            rule_name="evidence_anchor_integrity",
                            line=line_no,
                            message=f"表格内 Obsidian 引用 `{m.group(0)}` 缺少竖线转义 `\\|`",
                            detail=f"表格内请改用 [[#^{cid}\\|[{cid}]]] 以避免破坏 Markdown 列分隔",
                        )
                    )
                elif not is_table_line and has_esc:
                    issues.append(
                        LintIssue(
                            rule_id="HB1",
                            rule_name="evidence_anchor_integrity",
                            line=line_no,
                            message=f"正文 Obsidian 引用 `{m.group(0)}` 误用了表格竖线转义 `\\|`",
                            detail=f"非表格段落请改用 [[#^{cid}|[{cid}]]]",
                        )
                    )

            # Track ^pNN / ^tNN block IDs in body
            m_stand = _STANDALONE_BLOCK_ID_RE.match(line.strip())
            if m_stand:
                bid = m_stand.group(1)
                if bid in body_block_ids:
                    issues.append(
                        LintIssue(
                            rule_id="HB1",
                            rule_name="evidence_anchor_integrity",
                            line=line_no,
                            message=f"正文存在重复的块锚点 `^{bid}`",
                            detail=f"首次出现于第 {body_block_ids[bid]} 行",
                        )
                    )
                else:
                    body_block_ids[bid] = line_no
                if full_by_no.get(line_no - 1, "").lstrip().startswith("|"):
                    issues.append(
                        LintIssue(
                            rule_id="HB1",
                            rule_name="evidence_anchor_integrity",
                            line=line_no,
                            message=f"表格块锚点 `^{bid}` 与最后一行表格之间缺少空行",
                            detail="表格块锚点必须空一行单独放置，否则 Obsidian 无法跳转",
                        )
                    )
            elif not is_table_line:
                m_trail = _TRAILING_BLOCK_ID_RE.search(line)
                if m_trail:
                    bid = m_trail.group(1)
                    if bid in body_block_ids:
                        issues.append(
                            LintIssue(
                                rule_id="HB1",
                                rule_name="evidence_anchor_integrity",
                                line=line_no,
                                message=f"正文存在重复的块锚点 `^{bid}`",
                                detail=f"首次出现于第 {body_block_ids[bid]} 行",
                            )
                        )
                    else:
                        body_block_ids[bid] = line_no

        # 3) Definitions in report
        for m in _HTML_ID_RE.finditer(line):
            defined_ids.add(m.group(1).upper())
        hm = _HEADING_DEF_RE.match(line)
        if hm:
            defined_ids.add(hm.group(1).upper())
        if in_evidence_section:
            om = _OBSIDIAN_DEF_RE.match(line)
            if om:
                fid = om.group(1).upper()
                body_part = om.group(2)
                if fid in obsidian_defined_ids:
                    issues.append(
                        LintIssue(
                            rule_id="HB1",
                            rule_name="evidence_anchor_integrity",
                            line=line_no,
                            message=f"证据索引存在重复的 Obsidian 块定义 `^{fid}`",
                            detail=fid,
                        )
                    )
                obsidian_defined_ids.add(fid)
                defined_ids.add(fid)
                backlinks = _BACKLINK_BID_RE.findall(body_part)
                if used_obsidian_cites and not backlinks:
                    issues.append(
                        LintIssue(
                            rule_id="HB1",
                            rule_name="evidence_anchor_integrity",
                            line=line_no,
                            message=f"Obsidian 证据条目 {fid} 缺少正文回跳链 `· ↩ [[#^pNN|...]]`",
                            detail="请运行 scripts/finalize_obsidian.py 生成双向回跳链",
                        )
                    )
                for target_bid in backlinks:
                    pending_backlinks.append((line_no, fid, target_bid))
            else:
                pm = _OBSIDIAN_DEF_PREFIX_RE.match(line)
                if pm and used_obsidian_cites:
                    fid = pm.group(1).upper()
                    issues.append(
                        LintIssue(
                            rule_id="HB1",
                            rule_name="evidence_anchor_integrity",
                            line=line_no,
                            message=f"Obsidian 证据条目 {fid} 末尾缺少块锚点 `^{fid}`",
                            detail=f"列表条目末尾须以 `^{fid}` 收尾以便正文点击跳转",
                        )
                    )
                tm = _TABLE_DEF_RE.match(line)
                if tm:
                    defined_ids.add(tm.group(1).upper())
                lm = _LIST_DEF_RE.match(line)
                if lm:
                    defined_ids.add(lm.group(1).upper())

    if used_obsidian_cites:
        for cid in sorted(cited_ids & defined_ids):
            if cid not in obsidian_defined_ids:
                issues.append(
                    LintIssue(
                        rule_id="HB1",
                        rule_name="evidence_anchor_integrity",
                        line=1,
                        message=f"正文使用 Obsidian 块链引用 {cid}，但证据索引未使用 `- **{cid}** ... ^{cid}` 格式定义",
                        detail="请运行 scripts/finalize_obsidian.py 将证据索引编译为 Obsidian 双向列表",
                    )
                )
        for ln, fid, target_bid in pending_backlinks:
            if target_bid not in body_block_ids:
                issues.append(
                    LintIssue(
                        rule_id="HB1",
                        rule_name="evidence_anchor_integrity",
                        line=ln,
                        message=f"证据条目 {fid} 的回跳链 `[[#^{target_bid}|...]]` 指向不存在的正文块锚点",
                        detail=f"请检查正文 `^{target_bid}` 是否被删除或重新运行 scripts/finalize_obsidian.py",
                    )
                )

    # Every cited ID must be defined in the report
    missing_in_report = sorted(cited_ids - defined_ids)
    for mid in missing_in_report:
        issues.append(
            LintIssue(
                rule_id="HB1",
                rule_name="evidence_anchor_integrity",
                line=1,
                message=f"报告正文引用了未定义的证据编号 {mid}",
                detail="请在报告证据索引/台账中补充对应锚点定义",
            )
        )

    # Cross-check evidence_index.csv and file_manifest.json provenance (P1-6)
    csv_ids: Optional[Set[str]] = None
    if run_dir is not None:
        ev_csv = run_dir / "evidence_index.csv"
        if ev_csv.is_file():
            rows = _load_csv_rows(ev_csv)
            csv_ids = set()
            prior_derived_files: Set[str] = set()
            if isinstance(manifest, dict):
                for item in manifest.get("files") or []:
                    if isinstance(item, dict) and item.get("provenance") == "prior_derived":
                        np = _norm_rel_path(str(item.get("source_file") or item.get("path") or ""))
                        if np:
                            prior_derived_files.add(np)

            for idx, row in enumerate(rows, start=2):
                eid = str(row.get("id") or row.get("evidence_id") or "").strip().upper()
                if eid:
                    csv_ids.add(eid)
                stype = str(row.get("source_type") or "").strip().lower()
                sfile = _norm_rel_path(str(row.get("source_file") or ""))
                if prior_derived_files and stype != "web" and sfile:
                    if sfile in prior_derived_files:
                        issues.append(
                            LintIssue(
                                rule_id="HB1",
                                rule_name="evidence_anchor_integrity",
                                line=idx,
                                message=f"evidence_index.csv 第 {idx} 行 ({eid or '未知ID'}) 引用了 prior_derived 文件 `{sfile}`",
                                detail="P1-6 禁止将历史交接稿/旧报告作为本地一手证据来源",
                            )
                        )

            missing_in_csv = sorted(cited_ids - csv_ids)
            for mid in missing_in_csv:
                issues.append(
                    LintIssue(
                        rule_id="HB1",
                        rule_name="evidence_anchor_integrity",
                        line=1,
                        message=f"报告引用的证据编号 {mid} 未在 evidence_index.csv 中登记",
                        detail=str(ev_csv),
                    )
                )

        # Check risk_register.csv evidence_ids separator and existence (P1-6)
        risk_csv = run_dir / "risk_register.csv"
        if risk_csv.is_file():
            risk_rows = _load_csv_rows(risk_csv)
            valid_pool = csv_ids if csv_ids is not None else defined_ids
            for idx, row in enumerate(risk_rows, start=2):
                ev_raw = str(
                    row.get("evidence_ids")
                    if "evidence_ids" in row
                    else (row.get("evidence_id") or "")
                ).strip()
                if not ev_raw or ev_raw in {"-", "—", "N/A", "无"}:
                    continue
                if re.search(r"[,，、/]", ev_raw):
                    issues.append(
                        LintIssue(
                            rule_id="HB1",
                            rule_name="evidence_anchor_integrity",
                            line=idx,
                            message=f"risk_register.csv 第 {idx} 行 evidence_ids 使用了非法分隔符: `{ev_raw}`",
                            detail="多个证据编号必须严格使用英文分号 `;` 分隔",
                        )
                    )
                for tok in [t.strip().upper() for t in ev_raw.split(";") if t.strip()]:
                    if tok not in valid_pool:
                        issues.append(
                            LintIssue(
                                rule_id="HB1",
                                rule_name="evidence_anchor_integrity",
                                line=idx,
                                message=f"risk_register.csv 第 {idx} 行引用了不存在的证据编号 `{tok}`",
                                detail="请核对 evidence_index.csv 与报告证据定义",
                            )
                        )

    closed_count = citations_total if not missing_in_report else max(0, citations_total - len(missing_in_report))
    stats = {
        "anchors_cited": len(cited_ids),
        "anchors_defined": len(defined_ids),
        "citations_total": citations_total,
        "closed_citations": closed_count,
    }
    return issues, stats


def _extract_exec_map(manifest: Optional[Dict[str, Any]]) -> Tuple[Dict[str, Any], Dict[str, Dict[str, Any]]]:
    """Normalize run object and executed_modules map from file_manifest.json."""
    if not isinstance(manifest, dict) or not isinstance(manifest.get("run"), dict):
        return {}, {}
    run_obj = manifest["run"]
    exec_raw = run_obj.get("executed_modules")
    exec_map: Dict[str, Dict[str, Any]] = {}
    if isinstance(exec_raw, dict):
        exec_map = {str(k): (dict(v) if isinstance(v, dict) else {"status": str(v)}) for k, v in exec_raw.items()}
    elif isinstance(exec_raw, list):
        for idx, item in enumerate(exec_raw):
            if isinstance(item, dict):
                exec_map[str(item.get("module") or item.get("name") or item.get("id") or idx)] = dict(item)
    return run_obj, exec_map


def _check_hb2_status_header(
    segments: List[Segment],
    manifest: Optional[Dict[str, Any]],
    run_dir: Optional[Path] = None,
) -> Tuple[List[LintIssue], List[LintIssue]]:
    issues: List[LintIssue] = []
    soft_issues: List[LintIssue] = []
    required_fields = ("运行模式", "报告阶段", "专业模块", "覆盖率")
    found_fields: Dict[str, Tuple[int, str]] = {}

    for seg in segments:
        if seg.kind == "fenced_code":
            continue
        for line_no, line in _iter_segment_lines(seg):
            if line_no <= 30:
                m = _HEADER_FIELD_RE.match(line)
                if m and m.group(1) not in found_fields:
                    found_fields[m.group(1)] = (line_no, m.group(2).strip())

    for key in required_fields:
        if key not in found_fields or not found_fields[key][1]:
            issues.append(LintIssue("HB2", "status_header_consistency", 1, f"报告头部缺少必填状态字段 `{key}` 或字段为空", "前 30 行必须包含 运行模式、报告阶段、专业模块、覆盖率"))

    if "报告阶段" not in found_fields:
        return issues, soft_issues

    stage_line, stage_val = found_fields["报告阶段"]
    stage_lower = stage_val.lower()
    run_obj, exec_map = _extract_exec_map(manifest)
    planned_names = [
        p if isinstance(p, str) else (str(p.get("module") or p.get("name") or "") if isinstance(p, dict) else "")
        for p in (run_obj.get("planned_modules") or [])
    ]
    planned_names = [p for p in planned_names if p]

    # Verify declared ready engines exist on disk or in executed_modules for final & partial_final
    if stage_lower in ("final", "partial_final") and "专业模块" in found_fields and (run_dir is not None or manifest is not None):
        mod_line, mod_val = found_fields["专业模块"]
        for mod_key, mod_re, rel_json in _READY_MODULE_SPECS:
            if not mod_re.search(mod_val):
                continue
            has_disk = (run_dir / rel_json).is_file() if run_dir is not None else False
            exec_info = exec_map.get(mod_key)
            exec_st = str(exec_info.get("status") or exec_info.get("result") or "").strip().lower() if isinstance(exec_info, dict) else ""
            if not has_disk and not (isinstance(exec_info, dict) and exec_st in ("", "ready")):
                issues.append(LintIssue("HB2", "status_header_consistency", mod_line, f"报告阶段为 {stage_val}，专业模块声明 `{mod_key}` 为 ready，但缺少 `{rel_json}` 与 executed_modules 记录", mod_val))

    if stage_lower == "partial_final" and planned_names and all(
        str((exec_map.get(p) or {}).get("status") or (exec_map.get(p) or {}).get("result") or "").strip().lower() == "ready"
        for p in planned_names
    ):
        soft_issues.append(LintIssue("SW-STAGE", "partial_final_all_modules_ready", stage_line, "所有 planned_modules 均已在 executed_modules 中标记 ready，但报告阶段仍为 partial_final", "存在未读扫描页或外部缺口时允许保留 partial_final，否则建议核对后升级为 final"))

    if stage_lower != "final":
        return issues, soft_issues

    # Final stage consistency checks
    if "专业模块" in found_fields:
        mod_line, mod_val = found_fields["专业模块"]
        bm = _BAD_MODULE_STATUS_WORD_RE.search(mod_val)
        if bm:
            issues.append(LintIssue("HB2", "status_header_consistency", mod_line, f"报告阶段为 final，但专业模块头信息包含 `{bm.group(1)}`", mod_val))

    if run_obj:
        skipped_reason = str(run_obj.get("skipped_reason") or "").strip()
        for mod_name, info in exec_map.items():
            for field in ("status", "result", "dispatch"):
                val = str(info.get(field) or "").strip().lower()
                if val in _BAD_MODULE_STATUSES:
                    issues.append(LintIssue("HB2", "status_header_consistency", stage_line, f"报告阶段为 final，但 file_manifest.json 中模块 `{mod_name}` 状态为 `{val}`", f"run.executed_modules.{mod_name}.{field}={val}"))
                    break

        if skipped_reason != "out_of_scope_single_file":
            for p_name in planned_names:
                if p_name not in exec_map:
                    issues.append(LintIssue("HB2", "status_header_consistency", stage_line, f"报告阶段为 final，但计划模块 `{p_name}` 未在 executed_modules 中执行", "除非 skipped_reason=out_of_scope_single_file，否则 final 不允许缺漏计划模块"))
                else:
                    m_info = exec_map[p_name]
                    m_status = str(m_info.get("status") or m_info.get("result") or "").strip().lower()
                    m_reason = str(m_info.get("reason") or m_info.get("skipped_reason") or "").strip()
                    if m_status == "skipped" and not m_reason:
                        issues.append(LintIssue("HB2", "status_header_consistency", stage_line, f"报告阶段为 final，计划模块 `{p_name}` 标记 skipped 但缺少有效原因", "需补充 skipped reason 或降级为 partial_final"))

    return issues, soft_issues


def _check_hb3_raw_json_leak(segments: List[Segment]) -> List[LintIssue]:
    issues: List[LintIssue] = []
    for seg in segments:
        if seg.kind in ("fenced_code", "inline_code"):
            continue
        for line_no, line in _iter_segment_lines(seg):
            m = _RAW_JSON_RE.search(line)
            if m:
                issues.append(
                    LintIssue(
                        rule_id="HB3",
                        rule_name="raw_json_leak",
                        line=line_no,
                        message="正文或表格中存在未整理的原始 JSON 对象字面量",
                        detail=line.strip()[:120],
                    )
                )
    return issues


def _check_hb4_heading_hierarchy(
    segments: List[Segment],
    asset_type: str,
    manifest: Optional[Dict[str, Any]] = None,
) -> Tuple[List[LintIssue], List[LintIssue]]:
    issues: List[LintIssue] = []
    soft_issues: List[LintIssue] = []
    heading_count = 0
    h1_count = 0
    h2_titles: List[str] = []

    for seg in segments:
        if seg.kind == "fenced_code":
            continue
        for line_no, line in _iter_segment_lines(seg):
            m = _ATX_HEADING_RE.match(line)
            if not m:
                continue
            level = len(m.group(1))
            title = m.group(2).strip()
            heading_count += 1
            if level == 1:
                h1_count += 1
                if h1_count > 1 or heading_count > 1:
                    issues.append(
                        LintIssue(
                            rule_id="HB4",
                            rule_name="heading_hierarchy",
                            line=line_no,
                            message=f"正文出现多余的一级标题 `# {title}`",
                            detail="全篇仅允许首行主标题使用 `# `，章节应使用 `## ` 及以下级别",
                        )
                    )
            elif level == 2:
                h2_titles.append(title)

    if asset_type not in ("auto", "intake"):
        checks = [
            ("Takeaway/摘要", re.compile(r"takeaway|摘要|概要|十分钟", re.IGNORECASE)),
            ("风险/核验", re.compile(r"风险|核验|补材料")),
            ("证据索引", re.compile(r"证据")),
        ]
        for label, pat in checks:
            if not any(pat.search(t) for t in h2_titles):
                issues.append(
                    LintIssue(
                        rule_id="HB4",
                        rule_name="heading_hierarchy",
                        line=1,
                        message=f"显式资产类型 `{asset_type}` 下缺少核心二级章节 `{label}`",
                        detail=f"已检测到的 ## 章节: {h2_titles[:10]}",
                    )
                )

    if asset_type == "grid_storage":
        mode = str(manifest["run"].get("mode") or "").strip().lower() if isinstance(manifest, dict) and isinstance(manifest.get("run"), dict) else ""
        is_hard = manifest is not None and mode in ("standard", "deep")
        rid, rname = ("HB4", "heading_hierarchy") if is_hard else ("SW-SECTION", "missing_asset_section")
        target = issues if is_hard else soft_issues
        for label, pat in _GRID_STORAGE_H2_CHECKS:
            if not any(pat.search(t) for t in h2_titles):
                target.append(LintIssue(rid, rname, 1, f"电网侧独立储能({mode or 'unscoped'})缺少核心二级章节 `{label}`", f"已检测到的 ## 章节: {h2_titles[:15]}"))

    return issues, soft_issues


def _check_hb5_math_and_tilde(segments: List[Segment]) -> List[LintIssue]:
    issues: List[LintIssue] = []

    for seg in segments:
        if seg.kind in ("fenced_code", "inline_code"):
            continue
        for line_no, line in _iter_segment_lines(seg):
            # 1) Control-character LaTeX escape corruption
            cm = _CTRL_LATEX_RE.search(line)
            if cm:
                issues.append(
                    LintIssue(
                        rule_id="HB5",
                        rule_name="math_escape_and_tilde",
                        line=line_no,
                        message="检测到 LaTeX 公式控制字符转义损坏（如 \\t/\\f 吞掉反斜杠）",
                        detail=repr(cm.group(0)),
                    )
                )
            elif seg.kind == "math_block" or "$" in line or "\\" in line:
                bm = _BARE_LATEX_RE.search(line)
                if bm:
                    issues.append(
                        LintIssue(
                            rule_id="HB5",
                            rule_name="math_escape_and_tilde",
                            line=line_no,
                            message=f"数学公式中存在缺少反斜杠的 LaTeX 命令 `{bm.group(0)}`",
                            detail=line.strip()[:120],
                        )
                    )

            # 2) Unescaped tilde `~` in prose and engine_block spans
            if seg.kind in ("prose", "engine_block"):
                cleaned = _URL_RE.sub(" ", line)
                cleaned = _TILDE_PATH_RE.sub(" ", cleaned)
                tm = _PROSE_TILDE_RE.search(cleaned) or _CJK_TILDE_RE.search(cleaned)
                if tm:
                    issues.append(
                        LintIssue(
                            rule_id="HB5",
                            rule_name="math_escape_and_tilde",
                            line=line_no,
                            message=f"正文或引擎表区间出现未转义波浪号 `{tm.group(0)}`（会触发 Markdown 删除线渲染）",
                            detail="数值/时间/实体连接范围请改用 `至` 或带空格的 ` - `",
                        )
                    )

    return issues


def _canonical_num_token(num_str: str, pct: str) -> str:
    cleaned = num_str.replace(",", "")
    try:
        d = Decimal(cleaned)
    except InvalidOperation:
        return f"{cleaned}{pct}"
    if d == 0:
        return f"0{pct}"
    d = d.normalize()
    s = format(d, "f")
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return f"{s}{pct}"


def _extract_numeric_tokens(text: str) -> List[str]:
    stripped = _ENGINE_TAG_RE.sub("", text)
    return [_canonical_num_token(m.group(1), m.group(2)) for m in _NUM_TOKEN_RE.finditer(stripped)]


def _significant_digits_count(val: Any) -> int:
    s = str(val).strip()
    if s.startswith(("+", "-")):
        s = s[1:]
    if "e" in s.lower():
        s = s.lower().split("e", 1)[0]
    digits = s.replace(".", "").lstrip("0")
    return len(digits)


def _same_sign(a: float, b: float) -> bool:
    if abs(a) <= 1e-12 and abs(b) <= 1e-12:
        return True
    return (a > 0 and b > 0) or (a < 0 and b < 0)


def _check_hb6_engine_audit(
    segments: List[Segment],
    run_dir: Optional[Path],
) -> Tuple[List[LintIssue], List[str]]:
    issues: List[LintIssue] = []
    engines_checked: List[str] = []
    if run_dir is None:
        return issues, engines_checked

    modules_dir = run_dir / "modules"
    if not modules_dir.is_dir():
        return issues, engines_checked

    engine_blocks: Dict[str, List[Segment]] = {}
    for seg in segments:
        if seg.kind == "engine_block":
            ename = str(seg.meta.get("engine_name") or "")
            engine_blocks.setdefault(ename, []).append(seg)

    prose_outside_engine = "\n".join(
        seg.text for seg in segments if seg.kind in ("prose", "math_block")
    )
    prose_no_commas = re.sub(r"(?<=\d),(?=\d)", "", prose_outside_engine)
    prose_compact = re.sub(r"\s+", "", prose_no_commas).lower()
    prose_numbers: List[Tuple[float, str]] = []
    for nm in _PROSE_NUM_RE.finditer(prose_no_commas):
        try:
            fval = float(nm.group(1))
        except ValueError:
            continue
        tail = prose_no_commas[nm.end(): nm.end() + 32]
        prose_numbers.append((fval, tail))

    grouped: Dict[str, List[Tuple[Path, Dict[str, Any]]]] = {}
    for json_path in sorted(modules_dir.rglob("*.json")):
        data = _load_json(json_path)
        if not isinstance(data, dict) or "engine" not in data:
            continue
        if "table_file" not in data and "anchors" not in data:
            continue
        grouped.setdefault(str(data["engine"]), []).append((json_path, data))

    def _check_solver(tag: str, data: Dict[str, Any]) -> None:
        s_info = data.get("solver_info")
        if str(data.get("engine")) == "spot_backtest" and isinstance(s_info, dict):
            unenforced = bool(s_info.get("cycle_cap_unenforced"))
            viol_cnt = int(s_info.get("soc_violations") or 0) + int(s_info.get("cycle_cap_violations") or 0)
            sc_map = data.get("scenarios") if isinstance(data.get("scenarios"), dict) else {}
            computed_keys = [k for k, v in sc_map.items() if isinstance(v, dict) and v.get("status") == "computed"]
            if (unenforced or viol_cnt > 0) and computed_keys:
                issues.append(LintIssue(
                    rule_id="HB6", rule_name="engine_value_anchor_audit", line=1,
                    message=f"{tag} 存在未生效或违例约束（cycle_cap_unenforced={unenforced}, violations={viol_cnt}），禁止输出已计算情景",
                    detail=f"受影响情景: {computed_keys}",
                ))

    def _check_table(tag: str, json_path: Path, data: Dict[str, Any], blocks: List[Segment], required: bool) -> None:
        table_file = data.get("table_file")
        if not table_file:
            return
        if not blocks:
            if required:
                issues.append(LintIssue(
                    rule_id="HB6", rule_name="engine_value_anchor_audit", line=1,
                    message=f"缺少引擎 `{tag}` 的嵌入式表格块 `<!-- engine:{tag} -->`",
                    detail=f"请嵌入 {json_path.parent.name}/{table_file}",
                ))
            return
        table_path = json_path.parent / str(table_file)
        if not table_path.is_file():
            table_path = run_dir / str(table_file)
        if not table_path.is_file():
            issues.append(LintIssue(
                rule_id="HB6", rule_name="engine_value_anchor_audit", line=blocks[0].start_line,
                message=f"引擎 `{tag}` 引用了不存在的表格文件 `{table_file}`", detail=str(json_path),
            ))
            return
        exp_counter = Counter(_extract_numeric_tokens(table_path.read_text(encoding="utf-8")))
        rep_counter = Counter(_extract_numeric_tokens("\n".join(b.text for b in blocks)))
        if exp_counter != rep_counter:
            missing = list((exp_counter - rep_counter).elements())
            extra = list((rep_counter - exp_counter).elements())
            issues.append(LintIssue(
                rule_id="HB6", rule_name="engine_value_anchor_audit", line=blocks[0].start_line,
                message=f"引擎 `{tag}` 表格数值多重集与 {table_file} 不一致",
                detail=f"missing={missing[:20]}, extra={extra[:20]}",
            ))

    def _check_prose_anchors(engine_name: str, data: Dict[str, Any]) -> None:
        anchors = data.get("anchors")
        if not isinstance(anchors, list):
            return
        for anchor in anchors:
            if not isinstance(anchor, dict) or anchor.get("prose") is not True:
                continue
            val, unit = anchor.get("value"), str(anchor.get("unit") or "").strip()
            if val is None or (_significant_digits_count(val) < 3 and not unit):
                continue
            display = str(anchor.get("display") or "").strip()
            matched = False
            if display:
                disp_compact = re.sub(r"\s+", "", re.sub(r"(?<=\d),(?=\d)", "", display)).lower()
                if disp_compact and disp_compact in prose_compact:
                    matched = True
            if not matched:
                try:
                    target_val = float(val)
                    decimals = int(anchor.get("decimals")) if anchor.get("decimals") is not None else 2
                    tol = 0.5 * (10.0 ** (-decimals)) + 1e-9
                    unit_compact = re.sub(r"\s+", "", unit).lower()
                    for pval, tail in prose_numbers:
                        if not _same_sign(pval, target_val) or abs(pval - target_val) > tol:
                            continue
                        if unit_compact and not re.sub(r"\s+", "", tail).lower().startswith(unit_compact):
                            continue
                        matched = True
                        break
                except (TypeError, ValueError):
                    matched = False
            if not matched:
                issues.append(LintIssue(
                    rule_id="HB6", rule_name="engine_value_anchor_audit", line=1,
                    message=f"引擎 `{engine_name}` 关键正文锚点 `{anchor.get('key', '')}` 未在正文复述",
                    detail=f"预期值 display={display!r} (value={val}, unit={unit!r})",
                ))

    for engine_name, records in grouped.items():
        if len(records) == 1:
            json_path, data = records[0]
            engines_checked.append(engine_name)
            _check_solver(engine_name, data)
            blocks = engine_blocks.get(engine_name) or engine_blocks.get(f"{engine_name}:{json_path.parent.name}") or []
            _check_table(engine_name, json_path, data, blocks, required=True)
            _check_prose_anchors(engine_name, data)
            continue

        canon_dir = _CANONICAL_ENGINE_DIR.get(engine_name, engine_name)
        primary = next((r for r in records if r[0].parent.name == canon_dir), None)
        if primary is None:
            primary = next((r for r in records if r[0].parent.name == engine_name), records[0])
        p_path, p_data = primary
        engines_checked.append(engine_name)
        _check_solver(engine_name, p_data)
        p_blocks = engine_blocks.get(engine_name) or engine_blocks.get(f"{engine_name}:{p_path.parent.name}") or []
        _check_table(engine_name, p_path, p_data, p_blocks, required=True)
        _check_prose_anchors(engine_name, p_data)

        for s_path, s_data in records:
            if s_path == p_path:
                continue
            subdir = s_path.parent.name
            short_tag = subdir[len(engine_name) + 1:] if subdir.startswith(engine_name + "_") else subdir
            v_tag = f"{engine_name}:{short_tag}"
            s_blocks = engine_blocks.get(v_tag) or engine_blocks.get(f"{engine_name}:{subdir}") or []
            if s_blocks:
                engines_checked.append(v_tag)
                _check_solver(v_tag, s_data)
                _check_table(v_tag, s_path, s_data, s_blocks, required=False)

    return issues, engines_checked


def _has_unread_low_text_pages(manifest: Optional[Dict[str, Any]]) -> bool:
    if not isinstance(manifest, dict):
        return False
    run_obj = manifest.get("run")
    if not isinstance(run_obj, dict):
        return False
    cov = run_obj.get("coverage")
    if not isinstance(cov, dict):
        return False
    val = cov.get("unread_low_text_pages")
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return val > 0
    if isinstance(val, (list, dict, str)):
        return len(val) > 0
    return False


def _check_sw1_unread_negative_claims(
    segments: List[Segment],
    manifest: Optional[Dict[str, Any]],
) -> List[LintIssue]:
    if not _has_unread_low_text_pages(manifest):
        return []
    issues: List[LintIssue] = []
    for seg in segments:
        if seg.kind != "prose":
            continue
        for line_no, line in _iter_segment_lines(seg):
            clauses = re.split(r"[。！？；|]+", line)
            for clause in clauses:
                c = clause.strip()
                if not c:
                    continue
                if any(neg in c for neg in _NEG_CLAIM_WORDS):
                    if not any(q in c for q in _SCOPE_QUALIFIERS):
                        issues.append(
                            LintIssue(
                                rule_id="SW1",
                                rule_name="unread_scan_negative_claim",
                                line=line_no,
                                message="存在未读低文本扫描页，但正文出现未限定检索范围的否定表述",
                                detail=c[:100],
                            )
                        )
    return issues


def _check_sw2_table_placeholders(segments: List[Segment]) -> List[LintIssue]:
    issues: List[LintIssue] = []
    for seg in segments:
        if seg.kind in ("fenced_code", "inline_code", "math_block"):
            continue
        for line_no, line in _iter_segment_lines(seg):
            stripped = line.strip()
            if not stripped.startswith("|"):
                continue
            if _TABLE_SEP_RE.match(stripped):
                continue
            if _EMPTY_CELLS_RE.search(stripped):
                issues.append(
                    LintIssue(
                        rule_id="SW2",
                        rule_name="empty_table_cells_or_placeholders",
                        line=line_no,
                        message="表格行存在连续 2 个及以上空白单元格",
                        detail=stripped[:120],
                    )
                )
                continue
            pm = _PLACEHOLDER_RE.search(stripped)
            if pm:
                issues.append(
                    LintIssue(
                        rule_id="SW2",
                        rule_name="empty_table_cells_or_placeholders",
                        line=line_no,
                        message=f"表格行残留占位符 `{pm.group(0)}`",
                        detail=stripped[:120],
                    )
                )
    return issues


def _parse_ymd(y: str, m: str, d: str) -> Optional[dt.date]:
    """Parse year/month/day strings into a date or return None if invalid."""
    try:
        return dt.date(int(y), int(m), int(d))
    except ValueError:
        return None


def _infer_ref_date(ev_rows: List[Dict[str, str]], run_dir: Optional[Path]) -> dt.date:
    """Infer report reference date from evidence retrieved_at, run_dir suffix, or today."""
    dates = [
        parsed
        for row in ev_rows
        for m in [_ISO_DATE_RE.search(str(row.get("retrieved_at") or "").strip())]
        if m
        for parsed in [_parse_ymd(m.group(1), m.group(2), m.group(3))]
        if parsed is not None
    ]
    if dates:
        return max(dates)
    if run_dir is not None:
        dm = _DIR_DATE_RE.search(run_dir.name)
        if dm:
            parsed = _parse_ymd(dm.group(1), dm.group(2), dm.group(3))
            if parsed is not None:
                return parsed
    return dt.date.today()


def _check_sw3_temporal_and_id_prefix(segments: List[Segment], run_dir: Optional[Path]) -> List[LintIssue]:
    """Emit SW3 warnings for stale relative-date claims and F-/E- prefix mismatches."""
    issues: List[LintIssue] = []
    ev_csv = run_dir / "evidence_index.csv" if run_dir is not None else None
    ev_rows = _load_csv_rows(ev_csv) if (ev_csv is not None and ev_csv.is_file()) else []
    ref_date = _infer_ref_date(ev_rows, run_dir)

    for seg in segments:
        if seg.kind not in ("prose", "engine_block"):
            continue
        for line_no, line in _iter_segment_lines(seg):
            for m in _STALE_REL_DATE_RE.finditer(line):
                target_date = _parse_ymd(m.group(1), m.group(2), m.group(3))
                if target_date is not None and target_date < ref_date:
                    issues.append(LintIssue("SW3", "stale_relative_date_claim", line_no, f"相对时态表述 `{m.group(0)}` 目标日期 {target_date.isoformat()} 早于基准日 {ref_date.isoformat()}", "已逾期节点请改写为 `已逾期 X 个月 / X 天`，勿沿用旧稿未来时态"))

    for idx, row in enumerate(ev_rows, start=2):
        eid = str(row.get("id") or row.get("evidence_id") or "").strip().upper()
        stype = str(row.get("source_type") or "").strip().lower()
        if stype == "local" and eid.startswith("E-"):
            issues.append(LintIssue("SW3", "evidence_id_prefix_mismatch", idx, f"evidence_index.csv 第 {idx} 行 local 来源误用 `E-` 前缀: {eid}", "本地一手材料应使用 `F-` 前缀，`E-` 仅限引擎/在线检索来源"))
        elif stype in ("engine", "web") and eid.startswith("F-"):
            issues.append(LintIssue("SW3", "evidence_id_prefix_mismatch", idx, f"evidence_index.csv 第 {idx} 行 {stype} 来源误用 `F-` 前缀: {eid}", "引擎或在线检索来源应使用 `E-` 前缀，`F-` 仅限本地一手材料"))
    return issues


def lint_report(
    report_path: Path,
    run_dir: Optional[Path] = None,
    asset_type: str = "auto",
) -> Dict[str, Any]:
    """Run all v3.4 report lint rules and return structured lint report dict."""
    raw_text = report_path.read_text(encoding="utf-8")
    segments = segment_markdown(raw_text)

    manifest: Optional[Dict[str, Any]] = None
    if run_dir is not None:
        mpath = run_dir / "file_manifest.json"
        if mpath.is_file():
            loaded = _load_json(mpath)
            if isinstance(loaded, dict):
                manifest = loaded

    hard_blocks: List[LintIssue] = []
    soft_warnings: List[LintIssue] = []

    hb1_issues, hb1_stats = _check_hb1_evidence_anchors(segments, run_dir, manifest)
    hard_blocks.extend(hb1_issues)
    hb2_hard, hb2_soft = _check_hb2_status_header(segments, manifest, run_dir)
    hard_blocks.extend(hb2_hard)
    soft_warnings.extend(hb2_soft)
    hard_blocks.extend(_check_hb3_raw_json_leak(segments))
    hb4_hard, hb4_soft = _check_hb4_heading_hierarchy(segments, asset_type, manifest)
    hard_blocks.extend(hb4_hard)
    soft_warnings.extend(hb4_soft)
    hard_blocks.extend(_check_hb5_math_and_tilde(segments))
    hb6_issues, engines_checked = _check_hb6_engine_audit(segments, run_dir)
    hard_blocks.extend(hb6_issues)

    soft_warnings.extend(_check_sw1_unread_negative_claims(segments, manifest))
    soft_warnings.extend(_check_sw2_table_placeholders(segments))
    soft_warnings.extend(_check_sw3_temporal_and_id_prefix(segments, run_dir))

    exit_code = 2 if hard_blocks else 0
    return {
        "schema_version": "lps_lint.v3",
        "report": report_path.name,
        "report_path": str(report_path),
        "run_dir": str(run_dir) if run_dir is not None else None,
        "asset_type": asset_type,
        "passed": len(hard_blocks) == 0,
        "exit_code": exit_code,
        "hard_block_count": len(hard_blocks),
        "soft_warning_count": len(soft_warnings),
        "hard_blocks": [i.to_dict() for i in hard_blocks],
        "soft_warnings": [i.to_dict() for i in soft_warnings],
        "stats": {
            "anchors_cited": hb1_stats["anchors_cited"],
            "anchors_defined": hb1_stats["anchors_defined"],
            "citations_total": hb1_stats["citations_total"],
            "closed_citations": hb1_stats["closed_citations"],
            "engines_checked": engines_checked,
        },
    }


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="lease-project-scan v3.3 deterministic report linter")
    p.add_argument("--report", required=True, help="Path to Markdown report")
    p.add_argument("--run", default=None, help="Optional run directory containing manifest/CSVs/modules")
    p.add_argument(
        "--asset-type",
        default="auto",
        choices=("auto", "grid_storage", "wind_power", "commercial_pv", "intake"),
        help="Asset type for section hierarchy verification",
    )
    p.add_argument("--out", default=None, help="Output path for lint_report.json")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    if _runtime is not None and hasattr(_runtime, "ensure_runtime"):
        _runtime.ensure_runtime(())

    args = _build_parser().parse_args(argv)
    report_path = Path(args.report).expanduser().resolve()
    if not report_path.is_file():
        sys.stderr.write(f"report file not found: {report_path}\n")
        return 2

    run_dir = Path(args.run).expanduser().resolve() if args.run else None
    result = lint_report(report_path=report_path, run_dir=run_dir, asset_type=args.asset_type)
    payload = json.dumps(result, ensure_ascii=False, indent=2)

    out_path: Optional[Path] = None
    if args.out:
        out_path = Path(args.out).expanduser().resolve()
    elif run_dir is not None:
        out_path = run_dir / "lint_report.json"

    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload + "\n", encoding="utf-8")

    sys.stdout.write(payload + "\n")
    return int(result["exit_code"])


if __name__ == "__main__":
    raise SystemExit(main())
