"""Declarative per-database configuration & fail-closed feature gating for External Data."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Full non-design MS Access External Data function catalog.
# Core formats & Saved Tasks default ON; specialized formats default OFF (opt-in per DB).
DEFAULT_EXTERNAL_DATA_FUNCTIONS: dict[str, bool] = {
    "import_excel": True,
    "import_csv": True,
    "import_xml": False,
    "import_html": False,
    "export_excel": True,
    "export_csv": True,
    "export_pdf": True,
    "export_xml": False,
    "export_word": False,
    "export_html": False,
    "export_email": False,
    "saved_imports": True,
    "saved_exports": True,
}

ALL_EXTERNAL_DATA_FUNCTIONS: tuple[str, ...] = tuple(DEFAULT_EXTERNAL_DATA_FUNCTIONS.keys())

DEFAULT_EXTERNAL_DATA_CONFIG: dict[str, Any] = {
    "enabled": True,
    "spec_storage_mode": "hybrid",
    "server_spec_dir": "./local_specs",
    "max_import_rows": 10000,
    "max_export_rows": 50000,
    "functions": dict(DEFAULT_EXTERNAL_DATA_FUNCTIONS),
    "import_allowed_tables": ["*"],
    "export_allowed_objects": ["*"],
}

IMPORT_FORMAT_TO_FUNC: dict[str, str] = {
    "excel": "import_excel",
    "csv": "import_csv",
    "xml": "import_xml",
    "html": "import_html",
}

EXPORT_FORMAT_TO_FUNC: dict[str, str] = {
    "excel": "export_excel",
    "csv": "export_csv",
    "pdf": "export_pdf",
    "xml": "export_xml",
    "word": "export_word",
    "html": "export_html",
    "email": "export_email",
}


@dataclass(frozen=True)
class ExternalDataConfig:
    """Resolved per-database External Data feature configuration."""

    enabled: bool = True
    spec_storage_mode: str = "hybrid"
    server_spec_dir: str = "./local_specs"
    max_import_rows: int = 10000
    max_export_rows: int = 50000
    functions: dict[str, bool] = field(default_factory=lambda: dict(DEFAULT_EXTERNAL_DATA_FUNCTIONS))
    import_allowed_tables: tuple[str, ...] = ("*",)
    export_allowed_objects: tuple[str, ...] = ("*",)

    def is_enabled(self, func_key: str) -> bool:
        if not self.enabled:
            return False
        return bool(self.functions.get(func_key, False))

    def enabled_import_formats(self) -> list[str]:
        return [fmt for fmt, key in IMPORT_FORMAT_TO_FUNC.items() if self.is_enabled(key)]

    def enabled_export_formats(self) -> list[str]:
        return [fmt for fmt, key in EXPORT_FORMAT_TO_FUNC.items() if self.is_enabled(key)]

    def is_table_importable(self, table_slug: str) -> bool:
        if not self.enabled:
            return False
        return "*" in self.import_allowed_tables or table_slug in self.import_allowed_tables

    def is_object_exportable(self, object_slug: str) -> bool:
        if not self.enabled:
            return False
        return "*" in self.export_allowed_objects or object_slug in self.export_allowed_objects

    def to_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "spec_storage_mode": self.spec_storage_mode,
            "server_spec_dir": self.server_spec_dir,
            "max_import_rows": self.max_import_rows,
            "max_export_rows": self.max_export_rows,
            "functions": dict(self.functions),
            "import_allowed_tables": list(self.import_allowed_tables),
            "export_allowed_objects": list(self.export_allowed_objects),
        }


def _merge_config_layer(base: dict[str, Any], layer: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    merged_funcs = dict(base.get("functions") or DEFAULT_EXTERNAL_DATA_FUNCTIONS)
    for k, v in layer.items():
        if k == "functions" and isinstance(v, dict):
            for fk, fv in v.items():
                if fk in DEFAULT_EXTERNAL_DATA_FUNCTIONS:
                    merged_funcs[fk] = bool(fv)
        elif k in ("enabled", "spec_storage_mode", "server_spec_dir", "max_import_rows", "max_export_rows", "import_allowed_tables", "export_allowed_objects"):
            merged[k] = v
    merged["functions"] = merged_funcs
    return merged


def load_external_data_config(
    compiled_config: dict[str, Any] | None = None,
    *,
    app_dir: Path | str | None = None,
    env_override_var: str = "EXTERNAL_DATA_CONFIG_PATH",
) -> ExternalDataConfig:
    """Resolve effective config: factory defaults -> compiled ir_overrides -> optional runtime JSON -> env."""
    cfg = _merge_config_layer(DEFAULT_EXTERNAL_DATA_CONFIG, compiled_config or {})

    runtime_candidates: list[Path] = []
    if app_dir is not None:
        runtime_candidates.append(Path(app_dir) / "external_data_config.json")
    env_path = os.environ.get(env_override_var, "").strip()
    if env_path:
        runtime_candidates.append(Path(env_path))

    for rpath in runtime_candidates:
        if rpath.is_file():
            try:
                raw = json.loads(rpath.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    layer = raw.get("external_data", raw) if isinstance(raw.get("external_data"), dict) else raw
                    cfg = _merge_config_layer(cfg, layer)
            except (OSError, json.JSONDecodeError):
                pass

    env_spec_dir = os.environ.get("EXTERNAL_DATA_SPEC_DIR", "").strip()
    if env_spec_dir:
        cfg["server_spec_dir"] = env_spec_dir

    storage_mode = str(cfg.get("spec_storage_mode") or "hybrid").lower()
    if storage_mode not in ("hybrid", "client_folder", "server_folder"):
        storage_mode = "hybrid"

    return ExternalDataConfig(
        enabled=bool(cfg.get("enabled", True)),
        spec_storage_mode=storage_mode,
        server_spec_dir=str(cfg.get("server_spec_dir") or "./local_specs"),
        max_import_rows=max(1, int(cfg.get("max_import_rows", 10000))),
        max_export_rows=max(1, int(cfg.get("max_export_rows", 50000))),
        functions={k: bool(cfg["functions"].get(k, v)) for k, v in DEFAULT_EXTERNAL_DATA_FUNCTIONS.items()},
        import_allowed_tables=tuple(str(x) for x in (cfg.get("import_allowed_tables") or ["*"])),
        export_allowed_objects=tuple(str(x) for x in (cfg.get("export_allowed_objects") or ["*"])),
    )


def build_external_data_menu(
    config: ExternalDataConfig,
    *,
    mount_prefix: str,
    user_role: str,
) -> list[dict[str, Any]]:
    """Build topbar External Data dropdown sections filtered by feature flags and user RBAC role."""
    if not config.enabled:
        return []

    role_rank = {"viewer": 1, "editor": 2, "admin": 3}.get(user_role.lower(), 1)
    is_editor = role_rank >= 2
    sections: list[dict[str, Any]] = []

    if is_editor:
        import_labels = {
            "excel": "Import from Excel (.xlsx)",
            "csv": "Import from Text / CSV",
            "xml": "Import from XML",
            "html": "Import from HTML Table",
        }
        import_items = [
            {
                "label": import_labels[fmt],
                "url": f"{mount_prefix}/external-data/import?format={fmt}",
                "func_key": IMPORT_FORMAT_TO_FUNC[fmt],
            }
            for fmt in config.enabled_import_formats()
        ]
        if import_items:
            sections.append({"title": "Import", "items": import_items})

    export_labels = {
        "excel": "Export to Excel (.xlsx)",
        "csv": "Export to Text / CSV",
        "pdf": "Export to PDF",
        "xml": "Export to XML",
        "word": "Export to Word (.docx / Mail Merge)",
        "html": "Export to HTML Document",
        "email": "Export via Email",
    }
    export_items = [
        {
            "label": export_labels[fmt],
            "url": f"{mount_prefix}/external-data/export?format={fmt}",
            "func_key": EXPORT_FORMAT_TO_FUNC[fmt],
        }
        for fmt in config.enabled_export_formats()
    ]
    if export_items:
        sections.append({"title": "Export", "items": export_items})

    saved_items: list[dict[str, Any]] = []
    if is_editor and config.is_enabled("saved_imports"):
        saved_items.append(
            {
                "label": "Saved Imports (Local Folder)",
                "url": f"{mount_prefix}/external-data/saved/imports",
                "func_key": "saved_imports",
            }
        )
    if config.is_enabled("saved_exports"):
        saved_items.append(
            {
                "label": "Saved Exports (Local Folder)",
                "url": f"{mount_prefix}/external-data/saved/exports",
                "func_key": "saved_exports",
            }
        )
    if saved_items:
        sections.append({"title": "Saved Tasks", "items": saved_items})

    return sections
