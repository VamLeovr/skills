#!/usr/bin/env python3
"""Zero-token URL unwrapping, deduplication, and 6-tier authority grading for Stage 2.

Reads _drafts/draft_neon_urls.json and (if present) _drafts/draft_dr_urls.json,
writes audit/urls_normalized.json and compact audit/url_summary.md (scope-isolated,
domain-agnostic ranking with per-domain diversity cap + portal-reprint audit), and
prints a single-line JSON summary to stdout.
"""

from __future__ import annotations

import argparse
import datetime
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

OPAQUE_HOSTS = url_policy.OPAQUE_HOSTS
AUTHORITY_SUFFIXES = url_policy.AUTHORITY_SUFFIXES
AUTHORITY_DOMAINS = url_policy.AUTHORITY_DOMAINS
RESEARCH_DOMAINS = url_policy.RESEARCH_DOMAINS
SECONDARY_DOMAINS = url_policy.SECONDARY_DOMAINS
PORTAL_REPRINT_DOMAINS = url_policy.PORTAL_REPRINT_DOMAINS
TRACKING_PARAMS = url_policy.TRACKING_PARAMS
GRADE_ORDER = url_policy.GRADE_ORDER

unwrap_url = url_policy.unwrap_url
normalize_url = url_policy.normalize_url
is_portal_reprint = url_policy.is_portal_reprint
is_search_or_listing_page = url_policy.is_search_or_listing_page
grade_url = url_policy.grade_url

SCOPE_RANK: dict[str, int] = {
    "body_cited": 0,
    "used_drawer": 1,
    "browsed_unused": 2,
}
_OPENS_NEW_WIN_RE = re.compile(r"\s*(?:Opens in a new window|在新窗口中打开)\s*$", re.IGNORECASE)
_LEADING_DOMAIN_PREFIX_RE = re.compile(r"^[a-z0-9-]+(?:\.[a-z0-9-]+)+\s*(?=\S)", re.IGNORECASE)
_YEAR_TOKEN_RE = re.compile(r"(?<!\d)((?:199\d|20[0-3]\d))(?!\d)")


def _load_url_file(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, list) else []


def _clean_anchor(text: str) -> str:
    s = " ".join((text or "").split()).strip()
    s = _OPENS_NEW_WIN_RE.sub("", s).strip()
    m = _LEADING_DOMAIN_PREFIX_RE.match(s)
    if m:
        rest = s[m.end() :].strip()
        if len(rest) >= 4 and not rest.startswith(("http://", "https://")):
            s = rest
    return s


def _escape_md_cell(text: str, limit: int = 80) -> str:
    cleaned = _clean_anchor(text).replace("|", "\\|").replace("~", "-")
    return cleaned[:limit]


def _host_depth(domain: str) -> int:
    host = (domain or "").lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    return len([seg for seg in host.split(".") if seg]) or 99


def _extract_recency_year(url: str, anchor_texts: list[str]) -> int:
    max_allowed = datetime.date.today().year + 1
    haystack = f"{url} {' '.join(anchor_texts)}"
    years = [int(y) for y in _YEAR_TOKEN_RE.findall(haystack) if 1990 <= int(y) <= max_allowed]
    return max(years) if years else 0


def _domain_agnostic_sort_key(rec: dict[str, Any]) -> tuple[Any, ...]:
    scope = str(rec.get("citationScope") or "body_cited")
    return (
        SCOPE_RANK.get(scope, 0),
        -len(rec.get("sources") or []),
        _host_depth(str(rec.get("domain") or "")),
        -_extract_recency_year(str(rec.get("unwrappedHref") or ""), rec.get("anchorTexts") or []),
        str(rec.get("domain") or ""),
        str(rec.get("normalizedUrl") or ""),
    )


def _select_with_domain_cap(
    records: list[dict[str, Any]],
    limit: int,
    per_domain_cap: int = 3,
) -> list[dict[str, Any]]:
    """Select up to `limit` items using first-pass per-domain cap (<=3), backfilling if slots remain."""
    picked: list[dict[str, Any]] = []
    overflow: list[dict[str, Any]] = []
    domain_counts: dict[str, int] = {}
    for rec in records:
        dom = str(rec.get("domain") or "")
        cnt = domain_counts.get(dom, 0)
        if cnt < per_domain_cap:
            picked.append(rec)
            domain_counts[dom] = cnt + 1
            if len(picked) >= limit:
                return picked
        else:
            overflow.append(rec)
    if len(picked) < limit and overflow:
        picked.extend(overflow[: limit - len(picked)])
    return picked


def _render_tier_table(
    lines: list[str],
    heading: str,
    tier_records: list[dict[str, Any]],
    limit: int,
    empty_msg: str,
    per_domain_cap: int = 3,
) -> None:
    lines.extend(["", f"## {heading}（共 {len(tier_records)} 条，展示前 {limit} 条）", ""])
    if not tier_records:
        lines.append(empty_msg)
        return
    selected = _select_with_domain_cap(tier_records, limit=limit, per_domain_cap=per_domain_cap)
    lines.append("| 域名 | 来源底稿 | 锚文本 | 直达链接 |")
    lines.append("| :--- | :--- | :--- | :--- |")
    for rec in selected:
        anchor = _escape_md_cell(rec["anchorTexts"][0] if rec["anchorTexts"] else rec["domain"], 45)
        src = ",".join(rec["sources"])
        lines.append(f"| {rec['domain']} | {src} | {anchor} | {rec['unwrappedHref']} |")


def build_url_summary_md(
    records: list[dict[str, Any]],
    counts: dict[str, int],
    draft_counts: dict[str, dict[str, int]],
    total_raw: int,
    portal_reprints_count: int = 0,
    browsed_unused_count: int = 0,
) -> str:
    active_records = [r for r in records if r.get("citationScope", "body_cited") != "browsed_unused"]
    lines: list[str] = [
        "# Stage 2 URL 预洗与权威度分级摘要",
        "",
        f"- 原始链接总数：{total_raw} 条；去重后独立链接：{len(records)} 条（正文与采用抽屉有效链接：{len(active_records)} 条）。",
        f"- 商业门户转载（须回溯一手/研报原件）：{portal_reprints_count} 条。",
    ]
    if browsed_unused_count > 0:
        lines.append(
            f"- 已过滤未引用浏览抽屉链接（`browsed_unused`）：{browsed_unused_count} 条（完整存档见 `urls_normalized.json`，主表仅展示正文及采用抽屉链接）。"
        )

    lines.extend(
        [
            "",
            "## 分级统计",
            "",
            "| 级别 | 去重总数 | Draft A | Draft B | 含义 |",
            "| :--- | ---: | ---: | ---: | :--- |",
        ]
    )
    desc_map = {
        "A-DIRECT": "权威一手官方/司法/监管/交易所具体内页",
        "A-RESEARCH": "券商深度研报、PE/VC 机构报告、顶级智库白皮书与权威学术",
        "B-SECONDARY": "Tier-1 权威财经与官媒新闻具体内页",
        "C-NOISY": "一般商业站点、门户转载、搜索/栏目列表页或次级转引页面",
        "D-DOMAIN": "裸根域名首页或伪首页（须替换为具体内页直链）",
        "E-REDIRECT": "不透明重定向壳或短链（须拆包或回溯一手直链）",
    }
    for grade in GRADE_ORDER:
        lines.append(
            f"| {grade} | {counts[grade]} | {draft_counts['draft_neon'][grade]} | "
            f"{draft_counts['draft_dr'][grade]} | {desc_map[grade]} |"
        )

    defects = [r for r in active_records if r["grade"] in ("D-DOMAIN", "E-REDIRECT")]
    lines.extend(["", f"## 需修复的缺陷链接清单（共 {len(defects)} 条，展示前 20 条）", ""])
    if defects:
        lines.append("| 级别 | 来源底稿 | 锚文本 | 链接 |")
        lines.append("| :--- | :--- | :--- | :--- |")
        for rec in defects[:20]:
            anchor = _escape_md_cell(rec["anchorTexts"][0] if rec["anchorTexts"] else "-", 40)
            src = ",".join(rec["sources"])
            lines.append(f"| {rec['grade']} | {src} | {anchor} | `{rec['unwrappedHref'][:110]}` |")
    else:
        lines.append("无 `D-DOMAIN` 或 `E-REDIRECT` 缺陷链接。")

    def _by_grade(grade_name: str) -> list[dict[str, Any]]:
        subset = [r for r in active_records if r["grade"] == grade_name]
        subset.sort(key=_domain_agnostic_sort_key)
        return subset

    _render_tier_table(
        lines,
        "A-DIRECT 官方与权威原件直链",
        _by_grade("A-DIRECT"),
        limit=30,
        empty_msg="当前底稿中暂无 `A-DIRECT` 官方直链。",
    )
    _render_tier_table(
        lines,
        "A-RESEARCH 机构研报与学术智库直链",
        _by_grade("A-RESEARCH"),
        limit=25,
        empty_msg="当前底稿中暂无 `A-RESEARCH` 研报或学术直链（建议 Stage 3 补齐）。",
    )
    _render_tier_table(
        lines,
        "B-SECONDARY 权威财经与官媒直链",
        _by_grade("B-SECONDARY"),
        limit=15,
        empty_msg="当前底稿中暂无 `B-SECONDARY` 权威媒体直链。",
    )

    portals = [r for r in active_records if r.get("isPortalReprint")]
    portals.sort(key=_domain_agnostic_sort_key)
    _render_tier_table(
        lines,
        "商业门户转载待回溯清单",
        portals,
        limit=20,
        empty_msg="无商业门户转载链接。",
    )

    return "\n".join(lines) + "\n"


def run_prep_audit(task_dir: Path) -> dict[str, Any]:
    drafts_dir = task_dir / "_drafts"
    neon_path = drafts_dir / "draft_neon_urls.json"
    dr_path = drafts_dir / "draft_dr_urls.json"

    if not neon_path.is_file() and not dr_path.is_file():
        raise FileNotFoundError(f"No URL JSON files found under {drafts_dir}")

    raw_inputs = [
        ("draft_neon", _load_url_file(neon_path)),
        ("draft_dr", _load_url_file(dr_path)),
    ]

    total_raw = 0
    dedup: dict[str, dict[str, Any]] = {}

    for source_name, items in raw_inputs:
        for item in items:
            if not isinstance(item, dict):
                continue
            raw_href = (item.get("rawHref") or item.get("unwrappedHref") or "").strip()
            if not raw_href:
                continue
            total_raw += 1
            unwrapped = unwrap_url(raw_href)
            norm = normalize_url(unwrapped)
            grade = grade_url(unwrapped)
            host = (urllib.parse.urlsplit(unwrapped).hostname or "").lower().rstrip(".")
            anchor = _clean_anchor(str(item.get("anchorText") or ""))
            snippet = (item.get("contextSnippet") or "").strip()
            raw_scope = str(item.get("citationScope") or "body_cited").strip()
            scope = raw_scope if raw_scope in SCOPE_RANK else "body_cited"

            if norm not in dedup:
                dedup[norm] = {
                    "normalizedUrl": norm,
                    "unwrappedHref": unwrapped,
                    "rawHref": raw_href,
                    "grade": grade,
                    "domain": host,
                    "citationScope": scope,
                    "isPortalReprint": is_portal_reprint(unwrapped),
                    "isListingOrSearch": is_search_or_listing_page(unwrapped),
                    "sources": [source_name],
                    "anchorTexts": [anchor] if anchor else [],
                    "contextSnippet": snippet[:240],
                }
            else:
                rec = dedup[norm]
                if SCOPE_RANK.get(scope, 0) < SCOPE_RANK.get(rec["citationScope"], 0):
                    rec["citationScope"] = scope
                if source_name not in rec["sources"]:
                    rec["sources"].append(source_name)
                if anchor and anchor not in rec["anchorTexts"] and len(rec["anchorTexts"]) < 5:
                    rec["anchorTexts"].append(anchor)
                if not rec["contextSnippet"] and snippet:
                    rec["contextSnippet"] = snippet[:240]

    records = list(dedup.values())
    grade_rank = {g: i for i, g in enumerate(GRADE_ORDER)}
    records.sort(key=lambda r: (grade_rank[r["grade"]],) + _domain_agnostic_sort_key(r))

    active_records = [r for r in records if r.get("citationScope", "body_cited") != "browsed_unused"]
    browsed_unused_count = len(records) - len(active_records)

    counts = {g: 0 for g in GRADE_ORDER}
    draft_counts = {
        "draft_neon": {g: 0 for g in GRADE_ORDER},
        "draft_dr": {g: 0 for g in GRADE_ORDER},
    }
    portal_reprints_count = 0
    for rec in active_records:
        counts[rec["grade"]] += 1
        if rec.get("isPortalReprint"):
            portal_reprints_count += 1
        for src in rec["sources"]:
            draft_counts[src][rec["grade"]] += 1

    audit_dir = task_dir / "audit"
    audit_dir.mkdir(parents=True, exist_ok=True)
    normalized_path = audit_dir / "urls_normalized.json"
    summary_path = audit_dir / "url_summary.md"

    normalized_path.write_text(json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    summary_md = build_url_summary_md(
        records,
        counts,
        draft_counts,
        total_raw,
        portal_reprints_count=portal_reprints_count,
        browsed_unused_count=browsed_unused_count,
    )
    summary_path.write_text(summary_md, encoding="utf-8")

    return {
        "ok": True,
        "total_raw": total_raw,
        "total_unique": len(records),
        "active_unique": len(active_records),
        "browsed_unused_count": browsed_unused_count,
        "counts": counts,
        "portal_reprints_count": portal_reprints_count,
        "summary_path": str(summary_path),
        "normalized_path": str(normalized_path),
        "summary_bytes": len(summary_md.encode("utf-8")),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pre-wash and grade draft URLs for Stage 2.")
    parser.add_argument("--task-dir", required=True)
    args = parser.parse_args(argv)
    task_dir = Path(args.task_dir).expanduser().resolve()
    try:
        result = run_prep_audit(task_dir)
    except FileNotFoundError as exc:
        sys.stdout.write(json.dumps({"ok": False, "reason": str(exc)}, ensure_ascii=False) + "\n")
        return 10
    sys.stdout.write(json.dumps(result, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
