"""Deployment-neutral FastAPI sub-router attaching Read-Only MS Access Design Inspector routes."""

from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy.orm import Session

from .config import (
    DesignInspectorConfig,
    build_design_capabilities,
    load_design_inspector_config,
)
from .health import compute_table_health


def attach_design_inspector_routes(
    router: APIRouter,
    *,
    app_slug: str,
    app_title: str,
    mount_prefix: str,
    app_dir: Path,
    compiled_config: dict[str, Any] | None,
    templates: Any,
    table_design_meta: dict[str, dict[str, Any]],
    query_design_meta: dict[str, dict[str, Any]],
    where_used_meta: dict[str, dict[str, list[dict[str, str]]]],
    models_registry: dict[str, Any],
    get_db: Callable[..., Any],
    require_viewer: Callable[..., Any],
    nav_groups_fn: Callable[[str], dict[str, list[dict[str, Any]]]],
    nav_categories_fn: Callable[[str], dict[str, Any]] | None = None,
    external_data_menu_fn: Callable[[str], list[dict[str, Any]]] | None = None,
    show_document_tabs: bool = True,
) -> Callable[[], DesignInspectorConfig]:
    """Attach strictly read-only /design/* endpoints onto an app's APIRouter.

    Returns a zero-arg callable resolving live DesignInspectorConfig (honoring runtime JSON overrides).
    """
    DbSession = Annotated[Session, Depends(get_db)]
    ViewerUser = Annotated[Any, Depends(require_viewer)]

    def get_effective_config() -> DesignInspectorConfig:
        return load_design_inspector_config(compiled_config, app_dir=app_dir)

    def _base_ctx(
        request: Request,
        user: Any,
        cfg: DesignInspectorConfig,
        *,
        active_nav_slug: str = "",
        extra: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        is_htmx = request.headers.get("HX-Request", "").lower() == "true"
        ctx: dict[str, Any] = {
            "request": request,
            "app_slug": app_slug,
            "app_title": app_title,
            "app_home_url": f"{mount_prefix}/",
            "mount_prefix": mount_prefix,
            "current_user": user,
            "nav_groups": nav_groups_fn(user.role),
            "nav_categories": nav_categories_fn(user.role) if nav_categories_fn else None,
            "external_data_menu": external_data_menu_fn(user.role) if external_data_menu_fn else [],
            "design_inspector_caps": build_design_capabilities(cfg, user.role),
            "show_document_tabs": show_document_tabs,
            "active_nav_slug": active_nav_slug,
            "is_htmx_partial": is_htmx,
            "di_cfg": cfg,
        }
        if extra:
            ctx.update(extra)
        return ctx

    @router.get("/design/config")
    def design_inspector_config_json(user: ViewerUser) -> JSONResponse:
        cfg = get_effective_config()
        return JSONResponse(
            {
                "app_slug": app_slug,
                "config": cfg.to_dict(),
                "capabilities": build_design_capabilities(cfg, user.role),
            }
        )

    @router.get("/design/tables/{table_slug}", response_class=HTMLResponse)
    def design_table_view(table_slug: str, request: Request, user: ViewerUser) -> Response:
        cfg = get_effective_config()
        if not cfg.can_view_table(table_slug, user.role):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Table Design View is disabled or restricted for your role.",
            )
        tdesign = table_design_meta.get(table_slug)
        if not tdesign:
            raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")

        # Build inbound FK list (child tables referencing this table)
        inbound_fks: list[dict[str, str]] = []
        for other_slug, other_meta in table_design_meta.items():
            for fk in other_meta.get("foreign_keys", []):
                if fk.get("parent_slug") == table_slug:
                    pair = (fk.get("columns") or [{}])[0]
                    inbound_fks.append(
                        {
                            "child_slug": other_slug,
                            "child_title": str(other_meta.get("title") or other_slug),
                            "child_col": str(pair.get("child_col") or ""),
                            "parent_col": str(pair.get("parent_col") or ""),
                            "on_delete": str(fk.get("on_delete") or "SET NULL"),
                        }
                    )

        used_by = (where_used_meta.get("tables") or {}).get(table_slug, []) if cfg.is_feature_enabled("where_used") else []
        ctx = _base_ctx(
            request,
            user,
            cfg,
            active_nav_slug=table_slug,
            extra={
                "tdesign": tdesign,
                "inbound_fks": inbound_fks,
                "used_by": used_by,
                "can_run_health": cfg.can_run_live_health(user.role),
                "datasheet_url": f"{mount_prefix}/tables/{table_slug}",
            },
        )
        return templates.TemplateResponse(request, "ui_shell/design_inspector/table_design.html", ctx)

    @router.get("/design/tables/{table_slug}/health", response_class=HTMLResponse)
    def design_table_health_partial(
        table_slug: str,
        request: Request,
        db: DbSession,
        user: ViewerUser,
    ) -> Response:
        cfg = get_effective_config()
        if not cfg.can_view_table(table_slug, user.role) or not cfg.can_run_live_health(user.role):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Live Data Health is disabled or requires a higher role.",
            )
        tdesign = table_design_meta.get(table_slug)
        model = models_registry.get(table_slug)
        if not tdesign or model is None:
            raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")

        health = compute_table_health(
            db,
            table_slug=table_slug,
            model=model,
            table_design=tdesign,
            models_registry=models_registry,
            cfg=cfg,
        )
        return templates.TemplateResponse(
            request,
            "ui_shell/design_inspector/table_health_partial.html",
            {
                "request": request,
                "health": health,
                "tdesign": tdesign,
                "mount_prefix": mount_prefix,
            },
        )

    @router.get("/design/queries/{query_slug}", response_class=HTMLResponse)
    def design_query_view(query_slug: str, request: Request, user: ViewerUser) -> Response:
        cfg = get_effective_config()
        if not cfg.can_view_query(query_slug, user.role):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Query Design View is disabled or restricted for your role.",
            )
        qdesign = query_design_meta.get(query_slug)
        if not qdesign:
            raise HTTPException(status_code=404, detail=f"Unknown query: {query_slug}")

        # Build source table/query field previews for the top Joins Diagram
        source_cards: list[dict[str, Any]] = []
        design_ir = qdesign.get("design") or {}
        for src in design_ir.get("sources") or []:
            sslug = src.get("slug", "")
            if src.get("kind") == "table" and sslug in table_design_meta:
                tmeta = table_design_meta[sslug]
                cols = [
                    {
                        "label": c["label"],
                        "is_pk": bool(c.get("is_pk")),
                        "is_fk": bool(c.get("is_fk")),
                        "type": c.get("access_type") or c.get("py_type", ""),
                    }
                    for c in tmeta.get("columns", [])[:14]
                ]
                open_url = f"{mount_prefix}/tables/{sslug}"
                tab_kind = "tables"
            else:
                cols = [{"label": "(Query Output Columns)", "is_pk": False, "is_fk": False, "type": "Query"}]
                open_url = f"{mount_prefix}/queries/{sslug}"
                tab_kind = "queries"
            source_cards.append(
                {
                    "name": src.get("name") or sslug,
                    "alias": src.get("alias") or src.get("name") or sslug,
                    "slug": sslug,
                    "kind": src.get("kind") or "table",
                    "tab_kind": tab_kind,
                    "open_url": open_url,
                    "columns": cols,
                }
            )

        requested_view = (request.query_params.get("view") or "design").lower()
        show_active_sql = cfg.is_feature_enabled("query_active_sql")
        show_legacy_sql = cfg.is_feature_enabled("query_legacy_sql")
        default_tab = "sql" if (requested_view == "sql" and (show_active_sql or show_legacy_sql)) else (
            "sql" if design_ir.get("qbe_parse_fallback") and (show_active_sql or show_legacy_sql) else "qbe"
        )
        used_by = (where_used_meta.get("queries") or {}).get(query_slug, []) if cfg.is_feature_enabled("where_used") else []

        ctx = _base_ctx(
            request,
            user,
            cfg,
            active_nav_slug=query_slug,
            extra={
                "qdesign": qdesign,
                "design_ir": design_ir,
                "source_cards": source_cards,
                "used_by": used_by,
                "show_active_sql": show_active_sql,
                "show_legacy_sql": show_legacy_sql,
                "default_tab": default_tab,
                "datasheet_url": f"{mount_prefix}/queries/{query_slug}",
            },
        )
        return templates.TemplateResponse(request, "ui_shell/design_inspector/query_design.html", ctx)

    return get_effective_config
