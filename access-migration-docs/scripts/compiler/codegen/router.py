"""Compact app_runtime_meta_gen.json builder & thin router_gen.py generator (FIND-080)."""

from __future__ import annotations

import json
from typing import Any

from .common import GEN_HEADER, UI_SHELL_BOOTSTRAP
from .schemas import _parse_access_default_literal


def build_runtime_meta(ir: dict[str, Any]) -> dict[str, Any]:
    """Assemble compact declarative runtime metadata loaded by router_gen.py and report_service_gen.py."""
    app_info = ir["app"]
    first_table_slug = ir["tables"][0]["slug"] if ir["tables"] else ""
    startup_form_slug = str(app_info.get("startup_form") or "").strip() or None
    startup_preference = (
        app_info.get("startup_preference") if isinstance(app_info.get("startup_preference"), dict) else None
    )

    table_meta: dict[str, Any] = {}
    for tbl in ir["tables"]:
        table_meta[tbl["slug"]] = {
            "slug": tbl["slug"],
            "title": tbl["legacy_name"],
            "pk_attr": tbl["pk_columns"][0].lower(),
            "readonly": tbl["readonly"],
            "columns": [
                {
                    "attr_name": c["attr_name"],
                    "label": c["label"],
                    "py_type": c["py_type"],
                    "is_pk": c["is_pk"],
                    "is_identity": c["is_identity"],
                    "is_free_text": c["is_free_text"],
                    "boolean_neg1_to_1": c["boolean_neg1_to_1"],
                    "nullable": c["nullable"],
                    "value_list": c["value_list"],
                    "default_value": _parse_access_default_literal(
                        c.get("default_value"), c["py_type"], c["boolean_neg1_to_1"]
                    ),
                }
                for c in tbl["columns"]
            ],
        }

    form_meta: dict[str, Any] = {}
    for f in ir.get("objects", {}).get("forms", []):
        lookups: dict[str, dict[str, str]] = {}
        for c in f.get("controls", []):
            if c.get("attr_name") and c.get("lookup_source"):
                lookups[c["attr_name"]] = c["lookup_source"]
        form_meta[f["slug"]] = {
            "slug": f["slug"],
            "legacy_name": f["legacy_name"],
            "label": f["label"],
            "resolved_table_slug": f.get("resolved_table_slug"),
            "resolved_query_slug": f.get("resolved_query_slug"),
            "is_continuous": f.get("is_continuous", False),
            "layout_mode": f.get("layout_mode", "grid"),
            "default_view": f.get("default_view", 0),
            "split_form_orientation": f.get("split_form_orientation", 1),
            "allow_edits": f.get("allow_edits", True),
            "allow_additions": f.get("allow_additions", True),
            "allow_deletions": f.get("allow_deletions", True),
            "tabs": f.get("tabs", []),
            "lookup_sources": lookups,
            "option_group_modes": f.get("option_group_modes"),
        }

    tbl_slug_by_target = {t["target_table"].upper(): t["slug"] for t in ir["tables"]}
    tbl_legacy_by_target = {t["target_table"].upper(): t["legacy_name"] for t in ir["tables"]}
    relations_meta: list[dict[str, Any]] = []
    for tbl in ir["tables"]:
        for fk in tbl.get("foreign_keys", []):
            p_upper = str(fk.get("parent_table") or "").upper()
            p_slug = tbl_slug_by_target.get(p_upper)
            if not p_slug:
                continue
            for fc in fk.get("columns", []):
                relations_meta.append(
                    {
                        "name": fk.get("name") or f"FK_{tbl['slug']}_{p_slug}",
                        "parent_table": fk.get("parent_legacy_table") or tbl_legacy_by_target.get(p_upper, p_slug),
                        "parent_table_slug": p_slug,
                        "parent_col": str(fc.get("parent_col") or "id").lower(),
                        "child_table": tbl["legacy_name"],
                        "child_table_slug": tbl["slug"],
                        "child_col": str(fc.get("child_col") or "").lower(),
                        "on_delete": fk.get("on_delete") or "",
                    }
                )

    table_design_meta: dict[str, Any] = {}
    for tbl in ir["tables"]:
        fk_child_cols = {
            str(fc.get("child_col") or "").lower()
            for fk in tbl.get("foreign_keys", [])
            for fc in fk.get("columns", [])
        }
        rtrim_set = {str(x).upper() for x in tbl.get("rtrim_columns", [])}
        table_design_meta[tbl["slug"]] = {
            "slug": tbl["slug"],
            "title": tbl["legacy_name"],
            "target_table": tbl["target_table"],
            "readonly": tbl["readonly"],
            "synthetic_pk": tbl.get("synthetic_pk", False),
            "table_validation_rule": tbl.get("table_validation_rule"),
            "table_validation_text": tbl.get("table_validation_text"),
            "excluded_columns": tbl.get("excluded_columns", []),
            "rtrim_columns": tbl.get("rtrim_columns", []),
            "indexes": tbl.get("indexes", []),
            "foreign_keys": [
                {
                    **fk,
                    "parent_slug": tbl_slug_by_target.get(str(fk.get("parent_table") or "").upper()),
                }
                for fk in tbl.get("foreign_keys", [])
            ],
            "columns": [
                {
                    "legacy_name": c["legacy_name"],
                    "target_col": c["target_col"],
                    "attr_name": c["attr_name"],
                    "label": c["label"],
                    "jet_type": c["jet_type"],
                    "access_type": c["access_type"],
                    "oracle_type": c["oracle_type"],
                    "py_type": c["py_type"],
                    "max_length": c.get("max_length"),
                    "nullable": c["nullable"],
                    "is_pk": c["is_pk"],
                    "is_fk": c["target_col"].lower() in fk_child_cols or c["attr_name"].lower() in fk_child_cols,
                    "is_identity": c["is_identity"],
                    "is_free_text": c.get("is_free_text", False),
                    "is_rtrim": c["target_col"].upper() in rtrim_set,
                    "boolean_neg1_to_1": c.get("boolean_neg1_to_1", False),
                    "is_hyperlink": c.get("is_hyperlink", False),
                    "append_only": c.get("append_only", False),
                    "default_value": c.get("default_value"),
                    "validation_rule": c.get("validation_rule"),
                    "validation_text": c.get("validation_text"),
                    "input_mask": c.get("input_mask"),
                    "format": c.get("format"),
                    "decimal_places": c.get("decimal_places"),
                    "limit_to_list": c.get("limit_to_list", False),
                    "allow_zero_length": c.get("allow_zero_length", False),
                    "description": c.get("description"),
                    "row_source_type": c.get("row_source_type"),
                    "row_source": c.get("row_source"),
                    "value_list": c.get("value_list", []),
                    "column_widths_twips": c.get("column_widths_twips", []),
                    "column_hidden": c.get("column_hidden", False),
                }
                for c in tbl["columns"]
            ],
        }

    query_design_meta: dict[str, Any] = {}
    for q in ir.get("objects", {}).get("queries", []):
        query_design_meta[q["slug"]] = {
            "slug": q["slug"],
            "label": q["label"],
            "lane": q["lane"],
            "kind": q["kind"],
            "description": q.get("description"),
            "is_passthrough": q.get("is_passthrough", False),
            "referenced_tables": q.get("referenced_tables", []),
            "detected_traps": q.get("detected_traps", []),
            "raw_sql": q.get("raw_sql", ""),
            "transpiled_sql": q.get("transpiled_sql", ""),
            "design": q.get("design") or {},
        }

    return {
        "first_table_slug": first_table_slug,
        "startup_form_slug": startup_form_slug,
        "startup_preference": startup_preference,
        "show_document_tabs": bool(app_info.get("document_tabs", True)),
        "tables": table_meta,
        "forms": form_meta,
        "macros": {m["slug"]: m for m in ir.get("objects", {}).get("macros", [])},
        "reports": {r["slug"]: r for r in ir.get("objects", {}).get("reports", [])},
        "relations": relations_meta,
        "table_design": table_design_meta,
        "query_design": query_design_meta,
        "where_used": ir.get("where_used", {}),
        "external_data": ir.get("external_data", {}),
        "design_inspector": ir.get("design_inspector", {}),
    }


def serialize_runtime_meta(ir: dict[str, Any]) -> str:
    return json.dumps(build_runtime_meta(ir), indent=2, default=str) + "\n"


def generate_router(ir: dict[str, Any]) -> str:
    app_info = ir["app"]
    slug = app_info["slug"]
    domain = app_info["domain"]
    prefix = app_info["mount_prefix"]
    display_name = app_info["display_name"]
    return (
        GEN_HEADER
        + f'''"""Thin deployment-neutral FastAPI APIRouter for {slug} ({prefix}) bound to ui_shell.runtime."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends
from sqlalchemy.orm import Session

{UI_SHELL_BOOTSTRAP}
from ui_shell.runtime import (  # type: ignore[import-not-found]
    CSRF_COOKIE_NAME,
    CurrentUser,
    create_app_router,
    get_current_user,
    load_runtime_meta,
    make_role_dependency,
    verify_csrf,
)
from ui_shell.runtime import attach_csrf_cookie as _attach_csrf_cookie  # type: ignore[import-not-found]
from ui_shell.runtime import ensure_csrf_token as _ensure_csrf_token  # type: ignore[import-not-found]

from . import (
    crud_service_gen,
    models_gen,
    nav_registry,
    queries,
    queries_gen,
    schemas_gen,
)
from .services import report_service_gen

APP_SLUG = "{slug}"
APP_TITLE = "{display_name}"
MOUNT_PREFIX = "{prefix}"
APP_DIR = Path(__file__).resolve().parent

_RUNTIME_META: dict[str, Any] = load_runtime_meta(APP_DIR)
FIRST_TABLE_SLUG: str = str(_RUNTIME_META.get("first_table_slug") or "")
STARTUP_FORM_SLUG: str = str(_RUNTIME_META.get("startup_form_slug") or "")
STARTUP_PREFERENCE: dict[str, Any] | None = _RUNTIME_META.get("startup_preference")
SHOW_DOCUMENT_TABS: bool = bool(_RUNTIME_META.get("show_document_tabs", True))
TABLE_META: dict[str, dict[str, Any]] = _RUNTIME_META.get("tables", {{}})
RELATIONS_META: list[dict[str, Any]] = _RUNTIME_META.get("relations", [])
FORM_META: dict[str, dict[str, Any]] = _RUNTIME_META.get("forms", {{}})
MACRO_META: dict[str, dict[str, Any]] = _RUNTIME_META.get("macros", {{}})
EXTERNAL_DATA_CONFIG: dict[str, Any] = _RUNTIME_META.get("external_data", {{}})
DESIGN_INSPECTOR_CONFIG: dict[str, Any] = _RUNTIME_META.get("design_inspector", {{}})
TABLE_DESIGN_META: dict[str, dict[str, Any]] = _RUNTIME_META.get("table_design", {{}})
QUERY_DESIGN_META: dict[str, dict[str, Any]] = _RUNTIME_META.get("query_design", {{}})
WHERE_USED_META: dict[str, dict[str, list[dict[str, str]]]] = _RUNTIME_META.get("where_used", {{}})


def get_db() -> Generator[Session, None, None]:
    """Dependency placeholder overridden by the host FastAPI container (TOOL-03 Sec. 2a)."""
    raise RuntimeError("get_db dependency must be overridden by the host application container.")


def require_role(min_role: str):
    return make_role_dependency(min_role, nav_registry.ROLE_RANK)


DbSession = Annotated[Session, Depends(get_db)]
ViewerUser = Annotated[CurrentUser, Depends(require_role("viewer"))]
EditorUser = Annotated[CurrentUser, Depends(require_role("editor"))]
CsrfGuard = Annotated[None, Depends(verify_csrf)]


def _load_domain_service() -> Any | None:
    try:
        from .services import domain_service as _ds

        return _ds
    except ImportError:
        return None


_BUNDLE = create_app_router(
    app_dir=APP_DIR,
    app_slug=APP_SLUG,
    domain="{domain}",
    app_title=APP_TITLE,
    mount_prefix=MOUNT_PREFIX,
    meta=_RUNTIME_META,
    get_db=get_db,
    models_mod=models_gen,
    schemas_mod=schemas_gen,
    queries_gen_mod=queries_gen,
    queries_mod=queries,
    crud_mod=crud_service_gen,
    report_mod=report_service_gen,
    nav_registry_mod=nav_registry,
    domain_service_loader=_load_domain_service,
)

router = _BUNDLE.router
templates = _BUNDLE.templates
_get_external_data_menu = _BUNDLE.get_external_data_menu
_get_design_inspector_caps = _BUNDLE.get_design_inspector_caps
register_form_context_hook = _BUNDLE.register_form_context_hook
_render_form_response = _BUNDLE.render_form_response

__all__ = [
    "APP_DIR",
    "APP_SLUG",
    "APP_TITLE",
    "CSRF_COOKIE_NAME",
    "DESIGN_INSPECTOR_CONFIG",
    "EXTERNAL_DATA_CONFIG",
    "FIRST_TABLE_SLUG",
    "FORM_META",
    "MACRO_META",
    "MOUNT_PREFIX",
    "QUERY_DESIGN_META",
    "RELATIONS_META",
    "SHOW_DOCUMENT_TABS",
    "STARTUP_FORM_SLUG",
    "STARTUP_PREFERENCE",
    "TABLE_DESIGN_META",
    "TABLE_META",
    "WHERE_USED_META",
    "CsrfGuard",
    "CurrentUser",
    "DbSession",
    "EditorUser",
    "ViewerUser",
    "_attach_csrf_cookie",
    "_ensure_csrf_token",
    "_get_design_inspector_caps",
    "_get_external_data_menu",
    "_render_form_response",
    "get_current_user",
    "get_db",
    "nav_registry",
    "register_form_context_hook",
    "require_role",
    "router",
    "templates",
    "verify_csrf",
]
'''
    )
