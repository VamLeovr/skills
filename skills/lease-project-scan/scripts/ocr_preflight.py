#!/usr/bin/env python3
import argparse
import csv
import hashlib
import json
import re
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_REGISTRY = Path("/Users/vamlevord/.codex/ocr/ocr_capability_registry.json")

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".heic", ".bmp", ".gif"}
MIXED_EXTENSIONS = {".wps", ".doc", ".docx", ".pdf", *IMAGE_EXTENSIONS}

READ_MATRIX_HEADER = [
    "file_id",
    "file_name",
    "path",
    "critical_doc_class",
    "text_layer_status",
    "page_image_status",
    "embedded_image_count",
    "page_count",
    "mixed_layer_suspicion",
    "read_completeness",
    "critical_fields_expected",
    "critical_fields_found",
    "critical_fields_missing",
    "negative_claim_guard",
    "required_by_modules",
    "report_permission",
    "notes",
]

PAGE_EVIDENCE_HEADER = [
    "page_evidence_id",
    "file_id",
    "file_name",
    "page_no",
    "layer_type",
    "extraction_method",
    "locator_text",
    "ocr_text_excerpt",
    "detected_entities",
    "critical_fields_found",
    "confidence",
    "producer",
]

CLASS_RULES = [
    (
        "grid_access_opinion",
        ["接入系统方案", "接入批复", "接入意见", "接入", "电网", "一次接线图", "升压站", "送出", "外送", "汇集站"],
        ["接入点", "升压站", "送出线路", "电压等级", "容量"],
    ),
    (
        "credit_report",
        ["征信", "信用报告"],
        ["主体", "报告日期", "债务余额", "或有负债", "逾期"],
    ),
    (
        "contract",
        ["合同", "协议", "运营", "EPC", "租赁", "担保"],
        ["合同主体", "金额", "期限", "费用", "扣减", "兜底"],
    ),
    (
        "model",
        ["可研", "测算", "收益", "模型"],
        ["收益项", "金额", "公式", "引用期间"],
    ),
    (
        "certificate_bundle",
        ["不动产", "产权", "土地证", "证照", "营业执照", "许可证"],
        ["权利人", "坐落", "用途", "面积", "期限"],
    ),
    (
        "compliance_pack",
        [
            "合规", "纳规", "入库", "建设计划", "建设依据", "备案", "复函",
            "自然资源", "用地预审", "选址意见", "土地预审", "核准批复",
            "核准", "消防", "环评", "安评", "水保", "水土保持", "防洪",
            "压覆矿", "社会稳定", "文物核查", "武装部", "交通局", "农业农村局",
            "文旅局", "开发建设通知",
        ],
        ["文件名称", "发文主体", "时间", "项目名称"],
    ),
]

FIELD_PATTERNS = {
    "接入批复文号": [r"晋电发展〔\d{4}〕\d+号", r"[国晋].{0,8}〔\d{4}〕\d+号"],
    "升压站": [r"[\u4e00-\u9fa5A-Za-z0-9]+升压站"],
    "送出线路": [r"[\u4e00-\u9fa5A-Za-z0-9~～\-—]+(?:kV|KV|千伏)线路"],
    "接入点": [r"接入[\u4e00-\u9fa5A-Za-z0-9]+(?:站|变|升压站)"],
    "电压等级": [r"\d{2,3}\s*(?:kV|KV|千伏)"],
    "容量": [r"\d+(?:\.\d+)?\s*(?:MW|兆瓦|MWh|兆瓦时)"],
    "权利人": [r"权利人[为：:\s]*[\u4e00-\u9fa5A-Za-z0-9（）()]+", r"权利人为[\u4e00-\u9fa5A-Za-z0-9（）()]+"],
    "坐落": [r"坐落[于：:\s]*[\u4e00-\u9fa5A-Za-z0-9（）()]+", r"坐落于[\u4e00-\u9fa5A-Za-z0-9（）()]+"],
    "用途": [r"用途[为：:\s]*[\u4e00-\u9fa5A-Za-z0-9（）()]+"],
    "面积": [r"\d+(?:\.\d+)?\s*(?:平方米|㎡|亩)"],
    "期限": [r"(?:期限|使用期限|终止日期)[为：:\s]*[0-9年月日至\-—]+"],
}

MIXED_HINTS = ["详见附件", "见附图", "如下图", "扫描件", "盖章", "附件页", "取得批复", "已取得意见"]

ROUTE_MATRIX = {
    ("wps_mixed_layer", "grid_access_opinion"): (
        "quicklook_render_plus_apple_vision",
        ["document_vision", "model_vision"],
    ),
    ("wps_mixed_layer", "contract"): (
        "quicklook_render_plus_apple_vision",
        ["document_vision", "model_vision"],
    ),
    ("clear_certificate_image", "certificate_bundle"): (
        "apple_vision",
        ["document_vision", "model_vision"],
    ),
    ("clear_certificate_image", "compliance_pack"): (
        "apple_vision",
        ["document_vision", "model_vision"],
    ),
    ("scanned_credit_report", "credit_report"): (
        "apple_vision",
        ["document_vision", "model_vision"],
    ),
    ("long_text_pdf_with_gaps", "model"): (
        "text_layer_parser",
        ["targeted_render_ocr", "document_vision"],
    ),
}

DOC_ROLE_RANK = {
    "grid_access_opinion": 1,
    "compliance_pack": 2,
    "certificate_bundle": 3,
    "contract": 4,
    "credit_report": 5,
    "model": 6,
    "ordinary": 99,
}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_probe_text(path: Path, max_bytes: int = 262_144) -> tuple[str, str]:
    try:
        raw = path.read_bytes()[:max_bytes]
    except OSError:
        return "", "failed"
    if not raw:
        return "", "empty"
    text = sanitize_text(raw.decode("utf-8", errors="ignore"))
    if text.strip():
        return text, "succeeded"
    latin = sanitize_text(raw.decode("latin-1", errors="ignore"))
    return latin, "partial" if latin.strip() else "empty"


def sanitize_text(value: str) -> str:
    return str(value).replace("\x00", " ")


def estimate_page_count(path: Path, text: str) -> int:
    suffix = path.suffix.lower()
    if suffix in IMAGE_EXTENSIONS:
        return 1
    if suffix == ".pdf":
        count = len(re.findall(rb"/Type\s*/Page\b", path.read_bytes()[:2_000_000])) if path.exists() else 0
        return max(1, count)
    if "\f" in text:
        return max(1, text.count("\f") + 1)
    return 1


def classify_file(path: Path, text: str) -> tuple[str, list[str]]:
    haystack = f"{path.name} {' '.join(path.parts)} {text[:2000]}"
    for doc_class, keywords, expected in CLASS_RULES:
        if any(keyword in haystack for keyword in keywords):
            return doc_class, expected
    return "ordinary", []


def detect_fields(text: str) -> tuple[list[str], list[str]]:
    found_fields = []
    entities = []
    for field, patterns in FIELD_PATTERNS.items():
        for pattern in patterns:
            matches = re.findall(pattern, text)
            if matches:
                found_fields.append(field)
                entities.extend(matches[:5])
                break
    return sorted(set(found_fields)), sorted(set(entities))


def missing_fields(expected: list[str], found: list[str]) -> list[str]:
    missing = []
    aliases = {
        "升压站": {"升压站"},
        "送出线路": {"送出线路"},
        "接入点": {"接入点"},
        "电压等级": {"电压等级"},
        "容量": {"容量"},
        "权利人": {"权利人"},
        "坐落": {"坐落"},
        "用途": {"用途"},
        "面积": {"面积"},
        "期限": {"期限"},
    }
    found_set = set(found)
    for field in expected:
        if field in aliases:
            if not aliases[field] & found_set:
                missing.append(field)
        elif field not in found_set:
            missing.append(field)
    return missing


def has_mixed_suspicion(path: Path, doc_class: str, text: str, missing: list[str]) -> bool:
    suffix = path.suffix.lower()
    if suffix in MIXED_EXTENSIONS and doc_class != "ordinary":
        return True
    if any(hint in text for hint in MIXED_HINTS):
        return True
    if doc_class != "ordinary" and missing:
        return True
    return False


def page_status_and_completeness(mixed: bool, found: list[str], missing: list[str]) -> tuple[str, str, bool]:
    if not mixed:
        return "not_required", "complete", False
    if missing:
        return "pending", "partial", True
    return "pending", "page_vision_ready", True


def load_or_degraded_registry(path: Path) -> tuple[dict, str]:
    if path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8")), "fresh"
        except json.JSONDecodeError:
            pass
    now = utc_now()
    return {
        "registry_schema_version": 1,
        "registry_cache_status": "missing",
        "created_at": now,
        "last_full_healthcheck_at": "",
        "freshness_ttl_days": 30,
        "warning_after_days": 7,
        "quick_probe": {"attempted": True, "duration_seconds": 0, "status": "missing_registry", "checked_routes": []},
        "project_preflight_budget_seconds": {"quick_takeaway": 60, "standard_min": 120, "standard_max": 180, "deep": 300},
        "routes": {},
    }, "missing"


def quick_probe(registry: dict) -> dict:
    checked = []
    degraded = []
    for name, route in registry.get("routes", {}).items():
        entry = route.get("command_or_entrypoint", "")
        if entry.startswith("/") and not Path(entry).exists():
            degraded.append(name)
        checked.append(name)
    return {
        "attempted": True,
        "duration_seconds": 0,
        "status": "route_degraded" if degraded else "passed",
        "checked_routes": checked,
        "degraded_routes": degraded,
    }


def json_dumps(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def source_hash_for(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths, key=lambda item: str(item)):
        digest.update(str(path).encode("utf-8"))
        if path.exists() and path.is_file():
            digest.update(sha256_file(path).encode("utf-8"))
    return "sha256:" + digest.hexdigest()


def required_modules_for(doc_class: str) -> list[str]:
    return {
        "grid_access_opinion": ["grid_access"],
        "compliance_pack": ["feasibility"],
        "certificate_bundle": ["feasibility"],
        "credit_report": ["credit"],
        "contract": ["operator"],
        "model": ["feasibility"],
    }.get(doc_class, [])


def content_type_for(path: Path, doc_class: str, mixed: bool) -> str:
    suffix = path.suffix.lower()
    if suffix in IMAGE_EXTENSIONS and doc_class in {"certificate_bundle", "compliance_pack"}:
        return "clear_certificate_image"
    if suffix in IMAGE_EXTENSIONS and doc_class == "credit_report":
        return "scanned_credit_report"
    if suffix in {".wps", ".doc", ".docx"} and mixed:
        return "wps_mixed_layer"
    if suffix == ".pdf" and doc_class == "model":
        return "long_text_pdf_with_gaps"
    if suffix in IMAGE_EXTENSIONS:
        return "unknown_image_heavy"
    return "rendered_pdf_page" if suffix == ".pdf" else "unknown_image_heavy"


def route_available(registry: dict, route_name: str) -> bool:
    if route_name in {"quicklook_render_plus_apple_vision", "targeted_render_ocr", "embedded_image_extract"}:
        if route_name == "quicklook_render_plus_apple_vision":
            qlmanage = registry.get("routes", {}).get("qlmanage", {})
            apple = registry.get("routes", {}).get("apple_vision", {})
            return bool(qlmanage.get("available")) and bool(apple.get("available"))
        return True
    route = registry.get("routes", {}).get(route_name, {})
    if not route:
        return route_name == "model_vision"
    # The boolean availability flag is the healthcheck contract.  Older or
    # hand-authored registries may omit it, so retain status-based fallback
    # handling only for those records.  This also lets a caller explicitly
    # re-enable a route in a fixture or refreshed registry without having to
    # rewrite a stale diagnostic status from an earlier probe.
    if "available" in route:
        return bool(route.get("available"))
    return route.get("last_probe_status") not in {"missing", "failed", "failed_recently", "degraded"}


def select_route(content_type: str, doc_class: str, registry: dict) -> tuple[str, list[str], list[str]]:
    primary, fallbacks = ROUTE_MATRIX.get(
        (content_type, doc_class),
        ("apple_vision", ["document_vision", "model_vision"]),
    )
    reasons = [f"content_type:{content_type}", f"document_role:{doc_class}"]
    if route_available(registry, primary):
        reasons.append(f"primary_route_available:{primary}")
        return primary, fallbacks, reasons
    reasons.append(f"primary_route_unavailable:{primary}")
    for fallback in fallbacks:
        if route_available(registry, fallback):
            reasons.append(f"fallback_route_selected:{fallback}")
            return fallback, [route for route in fallbacks if route != fallback], reasons
    if route_available(registry, "model_vision"):
        reasons.append("fallback_route_selected:model_vision")
        return "model_vision", [], reasons
    reasons.append("blocked_no_route")
    return "blocked_no_route", [], reasons


def candidate_reasons(doc_class: str, found: list[str], missing: list[str], text: str) -> list[str]:
    reasons = []
    if doc_class in {"grid_access_opinion", "compliance_pack", "certificate_bundle", "credit_report", "contract", "model"}:
        reasons.append("role_required_first_pages")
    if missing:
        reasons.append("field_gap_expansion")
    if any(field in found for field in ["升压站", "送出线路"]) or any(signal in text for signal in ["光伏升压站", "送出线路", "外送线路", "汇集站"]):
        reasons.append("shared_facility_signal")
    if "目录" in text:
        reasons.append("toc_target_section")
    if any(hint in text for hint in MIXED_HINTS):
        reasons.append("attachment_or_figure_page")
    return reasons or ["image_dense_required_role"]


def candidate_score(reasons: list[str], found: list[str], doc_class: str) -> int:
    score = 0
    if "role_required_first_pages" in reasons:
        score += 3
    if "field_gap_expansion" in reasons:
        score += 5
    if "shared_facility_signal" in reasons:
        score += 5
    if "toc_target_section" in reasons:
        score += 4
    if "attachment_or_figure_page" in reasons:
        score += 4
    if found:
        score += 5
    if doc_class == "grid_access_opinion":
        score += 3
    return score


def priority_for(score: int, doc_class: str) -> str:
    if doc_class == "grid_access_opinion":
        return "P0"
    if score >= 12:
        return "P0"
    if score >= 8:
        return "P1"
    if score >= 4:
        return "P2"
    return "P3"


def report_permission_for(completeness: str, guard: bool, found: list[str]) -> str:
    if completeness == "complete" and not guard:
        return "strong_claims_allowed"
    if completeness == "page_vision_ready" and found:
        return "positive_claims_only"
    if completeness in {"partial", "page_vision_ready"}:
        return "scoped_claims_required"
    if completeness == "failed":
        return "technical_failure_only"
    return "scoped_claims_required"


def promote_legacy_vision_jobs(path: Path) -> list[dict]:
    candidates = []
    for index, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        job = json.loads(line)
        candidates.append(
            {
                "candidate_id": f"PC-{index:03d}",
                "file_id": job.get("file_id", ""),
                "source_file": job.get("source_file", ""),
                "document_role": job.get("trigger", "unknown"),
                "page_no": None,
                "page_range": job.get("page_range", ""),
                "candidate_reason": ["legacy_vision_job"],
                "target_fields": job.get("expected_fields", []),
                "priority": job.get("priority", "P1"),
                "score": 0,
                "route_hint": job.get("route_hint", ""),
                "budget_class": "legacy",
                "expansion_rule": "legacy_none",
                "status": "queued",
                "legacy_candidate": True,
            }
        )
    return candidates


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate lease-project-scan OCR preflight artifacts.")
    parser.add_argument("--project", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--mode", choices=["quick_takeaway", "standard", "deep"], default="standard")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY)
    parser.add_argument("--promote-legacy-vision-jobs", type=Path, default=None)
    args = parser.parse_args()

    if args.promote_legacy_vision_jobs:
        candidates = promote_legacy_vision_jobs(args.promote_legacy_vision_jobs)
        print(json.dumps({"page_candidates": candidates}, ensure_ascii=False, sort_keys=True))
        return 0
    if args.project is None or args.out is None:
        parser.error("--project and --out are required unless --promote-legacy-vision-jobs is used")

    start = time.time()
    args.out.mkdir(parents=True, exist_ok=True)
    registry, cache_status = load_or_degraded_registry(args.registry)
    probe = quick_probe(registry)
    registry["registry_cache_status"] = cache_status if probe["status"] == "passed" else probe["status"]
    registry["quick_probe"] = probe
    (args.out / "ocr_capability_registry.json").write_text(
        json.dumps(registry, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (args.out / "ocr_registry_snapshot.json").write_text(
        json.dumps(registry, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    (args.out / "quick_probe_result.json").write_text(
        json.dumps(probe, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    log_events = [
        {
            "ts": utc_now(),
            "event": "preflight_started",
            "project": str(args.project),
            "mode": args.mode,
            "registry": str(args.registry),
            "registry_cache_status": registry["registry_cache_status"],
        }
    ]

    file_rows = []
    matrix_rows = []
    candidates = []
    jobs = []
    evidence_rows = []
    partial_files = 0

    files = [p for p in sorted(args.project.rglob("*")) if p.is_file()]
    for index, path in enumerate(files, start=1):
        file_id = f"FILE-{index:03d}"
        rel_path = str(path.relative_to(args.project))
        text, text_status = read_probe_text(path)
        page_count = estimate_page_count(path, text)
        doc_class, expected = classify_file(path, text)
        found, entities = detect_fields(text)
        missing = missing_fields(expected, found)
        mixed = has_mixed_suspicion(path, doc_class, text, missing)
        page_status, completeness, guard = page_status_and_completeness(mixed, found, missing)
        embedded_count = 1 if mixed and path.suffix.lower() in {".wps", ".doc", ".docx", ".pdf"} else 0
        modules = required_modules_for(doc_class)
        report_permission = report_permission_for(completeness, guard, found)
        if completeness == "partial":
            partial_files += 1

        row = {
            "file_id": file_id,
            "path": rel_path,
            "file_name": path.name,
            "extension": path.suffix.lower(),
            "parent_folder": path.parent.name,
            "size_bytes": path.stat().st_size,
            "modified_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "sha256": sha256_file(path),
            "page_count": page_count,
            "embedded_image_count": embedded_count,
            "text_layer_status": text_status,
            "page_image_status": page_status,
            "mixed_layer_suspicion": mixed,
            "critical_doc_class": doc_class,
            "read_completeness": completeness,
            "critical_fields_expected": expected,
            "critical_fields_found": found,
            "critical_fields_missing": missing,
            "negative_claim_guard": guard,
            "required_by_modules": modules,
            "report_permission": report_permission,
            "notes": "",
        }
        file_rows.append(row)
        matrix_rows.append({key: json_dumps(row[key]) if isinstance(row[key], list) else row[key] for key in READ_MATRIX_HEADER})

        if mixed and doc_class != "ordinary":
            content_type = content_type_for(path, doc_class, mixed)
            route_hint, fallback_routes, route_reasons = select_route(content_type, doc_class, registry)
            reasons = candidate_reasons(doc_class, found, missing, text)
            score = candidate_score(reasons, found, doc_class)
            priority = priority_for(score, doc_class)
            candidate = {
                "candidate_id": f"PC-{len(candidates) + 1:03d}",
                "file_id": file_id,
                "source_file": rel_path,
                "document_role": doc_class,
                "page_no": 1,
                "page_range": f"1-{min(page_count, 5)}",
                "candidate_reason": reasons,
                "target_fields": expected,
                "priority": priority,
                "score": score,
                "route_hint": route_hint,
                "budget_class": f"{args.mode.lower()}_{priority.lower()}",
                "expansion_rule": "neighbors_then_attachment" if doc_class == "grid_access_opinion" else "role_recipe",
                "expansion_round": 0,
                "status": "queued",
                "legacy_candidate": False,
            }
            candidates.append(candidate)
            jobs.append(
                {
                    "job_id": f"VISION-{len(jobs) + 1:03d}",
                    "file_id": file_id,
                    "source_file": rel_path,
                    "page_range": candidate["page_range"],
                    "trigger": doc_class,
                    "priority": priority,
                    "status": "blocked_no_route" if route_hint == "blocked_no_route" else "pending",
                    "expected_fields": expected,
                    "page_candidates": [candidate["candidate_id"]],
                    "content_type": content_type,
                    "document_role": doc_class,
                    "route_hint": route_hint,
                    "fallback_routes": fallback_routes,
                    "route_decision_reason": route_reasons,
                    "business_question": "确认接入升压站和送出线路" if doc_class == "grid_access_opinion" else "结构化关键图像层字段",
                    "blocking_fields": missing,
                    "completion_rule": "all_blocking_fields_found_or_routes_exhausted",
                    "result_pointer": "",
                    "error": "",
                }
            )

        if found or entities:
            evidence_rows.append(
                {
                    "page_evidence_id": f"PE-{len(evidence_rows) + 1:03d}",
                    "file_id": file_id,
                    "file_name": path.name,
                    "page_no": "1",
                    "layer_type": "text_layer",
                    "extraction_method": "preflight_text_probe",
                    "locator_text": text[:120].replace("\n", " "),
                    "ocr_text_excerpt": text[:240].replace("\n", " "),
                    "detected_entities": json_dumps(entities),
                    "critical_fields_found": json_dumps(found),
                    "confidence": "medium",
                    "producer": "ocr_preflight",
                }
            )

    with (args.out / "file_index.jsonl").open("w", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {
                    "artifact_meta": {
                        "artifact_name": "file_index.jsonl",
                        "schema_version": "1.0",
                        "generated_at": utc_now(),
                        "source_hash": source_hash_for(files),
                        "generator": "ocr_preflight.py",
                    }
                },
                ensure_ascii=False,
                sort_keys=True,
            )
            + "\n"
        )
        for row in file_rows:
            handle.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")

    with (args.out / "read_completeness_matrix.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=READ_MATRIX_HEADER)
        writer.writeheader()
        writer.writerows(matrix_rows)
    (args.out / "read_completeness_matrix.meta.json").write_text(
        json.dumps(
            {
                "artifact_name": "read_completeness_matrix.csv",
                "schema_version": "1.0",
                "generated_at": utc_now(),
                "source_hash": source_hash_for(files),
                "generator": "ocr_preflight.py",
            },
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    with (args.out / "page_candidates.jsonl").open("w", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {
                    "artifact_meta": {
                        "artifact_name": "page_candidates.jsonl",
                        "schema_version": "1.0",
                        "generated_at": utc_now(),
                        "source_hash": source_hash_for(files),
                        "generator": "ocr_preflight.py",
                    }
                },
                ensure_ascii=False,
                sort_keys=True,
            )
            + "\n"
        )
        for candidate in sorted(
            candidates,
            key=lambda item: (
                {"P0": 0, "P1": 1, "P2": 2, "P3": 3}.get(item["priority"], 9),
                -item["score"],
                DOC_ROLE_RANK.get(item["document_role"], 99),
                item["page_no"] or 999999,
                item["source_file"],
            ),
        ):
            handle.write(json.dumps(candidate, ensure_ascii=False, sort_keys=True) + "\n")

    with (args.out / "vision_jobs.jsonl").open("w", encoding="utf-8") as handle:
        for job in jobs:
            handle.write(json.dumps(job, ensure_ascii=False, sort_keys=True) + "\n")

    with (args.out / "page_evidence_index.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=PAGE_EVIDENCE_HEADER)
        writer.writeheader()
        writer.writerows(evidence_rows)

    duration = round(time.time() - start, 3)
    log_events.append(
        {
            "ts": utc_now(),
            "event": "preflight_completed",
            "duration_seconds": duration,
            "files_indexed": len(file_rows),
            "vision_jobs": len(jobs),
            "page_candidates": len(candidates),
            "partial_files": partial_files,
        }
    )
    (args.out / "processing_log.json").write_text(
        json.dumps({"events": log_events}, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    run_status = {
        "run_mode": args.mode,
        "report_stage_recommendation": "partial_final" if partial_files else "final",
        "registry_snapshot_path": str(args.out / "ocr_registry_snapshot.json"),
        "quick_probe_result_path": str(args.out / "quick_probe_result.json"),
        "registry_cache_status": registry["registry_cache_status"],
        "quick_probe": probe,
        "project_preflight": {
            "status": "completed",
            "started_at": log_events[0]["ts"],
            "ended_at": utc_now(),
            "duration_seconds": duration,
            "budget_seconds": {"quick_takeaway": 60, "standard": 180, "deep": 300}[args.mode],
            "files_indexed": len(file_rows),
            "vision_jobs": len(jobs),
            "partial_files": partial_files,
        },
        "unfinished_jobs": [job for job in jobs if job["status"] != "completed"],
        "report_permissions": [
            {
                "file_id": row["file_id"],
                "document_role": row["critical_doc_class"],
                "permission": row["report_permission"],
                "blocking_fields": row["critical_fields_missing"],
                "qa_required": row["report_permission"] in {"scoped_claims_required", "technical_failure_only"},
            }
            for row in file_rows
            if row["critical_doc_class"] != "ordinary"
        ],
        "preflight_signals": {
            "shared_facility_signals": [
                entity
                for row in evidence_rows
                for entity in json.loads(row["detected_entities"])
                if "升压站" in entity or "线路" in entity
            ],
            "negative_claim_guard_files": [row["file_id"] for row in file_rows if row["negative_claim_guard"]],
        },
        "artifact_staleness": [],
    }
    (args.out / "run_status.json").write_text(
        json.dumps(run_status, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
