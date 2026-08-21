"""Dependency helpers for optional presentation/PDF libraries."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path
from types import ModuleType


class DependencyError(RuntimeError):
    """Raised when an optional rendering dependency is not available."""


INSTALL_HINT = (
    "Install dependencies with: "
    "python -m pip install -r skills/pptx/requirements.txt"
)


def _same_path(entry: str, target: Path) -> bool:
    if not entry:
        return False
    try:
        return Path(entry).resolve() == target
    except OSError:
        return False


def _is_cli_shadow(module: ModuleType, scripts_dir: Path) -> bool:
    module_file = getattr(module, "__file__", None)
    if not module_file:
        return False
    try:
        return Path(module_file).resolve() == scripts_dir / "pptx.py"
    except OSError:
        return False


def require_python_pptx() -> ModuleType:
    """Import python-pptx without letting the local CLI script shadow it."""

    scripts_dir = Path(__file__).resolve().parents[1]
    original_path = list(sys.path)
    existing = sys.modules.get("pptx")
    if existing is not None and _is_cli_shadow(existing, scripts_dir):
        del sys.modules["pptx"]

    sys.path = [entry for entry in sys.path if not _same_path(entry, scripts_dir)]
    try:
        module = importlib.import_module("pptx")
    except ImportError as exc:
        raise DependencyError(
            "python-pptx is required for PPTX inspect/build/verify. "
            f"{INSTALL_HINT}"
        ) from exc
    finally:
        sys.path = original_path

    if not hasattr(module, "Presentation"):
        raise DependencyError(
            "The installed 'pptx' module is not python-pptx. "
            f"{INSTALL_HINT}"
        )
    return module


def require_weasyprint() -> ModuleType:
    try:
        return importlib.import_module("weasyprint")
    except ImportError as exc:
        raise DependencyError(
            f"WeasyPrint is required for HTML preview, PDF, and PPTX export. {INSTALL_HINT}"
        ) from exc


def require_pdfium() -> ModuleType:
    try:
        return importlib.import_module("pypdfium2")
    except ImportError as exc:
        raise DependencyError(
            f"pypdfium2 is required for preview images and PPTX export. {INSTALL_HINT}"
        ) from exc


def require_pypdf() -> ModuleType:
    try:
        return importlib.import_module("pypdf")
    except ImportError as exc:
        raise DependencyError(
            f"pypdf is required for PDF verification. {INSTALL_HINT}"
        ) from exc
