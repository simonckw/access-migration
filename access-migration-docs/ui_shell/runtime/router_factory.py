"""Shared FastAPI router factory for migrated MS Access applications (SPEC-04 / SPEC-07 / FIND-080)."""

# NOTE: Intentionally omit `from __future__ import annotations` so FastAPI evaluates
# local `Depends(require_role(...))` and `Depends(get_db)` annotations eagerly on Python 3.12+.

import json
import math
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlalchemy import func as sa_func
from sqlalchemy import or_ as sa_or
from sqlalchemy import select as sa_select
from sqlalchemy.orm import Session

from .. import design_inspector as _di_mod
from .. import external_data as _ext_mod
from .. import relationships as _rel_mod
from .auth import CurrentUser, make_role_dependency
from .csrf import attach_csrf_cookie, ensure_csrf_token, verify_csrf
from .templates import build_app_templates

FILTER_KEY_RE = re.compile(r"^filter\[(\d+)\]\[(field|type|value)\]$")
SORT_KEY_RE = re.compile(r"^sort\[(\d+)\]\[(field|dir)\]$")


def load_runtime_meta(app_dir: Path) -> dict[str, Any]:
    meta_path = app_dir / "app_runtime_meta_gen.json"
    return dict(json.loads(meta_path.read_text(encoding="utf-8")))


def _extract_tabulator_params(request: Request) -> tuple[list[tuple[str, str, str]], str | None, str]:
    raw_filters: dict[str, dict[str, str]] = {}
    raw_sorts: dict[str, dict[str, str]] = {}
    for k, v in request.query_params.items():
        mf = FILTER_KEY_RE.match(k)
        if mf:
            raw_filters.setdefault(mf.group(1), {})[mf.group(2)] = v
            continue
        ms = SORT_KEY_RE.match(k)
        if ms:
            raw_sorts.setdefault(ms.group(1), {})[ms.group(2)] = v

    filter_specs: list[tuple[str, str, str]] = []
    for key in sorted(raw_filters.keys(), key=int):
        item = raw_filters[key]
        if "field" in item and ("value" in item or item.get("type") in ("is_null", "not_null")):
            filter_specs.append((item["field"], item.get("type") or "like", item.get("value", "")))

    sort_field: str | None = None
    sort_dir = "asc"
    if raw_sorts:
        first_sort = raw_sorts[min(raw_sorts.keys(), key=int)]
        sort_field = first_sort.get("field")
        sort_dir = first_sort.get("dir", "asc")
    return filter_specs, sort_field, sort_dir


def _extract_form_view_params(request: Request) -> tuple[str, str, str, str, str]:
    search_q = (request.query_params.get("q") or "").strip()
    sort_spec = (request.query_params.get("sort") or "").strip()
    filter_field = (request.query_params.get("filter_field") or "").strip().lower()
    filter_op = (request.query_params.get("filter_op") or "=").strip().lower()
    filter_val = request.query_params.get("filter_val")
    if filter_val is None:
        filter_val = request.query_params.get("filter_value") or ""
    return search_q, sort_spec, filter_field, filter_op, str(filter_val)


def _json_safe_cell(v: Any) -> Any:
    if isinstance(v, datetime):
        return v.isoformat(sep=" ", timespec="seconds")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, Decimal):
        return float(v)
    if hasattr(v, "read"):
        return str(v.read())
    return v


@dataclass
class AppRuntimeBundle:
    router: APIRouter
    templates: Jinja2Templates
    get_external_data_menu: Callable[[str], list[dict[str, Any]]]
    get_design_inspector_caps: Callable[[str], dict[str, Any]]
    register_form_context_hook: Callable[[Any], Any]
    render_form_response: Callable[..., Response]


def create_app_router(
    *,
    app_dir: Path,
    app_slug: str,
    domain: str,
    app_title: str,
    mount_prefix: str,
    meta: dict[str, Any],
    get_db: Callable[..., Any],
    models_mod: Any,
    schemas_mod: Any,
    queries_gen_mod: Any,
    queries_mod: Any,
    crud_mod: Any,
    report_mod: Any,
    nav_registry_mod: Any,
    domain_service_loader: Callable[[], Any | None] | None = None,
) -> AppRuntimeBundle:
    """Attach all deterministic table/API/form/query/report/macro + ui_shell routes onto a fresh APIRouter."""
    templates = build_app_templates(app_dir)
    router = APIRouter(prefix=mount_prefix, tags=[f"{domain}:{app_slug}"])

    table_meta: dict[str, dict[str, Any]] = meta.get("tables", {})
    form_meta: dict[str, dict[str, Any]] = meta.get("forms", {})
    macro_meta: dict[str, dict[str, Any]] = meta.get("macros", {})
    relations_meta: list[dict[str, Any]] = meta.get("relations", [])
    table_design_meta: dict[str, dict[str, Any]] = meta.get("table_design", {})
    query_design_meta: dict[str, dict[str, Any]] = meta.get("query_design", {})
    where_used_meta: dict[str, dict[str, list[dict[str, str]]]] = meta.get("where_used", {})
    external_data_config: dict[str, Any] = meta.get("external_data", {})
    design_inspector_config: dict[str, Any] = meta.get("design_inspector", {})
    first_table_slug: str = str(meta.get("first_table_slug") or "")
    startup_form_slug: str | None = meta.get("startup_form_slug")
    startup_preference: dict[str, Any] | None = meta.get("startup_preference")
    show_document_tabs: bool = bool(meta.get("show_document_tabs", True))

    role_rank: dict[str, int] = dict(getattr(nav_registry_mod, "ROLE_RANK", {"viewer": 1, "editor": 2, "admin": 3}))
    req_viewer = make_role_dependency("viewer", role_rank)
    req_editor = make_role_dependency("editor", role_rank)

    DbSession = Annotated[Session, Depends(get_db)]
    ViewerUser = Annotated[CurrentUser, Depends(req_viewer)]
    EditorUser = Annotated[CurrentUser, Depends(req_editor)]
    CsrfGuard = Annotated[None, Depends(verify_csrf)]

    form_context_hooks: list[Any] = []

    def register_form_context_hook(fn: Any) -> Any:
        if fn not in form_context_hooks:
            form_context_hooks.append(fn)
        return fn

    # Mount shared ui_shell sub-modules (External Data, Relationships, Design Inspector)
    get_ext_cfg = _ext_mod.attach_external_data_routes(
        router,
        app_slug=app_slug,
        app_title=app_title,
        mount_prefix=mount_prefix,
        app_dir=app_dir,
        compiled_config=external_data_config,
        templates=templates,
        table_meta=table_meta,
        query_meta=queries_gen_mod.SAVED_QUERY_META,
        report_meta=report_mod.REPORT_META,
        get_db=get_db,
        require_viewer=req_viewer,
        require_editor=req_editor,
        verify_csrf=verify_csrf,
        queries_mod=queries_gen_mod,
        crud_mod=crud_mod,
        schemas_mod=schemas_mod,
        models_mod=models_mod,
        report_mod=report_mod,
        nav_filter_fn=nav_registry_mod.filter_nav_for_role,
        nav_categories_fn=nav_registry_mod.filter_nav_categories_for_role,
        ensure_csrf_fn=ensure_csrf_token,
        attach_csrf_fn=attach_csrf_cookie,
    )

    def get_external_data_menu(user_role: str) -> list[dict[str, Any]]:
        return list(_ext_mod.build_external_data_menu(get_ext_cfg(), mount_prefix=mount_prefix, user_role=user_role))

    _rel_mod.attach_relationships_route(
        router,
        app_slug=app_slug,
        app_title=app_title,
        mount_prefix=mount_prefix,
        templates=templates,
        table_meta=table_meta,
        relations_meta=relations_meta,
        require_viewer=req_viewer,
        nav_groups_fn=nav_registry_mod.filter_nav_for_role,
        nav_categories_fn=nav_registry_mod.filter_nav_categories_for_role,
        external_data_menu_fn=get_external_data_menu,
        show_document_tabs=show_document_tabs,
    )

    get_di_cfg = _di_mod.attach_design_inspector_routes(
        router,
        app_slug=app_slug,
        app_title=app_title,
        mount_prefix=mount_prefix,
        app_dir=app_dir,
        compiled_config=design_inspector_config,
        templates=templates,
        table_design_meta=table_design_meta,
        query_design_meta=query_design_meta,
        where_used_meta=where_used_meta,
        models_registry=models_mod.MODEL_REGISTRY,
        get_db=get_db,
        require_viewer=req_viewer,
        nav_groups_fn=nav_registry_mod.filter_nav_for_role,
        nav_categories_fn=nav_registry_mod.filter_nav_categories_for_role,
        external_data_menu_fn=get_external_data_menu,
        show_document_tabs=show_document_tabs,
    )

    def get_design_inspector_caps(user_role: str) -> dict[str, Any]:
        return dict(_di_mod.build_design_capabilities(get_di_cfg(), user_role))

    def _base_shell_ctx(request: Request, user: CurrentUser, *, active_slug: str, is_htmx: bool) -> dict[str, Any]:
        return {
            "request": request,
            "app_title": app_title,
            "app_home_url": f"{mount_prefix}/",
            "mount_prefix": mount_prefix,
            "current_user": user,
            "nav_groups": nav_registry_mod.filter_nav_for_role(user.role),
            "nav_categories": nav_registry_mod.filter_nav_categories_for_role(user.role),
            "external_data_menu": get_external_data_menu(user.role),
            "design_inspector_caps": get_design_inspector_caps(user.role),
            "show_document_tabs": show_document_tabs,
            "active_nav_slug": active_slug,
            "is_htmx_partial": is_htmx,
        }

    def _apply_form_search_filter(
        stmt: Any,
        model: Any,
        tmeta: dict[str, Any],
        search_q: str,
        *,
        filter_field: str = "",
        filter_op: str = "=",
        filter_val: str = "",
    ) -> Any:
        if filter_field:
            col_map = {c["attr_name"]: c for c in tmeta["columns"]}
            col_meta = col_map.get(filter_field)
            if col_meta and hasattr(model, filter_field):
                stmt = queries_gen_mod._apply_filter_predicate(
                    stmt,
                    getattr(model, filter_field),
                    filter_op,
                    filter_val,
                    is_free_text=bool(col_meta.get("is_free_text") or col_meta.get("py_type") == "str"),
                )
        if not search_q:
            return stmt
        esc = search_q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pat = f"%{esc.upper()}%"
        preds = []
        for col_meta in tmeta["columns"]:
            if col_meta["py_type"] == "str" and hasattr(model, col_meta["attr_name"]):
                preds.append(sa_func.upper(getattr(model, col_meta["attr_name"])).like(pat, escape="\\"))
        return stmt.where(sa_or(*preds)) if preds else stmt

    def _resolve_form_order_cols(model: Any, tmeta: dict[str, Any], sort_spec: str) -> tuple[list[Any], bool]:
        pk_attr = tmeta["pk_attr"]
        pk_col = getattr(model, pk_attr)
        if not sort_spec:
            return [pk_col.asc()], False
        parts = sort_spec.split(":", 1)
        fld = parts[0].strip().lower()
        direction = parts[1].strip().lower() if len(parts) > 1 else "asc"
        valid_attrs = {c["attr_name"] for c in tmeta["columns"]}
        if fld not in valid_attrs or not hasattr(model, fld):
            return [pk_col.asc()], False
        col = queries_gen_mod._comparable_col(getattr(model, fld))
        primary = col.desc() if direction == "desc" else col.asc()
        if fld == pk_attr:
            return [primary], True
        return [primary, pk_col.asc()], True

    def _load_form_nav_and_lookups(
        db: Session,
        fmeta: dict[str, Any],
        current_pk: Any = None,
        search_q: str = "",
        *,
        sort_spec: str = "",
        filter_field: str = "",
        filter_op: str = "=",
        filter_val: str = "",
    ) -> tuple[dict[str, Any], dict[str, list[tuple[str, str]]]]:
        is_filtered = bool(search_q or filter_field)
        record_nav: dict[str, Any] = {
            "total": 0,
            "pos": 0,
            "first_pk": None,
            "prev_pk": None,
            "next_pk": None,
            "last_pk": None,
            "options": [],
            "search_q": search_q,
            "is_filtered": is_filtered,
        }
        tslug = fmeta.get("resolved_table_slug")
        if tslug and tslug in table_meta and tslug in models_mod.MODEL_REGISTRY:
            model = models_mod.MODEL_REGISTRY[tslug]
            tmeta = table_meta[tslug]
            pk_attr = tmeta["pk_attr"]
            lbl_attr = next((c["attr_name"] for c in tmeta["columns"] if c["py_type"] == "str"), pk_attr)
            pk_col = getattr(model, pk_attr)
            fkwargs = {"filter_field": filter_field, "filter_op": filter_op, "filter_val": filter_val}

            cnt_stmt = _apply_form_search_filter(
                sa_select(sa_func.count()).select_from(model), model, tmeta, search_q, **fkwargs
            )
            total = int(db.execute(cnt_stmt).scalar_one() or 0)
            order_cols, has_custom_sort = _resolve_form_order_cols(model, tmeta, sort_spec)

            pos = 0
            first_pk = None
            prev_pk = None
            next_pk = None
            last_pk = None

            if has_custom_sort and total > 0:
                pk_list = list(
                    db.execute(
                        _apply_form_search_filter(
                            sa_select(pk_col).order_by(*order_cols).limit(5000),
                            model,
                            tmeta,
                            search_q,
                            **fkwargs,
                        )
                    ).scalars().all()
                )
                if pk_list:
                    first_pk = pk_list[0]
                    last_pk = pk_list[-1]
                    if current_pk is not None:
                        typed_cur: Any = int(current_pk) if str(current_pk).lstrip("-").isdigit() else current_pk
                        if typed_cur in pk_list:
                            idx = pk_list.index(typed_cur)
                            pos = idx + 1
                            prev_pk = pk_list[idx - 1] if idx > 0 else None
                            next_pk = pk_list[idx + 1] if idx + 1 < len(pk_list) else None
            else:
                first_pk = db.execute(
                    _apply_form_search_filter(
                        sa_select(pk_col).order_by(pk_col.asc()).limit(1), model, tmeta, search_q, **fkwargs
                    )
                ).scalar_one_or_none()
                last_pk = db.execute(
                    _apply_form_search_filter(
                        sa_select(pk_col).order_by(pk_col.desc()).limit(1), model, tmeta, search_q, **fkwargs
                    )
                ).scalar_one_or_none()
                if current_pk is not None and total > 0:
                    typed_cur = int(current_pk) if str(current_pk).lstrip("-").isdigit() else current_pk
                    pos = int(
                        db.execute(
                            _apply_form_search_filter(
                                sa_select(sa_func.count()).select_from(model).where(pk_col <= typed_cur),
                                model,
                                tmeta,
                                search_q,
                                **fkwargs,
                            )
                        ).scalar_one()
                        or 0
                    )
                    prev_pk = db.execute(
                        _apply_form_search_filter(
                            sa_select(pk_col).where(pk_col < typed_cur).order_by(pk_col.desc()).limit(1),
                            model,
                            tmeta,
                            search_q,
                            **fkwargs,
                        )
                    ).scalar_one_or_none()
                    next_pk = db.execute(
                        _apply_form_search_filter(
                            sa_select(pk_col).where(pk_col > typed_cur).order_by(pk_col.asc()).limit(1),
                            model,
                            tmeta,
                            search_q,
                            **fkwargs,
                        )
                    ).scalar_one_or_none()

            rows = db.execute(sa_select(model).order_by(*order_cols).limit(100)).scalars().all()
            opts: list[tuple[str, str]] = []
            for r in rows:
                pk_v = getattr(r, pk_attr)
                lbl_v = getattr(r, lbl_attr, None)
                disp = f"{lbl_v} (#{pk_v})" if lbl_v not in (None, "") and lbl_attr != pk_attr else f"#{pk_v}"
                opts.append((str(pk_v), disp))

            record_nav = {
                "total": total,
                "pos": pos,
                "first_pk": first_pk,
                "prev_pk": prev_pk,
                "next_pk": next_pk,
                "last_pk": last_pk,
                "options": opts,
                "search_q": search_q,
                "is_filtered": is_filtered,
            }

        lookup_options: dict[str, list[tuple[str, str]]] = {}
        for attr_name, lk in (fmeta.get("lookup_sources") or {}).items():
            val_attr = str(lk.get("value_attr", "id"))
            lbl_attr = str(lk.get("label_attr", val_attr))
            lk_qslug = lk.get("query_slug")
            if lk_qslug:
                if hasattr(queries_mod, "execute_saved_query_ext"):
                    _qcols, _qrows, _qerr = queries_mod.execute_saved_query_ext(db, str(lk_qslug), limit=200)
                else:
                    _qcols, _qrows, _qerr = queries_gen_mod.execute_saved_query(db, str(lk_qslug), limit=200)
                if not _qerr and _qrows:
                    lk_opts_q: list[tuple[str, str]] = []
                    for qr in _qrows:
                        low_map = {str(k).lower(): v for k, v in qr.items()}
                        v = low_map.get(val_attr.lower())
                        if v is None and _qcols:
                            v = qr.get(_qcols[0])
                        if v is None:
                            continue
                        lv = low_map.get(lbl_attr.lower())
                        if lv is None and len(_qcols) >= 2:
                            lv = qr.get(_qcols[1])
                        lk_opts_q.append((str(v), str(lv) if lv not in (None, "") else str(v)))
                    if lk_opts_q:
                        lookup_options[attr_name] = lk_opts_q
                        continue
            lk_tbl = lk.get("table_slug")
            if not lk_tbl or lk_tbl not in models_mod.MODEL_REGISTRY:
                continue
            lk_model = models_mod.MODEL_REGISTRY[lk_tbl]
            if not hasattr(lk_model, val_attr):
                continue
            lk_rows = db.execute(sa_select(lk_model).limit(200)).scalars().all()
            lk_opts: list[tuple[str, str]] = []
            lk_tmeta = table_meta.get(lk_tbl, {})
            fallback_str_attr = next(
                (c["attr_name"] for c in lk_tmeta.get("columns", []) if c["py_type"] == "str"),
                val_attr,
            )
            for lr in lk_rows:
                v = getattr(lr, val_attr, None)
                if v is None:
                    continue
                l_val = getattr(lr, lbl_attr, None) if hasattr(lk_model, lbl_attr) else None
                if lbl_attr == val_attr:
                    fn = str(getattr(lr, "first_name", "") or "").strip() if hasattr(lk_model, "first_name") else ""
                    ln = str(getattr(lr, "last_name", "") or "").strip() if hasattr(lk_model, "last_name") else ""
                    comp = str(getattr(lr, "company", "") or "").strip() if hasattr(lk_model, "company") else ""
                    if fn and ln:
                        l_val = f"{fn} {ln}"
                    elif ln or fn or comp:
                        l_val = ln or fn or comp
                    elif fallback_str_attr != val_attr:
                        l_val = getattr(lr, fallback_str_attr, None)
                lk_opts.append((str(v), str(l_val) if l_val not in (None, "") else str(v)))
            lookup_options[attr_name] = lk_opts

        return record_nav, lookup_options

    def _collect_form_extra_context(
        db: Session,
        form_slug: str,
        user: CurrentUser,
        request: Request,
        record: dict[str, Any],
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        extra: dict[str, Any] = {}
        rec_defaults: dict[str, Any] = {}
        hooks: list[Any] = list(form_context_hooks)
        if domain_service_loader is not None:
            ds_mod = domain_service_loader()
            ds_hook = getattr(ds_mod, "get_form_context", None) if ds_mod is not None else None
            if callable(ds_hook) and ds_hook not in hooks:
                hooks.insert(0, ds_hook)
        for hook in hooks:
            res = hook(db, form_slug, user, request, record)
            if isinstance(res, dict):
                if isinstance(res.get("extra"), dict):
                    extra.update(res["extra"])
                if isinstance(res.get("record_defaults"), dict):
                    rec_defaults.update(res["record_defaults"])
                if isinstance(res.get("defaults"), dict):
                    rec_defaults.update(res["defaults"])
                for k, v in res.items():
                    if k not in ("extra", "record_defaults", "defaults"):
                        extra[k] = v
        return extra, rec_defaults

    def render_form_response(
        request: Request,
        form_slug: str,
        user: CurrentUser,
        *,
        db: Session | None = None,
        record: dict[str, Any] | None = None,
        errors: dict[str, str] | None = None,
        banner: tuple[str, str, str] | None = None,
        status_code: int = 200,
        search_q: str = "",
    ) -> Response:
        fmeta = form_meta[form_slug]
        is_htmx = request.headers.get("HX-Request", "").lower() == "true"
        embedded = request.query_params.get("embedded") == "1"
        q_param, sort_spec, filter_field, filter_op, filter_value = _extract_form_view_params(request)
        eff_q = search_q or q_param
        csrf_tok = ensure_csrf_token(request)
        tmeta = table_meta.get(fmeta.get("resolved_table_slug") or "")
        rec = record or {}
        if tmeta:
            pk_attr = tmeta["pk_attr"]
        else:
            pk_attr = next((k for k in rec if str(k).endswith("_id")), None) or "id"
        record_nav: dict[str, Any] = {
            "total": 0,
            "pos": 0,
            "first_pk": None,
            "prev_pk": None,
            "next_pk": None,
            "last_pk": None,
            "options": [],
            "search_q": eff_q,
            "is_filtered": bool(eff_q or filter_field),
        }
        lookup_options: dict[str, list[tuple[str, str]]] = {}
        if db is not None:
            record_nav, lookup_options = _load_form_nav_and_lookups(
                db,
                fmeta,
                current_pk=rec.get(pk_attr),
                search_q=eff_q,
                sort_spec=sort_spec,
                filter_field=filter_field,
                filter_op=filter_op,
                filter_val=filter_value,
            )
        if (
            isinstance(startup_preference, dict)
            and db is not None
            and form_slug == str(startup_preference.get("form_slug") or startup_form_slug)
        ):
            _sp_tbl = str(startup_preference.get("table_slug") or "")
            _sp_pk = startup_preference.get("pk_value")
            _sp_val_attr = str(startup_preference.get("value_attr") or "")
            _sp_chk_attr = str(startup_preference.get("checkbox_attr") or "show_welcome")
            _sp_model = models_mod.MODEL_REGISTRY.get(_sp_tbl)
            if _sp_model is not None and _sp_pk is not None and _sp_val_attr:
                _sp_row = db.get(_sp_model, _sp_pk)
                if _sp_row is not None:
                    _sw_raw = getattr(_sp_row, _sp_val_attr, None)
                    rec = {
                        **rec,
                        _sp_chk_attr: (
                            bool(_sw_raw)
                            if isinstance(_sw_raw, bool)
                            else str(_sw_raw or "").strip().lower() in ("-1", "1", "true", "yes")
                        ),
                    }
        form_extra: dict[str, Any] = {}
        form_grid_rows: list[dict[str, Any]] = []
        form_grid_rows_alt: dict[str, Any] = {}
        if db is not None:
            form_extra, _rec_defaults = _collect_form_extra_context(db, form_slug, user, request, rec)
            for _dk, _dv in _rec_defaults.items():
                if not rec.get(_dk):
                    rec = {**rec, _dk: _dv}
            if fmeta.get("is_continuous"):
                _rows_q: list[dict[str, Any]] | None = None
                _qslug = fmeta.get("resolved_query_slug")
                if _qslug:
                    if hasattr(queries_mod, "execute_saved_query_ext"):
                        _qc, _qr, _qn = queries_mod.execute_saved_query_ext(db, _qslug, limit=1000)
                    else:
                        _qc, _qr, _qn = queries_gen_mod.execute_saved_query(db, _qslug, limit=1000)
                    if _qn is None:
                        _rows_q = _qr
                _tslug_c = fmeta.get("resolved_table_slug")
                if _rows_q is None and _tslug_c and _tslug_c in models_mod.MODEL_REGISTRY:
                    _cmodel = models_mod.MODEL_REGISTRY[_tslug_c]
                    _objs = list(db.execute(sa_select(_cmodel).limit(1000)).scalars().all())
                    _rows_q = [
                        {prop.key: getattr(_obj, prop.key, None) for prop in _obj.__mapper__.column_attrs}
                        for _obj in _objs
                    ]
                form_grid_rows = [
                    {str(k): _json_safe_cell(v) for k, v in _r.items()}
                    for _r in (_rows_q or [])
                ]
                _ogm = fmeta.get("option_group_modes")
                if isinstance(_ogm, dict) and _ogm.get("mode") == "query" and isinstance(_ogm.get("options"), dict):
                    for _opt_val, _opt_cfg in _ogm["options"].items():
                        _aqslug = str(_opt_cfg.get("query_slug") or "").strip() if isinstance(_opt_cfg, dict) else ""
                        if not _aqslug:
                            continue
                        if hasattr(queries_mod, "execute_saved_query_ext"):
                            _ac, _ar, _an = queries_mod.execute_saved_query_ext(db, _aqslug, limit=1000)
                        else:
                            _ac, _ar, _an = queries_gen_mod.execute_saved_query(db, _aqslug, limit=1000)
                        if _an is None:
                            form_grid_rows_alt[str(_opt_val)] = [
                                {str(k): _json_safe_cell(v) for k, v in _r.items()}
                                for _r in _ar
                            ]
        ctx = {
            **_base_shell_ctx(request, user, active_slug=form_slug, is_htmx=is_htmx or embedded),
            "form_meta": fmeta,
            "table_meta": tmeta,
            "pk_attr": pk_attr,
            "form_extra": form_extra,
            "form_grid_rows": form_grid_rows,
            "form_grid_rows_alt": form_grid_rows_alt,
            "record": rec,
            "record_nav": record_nav,
            "lookup_options": lookup_options,
            "errors": errors or {},
            "banner": banner,
            "csrf_token": csrf_tok,
            "embedded": embedded,
            "filter_field": filter_field,
            "filter_value": filter_value,
            "can_edit": bool(
                tmeta
                and not tmeta["readonly"]
                and fmeta.get("allow_edits", True)
                and role_rank.get(user.role.lower(), 0) >= 2
            ),
        }
        custom_tpl = app_dir / "templates" / app_slug / "custom" / f"{form_slug}.html"
        tpl_name = f"{app_slug}/custom/{form_slug}.html" if custom_tpl.is_file() else f"{app_slug}/forms/{form_slug}.html"
        resp = templates.TemplateResponse(request, tpl_name, ctx, status_code=status_code)
        return attach_csrf_cookie(resp, csrf_tok)

    def _save_startup_pref(db: Session, form_slug: str, form_data: dict[str, Any]) -> str | None:
        if not isinstance(startup_preference, dict):
            return None
        if form_slug != str(startup_preference.get("form_slug") or startup_form_slug):
            return None
        chk_attr = str(startup_preference.get("checkbox_attr") or "show_welcome")
        if chk_attr not in form_data:
            return None
        tbl_slug = str(startup_preference.get("table_slug") or "")
        pk_val = startup_preference.get("pk_value")
        val_attr = str(startup_preference.get("value_attr") or "")
        model = models_mod.MODEL_REGISTRY.get(tbl_slug)
        if model is not None and pk_val is not None and val_attr:
            row = db.get(model, pk_val)
            if row is not None:
                raw = str(form_data.get(chk_attr) or "").strip().lower()
                is_true = raw in ("1", "-1", "true", "on")
                true_v = startup_preference.get("true_value", "-1")
                false_v = startup_preference.get("false_value", "0")
                setattr(row, val_attr, true_v if is_true else false_v)
                db.commit()
        return chk_attr

    # --- Core Routes ---

    @router.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok", "app": app_slug, "domain": domain}

    @router.get("/", response_class=HTMLResponse)
    def app_index() -> RedirectResponse:
        if startup_form_slug and startup_form_slug in form_meta:
            return RedirectResponse(url=f"{mount_prefix}/forms/{startup_form_slug}", status_code=302)
        if first_table_slug:
            return RedirectResponse(url=f"{mount_prefix}/tables/{first_table_slug}", status_code=302)
        raise HTTPException(status_code=404, detail="No tables configured.")

    @router.get("/tables/{table_slug}", response_class=HTMLResponse)
    def table_view(table_slug: str, request: Request, user: ViewerUser) -> Response:
        meta_t = table_meta.get(table_slug)
        if not meta_t:
            raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
        is_htmx = request.headers.get("HX-Request", "").lower() == "true"
        csrf_tok = ensure_csrf_token(request)
        ctx = {
            **_base_shell_ctx(request, user, active_slug=table_slug, is_htmx=is_htmx),
            "table_meta": meta_t,
            "csrf_token": csrf_tok,
            "can_edit": (not meta_t["readonly"]) and role_rank.get(user.role.lower(), 0) >= 2,
        }
        resp = templates.TemplateResponse(request, f"{app_slug}/tables/{table_slug}.html", ctx)
        return attach_csrf_cookie(resp, csrf_tok)

    @router.get("/api/tables/{table_slug}")
    def api_list_table(
        table_slug: str,
        request: Request,
        db: DbSession,
        user: ViewerUser,
        page: int = 1,
        size: int = 50,
        q: str | None = None,
    ) -> dict[str, Any]:
        _ = user
        if table_slug not in table_meta:
            raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
        filter_specs, sort_field, sort_dir = _extract_tabulator_params(request)
        rows, total = queries_gen_mod.query_table_page(
            db,
            table_slug,
            page=page,
            size=size,
            sort_field=sort_field,
            sort_dir=sort_dir,
            filter_specs=filter_specs,
            quick_search=q,
        )
        out_schema = schemas_mod.SCHEMA_REGISTRY[table_slug]["out"]
        data = [out_schema.model_validate(r).model_dump(mode="json") for r in rows]
        last_page = max(1, math.ceil(total / max(1, size)))
        return {"last_page": last_page, "last_row": total, "data": data}

    @router.post("/api/tables/{table_slug}/replace-preview")
    async def api_replace_preview(
        table_slug: str,
        request: Request,
        db: DbSession,
        user: EditorUser,
        _csrf: CsrfGuard,
    ) -> dict[str, Any]:
        _ = user
        meta_t = table_meta.get(table_slug)
        if not meta_t:
            raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
        if meta_t["readonly"]:
            raise HTTPException(status_code=403, detail="Table is read-only.")
        body = await request.json()
        field = str(body.get("field") or "").strip().lower()
        find_text = str(body.get("find_text") or "")
        replace_text = str(body.get("replace_text") or "")
        match_mode = str(body.get("match_mode") or "any").lower()
        match_case = bool(body.get("match_case", False))
        editable_str_cols = {
            c["attr_name"] for c in meta_t["columns"] if c["py_type"] == "str" and not c["is_pk"] and not c["is_identity"]
        }
        if field not in editable_str_cols:
            raise HTTPException(status_code=422, detail=f"Column '{field}' does not support text replace.")
        if not find_text:
            raise HTTPException(status_code=422, detail="find_text is required.")
        return dict(
            crud_mod.preview_replace_field(
                db,
                table_slug,
                field=field,
                find_text=find_text,
                replace_text=replace_text,
                match_mode=match_mode,
                match_case=match_case,
            )
        )

    @router.post("/api/tables/{table_slug}/replace-commit")
    async def api_replace_commit(
        table_slug: str,
        request: Request,
        db: DbSession,
        user: EditorUser,
        _csrf: CsrfGuard,
    ) -> dict[str, Any]:
        meta_t = table_meta.get(table_slug)
        if not meta_t:
            raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
        if meta_t["readonly"]:
            raise HTTPException(status_code=403, detail="Table is read-only.")
        body = await request.json()
        field = str(body.get("field") or "").strip().lower()
        find_text = str(body.get("find_text") or "")
        replace_text = str(body.get("replace_text") or "")
        match_mode = str(body.get("match_mode") or "any").lower()
        match_case = bool(body.get("match_case", False))
        editable_str_cols = {
            c["attr_name"] for c in meta_t["columns"] if c["py_type"] == "str" and not c["is_pk"] and not c["is_identity"]
        }
        if field not in editable_str_cols:
            raise HTTPException(status_code=422, detail=f"Column '{field}' does not support text replace.")
        if not find_text:
            raise HTTPException(status_code=422, detail="find_text is required.")
        updated_count = crud_mod.commit_replace_field(
            db,
            table_slug,
            field=field,
            find_text=find_text,
            replace_text=replace_text,
            match_mode=match_mode,
            match_case=match_case,
            actor=user.username,
            request_id=request.headers.get("X-Request-ID"),
        )
        return {"updated_count": updated_count}

    @router.post("/api/tables/{table_slug}", status_code=status.HTTP_201_CREATED)
    async def api_create_record(
        table_slug: str,
        request: Request,
        db: DbSession,
        user: EditorUser,
        _csrf: CsrfGuard,
    ) -> JSONResponse:
        meta_t = table_meta.get(table_slug)
        if not meta_t:
            raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
        if meta_t["readonly"]:
            raise HTTPException(status_code=403, detail="Table is read-only.")
        payload = await request.json()
        try:
            obj = crud_mod.create_record(
                db, table_slug, payload, actor=user.username, request_id=request.headers.get("X-Request-ID")
            )
        except ValidationError as exc:
            return JSONResponse(status_code=422, content={"detail": exc.errors()})
        out_schema = schemas_mod.SCHEMA_REGISTRY[table_slug]["out"]
        return JSONResponse(
            status_code=201,
            content=out_schema.model_validate(obj).model_dump(mode="json"),
            headers={"HX-Trigger": '{"toast": "Record created"}'},
        )

    @router.patch("/api/tables/{table_slug}/{pk_value}")
    async def api_update_record(
        table_slug: str,
        pk_value: str,
        request: Request,
        db: DbSession,
        user: EditorUser,
        _csrf: CsrfGuard,
    ) -> JSONResponse:
        meta_t = table_meta.get(table_slug)
        if not meta_t:
            raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
        if meta_t["readonly"]:
            raise HTTPException(status_code=403, detail="Table is read-only.")
        payload = await request.json()
        typed_pk: Any = int(pk_value) if pk_value.lstrip("-").isdigit() else pk_value
        try:
            obj = crud_mod.update_record(
                db, table_slug, typed_pk, payload, actor=user.username, request_id=request.headers.get("X-Request-ID")
            )
        except ValidationError as exc:
            return JSONResponse(status_code=422, content={"detail": exc.errors()})
        except crud_mod.NotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except crud_mod.ConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        out_schema = schemas_mod.SCHEMA_REGISTRY[table_slug]["out"]
        return JSONResponse(
            status_code=200,
            content=out_schema.model_validate(obj).model_dump(mode="json"),
            headers={"HX-Trigger": '{"toast": "Record updated"}'},
        )

    @router.delete("/api/tables/{table_slug}/{pk_value}")
    def api_delete_record(
        table_slug: str,
        pk_value: str,
        version: int,
        request: Request,
        db: DbSession,
        user: EditorUser,
        _csrf: CsrfGuard,
    ) -> JSONResponse:
        meta_t = table_meta.get(table_slug)
        if not meta_t:
            raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
        if meta_t["readonly"]:
            raise HTTPException(status_code=403, detail="Table is read-only.")
        typed_pk: Any = int(pk_value) if pk_value.lstrip("-").isdigit() else pk_value
        try:
            crud_mod.delete_record(
                db,
                table_slug,
                typed_pk,
                expected_version=version,
                actor=user.username,
                request_id=request.headers.get("X-Request-ID"),
            )
        except crud_mod.NotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except crud_mod.ConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return JSONResponse(
            status_code=200,
            content={"deleted": True, "id": typed_pk},
            headers={"HX-Trigger": '{"toast": "Record deleted"}'},
        )

    @router.post("/api/tables/{table_slug}/bulk-update")
    async def api_bulk_update(
        table_slug: str,
        request: Request,
        db: DbSession,
        user: EditorUser,
        _csrf: CsrfGuard,
    ) -> JSONResponse:
        meta_t = table_meta.get(table_slug)
        if not meta_t:
            raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
        if meta_t["readonly"]:
            raise HTTPException(status_code=403, detail="Table is read-only.")
        try:
            body = schemas_mod.BulkUpdateRequest.model_validate(await request.json())
            updated = crud_mod.bulk_update_records(
                db, table_slug, body, actor=user.username, request_id=request.headers.get("X-Request-ID")
            )
        except ValidationError as exc:
            detail_msg = "; ".join(
                f"{'.'.join(str(p) for p in e.get('loc', ()))}: {e.get('msg', '')}" for e in exc.errors()
            )
            return JSONResponse(status_code=422, content={"detail": detail_msg})
        except crud_mod.ConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return JSONResponse(
            status_code=200,
            content={"updated": updated},
            headers={"HX-Trigger": f'{{"toast": "Updated {updated} record(s)"}}'},
        )

    @router.post("/api/tables/{table_slug}/bulk-delete")
    async def api_bulk_delete(
        table_slug: str,
        request: Request,
        db: DbSession,
        user: EditorUser,
        _csrf: CsrfGuard,
    ) -> JSONResponse:
        meta_t = table_meta.get(table_slug)
        if not meta_t:
            raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
        if meta_t["readonly"]:
            raise HTTPException(status_code=403, detail="Table is read-only.")
        try:
            body = schemas_mod.BulkDeleteRequest.model_validate(await request.json())
        except ValidationError as exc:
            return JSONResponse(status_code=422, content={"detail": exc.errors()})
        if not body.items:
            raise HTTPException(status_code=422, detail="At least one record must be selected.")
        try:
            deleted = crud_mod.bulk_delete_records(
                db, table_slug, body, actor=user.username, request_id=request.headers.get("X-Request-ID")
            )
        except crud_mod.ConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return JSONResponse(
            status_code=200,
            content={"deleted": deleted},
            headers={"HX-Trigger": f'{{"toast": "Deleted {deleted} record(s)"}}'},
        )

    @router.get("/api/tables/{table_slug}/distinct/{field}")
    def api_table_distinct_values(
        table_slug: str,
        field: str,
        db: DbSession,
        user: ViewerUser,
        limit: int = 200,
    ) -> dict[str, Any]:
        _ = user
        if table_slug not in table_meta:
            raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
        try:
            return dict(queries_gen_mod.query_distinct_values(db, table_slug, field, limit=limit))
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @router.post("/api/tables/{table_slug}/bulk-paste")
    async def api_bulk_paste(
        table_slug: str,
        request: Request,
        db: DbSession,
        user: EditorUser,
        _csrf: CsrfGuard,
    ) -> JSONResponse:
        meta_t = table_meta.get(table_slug)
        if not meta_t:
            raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
        if meta_t["readonly"]:
            raise HTTPException(status_code=403, detail="Table is read-only.")
        try:
            body = schemas_mod.BulkPasteRequest.model_validate(await request.json())
        except ValidationError as exc:
            return JSONResponse(status_code=422, content={"detail": exc.errors()})
        if not body.items:
            raise HTTPException(status_code=422, detail="At least one row is required for column paste.")
        editable_cols = {c["attr_name"] for c in meta_t["columns"] if not c["is_pk"] and not c["is_identity"]}
        target_field = body.field.strip().lower()
        if target_field not in editable_cols:
            raise HTTPException(status_code=422, detail=f"Column '{target_field}' is read-only or unknown.")
        try:
            updated = crud_mod.bulk_paste_column(
                db, table_slug, body, actor=user.username, request_id=request.headers.get("X-Request-ID")
            )
        except ValidationError as exc:
            detail_msg = "; ".join(
                f"{'.'.join(str(p) for p in e.get('loc', ()))}: {e.get('msg', '')}" for e in exc.errors()
            )
            return JSONResponse(status_code=422, content={"detail": detail_msg})
        except crud_mod.ConflictError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        return JSONResponse(
            status_code=200,
            content={"updated": updated},
            headers={"HX-Trigger": f'{{"toast": "Pasted {updated} value(s)"}}'},
        )

    @router.get("/tables/{table_slug}/export.xlsx")
    def export_table_excel(
        table_slug: str,
        request: Request,
        db: DbSession,
        user: ViewerUser,
    ) -> Response:
        _ = user
        meta_t = table_meta.get(table_slug)
        if not meta_t:
            raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
        filter_specs, sort_field, sort_dir = _extract_tabulator_params(request)
        rows, _ = queries_gen_mod.query_table_page(
            db, table_slug, page=1, size=10000, sort_field=sort_field, sort_dir=sort_dir, filter_specs=filter_specs
        )
        xlsx_bytes = crud_mod.export_table_xlsx(rows, meta_t["columns"], table_title=meta_t["title"])
        return Response(
            content=xlsx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{table_slug}.xlsx"'},
        )

    @router.get("/forms/{form_slug}", response_class=HTMLResponse)
    def form_new_view(form_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
        if form_slug not in form_meta:
            raise HTTPException(status_code=404, detail=f"Unknown form: {form_slug}")
        fmeta = form_meta[form_slug]
        rec: dict[str, Any] | None = None
        mode = (request.query_params.get("mode") or "").lower()
        embedded = request.query_params.get("embedded") == "1"
        search_q, sort_spec, filter_field, filter_op, filter_val = _extract_form_view_params(request)
        pos_raw = (request.query_params.get("pos") or "").strip()
        pos_idx = int(pos_raw) if pos_raw.isdigit() and int(pos_raw) >= 1 else 1
        tslug = fmeta.get("resolved_table_slug")
        qslug = fmeta.get("resolved_query_slug")
        _qloaded = False
        if not embedded and mode != "new" and fmeta.get("default_view", 0) in (0, 5) and qslug:
            _qcols, qrows, qnote = (
                queries_mod.execute_saved_query_ext(db, qslug, limit=max(1, pos_idx + 50))
                if hasattr(queries_mod, "execute_saved_query_ext")
                else queries_gen_mod.execute_saved_query(db, qslug, limit=max(1, pos_idx + 50))
            )
            if qnote is None and qrows:
                _idx = min(max(0, pos_idx - 1), len(qrows) - 1)
                _raw_qrow = dict(qrows[_idx])
                rec = dict(_raw_qrow)
                for _qk, _qv in _raw_qrow.items():
                    _snk = re.sub(r"[^a-z0-9]+", "_", str(_qk).strip().lower()).strip("_")
                    if _snk and _snk not in rec:
                        rec[_snk] = _qv
                if tslug and tslug in table_meta:
                    _pk_a = table_meta[tslug]["pk_attr"]
                    _qpk = rec.get(_pk_a)
                    if _qpk is not None:
                        _orm_obj = db.get(models_mod.MODEL_REGISTRY[tslug], _qpk)
                        if _orm_obj is not None:
                            _out_s = schemas_mod.SCHEMA_REGISTRY[tslug]["out"]
                            rec = {**rec, **_out_s.model_validate(_orm_obj).model_dump(mode="json")}
                _qloaded = True
        if (
            not _qloaded
            and not embedded
            and mode != "new"
            and fmeta.get("default_view", 0) in (0, 5)
            and tslug
            and tslug in table_meta
        ):
            model = models_mod.MODEL_REGISTRY[tslug]
            tmeta = table_meta[tslug]
            order_cols, _ = _resolve_form_order_cols(model, tmeta, sort_spec)
            fkwargs = {"filter_field": filter_field, "filter_op": filter_op, "filter_val": filter_val}
            stmt = _apply_form_search_filter(
                sa_select(model).order_by(*order_cols),
                model,
                tmeta,
                search_q,
                **fkwargs,
            )
            target_obj = db.execute(stmt.offset(pos_idx - 1).limit(1)).scalar_one_or_none()
            if target_obj is None and pos_idx > 1:
                pk_col = getattr(model, tmeta["pk_attr"])
                target_obj = db.execute(
                    _apply_form_search_filter(
                        sa_select(model).order_by(pk_col.desc()).limit(1),
                        model,
                        tmeta,
                        search_q,
                        **fkwargs,
                    )
                ).scalar_one_or_none()
            if target_obj is not None:
                out_schema = schemas_mod.SCHEMA_REGISTRY[tslug]["out"]
                rec = out_schema.model_validate(target_obj).model_dump(mode="json")
        if rec is None and tslug and tslug in table_meta and (mode == "new" or fmeta.get("default_view", 0) == 0):
            defaults = {
                c["attr_name"]: c["default_value"]
                for c in table_meta[tslug]["columns"]
                if c.get("default_value") is not None
            }
            if defaults:
                rec = defaults
        return render_form_response(request, form_slug, user, db=db, record=rec, search_q=search_q)

    @router.get("/forms/{form_slug}/{pk_value}", response_class=HTMLResponse)
    def form_edit_view(form_slug: str, pk_value: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
        fmeta = form_meta.get(form_slug)
        if not fmeta:
            raise HTTPException(status_code=404, detail=f"Unknown form: {form_slug}")
        search_q = (request.query_params.get("q") or "").strip()
        tslug = fmeta.get("resolved_table_slug")
        qslug = fmeta.get("resolved_query_slug")
        rec: dict[str, Any] | None = None
        if tslug and tslug in table_meta:
            model = models_mod.MODEL_REGISTRY[tslug]
            pk_attr = table_meta[tslug]["pk_attr"]
            typed_pk: Any = int(pk_value) if pk_value.lstrip("-").isdigit() else pk_value
            obj = db.execute(sa_select(model).where(getattr(model, pk_attr) == typed_pk)).scalar_one_or_none()
            if obj is None:
                raise HTTPException(status_code=404, detail=f"Record {pk_value} not found")
            out_schema = schemas_mod.SCHEMA_REGISTRY[tslug]["out"]
            rec = out_schema.model_validate(obj).model_dump(mode="json")
        elif qslug:
            _qcols, qrows, qnote = (
                queries_mod.execute_saved_query_ext(db, qslug, limit=1000)
                if hasattr(queries_mod, "execute_saved_query_ext")
                else queries_gen_mod.execute_saved_query(db, qslug, limit=1000)
            )
            if qnote is None:
                def _norm_query_row(raw: dict[str, Any]) -> dict[str, Any]:
                    out = dict(raw)
                    for _qk, _qv in raw.items():
                        _sn = re.sub(r"[^a-z0-9]+", "_", str(_qk).strip().lower()).strip("_")
                        if _sn and _sn not in out:
                            out[_sn] = _qv
                    return out

                _pk_ctrl = next(
                    (
                        str(c.get("attr_name"))
                        for c in (fmeta.get("controls") or [])
                        if c.get("attr_name")
                        and (str(c.get("attr_name")).endswith("_id") or str(c.get("attr_name")) == "id")
                    ),
                    None,
                )
                for _r in qrows:
                    _nr = _norm_query_row(_r)
                    _pk_attr = _pk_ctrl or next(
                        (str(k) for k in _nr if str(k).endswith("_id") or str(k) == "id"),
                        None,
                    )
                    if _pk_attr and str(_nr.get(_pk_attr)) == str(pk_value):
                        rec = _nr
                        break
                if rec is None:
                    raise HTTPException(status_code=404, detail=f"Record {pk_value} not found")
        if rec is None:
            return render_form_response(request, form_slug, user, db=db, search_q=search_q)
        return render_form_response(request, form_slug, user, db=db, record=rec, search_q=search_q)

    @router.post("/forms/{form_slug}", response_class=HTMLResponse)
    async def form_create_submit(
        form_slug: str, request: Request, db: DbSession, user: EditorUser, _csrf: CsrfGuard
    ) -> Response:
        fmeta = form_meta.get(form_slug)
        if not fmeta:
            raise HTTPException(status_code=404, detail=f"Unknown form: {form_slug}")
        tslug = fmeta.get("resolved_table_slug")
        if not tslug or tslug not in table_meta:
            raise HTTPException(status_code=400, detail="Unbound form cannot persist records.")
        form_data = dict(await request.form())
        _consumed_pref = _save_startup_pref(db, form_slug, form_data)
        action_flag = str(form_data.get("_action") or "")
        _skip_keys = {"version", "csrf_token", "_action"}
        if _consumed_pref:
            _skip_keys.add(_consumed_pref)
        cleaned = {k: v for k, v in form_data.items() if str(v).strip() != "" and k not in _skip_keys}
        try:
            obj = crud_mod.create_record(
                db, tslug, cleaned, actor=user.username, request_id=request.headers.get("X-Request-ID")
            )
        except ValidationError as exc:
            field_errs = {str(e["loc"][0]): str(e["msg"]) for e in exc.errors() if e.get("loc")}
            return render_form_response(
                request,
                form_slug,
                user,
                db=db,
                record=form_data,
                errors=field_errs,
                banner=("error", "Validation Error", "Please correct the highlighted fields."),
                status_code=422,
            )
        out_schema = schemas_mod.SCHEMA_REGISTRY[tslug]["out"]
        rec = {} if action_flag == "save_and_new" else out_schema.model_validate(obj).model_dump(mode="json")
        msg = "Record created. Ready for next entry." if action_flag == "save_and_new" else "Record created successfully."
        resp = render_form_response(
            request, form_slug, user, db=db, record=rec, banner=("success", "Saved", msg)
        )
        resp.headers["HX-Trigger"] = '{"toast": "Saved"}'
        return resp

    @router.post("/forms/{form_slug}/{pk_value}", response_class=HTMLResponse)
    async def form_update_submit(
        form_slug: str, pk_value: str, request: Request, db: DbSession, user: EditorUser, _csrf: CsrfGuard
    ) -> Response:
        fmeta = form_meta.get(form_slug)
        if not fmeta:
            raise HTTPException(status_code=404, detail=f"Unknown form: {form_slug}")
        tslug = fmeta.get("resolved_table_slug")
        if not tslug or tslug not in table_meta:
            raise HTTPException(status_code=400, detail="Unbound form cannot persist records.")
        form_data = dict(await request.form())
        _consumed_pref = _save_startup_pref(db, form_slug, form_data)
        action_flag = str(form_data.get("_action") or "")
        _skip_keys = {"csrf_token", "_action"}
        if _consumed_pref:
            _skip_keys.add(_consumed_pref)
        req_missing = {
            c["attr_name"]: f"{c['label']} is required."
            for c in table_meta[tslug]["columns"]
            if (
                not c["nullable"]
                and not c["is_pk"]
                and not c["is_identity"]
                and not c["boolean_neg1_to_1"]
                and c["attr_name"] in form_data
                and str(form_data[c["attr_name"]]).strip() == ""
            )
        }
        if req_missing:
            return render_form_response(
                request,
                form_slug,
                user,
                db=db,
                record=form_data,
                errors=req_missing,
                banner=("error", "Validation Error", "Please correct the highlighted fields."),
                status_code=422,
            )
        cleaned: dict[str, Any] = {k: v for k, v in form_data.items() if str(v).strip() != "" and k not in _skip_keys}
        typed_pk: Any = int(pk_value) if pk_value.lstrip("-").isdigit() else pk_value
        try:
            obj = crud_mod.update_record(
                db, tslug, typed_pk, cleaned, actor=user.username, request_id=request.headers.get("X-Request-ID")
            )
        except ValidationError as exc:
            field_errs = {str(e["loc"][0]): str(e["msg"]) for e in exc.errors() if e.get("loc")}
            return render_form_response(
                request,
                form_slug,
                user,
                db=db,
                record=form_data,
                errors=field_errs,
                banner=("error", "Validation Error", "Please correct the highlighted fields."),
                status_code=422,
            )
        except crud_mod.NotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except crud_mod.ConflictError as exc:
            return render_form_response(
                request,
                form_slug,
                user,
                db=db,
                record=form_data,
                banner=("conflict", "Concurrency Conflict (HTTP 409)", str(exc)),
                status_code=409,
            )
        out_schema = schemas_mod.SCHEMA_REGISTRY[tslug]["out"]
        rec = {} if action_flag == "save_and_new" else out_schema.model_validate(obj).model_dump(mode="json")
        msg = "Changes saved. Ready for next entry." if action_flag == "save_and_new" else "Changes saved."
        resp = render_form_response(
            request, form_slug, user, db=db, record=rec, banner=("success", "Updated", msg)
        )
        resp.headers["HX-Trigger"] = '{"toast": "Updated"}'
        return resp

    @router.post("/forms/{form_slug}/{pk_value}/delete", response_class=HTMLResponse)
    async def form_delete_submit(
        form_slug: str, pk_value: str, request: Request, db: DbSession, user: EditorUser, _csrf: CsrfGuard
    ) -> Response:
        fmeta = form_meta.get(form_slug)
        if not fmeta:
            raise HTTPException(status_code=404, detail=f"Unknown form: {form_slug}")
        tslug = fmeta.get("resolved_table_slug")
        if not tslug or tslug not in table_meta:
            raise HTTPException(status_code=400, detail="Unbound form cannot delete records.")
        form_data = dict(await request.form())
        typed_pk: Any = int(pk_value) if pk_value.lstrip("-").isdigit() else pk_value
        raw_ver = str(form_data.get("version") or "").strip()
        if raw_ver.lstrip("-").isdigit():
            expected_version = int(raw_ver)
        else:
            model = models_mod.MODEL_REGISTRY[tslug]
            pk_attr = table_meta[tslug]["pk_attr"]
            existing = db.execute(sa_select(model).where(getattr(model, pk_attr) == typed_pk)).scalar_one_or_none()
            if existing is None:
                raise HTTPException(status_code=404, detail=f"Record {pk_value} not found")
            expected_version = int(getattr(existing, "version", 1))
        try:
            crud_mod.delete_record(
                db,
                tslug,
                typed_pk,
                expected_version=expected_version,
                actor=user.username,
                request_id=request.headers.get("X-Request-ID"),
            )
        except crud_mod.NotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except crud_mod.ConflictError as exc:
            return render_form_response(
                request,
                form_slug,
                user,
                db=db,
                record=form_data,
                banner=("conflict", "Concurrency Conflict (HTTP 409)", str(exc)),
                status_code=409,
            )
        resp = render_form_response(
            request, form_slug, user, db=db, record={}, banner=("success", "Deleted", "Record deleted.")
        )
        resp.headers["HX-Trigger"] = '{"toast": "Record deleted"}'
        return resp

    @router.get("/queries/{query_slug}", response_class=HTMLResponse)
    def query_view(query_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
        qmeta = queries_gen_mod.SAVED_QUERY_META.get(query_slug)
        if not qmeta:
            raise HTTPException(status_code=404, detail=f"Unknown query: {query_slug}")
        if hasattr(queries_mod, "execute_saved_query_ext"):
            query_params = dict(request.query_params)
            try:
                cols, rows, review_note = queries_mod.execute_saved_query_ext(db, query_slug, params=query_params)
            except TypeError:
                cols, rows, review_note = queries_mod.execute_saved_query_ext(db, query_slug)
        else:
            cols, rows, review_note = queries_gen_mod.execute_saved_query(db, query_slug)
        is_htmx = request.headers.get("HX-Request", "").lower() == "true"
        ctx = {
            **_base_shell_ctx(request, user, active_slug=query_slug, is_htmx=is_htmx),
            "query_meta": qmeta,
            "columns": cols,
            "rows": rows,
            "review_note": review_note,
        }
        return templates.TemplateResponse(request, f"{app_slug}/queries/{query_slug}.html", ctx)

    @router.get("/reports/{report_slug}", response_class=HTMLResponse)
    def report_view(report_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
        if report_slug not in report_mod.REPORT_META:
            raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
        qparams = dict(request.query_params) or None
        rctx = report_mod.build_report_context(db, report_slug, query_params=qparams)
        is_htmx = request.headers.get("HX-Request", "").lower() == "true"
        ctx = {
            **_base_shell_ctx(request, user, active_slug=report_slug, is_htmx=is_htmx),
            "report": rctx,
        }
        return templates.TemplateResponse(request, f"{app_slug}/reports/{report_slug}.html", ctx)

    @router.get("/reports/{report_slug}/print", response_class=HTMLResponse)
    def report_print_view(report_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
        _ = user
        if report_slug not in report_mod.REPORT_META:
            raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
        qparams = dict(request.query_params) or None
        rctx = report_mod.build_report_context(db, report_slug, query_params=qparams)
        return templates.TemplateResponse(
            request,
            f"{app_slug}/reports_print/{report_slug}.html",
            {"request": request, "report": rctx, "app_title": app_title},
        )

    @router.get("/reports/{report_slug}/pdf")
    def report_download_pdf(report_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
        _ = user
        if report_slug not in report_mod.REPORT_META:
            raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
        qparams = dict(request.query_params) or None
        pdf_bytes = report_mod.render_report_pdf_bytes(
            db, report_slug, app_title=app_title, query_params=qparams
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": f'inline; filename="{report_slug}.pdf"'},
        )

    @router.get("/reports/{report_slug}/export.xlsx")
    def report_export_excel(report_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
        _ = user
        if report_slug not in report_mod.REPORT_META:
            raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
        qparams = dict(request.query_params) or None
        rctx = report_mod.build_report_context(db, report_slug, query_params=qparams)
        xlsx_bytes = report_mod.export_report_xlsx(rctx)
        return Response(
            content=xlsx_bytes,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{report_slug}.xlsx"'},
        )

    @router.get("/macros/{macro_slug}", response_class=HTMLResponse)
    def macro_view(macro_slug: str, request: Request, user: EditorUser) -> Response:
        mmeta = macro_meta.get(macro_slug)
        if not mmeta:
            raise HTTPException(status_code=404, detail=f"Unknown macro: {macro_slug}")
        is_htmx = request.headers.get("HX-Request", "").lower() == "true"
        ctx = {
            **_base_shell_ctx(request, user, active_slug=macro_slug, is_htmx=is_htmx),
            "macro_meta": mmeta,
        }
        return templates.TemplateResponse(request, f"{app_slug}/macros/{macro_slug}.html", ctx)

    return AppRuntimeBundle(
        router=router,
        templates=templates,
        get_external_data_menu=get_external_data_menu,
        get_design_inspector_caps=get_design_inspector_caps,
        register_form_context_hook=register_form_context_hook,
        render_form_response=render_form_response,
    )
