#!/usr/bin/env python3
import argparse
import importlib.util
import json
import platform
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path


DEFAULT_REGISTRY = Path("/Users/vamlevord/.codex/ocr/ocr_capability_registry.json")
DOCUMENT_VISION_DIR = Path("/Users/vamlevord/developer/codex-skills/skills/document-vision")


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def command_route(name: str, best_for: list[str], relative_speed: str) -> dict:
    command = shutil.which(name)
    return {
        "available": command is not None,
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
        "command_or_entrypoint": f"{sys.executable} -c 'import {package}'" if spec else "",
        "best_for": best_for,
        "relative_speed": relative_speed,
        "last_probe_status": "passed" if spec else "missing",
        "failure_reason": "" if spec else "environment_missing_package",
    }


def build_registry() -> dict:
    now = utc_now()
    is_darwin = platform.system().lower() == "darwin"
    document_vision_available = DOCUMENT_VISION_DIR.exists()

    routes = {
        "pdftotext": command_route("pdftotext", ["pdf_text_layer"], "fast"),
        "textutil": fixed_command_route("textutil", "/usr/bin/textutil", ["office_text_layer", "rtf", "doc"], "fast"),
        "strings": command_route("strings", ["fallback_text_probe", "binary_text_probe"], "fast"),
        "qlmanage": command_route("qlmanage", ["office_rendering", "wps_rendering", "pdf_preview"], "medium"),
        "sips": command_route("sips", ["image_conversion", "image_metadata"], "fast"),
        "apple_vision": {
            "available": is_darwin,
            "command_or_entrypoint": "Apple Vision / VisionKit / macOS Live Text" if is_darwin else "",
            "best_for": ["images", "rendered_pdf_pages", "screenshots"],
            "relative_speed": "fast",
            "last_probe_status": "platform_available" if is_darwin else "unsupported_platform",
            "failure_reason": "" if is_darwin else "requires_macos",
        },
        "document_vision": {
            "available": document_vision_available,
            "command_or_entrypoint": str(DOCUMENT_VISION_DIR) if document_vision_available else "",
            "best_for": ["complex_pages", "mixed_layer_documents", "forms"],
            "relative_speed": "medium",
            "last_probe_status": "passed" if document_vision_available else "missing",
            "failure_reason": "" if document_vision_available else "document_vision_project_not_found",
        },
        "python_rapidocr": python_package_route("rapidocr_onnxruntime", ["tables", "screenshots"], "medium"),
        "python_paddleocr": python_package_route("paddleocr", ["ocr", "tables", "chinese_documents"], "slow"),
        "python_pypdfium2": python_package_route("pypdfium2", ["pdf_rasterization"], "fast"),
        "tesseract": command_route("tesseract", ["ocr", "simple_scans"], "medium"),
        "ocrmypdf": command_route("ocrmypdf", ["searchable_pdf_generation"], "slow"),
        "model_vision": {
            "available": True,
            "command_or_entrypoint": "multimodal model",
            "best_for": ["critical_pages", "small_page_sets", "screenshots"],
            "relative_speed": "medium",
            "last_probe_status": "context_declared",
            "failure_reason": "",
        },
    }

    return {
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


def main() -> int:
    parser = argparse.ArgumentParser(description="Write the lease-project-scan OCR capability registry.")
    parser.add_argument("--write", type=Path, default=None, help="Path to write the registry JSON.")
    parser.add_argument("--print-json", action="store_true", help="Print the registry JSON to stdout.")
    parser.add_argument("--json-indent", type=int, default=2, help="JSON indentation.")
    args = parser.parse_args()

    registry = build_registry()
    rendered = json.dumps(registry, ensure_ascii=False, indent=args.json_indent, sort_keys=True)

    write_path = args.write
    if write_path:
        write_path.parent.mkdir(parents=True, exist_ok=True)
        write_path.write_text(rendered + "\n", encoding="utf-8")

    if args.print_json or not write_path:
        print(rendered)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
