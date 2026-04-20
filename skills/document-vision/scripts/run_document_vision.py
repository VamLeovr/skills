#!/usr/bin/env python3

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


DEFAULT_REPO_ROOT = Path("/Users/vamlevord/Developer/document-vision")


def resolve_repo_root() -> Path:
    raw = os.environ.get("DOCUMENT_VISION_FOUNDATION_ROOT")
    candidate = Path(raw).expanduser().resolve() if raw else DEFAULT_REPO_ROOT
    foundation_cli = candidate / "scripts" / "run_document_vision_foundation.py"
    if not foundation_cli.exists():
        raise FileNotFoundError(f"Could not find foundation CLI at {foundation_cli}")
    return candidate


def main() -> None:
    repo_root = resolve_repo_root()
    foundation_cli = repo_root / "scripts" / "run_document_vision_foundation.py"
    completed = subprocess.run(
        [
            sys.executable,
            str(foundation_cli),
            *sys.argv[1:],
        ],
        check=False,
    )
    raise SystemExit(completed.returncode)


if __name__ == "__main__":
    main()
