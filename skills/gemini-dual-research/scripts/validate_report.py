#!/usr/bin/env python3
"""Automated Stage 4 exit-gate validator for gemini-dual-research v3.2+.

Enforces 8 strict rules on output/final_report.md:
  1. Audit invisibility in report body (including v3.2 internal tokens)
  2. Zero forbidden contrastive negation patterns
  3. Zero tilde characters outside code blocks, inline code, math, and URLs
  4. URL purity (no vertexaisearch, regional google.<tld>/url, shorteners, pseudo-homepages, or duplicate ref URLs)
  5. Anti-false-precision Markdown table & on-demand Mermaid flowchart TB readability gate
  6. Obsidian bidirectional block-link closure + verified_sources provenance & closed-terminal exemption
  7. Trailing chapter order (研究底稿与稽核追踪索引 before 参考文献与权威信源全索引, and 参考文献 is the final ## heading)
  8. Structural non-emptiness & section completeness
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

import url_policy  # noqa: E402

AUTHORITY_SUFFIXES = url_policy.AUTHORITY_SUFFIXES
AUTHORITY_DOMAINS = url_policy.AUTHORITY_DOMAINS
RESEARCH_DOMAINS = url_policy.RESEARCH_DOMAINS
SECONDARY_DOMAINS = url_policy.SECONDARY_DOMAINS
PORTAL_REPRINT_DOMAINS = url_policy.PORTAL_REPRINT_DOMAINS

_is_portal_reprint = url_policy.is_portal_reprint
_grade_footnote_url = url_policy.grade_url

AUDIT_LEAK_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Stage 2.5", re.compile(r"\bStage\s*2\.5\b", re.IGNORECASE)),
    ("Stage 3", re.compile(r"\bStage\s*3\b", re.IGNORECASE)),
    ("Stage 2a", re.compile(r"\bStage\s*2a\b", re.IGNORECASE)),
    ("Stage 2b", re.compile(r"\bStage\s*2b\b", re.IGNORECASE)),
    ("双初稿冲突", re.compile(r"双初稿冲突")),
    ("Draft A", re.compile(r"\bDraft\s+A\b", re.IGNORECASE)),
    ("Draft B", re.compile(r"\bDraft\s+B\b", re.IGNORECASE)),
    ("verify_calc_out.txt", re.compile(r"verify_calc_out\.txt")),
    ("worker-audit", re.compile(r"\bworker-audit\b", re.IGNORECASE)),
    ("worker-fetch", re.compile(r"\bworker-fetch\b", re.IGNORECASE)),
    ("worker-browser", re.compile(r"\bworker-browser\b", re.IGNORECASE)),
    ("critic-adversary", re.compile(r"\bcritic-adversary\b", re.IGNORECASE)),
    ("critic-method", re.compile(r"\bcritic-method\b", re.IGNORECASE)),
    ("GRADE_B_LOG_ONLY", re.compile(r"\bGRADE_B_LOG_ONLY\b")),
    ("CANDIDATE_VERIFIED", re.compile(r"\bCANDIDATE_VERIFIED\b")),
    ("URL_BATCH", re.compile(r"\bURL_BATCH\b")),
    ("claim_ledger.md", re.compile(r"\bclaim_ledger\.md\b")),
    ("mechanical_diff.md", re.compile(r"\bmechanical_diff\.md\b")),
    ("diff_and_targets.md", re.compile(r"\bdiff_and_targets\.md\b")),
    ("self_critique_and_targets.md", re.compile(r"\bself_critique_and_targets\.md\b")),
    ("verified_sources.json", re.compile(r"\bverified_sources\.json\b")),
    ("url_summary.md", re.compile(r"\burl_summary\.md\b")),
    ("urls_normalized.json", re.compile(r"\burls_normalized\.json\b")),
    ("prep_audit.py", re.compile(r"\bprep_audit\.py\b")),
    ("merge_ledger.py", re.compile(r"\bmerge_ledger\.py\b")),
    ("finalize_obsidian.py", re.compile(r"\bfinalize_obsidian\.py\b")),
    ("validate_report.py", re.compile(r"\bvalidate_report\.py\b")),
    ("harvest_gemini_url.py", re.compile(r"\bharvest_gemini_url\.py\b")),
]

# Tightened ledger ClaimID leak detector: catches [C120], (C07), C01 - C120, C01..C09,
# and context-anchored C10..C9999 while allowing domain codes such as C10, C30, C40, C919.
CLAIM_ID_RE = re.compile(
    r"[\[\(（]\s*C(?:0\d|[1-9]\d{1,3})\s*[\]\)）]"
    r"|\bC\d{1,4}\s*(?:-|至)\s*C\d{1,4}\b"
    r"|(?<![A-Za-z0-9_])C0[1-9](?![A-Za-z0-9_])"
    r"|(?:主张|条目|台账|编号|对应|参考|见|Claim)\s*[:：]?\s*C\d{1,4}\b",
    re.IGNORECASE,
)

# Balanced single-level parentheses inside URLs (e.g. Wikipedia/gov URLs)
DIRECT_URL_RE = re.compile(r"https?://(?:[^\s<>()\[\]\"'`]+|\([^\s()]*\))+")
URL_STRIP_RE = DIRECT_URL_RE

CONTRASTIVE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("不是...而是", re.compile(r"不是[^。；！？\n]{1,35}而是")),
    ("并非...而是", re.compile(r"并非[^。；！？\n]{1,35}而是")),
    ("而不是", re.compile(r"而不是")),
]

INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
PROTECTED_INLINE_RE = re.compile(
    r"(`+)(?:(?!\1)[^\n])+?\1"
    r"|(?<!\\)\$\$[^\n]+?(?<!\\)\$\$"
    r"|(?<!\\)(?<!\$)\$(?!\$)(?!\s)[^\$\n]+?(?<!\\)(?<!\s)\$(?!\d)(?!\$)"
)
H2_RE = re.compile(r"^##\s+(.+?)\s*$")
H1_RE = re.compile(r"^#\s+\S")
TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?\s*$")
MERMAID_RE = re.compile(r"^\s*```mermaid\b", re.IGNORECASE)
DATE_RE = re.compile(r"\b((?:19|20)\d{2}-(?:0[1-9]|1[0-2])-(?:0[1-9]|[12]\d|3[01]))\b")

FOOTNOTE_DEF_RE = re.compile(r"^\[\^(R\d+[a-zA-Z]?)\]:(.*)$")
FOOTNOTE_REF_RE = re.compile(r"\[\^(R\d+[a-zA-Z]?)\](?!:)")
COMPILED_REF_RE = re.compile(r"\[\[#\^(R\d+[a-zA-Z]?)(?:\\)?\|(?:\[\1\])\]\]")
UNESCAPED_TABLE_REF_RE = re.compile(r"\[\[#\^(R\d+[a-zA-Z]?)(?<!\\)\|(?:\[\1\])\]\]")
COMPILED_DEF_RE = re.compile(r"^-\s+\*\*(R\d+[a-zA-Z]?)\*\*\s+(.+?)\s+\^\1\s*$")
COMPILED_DEF_PREFIX_RE = re.compile(r"^-\s+\*\*(R\d+[a-zA-Z]?)\*\*\s+")
BACKLINK_CHAIN_STRIP_RE = re.compile(r"\s+·\s+↩\s+.*$")
BACKLINK_TARGET_RE = re.compile(r"\[\[#\^((?:p|t)\d+)\|[^\]]+\]\]")
TRAILING_BLOCK_ID_RE = re.compile(r"\s+\^([A-Za-z0-9-]+)\s*$")
STANDALONE_BLOCK_ID_RE = re.compile(r"^\^([A-Za-z0-9-]+)\s*$")

MERMAID_FLOWCHART_RE = re.compile(r"^(?:flowchart|graph)\s+(\S+)", re.IGNORECASE)
MERMAID_SKIP_STMT_RE = re.compile(
    r"^(?:subgraph\b|end\b|style\b|classDef\b|class\b|linkStyle\b|click\b|direction\b)",
    re.IGNORECASE,
)
MERMAID_QUOTED_LABEL_RE = re.compile(r'[\[\(\{]+\s*"([^"]*)"\s*[\]\)\}]+')
MERMAID_NODE_ID_RE = re.compile(r"(?<![A-Za-z0-9_-])([A-Za-z][A-Za-z0-9_-]*)\s*(?:\[|\(|\{)")

META_RUN_MODE_RE = re.compile(r"^\s*[-*]\s*\*\*[^*\n]*运行模式[^*\n]*\*\*")
AUDIT_INDEX_TITLE = "研究底稿与稽核追踪索引"
REFS_INDEX_TITLE = "参考文献与权威信源全索引"


@dataclass
class Violation:
    rule: str
    lineno: int
    message: str
    match: str


def _visual_width(text: str) -> int:
    """Compute visual width: CJK/fullwidth chars = 2, ASCII/halfwidth chars = 1."""
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)


def _strip_protected_inline(line: str) -> str:
    return PROTECTED_INLINE_RE.sub(" ", line)


def _clean_url_token(raw_url: str) -> str:
    u = (raw_url or "").strip()
    while u and u[-1] in ".,;:!?":
        u = u[:-1]
    while u.endswith(")") and u.count(")") > u.count("("):
        u = u[:-1]
    return u


def _extract_urls(line: str) -> list[str]:
    return [_clean_url_token(m.group(0)) for m in DIRECT_URL_RE.finditer(line)]


def _parse_lines_with_blocks(
    lines: list[str],
) -> tuple[list[tuple[int, str, bool, bool]], list[tuple[int, list[tuple[int, str]]]]]:
    """Return (annotated_lines, mermaid_blocks).

    annotated_lines: (1-based lineno, line_text, in_fenced_code, in_math_block)
    mermaid_blocks:  (start_lineno, [(lineno, line_text), ...])
    """
    annotated: list[tuple[int, str, bool, bool]] = []
    mermaid_blocks: list[tuple[int, list[tuple[int, str]]]] = []
    in_fence = False
    in_math = False
    in_mermaid = False
    cur_mermaid_start = 0
    cur_mermaid_lines: list[tuple[int, str]] = []

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if not in_math and stripped.startswith("```"):
            if not in_fence:
                in_fence = True
                if MERMAID_RE.match(line):
                    in_mermaid = True
                    cur_mermaid_start = idx
                    cur_mermaid_lines = []
            else:
                if in_mermaid:
                    mermaid_blocks.append((cur_mermaid_start, cur_mermaid_lines))
                    in_mermaid = False
                in_fence = False
            annotated.append((idx, line, True, False))
            continue

        if in_fence:
            if in_mermaid:
                cur_mermaid_lines.append((idx, line))
            annotated.append((idx, line, True, False))
            continue

        if stripped.startswith("$$"):
            if in_math:
                annotated.append((idx, line, False, True))
                in_math = False
                continue
            if len(stripped) > 2 and stripped.endswith("$$"):
                annotated.append((idx, line, False, True))
                continue
            annotated.append((idx, line, False, True))
            in_math = True
            continue

        annotated.append((idx, line, False, in_math))

    if in_mermaid:
        mermaid_blocks.append((cur_mermaid_start, cur_mermaid_lines))
    return annotated, mermaid_blocks


def _validate_mermaid_blocks(
    mermaid_blocks: list[tuple[int, list[tuple[int, str]]]],
) -> list[Violation]:
    """Validate flowchart/graph Mermaid blocks for direction, node cap, and visual width."""
    violations: list[Violation] = []
    for start_ln, block_lines in mermaid_blocks:
        directive_dir: str | None = None
        first_eff_idx = -1
        for i, (_ln, raw) in enumerate(block_lines):
            s = raw.strip()
            if not s or s.startswith("%%"):
                continue
            first_eff_idx = i
            m_fc = MERMAID_FLOWCHART_RE.match(s)
            if m_fc:
                directive_dir = m_fc.group(1).upper()
            break

        if directive_dir is None:
            continue

        has_subgraph = False
        node_ids: set[str] = set()
        for ln, raw in block_lines[first_eff_idx + 1 :]:
            s = raw.strip()
            if not s or s.startswith("%%"):
                continue
            if re.match(r"^subgraph\b", s, re.IGNORECASE):
                has_subgraph = True
                continue
            if MERMAID_SKIP_STMT_RE.match(s):
                continue

            for m_lbl in MERMAID_QUOTED_LABEL_RE.finditer(s):
                label_text = m_lbl.group(1)
                for sub in re.split(r"<br\s*/?>", label_text, flags=re.IGNORECASE):
                    sub_clean = sub.strip()
                    w = _visual_width(sub_clean)
                    if w > 36:
                        violations.append(
                            Violation(
                                "EVIDENCE_TABLE_AND_TIMELINE",
                                ln,
                                f"Mermaid node label sub-line exceeds 36 visual units ({w} > 36); split with <br/> and tighten wording",
                                sub_clean[:60],
                            )
                        )

            s_no_quotes = re.sub(r'"[^"]*"', '""', s)
            for m_nid in MERMAID_NODE_ID_RE.finditer(s_no_quotes):
                node_ids.add(m_nid.group(1))

        if directive_dir in ("LR", "RL") and (len(node_ids) > 6 or has_subgraph):
            violations.append(
                Violation(
                    "EVIDENCE_TABLE_AND_TIMELINE",
                    start_ln,
                    f"Horizontal Mermaid '{directive_dir}' forbidden with {len(node_ids)} nodes / subgraph; use vertical 'flowchart TB'",
                    f"flowchart {directive_dir}",
                )
            )
        if len(node_ids) > 14:
            violations.append(
                Violation(
                    "EVIDENCE_TABLE_AND_TIMELINE",
                    start_ln,
                    f"Mermaid flowchart has {len(node_ids)} nodes (> 14 cap); distill to causal skeleton and keep details in milestone table",
                    f"nodes={len(node_ids)}",
                )
            )
    return violations


def _matches_terminal_source(
    fid: str,
    content_core: str,
    terminal_records: list[dict[str, Any]],
) -> bool:
    """Check whether a URL-less reference matches a verified access='terminal' entry."""
    if not terminal_records:
        return False
    has_terminal_cue = ("机构研报·终端" in content_core) or ("闭源终端" in content_core)
    for rec in terminal_records:
        rec_ref = str(rec.get("ref_id") or "")
        rec_id = str(rec.get("report_id") or "")
        rec_title = str(rec.get("report_title") or rec.get("title") or "")
        rec_tool = str(rec.get("tool") or "")
        id_hit = bool(rec_id and rec_id != "-" and rec_id in content_core)
        title_hit = bool(rec_title and rec_title in content_core)
        tool_hit = bool(rec_tool and rec_tool in content_core)
        if rec_ref == fid and (has_terminal_cue or id_hit or title_hit or tool_hit):
            return True
        if has_terminal_cue and (id_hit or title_hit):
            return True
    return False


def _has_real_evidence_table(
    annotated: list[tuple[int, str, bool, bool]],
    h2_headings: list[tuple[int, str]],
    total_lines: int,
) -> bool:
    """Verify anti-false-precision table marker is paired with a real Markdown table."""
    required_table_markers = (
        "模型输入来源与敏感性边界表",
        "核心推断依据与证据层级表",
        "模型输入来源",
        "核心推断依据",
    )
    table_sep_lines: set[int] = set()
    marker_lines: list[int] = []
    for lineno, line, in_fence, in_math in annotated:
        if in_fence or in_math:
            continue
        if TABLE_SEP_RE.match(line):
            table_sep_lines.add(lineno)
        if any(m in line for m in required_table_markers):
            marker_lines.append(lineno)

    if not marker_lines or not table_sep_lines:
        return False

    # Build H2 section ranges
    sec_ranges: list[tuple[int, int]] = []
    for pos, (ln, _t) in enumerate(h2_headings):
        end_ln = h2_headings[pos + 1][0] - 1 if pos + 1 < len(h2_headings) else total_lines
        sec_ranges.append((ln, end_ln))

    for m_ln in marker_lines:
        # Check within 25 lines after marker
        if any(m_ln <= t_ln <= m_ln + 25 for t_ln in table_sep_lines):
            return True
        # Or within the same H2 section
        for s_lo, s_hi in sec_ranges:
            if s_lo <= m_ln <= s_hi and any(s_lo <= t_ln <= s_hi for t_ln in table_sep_lines):
                return True
    return False


def validate_report_text(
    text: str,
    min_events_mermaid: int = 0,
    allow_raw_footnotes: bool = False,
    verified_sources: list[dict[str, Any]] | None = None,
) -> tuple[list[Violation], dict[str, Any]]:
    violations: list[Violation] = []
    lines = text.splitlines()
    annotated, mermaid_blocks = _parse_lines_with_blocks(lines)

    # Identify H2 sections outside code fences and display math
    h2_headings: list[tuple[int, str]] = []
    for lineno, line, in_fence, in_math in annotated:
        if in_fence or in_math:
            continue
        m = H2_RE.match(line)
        if m:
            h2_headings.append((lineno, m.group(1).strip()))

    audit_idx_start: int | None = None
    audit_idx_end: int | None = None
    refs_idx_start: int | None = None
    refs_idx_end: int | None = None

    for pos, (lineno, title) in enumerate(h2_headings):
        if title == AUDIT_INDEX_TITLE and audit_idx_start is None:
            audit_idx_start = lineno
            audit_idx_end = h2_headings[pos + 1][0] - 1 if pos + 1 < len(h2_headings) else len(lines)
        if title == REFS_INDEX_TITLE and refs_idx_start is None:
            refs_idx_start = lineno
            refs_idx_end = h2_headings[pos + 1][0] - 1 if pos + 1 < len(h2_headings) else len(lines)

    def in_audit_index(lineno: int) -> bool:
        return audit_idx_start is not None and audit_idx_end is not None and audit_idx_start <= lineno <= audit_idx_end

    def in_refs_index(lineno: int) -> bool:
        return refs_idx_start is not None and refs_idx_end is not None and refs_idx_start <= lineno <= refs_idx_end

    # Rule 8: non-empty & basic structure
    if not text.strip():
        violations.append(Violation("EMPTY_OR_INCOMPLETE", 1, "Report is empty", ""))
        return violations, {
            "footnotes": 0,
            "distinct_dates": 0,
            "portal_reprints_count": 0,
            "a_direct_count": 0,
            "a_research_count": 0,
            "b_secondary_count": 0,
            "terminal_sources_count": 0,
            "provenance_checked": verified_sources is not None,
            "fetched_ratio": None,
        }

    has_h1 = any(H1_RE.match(line) for _, line, in_fence, in_math in annotated if not in_fence and not in_math)
    if not has_h1:
        violations.append(Violation("EMPTY_OR_INCOMPLETE", 1, "Missing top-level '# ' title", ""))

    substantive_h2 = [
        (ln, t) for ln, t in h2_headings if t not in (AUDIT_INDEX_TITLE, REFS_INDEX_TITLE)
    ]
    if not substantive_h2:
        violations.append(Violation("EMPTY_OR_INCOMPLETE", 1, "Missing substantive '## ' report chapters", ""))

    for pos, (lineno, title) in enumerate(h2_headings):
        next_ln = h2_headings[pos + 1][0] if pos + 1 < len(h2_headings) else len(lines) + 1
        section_body = [lines[i - 1].strip() for i in range(lineno + 1, next_ln) if lines[i - 1].strip()]
        if not section_body:
            violations.append(Violation("EMPTY_OR_INCOMPLETE", lineno, f"Section '## {title}' has empty body", f"## {title}"))

    # Rule 7: Trailing chapter order
    if audit_idx_start is None:
        violations.append(Violation("TRAILING_CHAPTER_ORDER", len(lines), f"Missing '## {AUDIT_INDEX_TITLE}'", ""))
    if refs_idx_start is None:
        violations.append(Violation("TRAILING_CHAPTER_ORDER", len(lines), f"Missing '## {REFS_INDEX_TITLE}'", ""))
    if audit_idx_start is not None and refs_idx_start is not None:
        if audit_idx_start >= refs_idx_start:
            violations.append(
                Violation(
                    "TRAILING_CHAPTER_ORDER",
                    refs_idx_start,
                    f"'## {AUDIT_INDEX_TITLE}' (L{audit_idx_start}) must appear before '## {REFS_INDEX_TITLE}' (L{refs_idx_start})",
                    f"## {REFS_INDEX_TITLE}",
                )
            )
        last_h2_ln, last_h2_title = h2_headings[-1]
        if last_h2_title != REFS_INDEX_TITLE:
            violations.append(
                Violation(
                    "TRAILING_CHAPTER_ORDER",
                    last_h2_ln,
                    f"'## {REFS_INDEX_TITLE}' must be the final '## ' heading, found '## {last_h2_title}' after it",
                    f"## {last_h2_title}",
                )
            )

    allowed_web_norms: set[str] = set()
    terminal_records: list[dict[str, Any]] = []
    fetched_ratio: float | None = None
    if verified_sources is not None:
        for rec in verified_sources:
            if not isinstance(rec, dict):
                continue
            if rec.get("access") == "terminal":
                terminal_records.append(rec)
            elif rec.get("url"):
                allowed_web_norms.add(url_policy.normalize_url(str(rec["url"])))
        if verified_sources:
            fetched_cnt = sum(1 for r in verified_sources if isinstance(r, dict) and r.get("fetched"))
            fetched_ratio = round(fetched_cnt / len(verified_sources), 4)
        else:
            fetched_ratio = 0.0

    # Rule 1, 2, 3, 4, 5(dates), 6 line-by-line scans
    body_dates: set[str] = set()
    has_mermaid = len(mermaid_blocks) > 0
    refs_found: dict[str, int] = {}
    defs_found: dict[str, tuple[int, str, str]] = {}
    body_block_ids: dict[str, int] = {}
    pending_backlink_checks: list[tuple[int, str, str]] = []

    for lineno, line, in_fence, in_math in annotated:
        if in_fence:
            continue

        # Rule 1: Audit invisibility (exclude top run-mode meta line, audit index, and refs index for Cxx)
        if not in_audit_index(lineno) and not META_RUN_MODE_RE.match(line):
            for label, pat in AUDIT_LEAK_PATTERNS:
                m = pat.search(line)
                if m:
                    violations.append(
                        Violation("AUDIT_LEAK", lineno, f"Forbidden internal audit token '{label}' in body", m.group(0))
                    )
            if not in_refs_index(lineno) and not in_math:
                stripped_for_cid = INLINE_CODE_RE.sub(" ", URL_STRIP_RE.sub(" ", line))
                m_cid = CLAIM_ID_RE.search(stripped_for_cid)
                if m_cid:
                    violations.append(
                        Violation("AUDIT_LEAK", lineno, "Internal claim ID leaked in body", m_cid.group(0))
                    )

        # Rule 2: Forbidden contrastive negation
        for label, pat in CONTRASTIVE_PATTERNS:
            m = pat.search(line)
            if m:
                violations.append(
                    Violation("CONTRASTIVE_NEGATION", lineno, f"Forbidden contrastive negation ({label})", m.group(0))
                )

        # Rule 3: Forbidden tilde outside inline code, inline/display math, and URLs
        if not in_math:
            line_for_tilde = URL_STRIP_RE.sub("", _strip_protected_inline(line))
            if "~" in line_for_tilde:
                violations.append(
                    Violation("FORBIDDEN_TILDE", lineno, "Forbidden tilde character '~' in prose/table", line.strip()[:120])
                )

        # Rule 4: URL purity (vertexaisearch, regional google.<tld>/url, shorteners, bare/pseudo homepages)
        for url in _extract_urls(line):
            if url_policy.is_google_redirect(url):
                violations.append(Violation("URL_PURITY", lineno, "Google redirect URL forbidden", url))
            elif url_policy.is_opaque_or_shortener(url):
                violations.append(
                    Violation("URL_PURITY", lineno, "Opaque redirect or URL shortener forbidden", url)
                )
            elif url_policy.is_homepage_or_pseudo_homepage(url):
                violations.append(
                    Violation("URL_PURITY", lineno, "Bare or pseudo homepage URL forbidden", url)
                )
            elif url_policy.is_search_or_listing_page(url):
                violations.append(
                    Violation(
                        "URL_PURITY",
                        lineno,
                        "Site-search or directory/listing page URL forbidden (cite concrete inner document)",
                        url,
                    )
                )

        # Collect dates outside Refs section, audit index, and top metadata for Rule 5
        if not in_refs_index(lineno) and not in_audit_index(lineno) and not in_math and lineno > 5:
            for dm in DATE_RE.finditer(line):
                body_dates.add(dm.group(1))

        if in_math:
            continue

        # Rule 6: Citation collection (compiled bidirectional block links vs legacy raw footnotes)
        if allow_raw_footnotes:
            m_def = FOOTNOTE_DEF_RE.match(line)
            if m_def:
                fid, content = m_def.group(1), m_def.group(2).strip()
                if fid in defs_found:
                    violations.append(
                        Violation("OBSIDIAN_FOOTNOTE_CLOSURE", lineno, f"Duplicate footnote definition [^{fid}]", f"[^{fid}]:")
                    )
                defs_found[fid] = (lineno, content, content)
                content_no_url = URL_STRIP_RE.sub(" ", content)
                m_fn_cid = CLAIM_ID_RE.search(content_no_url)
                if m_fn_cid:
                    violations.append(
                        Violation("OBSIDIAN_FOOTNOTE_CLOSURE", lineno, f"Footnote [^{fid}] leaks internal claim ID", m_fn_cid.group(0))
                    )
            else:
                scan_line = _strip_protected_inline(line)
                for m_ref in FOOTNOTE_REF_RE.finditer(scan_line):
                    fid = m_ref.group(1)
                    if fid not in refs_found:
                        refs_found[fid] = lineno
        else:
            scan_line = _strip_protected_inline(line)
            m_raw_def = FOOTNOTE_DEF_RE.match(line)
            if m_raw_def:
                violations.append(
                    Violation(
                        "OBSIDIAN_FOOTNOTE_CLOSURE",
                        lineno,
                        f"Uncompiled raw footnote definition [^{m_raw_def.group(1)}]: detected; run finalize_obsidian.py first",
                        f"[^{m_raw_def.group(1)}]:",
                    )
                )
            else:
                m_raw_ref = FOOTNOTE_REF_RE.search(scan_line)
                if m_raw_ref:
                    violations.append(
                        Violation(
                            "OBSIDIAN_FOOTNOTE_CLOSURE",
                            lineno,
                            f"Uncompiled raw footnote [^{m_raw_ref.group(1)}] detected; run finalize_obsidian.py first",
                            m_raw_ref.group(0),
                        )
                    )

            if in_refs_index(lineno):
                m_cdef = COMPILED_DEF_RE.match(line)
                if m_cdef:
                    fid, content = m_cdef.group(1), m_cdef.group(2).strip()
                    if fid in defs_found:
                        violations.append(
                            Violation("OBSIDIAN_FOOTNOTE_CLOSURE", lineno, f"Duplicate reference definition **{fid}**", f"**{fid}**")
                        )
                    content_core = BACKLINK_CHAIN_STRIP_RE.sub("", content)
                    defs_found[fid] = (lineno, content, content_core)
                    content_no_url = URL_STRIP_RE.sub(" ", content_core)
                    m_fn_cid = CLAIM_ID_RE.search(content_no_url)
                    if m_fn_cid:
                        violations.append(
                            Violation("OBSIDIAN_FOOTNOTE_CLOSURE", lineno, f"Reference {fid} leaks internal claim ID", m_fn_cid.group(0))
                        )
                    backlinks = BACKLINK_TARGET_RE.findall(content)
                    if not backlinks:
                        violations.append(
                            Violation("OBSIDIAN_FOOTNOTE_CLOSURE", lineno, f"Reference {fid} missing exact backlink(s) to ^pNN/^tNN", line.strip()[:100])
                        )
                    for target_bid in backlinks:
                        pending_backlink_checks.append((lineno, fid, target_bid))
                elif COMPILED_DEF_PREFIX_RE.match(line):
                    violations.append(
                        Violation(
                            "OBSIDIAN_FOOTNOTE_CLOSURE",
                            lineno,
                            "Compiled reference line missing trailing ^Rxx block ID",
                            line.strip()[:100],
                        )
                    )
            else:
                stripped = line.strip()
                m_stand = STANDALONE_BLOCK_ID_RE.match(stripped)
                if m_stand:
                    bid = m_stand.group(1)
                    if bid in body_block_ids:
                        violations.append(
                            Violation(
                                "OBSIDIAN_FOOTNOTE_CLOSURE",
                                lineno,
                                f"Duplicate body block ID ^{bid} (first seen at L{body_block_ids[bid]})",
                                f"^{bid}",
                            )
                        )
                    else:
                        body_block_ids[bid] = lineno
                    if lineno >= 2 and lines[lineno - 2].lstrip().startswith("|"):
                        violations.append(
                            Violation(
                                "OBSIDIAN_FOOTNOTE_CLOSURE",
                                lineno,
                                f"Table block ID ^{bid} must be separated from the table's last row by a blank line",
                                f"^{bid}",
                            )
                        )
                else:
                    m_trail = TRAILING_BLOCK_ID_RE.search(line)
                    if m_trail:
                        bid = m_trail.group(1)
                        if bid in body_block_ids:
                            violations.append(
                                Violation(
                                    "OBSIDIAN_FOOTNOTE_CLOSURE",
                                    lineno,
                                    f"Duplicate body block ID ^{bid} (first seen at L{body_block_ids[bid]})",
                                    f"^{bid}",
                                )
                            )
                        else:
                            body_block_ids[bid] = lineno

                if line.lstrip().startswith("|"):
                    for m_unesc in UNESCAPED_TABLE_REF_RE.finditer(scan_line):
                        violations.append(
                            Violation(
                                "OBSIDIAN_FOOTNOTE_CLOSURE",
                                lineno,
                                f"Unescaped pipe in table citation for {m_unesc.group(1)}; must use [[#^{m_unesc.group(1)}\\|[{m_unesc.group(1)}]]]",
                                m_unesc.group(0),
                            )
                        )

                for m_cref in COMPILED_REF_RE.finditer(scan_line):
                    fid = m_cref.group(1)
                    if fid not in refs_found:
                        refs_found[fid] = lineno

    # Rule 5: Real anti-false-precision Markdown table & on-demand Mermaid readability gate
    if not _has_real_evidence_table(annotated, h2_headings, len(lines)):
        violations.append(
            Violation(
                "EVIDENCE_TABLE_AND_TIMELINE",
                1,
                "Missing anti-false-precision Markdown table (模型输入来源与敏感性边界表 or 核心推断依据与证据层级表)",
                "",
            )
        )
    if min_events_mermaid > 0 and len(body_dates) >= min_events_mermaid and not has_mermaid:
        violations.append(
            Violation(
                "EVIDENCE_TABLE_AND_TIMELINE",
                1,
                f"Detected {len(body_dates)} distinct milestone dates (>= {min_events_mermaid}) without a ```mermaid timeline block",
                ", ".join(sorted(body_dates)[:6]),
            )
        )
    violations.extend(_validate_mermaid_blocks(mermaid_blocks))

    # Rule 6: Reference URL presence, duplicate-URL padding, provenance & terminal exemption
    seen_ref_urls: dict[str, tuple[str, int]] = {}
    portal_reprints_count = 0
    a_direct_count = 0
    a_research_count = 0
    b_secondary_count = 0
    terminal_sources_count = 0

    for fid, (ln, _content, content_core) in defs_found.items():
        ref_urls = _extract_urls(content_core)
        if not ref_urls:
            if verified_sources is not None and _matches_terminal_source(fid, content_core, terminal_records):
                terminal_sources_count += 1
                a_research_count += 1
            else:
                violations.append(
                    Violation(
                        "OBSIDIAN_FOOTNOTE_CLOSURE",
                        ln,
                        f"Reference {fid} missing direct URL (and not an exempt access='terminal' entry)",
                        content_core[:100],
                    )
                )
            continue

        primary_url = ref_urls[0]
        norm_primary = url_policy.normalize_url(primary_url)
        if norm_primary in seen_ref_urls:
            first_fid, first_ln = seen_ref_urls[norm_primary]
            violations.append(
                Violation(
                    "URL_PURITY",
                    ln,
                    f"Duplicate normalized URL in {fid} (already used by {first_fid} at L{first_ln})",
                    norm_primary,
                )
            )
        else:
            seen_ref_urls[norm_primary] = (fid, ln)

        if verified_sources is not None:
            for u in ref_urls:
                nu = url_policy.normalize_url(u)
                if nu not in allowed_web_norms:
                    violations.append(
                        Violation(
                            "SOURCE_PROVENANCE",
                            ln,
                            f"Reference {fid} URL not found in verified_sources.json (possible unverified/fabricated URL)",
                            u,
                        )
                    )

        if _is_portal_reprint(primary_url):
            portal_reprints_count += 1
        grade = _grade_footnote_url(primary_url)
        if grade == "A-DIRECT":
            a_direct_count += 1
        elif grade == "A-RESEARCH":
            a_research_count += 1
        elif grade == "B-SECONDARY":
            b_secondary_count += 1

    # Rule 6: Citation closure & sequential numbering
    refs_set = set(refs_found.keys())
    defs_set = set(defs_found.keys())
    if not defs_set or not refs_set:
        violations.append(
            Violation(
                "OBSIDIAN_FOOTNOTE_CLOSURE",
                len(lines),
                f"Expected at least 1 matched Obsidian citation (refs={len(refs_set)}, defs={len(defs_set)})",
                "",
            )
        )
    else:
        for missing_def in sorted(refs_set - defs_set):
            violations.append(
                Violation(
                    "OBSIDIAN_FOOTNOTE_CLOSURE",
                    refs_found[missing_def],
                    f"Orphan citation {missing_def} has no definition in Refs section",
                    missing_def,
                )
            )
        for unused_def in sorted(defs_set - refs_set):
            violations.append(
                Violation(
                    "OBSIDIAN_FOOTNOTE_CLOSURE",
                    defs_found[unused_def][0],
                    f"Unused reference definition {unused_def} is never cited in body",
                    unused_def,
                )
            )
        expected_ids = {f"R{i:02d}" for i in range(1, len(defs_set) + 1)}
        if defs_set != expected_ids:
            bad_ids = sorted(defs_set - expected_ids)
            missing_ids = sorted(expected_ids - defs_set)
            sample_ln = defs_found[bad_ids[0]][0] if bad_ids else len(lines)
            violations.append(
                Violation(
                    "OBSIDIAN_FOOTNOTE_CLOSURE",
                    sample_ln,
                    f"Reference IDs must be strictly sequential R01..R{len(defs_set):02d} (invalid={bad_ids}, missing={missing_ids})",
                    ", ".join(bad_ids or missing_ids),
                )
            )

    if not allow_raw_footnotes:
        for ln, fid, target_bid in pending_backlink_checks:
            if target_bid not in body_block_ids:
                violations.append(
                    Violation(
                        "OBSIDIAN_FOOTNOTE_CLOSURE",
                        ln,
                        f"Backlink target ^{target_bid} in {fid} does not exist in report body",
                        f"[[#^{target_bid}|...]]",
                    )
                )

    stats = {
        "footnotes": len(defs_set),
        "distinct_dates": len(body_dates),
        "portal_reprints_count": portal_reprints_count,
        "a_direct_count": a_direct_count,
        "a_research_count": a_research_count,
        "b_secondary_count": b_secondary_count,
        "terminal_sources_count": terminal_sources_count,
        "provenance_checked": verified_sources is not None,
        "fetched_ratio": fetched_ratio,
    }
    return violations, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Validate Stage 4 final_report.md for gemini-dual-research v3.2+.")
    parser.add_argument("--report", required=True)
    parser.add_argument(
        "--min-events-mermaid",
        type=int,
        default=0,
        help="Optional minimum body dates to require Mermaid (default 0 = on-demand; readability still enforced when present)",
    )
    parser.add_argument(
        "--verified-sources",
        default=None,
        help="Optional path to audit/verified_sources.json (auto-probed at ../audit/verified_sources.json when omitted)",
    )
    parser.add_argument(
        "--allow-raw-footnotes",
        action="store_true",
        help="Validate legacy uncompiled [^Rxx] draft footnotes instead of compiled Obsidian bidirectional block links",
    )
    args = parser.parse_args(argv)

    report_path = Path(args.report).expanduser().resolve()
    if not report_path.is_file():
        sys.stderr.write(f"FAIL: report not found: {report_path}\n")
        return 1

    verified_sources: list[dict[str, Any]] | None = None
    if args.verified_sources is not None:
        vs_path = Path(args.verified_sources).expanduser().resolve()
        if not vs_path.is_file():
            sys.stderr.write(f"FAIL: verified_sources file not found: {vs_path}\n")
            return 1
        try:
            loaded = json.loads(vs_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            sys.stderr.write(f"FAIL: invalid verified_sources JSON ({vs_path}): {exc}\n")
            return 1
        if not isinstance(loaded, list):
            sys.stderr.write(f"FAIL: verified_sources JSON must be a list: {vs_path}\n")
            return 1
        verified_sources = loaded
    else:
        auto_vs = report_path.parent.parent / "audit" / "verified_sources.json"
        if auto_vs.is_file():
            try:
                loaded = json.loads(auto_vs.read_text(encoding="utf-8"))
                if isinstance(loaded, list):
                    verified_sources = loaded
            except json.JSONDecodeError:
                pass

    text = report_path.read_text(encoding="utf-8")
    violations, stats = validate_report_text(
        text,
        min_events_mermaid=args.min_events_mermaid,
        allow_raw_footnotes=args.allow_raw_footnotes,
        verified_sources=verified_sources,
    )

    if not violations:
        summary = {
            "ok": True,
            "report": str(report_path),
            "footnotes": stats["footnotes"],
            "distinct_dates": stats["distinct_dates"],
            "violations_count": 0,
            "portal_reprints_count": stats["portal_reprints_count"],
            "a_direct_count": stats["a_direct_count"],
            "a_research_count": stats["a_research_count"],
            "b_secondary_count": stats["b_secondary_count"],
            "terminal_sources_count": stats["terminal_sources_count"],
            "provenance_checked": stats["provenance_checked"],
            "fetched_ratio": stats["fetched_ratio"],
        }
        sys.stdout.write(f"PASS: {report_path} (footnotes={stats['footnotes']}, rules=8/8 passed)\n")
        sys.stdout.write(json.dumps(summary, ensure_ascii=False) + "\n")
        return 0

    sys.stdout.write(f"FAIL: {report_path} ({len(violations)} violations)\n")
    for v in violations:
        sys.stdout.write(f"- [{v.rule}] L{v.lineno}: {v.message} | match={v.match}\n")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
