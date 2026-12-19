"""Deployment-neutral FastAPI sub-router attaching MS Access External Data endpoints to any migrated app."""

import json
import os
import smtplib
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Any

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .config import (
    EXPORT_FORMAT_TO_FUNC,
    IMPORT_FORMAT_TO_FUNC,
    ExternalDataConfig,
    build_external_data_menu,
    load_external_data_config,
)
from .exporters import build_mailto_url, export_dataset, send_smtp_attachment
from .importers import ImportParseError, commit_staged_import, stage_import_preview
from .spec_store import LocalFolderSpecStore, SpecStoreError, validate_spec_payload


def _collect_export_dataset(
    db: Session,
    *,
    object_type: str,
    object_slug: str,
    max_rows: int,
    table_meta: dict[str, dict[str, Any]],
    query_meta: dict[str, dict[str, Any]],
    report_meta: dict[str, dict[str, Any]],
    queries_mod: Any,
    schemas_mod: Any,
    report_mod: Any,
) -> tuple[str, list[dict[str, str]], list[dict[str, Any]]]:
    if object_type == "table":
        tmeta = table_meta.get(object_slug)
        if not tmeta:
            raise HTTPException(status_code=404, detail=f"Unknown table: {object_slug}")
        rows_orm, _ = queries_mod.query_table_page(db, object_slug, page=1, size=max_rows)
        out_schema = schemas_mod.SCHEMA_REGISTRY[object_slug]["out"]
        rows = [out_schema.model_validate(r).model_dump(mode="json") for r in rows_orm]
        cols = [{"key": c["attr_name"], "label": str(c["label"])} for c in tmeta["columns"]]
        return str(tmeta["title"]), cols, rows

    if object_type == "query":
        qmeta = query_meta.get(object_slug)
        if not qmeta:
            raise HTTPException(status_code=404, detail=f"Unknown query: {object_slug}")
        cols_raw, rows_raw, _note = queries_mod.execute_saved_query(db, object_slug, limit=max_rows)
        cols = [{"key": c, "label": c} for c in cols_raw]
        return str(qmeta["label"]), cols, rows_raw

    if object_type == "report":
        rmeta = report_meta.get(object_slug)
        if not rmeta:
            raise HTTPException(status_code=404, detail=f"Unknown report: {object_slug}")
        ctx = report_mod.build_report_context(db, object_slug)
        raw_cols = ctx["columns"] if isinstance(ctx, dict) else ctx.columns
        raw_bands = ctx["bands"] if isinstance(ctx, dict) else ctx.bands
        raw_title = ctx["title"] if isinstance(ctx, dict) else ctx.title
        cols = [{"key": c["attr_name"], "label": str(c["label"])} for c in raw_cols]
        flat_rows: list[dict[str, Any]] = []
        for band in raw_bands:
            band_rows = band["rows"] if isinstance(band, dict) else band.rows
            flat_rows.extend(band_rows)
            if len(flat_rows) >= max_rows:
                flat_rows = flat_rows[:max_rows]
                break
        return str(raw_title), cols, flat_rows

    raise HTTPException(status_code=400, detail=f"Unsupported export object_type: {object_type}")


def attach_external_data_routes(
    router: APIRouter,
    *,
    app_slug: str,
    app_title: str,
    mount_prefix: str,
    app_dir: Path,
    compiled_config: dict[str, Any] | None,
    templates: Any,
    table_meta: dict[str, dict[str, Any]],
    query_meta: dict[str, dict[str, Any]],
    report_meta: dict[str, dict[str, Any]],
    get_db: Callable[..., Any],
    require_viewer: Callable[..., Any],
    require_editor: Callable[..., Any],
    verify_csrf: Callable[..., Any],
    queries_mod: Any,
    crud_mod: Any,
    schemas_mod: Any,
    models_mod: Any,
    report_mod: Any,
    nav_filter_fn: Callable[[str], dict[str, list[dict[str, Any]]]],
    ensure_csrf_fn: Callable[[Request], str],
    attach_csrf_fn: Callable[[Response, str], Response],
    nav_categories_fn: Callable[[str], dict[str, Any]] | None = None,
) -> Callable[[], ExternalDataConfig]:
    """Attach all pre-implemented External Data routes to an app's APIRouter.

    Returns a zero-arg callable that resolves the live ExternalDataConfig (honoring runtime JSON overrides).
    """
    DbSession = Annotated[Session, Depends(get_db)]
    ViewerUser = Annotated[Any, Depends(require_viewer)]
    EditorUser = Annotated[Any, Depends(require_editor)]
    CsrfGuard = Annotated[None, Depends(verify_csrf)]

    def get_effective_config() -> ExternalDataConfig:
        return load_external_data_config(compiled_config, app_dir=app_dir)

    def _require_func(cfg: ExternalDataConfig, func_key: str) -> None:
        if not cfg.is_enabled(func_key):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"External Data function '{func_key}' is disabled for this application.",
            )

    def _spec_store(cfg: ExternalDataConfig) -> LocalFolderSpecStore:
        base = Path(cfg.server_spec_dir)
        if not base.is_absolute():
            base = (app_dir / base).resolve()
        return LocalFolderSpecStore(base, app_slug)

    def _base_ctx(
        request: Request,
        user: Any,
        cfg: ExternalDataConfig,
        *,
        active_nav_slug: str = "",
        extra: dict[str, Any] | None = None,
    ) -> tuple[dict[str, Any], str]:
        csrf_tok = ensure_csrf_fn(request)
        is_htmx = request.headers.get("HX-Request", "").lower() == "true"
        ctx: dict[str, Any] = {
            "request": request,
            "app_title": app_title,
            "app_slug": app_slug,
            "app_home_url": f"{mount_prefix}/",
            "mount_prefix": mount_prefix,
            "current_user": user,
            "nav_groups": nav_filter_fn(user.role),
            "nav_categories": nav_categories_fn(user.role) if nav_categories_fn else None,
            "external_data_menu": build_external_data_menu(cfg, mount_prefix=mount_prefix, user_role=user.role),
            "active_nav_slug": active_nav_slug,
            "csrf_token": csrf_tok,
            "is_htmx_partial": is_htmx,
            "ext_cfg": cfg,
        }
        if extra:
            ctx.update(extra)
        return ctx, csrf_tok

    def _exportable_objects(cfg: ExternalDataConfig) -> dict[str, list[dict[str, str]]]:
        return {
            "tables": [
                {"slug": s, "label": str(m["title"])}
                for s, m in table_meta.items()
                if cfg.is_object_exportable(s)
            ],
            "queries": [
                {"slug": s, "label": str(m["label"])}
                for s, m in query_meta.items()
                if cfg.is_object_exportable(s)
            ],
            "reports": [
                {"slug": s, "label": str(m["label"])}
                for s, m in report_meta.items()
                if cfg.is_object_exportable(s)
            ],
        }

    def _importable_tables(cfg: ExternalDataConfig) -> list[dict[str, Any]]:
        return [
            m
            for s, m in table_meta.items()
            if not m.get("readonly") and cfg.is_table_importable(s)
        ]

    # ---------- Diagnostic Config Endpoint ----------
    @router.get("/external-data/config")
    def external_data_config_json(user: ViewerUser) -> JSONResponse:
        cfg = get_effective_config()
        return JSONResponse(
            {
                "app_slug": app_slug,
                "config": cfg.to_dict(),
                "menu_sections": build_external_data_menu(cfg, mount_prefix=mount_prefix, user_role=user.role),
            }
        )

    # ---------- EXPORT WIZARD ----------
    @router.get("/external-data/export", response_class=HTMLResponse)
    def external_data_export_page(request: Request, user: ViewerUser) -> Response:
        cfg = get_effective_config()
        enabled_fmts = cfg.enabled_export_formats()
        if not cfg.enabled or not enabled_fmts:
            raise HTTPException(status_code=403, detail="All External Data export functions are disabled.")

        req_fmt = (request.query_params.get("format") or enabled_fmts[0]).lower()
        if req_fmt not in enabled_fmts:
            _require_func(cfg, EXPORT_FORMAT_TO_FUNC.get(req_fmt, f"export_{req_fmt}"))

        prefill_spec: dict[str, Any] = {}
        spec_slug = (request.query_params.get("spec") or "").strip()
        if spec_slug and cfg.is_enabled("saved_exports") and cfg.spec_storage_mode != "client_folder":
            loaded = _spec_store(cfg).get_spec("exports", spec_slug)
            if loaded:
                prefill_spec = loaded
                if loaded.get("format") in enabled_fmts:
                    req_fmt = str(loaded["format"])

        ctx, csrf_tok = _base_ctx(
            request,
            user,
            cfg,
            extra={
                "enabled_formats": enabled_fmts,
                "selected_format": req_fmt,
                "selected_object_type": prefill_spec.get("object_type") or request.query_params.get("object_type") or "table",
                "selected_object_slug": prefill_spec.get("object_slug") or request.query_params.get("object_slug") or "",
                "export_objects": _exportable_objects(cfg),
                "prefill_spec": prefill_spec,
                "email_result": None,
                "banner": None,
            },
        )
        resp = templates.TemplateResponse(request, "ui_shell/external_data/export_wizard.html", ctx)
        return attach_csrf_fn(resp, csrf_tok)

    @router.post("/external-data/export/run")
    async def external_data_export_run(
        request: Request,
        db: DbSession,
        user: ViewerUser,
        _csrf: CsrfGuard,
    ) -> Response:
        cfg = get_effective_config()
        form = dict(await request.form())
        fmt = str(form.get("format") or "excel").strip().lower()
        func_key = EXPORT_FORMAT_TO_FUNC.get(fmt)
        if not func_key:
            raise HTTPException(status_code=400, detail=f"Unknown export format: {fmt}")
        _require_func(cfg, func_key)

        obj_type = str(form.get("object_type") or "table").strip().lower()
        obj_slug = str(form.get("object_slug") or "").strip()
        if not obj_slug or not cfg.is_object_exportable(obj_slug):
            raise HTTPException(status_code=403, detail=f"Object '{obj_slug}' is not authorized for export.")

        options: dict[str, Any] = {
            "delimiter": str(form.get("delimiter") or ","),
            "encoding": str(form.get("encoding") or "utf-8-sig"),
            "include_headers": str(form.get("include_headers", "1")) not in ("0", "false", "False"),
            "orientation": str(form.get("orientation") or "landscape"),
            "mail_merge_csv": str(form.get("mail_merge_csv") or "") in ("1", "true", "on"),
            "email_format": str(form.get("email_format") or "excel"),
            "email_to": str(form.get("email_to") or ""),
            "email_subject": str(form.get("email_subject") or ""),
        }

        # Optional: save export steps to host local folder
        if (
            str(form.get("save_spec") or "") in ("1", "true", "on")
            and cfg.is_enabled("saved_exports")
            and cfg.spec_storage_mode != "client_folder"
        ):
            spec_name = str(form.get("spec_name") or f"{obj_slug}_{fmt}_export").strip()
            try:
                _spec_store(cfg).save_spec(
                    "exports",
                    {
                        "name": spec_name,
                        "object_type": obj_type,
                        "object_slug": obj_slug,
                        "format": fmt,
                        "options": options,
                    },
                    actor=user.username,
                )
            except SpecStoreError:
                pass

        title, cols, rows = _collect_export_dataset(
            db,
            object_type=obj_type,
            object_slug=obj_slug,
            max_rows=cfg.max_export_rows,
            table_meta=table_meta,
            query_meta=query_meta,
            report_meta=report_meta,
            queries_mod=queries_mod,
            schemas_mod=schemas_mod,
            report_mod=report_mod,
        )

        if fmt == "email":
            att_fmt = options["email_format"] if options["email_format"] in ("excel", "csv", "pdf", "html") else "excel"
            payload_bytes, media_type, ext = export_dataset(
                att_fmt,
                title=title,
                app_slug=app_slug,
                object_slug=obj_slug,
                columns=cols,
                rows=rows,
                options=options,
            )
            subject = options["email_subject"] or f"{app_title} — {title} Export ({len(rows)} rows)"
            body = f"Attached/exported dataset '{title}' from {app_title} ({len(rows)} rows)."
            smtp_host = os.environ.get("SMTP_HOST", "").strip()
            smtp_sent = False
            smtp_note = ""
            if smtp_host and options["email_to"] and str(form.get("send_via_smtp") or "") in ("1", "true", "on"):
                try:
                    send_smtp_attachment(
                        smtp_host=smtp_host,
                        smtp_port=int(os.environ.get("SMTP_PORT", "25")),
                        from_addr=os.environ.get("SMTP_FROM", f"noreply+{app_slug}@localhost"),
                        to_addr=options["email_to"],
                        subject=subject,
                        body=body,
                        attachment_bytes=payload_bytes,
                        attachment_name=f"{obj_slug}.{ext}",
                        media_type=media_type,
                    )
                    smtp_sent = True
                    smtp_note = f"Sent via SMTP relay to {options['email_to']}."
                except (OSError, smtplib.SMTPException) as exc:
                    smtp_note = f"SMTP relay failed ({exc}); use the mailto link + download below."
            mailto = build_mailto_url(to_addr=options["email_to"], subject=subject, body=body)
            ctx, csrf_tok = _base_ctx(
                request,
                user,
                cfg,
                extra={
                    "enabled_formats": cfg.enabled_export_formats(),
                    "selected_format": "email",
                    "selected_object_type": obj_type,
                    "selected_object_slug": obj_slug,
                    "export_objects": _exportable_objects(cfg),
                    "prefill_spec": {},
                    "email_result": {
                        "mailto_url": mailto,
                        "download_url": f"{mount_prefix}/external-data/export?format={att_fmt}&object_type={obj_type}&object_slug={obj_slug}",
                        "filename": f"{obj_slug}.{ext}",
                        "row_count": len(rows),
                        "smtp_sent": smtp_sent,
                        "smtp_note": smtp_note,
                    },
                    "banner": ("success", "Email Export Prepared", smtp_note or f"Prepared {len(rows)} row(s) for email dispatch."),
                },
            )
            resp = templates.TemplateResponse(request, "ui_shell/external_data/export_wizard.html", ctx)
            return attach_csrf_fn(resp, csrf_tok)

        payload_bytes, media_type, ext = export_dataset(
            fmt,
            title=title,
            app_slug=app_slug,
            object_slug=obj_slug,
            columns=cols,
            rows=rows,
            options=options,
        )
        return Response(
            content=payload_bytes,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{obj_slug}.{ext}"'},
        )

    # ---------- IMPORT WIZARD (2-Step Staging Preview + Atomic Commit) ----------
    @router.get("/external-data/import", response_class=HTMLResponse)
    def external_data_import_page(request: Request, user: EditorUser) -> Response:
        cfg = get_effective_config()
        enabled_fmts = cfg.enabled_import_formats()
        if not cfg.enabled or not enabled_fmts:
            raise HTTPException(status_code=403, detail="All External Data import functions are disabled.")

        req_fmt = (request.query_params.get("format") or enabled_fmts[0]).lower()
        if req_fmt not in enabled_fmts:
            _require_func(cfg, IMPORT_FORMAT_TO_FUNC.get(req_fmt, f"import_{req_fmt}"))

        prefill_spec: dict[str, Any] = {}
        spec_slug = (request.query_params.get("spec") or "").strip()
        if spec_slug and cfg.is_enabled("saved_imports") and cfg.spec_storage_mode != "client_folder":
            loaded = _spec_store(cfg).get_spec("imports", spec_slug)
            if loaded:
                prefill_spec = loaded
                if loaded.get("format") in enabled_fmts:
                    req_fmt = str(loaded["format"])

        ctx, csrf_tok = _base_ctx(
            request,
            user,
            cfg,
            extra={
                "enabled_formats": enabled_fmts,
                "selected_format": req_fmt,
                "selected_table": prefill_spec.get("object_slug") or request.query_params.get("table") or "",
                "selected_mode": (prefill_spec.get("options") or {}).get("mode", "append"),
                "import_tables": _importable_tables(cfg),
                "prefill_spec": prefill_spec,
                "preview": None,
                "commit_result": None,
                "banner": None,
            },
        )
        resp = templates.TemplateResponse(request, "ui_shell/external_data/import_wizard.html", ctx)
        return attach_csrf_fn(resp, csrf_tok)

    @router.post("/external-data/import/preview", response_class=HTMLResponse)
    async def external_data_import_preview(
        request: Request,
        db: DbSession,
        user: EditorUser,
        _csrf: CsrfGuard,
        upload_file: Annotated[UploadFile, File(...)],
    ) -> Response:
        cfg = get_effective_config()
        form = dict(await request.form())
        fmt = str(form.get("format") or "excel").strip().lower()
        func_key = IMPORT_FORMAT_TO_FUNC.get(fmt)
        if not func_key:
            raise HTTPException(status_code=400, detail=f"Unknown import format: {fmt}")
        _require_func(cfg, func_key)

        table_slug = str(form.get("table_slug") or "").strip()
        tmeta = table_meta.get(table_slug)
        if not tmeta or tmeta.get("readonly") or not cfg.is_table_importable(table_slug):
            raise HTTPException(status_code=403, detail=f"Table '{table_slug}' is not authorized for import.")

        mode = str(form.get("mode") or "append").strip().lower()
        options = {
            "delimiter": str(form.get("delimiter") or ","),
            "encoding": str(form.get("encoding") or "utf-8-sig"),
            "has_header": str(form.get("has_header", "1")) not in ("0", "false", "False"),
            "sheet_name": str(form.get("sheet_name") or "").strip(),
            "mode": mode,
        }
        explicit_map: dict[str, str] | None = None
        raw_map_json = str(form.get("column_mapping_json") or "").strip()
        if raw_map_json:
            try:
                parsed_map = json.loads(raw_map_json)
                if isinstance(parsed_map, dict):
                    explicit_map = {str(k): str(v) for k, v in parsed_map.items()}
            except json.JSONDecodeError:
                pass

        raw_bytes = await upload_file.read()
        try:
            preview = stage_import_preview(
                db,
                app_slug=app_slug,
                table_slug=table_slug,
                table_meta=tmeta,
                fmt=fmt,
                file_bytes=raw_bytes,
                mode=mode,
                actor=user.username,
                models_mod=models_mod,
                schemas_mod=schemas_mod,
                options=options,
                explicit_mapping=explicit_map,
                max_rows=cfg.max_import_rows,
            )
            banner = (
                "info",
                "Staging Preview Ready",
                (
                    f"Validated {preview['total_rows']} row(s): {preview['counts']['insert']} insert(s), "
                    f"{preview['counts']['update']} update(s), {preview['counts']['error']} error(s). Review and click Commit."
                ),
            )
            status_code = 200
        except ImportParseError as exc:
            preview = None
            banner = ("error", "Import Parse Error", str(exc))
            status_code = 422

        # Optional: save import steps to host local folder
        if (
            preview is not None
            and str(form.get("save_spec") or "") in ("1", "true", "on")
            and cfg.is_enabled("saved_imports")
            and cfg.spec_storage_mode != "client_folder"
        ):
            spec_name = str(form.get("spec_name") or f"{table_slug}_{fmt}_import").strip()
            try:
                _spec_store(cfg).save_spec(
                    "imports",
                    {
                        "name": spec_name,
                        "object_type": "table",
                        "object_slug": table_slug,
                        "format": fmt,
                        "options": {**options, "column_mapping": preview["column_mapping"]},
                    },
                    actor=user.username,
                )
            except SpecStoreError:
                pass

        ctx, csrf_tok = _base_ctx(
            request,
            user,
            cfg,
            extra={
                "enabled_formats": cfg.enabled_import_formats(),
                "selected_format": fmt,
                "selected_table": table_slug,
                "selected_mode": mode,
                "import_tables": _importable_tables(cfg),
                "prefill_spec": {},
                "preview": preview,
                "commit_result": None,
                "banner": banner,
            },
        )
        resp = templates.TemplateResponse(
            request, "ui_shell/external_data/import_wizard.html", ctx, status_code=status_code
        )
        return attach_csrf_fn(resp, csrf_tok)

    @router.post("/external-data/import/commit", response_class=HTMLResponse)
    async def external_data_import_commit(
        request: Request,
        db: DbSession,
        user: EditorUser,
        _csrf: CsrfGuard,
    ) -> Response:
        cfg = get_effective_config()
        if not cfg.enabled or not cfg.enabled_import_formats():
            raise HTTPException(status_code=403, detail="External Data import is disabled.")

        form = dict(await request.form())
        stage_id = str(form.get("stage_id") or "").strip()
        try:
            res = commit_staged_import(
                db,
                stage_id=stage_id,
                app_slug=app_slug,
                actor=user.username,
                request_id=request.headers.get("X-Request-ID"),
                crud_mod=crud_mod,
            )
            banner = (
                "success",
                "Import Committed",
                (
                    f"Committed {res['inserted']} insert(s) and {res['updated']} update(s) into {res['table_slug']} "
                    f"(skipped {res['skipped_errors']} error row(s)). Full AUDIT_FIELD_LOG recorded."
                ),
            )
            status_code = 200
        except (ImportParseError, SQLAlchemyError, ValueError, RuntimeError) as exc:
            res = None
            banner = ("error", "Import Commit Failed", str(exc))
            status_code = 422

        ctx, csrf_tok = _base_ctx(
            request,
            user,
            cfg,
            extra={
                "enabled_formats": cfg.enabled_import_formats(),
                "selected_format": cfg.enabled_import_formats()[0],
                "selected_table": res["table_slug"] if res else "",
                "selected_mode": "append",
                "import_tables": _importable_tables(cfg),
                "prefill_spec": {},
                "preview": None,
                "commit_result": res,
                "banner": banner,
            },
        )
        resp = templates.TemplateResponse(
            request, "ui_shell/external_data/import_wizard.html", ctx, status_code=status_code
        )
        if res is not None:
            resp.headers["HX-Trigger"] = '{"toast": "Import committed"}'
        return attach_csrf_fn(resp, csrf_tok)

    # ---------- SAVED IMPORTS & SAVED EXPORTS (Hybrid Local Folder Store) ----------
    @router.get("/external-data/saved/{kind}", response_class=HTMLResponse)
    def external_data_saved_list(kind: str, request: Request, user: ViewerUser) -> Response:
        cfg = get_effective_config()
        if kind not in ("imports", "exports"):
            raise HTTPException(status_code=404, detail="Unknown saved task type.")
        _require_func(cfg, f"saved_{kind}")
        if kind == "imports" and user.role.lower() not in ("editor", "admin"):
            raise HTTPException(status_code=403, detail="Editor role required for Saved Imports.")

        specs = _spec_store(cfg).list_specs(kind) if cfg.spec_storage_mode != "client_folder" else []
        ctx, csrf_tok = _base_ctx(
            request,
            user,
            cfg,
            extra={
                "kind": kind,
                "specs": specs,
                "spec_dir_display": str(_spec_store(cfg).root_dir / f"saved_{kind}"),
                "can_manage": user.role.lower() in ("editor", "admin"),
                "enabled_formats": cfg.enabled_import_formats() if kind == "imports" else cfg.enabled_export_formats(),
                "export_objects": _exportable_objects(cfg),
                "import_tables": _importable_tables(cfg),
                "banner": None,
            },
        )
        resp = templates.TemplateResponse(request, "ui_shell/external_data/saved_tasks.html", ctx)
        return attach_csrf_fn(resp, csrf_tok)

    @router.post("/external-data/saved/{kind}/save", response_class=HTMLResponse)
    async def external_data_saved_save(
        kind: str,
        request: Request,
        user: EditorUser,
        _csrf: CsrfGuard,
    ) -> Response:
        cfg = get_effective_config()
        if kind not in ("imports", "exports"):
            raise HTTPException(status_code=404, detail="Unknown saved task type.")
        _require_func(cfg, f"saved_{kind}")
        if cfg.spec_storage_mode == "client_folder":
            raise HTTPException(status_code=403, detail="Host local folder storage is disabled (client_folder mode).")

        form = dict(await request.form())
        options: dict[str, Any] = {}
        raw_opts = str(form.get("options_json") or "").strip()
        if raw_opts:
            try:
                parsed = json.loads(raw_opts)
                if isinstance(parsed, dict):
                    options = parsed
            except json.JSONDecodeError:
                options = {}
        try:
            saved = _spec_store(cfg).save_spec(
                kind,
                {
                    "name": str(form.get("name") or "").strip(),
                    "description": str(form.get("description") or "").strip(),
                    "object_type": str(form.get("object_type") or "table").strip(),
                    "object_slug": str(form.get("object_slug") or "").strip(),
                    "format": str(form.get("format") or "").strip(),
                    "options": options,
                },
                actor=user.username,
            )
            banner = ("success", "Saved to Local Folder", f"Saved '{saved['name']}' ({saved['slug']}).")
            status_code = 200
        except SpecStoreError as exc:
            banner = ("error", "Invalid Specification", str(exc))
            status_code = 422

        specs = _spec_store(cfg).list_specs(kind)
        ctx, csrf_tok = _base_ctx(
            request,
            user,
            cfg,
            extra={
                "kind": kind,
                "specs": specs,
                "spec_dir_display": str(_spec_store(cfg).root_dir / f"saved_{kind}"),
                "can_manage": True,
                "enabled_formats": cfg.enabled_import_formats() if kind == "imports" else cfg.enabled_export_formats(),
                "export_objects": _exportable_objects(cfg),
                "import_tables": _importable_tables(cfg),
                "banner": banner,
            },
        )
        resp = templates.TemplateResponse(
            request, "ui_shell/external_data/saved_tasks.html", ctx, status_code=status_code
        )
        return attach_csrf_fn(resp, csrf_tok)

    @router.post("/external-data/saved/{kind}/upload", response_class=HTMLResponse)
    async def external_data_saved_upload(
        kind: str,
        request: Request,
        user: EditorUser,
        _csrf: CsrfGuard,
        spec_file: Annotated[UploadFile, File(...)],
    ) -> Response:
        cfg = get_effective_config()
        if kind not in ("imports", "exports"):
            raise HTTPException(status_code=404, detail="Unknown saved task type.")
        _require_func(cfg, f"saved_{kind}")
        raw_bytes = await spec_file.read()
        try:
            parsed = json.loads(raw_bytes.decode("utf-8"))
            validated = validate_spec_payload(kind, parsed, app_slug=app_slug)
            if cfg.spec_storage_mode != "client_folder":
                _spec_store(cfg).save_spec(kind, validated, actor=user.username)
            banner = ("success", "Specification Loaded", f"Loaded '{validated['name']}' from JSON file.")
            status_code = 200
        except (UnicodeDecodeError, json.JSONDecodeError, SpecStoreError) as exc:
            banner = ("error", "Invalid Spec File", str(exc))
            status_code = 422

        specs = _spec_store(cfg).list_specs(kind) if cfg.spec_storage_mode != "client_folder" else []
        ctx, csrf_tok = _base_ctx(
            request,
            user,
            cfg,
            extra={
                "kind": kind,
                "specs": specs,
                "spec_dir_display": str(_spec_store(cfg).root_dir / f"saved_{kind}"),
                "can_manage": True,
                "enabled_formats": cfg.enabled_import_formats() if kind == "imports" else cfg.enabled_export_formats(),
                "export_objects": _exportable_objects(cfg),
                "import_tables": _importable_tables(cfg),
                "banner": banner,
            },
        )
        resp = templates.TemplateResponse(
            request, "ui_shell/external_data/saved_tasks.html", ctx, status_code=status_code
        )
        return attach_csrf_fn(resp, csrf_tok)

    @router.get("/external-data/saved/{kind}/{spec_slug}/download")
    def external_data_saved_download(kind: str, spec_slug: str, user: ViewerUser) -> Response:
        cfg = get_effective_config()
        if kind not in ("imports", "exports"):
            raise HTTPException(status_code=404, detail="Unknown saved task type.")
        _require_func(cfg, f"saved_{kind}")
        if kind == "imports" and user.role.lower() not in ("editor", "admin"):
            raise HTTPException(status_code=403, detail="Editor role required.")
        try:
            spec = _spec_store(cfg).get_spec(kind, spec_slug)
        except SpecStoreError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not spec:
            raise HTTPException(status_code=404, detail=f"Spec '{spec_slug}' not found.")
        ext = "import.json" if kind == "imports" else "export.json"
        return Response(
            content=(json.dumps(spec, indent=2) + "\n").encode("utf-8"),
            media_type="application/json; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{spec_slug}.{ext}"'},
        )

    @router.post("/external-data/saved/{kind}/{spec_slug}/delete", response_class=HTMLResponse)
    def external_data_saved_delete(
        kind: str,
        spec_slug: str,
        request: Request,
        user: EditorUser,
        _csrf: CsrfGuard,
    ) -> Response:
        cfg = get_effective_config()
        if kind not in ("imports", "exports"):
            raise HTTPException(status_code=404, detail="Unknown saved task type.")
        _require_func(cfg, f"saved_{kind}")
        try:
            deleted = _spec_store(cfg).delete_spec(kind, spec_slug)
            banner = (
                ("success", "Deleted", f"Removed saved spec '{spec_slug}' from local folder.")
                if deleted
                else ("warning", "Not Found", f"Spec '{spec_slug}' was not found.")
            )
        except SpecStoreError as exc:
            banner = ("error", "Invalid Slug", str(exc))

        specs = _spec_store(cfg).list_specs(kind)
        ctx, csrf_tok = _base_ctx(
            request,
            user,
            cfg,
            extra={
                "kind": kind,
                "specs": specs,
                "spec_dir_display": str(_spec_store(cfg).root_dir / f"saved_{kind}"),
                "can_manage": True,
                "enabled_formats": cfg.enabled_import_formats() if kind == "imports" else cfg.enabled_export_formats(),
                "export_objects": _exportable_objects(cfg),
                "import_tables": _importable_tables(cfg),
                "banner": banner,
            },
        )
        resp = templates.TemplateResponse(request, "ui_shell/external_data/saved_tasks.html", ctx)
        return attach_csrf_fn(resp, csrf_tok)

    @router.post("/external-data/saved/exports/{spec_slug}/run")
    def external_data_saved_export_run(
        spec_slug: str,
        db: DbSession,
        user: ViewerUser,
        _csrf: CsrfGuard,
    ) -> Response:
        cfg = get_effective_config()
        _require_func(cfg, "saved_exports")
        try:
            spec = _spec_store(cfg).get_spec("exports", spec_slug)
        except SpecStoreError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        if not spec:
            raise HTTPException(status_code=404, detail=f"Saved export '{spec_slug}' not found.")

        fmt = str(spec["format"]).lower()
        func_key = EXPORT_FORMAT_TO_FUNC.get(fmt)
        if not func_key:
            raise HTTPException(status_code=400, detail=f"Unsupported export format: {fmt}")
        _require_func(cfg, func_key)
        obj_slug = str(spec["object_slug"])
        if not cfg.is_object_exportable(obj_slug):
            raise HTTPException(status_code=403, detail=f"Object '{obj_slug}' is not authorized for export.")

        title, cols, rows = _collect_export_dataset(
            db,
            object_type=str(spec.get("object_type") or "table"),
            object_slug=obj_slug,
            max_rows=cfg.max_export_rows,
            table_meta=table_meta,
            query_meta=query_meta,
            report_meta=report_meta,
            queries_mod=queries_mod,
            schemas_mod=schemas_mod,
            report_mod=report_mod,
        )
        payload_bytes, media_type, ext = export_dataset(
            fmt if fmt != "email" else "excel",
            title=title,
            app_slug=app_slug,
            object_slug=obj_slug,
            columns=cols,
            rows=rows,
            options=spec.get("options") if isinstance(spec.get("options"), dict) else {},
        )
        return Response(
            content=payload_bytes,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{spec_slug}.{ext}"'},
        )

    return get_effective_config
