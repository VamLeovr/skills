#!/usr/bin/env python3
"""Thin wrapper delegating to shared codex-skills/scripts/obsidian_cite_compiler.py (profile=gdr)."""

from __future__ import annotations

import sys
from pathlib import Path

_SHARED_SCRIPTS = Path(__file__).resolve().parents[3] / "scripts"
if str(_SHARED_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SHARED_SCRIPTS))

import obsidian_cite_compiler as _core  # noqa: E402

CompileError = _core.CompileError


def compile_report_text(text: str) -> tuple[str, dict[str, object]]:
    return _core.compile_report_text(text, profile="gdr")


def main(argv: list[str] | None = None) -> int:
    return _core.main(argv, default_profile="gdr")


if __name__ == "__main__":
    raise SystemExit(main())
