#!/usr/bin/env python3
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_REGISTRY = Path("/Users/vamlevord/.codex/ocr/ocr_capability_registry.json")
DEFAULT_HISTORY_DIR = Path("/Users/vamlevord/.codex/ocr/healthcheck-history")
DEFAULT_LATEST_REPORT = Path("/Users/vamlevord/.codex/ocr/healthcheck-latest.md")
DOCUMENT_VISION_DIR = Path("/Users/vamlevord/Developer/document-vision")


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def command_route(name: str, best_for: list[str], relative_speed: str) -> dict:
    command = shutil.which(name)
    return {
        "available": command is not None,
        "quick_available": command is not None,
        "command_or_entrypoint": command or "",
        "best_for": best_for,
        "relative_speed": relative_speed,
        "last_probe_status": "passed" if command else "missing",
        "failure_reason": "" if command else "command_not_found",
    }


def fixed_command_route(name: str, path: str, best_for: list[str], relative_speed: str) -> dict:
    command_path = Path(path)
    fallback = shutil.which(name)
    entrypoint = str(command_path) if command_path.exists() else (fallback or "")
    available = bool(entrypoint)
    return {
        "available": available,
        "quick_available": available,
        "command_or_entrypoint": entrypoint,
        "best_for": best_for,
        "relative_speed": relative_speed,
        "last_probe_status": "passed" if available else "missing",
        "failure_reason": "" if available else "command_not_found",
    }


def python_package_route(package: str, best_for: list[str], relative_speed: str) -> dict:
    spec = importlib.util.find_spec(package)
    return {
        "available": spec is not None,
        "quick_available": spec is not None,
        "command_or_entrypoint": f"{sys.executable} -c 'import {package}'" if spec else "",
        "best_for": best_for,
        "relative_speed": relative_speed,
        "last_probe_status": "passed" if spec else "missing",
        "failure_reason": "" if spec else "environment_missing_package",
    }


def dependency_reason(output: str) -> str:
    if "No module named 'numpy'" in output or "No module named numpy" in output:
        return "dependency_missing:numpy"
    return "document_vision_cli_failed"


def document_vision_route(document_vision_dir: Path) -> dict:
    cli = document_vision_dir / "scripts" / "run_document_vision_foundation.py"
    base = {
        "available": False,
        "quick_available": False,
        "command_or_entrypoint": str(cli) if cli.exists() else "",
        "best_for": ["complex_pages", "mixed_layer_documents", "forms"],
        "relative_speed": "medium",
        "last_probe_status": "missing",
        "failure_reason": "document_vision_cli_not_found",
    }
    if not document_vision_dir.exists():
        base["failure_reason"] = "document_vision_project_not_found"
        return base
    if not cli.exists():
        return base

    completed = subprocess.run(
        [sys.executable, str(cli), "--help"],
        text=True,
        capture_output=True,
        check=False,
        timeout=15,
    )
    if completed.returncode == 0:
        return {
            **base,
            "available": True,
            "quick_available": True,
            "last_probe_status": "passed",
            "failure_reason": "",
        }
    output = "\n".join(part for part in [completed.stderr, completed.stdout] if part)
    return {
        **base,
        "last_probe_status": "failed",
        "failure_reason": dependency_reason(output),
    }


def model_vision_route(entrypoint: str | None) -> dict:
    configured = bool(entrypoint)
    return {
        "available": configured,
        "quick_available": configured,
        "command_or_entrypoint": entrypoint or "",
        "best_for": ["critical_pages", "small_page_sets", "screenshots"],
        "relative_speed": "medium",
        "last_probe_status": "configured" if configured else "unconfigured",
        "failure_reason": "" if configured else "model_vision_unconfigured",
    }


def quick_probe(registry: dict) -> dict:
    checked = []
    degraded = []
    for name, route in registry.get("routes", {}).items():
        checked.append(name)
        entry = route.get("command_or_entrypoint", "")
        if entry.startswith("/") and not Path(entry).exists():
            degraded.append(name)
            route["quick_available"] = False
        elif "quick_available" not in route:
            route["quick_available"] = bool(route.get("available"))
    return {
        "attempted": True,
        "duration_seconds": 0,
        "status": "route_degraded" if degraded else "passed",
        "checked_routes": checked,
        "degraded_routes": degraded,
    }


def missing_registry_payload(registry_path: Path) -> dict:
    now = utc_now()
    return {
        "registry_schema_version": 1,
        "registry_cache_status": "missing",
        "created_at": now,
        "last_full_healthcheck_at": "",
        "freshness_ttl_days": 30,
        "warning_after_days": 7,
        "registry_path": str(registry_path),
        "quick_probe": {
            "attempted": True,
            "duration_seconds": 0,
            "status": "missing_registry",
            "checked_routes": [],
            "degraded_routes": [],
        },
        "project_preflight_budget_seconds": {
            "quick_takeaway": 60,
            "standard_min": 120,
            "standard_max": 180,
            "deep": 300,
        },
        "routes": {},
    }


def build_registry(
    mode: str = "full",
    document_vision_dir: Path | None = None,
    model_vision_entrypoint: str | None = None,
) -> dict:
    now = utc_now()
    is_darwin = platform.system().lower() == "darwin"
    document_vision_dir = document_vision_dir or DOCUMENT_VISION_DIR
    if model_vision_entrypoint is None:
        model_vision_entrypoint = os.environ.get("LEASE_PROJECT_SCAN_MODEL_VISION_ADAPTER", "")

    routes = {
        "pdftotext": command_route("pdftotext", ["pdf_text_layer"], "fast"),
        "textutil": fixed_command_route("textutil", "/usr/bin/textutil", ["office_text_layer", "rtf", "doc"], "fast"),
        "strings": command_route("strings", ["fallback_text_probe", "binary_text_probe"], "fast"),
        "qlmanage": command_route("qlmanage", ["office_rendering", "wps_rendering", "pdf_preview"], "medium"),
        "sips": command_route("sips", ["image_conversion", "image_metadata"], "fast"),
        "apple_vision": {
            "available": is_darwin,
            "quick_available": is_darwin,
            "command_or_entrypoint": "Apple Vision / VisionKit / macOS Live Text" if is_darwin else "",
            "best_for": ["images", "rendered_pdf_pages", "screenshots"],
            "relative_speed": "fast",
            "last_probe_status": "platform_available" if is_darwin else "unsupported_platform",
            "failure_reason": "" if is_darwin else "requires_macos",
        },
        "document_vision": document_vision_route(document_vision_dir),
        "python_rapidocr": python_package_route("rapidocr_onnxruntime", ["tables", "screenshots"], "medium"),
        "python_paddleocr": python_package_route("paddleocr", ["ocr", "tables", "chinese_documents"], "slow"),
        "python_pypdfium2": python_package_route("pypdfium2", ["pdf_rasterization"], "fast"),
        "tesseract": command_route("tesseract", ["ocr", "simple_scans"], "medium"),
        "ocrmypdf": command_route("ocrmypdf", ["searchable_pdf_generation"], "slow"),
        "model_vision": model_vision_route(model_vision_entrypoint),
    }

    registry = {
        "registry_schema_version": 1,
        "registry_cache_status": "fresh",
        "created_at": now,
        "last_full_healthcheck_at": now,
        "host": {
            "platform": platform.system().lower(),
            "platform_version": platform.platform(),
            "python": sys.executable,
            "python_version": platform.python_version(),
        },
        "freshness_ttl_days": 30,
        "warning_after_days": 7,
        "full_healthcheck_trigger": [
            "missing_registry",
            "explicit_user_request",
            "older_than_30_days",
            "repeated_route_failure",
            "tool_path_or_environment_changed",
        ],
        "quick_probe": {
            "attempted": False,
            "duration_seconds": 0,
            "status": "not_applicable",
            "checked_routes": [],
        },
        "project_preflight_budget_seconds": {
            "quick_takeaway": 60,
            "standard_min": 120,
            "standard_max": 180,
            "deep": 300,
        },
        "routes": routes,
    }
    if mode == "quick":
        registry["quick_probe"] = quick_probe(registry)
        registry["registry_cache_status"] = registry["quick_probe"]["status"]
    return registry


def render_latest_report(registry: dict) -> str:
    available = []
    unavailable = []
    for name, route in sorted(registry.get("routes", {}).items()):
        line = f"- {name}: {route.get('last_probe_status', 'unknown')}"
        if route.get("available"):
            available.append(line)
        else:
            reason = route.get("failure_reason", "unavailable")
            unavailable.append(f"- {name}: {reason}")
    impact = []
    if registry.get("routes", {}).get("apple_vision", {}).get("available"):
        impact.append("- 证照扫描页可走 Apple Vision。")
    else:
        impact.append("- 证照扫描页需要走 fallback route 或进入业务 QA。")
    if registry.get("routes", {}).get("document_vision", {}).get("available"):
        impact.append("- 表格截图和复杂版式可走 document-vision。")
    else:
        impact.append("- 表格截图暂不能走 document-vision。")
    if registry.get("routes", {}).get("model_vision", {}).get("available"):
        impact.append("- 单线图和关键图页可走 model vision。")
    else:
        impact.append("- 单线图进入 model_vision_unavailable 和业务 QA。")
    return "\n".join(
        [
            "# OCR 本地能力巡检",
            "",
            "## 当前可用",
            *(available or ["- 无"]),
            "",
            "## 当前不可用",
            *(unavailable or ["- 无"]),
            "",
            "## 对 lease-project-scan 的影响",
            *impact,
            "",
        ]
    )


def write_history(registry: dict, history_dir: Path) -> None:
    history_dir.mkdir(parents=True, exist_ok=True)
    timestamp = registry.get("created_at", utc_now()).replace(":", "").replace("-", "")
    (history_dir / f"{timestamp}.json").write_text(
        json.dumps(registry, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Write the lease-project-scan OCR capability registry.")
    parser.add_argument("--mode", choices=["full", "quick"], default="full")
    parser.add_argument("--write", type=Path, default=None, help="Path to write the registry JSON.")
    parser.add_argument("--registry", type=Path, default=DEFAULT_REGISTRY, help="Registry path for quick probes.")
    parser.add_argument("--history-dir", type=Path, default=None)
    parser.add_argument("--latest-report", type=Path, default=None)
    parser.add_argument("--print-json", action="store_true", help="Print the registry JSON to stdout.")
    parser.add_argument("--json-indent", type=int, default=2, help="JSON indentation.")
    args = parser.parse_args()

    if args.mode == "quick":
        if not args.registry.exists():
            registry = missing_registry_payload(args.registry)
        else:
            registry = json.loads(args.registry.read_text(encoding="utf-8"))
            registry["quick_probe"] = quick_probe(registry)
            registry["registry_cache_status"] = registry["quick_probe"]["status"]
    else:
        registry = build_registry(mode=args.mode)
    rendered = json.dumps(registry, ensure_ascii=False, indent=args.json_indent, sort_keys=True)

    write_path = args.write
    if write_path:
        write_path.parent.mkdir(parents=True, exist_ok=True)
        write_path.write_text(rendered + "\n", encoding="utf-8")
    if args.mode == "full":
        history_dir = args.history_dir or ((write_path.parent / "healthcheck-history") if write_path else DEFAULT_HISTORY_DIR)
        latest_report = args.latest_report or ((write_path.parent / "healthcheck-latest.md") if write_path else DEFAULT_LATEST_REPORT)
        write_history(registry, history_dir)
        latest_report.parent.mkdir(parents=True, exist_ok=True)
        latest_report.write_text(render_latest_report(registry), encoding="utf-8")

    if args.print_json or not write_path:
        print(rendered)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
