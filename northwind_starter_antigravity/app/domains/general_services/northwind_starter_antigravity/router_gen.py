# AUTO-GENERATED FROM APP_IR.json by scripts/generate_from_ir.py — DO NOT HAND-EDIT.

"""Thin deployment-neutral FastAPI APIRouter for northwind_starter_antigravity (/apps/general_services/northwind_starter_antigravity) bound to ui_shell.runtime."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends
from sqlalchemy.orm import Session


def _ensure_ui_shell() -> None:
    import sys
    from pathlib import Path

    for _base in (Path.cwd(), *Path(__file__).resolve().parents):
        _cand = _base / "ui-shell-ref"
        if _cand.is_dir():
            _parent = str(_cand.resolve().parent)
            if _parent not in sys.path:
                sys.path.insert(0, _parent)
            return


_ensure_ui_shell()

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

APP_SLUG = "northwind_starter_antigravity"
APP_TITLE = "Northwind Traders Starter Edition 2.5"
MOUNT_PREFIX = "/apps/general_services/northwind_starter_antigravity"
APP_DIR = Path(__file__).resolve().parent

_RUNTIME_META: dict[str, Any] = load_runtime_meta(APP_DIR)
FIRST_TABLE_SLUG: str = str(_RUNTIME_META.get("first_table_slug") or "")
STARTUP_FORM_SLUG: str = str(_RUNTIME_META.get("startup_form_slug") or "")
STARTUP_PREFERENCE: dict[str, Any] | None = _RUNTIME_META.get("startup_preference")
SHOW_DOCUMENT_TABS: bool = bool(_RUNTIME_META.get("show_document_tabs", True))
TABLE_META: dict[str, dict[str, Any]] = _RUNTIME_META.get("tables", {})
RELATIONS_META: list[dict[str, Any]] = _RUNTIME_META.get("relations", [])
FORM_META: dict[str, dict[str, Any]] = _RUNTIME_META.get("forms", {})
MACRO_META: dict[str, dict[str, Any]] = _RUNTIME_META.get("macros", {})
EXTERNAL_DATA_CONFIG: dict[str, Any] = _RUNTIME_META.get("external_data", {})
DESIGN_INSPECTOR_CONFIG: dict[str, Any] = _RUNTIME_META.get("design_inspector", {})
TABLE_DESIGN_META: dict[str, dict[str, Any]] = _RUNTIME_META.get("table_design", {})
QUERY_DESIGN_META: dict[str, dict[str, Any]] = _RUNTIME_META.get("query_design", {})
WHERE_USED_META: dict[str, dict[str, list[dict[str, str]]]] = _RUNTIME_META.get("where_used", {})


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
    domain="general_services",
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
