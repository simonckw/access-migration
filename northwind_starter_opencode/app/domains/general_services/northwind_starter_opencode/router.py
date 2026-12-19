"""Facade over deterministic router_gen (governed Northwind action routes below CUSTOM_EXTENSIONS)."""

from __future__ import annotations

import json
import os
from collections.abc import Generator
from typing import Annotated
from urllib.parse import quote, quote_plus

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy import create_engine, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from . import models, router_gen
from .router_gen import (
    CsrfGuard,
    DbSession,
    EditorUser,
    ViewerUser,
    _render_form_response,
    get_current_user,
    get_db,
    schemas_gen,
)
from .services import domain_service, report_service, report_tasks

# === CUSTOM_EXTENSIONS ===

router = APIRouter(prefix=router_gen.MOUNT_PREFIX)

_REPORT_RO_ENGINE: Engine | None = None


def _get_report_engine(url: str) -> Engine:
    global _REPORT_RO_ENGINE
    if _REPORT_RO_ENGINE is None:
        _REPORT_RO_ENGINE = create_engine(url, pool_pre_ping=True, pool_size=5, max_overflow=10)
    return _REPORT_RO_ENGINE


def get_report_db(db: Annotated[Session, Depends(get_db)]) -> Generator[Session, None, None]:
    """Route report reads over the read-only SVC_FASTAPI_RO pool when configured."""
    ro_url = os.environ.get("DATABASE_RO_URL", "")
    app_env = os.environ.get("APP_ENV", "dev").lower()
    if not ro_url or ro_url.startswith("sqlite") or app_env == "test":
        yield db
        return
    engine = _get_report_engine(ro_url)
    ro_session = Session(engine)
    try:
        yield ro_session
    finally:
        ro_session.close()


ReportDb = Annotated[Session, Depends(get_report_db)]


def _toast_header(message: str, level: str = "success") -> str:
    return json.dumps({"toast": {"message": message, "level": level}})


@router.post("/forms/frm_login/actions/login", response_class=HTMLResponse)
async def login_select_employee(
    request: Request,
    db: DbSession,
    user: ViewerUser,
    _csrf: CsrfGuard,
) -> Response:
    """Port of frmLogin.cmdLogin_Click: validate employee selection, persist HttpOnly cookie, redirect to Main Menu."""
    form_data = dict(await request.form())
    raw_emp = str(form_data.get("cbo_employee") or form_data.get("employee_id") or "").strip()
    if not raw_emp.isdigit():
        return _render_form_response(
            request,
            "frm_login",
            user,
            db=db,
            record={"cbo_employee": ""},
            errors={"cbo_employee": "You must select a user to login as. Please select someone now."},
            banner=("error", "Select a Login", "You must select a user to login as. Please select someone now."),
            status_code=422,
        )
    emp = db.get(models.Employees, int(raw_emp))
    if emp is None:
        return _render_form_response(
            request,
            "frm_login",
            user,
            db=db,
            record={"cbo_employee": raw_emp},
            errors={"cbo_employee": "Selected employee was not found."},
            banner=("error", "Select a Login", "Selected employee was not found."),
            status_code=422,
        )
    title = domain_service.set_app_title(db, include_user_name=True, employee_id=int(emp.employee_id))
    resp = Response(status_code=200)
    resp.set_cookie(
        domain_service.LOGIN_EMPLOYEE_COOKIE_NAME,
        str(emp.employee_id),
        httponly=True,
        samesite="lax",
        path=router_gen.MOUNT_PREFIX,
    )
    resp.headers["HX-Redirect"] = f"{router_gen.MOUNT_PREFIX}/forms/frm_main_menu"
    resp.headers["HX-Trigger"] = _toast_header(f"Signed in as {emp.full_name_fnln} ({title})")
    return resp


def _render_order_after_action(
    request: Request,
    db: DbSession,
    user: EditorUser,
    order: models.Orders,
    message: str,
) -> Response:
    rec = schemas_gen.SCHEMA_REGISTRY["orders"]["out"].model_validate(order).model_dump(mode="json")
    resp = _render_form_response(
        request,
        "frm_order_details",
        user,
        db=db,
        record=rec,
        banner=("success", "Order Updated", message),
    )
    resp.headers["HX-Trigger"] = _toast_header(message)
    return resp


@router.post("/forms/frm_order_details/{pk_value}/actions/ship", response_class=HTMLResponse)
def order_ship_action(
    pk_value: int,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> Response:
    try:
        order = domain_service.ship_order(db, pk_value, actor=user.username, request_id=request.headers.get("X-Request-ID"))
    except domain_service.DomainError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _render_order_after_action(request, db, user, order, f"Order #{pk_value} marked Shipped.")


@router.post("/forms/frm_order_details/{pk_value}/actions/payment", response_class=HTMLResponse)
def order_payment_action(
    pk_value: int,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> Response:
    try:
        order = domain_service.receive_payment(db, pk_value, actor=user.username, request_id=request.headers.get("X-Request-ID"))
    except domain_service.DomainError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _render_order_after_action(request, db, user, order, f"Payment recorded for Order #{pk_value}.")


@router.post("/forms/frm_order_details/{pk_value}/actions/close_order", response_class=HTMLResponse)
def order_close_action(
    pk_value: int,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> Response:
    try:
        order = domain_service.close_order(db, pk_value, actor=user.username, request_id=request.headers.get("X-Request-ID"))
    except domain_service.DomainError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return _render_order_after_action(request, db, user, order, f"Order #{pk_value} closed.")


@router.post("/forms/sfrm_admin_internet_orders/actions/create_orders", response_class=HTMLResponse)
async def admin_create_internet_orders(
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> Response:
    form_data = dict(await request.form())
    raw_cnt = str(form_data.get("txt_count") or form_data.get("count") or "5").strip()
    cnt = int(raw_cnt) if raw_cnt.isdigit() else 5
    try:
        ids = domain_service.create_random_orders(db, cnt, actor=user.username, request_id=request.headers.get("X-Request-ID"))
        banner = ("success", "Internet Orders Created", f"Created {len(ids)} order(s): #{ids[0]}..#{ids[-1]}.")
    except domain_service.DomainError as exc:
        banner = ("error", "Invalid Count", str(exc))
    resp = _render_form_response(request, "sfrm_admin_internet_orders", user, db=db, banner=banner)
    resp.headers["HX-Trigger"] = _toast_header(banner[2], "success" if banner[0] == "success" else "error")
    return resp


@router.post("/forms/sfrm_admin_reset_dates/actions/reset_dates", response_class=HTMLResponse)
def admin_reset_dates(
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> Response:
    delta = domain_service.set_dates_to_current(db, actor=user.username, request_id=request.headers.get("X-Request-ID"))
    msg = f"Shifted order dates forward by {delta} day(s)." if delta > 0 else "Order dates are already current."
    resp = _render_form_response(request, "sfrm_admin_reset_dates", user, db=db, banner=("success", "Dates Reset", msg))
    resp.headers["HX-Trigger"] = _toast_header(msg)
    return resp


@router.post("/forms/sfrm_admin_delete_test_data/actions/remove_test_data", response_class=HTMLResponse)
def admin_remove_test_data(
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> Response:
    deleted = domain_service.remove_test_data(db, actor=user.username, request_id=request.headers.get("X-Request-ID"))
    msg = f"Removed {deleted} simulated Internet Order record(s)."
    resp = _render_form_response(request, "sfrm_admin_delete_test_data", user, db=db, banner=("success", "Test Data Removed", msg))
    resp.headers["HX-Trigger"] = _toast_header(msg)
    return resp


@router.post("/forms/frm_customer_detail/{pk_value}/actions/map", response_class=HTMLResponse)
def customer_map_action(
    pk_value: int,
    request: Request,
    db: DbSession,
    user: ViewerUser,
    _csrf: CsrfGuard,
) -> Response:
    cust = db.get(models.Customers, pk_value)
    if cust is None:
        raise HTTPException(status_code=404, detail=f"Customer {pk_value} not found")
    parts = [p.strip() for p in (cust.address, cust.city, cust.state, cust.zip) if p and p.strip()]
    msg = (
        f"Map URL: https://www.bing.com/maps?where1={quote_plus(', '.join(parts))}"
        if parts
        else "No address on file for this customer."
    )
    rec = schemas_gen.SCHEMA_REGISTRY["customers"]["out"].model_validate(cust).model_dump(mode="json")
    resp = _render_form_response(request, "frm_customer_detail", user, db=db, record=rec, banner=("info", "Customer Map", msg))
    resp.headers["HX-Trigger"] = _toast_header(msg, "info")
    return resp


@router.post("/forms/frm_customer_detail/{pk_value}/actions/email", response_class=HTMLResponse)
def customer_email_action(
    pk_value: int,
    request: Request,
    db: DbSession,
    user: ViewerUser,
    _csrf: CsrfGuard,
) -> Response:
    cust = db.get(models.Customers, pk_value)
    if cust is None:
        raise HTTPException(status_code=404, detail=f"Customer {pk_value} not found")
    addr = (cust.primary_contact_email_address or "").strip()
    msg = f"mailto:{quote(addr, safe='@.+')}" if addr else "No email address on file for this customer."
    rec = schemas_gen.SCHEMA_REGISTRY["customers"]["out"].model_validate(cust).model_dump(mode="json")
    resp = _render_form_response(request, "frm_customer_detail", user, db=db, record=rec, banner=("info", "Customer Email", msg))
    resp.headers["HX-Trigger"] = _toast_header(msg, "info")
    return resp


@router.post("/forms/frm_customer_detail/actions/email_list", response_class=HTMLResponse)
def customer_email_list_action(
    request: Request,
    db: DbSession,
    user: ViewerUser,
    _csrf: CsrfGuard,
) -> Response:
    rows = db.execute(select(models.Customers.primary_contact_email_address)).scalars().all()
    emails = [e.strip() for e in rows if e and e.strip()]
    msg = f"{len(emails)} customer email(s): {', '.join(emails)}" if emails else "No customer email addresses found."
    resp = _render_form_response(request, "frm_customer_detail", user, db=db, banner=("info", "Customer Email List", msg))
    resp.headers["HX-Trigger"] = _toast_header(msg, "info")
    return resp


@router.post("/forms/frm_employee_detail/{pk_value}/actions/email", response_class=HTMLResponse)
def employee_email_action(
    pk_value: int,
    request: Request,
    db: DbSession,
    user: ViewerUser,
    _csrf: CsrfGuard,
) -> Response:
    emp = db.get(models.Employees, pk_value)
    if emp is None:
        raise HTTPException(status_code=404, detail=f"Employee {pk_value} not found")
    addr = (emp.email_address or "").strip()
    msg = f"mailto:{quote(addr, safe='@.+')}" if addr else "No email address on file for this employee."
    rec = schemas_gen.SCHEMA_REGISTRY["employees"]["out"].model_validate(emp).model_dump(mode="json")
    resp = _render_form_response(request, "frm_employee_detail", user, db=db, record=rec, banner=("info", "Employee Email", msg))
    resp.headers["HX-Trigger"] = _toast_header(msg, "info")
    return resp


# === Stage 4d IT-authored report routes (custom report_service logic/templates) ===


@router.get("/reports/{report_slug}", response_class=HTMLResponse)
def report_view_stage4d(
    report_slug: str,
    request: Request,
    db: ReportDb,
    user: ViewerUser,
) -> Response:
    if report_slug not in report_service.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
    raw_params = dict(request.query_params)
    filter_error: str | None = None
    status_code = 200
    try:
        rctx = report_service.build_report_context(db, report_slug, params=raw_params)
    except report_service.ReportFilterError as exc:
        filter_error = str(exc)
        status_code = 422
        rctx = report_service.build_report_context(
            db, report_slug, params={"all_dates": "1"}
        )
    is_htmx = request.headers.get("HX-Request", "").lower() == "true"
    ctx = {
        "request": request,
        "app_title": router_gen.APP_TITLE,
        "app_home_url": f"{router_gen.MOUNT_PREFIX}/",
        "mount_prefix": router_gen.MOUNT_PREFIX,
        "current_user": user,
        "nav_groups": router_gen.nav_registry.filter_nav_for_role(user.role),
        "nav_categories": router_gen.nav_registry.filter_nav_categories_for_role(user.role),
        "external_data_menu": router_gen._get_external_data_menu(user.role),
        "show_document_tabs": router_gen.SHOW_DOCUMENT_TABS,
        "active_nav_slug": report_slug,
        "report": rctx,
        "filter_error": filter_error,
        "is_htmx_partial": is_htmx,
    }
    return router_gen.templates.TemplateResponse(
        request,
        "northwind_starter_opencode/reports_custom/report_view.html",
        ctx,
        status_code=status_code,
    )


@router.get("/reports/{report_slug}/print", response_class=HTMLResponse)
def report_print_view_stage4d(
    report_slug: str,
    request: Request,
    db: ReportDb,
    user: ViewerUser,
) -> Response:
    if report_slug not in report_service.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
    try:
        html = report_service.render_report_print_html_for_db(
            db,
            report_slug,
            app_title=router_gen.APP_TITLE,
            params=dict(request.query_params),
        )
    except report_service.ReportFilterError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return HTMLResponse(content=html)


@router.get("/reports/{report_slug}/pdf")
def report_download_pdf_stage4d(
    report_slug: str,
    request: Request,
    db: ReportDb,
    user: ViewerUser,
) -> Response:
    if report_slug not in report_service.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
    try:
        pdf_bytes = report_service.render_report_pdf_bytes(
            db,
            report_slug,
            app_title=router_gen.APP_TITLE,
            params=dict(request.query_params),
        )
    except report_service.ReportFilterError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{report_slug}.pdf"'},
    )


@router.get("/reports/{report_slug}/export.xlsx")
def report_export_excel_stage4d(
    report_slug: str,
    request: Request,
    db: ReportDb,
    user: ViewerUser,
) -> Response:
    if report_slug not in report_service.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
    try:
        rctx = report_service.build_report_context(
            db, report_slug, params=dict(request.query_params)
        )
    except report_service.ReportFilterError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    xlsx_bytes = report_service.export_report_xlsx(rctx)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{report_slug}.xlsx"'},
    )


@router.post("/reports/{report_slug}/pdf-async")
def report_enqueue_pdf_async(
    report_slug: str,
    request: Request,
    user: ViewerUser,
) -> JSONResponse:
    if report_slug not in report_service.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
    raw_params = dict(request.query_params)
    try:
        report_service.resolve_date_filter(report_slug, raw_params)
    except report_service.ReportFilterError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    job_id = report_tasks.enqueue_pdf_job(
        report_slug,
        app_title=router_gen.APP_TITLE,
        params=raw_params or None,
    )
    return JSONResponse(
        status_code=202,
        content={
            "job_id": job_id,
            "report_slug": report_slug,
            "status": "queued",
            "poll_url": f"{router_gen.MOUNT_PREFIX}/reports/jobs/{job_id}",
        },
    )


@router.get("/reports/jobs/{job_id}")
def report_pdf_job_status(job_id: str, user: ViewerUser) -> JSONResponse:
    result = report_tasks.celery_app.AsyncResult(job_id)
    payload: dict[str, object] = {"job_id": job_id, "status": str(result.status).lower()}
    if result.successful() and isinstance(result.result, dict):
        payload["result"] = result.result
        payload["download_url"] = f"{router_gen.MOUNT_PREFIX}/reports/jobs/{job_id}/download"
    elif result.failed():
        payload["error"] = str(result.result)
    return JSONResponse(content=payload)


@router.get("/reports/jobs/{job_id}/download")
def report_pdf_job_download(job_id: str, user: ViewerUser) -> Response:
    result = report_tasks.celery_app.AsyncResult(job_id)
    if not result.successful() or not isinstance(result.result, dict):
        raise HTTPException(status_code=409, detail="Report job is not complete.")
    storage_uri = str(result.result.get("storage_uri") or "")
    try:
        pdf_bytes = report_tasks.load_stored_pdf(storage_uri)
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{result.result.get("report_slug", "report")}.pdf"'
        },
    )


for _route in router_gen.router.routes:
    router.routes.append(_route)

__all__ = ["get_current_user", "get_db", "router"]
