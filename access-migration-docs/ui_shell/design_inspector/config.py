"""Declarative per-database configuration & fail-closed feature gating for Read-Only Design Inspector."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

ROLE_RANK: dict[str, int] = {"viewer": 1, "editor": 2, "admin": 3}

DEFAULT_DESIGN_INSPECTOR_FEATURES: dict[str, bool] = {
    "table_design": True,
    "query_design": True,
    "query_active_sql": True,
    "query_legacy_sql": True,
    "where_used": True,
    "live_data_health": True,
}

ALL_DESIGN_INSPECTOR_FEATURES: tuple[str, ...] = tuple(DEFAULT_DESIGN_INSPECTOR_FEATURES.keys())

DEFAULT_DESIGN_INSPECTOR_CONFIG: dict[str, Any] = {
    "enabled": True,
    "min_role": "viewer",
    "features": dict(DEFAULT_DESIGN_INSPECTOR_FEATURES),
    "live_health_min_role": "editor",
    "max_health_scan_rows": 100000,
    "health_timeout_seconds": 5,
    "hide_tables": [],
    "hide_queries": [],
    "hide_min_max_columns": [],
}


@dataclass(frozen=True)
class DesignInspectorConfig:
    """Resolved per-database Read-Only Design Inspector configuration."""

    enabled: bool = True
    min_role: str = "viewer"
    features: dict[str, bool] = field(default_factory=lambda: dict(DEFAULT_DESIGN_INSPECTOR_FEATURES))
    live_health_min_role: str = "editor"
    max_health_scan_rows: int = 100000
    health_timeout_seconds: int = 5
    hide_tables: tuple[str, ...] = ()
    hide_queries: tuple[str, ...] = ()
    hide_min_max_columns: tuple[str, ...] = ()

    def _has_role(self, user_role: str, required_role: str) -> bool:
        return ROLE_RANK.get(user_role.lower(), 0) >= ROLE_RANK.get(required_role.lower(), 1)

    def is_feature_enabled(self, feature_key: str) -> bool:
        if not self.enabled:
            return False
        return bool(self.features.get(feature_key, False))

    def can_view_design(self, user_role: str) -> bool:
        return self.enabled and self._has_role(user_role, self.min_role)

    def can_view_table(self, table_slug: str, user_role: str) -> bool:
        return (
            self.can_view_design(user_role)
            and self.is_feature_enabled("table_design")
            and table_slug not in self.hide_tables
        )

    def can_view_query(self, query_slug: str, user_role: str) -> bool:
        return (
            self.can_view_design(user_role)
            and self.is_feature_enabled("query_design")
            and query_slug not in self.hide_queries
        )

    def can_run_live_health(self, user_role: str) -> bool:
        return (
            self.can_view_design(user_role)
            and self.is_feature_enabled("live_data_health")
            and self._has_role(user_role, self.live_health_min_role)
        )

    def is_min_max_masked(self, table_slug: str, attr_name: str) -> bool:
        key = f"{table_slug}.{attr_name}".lower()
        return any(x.lower() == key or x.lower() == attr_name.lower() for x in self.hide_min_max_columns)

    def to_dict(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "min_role": self.min_role,
            "features": dict(self.features),
            "live_health_min_role": self.live_health_min_role,
            "max_health_scan_rows": self.max_health_scan_rows,
            "health_timeout_seconds": self.health_timeout_seconds,
            "hide_tables": list(self.hide_tables),
            "hide_queries": list(self.hide_queries),
            "hide_min_max_columns": list(self.hide_min_max_columns),
        }


def _merge_layer(base: dict[str, Any], layer: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    merged_feats = dict(base.get("features") or DEFAULT_DESIGN_INSPECTOR_FEATURES)
    for k, v in layer.items():
        if k == "features" and isinstance(v, dict):
            for fk, fv in v.items():
                if fk in DEFAULT_DESIGN_INSPECTOR_FEATURES:
                    merged_feats[fk] = bool(fv)
        elif k in (
            "enabled",
            "min_role",
            "live_health_min_role",
            "max_health_scan_rows",
            "health_timeout_seconds",
            "hide_tables",
            "hide_queries",
            "hide_min_max_columns",
        ):
            merged[k] = v
    merged["features"] = merged_feats
    return merged


def load_design_inspector_config(
    compiled_config: dict[str, Any] | None = None,
    *,
    app_dir: Path | str | None = None,
    env_override_var: str = "DESIGN_INSPECTOR_CONFIG_PATH",
) -> DesignInspectorConfig:
    """Resolve effective config: factory defaults -> compiled ir_overrides -> runtime JSON -> env."""
    cfg = _merge_layer(DEFAULT_DESIGN_INSPECTOR_CONFIG, compiled_config or {})

    runtime_candidates: list[Path] = []
    if app_dir is not None:
        runtime_candidates.append(Path(app_dir) / "design_inspector_config.json")
    env_path = os.environ.get(env_override_var, "").strip()
    if env_path:
        runtime_candidates.append(Path(env_path))

    for rpath in runtime_candidates:
        if rpath.is_file():
            try:
                raw = json.loads(rpath.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    layer = raw.get("design_inspector", raw) if isinstance(raw.get("design_inspector"), dict) else raw
                    cfg = _merge_layer(cfg, layer)
            except (OSError, json.JSONDecodeError):
                pass

    min_role = str(cfg.get("min_role") or "viewer").lower()
    if min_role not in ROLE_RANK:
        min_role = "viewer"
    health_role = str(cfg.get("live_health_min_role") or "editor").lower()
    if health_role not in ROLE_RANK:
        health_role = "editor"

    return DesignInspectorConfig(
        enabled=bool(cfg.get("enabled", True)),
        min_role=min_role,
        features={k: bool(cfg["features"].get(k, v)) for k, v in DEFAULT_DESIGN_INSPECTOR_FEATURES.items()},
        live_health_min_role=health_role,
        max_health_scan_rows=max(100, int(cfg.get("max_health_scan_rows", 100000))),
        health_timeout_seconds=max(1, int(cfg.get("health_timeout_seconds", 5))),
        hide_tables=tuple(str(x) for x in (cfg.get("hide_tables") or [])),
        hide_queries=tuple(str(x) for x in (cfg.get("hide_queries") or [])),
        hide_min_max_columns=tuple(str(x) for x in (cfg.get("hide_min_max_columns") or [])),
    )


def build_design_capabilities(cfg: DesignInspectorConfig, user_role: str) -> dict[str, Any]:
    """Return UI capabilities dict consumed by ui_shell/base.html for the Home Ribbon View switcher."""
    can_any = cfg.can_view_design(user_role)
    return {
        "enabled": can_any and (cfg.is_feature_enabled("table_design") or cfg.is_feature_enabled("query_design")),
        "table_design": can_any and cfg.is_feature_enabled("table_design"),
        "query_design": can_any and cfg.is_feature_enabled("query_design"),
        "query_sql": can_any and (cfg.is_feature_enabled("query_active_sql") or cfg.is_feature_enabled("query_legacy_sql")),
        "live_data_health": cfg.can_run_live_health(user_role),
        "hide_tables": list(cfg.hide_tables),
        "hide_queries": list(cfg.hide_queries),
    }
