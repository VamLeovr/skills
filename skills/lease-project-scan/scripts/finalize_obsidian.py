#!/usr/bin/env python3
"""Deterministic, idempotent Obsidian bidirectional block-citation compiler.

Compiles draft (`[^F-001]`), legacy (`[F-001](#f-001)`), or already-compiled
citations and evidence definitions (`[^F-001]: ...`, Markdown table rows, or
`- **F-001** ...`) into Obsidian bidirectional block links:
  - Body non-table: `[[#^F-001|[F-001]]]` + trailing ` ^pNN` on source block
  - Body table:     `[[#^F-001\\|[F-001]]]` + standalone `^tNN` after blank line
  - Evidence index: `- **F-001** <content> · ↩ [[#^p01|0]] [[#^t01|3.1表]] ^F-001`

Exit codes:
  0  - Compiled successfully (or --check matched with no changes)
  1  - --check detected pending changes
  10 - Missing report, missing `## 证据索引`, or trailing `## ` heading after it
  20 - Citation closure error (orphan ref, unused def, duplicate def, invalid ID)
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from pathlib import Path

EVIDENCE_H2_RE = re.compile(r"^##\s+(?:\d+\.\s*)?.*证据.*$")
H2_RE = re.compile(r"^##\s+(.+?)\s*$")
HEADING_RE = re.compile(r"^(#{2,3})\s+(.+?)\s*$")
ANY_HEADING_RE = re.compile(r"^#{1,6}\s+")
HR_RE = re.compile(r"^\s*(?:---+|\*\*\*+|___+)\s*$")
LIST_ITEM_RE = re.compile(r"^(\s*)(?:[-*+]|\d+\.)\s+")
TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-{2,}:?\s*\|)+\s*:?-{2,}:?\s*\|?\s*$")

_ENGINE_OPEN_RE = re.compile(r"<!--\s*engine:[a-zA-Z0-9_-]+(?::[a-zA-Z0-9_-]+)?\s*-->")
_ENGINE_CLOSE_RE = re.compile(r"<!--\s*/engine\s*-->")

PROTECTED_INLINE_RE = re.compile(
    r"(`+)(?:(?!\1)[^\n])+?\1"
    r"|(?<!\\)\$\$[^\n]+?(?<!\\)\$\$"
    r"|(?<!\\)(?<!\$)\$(?!\$)(?!\s)[^\$\n]+?(?<!\\)(?<!\s)\$(?!\d)(?!\$)"
)

_ID_PAT = r"([FE]-\d+[a-zA-Z]?)"
ANY_REF_RE = re.compile(
    rf"\[\^{_ID_PAT}\](?!:)"
    rf"|(?<!\[)\[{_ID_PAT}\]\(#{_ID_PAT}\)"
    rf"|\[\[#\^{_ID_PAT}(?:\\)?\|(?:\[\4\])\]\]",
    re.IGNORECASE,
)
ADJACENT_COMPILED_RE = re.compile(
    r"(\[\[#\^(?:[FE]-\d+[a-zA-Z]?)(?:\\)?\|\[(?:[FE]-\d+[a-zA-Z]?)\]\]\])(?=\[\[#\^)",
    re.IGNORECASE,
)

RAW_DEF_RE = re.compile(rf"^\[\^{_ID_PAT}\]:\s*(.+)$", re.IGNORECASE)
COMPILED_DEF_RE = re.compile(
    rf"^\s*[-*]\s+\*\*{_ID_PAT}\*\*\s+(.+?)(?:\s+·\s+↩\s+.*?)?(?:\s+\^\1)?\s*$",
    re.IGNORECASE,
)
TABLE_DEF_RE = re.compile(
    rf"^\|\s*(?:\*\*)?{_ID_PAT}(?:\*\*)?\s*\|\s*(.*?)\s*\|?\s*$",
    re.IGNORECASE,
)

VALID_REF_ID_RE = re.compile(r"^[FE]-\d+$")
TRAILING_BLOCK_ID_RE = re.compile(r"\s+\^([A-Za-z0-9-]+)\s*$")
STANDALONE_BLOCK_ID_RE = re.compile(r"^\^([A-Za-z0-9-]+)\s*$")
P_ID_RE = re.compile(r"^p(\d+)$")
T_ID_RE = re.compile(r"^t(\d+)$")

CIRCLED_NUMS = "①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮⑯⑰⑱⑲⑳"


class CompileError(Exception):
    """Structured fail-closed compilation error with explicit exit code."""

    def __init__(self, exit_code: int, message: str) -> None:
        super().__init__(message)
        self.exit_code = exit_code
        self.message = message


def _annotate_protected_blocks(lines: list[str]) -> list[bool]:
    """Return per-line boolean indicating fenced code, $$ math, or <!-- engine --> blocks."""
    protected: list[bool] = []
    in_code_fence = False
    in_math_block = False
    in_engine_block = False

    for line in lines:
        stripped = line.strip()
        if not in_code_fence and not in_math_block:
            if not in_engine_block and _ENGINE_OPEN_RE.search(line):
                protected.append(True)
                if not _ENGINE_CLOSE_RE.search(line):
                    in_engine_block = True
                continue
            if in_engine_block:
                protected.append(True)
                if _ENGINE_CLOSE_RE.search(line):
                    in_engine_block = False
                continue

        if not in_math_block and stripped.startswith("```"):
            protected.append(True)
            in_code_fence = not in_code_fence
            continue
        if in_code_fence:
            protected.append(True)
            continue

        if stripped.startswith("$$"):
            if in_math_block:
                protected.append(True)
                in_math_block = False
                continue
            if len(stripped) > 2 and stripped.endswith("$$"):
                protected.append(True)
                continue
            protected.append(True)
            in_math_block = True
            continue

        protected.append(in_math_block)
    return protected


def _split_protected_inline(line: str) -> list[tuple[str, bool]]:
    """Split a line into (segment, is_protected) tuples respecting inline code and math."""
    parts: list[tuple[str, bool]] = []
    pos = 0
    for m in PROTECTED_INLINE_RE.finditer(line):
        if m.start() > pos:
            parts.append((line[pos : m.start()], False))
        parts.append((m.group(0), True))
        pos = m.end()
    if pos < len(line):
        parts.append((line[pos:], False))
    return parts


def _extract_and_compile_line_refs(line: str, is_table_line: bool) -> tuple[str, list[str]]:
    """Compile all citations on a non-protected line and separate adjacent pills."""
    found_ids: list[str] = []
    out_parts: list[str] = []

    def _repl(m: re.Match[str]) -> str:
        if m.group(1):
            fid = m.group(1).upper()
        elif m.group(2):
            fid, tid = m.group(2).upper(), m.group(3).upper()
            if fid != tid:
                raise CompileError(20, f"Mismatched legacy citation target [{fid}](#{m.group(3)})")
        else:
            fid = m.group(4).upper()
        found_ids.append(fid)
        return f"[[#^{fid}\\|[{fid}]]]" if is_table_line else f"[[#^{fid}|[{fid}]]]"

    for seg, is_prot in _split_protected_inline(line):
        if is_prot:
            out_parts.append(seg)
        else:
            compiled_seg = ANY_REF_RE.sub(_repl, seg)
            compiled_seg = ADJACENT_COMPILED_RE.sub(r"\1 ", compiled_seg)
            out_parts.append(compiled_seg)

    return "".join(out_parts), found_ids


def _derive_section_label(h2_heading: str, current_heading: str) -> str:
    """Derive a concise readable backlink base label from the active H2/H3 heading."""
    h = current_heading.strip() or h2_heading.strip()
    if not h:
        return "正文"
    for pat in (r"^(\d+\.\d+)\b", r"^(\d+)\.", r"^([一二三四五六七八九十]+)、"):
        m = re.match(pat, h)
        if m:
            return m.group(1)
    h2_num = re.match(r"^(\d+)\.", h2_heading.strip())
    prefix = h2_num.group(1) if h2_num else ""
    cleaned = re.sub(r"[\s\W_]+", "", h)
    short = cleaned[:3] if cleaned else "正文"
    return f"{prefix}{short}" if prefix and not short.startswith(prefix) else (cleaned[:4] or "正文")


def _format_backlink_suffix(index_1based: int) -> str:
    if 1 <= index_1based <= len(CIRCLED_NUMS):
        return CIRCLED_NUMS[index_1based - 1]
    return f"({index_1based})"


def _is_table_line(line: str) -> bool:
    return line.lstrip().startswith("|")


def _is_blockquote_line(line: str) -> bool:
    return line.lstrip().startswith(">")


def _is_plain_paragraph_line(line: str, is_protected: bool) -> bool:
    if is_protected or not line.strip():
        return False
    if ANY_HEADING_RE.match(line):
        return False
    if HR_RE.match(line) or _is_table_line(line) or _is_blockquote_line(line):
        return False
    if LIST_ITEM_RE.match(line) or STANDALONE_BLOCK_ID_RE.match(line.strip()):
        return False
    return True


def _format_table_row_as_def(fid: str, rest_cells_raw: str) -> str:
    """Normalize a 5-to-6 column `| F-001 | ... |` evidence table row into crisp prose."""
    raw_cells = re.split(r"(?<!\\)\|", re.sub(r"(?<!\\)\|\s*$", "", rest_cells_raw))
    cells = [c.strip() for c in raw_cells]
    if len(cells) > 5 and cells[-1] == "":
        cells = cells[:-1]
    stype = cells[0].strip("` ") if len(cells) >= 1 else ""
    source = cells[1] if len(cells) >= 2 else ""
    locator = cells[2] if len(cells) >= 3 else ""
    claim = cells[3] if len(cells) >= 4 else (cells[-1] if cells else "")
    retrieved = cells[4] if len(cells) >= 5 else ""

    source_clean = source.strip()
    if source_clean.startswith(("http://", "https://")):
        title_txt = locator or source_clean
        source_disp = f"[{title_txt}]({source_clean})"
        meta_parts = [p for p in (retrieved,) if p]
    else:
        source_disp = source_clean if source_clean.startswith("`") else (f"`{source_clean}`" if source_clean else "")
        meta_parts = [p for p in (locator, retrieved) if p]

    type_badge = f"`{stype}`" if stype else ""
    meta_suffix = f" ({' | '.join(meta_parts)})" if meta_parts else ""
    head = " · ".join(p for p in (type_badge, f"{source_disp}{meta_suffix}".strip()) if p)
    return f"{head} — {claim}".strip(" —") if claim else head


def compile_report_text(text: str) -> tuple[str, dict[str, object]]:
    """Compile report text into Obsidian bidirectional block-linked format."""
    has_trailing_newline = text.endswith("\n")
    lines = text.splitlines()
    protected = _annotate_protected_blocks(lines)

    refs_heading_idx: int | None = None
    for idx, (line, is_prot) in enumerate(zip(lines, protected)):
        if is_prot:
            continue
        m_h2 = H2_RE.match(line)
        if not m_h2:
            continue
        if refs_heading_idx is None:
            if EVIDENCE_H2_RE.match(line):
                refs_heading_idx = idx
        else:
            title = m_h2.group(1).strip()
            raise CompileError(
                10,
                f"Found trailing '## {title}' at L{idx + 1} after evidence section (L{refs_heading_idx + 1})",
            )

    if refs_heading_idx is None:
        raise CompileError(10, "Missing required '## 证据索引' section heading")

    body_lines = lines[:refs_heading_idx]
    body_prot = protected[:refs_heading_idx]
    refs_lines = lines[refs_heading_idx:]
    refs_prot = protected[refs_heading_idx:]

    # 1. Pre-scan body for existing block IDs to guarantee zero collisions
    used_ids: set[str] = set()
    max_p = 0
    max_t = 0
    for line, is_prot in zip(body_lines, body_prot):
        if is_prot:
            continue
        m_stand = STANDALONE_BLOCK_ID_RE.match(line.strip())
        if m_stand:
            bid = m_stand.group(1)
            used_ids.add(bid)
            if mp := P_ID_RE.match(bid):
                max_p = max(max_p, int(mp.group(1)))
            if mt := T_ID_RE.match(bid):
                max_t = max(max_t, int(mt.group(1)))
        m_trail = TRAILING_BLOCK_ID_RE.search(line)
        if m_trail:
            bid = m_trail.group(1)
            used_ids.add(bid)
            if mp := P_ID_RE.match(bid):
                max_p = max(max_p, int(mp.group(1)))
            if mt := T_ID_RE.match(bid):
                max_t = max(max_t, int(mt.group(1)))

    def alloc_id(prefix: str) -> str:
        nonlocal max_p, max_t
        while True:
            if prefix == "p":
                max_p += 1
                cand = f"p{max_p:02d}"
            else:
                max_t += 1
                cand = f"t{max_t:02d}"
            if cand not in used_ids:
                used_ids.add(cand)
                return cand

    # 2. Scan body block by block, compile citations, and attach ^pNN / ^tNN anchors
    out_body: list[str] = []
    ref_occurrences: dict[str, list[tuple[str, str, bool]]] = {}
    ref_seen_blocks: dict[str, set[str]] = {}
    body_ref_ids: set[str] = set()
    blocks_anchored = 0
    tables_anchored = 0

    def record_refs(rids: list[str], block_id: str, base_label: str, is_table: bool) -> None:
        for rid in rids:
            body_ref_ids.add(rid)
            seen = ref_seen_blocks.setdefault(rid, set())
            if block_id not in seen:
                seen.add(block_id)
                ref_occurrences.setdefault(rid, []).append((block_id, base_label, is_table))

    current_h2 = ""
    current_heading = ""
    i = 0
    n = len(body_lines)
    while i < n:
        line = body_lines[i]
        is_prot = body_prot[i]

        if is_prot:
            out_body.append(line)
            i += 1
            continue
        if not line.strip() or HR_RE.match(line) or STANDALONE_BLOCK_ID_RE.match(line.strip()):
            out_body.append(line)
            i += 1
            continue
        if ANY_HEADING_RE.match(line):
            m_hdr = HEADING_RE.match(line)
            if m_hdr:
                if len(m_hdr.group(1)) == 2:
                    current_h2 = m_hdr.group(2).strip()
                current_heading = m_hdr.group(2).strip()
            out_body.append(line)
            i += 1
            continue

        if _is_table_line(line):
            start = i
            while i < n and not body_prot[i] and _is_table_line(body_lines[i]):
                i += 1
            block_refs: list[str] = []
            for row in body_lines[start:i]:
                if TABLE_SEP_RE.match(row):
                    out_body.append(row)
                else:
                    new_row, rids = _extract_and_compile_line_refs(row, is_table_line=True)
                    out_body.append(new_row)
                    block_refs.extend(rids)
            if block_refs:
                j = i
                blank_count = 0
                while j < n and not body_prot[j] and not body_lines[j].strip():
                    blank_count += 1
                    j += 1
                reused_id: str | None = None
                if blank_count >= 1 and j < n and not body_prot[j]:
                    m_stand = STANDALONE_BLOCK_ID_RE.match(body_lines[j].strip())
                    if m_stand:
                        reused_id = m_stand.group(1)
                if reused_id is not None:
                    out_body.extend(body_lines[i : j + 1])
                    i = j + 1
                    table_bid = reused_id
                else:
                    table_bid = alloc_id("t")
                    out_body.append("")
                    out_body.append(f"^{table_bid}")
                    if i < n and body_lines[i].strip():
                        out_body.append("")
                tables_anchored += 1
                record_refs(block_refs, table_bid, _derive_section_label(current_h2, current_heading), True)
            continue

        start = i
        if _is_blockquote_line(line):
            while i < n and not body_prot[i] and _is_blockquote_line(body_lines[i]):
                i += 1
        elif LIST_ITEM_RE.match(line):
            i += 1
            while i < n and _is_plain_paragraph_line(body_lines[i], body_prot[i]):
                i += 1
        else:
            i += 1
            while i < n and _is_plain_paragraph_line(body_lines[i], body_prot[i]):
                i += 1

        compiled_block: list[str] = []
        block_refs = []
        for bline in body_lines[start:i]:
            new_line, rids = _extract_and_compile_line_refs(bline, is_table_line=False)
            compiled_block.append(new_line)
            block_refs.extend(rids)
        if block_refs:
            m_trail = TRAILING_BLOCK_ID_RE.search(compiled_block[-1])
            if m_trail:
                bid = m_trail.group(1)
            else:
                bid = alloc_id("p")
                compiled_block[-1] = compiled_block[-1].rstrip() + f" ^{bid}"
            blocks_anchored += 1
            record_refs(block_refs, bid, _derive_section_label(current_h2, current_heading), False)
        out_body.extend(compiled_block)

    # 3. Parse evidence definitions (supports [^F-001]: ..., - **F-001** ..., or | F-001 | ...)
    parsed_refs: list[tuple[int, str, str]] = []
    defined_ids: set[str] = set()
    normalized_refs_lines: list[str] = []
    skip_table_header = False

    for line, is_prot in zip(refs_lines, refs_prot):
        if is_prot:
            normalized_refs_lines.append(line)
            continue
        m_raw = RAW_DEF_RE.match(line)
        m_comp = COMPILED_DEF_RE.match(line) if not m_raw else None
        m_tbl = TABLE_DEF_RE.match(line) if (not m_raw and not m_comp) else None

        if m_raw:
            fid, content = m_raw.group(1).upper(), m_raw.group(2).strip()
        elif m_comp:
            fid, content = m_comp.group(1).upper(), m_comp.group(2).strip()
        elif m_tbl:
            fid = m_tbl.group(1).upper()
            content = _format_table_row_as_def(fid, m_tbl.group(2))
        else:
            if line.lstrip().startswith("|") and TABLE_SEP_RE.match(line):
                if normalized_refs_lines and normalized_refs_lines[-1].lstrip().startswith("|"):
                    normalized_refs_lines.pop()
                skip_table_header = True
                continue
            if skip_table_header and not line.strip() and normalized_refs_lines and not normalized_refs_lines[-1].strip():
                skip_table_header = False
                continue
            skip_table_header = False
            normalized_refs_lines.append(line)
            continue

        skip_table_header = False
        if not VALID_REF_ID_RE.match(fid):
            raise CompileError(20, f"Malformed evidence ID '{fid}' in evidence section")
        if fid in defined_ids:
            raise CompileError(20, f"Duplicate evidence definition '{fid}' in evidence section")
        defined_ids.add(fid)
        local_idx = len(normalized_refs_lines)
        normalized_refs_lines.append("")
        parsed_refs.append((local_idx, fid, content))

    # 4. Closure verification
    for rid in sorted(body_ref_ids):
        if not VALID_REF_ID_RE.match(rid):
            raise CompileError(20, f"Malformed evidence ID '{rid}' cited in report body")
    orphans = sorted(body_ref_ids - defined_ids)
    if orphans:
        raise CompileError(20, f"Orphan evidence citation(s) without definition: {', '.join(orphans)}")
    unused = sorted(defined_ids - body_ref_ids)
    if unused:
        raise CompileError(20, f"Unused evidence definition(s) never cited in body: {', '.join(unused)}")
    if not defined_ids:
        raise CompileError(20, "No evidence definitions found under '## 证据索引'")

    # 5. Render backlink-equipped Obsidian list definitions
    backlinks_inserted = 0
    for local_idx, fid, core_content in parsed_refs:
        occs = ref_occurrences.get(fid, [])
        raw_labels = [f"{base}表" if is_tbl else base for (_bid, base, is_tbl) in occs]
        label_totals: dict[str, int] = {}
        for lbl in raw_labels:
            label_totals[lbl] = label_totals.get(lbl, 0) + 1
        label_seen: dict[str, int] = {}
        backlink_tokens: list[str] = []
        for (bid, _base, _is_tbl), raw_lbl in zip(occs, raw_labels):
            if label_totals[raw_lbl] == 1:
                disp = raw_lbl
            else:
                label_seen[raw_lbl] = label_seen.get(raw_lbl, 0) + 1
                disp = f"{raw_lbl}{_format_backlink_suffix(label_seen[raw_lbl])}"
            backlink_tokens.append(f"[[#^{bid}|{disp}]]")
            backlinks_inserted += 1

        backlinks_str = " ".join(backlink_tokens)
        normalized_refs_lines[local_idx] = f"- **{fid}** {core_content} · ↩ {backlinks_str} ^{fid}"

    # Collapse duplicate blank lines in refs section caused by stripping table headers
    clean_refs: list[str] = []
    for rl in normalized_refs_lines:
        if not rl.strip() and clean_refs and not clean_refs[-1].strip():
            continue
        clean_refs.append(rl)

    compiled_text = "\n".join(out_body + clean_refs)
    if has_trailing_newline:
        compiled_text += "\n"

    stats: dict[str, object] = {
        "refs_compiled": len(parsed_refs),
        "blocks_anchored": blocks_anchored,
        "tables_anchored": tables_anchored,
        "backlinks_inserted": backlinks_inserted,
        "idempotent_noop": compiled_text == text,
    }
    return compiled_text, stats


def _atomic_write_text(target: Path, content: str) -> None:
    """Atomically write UTF-8 text via same-directory temp file + os.replace."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(str(tmp_path), str(target))
    except BaseException:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Compile Markdown evidence citations into Obsidian bidirectional block links."
    )
    parser.add_argument("--report", required=True, help="Input Markdown report path")
    parser.add_argument("--output", default=None, help="Optional output path (defaults to in-place atomic replace)")
    parser.add_argument(
        "--check",
        action="store_true",
        help="Verify whether report is already compiled and unchanged (exit 0 if unchanged, 1 otherwise)",
    )
    args = parser.parse_args(argv)

    report_path = Path(args.report).expanduser().resolve()
    if not report_path.is_file():
        sys.stdout.write(json.dumps({"ok": False, "report": str(report_path), "error": f"Report not found: {report_path}"}, ensure_ascii=False) + "\n")
        return 10

    target_path = Path(args.output).expanduser().resolve() if args.output else report_path
    original_text = report_path.read_text(encoding="utf-8")

    try:
        compiled_text, stats = compile_report_text(original_text)
    except CompileError as exc:
        sys.stdout.write(json.dumps({"ok": False, "report": str(report_path), "error": exc.message}, ensure_ascii=False) + "\n")
        return exc.exit_code

    idempotent_noop = bool(stats["idempotent_noop"])
    if args.check:
        sys.stdout.write(json.dumps({"ok": idempotent_noop, "report": str(report_path), **stats}, ensure_ascii=False) + "\n")
        return 0 if idempotent_noop else 1

    if not idempotent_noop or target_path != report_path:
        _atomic_write_text(target_path, compiled_text)

    sys.stdout.write(json.dumps({"ok": True, "report": str(target_path), **stats}, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
