#!/usr/bin/env python3
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


MODULE_BUDGETS = {
    "quick_takeaway": {
        "preflight": 60,
        "ocr_execution": 90,
        "policy": 60,
        "benchmark": 20,
        "grid_access_c1": 60,
        "report_fusion": 60,
    },
    "standard": {
        "preflight": 180,
        "ocr_execution": 240,
        "policy": 180,
        "benchmark": 60,
        "grid_access_c1": 120,
        "report_fusion": 120,
    },
    "deep": {
        "preflight": 300,
        "ocr_execution": 600,
        "policy": 600,
        "benchmark": 120,
        "grid_access_c1": 240,
        "report_fusion": 240,
    },
}


TERMINAL_PARTIAL_STATUSES = {"failed", "skipped_budget", "blocked_by_missing_input", "partial"}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_status(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return {}


def write_status(path: Path, status: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(status, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def scheduler_payload(mode: str) -> dict:
    modules = {
        name: {
            "budget_seconds": budget,
            "duration_seconds": 0.0,
            "status": "pending",
            "started_at": "",
            "ended_at": "",
            "partial_reason": "",
        }
        for name, budget in MODULE_BUDGETS[mode].items()
    }
    return {
        "status": "initialized",
        "mode": mode,
        "initialized_at": utc_now(),
        "total_budget_seconds": sum(MODULE_BUDGETS[mode].values()),
        "modules": modules,
        "unfinished_modules": [],
    }


def init_status(run_dir: Path, mode: str) -> dict:
    status_path = run_dir / "run_status.json"
    status = load_status(status_path)
    status["run_mode"] = mode
    status["runtime_scheduler"] = scheduler_payload(mode)
    status.setdefault("report_stage_recommendation", "final")
    status.setdefault("partial_reasons", [])
    write_status(status_path, status)
    return status


def update_module(run_dir: Path, module: str, module_status: str, duration: float, partial_reason: str) -> dict:
    status_path = run_dir / "run_status.json"
    status = load_status(status_path)
    mode = status.get("run_mode", "standard")
    if "runtime_scheduler" not in status:
        status["runtime_scheduler"] = scheduler_payload(mode)
    modules = status["runtime_scheduler"].setdefault("modules", {})
    if module not in modules:
        modules[module] = {
            "budget_seconds": MODULE_BUDGETS.get(mode, {}).get(module, 0),
            "duration_seconds": 0.0,
            "status": "pending",
            "started_at": "",
            "ended_at": "",
            "partial_reason": "",
        }
    modules[module]["status"] = module_status
    modules[module]["duration_seconds"] = duration
    modules[module]["ended_at"] = utc_now()
    modules[module]["partial_reason"] = partial_reason

    unfinished = []
    partial_reasons = status.setdefault("partial_reasons", [])
    for name, row in modules.items():
        if row.get("status") in TERMINAL_PARTIAL_STATUSES:
            reason = row.get("partial_reason") or f"{name} ended with {row.get('status')}"
            unfinished.append({"module": name, "status": row.get("status"), "partial_reason": reason})
            if reason and reason not in partial_reasons:
                partial_reasons.append(reason)
    status["runtime_scheduler"]["unfinished_modules"] = unfinished
    status["runtime_scheduler"]["status"] = "partial" if unfinished else "running"
    if unfinished:
        status["report_stage_recommendation"] = "partial_final"
    write_status(status_path, status)
    return status


def main() -> int:
    parser = argparse.ArgumentParser(description="Track lease-project-scan runtime module budgets.")
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--mode", choices=["quick_takeaway", "standard", "deep"], default="standard")
    parser.add_argument("--init", action="store_true")
    parser.add_argument("--module", choices=["preflight", "ocr_execution", "policy", "benchmark", "grid_access_c1", "report_fusion"])
    parser.add_argument("--status", choices=["pending", "running", "completed", "partial", "failed", "skipped_budget", "blocked_by_missing_input"])
    parser.add_argument("--duration-seconds", type=float, default=0.0)
    parser.add_argument("--partial-reason", default="")
    args = parser.parse_args()

    if args.init:
        init_status(args.run, args.mode)
        return 0
    if not args.module or not args.status:
        parser.error("--module and --status are required unless --init is used")
    update_module(args.run, args.module, args.status, args.duration_seconds, args.partial_reason)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
