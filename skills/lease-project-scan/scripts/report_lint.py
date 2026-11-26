from __future__ import annotations

import argparse
import csv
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
    r"<!--\s*engine:([a-zA-Z0-9_-]+)\s*-->(.*?)<!--\s*/engine\s*-->",
    re.DOTALL,
)
_ENGINE_TAG_RE = re.compile(r"<!--\s*/?engine(?::[a-zA-Z0-9_-]+)?\s*-->")

_DOUBLE_BRACKET_RE = re.compile(r"\[\[([FE]-\d+)\]\](?:\(#[^)]*\))?", re.IGNORECASE)
_CITE_RE = re.compile(r"(?<!\[)\[([FE]-\d+)\]\(#([fe]-\d+)\)", re.IGNORECASE)
_HTML_ID_RE = re.compile(r"""\bid\s*=\s*["']([fe]-\d+)["']""", re.IGNORECASE)
_HEADING_DEF_RE = re.compile(r"^#{2,6}\s+(?:\*\*)?([FE]-\d+)\b", re.IGNORECASE)
_EVIDENCE_H2_RE = re.compile(r"^##\s+.*证据")
_H2_ANY_RE = re.compile(r"^##\s+(.+?)\s*$")
_ATX_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_TABLE_DEF_RE = re.compile(r"^\|\s*(?:\*\*)?([FE]-\d+)(?:\*\*)?\s*\|", re.IGNORECASE)
_LIST_DEF_RE = re.compile(r"^\s*[-*]\s+(?:\*\*)?([FE]-\d+)(?:\*\*)?\b", re.IGNORECASE)

_HEADER_FIELD_RE = re.compile(
    r"^[>\s*-]*(?:\*\*)?(运行模式|报告阶段|专业模块|覆盖率)(?:\*\*)?\s*[：:]\s*(.*)$"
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

_RAW_JSON_RE = re.compile(r"""\{["'][^"'\n]{1,60}["']\s*:""")

_CTRL_LATEX_RE = re.compile(
    r"[\x07\x08\x09\x0b\x0c\x0d](?:ext\{|rac\{|egin\{|lpha\b|ight\b|imes\b|extbf\{|extit\{)"
)
_BARE_LATEX_RE = re.compile(r"(?<![a-zA-Z\\])(?:ext|rac|imes|extbf)\{")
_PROSE_TILDE_RE = re.compile(
    r"(?:\d|[0-9](?:[年月日点时分秒%万亿]|MW|MWh|kW|kWh|MVA|kV|万元|亿元|小时))\s*(?<!~)~(?!~)\s*\d"
)
_URL_RE = re.compile(r"https?://\S+")
_TILDE_PATH_RE = re.compile(r"(?<![A-Za-z0-9_])~/[^\s),;'\"`]*")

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

    # Check non-code segments (prose, engine_block, math_block) for citations & definitions
    non_code_segs = [
        s for s in segments if s.kind not in ("fenced_code", "inline_code")
    ]

    # Track whether we are inside an evidence section for table/list row definitions
    in_evidence_section = False
    for seg in non_code_segs:
        for line_no, line in _iter_segment_lines(seg):
            if _H2_ANY_RE.match(line):
                in_evidence_section = bool(_EVIDENCE_H2_RE.match(line))

            # 1) Double brackets [[F-001]] or [[F-001]](#f-001)
            for m in _DOUBLE_BRACKET_RE.finditer(line):
                issues.append(
                    LintIssue(
                        rule_id="HB1",
                        rule_name="evidence_anchor_integrity",
                        line=line_no,
                        message=f"发现双括号异常证据链接 `{m.group(0)}`",
                        detail=f"应改用单括号格式 [{m.group(1).upper()}](#{m.group(1).lower()})",
                    )
                )

            # 2) Normal citations [F-001](#f-001) (exclude those immediately preceded by '[' already caught)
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

            # 3) Definitions in report
            for m in _HTML_ID_RE.finditer(line):
                defined_ids.add(m.group(1).upper())
            hm = _HEADING_DEF_RE.match(line)
            if hm:
                defined_ids.add(hm.group(1).upper())
            if in_evidence_section:
                tm = _TABLE_DEF_RE.match(line)
                if tm:
                    defined_ids.add(tm.group(1).upper())
                lm = _LIST_DEF_RE.match(line)
                if lm:
                    defined_ids.add(lm.group(1).upper())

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


def _check_hb2_status_header(
    segments: List[Segment],
    manifest: Optional[Dict[str, Any]],
) -> List[LintIssue]:
    issues: List[LintIssue] = []
    required_fields = ("运行模式", "报告阶段", "专业模块", "覆盖率")
    found_fields: Dict[str, Tuple[int, str]] = {}

    for seg in segments:
        if seg.kind == "fenced_code":
            continue
        for line_no, line in _iter_segment_lines(seg):
            if line_no > 30:
                continue
            m = _HEADER_FIELD_RE.match(line)
            if m:
                key = m.group(1)
                val = m.group(2).strip()
                if key not in found_fields:
                    found_fields[key] = (line_no, val)

    for key in required_fields:
        if key not in found_fields or not found_fields[key][1]:
            issues.append(
                LintIssue(
                    rule_id="HB2",
                    rule_name="status_header_consistency",
                    line=1,
                    message=f"报告头部缺少必填状态字段 `{key}` 或字段为空",
                    detail="前 30 行必须包含 运行模式、报告阶段、专业模块、覆盖率",
                )
            )

    if "报告阶段" not in found_fields:
        return issues

    stage_line, stage_val = found_fields["报告阶段"]
    if stage_val.lower() != "final":
        return issues

    # Final stage consistency checks
    if "专业模块" in found_fields:
        mod_line, mod_val = found_fields["专业模块"]
        bm = _BAD_MODULE_STATUS_WORD_RE.search(mod_val)
        if bm:
            issues.append(
                LintIssue(
                    rule_id="HB2",
                    rule_name="status_header_consistency",
                    line=mod_line,
                    message=f"报告阶段为 final，但专业模块头信息包含 `{bm.group(1)}`",
                    detail=mod_val,
                )
            )

    if isinstance(manifest, dict) and isinstance(manifest.get("run"), dict):
        run_obj = manifest["run"]
        skipped_reason = str(run_obj.get("skipped_reason") or "").strip()
        exec_raw = run_obj.get("executed_modules")
        exec_map: Dict[str, Dict[str, Any]] = {}
        if isinstance(exec_raw, dict):
            for k, v in exec_raw.items():
                exec_map[str(k)] = dict(v) if isinstance(v, dict) else {"status": str(v)}
        elif isinstance(exec_raw, list):
            for idx, item in enumerate(exec_raw):
                if isinstance(item, dict):
                    name = str(item.get("module") or item.get("name") or item.get("id") or idx)
                    exec_map[name] = dict(item)

        for mod_name, info in exec_map.items():
            for field in ("status", "result", "dispatch"):
                val = str(info.get(field) or "").strip().lower()
                if val in _BAD_MODULE_STATUSES:
                    issues.append(
                        LintIssue(
                            rule_id="HB2",
                            rule_name="status_header_consistency",
                            line=stage_line,
                            message=f"报告阶段为 final，但 file_manifest.json 中模块 `{mod_name}` 状态为 `{val}`",
                            detail=f"run.executed_modules.{mod_name}.{field}={val}",
                        )
                    )
                    break

        if skipped_reason != "out_of_scope_single_file":
            planned = run_obj.get("planned_modules") or []
            for p in planned:
                p_name = p if isinstance(p, str) else str(p.get("module") or p.get("name") or "")
                if not p_name:
                    continue
                if p_name not in exec_map:
                    issues.append(
                        LintIssue(
                            rule_id="HB2",
                            rule_name="status_header_consistency",
                            line=stage_line,
                            message=f"报告阶段为 final，但计划模块 `{p_name}` 未在 executed_modules 中执行",
                            detail="除非 skipped_reason=out_of_scope_single_file，否则 final 不允许缺漏计划模块",
                        )
                    )
                else:
                    m_info = exec_map[p_name]
                    m_status = str(m_info.get("status") or m_info.get("result") or "").strip().lower()
                    m_reason = str(m_info.get("reason") or m_info.get("skipped_reason") or "").strip()
                    if m_status == "skipped" and not m_reason:
                        issues.append(
                            LintIssue(
                                rule_id="HB2",
                                rule_name="status_header_consistency",
                                line=stage_line,
                                message=f"报告阶段为 final，计划模块 `{p_name}` 标记 skipped 但缺少有效原因",
                                detail="需补充 skipped reason 或降级为 partial_final",
                            )
                        )

    return issues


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


def _check_hb4_heading_hierarchy(segments: List[Segment], asset_type: str) -> List[LintIssue]:
    issues: List[LintIssue] = []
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

    return issues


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

            # 2) Unescaped tilde `~` ONLY in prose spans
            if seg.kind == "prose":
                cleaned = _URL_RE.sub(" ", line)
                cleaned = _TILDE_PATH_RE.sub(" ", cleaned)
                tm = _PROSE_TILDE_RE.search(cleaned)
                if tm:
                    issues.append(
                        LintIssue(
                            rule_id="HB5",
                            rule_name="math_escape_and_tilde",
                            line=line_no,
                            message=f"正文区间出现未转义波浪号 `{tm.group(0)}`（会触发 Markdown 删除线渲染）",
                            detail="数值/时间范围请改用 `至` 或带空格的 ` - `",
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

    for json_path in sorted(modules_dir.rglob("*.json")):
        data = _load_json(json_path)
        if not isinstance(data, dict) or "engine" not in data:
            continue
        if "table_file" not in data and "anchors" not in data:
            continue

        engine_name = str(data["engine"])
        engines_checked.append(engine_name)

        # Spot backtest solver integrity gate: block computed scenarios if constraints were unenforced/violated
        s_info = data.get("solver_info")
        if engine_name == "spot_backtest" and isinstance(s_info, dict):
            unenforced = bool(s_info.get("cycle_cap_unenforced"))
            viol_cnt = int(s_info.get("soc_violations") or 0) + int(s_info.get("cycle_cap_violations") or 0)
            sc_map = data.get("scenarios") if isinstance(data.get("scenarios"), dict) else {}
            computed_keys = [k for k, v in sc_map.items() if isinstance(v, dict) and v.get("status") == "computed"]
            if (unenforced or viol_cnt > 0) and computed_keys:
                issues.append(
                    LintIssue(
                        rule_id="HB6",
                        rule_name="engine_value_anchor_audit",
                        line=1,
                        message=f"spot_backtest 存在未生效或违例约束（cycle_cap_unenforced={unenforced}, violations={viol_cnt}），禁止输出已计算情景",
                        detail=f"受影响情景: {computed_keys}",
                    )
                )

        # 1) Table numeric multiset check
        table_file = data.get("table_file")
        if table_file:
            blocks = engine_blocks.get(engine_name, [])
            if not blocks:
                issues.append(
                    LintIssue(
                        rule_id="HB6",
                        rule_name="engine_value_anchor_audit",
                        line=1,
                        message=f"缺少引擎 `{engine_name}` 的嵌入式表格块 `<!-- engine:{engine_name} -->`",
                        detail=f"请嵌入 {json_path.parent.name}/{table_file}",
                    )
                )
            else:
                table_path = json_path.parent / str(table_file)
                if not table_path.is_file():
                    table_path = run_dir / str(table_file)
                if not table_path.is_file():
                    issues.append(
                        LintIssue(
                            rule_id="HB6",
                            rule_name="engine_value_anchor_audit",
                            line=blocks[0].start_line,
                            message=f"引擎 `{engine_name}` 引用了不存在的表格文件 `{table_file}`",
                            detail=str(json_path),
                        )
                    )
                else:
                    expected_text = table_path.read_text(encoding="utf-8")
                    report_text = "\n".join(b.text for b in blocks)
                    exp_counter = Counter(_extract_numeric_tokens(expected_text))
                    rep_counter = Counter(_extract_numeric_tokens(report_text))
                    if exp_counter != rep_counter:
                        missing = list((exp_counter - rep_counter).elements())
                        extra = list((rep_counter - exp_counter).elements())
                        issues.append(
                            LintIssue(
                                rule_id="HB6",
                                rule_name="engine_value_anchor_audit",
                                line=blocks[0].start_line,
                                message=f"引擎 `{engine_name}` 表格数值多重集与 {table_file} 不一致",
                                detail=f"missing={missing[:20]}, extra={extra[:20]}",
                            )
                        )

        # 2) Prose anchor check
        anchors = data.get("anchors")
        if isinstance(anchors, list):
            for anchor in anchors:
                if not isinstance(anchor, dict) or anchor.get("prose") is not True:
                    continue
                val = anchor.get("value")
                unit = str(anchor.get("unit") or "").strip()
                if val is None:
                    continue
                if _significant_digits_count(val) < 3 and not unit:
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
                            if not _same_sign(pval, target_val):
                                continue
                            if abs(pval - target_val) > tol:
                                continue
                            if unit_compact:
                                tail_compact = re.sub(r"\s+", "", tail).lower()
                                if not tail_compact.startswith(unit_compact):
                                    continue
                            matched = True
                            break
                    except (TypeError, ValueError):
                        matched = False

                if not matched:
                    issues.append(
                        LintIssue(
                            rule_id="HB6",
                            rule_name="engine_value_anchor_audit",
                            line=1,
                            message=f"引擎 `{engine_name}` 关键正文锚点 `{anchor.get('key', '')}` 未在正文复述",
                            detail=f"预期值 display={display!r} (value={val}, unit={unit!r})",
                        )
                    )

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


def lint_report(
    report_path: Path,
    run_dir: Optional[Path] = None,
    asset_type: str = "auto",
) -> Dict[str, Any]:
    """Run all v3.3 report lint rules and return structured lint report dict."""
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
    hard_blocks.extend(_check_hb2_status_header(segments, manifest))
    hard_blocks.extend(_check_hb3_raw_json_leak(segments))
    hard_blocks.extend(_check_hb4_heading_hierarchy(segments, asset_type))
    hard_blocks.extend(_check_hb5_math_and_tilde(segments))
    hb6_issues, engines_checked = _check_hb6_engine_audit(segments, run_dir)
    hard_blocks.extend(hb6_issues)

    soft_warnings.extend(_check_sw1_unread_negative_claims(segments, manifest))
    soft_warnings.extend(_check_sw2_table_placeholders(segments))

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
