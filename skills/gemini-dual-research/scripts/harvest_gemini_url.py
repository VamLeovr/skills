#!/usr/bin/env python3
"""Unified Tab A / Tab A Task / Tab B harvester for gemini-dual-research v3.2.

Supports four input sources using Python 3 standard library only:
  1. Gemini App URL (https://gemini.google.com/app/...) via short-pulse ego-browser v2
     - tab-a-task: pure-local tiered wait (default 420s), 3-layer thinking-stream strip,
       main-scope remy completion detection, waiting-for-user & canned-refusal gates
     - tab-a: Chat Mode Reload-First harvest (default 90s)
     - tab-b: 5s Deep Research immersive-panel harvest (default 0s)
  2. Local .docx file via zipfile + xml.etree.ElementTree
  3. Local .md / .txt file
  4. macOS clipboard (HTML rich text via osascript with pbpaste fallback)

Exit codes:
  0  - PASS (saved to <out-dir>/_drafts/draft_{neon,dr}.{md,_urls.json})
  10 - CLI argument error, missing file, or unavailable local binary
  20 - AUTH_REQUIRED (handed off via handOffTaskSpace; taskSpace kept open)
  30 - DOM_OR_GATE_FAILED (failed quality gate, canned refusal, waiting-for-user, or selector drift)
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

import url_policy  # noqa: E402

EXIT_PASS = 0
EXIT_ARG_OR_ENV = 10
EXIT_AUTH_REQUIRED = 20
EXIT_DOM_OR_GATE_FAILED = 30

OPAQUE_HOSTS = url_policy.OPAQUE_HOSTS
unwrap_url = url_policy.unwrap_url
classify_url = url_policy.classify_url

MD_LINK_RE = re.compile(r"\[([^\]]*)\]\((https?://[^)\s]+)\)")
BARE_URL_RE = re.compile(r"(?<!\()(?<!\]\()https?://[^\s<>()\[\]\"'`]+")
HEADING_RE = re.compile(r"^\s*#{1,6}\s+\S", re.MULTILINE)
OSASCRIPT_HTML_RE = re.compile(r"«data\s+HTML([0-9A-Fa-f]+)»")

TASK_POLL_STEPS: tuple[int, ...] = (60, 60, 90, 90, 120)

CANNED_REFUSAL_RE = re.compile(
    r"我只是一个语言模型|程序不足以支持|超出了我的设计用途|无法协助完成"
    r"|I(?:'m| am) just a language model|cannot fulfill this request"
    r"|having a hard time fulfilling|encountering an error\.\s*Can I try something else",
    re.IGNORECASE,
)

_THINKING_MARKER_RE = re.compile(
    r"Google Search|Thinking it through|Complete(?=\s|$)",
    re.IGNORECASE,
)
_GEMINI_SAID_BLOCK_RE = re.compile(
    r"(?:^|\n)[ \t]*(?:#{1,6}[ \t]*)?Gemini said[ \t]*(?:\n+|$)",
    re.IGNORECASE,
)
_ISOLATED_GEMINI_SAID_RE = re.compile(
    r"(?m)^[ \t]*#{1,6}[ \t]*Gemini said[ \t]*$\n?",
    re.IGNORECASE,
)
_LEGIT_HEADING_RE = re.compile(
    r"(?m)^[ \t]*#{1,4}[ \t]+(?!Gemini said\b)\S",
    re.IGNORECASE,
)
_DONE_SENTINEL_RE = re.compile(r"(?:\r?\n)+[ \t]*DONE[ \t]*\s*$")
_CHAT_ID_RE = re.compile(r"/app/([A-Za-z0-9_-]+)")
_SOURCES_DRAWER_START_RE = re.compile(
    r"(?:(?:^|\n)[ \t\u00a0]*(?:#{1,6}[ \t]*)?|(?<=[。！？.!?）】\]\)])[ \t\u00a0]*)(?:Sources used in the report|Sources browsed but not used|报告中使用的来源|已浏览但未使用的来源)(?=\s*\[|\s*\n|\s*$)",
    re.IGNORECASE,
)
_SOURCES_UNUSED_SPLIT_RE = re.compile(
    r"(?:Sources browsed but not used|已浏览但未使用的来源)",
    re.IGNORECASE,
)
_OPENS_NEW_WIN_RE = re.compile(r"\s*(?:Opens in a new window|在新窗口中打开)\s*$", re.IGNORECASE)
_LEADING_DOMAIN_PREFIX_RE = re.compile(r"^[a-z0-9-]+(?:\.[a-z0-9-]+)+\s*(?=\S)", re.IGNORECASE)


def clean_anchor_text(text: str) -> str:
    """Strip Gemini drawer UI suffixes ('Opens in a new window') and duplicate leading bare domains."""
    s = re.sub(r"\s+", " ", (text or "")).strip()
    if not s:
        return ""
    s = _OPENS_NEW_WIN_RE.sub("", s).strip()
    m = _LEADING_DOMAIN_PREFIX_RE.match(s)
    if m:
        rest = s[m.end() :].strip()
        if len(rest) >= 4 and not rest.startswith(("http://", "https://")):
            s = rest
    return s


def strip_gemini_sources_drawer(
    md_text: str,
) -> tuple[str, list[dict[str, str]], list[dict[str, str]]]:
    """Strip Gemini Deep Research trailing sources drawers from report Markdown and extract scoped URLs."""
    if not md_text:
        return "", [], []
    text = md_text.replace("\r\n", "\n")
    m = _SOURCES_DRAWER_START_RE.search(text)
    if not m:
        return text, [], []
    prefix = text[: m.start()].rstrip()
    if len(prefix) < 200:
        return text, [], []
    drawer_blob = text[m.start() :]
    if "http://" not in drawer_blob and "https://" not in drawer_blob:
        return text, [], []

    m_unused = _SOURCES_UNUSED_SPLIT_RE.search(drawer_blob)
    used_blob = drawer_blob[: m_unused.start()] if m_unused else drawer_blob
    unused_blob = drawer_blob[m_unused.start() :] if m_unused else ""

    used_urls = extract_urls_from_markdown(used_blob, citation_scope="used_drawer") if used_blob else []
    unused_urls = extract_urls_from_markdown(unused_blob, citation_scope="browsed_unused") if unused_blob else []
    return prefix + "\n", used_urls, unused_urls


def strip_gemini_app_done_sentinel(md_text: str) -> str:
    """Strip trailing standalone 'DONE' handoff line emitted by /gemini-app result.md."""
    if not md_text:
        return ""
    text = md_text.replace("\r\n", "\n")
    cleaned = _DONE_SENTINEL_RE.sub("\n", text)
    return cleaned.rstrip() + "\n" if cleaned.strip() else ""


def strip_thinking_preamble(md_text: str) -> str:
    """Layer-3 fallback stripper for leaked spark-thinking-steps preambles and 'Gemini said' headers."""
    if not md_text:
        return ""
    text = md_text.replace("\r\n", "\n")
    head = text[:12000]
    match = _GEMINI_SAID_BLOCK_RE.search(head)
    if match:
        prefix = text[: match.start()]
        if not _LEGIT_HEADING_RE.search(prefix) and (
            not prefix.strip() or _THINKING_MARKER_RE.search(prefix)
        ):
            text = text[match.end() :]
    text = _ISOLATED_GEMINI_SAID_RE.sub("", text)
    text = text.lstrip("\n")
    return text


def _extract_gemini_chat_id(target_url: str) -> str:
    m = _CHAT_ID_RE.search(target_url or "")
    return m.group(1) if m else ""


def _generate_unique_space_id() -> str:
    return f"gdr-harvest-{os.getpid()}-{int(time.time() * 1000) % 1000000}"


def _is_stale_clipboard_prompt(md_text: str, out_dir: Path, mode: str) -> bool:
    """Detect when clipboard still holds the compiled Research Brief instead of a harvested report."""
    norm_clip = re.sub(r"\s+", " ", (md_text or "")).strip()
    if len(norm_clip) < 60:
        return False
    prompts_dir = out_dir / "prompts"
    candidates = [prompts_dir / "prompt_dr.md"]
    if mode != "tab-b":
        candidates.append(prompts_dir / "prompt_neon.md")
    for p in candidates:
        if not p.is_file():
            continue
        raw_prompt = p.read_text(encoding="utf-8", errors="replace")
        norm_prompt = re.sub(r"\s+", " ", raw_prompt).strip()
        if len(norm_prompt) < 60:
            continue
        if norm_clip == norm_prompt:
            return True
        anchor = norm_prompt[: min(180, len(norm_prompt))]
        if len(norm_clip) <= int(len(norm_prompt) * 1.15) and anchor in norm_clip:
            return True
    return False


def build_url_record(
    anchor_text: str,
    raw_href: str,
    context_snippet: str = "",
    citation_scope: str = "body_cited",
) -> dict[str, str]:
    unwrapped = unwrap_url(raw_href)
    return {
        "anchorText": clean_anchor_text(anchor_text),
        "rawHref": (raw_href or "").strip(),
        "unwrappedHref": unwrapped,
        "urlClass": classify_url(unwrapped),
        "citationScope": citation_scope,
        "contextSnippet": re.sub(r"\s+", " ", (context_snippet or "")).strip()[:240],
    }


def extract_urls_from_markdown(
    md_text: str,
    citation_scope: str = "body_cited",
) -> list[dict[str, str]]:
    """Extract both [text](url) and standalone https?:// URLs from Markdown text."""
    records: list[dict[str, str]] = []
    for line in md_text.splitlines():
        seen_in_line: set[str] = set()
        for match in MD_LINK_RE.finditer(line):
            anchor, url = match.group(1), match.group(2).rstrip(".,;:!?")
            rec = build_url_record(anchor, url, line, citation_scope=citation_scope)
            records.append(rec)
            seen_in_line.add(url)
            seen_in_line.add(rec["unwrappedHref"])
        line_without_md = MD_LINK_RE.sub(" ", line)
        for match in BARE_URL_RE.finditer(line_without_md):
            url = match.group(0).rstrip(".,;:!?。；，）)】]")
            if url in seen_in_line:
                continue
            rec = build_url_record("", url, line, citation_scope=citation_scope)
            records.append(rec)
            seen_in_line.add(url)
    return records


def count_headings(md_text: str) -> int:
    return len(HEADING_RE.findall(md_text or ""))


def _parse_docx_no_expat(doc_xml: str, rels_xml: str) -> tuple[str, list[dict[str, str]]]:
    """Pure-stdlib expat-free fallback parser for OOXML document.xml and rels."""
    rels: dict[str, str] = {}
    for m in re.finditer(r"<Relationship\b([^>]+)/?>", rels_xml):
        attrs = dict(re.findall(r'([A-Za-z0-9_:-]+)="([^"]*)"', m.group(1)))
        rid = attrs.get("Id", "")
        target = html.unescape(attrs.get("Target", ""))
        if rid and target:
            rels[rid] = target

    urls: list[dict[str, str]] = []
    md_blocks: list[str] = []

    def _heading_level_from_p(p_xml: str) -> int:
        m_style = re.search(r'<w:pStyle\b[^>]*w:val="([^"]+)"', p_xml)
        if m_style:
            val = m_style.group(1).strip().lower()
            hm = re.match(r"^(?:heading|标题)\s*([1-6])$", val)
            if hm:
                return int(hm.group(1))
            if val in {"1", "2", "3", "4"}:
                return int(val)
        m_out = re.search(r'<w:outlineLvl\b[^>]*w:val="([0-5])"', p_xml)
        if m_out:
            return int(m_out.group(1)) + 1
        return 0

    def _extract_t(fragment: str) -> str:
        frag = re.sub(r"<w:tab\b[^>]*/?>", "\t", fragment)
        frag = re.sub(r"<w:(?:br|cr)\b[^>]*/?>", "\n", frag)
        parts = [html.unescape(t) for t in re.findall(r"<w:t(?:\s[^>]*)?>(.*?)</w:t>", frag, flags=re.DOTALL)]
        return "".join(parts)

    def _render_p_xml(p_xml: str) -> str:
        plain_context = _extract_t(p_xml).strip()
        chunks: list[str] = []
        pos = 0
        for hm in re.finditer(r"<w:hyperlink\b([^>]*)>(.*?)</w:hyperlink>", p_xml, flags=re.DOTALL):
            before = p_xml[pos : hm.start()]
            if before:
                chunks.append(_extract_t(before))
            attrs = dict(re.findall(r'([A-Za-z0-9_:-]+)="([^"]*)"', hm.group(1)))
            rid = attrs.get("r:id", "")
            href = rels.get(rid, "")
            link_text = _extract_t(hm.group(2)).strip()
            if href and href.startswith(("http://", "https://")):
                unwrapped = unwrap_url(href)
                label = link_text or unwrapped
                chunks.append(f"[{label}]({unwrapped})")
                urls.append(build_url_record(link_text, href, plain_context))
            else:
                chunks.append(link_text)
            pos = hm.end()
        tail = p_xml[pos:]
        if tail:
            chunks.append(_extract_t(tail))
        full_text = "".join(chunks).strip()
        if not full_text:
            return ""
        lvl = _heading_level_from_p(p_xml)
        if 1 <= lvl <= 6:
            return f"{'#' * lvl} {full_text}"
        return full_text

    body_m = re.search(r"<w:body\b[^>]*>(.*)</w:body>", doc_xml, flags=re.DOTALL)
    body_xml = body_m.group(1) if body_m else doc_xml

    # Render tables and top-level paragraphs in document order
    pos = 0
    for tm in re.finditer(r"<w:tbl\b[^>]*>.*?</w:tbl>", body_xml, flags=re.DOTALL):
        pre = body_xml[pos : tm.start()]
        for pm in re.finditer(r"<w:p\b[^>]*>.*?</w:p>", pre, flags=re.DOTALL):
            rendered = _render_p_xml(pm.group(0))
            if rendered:
                md_blocks.append(rendered)
        tbl_xml = tm.group(0)
        rows: list[list[str]] = []
        for trm in re.finditer(r"<w:tr\b[^>]*>(.*?)</w:tr>", tbl_xml, flags=re.DOTALL):
            row_cells: list[str] = []
            for tcm in re.finditer(r"<w:tc\b[^>]*>(.*?)</w:tc>", trm.group(1), flags=re.DOTALL):
                cell_parts = [
                    _render_p_xml(pm.group(0))
                    for pm in re.finditer(r"<w:p\b[^>]*>.*?</w:p>", tcm.group(1), flags=re.DOTALL)
                ]
                cell_text = " ".join(x for x in cell_parts if x).replace("|", "\\|")
                row_cells.append(cell_text)
            if row_cells:
                rows.append(row_cells)
        if rows:
            max_cols = max(len(r) for r in rows)
            norm_rows = [r + [""] * (max_cols - len(r)) for r in rows]
            table_lines = [
                "| " + " | ".join(norm_rows[0]) + " |",
                "| " + " | ".join([":---"] * max_cols) + " |",
            ]
            for row in norm_rows[1:]:
                table_lines.append("| " + " | ".join(row) + " |")
            md_blocks.append("\n".join(table_lines))
        pos = tm.end()

    for pm in re.finditer(r"<w:p\b[^>]*>.*?</w:p>", body_xml[pos:], flags=re.DOTALL):
        rendered = _render_p_xml(pm.group(0))
        if rendered:
            md_blocks.append(rendered)

    md_text = "\n\n".join(md_blocks).strip() + ("\n" if md_blocks else "")
    existing_raw = {u["rawHref"] for u in urls} | {u["unwrappedHref"] for u in urls}
    for extra in extract_urls_from_markdown(md_text):
        if extra["rawHref"] not in existing_raw and extra["unwrappedHref"] not in existing_raw:
            urls.append(extra)
            existing_raw.add(extra["unwrappedHref"])
    return md_text, urls


def parse_docx(docx_path: Path) -> tuple[str, list[dict[str, str]]]:
    """Parse a .docx file using pure stdlib zipfile + ElementTree (with expat-free fallback)."""
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    r_ns = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    w_tag = f"{{{w_ns}}}"
    r_id_attr = f"{{{r_ns}}}id"

    rels_bytes = b""
    with zipfile.ZipFile(docx_path, "r") as zf:
        if "word/_rels/document.xml.rels" in zf.namelist():
            rels_bytes = zf.read("word/_rels/document.xml.rels")
        if "word/document.xml" not in zf.namelist():
            raise ValueError("Missing word/document.xml inside .docx archive")
        doc_bytes = zf.read("word/document.xml")

    try:
        rels: dict[str, str] = {}
        if rels_bytes:
            rels_root = ET.fromstring(rels_bytes)
            for rel in rels_root:
                rid = rel.attrib.get("Id", "")
                target = rel.attrib.get("Target", "")
                if rid and target:
                    rels[rid] = target
        doc_root = ET.fromstring(doc_bytes)
    except ImportError:
        return _parse_docx_no_expat(
            doc_bytes.decode("utf-8", errors="replace"),
            rels_bytes.decode("utf-8", errors="replace"),
        )

    body = doc_root.find(f"{w_tag}body")
    if body is None:
        return "", []

    md_blocks: list[str] = []
    urls: list[dict[str, str]] = []

    def heading_level(p_elem: ET.Element) -> int:
        ppr = p_elem.find(f"{w_tag}pPr")
        if ppr is None:
            return 0
        pstyle = ppr.find(f"{w_tag}pStyle")
        if pstyle is not None:
            val = (pstyle.attrib.get(f"{w_tag}val") or "").strip().lower()
            m = re.match(r"^(?:heading|标题)\s*([1-6])$", val)
            if m:
                return int(m.group(1))
            if val in {"1", "2", "3", "4"}:
                return int(val)
        outline = ppr.find(f"{w_tag}outlineLvl")
        if outline is not None:
            raw_lvl = outline.attrib.get(f"{w_tag}val")
            if raw_lvl is not None and raw_lvl.isdigit():
                lvl = int(raw_lvl) + 1
                if 1 <= lvl <= 6:
                    return lvl
        return 0

    def extract_run_text(elem: ET.Element) -> str:
        parts: list[str] = []
        for node in elem.iter():
            if node.tag == f"{w_tag}t" and node.text:
                parts.append(node.text)
            elif node.tag == f"{w_tag}tab":
                parts.append("\t")
            elif node.tag in (f"{w_tag}br", f"{w_tag}cr"):
                parts.append("\n")
        return "".join(parts)

    def render_paragraph(p_elem: ET.Element) -> str:
        chunks: list[str] = []
        p_urls: list[tuple[str, str]] = []
        plain_parts: list[str] = []

        for child in p_elem:
            if child.tag == f"{w_tag}hyperlink":
                rid = child.attrib.get(r_id_attr, "")
                href = rels.get(rid, "")
                text = extract_run_text(child).strip()
                plain_parts.append(text)
                if href and href.startswith(("http://", "https://")):
                    unwrapped = unwrap_url(href)
                    label = text or unwrapped
                    chunks.append(f"[{label}]({unwrapped})")
                    p_urls.append((text, href))
                else:
                    chunks.append(text)
            elif child.tag == f"{w_tag}r":
                txt = extract_run_text(child)
                chunks.append(txt)
                plain_parts.append(txt)
            elif child.tag == f"{w_tag}sdt":
                txt = extract_run_text(child)
                chunks.append(txt)
                plain_parts.append(txt)

        full_text = "".join(chunks).strip()
        plain_context = "".join(plain_parts).strip()
        for anchor_text, raw_href in p_urls:
            urls.append(build_url_record(anchor_text, raw_href, plain_context))

        if not full_text:
            return ""
        lvl = heading_level(p_elem)
        if 1 <= lvl <= 6:
            return f"{'#' * lvl} {full_text}"
        return full_text

    for child in body:
        if child.tag == f"{w_tag}p":
            rendered = render_paragraph(child)
            if rendered:
                md_blocks.append(rendered)
        elif child.tag == f"{w_tag}tbl":
            rows: list[list[str]] = []
            for tr in child.findall(f"{w_tag}tr"):
                row_cells: list[str] = []
                for tc in tr.findall(f"{w_tag}tc"):
                    cell_parts = [render_paragraph(p) for p in tc.findall(f"{w_tag}p")]
                    cell_text = " ".join(x for x in cell_parts if x).replace("|", "\\|")
                    row_cells.append(cell_text)
                if row_cells:
                    rows.append(row_cells)
            if rows:
                max_cols = max(len(r) for r in rows)
                norm_rows = [r + [""] * (max_cols - len(r)) for r in rows]
                table_lines = [
                    "| " + " | ".join(norm_rows[0]) + " |",
                    "| " + " | ".join([":---"] * max_cols) + " |",
                ]
                for row in norm_rows[1:]:
                    table_lines.append("| " + " | ".join(row) + " |")
                md_blocks.append("\n".join(table_lines))

    md_text = "\n\n".join(md_blocks).strip() + ("\n" if md_blocks else "")
    existing_raw = {u["rawHref"] for u in urls} | {u["unwrappedHref"] for u in urls}
    for extra in extract_urls_from_markdown(md_text):
        if extra["rawHref"] not in existing_raw and extra["unwrappedHref"] not in existing_raw:
            urls.append(extra)
            existing_raw.add(extra["unwrappedHref"])
    return md_text, urls


class _HtmlToMarkdownParser(HTMLParser):
    """Minimal stdlib HTML -> Markdown + anchor extractor for clipboard rich HTML."""

    SKIP_TAGS = {"script", "style", "noscript", "svg", "head"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.skip_depth = 0
        self.out: list[str] = []
        self.in_anchor = False
        self.anchor_href = ""
        self.anchor_buf: list[str] = []
        self.urls: list[dict[str, str]] = []
        self.in_table_row = False
        self.row_cells: list[str] = []
        self.in_cell = False
        self.cell_buf: list[str] = []

    def _append_text(self, text: str) -> None:
        if self.in_anchor:
            self.anchor_buf.append(text)
        elif self.in_cell:
            self.cell_buf.append(text)
        else:
            self.out.append(text)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS:
            self.skip_depth += 1
            return
        if self.skip_depth > 0:
            return
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if t in ("h1", "h2", "h3", "h4", "h5", "h6"):
            lvl = int(t[1])
            self.out.append(f"\n\n{'#' * lvl} ")
        elif t in ("p", "div", "section", "article"):
            self.out.append("\n\n")
        elif t == "br":
            self._append_text("\n")
        elif t == "li":
            self.out.append("\n- ")
        elif t == "tr":
            self.in_table_row = True
            self.row_cells = []
        elif t in ("td", "th"):
            self.in_cell = True
            self.cell_buf = []
        elif t == "a":
            href = attr_map.get("href", "").strip()
            if href.startswith(("http://", "https://")):
                self.in_anchor = True
                self.anchor_href = href
                self.anchor_buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t in self.SKIP_TAGS:
            self.skip_depth = max(0, self.skip_depth - 1)
            return
        if self.skip_depth > 0:
            return
        if t == "a" and self.in_anchor:
            anchor_text = re.sub(r"\s+", " ", "".join(self.anchor_buf)).strip()
            rec = build_url_record(anchor_text, self.anchor_href, anchor_text)
            self.urls.append(rec)
            label = anchor_text or rec["unwrappedHref"]
            rendered = f"[{label}]({rec['unwrappedHref']})"
            self.in_anchor = False
            self.anchor_href = ""
            self.anchor_buf = []
            self._append_text(rendered)
        elif t in ("td", "th") and self.in_cell:
            cell_txt = re.sub(r"\s+", " ", "".join(self.cell_buf)).strip().replace("|", "\\|")
            self.row_cells.append(cell_txt)
            self.in_cell = False
            self.cell_buf = []
        elif t == "tr" and self.in_table_row:
            if self.row_cells:
                self.out.append("\n| " + " | ".join(self.row_cells) + " |")
            self.in_table_row = False
            self.row_cells = []
        elif t in ("h1", "h2", "h3", "h4", "h5", "h6", "p"):
            self.out.append("\n")

    def handle_data(self, data: str) -> None:
        if self.skip_depth > 0:
            return
        self._append_text(data)


def parse_html_to_markdown_and_urls(html_text: str) -> tuple[str, list[dict[str, str]]]:
    parser = _HtmlToMarkdownParser()
    parser.feed(html_text or "")
    parser.close()
    raw_md = "".join(parser.out)
    cleaned = re.sub(r"[ \t]+\n", "\n", raw_md)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip() + ("\n" if raw_md.strip() else "")
    urls = list(parser.urls)
    seen = {u["unwrappedHref"] for u in urls}
    for extra in extract_urls_from_markdown(cleaned):
        if extra["unwrappedHref"] not in seen:
            urls.append(extra)
            seen.add(extra["unwrappedHref"])
    return cleaned, urls


def decode_osascript_html_hex(raw_output: str) -> str | None:
    """Decode macOS osascript «data HTML...» hex payload into UTF-8 HTML string."""
    if not raw_output:
        return None
    m = OSASCRIPT_HTML_RE.search(raw_output)
    if not m:
        return None
    hex_payload = m.group(1).strip()
    if len(hex_payload) % 2 != 0:
        return None
    try:
        return bytes.fromhex(hex_payload).decode("utf-8", errors="replace")
    except ValueError:
        return None


def read_clipboard() -> tuple[str, list[dict[str, str]], str | None]:
    """Read macOS clipboard HTML layer first, falling back to pbpaste plain text."""
    try:
        osa = subprocess.run(
            ["osascript", "-e", "the clipboard as «class HTML»"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if osa.returncode == 0 and osa.stdout:
            decoded_html = decode_osascript_html_hex(osa.stdout)
            if decoded_html and decoded_html.strip():
                md_text, urls = parse_html_to_markdown_and_urls(decoded_html)
                return md_text, urls, None
    except FileNotFoundError:
        pass
    except subprocess.TimeoutExpired:
        pass

    try:
        pb = subprocess.run(
            ["pbpaste"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    except FileNotFoundError:
        return "", [], "CLIPBOARD_TOOLS_MISSING"
    except subprocess.TimeoutExpired:
        return "", [], "CLIPBOARD_TIMEOUT"

    if pb.returncode != 0:
        return "", [], "CLIPBOARD_READ_FAILED"
    text = pb.stdout or ""
    urls = extract_urls_from_markdown(text)
    return text, urls, None


def evaluate_quality_gate(
    mode: str,
    source_type: str,
    md_text: str,
    urls: list[dict[str, str]],
    panel_matched: bool,
    grounded_detected: bool = True,
) -> tuple[bool, int, str | None, str | None]:
    """Apply v3.2 quality gate. Returns (ok, exit_code, reason, warning)."""
    effective_md = strip_thinking_preamble(md_text) if mode in ("tab-a", "tab-a-task") else (md_text or "")
    md_bytes = len(effective_md.encode("utf-8"))
    heading_count = count_headings(effective_md)
    usable_anchors = sum(
        1 for u in urls if u.get("urlClass") in ("DIRECT_WEBPAGE", "OPAQUE_REDIRECT")
    )
    direct_anchors = sum(1 for u in urls if u.get("urlClass") == "DIRECT_WEBPAGE")

    if mode in ("tab-a", "tab-a-task"):
        if md_bytes < 1500 and CANNED_REFUSAL_RE.search(effective_md):
            return False, EXIT_DOM_OR_GATE_FAILED, "CANNED_REFUSAL", None
        if md_bytes > 500:
            warning = "TAB_A_NOT_GROUNDED" if (mode == "tab-a-task" and not grounded_detected) else None
            return True, EXIT_PASS, None, warning
        return False, EXIT_DOM_OR_GATE_FAILED, "TAB_A_BODY_TOO_SHORT", None

    # mode == "tab-b"
    if source_type == "url":
        if not panel_matched:
            return False, EXIT_DOM_OR_GATE_FAILED, "TAB_B_PANEL_NOT_MATCHED", None
        if not (md_bytes > 4000 or heading_count >= 3):
            return False, EXIT_DOM_OR_GATE_FAILED, "TAB_B_CONTENT_BELOW_THRESHOLD", None
        if usable_anchors < 5:
            return False, EXIT_DOM_OR_GATE_FAILED, "TAB_B_INSUFFICIENT_ANCHORS", None
        return True, EXIT_PASS, None, None

    # mode == "tab-b" with local docx / markdown / clipboard
    if md_bytes <= 1500:
        return False, EXIT_DOM_OR_GATE_FAILED, "TAB_B_LOCAL_CONTENT_TOO_SHORT", None
    warning = "LOW_ANCHOR_COUNT" if (direct_anchors < 5 and usable_anchors < 5) else None
    return True, EXIT_PASS, None, warning


def _coerce_space_id(space_id: str | int | None) -> str | int | None:
    """Normalize numeric CLI --space-id strings into int for ego-browser v2 taskSpace()."""
    if space_id is None:
        return None
    if isinstance(space_id, int) and not isinstance(space_id, bool):
        return space_id
    if isinstance(space_id, str):
        s = space_id.strip()
        if not s:
            return None
        if s.isdigit():
            return int(s)
        return s
    return str(space_id)


def _build_close_space_js(space_id: str | int) -> str:
    """Build standalone ESM snippet to close an ego-browser v2 taskSpace."""
    coerced = _coerce_space_id(space_id)
    return f"""
try {{
  const res = await completeTaskSpace({json.dumps(coerced)}, {{ keep: false }});
  cliLog('===CLOSE_OK=== ' + JSON.stringify(res || {{ done: true }}));
}} catch (e) {{
  const msg = String((e && e.message) || e);
  if (/not found/i.test(msg)) {{
    cliLog('===CLOSE_OK=== {{"alreadyClosed":true}}');
  }} else {{
    throw e;
  }}
}}
"""


def _build_ego_harvest_js(
    mode: str,
    target_url: str,
    out_tmp_path: str,
    space_id: str | int | None,
    do_reload: bool,
) -> str:
    """Build a short-pulse pure-ESM ego-browser v2 script."""
    coerced_space = _coerce_space_id(space_id)
    space_expr = json.dumps(coerced_space) if coerced_space is not None else json.dumps(_generate_unique_space_id())
    url_json = json.dumps(target_url)
    chat_id_json = json.dumps(_extract_gemini_chat_id(target_url))
    tmp_json = json.dumps(out_tmp_path)
    mode_json = json.dumps(mode)
    do_reload_js = "true" if do_reload else "false"
    return f"""
const fs = await import('node:fs');
const ts = await taskSpace({space_expr});
const targetUrl = {url_json};
const targetChatId = {chat_id_json};
const doReload = {do_reload_js};
let pages = await ts.pages();
let page = null;
if (targetChatId) {{
  for (const p of pages) {{
    try {{
      const u = typeof p.url === 'function' ? String(p.url() || '') : '';
      if (u.includes('/app/' + targetChatId)) {{
        page = p;
        break;
      }}
    }} catch (e) {{}}
  }}
}}
if (!page) {{
  page = pages[0] || await ts.newPage();
}}
const curUrl = typeof page.url === 'function' ? String(page.url() || '') : '';
const onTargetPage = targetChatId
  ? curUrl.includes('/app/' + targetChatId)
  : curUrl.startsWith('https://gemini.google.com/');
if (doReload && onTargetPage) {{
  await page.reload({{ waitUntil: 'load', timeout: 25000 }});
}} else {{
  await page.goto(targetUrl, {{ waitUntil: 'load', timeout: 25000 }});
}}
await wait(2);

const authCheck = await page.evaluate(String.raw`(() => {{
  const href = location.href || '';
  const hasAccounts = href.includes('accounts.google.com');
  const hasCaptcha = !!document.querySelector('iframe[src*="recaptcha"], form[action*="challenge"], #captcha-form');
  return {{ href, authRequired: hasAccounts || hasCaptcha }};
}})()`);

if (authCheck && authCheck.authRequired) {{
  await handOffTaskSpace(ts.spaceId);
  const payload = {{
    authRequired: true,
    spaceId: ts.spaceId,
    href: authCheck.href || '',
    markdown: '',
    anchors: [],
    panelMatched: false,
    hasSpinner: false,
    hasStopBtn: false,
    waitingForUser: false,
    taskCompleted: false,
    groundedDetected: false
  }};
  fs.writeFileSync({tmp_json}, '===BEGIN_JSON===\\n' + JSON.stringify(payload) + '\\n===END_JSON===\\n', 'utf8');
}} else {{
  const clickedSources = await page.evaluate(String.raw`((mode) => {{
    let root = null;
    if (mode === 'tab-b') {{
      root = document.querySelector('deep-research-immersive-panel, immersive-panel, extended-response-panel');
      if (!root) {{
        const closeBtn = document.querySelector('button[aria-label="Close panel"], button[aria-label="关闭面板"]');
        if (closeBtn) {{
          root = closeBtn.closest('deep-research-immersive-panel, immersive-panel, extended-response-panel, section, aside, [role="dialog"]');
        }}
      }}
    }} else {{
      const responses = Array.from(document.querySelectorAll('model-response'));
      if (responses.length > 0) {{
        root = responses[responses.length - 1];
      }}
    }}
    if (!root) return 0;
    let clicked = 0;
    const btns = Array.from(root.querySelectorAll('button, [role="button"]'));
    for (const b of btns) {{
      if (b.disabled) continue;
      if (b.getAttribute('aria-expanded') === 'true') continue;
      const txt = ((b.innerText || '') + ' ' + (b.getAttribute('aria-label') || '')).trim();
      if (txt.length > 0 && txt.length < 40 && (/\\b(sources|show sources)\\b|参考|来源/i.test(txt))) {{
        try {{ b.click(); clicked += 1; }} catch (e) {{}}
      }}
    }}
    return clicked;
  }})({mode_json})`).catch(() => 0);
  if (clickedSources > 0) {{
    await wait(1);
  }}

  const extracted = await page.evaluate(String.raw`((mode) => {{
    let root = null;
    let respEl = null;
    let panelMatched = false;

    if (mode === 'tab-b') {{
      root = document.querySelector('deep-research-immersive-panel, immersive-panel, extended-response-panel');
      if (!root) {{
        const closeBtn = document.querySelector('button[aria-label="Close panel"], button[aria-label="关闭面板"]');
        if (closeBtn) {{
          root = closeBtn.closest('deep-research-immersive-panel, immersive-panel, extended-response-panel, section, aside, [role="dialog"]');
        }}
      }}
      if (root) {{
        panelMatched = true;
      }}
    }} else {{
      const responses = Array.from(document.querySelectorAll('model-response'));
      if (responses.length > 0) {{
        respEl = responses[responses.length - 1];
        root = respEl;
        panelMatched = true;
      }}
    }}

    const scope = respEl || root || document.querySelector('main') || document;
    const hasSpinner = Boolean(scope.querySelector('mat-progress-spinner, [role="progressbar"]'));
    const hasStopBtn = Array.from(
      document.querySelectorAll('button[aria-label*="Stop" i], button[aria-label*="停止"]')
    ).some((b) => !b.disabled && b.offsetParent !== null);
    const hasRemyFooter = Boolean(scope.querySelector('remy-goal-status-footer'));
    const actionRoots = Array.from(
      scope.querySelectorAll('message-actions, response-actions, .response-footer, .actions-container-v2')
    );
    const copyPool = actionRoots.length > 0
      ? actionRoots.flatMap((el) => Array.from(el.querySelectorAll('button[aria-label*="Copy" i], button[aria-label*="复制"]')))
      : Array.from(scope.querySelectorAll('button[aria-label*="Copy" i], button[aria-label*="复制"]'));
    const hasCopyBtn = copyPool.some((b) => !b.closest('pre, code-block, .code-block, [class*="code-block"]'));
    const waitingForUser = Array.from(document.querySelectorAll('spark-waiting-for-user-banner')).some((el) => {{
      return ((el.innerText || '').trim().length > 0) && el.offsetParent !== null;
    }});
    const taskCompleted = !hasSpinner && !hasStopBtn && (hasRemyFooter || hasCopyBtn);

    if (!root) {{
      const groundedDetected = Boolean(scope.querySelector('source-inline-chip, source-footnote, sources-carousel-inline, link-block'));
      return {{
        markdown: '',
        anchors: [],
        panelMatched: false,
        hasSpinner,
        hasStopBtn,
        waitingForUser,
        taskCompleted,
        groundedDetected
      }};
    }}

    const contentRoot = (mode === 'tab-b')
      ? root
      : (
          respEl.querySelector('model-response-content') ||
          respEl.querySelector('message-content') ||
          respEl
        );

    const BT = String.fromCharCode(96);
    const FENCE = BT + BT + BT;
    const SKIP_TAGS = new Set([
      'script', 'style', 'noscript', 'svg',
      'spark-thinking-steps', 'model-thoughts', 'thought-block',
      'remy-plan-pill', 'remy-goal-status-badge', 'remy-goal-status-footer',
      'spark-waiting-for-user-banner', 'model-response-disclaimers',
      'tts-control', 'message-actions', 'response-actions'
    ]);

    function toMd(node) {{
      if (!node) return '';
      if (node.nodeType === 3) return node.nodeValue || '';
      if (node.nodeType !== 1) return '';
      const tag = node.tagName.toLowerCase();
      if (SKIP_TAGS.has(tag)) return '';
      if (node.getAttribute && node.getAttribute('aria-hidden') === 'true') return '';
      if (node.classList && node.classList.contains('cdk-visually-hidden')) return '';
      if (tag === 'pre') {{
        const codeTxt = (node.innerText || node.textContent || '').replace(/\\n$/, '');
        return '\\n\\n' + FENCE + '\\n' + codeTxt + '\\n' + FENCE + '\\n\\n';
      }}
      if (tag === 'code') {{
        const parentTag = node.parentElement && node.parentElement.tagName ? node.parentElement.tagName.toLowerCase() : '';
        const rawCode = node.textContent || '';
        if (parentTag === 'pre') return rawCode;
        return BT + rawCode.trim() + BT;
      }}
      if (tag === 'table') {{
        const trs = Array.from(node.querySelectorAll('tr'));
        const rows = [];
        for (const tr of trs) {{
          const cells = Array.from(tr.children).filter((c) => {{
            const ct = c.tagName ? c.tagName.toLowerCase() : '';
            return ct === 'th' || ct === 'td';
          }});
          if (cells.length > 0) {{
            rows.push(cells.map((cell) => toMd(cell).replace(/\\s*\\n\\s*/g, ' ').replace(/\\|/g, '\\\\|').trim()));
          }}
        }}
        if (rows.length === 0) return '';
        const maxCols = Math.max(...rows.map((r) => r.length));
        const norm = rows.map((r) => r.concat(Array(Math.max(0, maxCols - r.length)).fill('')));
        const lines = [
          '| ' + norm[0].join(' | ') + ' |',
          '| ' + Array(maxCols).fill(':---').join(' | ') + ' |'
        ];
        for (let i = 1; i < norm.length; i++) {{
          lines.push('| ' + norm[i].join(' | ') + ' |');
        }}
        return '\\n\\n' + lines.join('\\n') + '\\n\\n';
      }}
      const kids = Array.from(node.childNodes).map(toMd).join('');
      if (/^h[1-6]$/.test(tag)) {{
        const lvl = Number(tag[1]);
        return '\\n\\n' + '#'.repeat(lvl) + ' ' + kids.trim() + '\\n\\n';
      }}
      if (tag === 'p') return '\\n\\n' + kids.trim() + '\\n\\n';
      if (tag === 'br') return '\\n';
      if (tag === 'li') return '\\n- ' + kids.trim();
      if (tag === 'a') {{
        const href = node.getAttribute('href') || '';
        const text = kids.trim();
        if (href && /^https?:\\/\\//i.test(href)) {{
          return '[' + (text || href) + '](' + href + ')';
        }}
        return text;
      }}
      return kids;
    }}

    const markdown = toMd(contentRoot).replace(/\\n{{3,}}/g, '\\n\\n').trim();
    const seenRawHref = new Set();
    const anchors = [];
    function collectAnchors(container) {{
      if (!container) return;
      for (const a of Array.from(container.querySelectorAll('a[href]'))) {{
        const rawHref = a.getAttribute('href') || '';
        if (!/^https?:\\/\\//i.test(rawHref)) continue;
        if (seenRawHref.has(rawHref)) continue;
        seenRawHref.add(rawHref);
        const anchorText = (a.innerText || a.textContent || '').trim();
        const parentTxt = (a.parentElement && (a.parentElement.innerText || a.parentElement.textContent)) || anchorText;
        anchors.push({{
          anchorText,
          rawHref,
          contextSnippet: parentTxt.replace(/\\s+/g, ' ').trim().slice(0, 240)
        }});
      }}
    }}
    collectAnchors(contentRoot);
    if (respEl && contentRoot !== respEl) {{
      for (const blk of Array.from(respEl.querySelectorAll('link-block, sources-list, sources-carousel-inline'))) {{
        collectAnchors(blk);
      }}
    }}

    const groundedDetected = Boolean(
      scope.querySelector('source-inline-chip, source-footnote, sources-carousel-inline, link-block')
    ) || anchors.length > 0;

    return {{
      markdown,
      anchors,
      panelMatched,
      hasSpinner,
      hasStopBtn,
      waitingForUser,
      taskCompleted,
      groundedDetected
    }};
  }})({mode_json})`);

  const payload = {{
    authRequired: false,
    spaceId: ts.spaceId,
    markdown: (extracted && extracted.markdown) || '',
    anchors: (extracted && extracted.anchors) || [],
    panelMatched: Boolean(extracted && extracted.panelMatched),
    hasSpinner: Boolean(extracted && extracted.hasSpinner),
    hasStopBtn: Boolean(extracted && extracted.hasStopBtn),
    waitingForUser: Boolean(extracted && extracted.waitingForUser),
    taskCompleted: Boolean(extracted && extracted.taskCompleted),
    groundedDetected: Boolean(extracted && extracted.groundedDetected)
  }};
  fs.writeFileSync({tmp_json}, '===BEGIN_JSON===\\n' + JSON.stringify(payload) + '\\n===END_JSON===\\n', 'utf8');
}}
"""


def _parse_marker_json(raw_text: str) -> dict[str, Any]:
    start_marker = "===BEGIN_JSON==="
    end_marker = "===END_JSON==="
    start = raw_text.find(start_marker)
    end = raw_text.find(end_marker)
    if start == -1 or end == -1 or end <= start:
        raise ValueError("Missing ===BEGIN_JSON=== ... ===END_JSON=== markers")
    body = raw_text[start + len(start_marker) : end].strip()
    return json.loads(body)


def _close_task_space(space_id: str | int) -> bool:
    close_js = _build_close_space_js(space_id)
    try:
        proc = subprocess.run(
            ["ego-browser", "nodejs"],
            input=close_js,
            text=True,
            capture_output=True,
            timeout=20,
            check=False,
        )
        if proc.returncode == 0 and (
            "===CLOSE_OK===" in proc.stdout or '"done":true' in proc.stdout.replace(" ", "")
        ):
            return True
    except (FileNotFoundError, subprocess.TimeoutExpired):
        pass
    return False


def _run_ego_pulse(
    mode: str,
    target_url: str,
    space_id: str | int | None,
    do_reload: bool,
) -> tuple[dict[str, Any] | None, str | None, int | None]:
    fd, tmp_path = tempfile.mkstemp(prefix="gdr_harvest_", suffix=".out")
    os.close(fd)
    try:
        js_code = _build_ego_harvest_js(mode, target_url, tmp_path, space_id, do_reload)
        proc = subprocess.run(
            ["ego-browser", "nodejs"],
            input=js_code,
            text=True,
            capture_output=True,
            timeout=35,
            check=False,
        )
        if proc.returncode != 0 and not Path(tmp_path).stat().st_size:
            return None, f"EGO_BROWSER_EXIT_{proc.returncode}", EXIT_DOM_OR_GATE_FAILED
        raw_text = Path(tmp_path).read_text(encoding="utf-8", errors="replace")
        if not raw_text.strip():
            return None, "EMPTY_EGO_OUTPUT", EXIT_DOM_OR_GATE_FAILED
        data = _parse_marker_json(raw_text)
        return data, None, None
    except FileNotFoundError:
        return None, "EGO_BROWSER_NOT_FOUND", EXIT_ARG_OR_ENV
    except subprocess.TimeoutExpired:
        return None, "EGO_BROWSER_TIMEOUT", EXIT_DOM_OR_GATE_FAILED
    except (ValueError, json.JSONDecodeError) as exc:
        return None, f"INVALID_HARVEST_JSON:{exc}", EXIT_DOM_OR_GATE_FAILED
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


def _build_task_poll_schedule(wait_seconds: int) -> list[int]:
    """Build pure-local tiered wait schedule from TASK_POLL_STEPS truncated to wait_seconds."""
    if wait_seconds <= 0:
        return [0]
    remaining = wait_seconds
    steps: list[int] = []
    for s in TASK_POLL_STEPS:
        if remaining <= 0:
            break
        chunk = min(s, remaining)
        steps.append(chunk)
        remaining -= chunk
    while remaining > 0:
        chunk = min(TASK_POLL_STEPS[-1], remaining)
        steps.append(chunk)
        remaining -= chunk
    return steps


def _merge_anchor_urls(
    raw_anchors: list[Any],
    md_text: str,
    used_drawer_urls: list[dict[str, str]] | None = None,
    unused_drawer_urls: list[dict[str, str]] | None = None,
) -> list[dict[str, str]]:
    body_urls = extract_urls_from_markdown(md_text, citation_scope="body_cited")
    body_norms = {url_policy.normalize_url(u["unwrappedHref"]) for u in body_urls}
    used_norms = {url_policy.normalize_url(u["unwrappedHref"]) for u in (used_drawer_urls or [])}
    unused_norms = {url_policy.normalize_url(u["unwrappedHref"]) for u in (unused_drawer_urls or [])}
    has_drawer_split = bool(used_norms or unused_norms)

    def _resolve_scope(unwrapped_href: str, fallback: str = "body_cited") -> str:
        norm = url_policy.normalize_url(unwrapped_href)
        if norm in body_norms:
            return "body_cited"
        if norm in used_norms:
            return "used_drawer"
        if norm in unused_norms:
            return "browsed_unused"
        return "used_drawer" if (has_drawer_split and fallback == "body_cited") else fallback

    urls: list[dict[str, str]] = []
    seen_norms: set[str] = set()
    for a in raw_anchors:
        if not isinstance(a, dict) or not a.get("rawHref"):
            continue
        raw_href = str(a.get("rawHref", ""))
        unwrapped = unwrap_url(raw_href)
        norm = url_policy.normalize_url(unwrapped)
        if norm in seen_norms:
            continue
        seen_norms.add(norm)
        scope = _resolve_scope(unwrapped, str(a.get("citationScope") or "body_cited"))
        urls.append(
            build_url_record(
                str(a.get("anchorText", "")),
                raw_href,
                str(a.get("contextSnippet", "")),
                citation_scope=scope,
            )
        )

    for extra in body_urls + (used_drawer_urls or []) + (unused_drawer_urls or []):
        norm = url_policy.normalize_url(extra["unwrappedHref"])
        if norm not in seen_norms:
            seen_norms.add(norm)
            urls.append(extra)
    return urls


class _HarvestInterrupted(BaseException):
    """Internal signal bridge ensuring finally tears down taskSpace on SIGTERM/SIGINT."""

    def __init__(self, signum: int) -> None:
        super().__init__(f"Interrupted by signal {signum}")
        self.signum = signum


def harvest_gemini_url(
    mode: str,
    target_url: str,
    wait_seconds: int,
    space_id: str | int | None,
) -> tuple[str, list[dict[str, str]], bool, bool, str | int | None, bool, str | None, int | None, bool, bool]:
    """Harvest Gemini URL via short-pulse ego-browser v2 with guaranteed finally teardown.

    Returns:
      (md_text, urls, panel_matched, auth_required, active_space_id, space_closed,
       err_reason, err_code, grounded_detected, task_completed)
    """
    active_space_id: str | int = _coerce_space_id(space_id) or _generate_unique_space_id()
    auth_required = False
    space_closed = False
    md_text = ""
    urls: list[dict[str, str]] = []
    panel_matched = False
    err_reason: str | None = None
    err_code: int | None = None
    grounded_detected = False
    task_completed = False
    has_navigated = False

    prev_handlers: dict[int, Any] = {}
    in_main_thread = threading.current_thread() is threading.main_thread()
    if in_main_thread:
        def _sig_handler(signum: int, _frame: Any) -> None:
            raise _HarvestInterrupted(signum)

        for sig in (signal.SIGTERM, signal.SIGINT):
            try:
                prev_handlers[sig] = signal.getsignal(sig)
                signal.signal(sig, _sig_handler)
            except (ValueError, OSError):
                pass

    try:
        if mode == "tab-a-task":
            steps = _build_task_poll_schedule(wait_seconds)
            raw_anchors: list[Any] = []
            has_spinner = False
            has_stop_btn = False
            waiting_for_user = False

            for sleep_sec in steps:
                if sleep_sec > 0:
                    time.sleep(sleep_sec)

                data, pulse_err, pulse_code = _run_ego_pulse(
                    mode, target_url, active_space_id, do_reload=has_navigated
                )
                if pulse_code == EXIT_ARG_OR_ENV:
                    err_reason, err_code = pulse_err, pulse_code
                    break
                if data is None:
                    err_reason, err_code = pulse_err, pulse_code
                    continue

                has_navigated = True
                err_reason, err_code = None, None
                new_sid = _coerce_space_id(data.get("spaceId"))
                if new_sid is not None:
                    active_space_id = new_sid
                if data.get("authRequired"):
                    auth_required = True
                    return (
                        "",
                        [],
                        False,
                        True,
                        active_space_id,
                        False,
                        "AUTH_REQUIRED",
                        EXIT_AUTH_REQUIRED,
                        False,
                        False,
                    )

                panel_matched = bool(data.get("panelMatched"))
                has_spinner = bool(data.get("hasSpinner"))
                has_stop_btn = bool(data.get("hasStopBtn"))
                waiting_for_user = bool(data.get("waitingForUser"))
                task_completed = bool(data.get("taskCompleted")) and not has_stop_btn
                grounded_detected = bool(data.get("groundedDetected"))
                raw_anchors = data.get("anchors") or []
                md_text = strip_thinking_preamble(data.get("markdown") or "")
                md_bytes = len(md_text.encode("utf-8"))

                if waiting_for_user:
                    err_reason, err_code = "TASK_WAITING_FOR_USER", EXIT_DOM_OR_GATE_FAILED
                    break
                if task_completed and md_bytes > 500:
                    break
                if not has_spinner and not has_stop_btn and md_bytes < 1500 and CANNED_REFUSAL_RE.search(md_text):
                    break

            urls = _merge_anchor_urls(raw_anchors, md_text)
            grounded_detected = grounded_detected or len(urls) > 0

            if err_reason is None:
                md_bytes = len(md_text.encode("utf-8"))
                is_canned_refusal = md_bytes < 1500 and bool(CANNED_REFUSAL_RE.search(md_text))
                if not is_canned_refusal:
                    if ((has_spinner or has_stop_btn) and not task_completed) or (
                        not task_completed and md_bytes <= 500
                    ):
                        err_reason, err_code = "TASK_STILL_RUNNING", EXIT_DOM_OR_GATE_FAILED
        else:
            if mode == "tab-a" and wait_seconds > 0:
                time.sleep(min(45, wait_seconds))

            data, err_reason, err_code = _run_ego_pulse(mode, target_url, active_space_id, do_reload=False)
            if data is not None:
                has_navigated = True
                new_sid = _coerce_space_id(data.get("spaceId"))
                if new_sid is not None:
                    active_space_id = new_sid
                if data.get("authRequired"):
                    auth_required = True
                    return (
                        "",
                        [],
                        False,
                        True,
                        active_space_id,
                        False,
                        "AUTH_REQUIRED",
                        EXIT_AUTH_REQUIRED,
                        False,
                        False,
                    )
                raw_md = data.get("markdown") or ""
                used_drawer_urls: list[dict[str, str]] = []
                unused_drawer_urls: list[dict[str, str]] = []
                if mode == "tab-b":
                    md_text, used_drawer_urls, unused_drawer_urls = strip_gemini_sources_drawer(raw_md)
                else:
                    md_text = strip_thinking_preamble(raw_md) if mode == "tab-a" else raw_md
                panel_matched = bool(data.get("panelMatched"))
                grounded_detected = bool(data.get("groundedDetected"))
                task_completed = bool(data.get("taskCompleted")) and not bool(data.get("hasStopBtn"))
                raw_anchors = data.get("anchors") or []

                if mode == "tab-a" and len(md_text.strip()) <= 60 and wait_seconds > 0:
                    time.sleep(min(45, wait_seconds))
                    retry_data, retry_err, retry_code = _run_ego_pulse(
                        mode, target_url, active_space_id, do_reload=has_navigated
                    )
                    if retry_data is not None:
                        retry_sid = _coerce_space_id(retry_data.get("spaceId"))
                        if retry_sid is not None:
                            active_space_id = retry_sid
                        if retry_data.get("authRequired"):
                            auth_required = True
                            return (
                                "",
                                [],
                                False,
                                True,
                                active_space_id,
                                False,
                                "AUTH_REQUIRED",
                                EXIT_AUTH_REQUIRED,
                                False,
                                False,
                            )
                        retry_md = strip_thinking_preamble(retry_data.get("markdown") or "")
                        md_text = retry_md or md_text
                        panel_matched = bool(retry_data.get("panelMatched"))
                        grounded_detected = bool(retry_data.get("groundedDetected"))
                        task_completed = bool(retry_data.get("taskCompleted")) and not bool(
                            retry_data.get("hasStopBtn")
                        )
                        raw_anchors = retry_data.get("anchors") or raw_anchors
                    elif retry_err:
                        err_reason, err_code = retry_err, retry_code

                urls = _merge_anchor_urls(
                    raw_anchors,
                    md_text,
                    used_drawer_urls=used_drawer_urls,
                    unused_drawer_urls=unused_drawer_urls,
                )
                grounded_detected = grounded_detected or len(urls) > 0
    finally:
        if not auth_required:
            space_closed = _close_task_space(active_space_id)
        for sig, prev in prev_handlers.items():
            try:
                signal.signal(sig, prev)
            except (ValueError, OSError):
                pass

    return (
        md_text,
        urls,
        panel_matched,
        auth_required,
        active_space_id,
        space_closed,
        err_reason,
        err_code,
        grounded_detected,
        task_completed,
    )


def emit_json(payload: dict[str, Any], exit_code: int) -> int:
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()
    return exit_code


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Harvest Tab A, Tab A Task, or Tab B draft for gemini-dual-research v3.2.")
    parser.add_argument("--mode", required=True, choices=["tab-a", "tab-a-task", "tab-b"])
    parser.add_argument("--input", required=True, dest="user_input")
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--wait", type=int, default=None)
    parser.add_argument("--space-id", default=None)

    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else EXIT_ARG_OR_ENV
        if code == 0:
            return 0
        return emit_json(
            {
                "ok": False,
                "mode": None,
                "source_type": None,
                "md_path": None,
                "urls_path": None,
                "md_bytes": 0,
                "heading_count": 0,
                "anchors_total": 0,
                "anchors_direct": 0,
                "panel_matched": False,
                "space_closed": False,
                "grounded_detected": False,
                "task_completed": False,
                "reason": "INVALID_ARGUMENTS",
                "warning": None,
            },
            EXIT_ARG_OR_ENV,
        )

    if args.wait is None:
        if args.mode == "tab-a-task":
            wait_seconds = 420
        elif args.mode == "tab-a":
            wait_seconds = 90
        else:
            wait_seconds = 0
    else:
        wait_seconds = max(0, args.wait)

    out_dir = Path(args.out_dir).expanduser().resolve()
    drafts_dir = out_dir / "_drafts"
    if args.mode in ("tab-a", "tab-a-task"):
        md_target = drafts_dir / "draft_neon.md"
        urls_target = drafts_dir / "draft_neon_urls.json"
    else:
        md_target = drafts_dir / "draft_dr.md"
        urls_target = drafts_dir / "draft_dr_urls.json"

    raw_input = args.user_input.strip()
    source_type: str
    md_text = ""
    urls: list[dict[str, str]] = []
    panel_matched = False
    space_closed = False
    grounded_detected = False
    task_completed = False
    active_space_id: str | int | None = _coerce_space_id(args.space_id)

    if raw_input.lower() == "clipboard":
        source_type = "clipboard"
        md_text, urls, clip_err = read_clipboard()
        grounded_detected = len(urls) > 0
        if clip_err:
            return emit_json(
                {
                    "ok": False,
                    "mode": args.mode,
                    "source_type": source_type,
                    "md_path": None,
                    "urls_path": None,
                    "md_bytes": 0,
                    "heading_count": 0,
                    "anchors_total": 0,
                    "anchors_direct": 0,
                    "panel_matched": False,
                    "space_closed": False,
                    "grounded_detected": False,
                    "task_completed": False,
                    "reason": clip_err,
                    "warning": None,
                },
                EXIT_ARG_OR_ENV,
            )
        if _is_stale_clipboard_prompt(md_text, out_dir, args.mode):
            preview = re.sub(r"\s+", " ", html.unescape(md_text)).strip()[:300]
            return emit_json(
                {
                    "ok": False,
                    "mode": args.mode,
                    "source_type": source_type,
                    "md_path": None,
                    "urls_path": None,
                    "md_bytes": len(md_text.encode("utf-8")),
                    "heading_count": count_headings(md_text),
                    "anchors_total": len(urls),
                    "anchors_direct": sum(1 for u in urls if u.get("urlClass") == "DIRECT_WEBPAGE"),
                    "panel_matched": False,
                    "space_closed": False,
                    "grounded_detected": grounded_detected,
                    "task_completed": False,
                    "reason": "STALE_CLIPBOARD_PROMPT",
                    "warning": None,
                    "preview_head_300": preview,
                },
                EXIT_DOM_OR_GATE_FAILED,
            )
    elif raw_input.startswith(("https://gemini.google.com/", "http://gemini.google.com/")):
        source_type = "url"
        (
            md_text,
            urls,
            panel_matched,
            auth_required,
            active_space_id,
            space_closed,
            err_reason,
            err_code,
            grounded_detected,
            task_completed,
        ) = harvest_gemini_url(args.mode, raw_input, wait_seconds, active_space_id)

        if auth_required:
            return emit_json(
                {
                    "ok": False,
                    "mode": args.mode,
                    "source_type": source_type,
                    "md_path": None,
                    "urls_path": None,
                    "md_bytes": 0,
                    "heading_count": 0,
                    "anchors_total": 0,
                    "anchors_direct": 0,
                    "panel_matched": False,
                    "space_closed": False,
                    "grounded_detected": False,
                    "task_completed": False,
                    "space_id": active_space_id,
                    "reason": "AUTH_REQUIRED",
                    "warning": None,
                },
                EXIT_AUTH_REQUIRED,
            )
        if err_code == EXIT_ARG_OR_ENV:
            return emit_json(
                {
                    "ok": False,
                    "mode": args.mode,
                    "source_type": source_type,
                    "md_path": None,
                    "urls_path": None,
                    "md_bytes": 0,
                    "heading_count": 0,
                    "anchors_total": 0,
                    "anchors_direct": 0,
                    "panel_matched": False,
                    "space_closed": space_closed,
                    "grounded_detected": grounded_detected,
                    "task_completed": task_completed,
                    "reason": err_reason or "ENV_ERROR",
                    "warning": None,
                },
                EXIT_ARG_OR_ENV,
            )
        if err_reason in ("TASK_WAITING_FOR_USER", "TASK_STILL_RUNNING") or (err_reason and not md_text):
            preview = re.sub(r"\s+", " ", html.unescape(md_text)).strip()[:300]
            md_bytes_err = len(md_text.encode("utf-8"))
            anchors_total_err = len(urls)
            anchors_direct_err = sum(1 for u in urls if u.get("urlClass") == "DIRECT_WEBPAGE")
            return emit_json(
                {
                    "ok": False,
                    "mode": args.mode,
                    "source_type": source_type,
                    "md_path": None,
                    "urls_path": None,
                    "md_bytes": md_bytes_err,
                    "heading_count": count_headings(md_text),
                    "anchors_total": anchors_total_err,
                    "anchors_direct": anchors_direct_err,
                    "anchors_count": anchors_total_err,
                    "panel_matched": panel_matched,
                    "space_closed": space_closed,
                    "grounded_detected": grounded_detected,
                    "task_completed": task_completed,
                    "reason": err_reason,
                    "warning": None,
                    "preview_head_300": preview,
                },
                EXIT_DOM_OR_GATE_FAILED,
            )
    else:
        local_path = Path(raw_input).expanduser()
        if not local_path.is_file():
            return emit_json(
                {
                    "ok": False,
                    "mode": args.mode,
                    "source_type": "file",
                    "md_path": None,
                    "urls_path": None,
                    "md_bytes": 0,
                    "heading_count": 0,
                    "anchors_total": 0,
                    "anchors_direct": 0,
                    "panel_matched": False,
                    "space_closed": False,
                    "grounded_detected": False,
                    "task_completed": False,
                    "reason": "INPUT_FILE_NOT_FOUND",
                    "warning": None,
                },
                EXIT_ARG_OR_ENV,
            )
        suffix = local_path.suffix.lower()
        if suffix == ".docx":
            source_type = "docx"
            try:
                md_text, urls = parse_docx(local_path)
            except (zipfile.BadZipFile, ET.ParseError, ValueError) as exc:
                return emit_json(
                    {
                        "ok": False,
                        "mode": args.mode,
                        "source_type": source_type,
                        "md_path": None,
                        "urls_path": None,
                        "md_bytes": 0,
                        "heading_count": 0,
                        "anchors_total": 0,
                        "anchors_direct": 0,
                        "panel_matched": False,
                        "space_closed": False,
                        "grounded_detected": False,
                        "task_completed": False,
                        "reason": f"DOCX_PARSE_ERROR:{exc}",
                        "warning": None,
                    },
                    EXIT_ARG_OR_ENV,
                )
        elif suffix in (".md", ".markdown", ".txt"):
            source_type = "markdown"
            md_text = local_path.read_text(encoding="utf-8", errors="replace")
            if args.mode in ("tab-a", "tab-a-task"):
                md_text = strip_gemini_app_done_sentinel(md_text)
                md_text = strip_thinking_preamble(md_text)
                task_completed = True
                urls = extract_urls_from_markdown(md_text, citation_scope="body_cited")
            else:
                md_text, used_drawer_urls, unused_drawer_urls = strip_gemini_sources_drawer(md_text)
                urls = _merge_anchor_urls(
                    [],
                    md_text,
                    used_drawer_urls=used_drawer_urls,
                    unused_drawer_urls=unused_drawer_urls,
                )
        else:
            return emit_json(
                {
                    "ok": False,
                    "mode": args.mode,
                    "source_type": "file",
                    "md_path": None,
                    "urls_path": None,
                    "md_bytes": 0,
                    "heading_count": 0,
                    "anchors_total": 0,
                    "anchors_direct": 0,
                    "panel_matched": False,
                    "space_closed": False,
                    "grounded_detected": False,
                    "task_completed": False,
                    "reason": f"UNSUPPORTED_FILE_EXTENSION:{suffix}",
                    "warning": None,
                },
                EXIT_ARG_OR_ENV,
            )
        grounded_detected = len(urls) > 0

    if args.mode in ("tab-a", "tab-a-task"):
        md_text = strip_thinking_preamble(md_text)

    md_bytes = len(md_text.encode("utf-8"))
    heading_count = count_headings(md_text)
    anchors_total = len(urls)
    anchors_direct = sum(1 for u in urls if u.get("urlClass") == "DIRECT_WEBPAGE")

    gate_ok, exit_code, gate_reason, warning = evaluate_quality_gate(
        mode=args.mode,
        source_type=source_type,
        md_text=md_text,
        urls=urls,
        panel_matched=panel_matched,
        grounded_detected=grounded_detected,
    )

    if not gate_ok:
        preview = re.sub(r"\s+", " ", html.unescape(md_text)).strip()[:300]
        return emit_json(
            {
                "ok": False,
                "mode": args.mode,
                "source_type": source_type,
                "md_path": None,
                "urls_path": None,
                "md_bytes": md_bytes,
                "heading_count": heading_count,
                "anchors_total": anchors_total,
                "anchors_direct": anchors_direct,
                "anchors_count": anchors_total,
                "panel_matched": panel_matched,
                "space_closed": space_closed,
                "grounded_detected": grounded_detected,
                "task_completed": task_completed,
                "reason": gate_reason,
                "warning": warning,
                "preview_head_300": preview,
            },
            exit_code,
        )

    drafts_dir.mkdir(parents=True, exist_ok=True)
    md_target.write_text(md_text, encoding="utf-8")
    urls_target.write_text(json.dumps(urls, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return emit_json(
        {
            "ok": True,
            "mode": args.mode,
            "source_type": source_type,
            "md_path": str(md_target),
            "urls_path": str(urls_target),
            "md_bytes": md_bytes,
            "heading_count": heading_count,
            "anchors_total": anchors_total,
            "anchors_direct": anchors_direct,
            "panel_matched": panel_matched,
            "space_closed": space_closed,
            "grounded_detected": grounded_detected,
            "task_completed": task_completed,
            "reason": None,
            "warning": warning,
        },
        EXIT_PASS,
    )


if __name__ == "__main__":
    raise SystemExit(main())
