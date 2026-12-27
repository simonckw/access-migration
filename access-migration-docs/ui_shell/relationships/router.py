"""FastAPI APIRouter helper attaching GET /relationships (Read-Only ERD per ASM-05 / FIND-040)."""

# NOTE: Intentionally omit `from __future__ import annotations` so FastAPI evaluates
# local `Annotated[..., Depends(require_viewer)]` annotations eagerly on Python 3.12+.

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates


def attach_relationships_route(
    router: APIRouter,
    *,
    app_slug: str,
    app_title: str,
    mount_prefix: str,
    templates: Jinja2Templates,
    table_meta: dict[str, dict[str, Any]],
    relations_meta: list[dict[str, Any]],
    require_viewer: Callable[..., Any],
    nav_groups_fn: Callable[[str], dict[str, list[dict[str, Any]]]],
    nav_categories_fn: Callable[[str], dict[str, Any]] | None = None,
    external_data_menu_fn: Callable[[str], list[dict[str, Any]]] | None = None,
    show_document_tabs: bool = True,
) -> None:
    """Mount read-only GET /relationships onto a database module's APIRouter."""
    ViewerUser = Annotated[Any, Depends(require_viewer)]

    @router.get("/relationships", response_class=HTMLResponse)
    def relationships_view(
        request: Request,
        user: ViewerUser,
    ) -> Response:
        is_htmx = request.headers.get("HX-Request", "").lower() == "true"
        tables_payload = []
        for tslug, tmeta in table_meta.items():
            fk_cols = {
                str(r.get("child_col", "")).lower()
                for r in relations_meta
                if r.get("child_table_slug") == tslug
            }
            cols = [
                {
                    "attr_name": c["attr_name"],
                    "label": c["label"],
                    "py_type": c["py_type"],
                    "is_pk": bool(c.get("is_pk")),
                    "is_fk": c["attr_name"].lower() in fk_cols,
                }
                for c in tmeta.get("columns", [])
            ]
            tables_payload.append(
                {
                    "slug": tslug,
                    "title": tmeta.get("title") or tslug,
                    "url": f"{mount_prefix}/tables/{tslug}",
                    "columns": cols,
                }
            )
        ctx = {
            "request": request,
            "app_slug": app_slug,
            "app_title": app_title,
            "app_home_url": f"{mount_prefix}/",
            "mount_prefix": mount_prefix,
            "current_user": user,
            "nav_groups": nav_groups_fn(user.role),
            "nav_categories": nav_categories_fn(user.role) if nav_categories_fn else None,
            "external_data_menu": external_data_menu_fn(user.role) if external_data_menu_fn else [],
            "show_document_tabs": show_document_tabs,
            "active_nav_slug": "relationships",
            "is_htmx_partial": is_htmx,
            "rel_tables": tables_payload,
            "rel_edges": relations_meta,
        }
        return templates.TemplateResponse(request, "ui_shell/relationships.html", ctx)
