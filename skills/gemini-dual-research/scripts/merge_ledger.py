#!/usr/bin/env python3
"""Merge Stage 3 evidence cards into audit/claim_ledger.md and build verified_sources.json.

Reads:
  - <task_dir>/audit/claim_ledger.md
  - <task_dir>/audit/supplements/*.md
  - <task_dir>/audit/diff_and_targets.md (optional, for GRADE_B_LOG_ONLY closure)

Writes:
  - Updated <task_dir>/audit/claim_ledger.md (in-place, idempotent)
  - <task_dir>/audit/verified_sources.json (deduped direct URLs & closed-terminal research
    entries numbered R01..Rnn with fetched/access/is_portal_reprint metadata)
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.parse
from pathlib import Path
from typing import Any

_SCRIPT_DIR = str(Path(__file__).resolve().parent)
if _SCRIPT_DIR not in sys.path:
    sys.path.insert(0, _SCRIPT_DIR)

import url_policy  # noqa: E402

VALID_VERDICTS = {"VERIFIED", "CORRECTED", "SUPPLEMENTED", "DROPPED", "UNVERIFIED"}
VERIFIED_CARD_VERDICTS = {"VERIFIED", "CORRECTED", "SUPPLEMENTED"}
VERIFIED_LEDGER_VERDICTS = {"VERIFIED", "CORRECTED", "SUPPLEMENTED", "CANDIDATE_VERIFIED"}
PLACEHOLDER_SOURCES = {"", "-", "N/A", "待核验", "无"}

OPAQUE_HOSTS = url_policy.OPAQUE_HOSTS
AUTHORITY_SUFFIXES = url_policy.AUTHORITY_SUFFIXES
AUTHORITY_DOMAINS = url_policy.AUTHORITY_DOMAINS
RESEARCH_DOMAINS = url_policy.RESEARCH_DOMAINS
ACADEMIC_DOMAINS = url_policy.ACADEMIC_DOMAINS
SECONDARY_DOMAINS = url_policy.SECONDARY_DOMAINS
PORTAL_REPRINT_DOMAINS = url_policy.PORTAL_REPRINT_DOMAINS
EXCHANGE_DOMAINS = url_policy.EXCHANGE_DOMAINS
GRADE_ORDER = url_policy.GRADE_ORDER
TRACKING_PARAMS = url_policy.TRACKING_PARAMS

unwrap_url = url_policy.unwrap_url
normalize_url = url_policy.normalize_url
grade_url = url_policy.grade_url
is_portal_reprint = url_policy.is_portal_reprint
infer_category_tag = url_policy.infer_category_tag

# Supports single-level balanced parentheses inside URLs (e.g., /wiki/Foo_(bar))
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\((https?://(?:[^\s()]+|\([^\s()]*\))+)\)")
BARE_URL_RE = re.compile(r"https?://(?:[^\s<>()\[\]\"'`|]+|\([^\s()]*\))+")
DATE_RE = re.compile(r"\b((?:19|20)\d{2}-\d{2}-\d{2})\b")
SEP_ROW_RE = re.compile(r"^\s*\|?(?:\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?\s*$")
CLAIM_ID_TOKEN_RE = re.compile(r"\bC\d{1,4}\b")
TERMINAL_PREFIX_RE = re.compile(r"\bTERMINAL\s*:\s*(.+)$", re.IGNORECASE)


def split_pipe_row(line: str) -> list[str]:
    """Split a Markdown pipe row while ONLY unescaping '\\|' (preserving other backslashes)."""
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    cells: list[str] = []
    buf: list[str] = []
    i = 0
    n = len(stripped)
    while i < n:
        ch = stripped[i]
        if ch == "\\" and i + 1 < n and stripped[i + 1] == "|":
            buf.append("|")
            i += 2
        elif ch == "|":
            cells.append("".join(buf).strip())
            buf = []
            i += 1
        else:
            buf.append(ch)
            i += 1
    cells.append("".join(buf).strip())
    return cells


def _split_source_segments(cell: str) -> list[str]:
    """Split a multi-source cell on ';' outside parentheses while preserving URL matrix params (;jsessionid=)."""
    text = (cell or "").strip()
    if not text:
        return []
    segments: list[str] = []
    buf: list[str] = []
    paren_depth = 0
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch == "(":
            paren_depth += 1
            buf.append(ch)
            i += 1
        elif ch == ")":
            paren_depth = max(0, paren_depth - 1)
            buf.append(ch)
            i += 1
        elif ch == ";" and paren_depth == 0:
            rest = text[i + 1 :]
            # Do not split inside TERMINAL: key=val; key2=val2 metadata unless next segment starts a new source
            cur_so_far = "".join(buf)
            in_terminal = bool(TERMINAL_PREFIX_RE.search(cur_so_far))
            next_is_new_source = bool(
                re.match(r"^\s*(?:\[[^\]]+\]\(https?://|https?://)", rest)
            )
            is_boundary = False
            if in_terminal:
                is_boundary = next_is_new_source
            elif re.match(r"^\s+", rest) or next_is_new_source:
                is_boundary = True
            if is_boundary:
                seg = "".join(buf).strip()
                if seg:
                    segments.append(seg)
                buf = []
                i += 1
                continue
            buf.append(ch)
            i += 1
        else:
            buf.append(ch)
            i += 1
    tail = "".join(buf).strip()
    if tail:
        segments.append(tail)
    return segments


def _clean_trailing_url_punct(url: str) -> str:
    u = (url or "").strip()
    while u and u[-1] in ".,;:!?":
        u = u[:-1]
    # Trim unbalanced trailing ')'
    while u.endswith(")") and u.count(")") > u.count("("):
        u = u[:-1]
    return u


def extract_first_url(cell: str) -> str:
    m = MD_LINK_RE.search(cell)
    if m:
        return unwrap_url(_clean_trailing_url_punct(m.group(2)))
    m2 = BARE_URL_RE.search(cell)
    if m2:
        return unwrap_url(_clean_trailing_url_punct(m2.group(0)))
    return ""


def parse_terminal_metadata(
    raw_locator: str,
    fallback_title: str = "",
    fallback_issuer: str = "",
    fallback_date: str = "",
) -> dict[str, str] | None:
    """Parse structured closed-terminal research metadata (no fake mcp:// URI)."""
    text = (raw_locator or "").strip()
    if not text:
        return None
    if text.lower().startswith("mcp://"):
        # Explicitly reject fake mcp:// URIs
        return None

    parsed: dict[str, str] = {}
    if text.startswith("{") and text.endswith("}"):
        try:
            obj = json.loads(text)
            if isinstance(obj, dict) and str(obj.get("access", "")).lower() == "terminal":
                for k in ("tool", "broker", "report_title", "report_date", "report_id", "retrieved_at"):
                    if obj.get(k):
                        parsed[k] = str(obj[k]).strip()
            else:
                return None
        except json.JSONDecodeError:
            return None
    else:
        m = TERMINAL_PREFIX_RE.search(text)
        if not m:
            return None
        body = m.group(1).strip()
        for part in re.split(r"[;,|]", body):
            part = part.strip()
            if "=" not in part:
                continue
            k, v = part.split("=", 1)
            key = k.strip().lower()
            val = v.strip().strip("`\"'")
            if key in ("tool", "broker", "report_title", "report_date", "report_id", "retrieved_at") and val:
                parsed[key] = val

    if not parsed:
        return None

    tool = parsed.get("tool") or "closed_terminal"
    broker = parsed.get("broker") or fallback_issuer or "机构研报终端"
    report_title = parsed.get("report_title") or fallback_title or "未命名研报"
    report_date = parsed.get("report_date") or fallback_date or "日期不详"
    report_id = parsed.get("report_id") or "-"
    retrieved_at = parsed.get("retrieved_at") or report_date
    return {
        "tool": tool,
        "broker": broker,
        "report_title": report_title,
        "report_date": report_date,
        "report_id": report_id,
        "retrieved_at": retrieved_at,
    }


def _terminal_dedup_key(meta: dict[str, str]) -> str:
    ident = meta.get("report_id") if meta.get("report_id") not in ("", "-") else meta.get("report_title", "")
    return (
        f"terminal::{meta.get('tool', '').lower()}::{meta.get('broker', '').lower()}::"
        f"{ident.lower()}::{meta.get('report_date', '').lower()}"
    )


def _parse_grade_b_claim_ids(
    diff_targets_path: Path,
    valid_claim_ids: set[str] | None = None,
) -> set[str]:
    """Extract ClaimIDs marked GRADE_B_LOG_ONLY strictly from standard table ClaimID column."""
    ids: set[str] = set()
    if not diff_targets_path.is_file():
        return ids

    lines = diff_targets_path.read_text(encoding="utf-8", errors="replace").splitlines()
    n = len(lines)
    i = 0
    while i < n:
        if i + 1 < n and "|" in lines[i] and SEP_ROW_RE.match(lines[i + 1]):
            headers = split_pipe_row(lines[i])
            cid_col = next(
                (idx for idx, h in enumerate(headers) if any(kw in h.lower() for kw in ("claimid", "claim_id", "claim id"))),
                -1,
            )
            if cid_col < 0:
                cid_col = _find_col(headers, ("diffid",), 0)
            i += 2
            while i < n and "|" in lines[i] and lines[i].strip():
                raw_line = lines[i]
                i += 1
                if "grade_b_log_only" not in raw_line.lower():
                    continue
                cells = split_pipe_row(raw_line)
                if cid_col < len(cells):
                    found = CLAIM_ID_TOKEN_RE.findall(cells[cid_col])
                    ids.update(found)
            continue
        i += 1

    if valid_claim_ids is not None:
        ids &= valid_claim_ids
    return ids


def parse_supplement_cards(
    supplements_dir: Path,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Parse 7-column evidence cards from audit/supplements/*.md, reporting skipped malformed rows."""
    cards: list[dict[str, Any]] = []
    skipped_malformed: list[dict[str, Any]] = []
    if not supplements_dir.is_dir():
        return cards, skipped_malformed

    for md_file in sorted(supplements_dir.glob("*.md")):
        in_fence = False
        for lineno, raw_line in enumerate(
            md_file.read_text(encoding="utf-8", errors="replace").splitlines(), start=1
        ):
            line = raw_line.strip()
            if line.startswith("```"):
                in_fence = not in_fence
                continue
            if in_fence or not line or "|" not in line or SEP_ROW_RE.match(line):
                continue
            cells = split_pipe_row(line)
            claim_id_clean = (cells[0] if cells else "").strip().strip("`* ")
            first_low = claim_id_clean.lower()
            if first_low in ("claimid", "claim_id", "claim id", "id", "diffid", "orderid"):
                continue

            looks_like_card = bool(CLAIM_ID_TOKEN_RE.fullmatch(claim_id_clean)) if cells else False
            if len(cells) < 7:
                if looks_like_card:
                    skipped_malformed.append(
                        {"file": md_file.name, "lineno": lineno, "reason": "FEWER_THAN_7_COLUMNS", "raw": line[:120]}
                    )
                continue

            claim_id = claim_id_clean
            verdict = cells[1].strip().strip("`* ").upper()
            if verdict not in VALID_VERDICTS:
                if looks_like_card:
                    skipped_malformed.append(
                        {
                            "file": md_file.name,
                            "lineno": lineno,
                            "reason": f"INVALID_VERDICT:{verdict}",
                            "raw": line[:120],
                        }
                    )
                continue

            quote = cells[2].strip()
            title = cells[3].strip()
            issuer = cells[4].strip()
            pub_date = cells[5].strip()
            locator_raw = " | ".join(cells[6:]).strip()
            url = extract_first_url(locator_raw)
            terminal_meta = None if url else parse_terminal_metadata(locator_raw, title, issuer, pub_date)
            unfetched_flag = bool(
                re.search(r"\b(?:DRAFT_REUSE_UNFETCHED|FETCH_BLOCKED|UNFETCHED)\b", locator_raw, re.IGNORECASE)
            )
            if url and url_policy.is_search_or_listing_page(url):
                skipped_malformed.append(
                    {
                        "file": md_file.name,
                        "lineno": lineno,
                        "reason": "SEARCH_OR_LISTING_URL_REJECTED",
                        "raw": line[:120],
                    }
                )
                continue
            cards.append(
                {
                    "claim_id": claim_id,
                    "verdict": verdict,
                    "quote": quote,
                    "title": title,
                    "issuer": issuer,
                    "pub_date": pub_date,
                    "url": url,
                    "terminal_meta": terminal_meta,
                    "fetched": not unfetched_flag,
                    "source_file": md_file.name,
                }
            )
    return cards, skipped_malformed


def parse_ledger_markdown(text: str) -> tuple[list[str], list[str], str, list[list[str]], list[str]]:
    """Parse the first Markdown table inside claim_ledger.md."""
    lines = text.splitlines()
    table_start = -1
    for i in range(len(lines) - 1):
        if "|" in lines[i] and SEP_ROW_RE.match(lines[i + 1]):
            table_start = i
            break
    if table_start == -1:
        raise ValueError("No Markdown table found in audit/claim_ledger.md")

    preamble = lines[:table_start]
    headers = split_pipe_row(lines[table_start])
    sep_line = lines[table_start + 1]

    rows: list[list[str]] = []
    idx = table_start + 2
    while idx < len(lines) and "|" in lines[idx] and lines[idx].strip():
        row = split_pipe_row(lines[idx])
        if len(row) < len(headers):
            row.extend([""] * (len(headers) - len(row)))
        elif len(row) > len(headers):
            row = row[: len(headers) - 1] + [" | ".join(row[len(headers) - 1 :])]
        rows.append(row)
        idx += 1

    postamble = lines[idx:]
    return preamble, headers, sep_line, rows, postamble


def _find_col(headers: list[str], keywords: tuple[str, ...], fallback: int) -> int:
    for i, h in enumerate(headers):
        hl = h.lower()
        if any(kw in hl for kw in keywords):
            return i
    return fallback if fallback >= 0 else len(headers) + fallback


def _escape_cell(text: str) -> str:
    return " ".join((text or "").split()).replace("|", "\\|").replace("~", "-")


def _format_source_cell(card: dict[str, Any]) -> str:
    title = _escape_cell(card["title"] or "未命名文件")
    issuer = _escape_cell(card["issuer"] or "未知机构")
    pub_date = _escape_cell(card["pub_date"] or "日期不详")
    url = card.get("url") or ""
    if url:
        return f"[{title}]({url}) / {issuer} / {pub_date}"
    tmeta = card.get("terminal_meta")
    if isinstance(tmeta, dict):
        broker = _escape_cell(tmeta["broker"])
        tool = _escape_cell(tmeta["tool"])
        rid = _escape_cell(tmeta["report_id"])
        ret = _escape_cell(tmeta["retrieved_at"])
        rdate = _escape_cell(tmeta["report_date"])
        rtitle = _escape_cell(tmeta["report_title"])
        return (
            f"{rtitle} / {broker} / {rdate} / "
            f"TERMINAL: tool={tool}; broker={broker}; report_id={rid}; retrieved_at={ret}"
        )
    return f"{title} / {issuer} / {pub_date}"


def _extract_ledger_row_sources(cell: str, claim_id: str) -> list[dict[str, Any]]:
    """Extract all direct URL and closed-terminal sources from a potentially multi-source ledger cell."""
    results: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    for seg in _split_source_segments(cell):
        if not seg:
            continue

        date_m = DATE_RE.search(seg)
        pub_date = date_m.group(1) if date_m else ""

        # Split metadata on " / " first so titles containing "PE/VC" or "2025/2026" stay intact
        seg_no_term = TERMINAL_PREFIX_RE.sub("", seg).strip()
        meta_text = MD_LINK_RE.sub(lambda m: m.group(1), seg_no_term)
        meta_text = BARE_URL_RE.sub(" ", meta_text)
        parts = [p.strip() for p in meta_text.split(" / ") if p.strip()]
        if len(parts) < 2 and "/" in meta_text:
            parts = [p.strip() for p in meta_text.split("/") if p.strip()]
        fallback_title = parts[0] if parts else ""
        issuer = ""
        if len(parts) >= 2:
            for part in parts[1:]:
                if part != pub_date:
                    issuer = part
                    break

        tmeta = parse_terminal_metadata(seg, fallback_title, issuer, pub_date)
        if tmeta is not None:
            tkey = _terminal_dedup_key(tmeta)
            if tkey not in seen_keys:
                seen_keys.add(tkey)
                results.append(
                    {
                        "access": "terminal",
                        "title": tmeta["report_title"],
                        "issuer": tmeta["broker"],
                        "pub_date": tmeta["report_date"],
                        "url": "",
                        "terminal_meta": tmeta,
                        "claim_id": claim_id,
                    }
                )
            continue

        if "http://" not in seg and "https://" not in seg:
            continue

        extracted_pairs: list[tuple[str, str]] = []
        for m_link in MD_LINK_RE.finditer(seg):
            link_title = m_link.group(1).strip()
            link_url = unwrap_url(_clean_trailing_url_punct(m_link.group(2)))
            extracted_pairs.append((link_title, link_url))

        seg_without_md = MD_LINK_RE.sub(" ", seg)
        for m_bare in BARE_URL_RE.finditer(seg_without_md):
            bare_url = unwrap_url(_clean_trailing_url_punct(m_bare.group(0)))
            extracted_pairs.append((fallback_title, bare_url))

        for cand_title, url in extracted_pairs:
            if not url:
                continue
            norm = normalize_url(url)
            if norm in seen_keys:
                continue
            seen_keys.add(norm)
            host = urllib.parse.urlsplit(url).hostname or ""
            results.append(
                {
                    "access": "web",
                    "title": cand_title or fallback_title or host or "参考来源",
                    "issuer": issuer or host or "官方发布",
                    "pub_date": pub_date or "日期不详",
                    "url": url,
                    "terminal_meta": None,
                    "claim_id": claim_id,
                }
            )
    return results


def _existing_cell_contains_card(existing_src: str, card: dict[str, Any], claim_id: str) -> bool:
    existing_items = _extract_ledger_row_sources(existing_src, claim_id)
    if card.get("url"):
        target_norm = normalize_url(card["url"])
        return any(
            item["access"] == "web" and normalize_url(item["url"]) == target_norm
            for item in existing_items
        )
    tmeta = card.get("terminal_meta")
    if isinstance(tmeta, dict):
        target_key = _terminal_dedup_key(tmeta)
        return any(
            item["access"] == "terminal"
            and isinstance(item.get("terminal_meta"), dict)
            and _terminal_dedup_key(item["terminal_meta"]) == target_key
            for item in existing_items
        )
    formatted = _format_source_cell(card)
    return formatted in existing_src


def merge_ledger(task_dir: Path) -> dict[str, Any]:
    audit_dir = task_dir / "audit"
    ledger_path = audit_dir / "claim_ledger.md"
    supplements_dir = audit_dir / "supplements"

    if not ledger_path.is_file():
        raise FileNotFoundError(f"Missing {ledger_path}")

    preamble, headers, sep_line, rows, postamble = parse_ledger_markdown(
        ledger_path.read_text(encoding="utf-8")
    )

    col_id = _find_col(headers, ("claimid", "claim_id", "claim id"), 0)
    col_cat = _find_col(headers, ("category", "类别"), 1 if len(headers) > 1 else 0)
    col_claim = _find_col(headers, ("atomic claim", "claim", "主张"), 2 if len(headers) > 2 else 0)
    col_action = _find_col(headers, ("stage 3", "action"), -3 if len(headers) >= 3 else 0)
    col_verdict = _find_col(headers, ("final verdict", "verdict", "结论"), -2)
    col_source = _find_col(headers, ("verified primary source", "verified", "source", "来源"), -1)

    cards, skipped_malformed = parse_supplement_cards(supplements_dir)
    row_index: dict[str, int] = {r[col_id].strip(): idx for idx, r in enumerate(rows) if r[col_id].strip()}

    updated_ids: set[str] = set()
    added_ids: set[str] = set()
    sources_by_key: dict[str, dict[str, Any]] = {}

    def register_web_source(
        title: str,
        issuer: str,
        pub_date: str,
        url: str,
        claim_id: str,
        fetched: bool,
    ) -> None:
        if not url:
            return
        unwrapped = unwrap_url(url)
        grade = grade_url(unwrapped)
        if grade in ("D-DOMAIN", "E-REDIRECT") or url_policy.is_search_or_listing_page(unwrapped):
            return
        norm = normalize_url(unwrapped)
        portal_flag = is_portal_reprint(unwrapped)
        if norm not in sources_by_key:
            sources_by_key[norm] = {
                "access": "web",
                "fetched": fetched,
                "is_portal_reprint": portal_flag,
                "title": (title or "").strip() or (urllib.parse.urlsplit(unwrapped).hostname or "参考来源"),
                "issuer": (issuer or "").strip() or (urllib.parse.urlsplit(unwrapped).hostname or "发布机构"),
                "pub_date": (pub_date or "").strip() or "日期不详",
                "url": unwrapped,
                "url_grade": grade,
                "category_tag": infer_category_tag(unwrapped, grade),
                "claim_ids": [claim_id] if claim_id else [],
                "terminal_meta": None,
            }
        else:
            rec = sources_by_key[norm]
            if fetched:
                rec["fetched"] = True
            if claim_id and claim_id not in rec["claim_ids"]:
                rec["claim_ids"].append(claim_id)
            if title and (not rec["title"] or rec["title"] == urllib.parse.urlsplit(unwrapped).hostname):
                rec["title"] = title.strip()
            if issuer and (not rec["issuer"] or rec["issuer"] == urllib.parse.urlsplit(unwrapped).hostname):
                rec["issuer"] = issuer.strip()
            if pub_date and rec["pub_date"] == "日期不详":
                rec["pub_date"] = pub_date.strip()

    def register_terminal_source(tmeta: dict[str, str], claim_id: str, fetched: bool) -> None:
        key = _terminal_dedup_key(tmeta)
        if key not in sources_by_key:
            sources_by_key[key] = {
                "access": "terminal",
                "fetched": fetched,
                "is_portal_reprint": False,
                "title": tmeta["report_title"],
                "issuer": tmeta["broker"],
                "pub_date": tmeta["report_date"],
                "url": "",
                "url_grade": "A-RESEARCH",
                "category_tag": "机构研报·终端",
                "claim_ids": [claim_id] if claim_id else [],
                "terminal_meta": dict(tmeta),
            }
        else:
            rec = sources_by_key[key]
            if fetched:
                rec["fetched"] = True
            if claim_id and claim_id not in rec["claim_ids"]:
                rec["claim_ids"].append(claim_id)

    for card in cards:
        cid = card["claim_id"]
        verdict = card["verdict"]
        source_cell = _format_source_cell(card)

        if cid in row_index:
            row = rows[row_index[cid]]
            row[col_verdict] = verdict
            if col_action not in (col_id, col_verdict, col_source) and not row[col_action].strip():
                row[col_action] = "Stage 3 Verified"
            existing_src = row[col_source].strip()
            if existing_src in PLACEHOLDER_SOURCES:
                row[col_source] = source_cell
            elif not _existing_cell_contains_card(existing_src, card, cid):
                row[col_source] = f"{existing_src}; {source_cell}"
            updated_ids.add(cid)
        else:
            new_row = ["-"] * len(headers)
            new_row[col_id] = cid
            if col_cat < len(headers) and col_cat != col_id:
                new_row[col_cat] = "LOGIC"
            if col_claim < len(headers) and col_claim not in (col_id, col_cat):
                new_row[col_claim] = _escape_cell(card["quote"] or card["title"] or cid)
            if col_action < len(headers) and col_action not in (col_id, col_verdict, col_source):
                new_row[col_action] = "Stage 3 Supplement"
            new_row[col_verdict] = verdict
            new_row[col_source] = source_cell
            row_index[cid] = len(rows)
            rows.append(new_row)
            added_ids.add(cid)

        # P0-2: Only verified Stage 3 verdicts enter verified_sources.json (blocks UNVERIFIED & DROPPED)
        if verdict in VERIFIED_CARD_VERDICTS:
            card_fetched = bool(card.get("fetched", True))
            if card.get("url"):
                register_web_source(
                    card["title"], card["issuer"], card["pub_date"], card["url"], cid, fetched=card_fetched
                )
            elif isinstance(card.get("terminal_meta"), dict):
                register_terminal_source(card["terminal_meta"], cid, fetched=card_fetched)

    grade_b_ids = _parse_grade_b_claim_ids(
        audit_dir / "diff_and_targets.md", valid_claim_ids=set(row_index.keys())
    )
    grade_b_synced = 0
    for row in rows:
        cid = row[col_id].strip()
        cur_verdict = row[col_verdict].strip().upper()
        if cid in grade_b_ids and cur_verdict in ("", "PENDING", "-"):
            row[col_verdict] = "GRADE_B_LOG_ONLY"
            if col_action not in (col_id, col_verdict, col_source):
                cur_action = row[col_action].strip().upper()
                if cur_action in ("", "PENDING", "-", "URL_DEFICIT", "CONFLICT", "MATH_CHECK"):
                    row[col_action] = "GRADE_B_LOG_ONLY"
            grade_b_synced += 1

    remaining_pending = sum(
        1 for row in rows if row[col_verdict].strip().upper() in ("", "PENDING", "-")
    )

    for row in rows:
        cid = row[col_id].strip()
        verdict = row[col_verdict].strip().upper()
        if verdict not in VERIFIED_LEDGER_VERDICTS:
            continue
        is_row_fetched = verdict in VERIFIED_CARD_VERDICTS
        for parsed in _extract_ledger_row_sources(row[col_source], cid):
            if parsed["access"] == "terminal" and isinstance(parsed.get("terminal_meta"), dict):
                register_terminal_source(parsed["terminal_meta"], cid, fetched=is_row_fetched)
            elif parsed.get("url"):
                # Stage 2 CANDIDATE_VERIFIED rows register with fetched=False (upgraded to True if matched by Stage 3)
                register_web_source(
                    parsed["title"],
                    parsed["issuer"],
                    parsed["pub_date"],
                    parsed["url"],
                    cid,
                    fetched=False,
                )

    out_lines: list[str] = []
    out_lines.extend(preamble)
    out_lines.append("| " + " | ".join(headers) + " |")
    out_lines.append(sep_line)
    for row in rows:
        out_lines.append("| " + " | ".join(row) + " |")
    out_lines.extend(postamble)
    ledger_path.write_text("\n".join(out_lines).rstrip() + "\n", encoding="utf-8")

    grade_rank = {"A-DIRECT": 0, "A-RESEARCH": 1, "B-SECONDARY": 2, "C-NOISY": 3}
    ordered_sources = sorted(
        sources_by_key.values(),
        key=lambda s: (
            grade_rank.get(s["url_grade"], 9),
            0 if s["access"] == "web" else 1,
            s["pub_date"] == "日期不详",
            s["url"] or s["title"],
        ),
    )

    verified_sources: list[dict[str, Any]] = []
    for idx, src in enumerate(ordered_sources, start=1):
        ref_id = f"R{idx:02d}"
        title_clean = src["title"].replace("~", "-")
        issuer_clean = src["issuer"].replace("~", "-")
        pub_clean = src["pub_date"].replace("~", "-")
        if src["access"] == "terminal":
            tmeta = src["terminal_meta"] or {}
            tool_clean = str(tmeta.get("tool", "closed_terminal")).replace("~", "-")
            broker_clean = str(tmeta.get("broker", issuer_clean)).replace("~", "-")
            rid_clean = str(tmeta.get("report_id", "-")).replace("~", "-")
            ret_clean = str(tmeta.get("retrieved_at", pub_clean)).replace("~", "-")
            footnote = (
                f"[^{ref_id}]: `[{src['category_tag']}]` **{title_clean}** — "
                f"{broker_clean} (`{pub_clean}`) | 闭源终端检索：{tool_clean}"
                f"（报告编号：`{rid_clean}`，检索日期：`{ret_clean}`）"
            )
            entry: dict[str, Any] = {
                "ref_id": ref_id,
                "access": "terminal",
                "fetched": bool(src["fetched"]),
                "is_portal_reprint": False,
                "title": title_clean,
                "issuer": broker_clean,
                "pub_date": pub_clean,
                "url": "",
                "url_grade": src["url_grade"],
                "category_tag": src["category_tag"],
                "tool": tool_clean,
                "broker": broker_clean,
                "report_title": title_clean,
                "report_date": pub_clean,
                "report_id": rid_clean,
                "retrieved_at": ret_clean,
                "claim_ids": src["claim_ids"],
                "obsidian_footnote": footnote,
            }
        else:
            footnote = (
                f"[^{ref_id}]: `[{src['category_tag']}]` **{title_clean}** — "
                f"{issuer_clean} (`{pub_clean}`) | [原文直达]({src['url']})"
            )
            entry = {
                "ref_id": ref_id,
                "access": "web",
                "fetched": bool(src["fetched"]),
                "is_portal_reprint": bool(src["is_portal_reprint"]),
                "title": title_clean,
                "issuer": issuer_clean,
                "pub_date": pub_clean,
                "url": src["url"],
                "url_grade": src["url_grade"],
                "category_tag": src["category_tag"],
                "claim_ids": src["claim_ids"],
                "obsidian_footnote": footnote,
            }
        verified_sources.append(entry)

    verified_path = audit_dir / "verified_sources.json"
    verified_path.write_text(json.dumps(verified_sources, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    total_vs = len(verified_sources)
    fetched_count = sum(1 for s in verified_sources if s.get("fetched"))
    fetched_ratio = round(fetched_count / total_vs, 4) if total_vs > 0 else 0.0
    terminal_count = sum(1 for s in verified_sources if s.get("access") == "terminal")
    portal_count = sum(1 for s in verified_sources if s.get("is_portal_reprint"))

    return {
        "ok": True,
        "updated_claims": len(updated_ids),
        "added_claims": len(added_ids),
        "total_claims": len(rows),
        "grade_b_synced": grade_b_synced,
        "remaining_pending": remaining_pending,
        "verified_sources_count": total_vs,
        "fetched_sources_count": fetched_count,
        "fetched_ratio": fetched_ratio,
        "terminal_sources_count": terminal_count,
        "portal_reprint_sources_count": portal_count,
        "skipped_malformed_rows": len(skipped_malformed),
        "skipped_malformed_samples": skipped_malformed[:10],
        "ledger_path": str(ledger_path),
        "verified_sources_path": str(verified_path),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Merge Stage 3 evidence cards into claim_ledger.md.")
    parser.add_argument("--task-dir", required=True)
    args = parser.parse_args(argv)
    task_dir = Path(args.task_dir).expanduser().resolve()
    try:
        result = merge_ledger(task_dir)
    except (FileNotFoundError, ValueError) as exc:
        sys.stdout.write(json.dumps({"ok": False, "reason": str(exc)}, ensure_ascii=False) + "\n")
        return 10
    sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
