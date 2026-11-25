from __future__ import annotations

import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Iterable


def _default_cache_dir() -> Path:
    override = os.environ.get("LPS_CACHE_DIR", "").strip()
    if override:
        return Path(override).expanduser()
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "lease-project-scan"
    return Path.home() / ".cache" / "lease-project-scan"


CACHE_DIR: Path = _default_cache_dir()

_PY_PROBES: dict[str, tuple[str, ...]] = {
    "openpyxl": ("xml.parsers.expat", "openpyxl"),
    "xlrd": ("xlrd",),
    "docx": ("docx",),
    "pypdfium2": ("pypdfium2",),
    "numpy": ("numpy",),
    "scipy": ("scipy",),
    "rapidocr": ("rapidocr_onnxruntime",),
}

_CLI_TOOLS: tuple[str, ...] = ("pdftotext", "pdftoppm", "textutil", "qlmanage")


def _xcode_select_ok() -> bool:
    if sys.platform != "darwin":
        return False
    try:
        res = subprocess.run(
            ["xcode-select", "-p"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        return res.returncode == 0 and bool(res.stdout.strip())
    except Exception:
        return False


def _probe_swiftc() -> bool:
    if sys.platform != "darwin":
        return False
    if not _xcode_select_ok():
        return False
    try:
        res = subprocess.run(
            ["xcrun", "--find", "swiftc"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        swiftc_path = res.stdout.strip()
        return res.returncode == 0 and bool(swiftc_path) and os.path.exists(swiftc_path)
    except Exception:
        return False


def _probe_module_chain(modules: tuple[str, ...]) -> bool:
    for mod in modules:
        try:
            __import__(mod)
        except Exception:
            return False
    return True


def _cache_file_path() -> Path:
    return _default_cache_dir() / "runtime.json"


def _read_cached_capabilities(exe_path: str, mtime_ns: int, path_hash: str) -> dict | None:
    if os.environ.get("LPS_NO_CACHE") == "1":
        return None
    cache_path = _cache_file_path()
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
        entries = data.get("entries", {})
        entry = entries.get(exe_path)
        if not isinstance(entry, dict):
            return None
        if entry.get("mtime_ns") != mtime_ns or entry.get("path_hash") != path_hash:
            return None
        caps = entry.get("capabilities")
        if isinstance(caps, dict):
            out = dict(caps)
            out["cached"] = True
            return out
    except Exception:
        return None
    return None


def _write_cached_capabilities(exe_path: str, mtime_ns: int, path_hash: str, caps: dict) -> None:
    if os.environ.get("LPS_NO_CACHE") == "1":
        return
    cache_path = _cache_file_path()
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        payload: dict = {"entries": {}}
        if cache_path.exists():
            try:
                existing = json.loads(cache_path.read_text(encoding="utf-8"))
                if isinstance(existing, dict) and isinstance(existing.get("entries"), dict):
                    payload = existing
            except Exception:
                payload = {"entries": {}}
        stored_caps = dict(caps)
        stored_caps["cached"] = False
        payload["entries"][exe_path] = {
            "mtime_ns": mtime_ns,
            "path_hash": path_hash,
            "capabilities": stored_caps,
        }
        tmp_path = cache_path.with_name("runtime.json.tmp.%d" % os.getpid())
        tmp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(str(tmp_path), str(cache_path))
    except Exception:
        pass


def probe_capabilities(use_cache: bool = True) -> dict:
    exe_path = os.path.realpath(sys.executable)
    try:
        mtime_ns = os.stat(exe_path).st_mtime_ns
    except OSError:
        mtime_ns = 0
    path_hash = hashlib.sha256(os.environ.get("PATH", "").encode("utf-8")).hexdigest()[:12]

    if use_cache:
        cached = _read_cached_capabilities(exe_path, mtime_ns, path_hash)
        if cached is not None:
            return cached

    caps: dict = {
        "python_executable": exe_path,
        "python_version": platform.python_version(),
        "platform": sys.platform,
        "cached": False,
    }
    for name, chain in _PY_PROBES.items():
        caps[name] = _probe_module_chain(chain)
    for tool in _CLI_TOOLS:
        caps[tool] = bool(shutil.which(tool))
    caps["swiftc"] = _probe_swiftc()
    caps["vision_ocr"] = bool(sys.platform == "darwin" and caps["swiftc"])
    caps["ocr"] = bool(caps["vision_ocr"] or caps["rapidocr"])

    _write_cached_capabilities(exe_path, mtime_ns, path_hash, caps)
    return caps


def _clean_reexec_env() -> dict[str, str]:
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    return env


def _probe_external_python(cmd: list[str], timeout: int) -> dict | None:
    env = _clean_reexec_env()
    try:
        res = subprocess.run(
            cmd,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        if res.returncode != 0:
            return None
        parsed = json.loads(res.stdout.strip())
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        return None
    return None


def _candidate_pythons(current_exe: str) -> list[str]:
    raw: list[str | None] = [
        "/usr/bin/python3",
        shutil.which("python3"),
        "/opt/homebrew/bin/python3",
        "/usr/local/bin/python3",
    ]
    candidates: list[str] = []
    seen: set[str] = {current_exe}
    for item in raw:
        if not item:
            continue
        if not os.path.exists(item):
            continue
        real = os.path.realpath(item)
        if real in seen:
            continue
        if sys.platform == "darwin" and item == "/usr/bin/python3" and not _xcode_select_ok():
            continue
        seen.add(real)
        candidates.append(item)
    return candidates


def ensure_runtime(required: Iterable[str] = ()) -> dict:
    req_tuple = tuple(required)
    caps = probe_capabilities()
    missing = [req for req in req_tuple if not caps.get(req)]
    if not missing:
        return caps

    if os.environ.get("LPS_REEXEC") == "1" or os.environ.get("LPS_NO_REEXEC") == "1":
        return caps
    if not sys.argv or not sys.argv[0] or not os.path.exists(sys.argv[0]):
        return caps

    current_exe = os.path.realpath(sys.executable)
    self_path = str(Path(__file__).resolve())

    for cand in _candidate_pythons(current_exe):
        cand_caps = _probe_external_python([cand, self_path, "--probe-json"], timeout=5)
        if cand_caps and all(cand_caps.get(req) for req in req_tuple):
            env = _clean_reexec_env()
            env["LPS_REEXEC"] = "1"
            os.execve(cand, [cand, *sys.argv], env)

    uv_bin = shutil.which("uv")
    if uv_bin:
        uv_with = "openpyxl,pypdfium2,xlrd,python-docx,numpy,scipy"
        uv_cmd = [uv_bin, "run", "--with", uv_with, "python3"]
        uv_caps = _probe_external_python([*uv_cmd, self_path, "--probe-json"], timeout=15)
        if uv_caps and all(uv_caps.get(req) for req in req_tuple):
            env = _clean_reexec_env()
            env["LPS_REEXEC"] = "1"
            os.execve(uv_bin, [*uv_cmd, *sys.argv], env)

    return caps


if __name__ == "__main__":
    if "--probe-json" in sys.argv:
        print(json.dumps(probe_capabilities(use_cache=False), ensure_ascii=False))
    else:
        print(json.dumps(probe_capabilities(), ensure_ascii=False, indent=2))
