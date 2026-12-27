"""Explicit marker-based facade shim writer (zero line-count guessing, FIND-080)."""

from __future__ import annotations

from pathlib import Path

CUSTOM_MARKERS = ("CUSTOM_EXTENSIONS", "CUSTOM_CODE")

FACADE_SHIMS: dict[tuple[str, ...], str] = {
    ("models.py",): (
        '"""Facade over deterministic models_gen (place custom extensions below CUSTOM_EXTENSIONS)."""\n'
        "from .models_gen import *\n\n"
        "# === CUSTOM_EXTENSIONS ===\n"
    ),
    ("schemas.py",): (
        '"""Facade over deterministic schemas_gen (place custom DTOs below CUSTOM_EXTENSIONS)."""\n'
        "from .schemas_gen import *\n\n"
        "# === CUSTOM_EXTENSIONS ===\n"
    ),
    ("queries.py",): (
        '"""Facade over deterministic queries_gen (place custom Stage 4a queries below CUSTOM_EXTENSIONS)."""\n'
        "from .queries_gen import *\n\n"
        "# === CUSTOM_EXTENSIONS ===\n"
    ),
    ("nav_registry.py",): (
        '"""Facade over deterministic nav_registry_gen (place custom nav items below CUSTOM_EXTENSIONS)."""\n'
        "from .nav_registry_gen import *\n\n"
        "# === CUSTOM_EXTENSIONS ===\n"
    ),
    ("services", "report_service.py"): (
        '"""Facade over deterministic report_service_gen (place custom report builders below CUSTOM_EXTENSIONS)."""\n'
        "from .report_service_gen import *\n\n"
        "# === CUSTOM_EXTENSIONS ===\n"
    ),
    ("services", "domain_service.py"): (
        '"""Domain business services & ported VBA logic (never overwritten by regeneration)."""\n'
        "from .vba_stubs_gen import *\n\n"
        "# === CUSTOM_EXTENSIONS ===\n"
    ),
    ("router.py",): (
        '"""Facade over deterministic router_gen (mount custom routes below CUSTOM_EXTENSIONS)."""\n'
        "from .router_gen import *\n\n"
        "# === CUSTOM_EXTENSIONS ===\n"
    ),
}


def maybe_write_shim(path: Path, content: str, *, overwrite: bool) -> bool:
    """Create facade shim unless the file already exists with custom-extension protection."""
    if not path.exists() or overwrite:
        path.write_text(content, encoding="utf-8")
        return True
    existing = path.read_text(encoding="utf-8", errors="ignore")
    if any(marker in existing for marker in CUSTOM_MARKERS):
        return False
    # Never overwrite hand-written files lacking a marker unless explicitly requested via --overwrite-shims
    return False


def ensure_facade_shims(app_dir: Path, *, overwrite: bool = False) -> list[Path]:
    written: list[Path] = []
    for rel_parts, shim_content in FACADE_SHIMS.items():
        target = app_dir.joinpath(*rel_parts)
        if maybe_write_shim(target, shim_content, overwrite=overwrite):
            written.append(target)
    return written
