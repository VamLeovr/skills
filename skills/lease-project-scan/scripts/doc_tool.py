from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import zipfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from typing import Any

try:
    from . import _runtime
except ImportError:
    import _runtime  # type: ignore[no-redef]


IGNORE_DIR_NAMES: frozenset[str] = frozenset(
    {".git", "__pycache__", "node_modules", ".venv", "__MACOSX", ".idea", ".vscode"}
)
IGNORE_DIR_PREFIXES: tuple[str, ...] = ("_takeaway",)
IGNORE_FILE_NAMES: frozenset[str] = frozenset({"Thumbs.db", "desktop.ini"})
IGNORE_FILE_PREFIXES: tuple[str, ...] = ("~$", ".")
IGNORE_FILE_SUFFIXES: tuple[str, ...] = (".tmp", ".part")
ARCHIVE_EXTS: frozenset[str] = frozenset({".zip", ".rar", ".7z", ".tar", ".gz", ".tgz"})
IMAGE_EXTS: frozenset[str] = frozenset({".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".heic"})
TEXT_EXTS: frozenset[str] = frozenset(
    {".txt", ".md", ".csv", ".tsv", ".json", ".jsonl", ".xml", ".html", ".htm", ".yaml", ".yml"}
)

PRIOR_DERIVED_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"^PROJECT_HANDOFF.*\.md$", re.IGNORECASE),
    re.compile(r"^handoff.*\.md$", re.IGNORECASE),
    re.compile(r"^review_log.*\.md$", re.IGNORECASE),
    re.compile(r"^重点核验报告.*\.md$"),
    re.compile(r"^(run_status|file_manifest|lint_report)\.json$", re.IGNORECASE),
    re.compile(r"^manifest_summary\.md$", re.IGNORECASE),
    re.compile(r"^(evidence_index|risk_register)\.csv$", re.IGNORECASE),
    re.compile(r".*尽职调查报告.*\.(?:docx?|pdf|md)$", re.IGNORECASE),
    re.compile(r".*项目调查报告.*\.(?:docx?|pdf|md)$", re.IGNORECASE),
    re.compile(r".*评审会汇报.*\.(?:docx?|pptx?|pdf|md)$", re.IGNORECASE),
    re.compile(r".*核验报告.*\.(?:md|docx?|pdf)$", re.IGNORECASE),
    re.compile(r".*核验结果.*\.(?:xlsx?|csv|md)$", re.IGNORECASE),
    re.compile(r".*造价整理.*\.(?:xlsx?|xls)$", re.IGNORECASE),
)

_CATEGORY_DIR_RE = re.compile(
    r"^(?:\d+[、.\s_-]*)?(?:"
    r"(?:承租人|担保人|保证人|实控人|借款人|业主|EPC|总包方?|运营方?|运维方?|管理人)"
    r"|(?:项目)?(?:主体|核心|基础|前期|工程|技术|支持性|其他|补充|电网|系统)?(?:资质|用地|选址|接入|电网|合规|批复|可研|可行性研究|备案|核准|纳规|财务|审计|征信|担保|合同|协议|电价|测算|设备|土地|房产|附件|资料|材料|文件|手续|清单)"
    r"(?:核心|基础|资质|用地|选址|接入|批复|可研|备案|财务|审计|征信|合同|协议|电价|测算|设备|土地|房产|文件|资料|材料|审批|手续|报告|清单|证)*"
    r"|(?:项目)?(?:财务报表?|财报|审计报告?|征信报告?|接入系统?|历史报告|政府文件)"
    r")(?:(?:\s*(?:--|-|：|:|_|—)\s*|\s+).+)?$",
    re.IGNORECASE,
)
_GENERIC_DIR_NAMES: frozenset[str] = frozenset(
    {"项目材料", "项目资料", "资料清单", "项目文件", "资料", "files", "docs", "materials"}
)
_CAPACITY_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:mw|mwh|gw|gwh|kw|kwh)", re.IGNORECASE)
_PILLAR_PATTERNS: dict[str, re.Pattern[str]] = {
    "filing": re.compile(r"备案|核准|纳规|指标"),
    "grid": re.compile(r"接入|电网|供电|并网|送出|对侧"),
    "feasibility": re.compile(r"可研|可行性|初设|测算"),
    "contract": re.compile(r"合同|协议|EPC|运营"),
    "credit": re.compile(r"征信|营业执照|章程|财务|审计"),
}

_MODE_PLANNED_MODULES: dict[str, list[str]] = {
    "intake": ["inventory"],
    "quick_takeaway": ["inventory", "compliance", "grid_access"],
    "standard": ["inventory", "compliance", "grid_access", "feasibility", "spot_backtest", "credit", "contract"],
    "deep": [
        "inventory",
        "compliance",
        "grid_access",
        "feasibility",
        "spot_backtest",
        "credit",
        "contract",
        "deep_review",
    ],
}


def _forbidden_dir_realpaths() -> set[str]:
    home = Path.home()
    icloud = home / "Library" / "Mobile Documents" / "com~apple~CloudDocs"
    raw_paths = [
        home,
        home / "Downloads",
        home / "Desktop",
        home / "Documents",
        icloud / "Desktop",
        icloud / "Documents",
        Path("/"),
        Path("/Users"),
        Path("/tmp"),
        Path("/var"),
    ]
    result: set[str] = set()
    for p in raw_paths:
        s = str(p)
        result.add(os.path.normpath(s))
        result.add(os.path.realpath(s))
    return result


def is_forbidden_directory(path: Path) -> bool:
    real = os.path.realpath(str(path))
    norm = os.path.normpath(str(path))
    forbidden = _forbidden_dir_realpaths()
    return real in forbidden or norm in forbidden


def _is_ignored_dir(name: str) -> bool:
    if name in IGNORE_DIR_NAMES:
        return True
    return any(name.startswith(pref) for pref in IGNORE_DIR_PREFIXES)


def _is_ignored_file(name: str) -> bool:
    if name in IGNORE_FILE_NAMES:
        return True
    if any(name.startswith(pref) for pref in IGNORE_FILE_PREFIXES):
        return True
    lower = name.lower()
    return any(lower.endswith(suf) for suf in IGNORE_FILE_SUFFIXES)


def _sanitize_slug(name: str) -> str:
    cleaned = re.sub(r"[^\w\u4e00-\u9fff-]+", "_", name.strip())
    cleaned = re.sub(r"_+", "_", cleaned).strip("_-")
    return cleaned[:48] or "project"


def classify_provenance(filename: str) -> str:
    for pat in PRIOR_DERIVED_PATTERNS:
        if pat.match(filename):
            return "prior_derived"
    return "source"


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def parse_page_spec(spec: str | None, max_page: int | None = None) -> list[int]:
    if not spec or not spec.strip():
        if max_page is None:
            return []
        return list(range(1, max_page + 1))
    norm = spec.strip().lower()
    if norm == "all":
        if max_page is None:
            return []
        return list(range(1, max_page + 1))
    pages: set[int] = set()
    for raw_part in spec.split(","):
        part = raw_part.strip()
        if not part:
            continue
        if "-" in part:
            bounds = part.split("-", 1)
            if len(bounds) != 2:
                raise ValueError("Invalid page range: %s" % part)
            start = int(bounds[0].strip())
            end = int(bounds[1].strip())
            if start < 1 or end < start:
                raise ValueError("Invalid page range bounds: %s" % part)
            hi = min(end, max_page) if max_page is not None else end
            for p in range(start, hi + 1):
                pages.add(p)
        else:
            p = int(part)
            if p < 1:
                raise ValueError("Invalid page number: %s" % part)
            if max_page is None or p <= max_page:
                pages.add(p)
    return sorted(pages)


def compress_page_ranges(pages: list[int]) -> str:
    if not pages:
        return ""
    sorted_p = sorted(set(pages))
    ranges: list[str] = []
    start = prev = sorted_p[0]
    for p in sorted_p[1:]:
        if p == prev + 1:
            prev = p
        else:
            ranges.append("%d" % start if start == prev else "%d-%d" % (start, prev))
            start = prev = p
    ranges.append("%d" % start if start == prev else "%d-%d" % (start, prev))
    return "p." + ", ".join(ranges)


def _walk_directory(root: Path) -> list[Path]:
    collected: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(str(root)):
        dirnames[:] = sorted(d for d in dirnames if not _is_ignored_dir(d))
        for fname in sorted(filenames):
            if _is_ignored_file(fname):
                continue
            collected.append(Path(dirpath) / fname)
    return collected


def _detect_multi_project(root: Path, all_files: list[Path]) -> tuple[bool, list[str]]:
    by_top_dir: dict[str, list[Path]] = defaultdict(list)
    for fpath in all_files:
        rel = fpath.relative_to(root)
        if len(rel.parts) >= 2:
            by_top_dir[rel.parts[0]].append(fpath)

    project_subdirs: list[str] = []
    for top_name, files in sorted(by_top_dir.items()):
        if not files:
            continue
        is_cat = bool(_CATEGORY_DIR_RE.match(top_name))
        has_cap = bool(_CAPACITY_RE.search(top_name))
        pillars_hit: set[str] = set()
        for f in files:
            rel_str = str(f.relative_to(root / top_name))
            for pillar, pat in _PILLAR_PATTERNS.items():
                if pat.search(rel_str):
                    pillars_hit.add(pillar)
        if is_cat and not has_cap:
            continue
        if has_cap or len(pillars_hit) >= 2:
            project_subdirs.append(top_name)

    return (len(project_subdirs) >= 2, project_subdirs)


def _probe_pdf(path: Path, caps: dict[str, Any]) -> dict[str, Any]:
    if caps.get("pypdfium2"):
        try:
            import pypdfium2 as pdfium  # type: ignore

            doc = pdfium.PdfDocument(str(path))
            try:
                page_count = len(doc)
                low_text_pages: list[int] = []
                for idx in range(page_count):
                    page = doc[idx]
                    textpage = page.get_textpage()
                    try:
                        txt = textpage.get_text_range() or ""
                    finally:
                        textpage.close()
                        page.close()
                    non_ws = len(re.sub(r"\s+", "", txt))
                    if non_ws < 30:
                        low_text_pages.append(idx + 1)
                return {
                    "status": "readable",
                    "page_count": page_count,
                    "low_text_pages": low_text_pages,
                    "read_pages": [],
                    "unread_low_text_pages": list(low_text_pages),
                }
            finally:
                doc.close()
        except Exception as exc:
            return {"status": "unread_error", "notes": "pypdfium2_error:%s" % type(exc).__name__}

    if caps.get("pdftotext"):
        try:
            res = subprocess.run(
                ["pdftotext", str(path), "-"],
                capture_output=True,
                timeout=30,
                check=False,
            )
            if res.returncode == 0:
                raw = res.stdout.decode("utf-8", errors="replace")
                pages = raw.split("\f")
                if pages and pages[-1] == "":
                    pages = pages[:-1]
                low = [i + 1 for i, p in enumerate(pages) if len(re.sub(r"\s+", "", p)) < 30]
                return {
                    "status": "readable",
                    "page_count": len(pages),
                    "low_text_pages": low,
                    "read_pages": [],
                    "unread_low_text_pages": list(low),
                }
        except Exception as exc:
            return {"status": "unread_error", "notes": "pdftotext_error:%s" % type(exc).__name__}

    return {"status": "unread_no_converter", "notes": "no_pdf_reader"}


def _probe_xlsx(path: Path, caps: dict[str, Any]) -> dict[str, Any]:
    if not caps.get("openpyxl"):
        return {"status": "unread_no_converter", "notes": "openpyxl_unavailable"}
    try:
        import openpyxl  # type: ignore

        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
        try:
            sheets = list(wb.sheetnames)
        finally:
            wb.close()
        return {"status": "readable", "sheet_names": sheets}
    except Exception as exc:
        return {"status": "unread_error", "notes": "openpyxl_error:%s" % type(exc).__name__}


def _probe_xls(path: Path, caps: dict[str, Any]) -> dict[str, Any]:
    if not caps.get("xlrd"):
        return {"status": "unread_no_converter", "notes": "xlrd_unavailable"}
    try:
        import xlrd  # type: ignore

        wb = xlrd.open_workbook(str(path), on_demand=True)
        try:
            sheets = list(wb.sheet_names())
        finally:
            wb.release_resources()
        return {"status": "readable", "sheet_names": sheets}
    except Exception as exc:
        return {"status": "unread_error", "notes": "xlrd_error:%s" % type(exc).__name__}


def _probe_docx(path: Path, caps: dict[str, Any]) -> dict[str, Any]:
    if not caps.get("docx"):
        return {"status": "unread_no_converter", "notes": "python_docx_unavailable"}
    try:
        import docx  # type: ignore

        d = docx.Document(str(path))
        return {"status": "readable", "paragraph_count": len(d.paragraphs), "table_count": len(d.tables)}
    except Exception as exc:
        return {"status": "unread_error", "notes": "docx_error:%s" % type(exc).__name__}


def _probe_pptx(path: Path) -> dict[str, Any]:
    try:
        with zipfile.ZipFile(str(path), "r") as zf:
            slides = [
                n for n in zf.namelist()
                if re.match(r"^ppt/slides/slide\d+\.xml$", n)
            ]
        return {"status": "readable", "slide_count": len(slides)}
    except Exception as exc:
        return {"status": "unread_error", "notes": "pptx_error:%s" % type(exc).__name__}


def _probe_file(
    path: Path,
    rel_path: str,
    caps: dict[str, Any],
    shared: bool = False,
    shared_with: list[str] | None = None,
) -> dict[str, Any]:
    ext = path.suffix.lower()
    stat = path.stat()
    entry: dict[str, Any] = {
        "source_file": rel_path,
        "file_name": path.name,
        "ext": ext,
        "size_bytes": stat.st_size,
        "sha256": _sha256_file(path),
        "provenance": classify_provenance(path.name),
        "shared": shared,
        "shared_with": list(shared_with or []),
    }

    if ext == ".pdf":
        info = _probe_pdf(path, caps)
    elif ext in {".xlsx", ".xlsm"}:
        info = _probe_xlsx(path, caps)
    elif ext == ".xls":
        info = _probe_xls(path, caps)
    elif ext == ".docx":
        info = _probe_docx(path, caps)
    elif ext == ".pptx":
        info = _probe_pptx(path)
    elif ext in {".doc", ".rtf"}:
        info = {"status": "readable" if caps.get("textutil") else "unread_no_converter"}
        if info["status"] != "readable":
            info["notes"] = "textutil_unavailable"
    elif ext in TEXT_EXTS:
        info = {"status": "readable"}
    elif ext in IMAGE_EXTS:
        info = {
            "status": "readable" if caps.get("ocr") else "unread_no_converter",
            "media_type": "image",
        }
        if info["status"] != "readable":
            info["notes"] = "ocr_unavailable"
    elif ext in {".wps", ".et", ".dps"}:
        info = {"status": "unread_no_converter", "notes": "wps_office_binary_no_converter"}
    else:
        info = {"status": "unread_no_converter", "notes": "unsupported_extension:%s" % (ext or "none")}

    entry.update(info)
    return entry


def _compute_coverage(files: list[dict[str, Any]]) -> dict[str, Any]:
    total_files = len(files)
    readable_files = sum(1 for f in files if f.get("status") == "readable")
    unread_files = total_files - readable_files
    total_pdf_pages = sum(int(f.get("page_count", 0)) for f in files if f.get("ext") == ".pdf")
    read_pages = sum(len(f.get("read_pages", [])) for f in files if f.get("ext") == ".pdf")
    low_text_pages_total = sum(len(f.get("low_text_pages", [])) for f in files if f.get("ext") == ".pdf")
    read_by_sha: dict[str, set[int]] = defaultdict(set)
    for f in files:
        if f.get("ext") == ".pdf" and f.get("sha256"):
            read_by_sha[str(f["sha256"])].update(f.get("read_pages", []))
    unread_list: list[dict[str, Any]] = []
    unread_count = 0
    counted_hashes: set[str] = set()
    for f in files:
        if f.get("ext") != ".pdf":
            continue
        fname = Path(str(f.get("source_file", ""))).name
        sha = str(f.get("sha256") or "")
        is_hidden = _is_ignored_file(fname)
        is_rep = (not is_hidden) and (not f.get("duplicate_of_counted")) and (not sha or sha not in counted_hashes)
        if sha and not is_hidden and not f.get("duplicate_of_counted"):
            counted_hashes.add(sha)
        rem = [p for p in f.get("unread_low_text_pages", []) if not sha or p not in read_by_sha.get(sha, set())]
        if not rem:
            continue
        item: dict[str, Any] = {"source_file": f["source_file"], "pages": list(rem)}
        if is_rep:
            unread_count += len(rem)
        else:
            item["duplicate_of_counted"] = True
        unread_list.append(item)
    return {
        "total_files": total_files,
        "readable_files": readable_files,
        "unread_files": unread_files,
        "total_pdf_pages": total_pdf_pages,
        "read_pages": read_pages,
        "low_text_pages_total": low_text_pages_total,
        "unread_low_text_pages_count": unread_count,
        "unread_low_text_pages": unread_list,
    }


def _visual_page_budget(mode: str, caps: dict[str, Any]) -> int:
    if caps.get("ocr"):
        return 0
    return {"quick_takeaway": 40, "standard": 150, "deep": 0, "intake": 40}.get(mode, 150)


def _render_manifest_summary(manifest: dict[str, Any]) -> str:
    scope = manifest["scope"]
    run = manifest["run"]
    cov = run["coverage"]
    caps = manifest["capabilities"]
    files = manifest["files"]
    archives = manifest["archives"]
    dups = manifest["duplicate_groups"]

    lines: list[str] = [
        "# 文件清单摘要 (manifest_summary)",
        "",
        "- 扫描范围: `%s` | base: `%s` | 模式: `%s`" % (scope["kind"], scope["base"], run["mode"]),
    ]
    if scope.get("subproject"):
        lines.append("- 子项目: `%s`" % scope["subproject"])
    if run.get("skipped_reason"):
        lines.append("- 跳过原因: `%s`" % run["skipped_reason"])
    budget = run.get("visual_page_budget", 0)
    budget_str = "不限" if budget == 0 else "%d 页" % budget
    lines.extend([
        "- 覆盖统计: 文件 %d（可读 %d / 未读 %d）| PDF总页数 %d | 低文本扫描页 %d（未读 %d）"
        % (
            cov["total_files"],
            cov["readable_files"],
            cov["unread_files"],
            cov["total_pdf_pages"],
            cov["low_text_pages_total"],
            cov["unread_low_text_pages_count"],
        ),
        "- OCR能力: `ocr=%s` (`vision_ocr=%s`, `rapidocr=%s`) | 视觉预算: %s"
        % (caps.get("ocr"), caps.get("vision_ocr"), caps.get("rapidocr"), budget_str),
    ])

    if manifest.get("multi_project_detected"):
        subs = manifest.get("subprojects", [])
        lines.append("- [多项目提示] 检测到 %d 个独立子项目: %s（可用 `--subproject <名称>` 聚焦单项目）" % (len(subs), ", ".join(subs)))

    if dups:
        dup_desc = "; ".join(" & ".join(g["files"]) for g in dups[:5])
        if len(dups) > 5:
            dup_desc += " 等%d组" % len(dups)
        lines.append("- [重复文件] %s" % dup_desc)

    if archives:
        arch_desc = ", ".join(a["source_file"] for a in archives[:6])
        if len(archives) > 6:
            arch_desc += " 等%d个" % len(archives)
        lines.append("- [未解压压缩包] %s" % arch_desc)

    prior = [f["source_file"] for f in files if f.get("provenance") == "prior_derived"]
    if prior:
        lines.append("- [历史派生材料 prior_derived] %s" % ", ".join(prior[:6]))

    unread = [f["source_file"] + "(%s)" % f.get("status") for f in files if f.get("status") != "readable"]
    if unread:
        lines.append("- [未读/无转换器] %s" % ", ".join(unread[:8]))

    lines.append("")
    lines.append("## 目录分组清单")

    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for f in files:
        parent = str(Path(f["source_file"]).parent)
        grouped["." if parent in ("", ".") else parent].append(f)

    max_lines = 150
    dir_keys = sorted(grouped.keys())
    for idx_d, dname in enumerate(dir_keys):
        if len(lines) >= max_lines - 2:
            rem_dirs = len(dir_keys) - idx_d
            lines.append("- ... 其余 %d 个目录详见 `file_manifest.json`" % rem_dirs)
            break
        lines.append("### %s (%d)" % (dname, len(grouped[dname])))
        dir_files = grouped[dname]
        # Prioritize flagged files (unread, prior_derived, low_text, shared) when compacting
        budget_remaining = max_lines - len(lines) - (len(dir_keys) - idx_d)
        for idx_f, f in enumerate(dir_files):
            if len(lines) >= max_lines - 1 or (budget_remaining <= 1 and idx_f < len(dir_files) - 1):
                rem = len(dir_files) - idx_f
                lines.append("- ... 同目录其余 %d 个文件详见 `file_manifest.json`" % rem)
                break
            tags: list[str] = []
            if f.get("shared"):
                tags.append("shared")
            if f.get("provenance") == "prior_derived":
                tags.append("prior_derived")
            if f.get("status") != "readable":
                tags.append(str(f.get("status")))
            if f.get("ext") == ".pdf":
                pc = f.get("page_count", 0)
                ltp = f.get("low_text_pages", [])
                info_s = "%dp" % pc
                if ltp:
                    info_s += ", 扫描%s" % compress_page_ranges(ltp)
                tags.append(info_s)
            elif f.get("sheet_names"):
                tags.append("%d表" % len(f["sheet_names"]))
            tag_str = (" [%s]" % "; ".join(tags)) if tags else ""
            lines.append("- `%s`%s" % (f["file_name"], tag_str))
            budget_remaining -= 1

    return "\n".join(lines[:max_lines]) + "\n"


def _resolve_subproject(root: Path, requested: str, all_files: list[Path]) -> str:
    top_dirs = sorted(
        {f.relative_to(root).parts[0] for f in all_files if len(f.relative_to(root).parts) >= 2}
    )
    if requested in top_dirs:
        return requested
    matches = [d for d in top_dirs if requested.lower() in d.lower()]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise ValueError("Subproject %r not found. Available: %s" % (requested, ", ".join(top_dirs)))
    raise ValueError("Subproject %r is ambiguous (%s). Specify exact name." % (requested, ", ".join(matches)))


def run_probe(
    input_path: Path,
    mode: str = "standard",
    subproject: str | None = None,
    out_dir: Path | None = None,
    caps: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], Path]:
    if caps is None:
        caps = _runtime.probe_capabilities()
    if not input_path.exists():
        raise FileNotFoundError("Input path does not exist: %s" % input_path)

    real_input = os.path.realpath(str(input_path))
    real_path = Path(real_input)
    ts = dt.datetime.now().strftime("%Y%m%d-%H%M%S")

    archives: list[dict[str, Any]] = []
    file_records: list[dict[str, Any]] = []
    multi_detected = False
    subprojects: list[str] = []
    skipped_reason: str | None = None

    if real_path.is_file():
        base_dir = real_path.parent
        slug = _sanitize_slug(real_path.stem)
        scope: dict[str, Any] = {
            "kind": "file",
            "input_realpath": real_input,
            "base": str(base_dir),
            "slug": slug,
        }
        skipped_reason = "out_of_scope_single_file"
        ext = real_path.suffix.lower()
        rel = real_path.name
        if ext in ARCHIVE_EXTS:
            archives.append(
                {
                    "source_file": rel,
                    "ext": ext,
                    "size_bytes": real_path.stat().st_size,
                    "sha256": _sha256_file(real_path),
                }
            )
        else:
            file_records.append(_probe_file(real_path, rel, caps))
    else:
        if is_forbidden_directory(real_path):
            raise PermissionError("Refusing to scan public/system directory: %s" % real_input)
        base_dir = real_path
        all_walked = _walk_directory(real_path)
        multi_detected, subprojects = _detect_multi_project(real_path, all_walked)

        if subproject:
            matched_sub = _resolve_subproject(real_path, subproject, all_walked)
            slug = _sanitize_slug(matched_sub)
            scope = {
                "kind": "subproject",
                "subproject": matched_sub,
                "input_realpath": real_input,
                "base": real_input,
                "slug": slug,
            }
            shared_targets = subprojects if subprojects else sorted(
                {f.relative_to(real_path).parts[0] for f in all_walked if len(f.relative_to(real_path).parts) >= 2}
            )
            selected: list[tuple[Path, bool]] = []
            for f in all_walked:
                rel_parts = f.relative_to(real_path).parts
                if len(rel_parts) == 1:
                    selected.append((f, True))
                elif rel_parts[0] == matched_sub:
                    selected.append((f, False))
        else:
            cleaned_name = real_path.name.strip("[]【】").strip()
            if (
                cleaned_name.lower() in _GENERIC_DIR_NAMES
                and real_path.parent != real_path
                and not is_forbidden_directory(real_path.parent)
            ):
                slug = _sanitize_slug(f"{real_path.parent.name}_{cleaned_name}")
            else:
                slug = _sanitize_slug(cleaned_name or real_path.name)
            scope = {
                "kind": "dir",
                "input_realpath": real_input,
                "base": real_input,
                "slug": slug,
            }
            selected = [(f, False) for f in all_walked]

        for fpath, is_shared in selected:
            rel = fpath.relative_to(real_path).as_posix()
            ext = fpath.suffix.lower()
            if ext in ARCHIVE_EXTS:
                archives.append(
                    {
                        "source_file": rel,
                        "ext": ext,
                        "size_bytes": fpath.stat().st_size,
                        "sha256": _sha256_file(fpath),
                    }
                )
            else:
                sw = shared_targets if is_shared else []
                file_records.append(_probe_file(fpath, rel, caps, shared=is_shared, shared_with=sw))

    sha_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for rec in file_records:
        sha_groups[rec["sha256"]].append(rec)
    duplicate_groups = [
        {
            "sha256": digest,
            "size_bytes": grp[0]["size_bytes"],
            "files": [g["source_file"] for g in grp],
        }
        for digest, grp in sorted(sha_groups.items(), key=lambda kv: kv[1][0]["source_file"])
        if len(grp) >= 2
    ]

    coverage = _compute_coverage(file_records)
    manifest: dict[str, Any] = {
        "schema_version": "lps_manifest.v3",
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "scope": scope,
        "capabilities": caps,
        "multi_project_detected": multi_detected,
        "subprojects": subprojects,
        "archives": archives,
        "duplicate_groups": duplicate_groups,
        "files": file_records,
        "run": {
            "mode": mode,
            "planned_modules": list(_MODE_PLANNED_MODULES.get(mode, _MODE_PLANNED_MODULES["standard"])),
            "executed_modules": {},
            "skipped_reason": skipped_reason,
            "visual_page_budget": _visual_page_budget(mode, caps),
            "coverage": coverage,
        },
    }

    target_dir = out_dir if out_dir is not None else (base_dir / "_takeaway" / ("%s-%s" % (slug, ts)))
    target_dir.mkdir(parents=True, exist_ok=True)
    _write_json_atomic(target_dir / "file_manifest.json", manifest)
    summary_text = _render_manifest_summary(manifest)
    (target_dir / "manifest_summary.md").write_text(summary_text, encoding="utf-8")
    return manifest, target_dir


def _write_json_atomic(path: Path, data: Any) -> None:
    tmp = path.with_name(path.name + ".tmp.%d" % os.getpid())
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(str(tmp), str(path))


def read_document(
    file_path: Path,
    pages_spec: str | None = None,
    sheet: str | None = None,
    max_chars: int | None = None,
    caps: dict[str, Any] | None = None,
) -> str:
    if caps is None:
        caps = _runtime.probe_capabilities()
    if not file_path.is_file():
        raise FileNotFoundError("File not found: %s" % file_path)
    ext = file_path.suffix.lower()
    chunks: list[str] = []

    if ext == ".pdf":
        if caps.get("pypdfium2"):
            import pypdfium2 as pdfium  # type: ignore

            doc = pdfium.PdfDocument(str(file_path))
            try:
                total = len(doc)
                wanted = parse_page_spec(pages_spec, max_page=total)
                for p in wanted:
                    page = doc[p - 1]
                    tp = page.get_textpage()
                    try:
                        txt = tp.get_text_range() or ""
                    finally:
                        tp.close()
                        page.close()
                    chunks.append("--- [Page %d] ---\n%s" % (p, txt.strip()))
            finally:
                doc.close()
        elif caps.get("pdftotext"):
            res = subprocess.run(["pdftotext", str(file_path), "-"], capture_output=True, timeout=60, check=True)
            raw_pages = res.stdout.decode("utf-8", errors="replace").split("\f")
            if raw_pages and raw_pages[-1] == "":
                raw_pages = raw_pages[:-1]
            wanted = parse_page_spec(pages_spec, max_page=len(raw_pages))
            for p in wanted:
                chunks.append("--- [Page %d] ---\n%s" % (p, raw_pages[p - 1].strip()))
        else:
            raise RuntimeError("No PDF text extractor available")

    elif ext == ".docx":
        if not caps.get("docx"):
            raise RuntimeError("python-docx unavailable")
        import docx  # type: ignore

        d = docx.Document(str(file_path))
        parts: list[str] = [p.text for p in d.paragraphs if p.text.strip()]
        for tbl in d.tables:
            for row in tbl.rows:
                vals = [c.text.strip().replace("\n", " ") for c in row.cells]
                if any(vals):
                    parts.append(" | ".join(vals))
        chunks.append("--- [Page 1] ---\n" + "\n".join(parts))

    elif ext in {".doc", ".rtf"}:
        if not caps.get("textutil"):
            raise RuntimeError("textutil unavailable")
        res = subprocess.run(
            ["textutil", "-convert", "txt", "-stdout", str(file_path)],
            capture_output=True,
            timeout=60,
            check=True,
        )
        chunks.append("--- [Page 1] ---\n" + res.stdout.decode("utf-8", errors="replace").strip())

    elif ext == ".pptx":
        with zipfile.ZipFile(str(file_path), "r") as zf:
            slides = sorted(
                (
                    n
                    for n in zf.namelist()
                    if re.match(r"^ppt/slides/slide(\d+)\.xml$", n)
                ),
                key=lambda s: int(re.search(r"slide(\d+)\.xml$", s).group(1)),  # type: ignore[union-attr]
            )
            wanted = parse_page_spec(pages_spec, max_page=len(slides))
            for p in wanted:
                root_xml = ET.fromstring(zf.read(slides[p - 1]))
                texts = [el.text for el in root_xml.iter() if el.tag.endswith("}t") and el.text]
                chunks.append("--- [Page %d] ---\n%s" % (p, "\n".join(texts)))

    elif ext in {".xlsx", ".xlsm"}:
        if not caps.get("openpyxl"):
            raise RuntimeError("openpyxl unavailable")
        import openpyxl  # type: ignore

        wb = openpyxl.load_workbook(str(file_path), read_only=True, data_only=True)
        try:
            names = [sheet] if (sheet and sheet in wb.sheetnames) else list(wb.sheetnames)
            wanted = parse_page_spec(pages_spec, max_page=len(names))
            for p in wanted:
                sname = names[p - 1]
                ws = wb[sname]
                rows_txt: list[str] = []
                for row in ws.iter_rows(values_only=True):
                    vals = ["" if v is None else str(v) for v in row]
                    if any(v != "" for v in vals):
                        rows_txt.append(" | ".join(vals))
                chunks.append("--- [Page %d] Sheet: %s ---\n%s" % (p, sname, "\n".join(rows_txt)))
        finally:
            wb.close()

    elif ext == ".xls":
        if not caps.get("xlrd"):
            raise RuntimeError("xlrd unavailable")
        import xlrd  # type: ignore

        wb = xlrd.open_workbook(str(file_path))
        try:
            names = [sheet] if (sheet and sheet in wb.sheet_names()) else list(wb.sheet_names())
            wanted = parse_page_spec(pages_spec, max_page=len(names))
            for p in wanted:
                sname = names[p - 1]
                sh = wb.sheet_by_name(sname)
                rows_txt = []
                for r in range(sh.nrows):
                    vals = [str(sh.cell_value(r, c)) for c in range(sh.ncols)]
                    if any(v != "" for v in vals):
                        rows_txt.append(" | ".join(vals))
                chunks.append("--- [Page %d] Sheet: %s ---\n%s" % (p, sname, "\n".join(rows_txt)))
        finally:
            wb.release_resources()

    elif ext in TEXT_EXTS:
        raw = file_path.read_bytes()
        for enc in ("utf-8", "utf-8-sig", "gb18030", "latin-1"):
            try:
                txt = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        else:
            txt = raw.decode("utf-8", errors="replace")
        chunks.append("--- [Page 1] ---\n" + txt.strip())
    else:
        raise RuntimeError("Unsupported readable extension: %s" % ext)

    out = "\n\n".join(chunks)
    if max_chars is not None and max_chars > 0 and len(out) > max_chars:
        out = out[:max_chars] + "\n...[truncated]"
    return out


def render_document(
    file_path: Path,
    out_dir: Path,
    pages_spec: str | None = None,
    dpi: int = 180,
    caps: dict[str, Any] | None = None,
) -> list[str]:
    if caps is None:
        caps = _runtime.probe_capabilities()
    if not file_path.is_file():
        raise FileNotFoundError("File not found: %s" % file_path)
    out_dir.mkdir(parents=True, exist_ok=True)
    ext = file_path.suffix.lower()
    rendered: list[str] = []

    if ext == ".pdf":
        if caps.get("pypdfium2"):
            import pypdfium2 as pdfium  # type: ignore

            doc = pdfium.PdfDocument(str(file_path))
            try:
                wanted = parse_page_spec(pages_spec, max_page=len(doc))
                scale = float(dpi) / 72.0
                for p in wanted:
                    page = doc[p - 1]
                    bmp = page.render(scale=scale)
                    pil_img = bmp.to_pil()
                    out_png = out_dir / ("%s_p%04d.png" % (file_path.stem, p))
                    pil_img.save(str(out_png))
                    rendered.append(str(out_png))
                    page.close()
            finally:
                doc.close()
            return rendered

        if caps.get("pdftoppm"):
            wanted = parse_page_spec(pages_spec, max_page=None)
            if not wanted:
                prefix = str(out_dir / file_path.stem)
                subprocess.run(
                    ["pdftoppm", "-png", "-r", str(dpi), str(file_path), prefix],
                    capture_output=True,
                    timeout=120,
                    check=True,
                )
                return sorted(str(p) for p in out_dir.glob(file_path.stem + "-*.png"))
            for p in wanted:
                prefix = str(out_dir / ("%s_p%04d" % (file_path.stem, p)))
                subprocess.run(
                    ["pdftoppm", "-png", "-r", str(dpi), "-f", str(p), "-l", str(p), str(file_path), prefix],
                    capture_output=True,
                    timeout=60,
                    check=True,
                )
                rendered.extend(sorted(str(x) for x in out_dir.glob("%s_p%04d*.png" % (file_path.stem, p))))
            return rendered
        raise RuntimeError("No PDF renderer available")

    if ext in {".wps", ".et", ".docx", ".doc"} and caps.get("qlmanage"):
        subprocess.run(
            ["qlmanage", "-t", "-s", "1600", "-o", str(out_dir), str(file_path)],
            capture_output=True,
            timeout=60,
            check=True,
        )
        return sorted(str(x) for x in out_dir.glob(file_path.name + "*.png"))

    raise RuntimeError("Unsupported render extension or missing renderer: %s" % ext)


def _ensure_vision_binary() -> Path:
    swift_src = Path(__file__).resolve().with_name("vision_ocr.swift")
    sha12 = hashlib.sha256(swift_src.read_bytes()).hexdigest()[:12]
    arch = platform.machine() or "arm64"
    cache_dir = _runtime.CACHE_DIR
    cache_dir.mkdir(parents=True, exist_ok=True)
    bin_path = cache_dir / ("vision_ocr-%s-%s" % (sha12, arch))
    if bin_path.exists() and os.access(str(bin_path), os.X_OK):
        return bin_path
    tmp_bin = cache_dir / ("vision_ocr-%s-%s.tmp.%d" % (sha12, arch, os.getpid()))
    res = subprocess.run(
        ["swiftc", "-O", str(swift_src), "-o", str(tmp_bin)],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    if res.returncode != 0:
        if tmp_bin.exists():
            tmp_bin.unlink()
        raise RuntimeError("swiftc compilation failed: %s" % res.stderr.strip())
    os.replace(str(tmp_bin), str(bin_path))
    return bin_path


def _ocr_rapidocr(file_path: Path, pages: list[int], is_image: bool) -> list[dict[str, Any]]:
    import numpy as np  # type: ignore
    from rapidocr_onnxruntime import RapidOCR  # type: ignore

    ocr_engine = RapidOCR()
    results: list[dict[str, Any]] = []
    if is_image:
        from PIL import Image  # type: ignore

        img = np.array(Image.open(str(file_path)).convert("RGB"))
        raw_res, _ = ocr_engine(img)
        lines = []
        for item in raw_res or []:
            bbox, txt, score = item[0], item[1], float(item[2])
            lines.append({"text": txt, "score": score, "bbox": bbox})
        results.append(
            {"page": 1, "text": "\n".join(l["text"] for l in lines), "lines": lines, "error": None}
        )
        return results

    import pypdfium2 as pdfium  # type: ignore

    doc = pdfium.PdfDocument(str(file_path))
    try:
        for p in pages:
            try:
                page = doc[p - 1]
                bmp = page.render(scale=200.0 / 72.0)
                img = np.array(bmp.to_pil().convert("RGB"))
                page.close()
                raw_res, _ = ocr_engine(img)
                lines = []
                for item in raw_res or []:
                    bbox, txt, score = item[0], item[1], float(item[2])
                    lines.append({"text": txt, "score": score, "bbox": bbox})
                results.append(
                    {"page": p, "text": "\n".join(l["text"] for l in lines), "lines": lines, "error": None}
                )
            except Exception as exc:
                results.append({"page": p, "text": "", "lines": [], "error": str(exc)})
    finally:
        doc.close()
    return results


def ocr_document(
    file_path: Path,
    pages_spec: str | None = None,
    batch_size: int = 20,
    timeout: int = 120,
    engine: str = "auto",
    caps: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    if caps is None:
        caps = _runtime.probe_capabilities()
    if not file_path.is_file():
        raise FileNotFoundError("File not found: %s" % file_path)

    ext = file_path.suffix.lower()
    is_image = ext in IMAGE_EXTS
    if ext != ".pdf" and not is_image:
        raise RuntimeError("OCR supports PDF or image files only, got: %s" % ext)

    if is_image:
        pages = [1]
    else:
        total_pages: int | None = None
        if caps.get("pypdfium2"):
            import pypdfium2 as pdfium  # type: ignore

            doc = pdfium.PdfDocument(str(file_path))
            try:
                total_pages = len(doc)
            finally:
                doc.close()
        pages = parse_page_spec(pages_spec, max_page=total_pages)
        if not pages and total_pages is None:
            raise RuntimeError("Specify --pages when pypdfium2 is unavailable to determine PDF page count")

    use_vision = (engine == "vision") or (engine == "auto" and caps.get("vision_ocr"))
    use_rapid = (engine == "rapidocr") or (engine == "auto" and not use_vision and caps.get("rapidocr"))

    if use_vision:
        if not caps.get("vision_ocr"):
            raise RuntimeError("Apple Vision OCR requested but swiftc/darwin is unavailable")
        bin_path = _ensure_vision_binary()
        all_rows: list[dict[str, Any]] = []
        if is_image:
            res = subprocess.run(
                [str(bin_path), str(file_path)],
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )
            for line in res.stdout.splitlines():
                if line.strip():
                    all_rows.append(json.loads(line))
            if not all_rows:
                all_rows.append({"page": 1, "text": "", "lines": [], "error": res.stderr.strip() or "no_output"})
            return all_rows

        for i in range(0, len(pages), max(1, batch_size)):
            batch = pages[i : i + max(1, batch_size)]
            spec_str = ",".join(str(p) for p in batch)
            try:
                res = subprocess.run(
                    [str(bin_path), str(file_path), "--pages", spec_str],
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    check=False,
                )
                batch_rows: list[dict[str, Any]] = []
                for line in res.stdout.splitlines():
                    if line.strip():
                        batch_rows.append(json.loads(line))
                if batch_rows:
                    all_rows.extend(batch_rows)
                else:
                    err = res.stderr.strip() or ("exit_%d" % res.returncode)
                    for p in batch:
                        all_rows.append({"page": p, "text": "", "lines": [], "error": err})
            except subprocess.TimeoutExpired:
                for p in batch:
                    all_rows.append({"page": p, "text": "", "lines": [], "error": "batch_timeout"})
        return all_rows

    if use_rapid:
        if not caps.get("rapidocr"):
            raise RuntimeError("RapidOCR requested but rapidocr_onnxruntime is unavailable")
        return _ocr_rapidocr(file_path, pages, is_image)

    raise RuntimeError("No OCR backend available (neither Vision Swift nor RapidOCR)")


def mark_read(run_dir: Path, rel_file: str, pages_spec: str) -> dict[str, Any]:
    manifest_path = run_dir / "file_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError("file_manifest.json not found in %s" % run_dir)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    norm_target = rel_file.replace("\\", "/").lstrip("./")

    matched: dict[str, Any] | None = None
    for entry in manifest.get("files", []):
        sf = str(entry.get("source_file", "")).replace("\\", "/").lstrip("./")
        if sf == norm_target:
            matched = entry
            break
    if matched is None:
        raise ValueError("File %r not found in manifest" % rel_file)

    max_p = matched.get("page_count")
    pages = parse_page_spec(pages_spec, max_page=max_p if isinstance(max_p, int) and max_p > 0 else None)
    existing_read = set(matched.get("read_pages", []))
    existing_read.update(pages)
    matched["read_pages"] = sorted(existing_read)
    low_pages = matched.get("low_text_pages", [])
    matched["unread_low_text_pages"] = [p for p in low_pages if p not in existing_read]

    manifest["run"]["coverage"] = _compute_coverage(manifest.get("files", []))
    _write_json_atomic(manifest_path, manifest)
    (run_dir / "manifest_summary.md").write_text(_render_manifest_summary(manifest), encoding="utf-8")
    return manifest["run"]["coverage"]


def record_executed_module(run_dir: Path, module_name: str, status: str, reason: str | None = None) -> dict[str, Any]:
    manifest_path = run_dir / "file_manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError("file_manifest.json not found in %s" % run_dir)
    mod = module_name.strip()
    if not mod:
        raise ValueError("module_name cannot be empty")
    if status not in {"ready", "skipped", "failed", "partial"}:
        raise ValueError("Invalid module status: %s" % status)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    exec_mods = manifest.setdefault("run", {}).get("executed_modules")
    if not isinstance(exec_mods, dict):
        exec_mods = {}
        manifest["run"]["executed_modules"] = exec_mods
    entry: dict[str, Any] = {"status": status, "updated_at": dt.datetime.now(dt.timezone.utc).isoformat()}
    if reason:
        entry["reason"] = reason
    exec_mods[mod] = entry
    _write_json_atomic(manifest_path, manifest)
    if all(k in manifest for k in ("scope", "capabilities", "files", "archives", "duplicate_groups")):
        (run_dir / "manifest_summary.md").write_text(_render_manifest_summary(manifest), encoding="utf-8")
    return exec_mods


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Deterministic document I/O tool for lease-project-scan v3")
    parser.add_argument("--no-reexec", action="store_true", help="Disable Python interpreter re-exec")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("check-env", help="Probe and print runtime capabilities JSON")

    p_probe = sub.add_parser("probe", help="Walk and probe project files")
    p_probe.add_argument("--input", required=True, help="Project directory or single file path")
    p_probe.add_argument("--mode", default="standard", choices=["intake", "quick_takeaway", "standard", "deep"], help="Run mode")
    p_probe.add_argument("--subproject", default=None, help="Target subproject folder name")
    p_probe.add_argument("--out", "--out-dir", dest="out", default=None, help="Override output directory")

    p_read = sub.add_parser("read", help="Extract text from a document with [Page N] markers")
    p_read.add_argument("file", help="Path to document")
    p_read.add_argument("--pages", default=None, help="1-indexed page ranges, e.g. 1-5,8")
    p_read.add_argument("--sheet", default=None, help="Excel sheet name")
    p_read.add_argument("--max-chars", type=int, default=None, help="Truncate output at N chars")

    p_render = sub.add_parser("render", help="Render PDF pages (or QuickLook docs) to PNG")
    p_render.add_argument("file", help="Path to PDF or document")
    p_render.add_argument("--pages", default=None, help="1-indexed page ranges")
    p_render.add_argument("--dpi", type=int, default=180, help="Render DPI (default 180)")
    p_render.add_argument("--out-dir", required=True, help="Output directory for PNGs (recommended: <run_dir>/_work/visual_check/)")

    p_ocr = sub.add_parser("ocr", help="Run OCR on PDF pages or image, outputting JSONL")
    p_ocr.add_argument("file", help="Path to PDF or image")
    p_ocr.add_argument("--pages", default=None, help="1-indexed page ranges")
    p_ocr.add_argument("--batch-size", type=int, default=20, help="Pages per Swift batch")
    p_ocr.add_argument("--timeout", type=int, default=120, help="Per-batch timeout in seconds")
    p_ocr.add_argument("--engine", default="auto", choices=["auto", "vision", "rapidocr"], help="OCR backend")

    p_mark = sub.add_parser("mark-read", help="Mark pages as read in file_manifest.json")
    p_mark.add_argument("--run", required=True, help="Run output directory")
    p_mark.add_argument("--file", required=True, help="Relative source_file path")
    p_mark.add_argument("--pages", required=True, help="1-indexed page ranges or 'all'")

    p_rec = sub.add_parser("record-module", help="Record executed module status in file_manifest.json")
    p_rec.add_argument("--run", required=True, help="Run output directory")
    p_rec.add_argument("--module", required=True, help="Module name")
    p_rec.add_argument("--status", required=True, choices=["ready", "skipped", "failed"], help="Module status")
    p_rec.add_argument("--reason", default=None, help="Optional status reason")
    return parser


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if "--no-reexec" in raw_argv:
        os.environ["LPS_NO_REEXEC"] = "1"
        raw_argv = [a for a in raw_argv if a != "--no-reexec"]
    caps = _runtime.ensure_runtime(("openpyxl", "pypdfium2"))

    parser = _build_parser()
    args = parser.parse_args(raw_argv)

    try:
        if args.command == "check-env":
            print(json.dumps(caps, ensure_ascii=False, indent=2))
            return 0
        if args.command == "probe":
            out_dir = Path(args.out).expanduser() if args.out else None
            manifest, target_dir = run_probe(
                Path(args.input).expanduser(),
                mode=args.mode,
                subproject=args.subproject,
                out_dir=out_dir,
                caps=caps,
            )
            print(
                json.dumps(
                    {
                        "out_dir": str(target_dir),
                        "manifest_path": str(target_dir / "file_manifest.json"),
                        "summary_path": str(target_dir / "manifest_summary.md"),
                        "scope": manifest["scope"],
                        "multi_project_detected": manifest["multi_project_detected"],
                        "subprojects": manifest["subprojects"],
                        "coverage": manifest["run"]["coverage"],
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
            return 0
        if args.command == "read":
            print(
                read_document(
                    Path(args.file).expanduser(),
                    pages_spec=args.pages,
                    sheet=args.sheet,
                    max_chars=args.max_chars,
                    caps=caps,
                )
            )
            return 0
        if args.command == "render":
            paths = render_document(
                Path(args.file).expanduser(),
                Path(args.out_dir).expanduser(),
                pages_spec=args.pages,
                dpi=args.dpi,
                caps=caps,
            )
            print(json.dumps({"rendered": paths}, ensure_ascii=False, indent=2))
            return 0
        if args.command == "ocr":
            rows = ocr_document(
                Path(args.file).expanduser(),
                pages_spec=args.pages,
                batch_size=args.batch_size,
                timeout=args.timeout,
                engine=args.engine,
                caps=caps,
            )
            for row in rows:
                print(json.dumps(row, ensure_ascii=False))
            return 0
        if args.command == "mark-read":
            cov = mark_read(Path(args.run).expanduser(), args.file, args.pages)
            print(json.dumps({"coverage": cov}, ensure_ascii=False, indent=2))
            return 0
        if args.command == "record-module":
            mods = record_executed_module(
                Path(args.run).expanduser(), args.module, args.status, reason=args.reason
            )
            print(json.dumps({"executed_modules": mods}, ensure_ascii=False, indent=2))
            return 0
    except PermissionError as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2
    except (FileNotFoundError, ValueError, RuntimeError) as exc:
        print("ERROR: %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
