from __future__ import annotations

import importlib


REQUIRED_DEPENDENCIES = ("PIL", "rapidocr_onnxruntime", "pypdfium2")


def check_runtime_dependencies() -> dict[str, bool]:
    results: dict[str, bool] = {}
    for module_name in REQUIRED_DEPENDENCIES:
        try:
            importlib.import_module(module_name)
        except ModuleNotFoundError:
            results[module_name] = False
        else:
            results[module_name] = True
    return results


def require_runtime_dependencies() -> None:
    results = check_runtime_dependencies()
    missing = [module_name for module_name, present in results.items() if not present]
    if not missing:
        return
    missing_text = ", ".join(missing)
    raise RuntimeError(
        "Missing runtime dependencies for power-bill-router OCR: "
        f"{missing_text}. Use the bundled Python environment for supported execution."
    )
