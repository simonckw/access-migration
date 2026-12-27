"""Facade over deterministic router_gen (mount custom routes below CUSTOM_EXTENSIONS)."""

from .router_gen import *  # noqa: I001

# === CUSTOM_EXTENSIONS ===

import html as _html
from typing import Annotated as _Annotated
from urllib.parse import quote as _url_quote

from fastapi import Depends as _Depends
from fastapi import HTTPException, Request, Response
from fastapi.responses import HTMLResponse
from sqlalchemy import select

from . import models as _models
from . import router_gen as _router_gen
from .services import domain_service as _ds
from .services import report_service as _report_service

AdminUser = _Annotated[CurrentUser, _Depends(require_role("admin"))]

# Ensure Table Data Macro BeforeChange audit hooks are always registered on router import.
_ds.register_audit_hooks()

# Replace generic report_gen routes with parameter-aware report routes (FIND-074)
_OVERRIDDEN_REPORT_PATHS = {
    f"{MOUNT_PREFIX}/reports/{{report_slug}}",
    f"{MOUNT_PREFIX}/reports/{{report_slug}}/print",
    f"{MOUNT_PREFIX}/reports/{{report_slug}}/pdf",
    f"{MOUNT_PREFIX}/reports/{{report_slug}}/export.xlsx",
}
router.routes[:] = [
    _r for _r in router.routes if getattr(_r, "path", None) not in _OVERRIDDEN_REPORT_PATHS
]


@router.get("/reports/{report_slug}", response_class=HTMLResponse)
def report_view_ext(
    report_slug: str,
    request: Request,
    db: DbSession,
    user: ViewerUser,
) -> Response:
    if report_slug not in _report_service.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
    raw_params = dict(request.query_params)
    try:
        rctx = _report_service.build_parameterized_report_context(
            db, report_slug, raw_params=raw_params
        )
    except _report_service.ReportParamError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    is_htmx = request.headers.get("HX-Request", "").lower() == "true"
    ctx = {
        "request": request,
        "app_title": APP_TITLE,
        "app_home_url": f"{MOUNT_PREFIX}/",
        "mount_prefix": MOUNT_PREFIX,
        "current_user": user,
        "nav_groups": nav_registry.filter_nav_for_role(user.role),
        "nav_categories": nav_registry.filter_nav_categories_for_role(user.role),
        "external_data_menu": _router_gen._get_external_data_menu(user.role),
        "design_inspector_caps": _router_gen._get_design_inspector_caps(user.role),
        "show_document_tabs": SHOW_DOCUMENT_TABS,
        "active_nav_slug": report_slug,
        "report": rctx,
        "is_htmx_partial": is_htmx,
    }
    return templates.TemplateResponse(
        request, f"northwind_starter_antigravity/reports/{report_slug}.html", ctx
    )


@router.get("/reports/{report_slug}/print", response_class=HTMLResponse)
def report_print_view_ext(
    report_slug: str,
    request: Request,
    db: DbSession,
    user: ViewerUser,
) -> Response:
    _ = user
    if report_slug not in _report_service.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
    try:
        rctx = _report_service.build_parameterized_report_context(
            db, report_slug, raw_params=dict(request.query_params)
        )
    except _report_service.ReportParamError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return templates.TemplateResponse(
        request,
        f"northwind_starter_antigravity/reports_print/{report_slug}.html",
        {"request": request, "report": rctx, "app_title": APP_TITLE},
    )


@router.get("/reports/{report_slug}/pdf")
def report_download_pdf_ext(
    report_slug: str,
    request: Request,
    db: DbSession,
    user: ViewerUser,
) -> Response:
    _ = user
    if report_slug not in _report_service.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
    try:
        pdf_bytes = _report_service.render_parameterized_report_pdf(
            db, report_slug, app_title=APP_TITLE, raw_params=dict(request.query_params)
        )
    except _report_service.ReportParamError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{report_slug}.pdf"'},
    )


@router.get("/reports/{report_slug}/export.xlsx")
def report_export_excel_ext(
    report_slug: str,
    request: Request,
    db: DbSession,
    user: ViewerUser,
) -> Response:
    _ = user
    if report_slug not in _report_service.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
    try:
        xlsx_bytes = _report_service.export_parameterized_report_xlsx(
            db, report_slug, raw_params=dict(request.query_params)
        )
    except _report_service.ReportParamError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{report_slug}.xlsx"'},
    )


def _action_banner(level: str, title: str, detail: str = "", *, extra_html: str = "") -> str:
    cls = {
        "success": "mig-alert mig-alert-success",
        "error": "mig-alert mig-alert-error",
        "warning": "mig-alert mig-alert-warning",
    }.get(level, "mig-alert mig-alert-info")
    detail_html = f" <span>{_html.escape(detail)}</span>" if detail else ""
    return f'<div class="{cls}" role="status"><strong>{_html.escape(title)}</strong>{detail_html}{extra_html}</div>'


@router.post("/forms/frm_order_details/{order_id}/actions/invoice", response_class=HTMLResponse)
def action_invoice_order(
    order_id: int,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> Response:
    try:
        res = _ds.invoice_order(db, order_id, actor=user.username)
    except _ds.DomainError as exc:
        return HTMLResponse(
            _action_banner("error", "Cannot Invoice Order", exc.message),
            status_code=exc.status_code,
        )
    inv_url = f"{MOUNT_PREFIX}/reports/rpt_invoice/print?order_id={order_id}"
    link = f' <a class="mig-btn mig-btn-secondary" href="{inv_url}" target="_blank" rel="noopener">Open Invoice</a>'
    return HTMLResponse(
        _action_banner("success", res.message, f"Status: {res.status_name}", extra_html=link),
        headers={"HX-Trigger": "ordersChanged"},
    )


@router.post("/forms/frm_order_details/{order_id}/actions/ship", response_class=HTMLResponse)
def action_ship_order(
    order_id: int,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> Response:
    try:
        res = _ds.ship_order(db, order_id, actor=user.username)
    except _ds.DomainError as exc:
        return HTMLResponse(
            _action_banner("error", "Cannot Ship Order", exc.message),
            status_code=exc.status_code,
        )
    return HTMLResponse(
        _action_banner("success", res.message, f"Status: {res.status_name}"),
        headers={"HX-Trigger": "ordersChanged"},
    )


@router.post("/forms/frm_order_details/{order_id}/actions/pay", response_class=HTMLResponse)
def action_pay_order(
    order_id: int,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> Response:
    try:
        res = _ds.receive_payment(db, order_id, actor=user.username)
    except _ds.DomainError as exc:
        return HTMLResponse(
            _action_banner("error", "Cannot Record Payment", exc.message),
            status_code=exc.status_code,
        )
    return HTMLResponse(
        _action_banner("success", res.message, f"Status: {res.status_name}"),
        headers={"HX-Trigger": "ordersChanged"},
    )


@router.post("/forms/frm_order_details/{order_id}/actions/close", response_class=HTMLResponse)
def action_close_order(
    order_id: int,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> Response:
    try:
        res = _ds.close_order(db, order_id, actor=user.username)
    except _ds.DomainError as exc:
        return HTMLResponse(
            _action_banner("error", "Cannot Close Order", exc.message),
            status_code=exc.status_code,
        )
    return HTMLResponse(
        _action_banner("success", res.message, f"Status: {res.status_name}"),
        headers={"HX-Trigger": "ordersChanged"},
    )


@router.post("/forms/frm_order_details/{order_id}/actions/delete_order", response_class=HTMLResponse)
def action_delete_order(
    order_id: int,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> Response:
    try:
        _ds.delete_order(db, order_id, actor=user.username)
    except _ds.DomainError as exc:
        return HTMLResponse(
            _action_banner("error", "Cannot Delete Order", exc.message),
            status_code=exc.status_code,
        )
    return HTMLResponse(
        _action_banner("success", f"Order #{order_id} deleted."),
        headers={"HX-Redirect": f"{MOUNT_PREFIX}/forms/frm_main_menu"},
    )


@router.post(
    "/forms/frm_customer_detail/{customer_id}/actions/delete_customer",
    response_class=HTMLResponse,
)
def action_delete_customer(
    customer_id: int,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> Response:
    try:
        _ds.delete_customer(db, customer_id, actor=user.username)
    except _ds.DomainError as exc:
        return HTMLResponse(
            _action_banner("error", "Cannot Delete Customer", exc.message),
            status_code=exc.status_code,
        )
    return HTMLResponse(
        _action_banner("success", f"Customer #{customer_id} deleted."),
        headers={"HX-Redirect": f"{MOUNT_PREFIX}/forms/frm_customer_list"},
    )


@router.post(
    "/forms/frm_customer_detail/{customer_id}/actions/email_customer",
    response_class=HTMLResponse,
)
def action_email_customer(
    customer_id: int,
    db: DbSession,
    _user: ViewerUser,
    _csrf: CsrfGuard,
) -> Response:
    cust = db.get(_models.Customers, customer_id)
    if cust is None:
        raise HTTPException(status_code=404, detail=f"Customer #{customer_id} not found.")
    email = (cust.primary_contact_email_address or "").strip()
    if not email:
        return HTMLResponse(
            _action_banner("warning", "No Email Address", "This customer has no email on file."),
            status_code=422,
        )
    mailto = f"mailto:{_url_quote(email)}?subject={_url_quote('Hello from Northwind')}"
    link = f' <a class="mig-btn mig-btn-secondary" href="{mailto}">Compose Email ({_html.escape(email)})</a>'
    return HTMLResponse(_action_banner("info", "Email Customer", "", extra_html=link))


@router.post(
    "/forms/frm_customer_detail/{customer_id}/actions/map_customer",
    response_class=HTMLResponse,
)
def action_map_customer(
    customer_id: int,
    db: DbSession,
    _user: ViewerUser,
    _csrf: CsrfGuard,
) -> Response:
    cust = db.get(_models.Customers, customer_id)
    if cust is None:
        raise HTTPException(status_code=404, detail=f"Customer #{customer_id} not found.")
    addr = ", ".join(p for p in (cust.address, cust.city, cust.state, cust.zip) if p)
    if not addr:
        return HTMLResponse(
            _action_banner("warning", "No Address", "No mailing address recorded for this customer."),
            status_code=422,
        )
    url = f"https://www.openstreetmap.org/search?query={_url_quote(addr)}"
    link = f' <a class="mig-btn mig-btn-secondary" href="{url}" target="_blank" rel="noopener noreferrer">Open Map</a>'
    return HTMLResponse(_action_banner("info", "Customer Location", addr, extra_html=link))


@router.post(
    "/forms/frm_customer_detail/actions/email_customer_list",
    response_class=HTMLResponse,
)
def action_email_customer_list(
    db: DbSession,
    _user: ViewerUser,
    _csrf: CsrfGuard,
) -> Response:
    emails = [
        e.strip()
        for e in db.execute(select(_models.Customers.primary_contact_email_address)).scalars().all()
        if e and e.strip()
    ]
    if not emails:
        return HTMLResponse(_action_banner("warning", "No Customer Emails", "No addresses found."))
    mailto = f"mailto:{_url_quote(';'.join(emails))}?subject={_url_quote('Northwind Update')}"
    link = f' <a class="mig-btn mig-btn-secondary" href="{mailto}">Open Mail Client ({len(emails)} recipients)</a>'
    return HTMLResponse(_action_banner("info", "Customer Email List Ready", "", extra_html=link))


@router.post(
    "/forms/frm_product_detail/{product_id}/actions/delete_product",
    response_class=HTMLResponse,
)
def action_delete_product(
    product_id: int,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> Response:
    try:
        _ds.delete_product(db, product_id, actor=user.username)
    except _ds.DomainError as exc:
        return HTMLResponse(
            _action_banner("error", "Cannot Delete Product", exc.message),
            status_code=exc.status_code,
        )
    return HTMLResponse(
        _action_banner("success", f"Product #{product_id} deleted."),
        headers={"HX-Redirect": f"{MOUNT_PREFIX}/forms/frm_main_menu"},
    )


@router.post("/forms/frm_login/actions/login", response_class=HTMLResponse)
async def action_login(
    request: Request,
    db: DbSession,
    _user: ViewerUser,
    _csrf: CsrfGuard,
) -> Response:
    form_data = dict(await request.form())
    raw_emp = str(form_data.get("cbo_employee") or "").strip()
    if not raw_emp.isdigit():
        return HTMLResponse(
            _action_banner(
                "error",
                "Select a Login",
                "You must select a user to login as. Please select someone now.",
            ),
            status_code=422,
        )
    emp_id = int(raw_emp)
    emp = db.get(_models.Employees, emp_id)
    if emp is None:
        return HTMLResponse(
            _action_banner("error", "Employee Not Found", f"Unknown EmployeeID {emp_id}."),
            status_code=422,
        )
    resp = HTMLResponse(
        _action_banner("success", "Signed In", f"Logged in as {_ds.get_employee_fnln(db, emp_id)}."),
        headers={"HX-Redirect": f"{MOUNT_PREFIX}/forms/frm_main_menu"},
    )
    resp.set_cookie("nw_employee_id", str(emp_id), httponly=True, samesite="lax")
    return resp


@router.post("/forms/sfrm_admin_internet_orders/actions/create_orders", response_class=HTMLResponse)
async def action_create_internet_orders(
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> Response:
    form_data = dict(await request.form())
    raw_count = str(form_data.get("txt_count") or "").strip()
    if not raw_count.isdigit():
        return HTMLResponse(
            _action_banner("error", "Invalid Count", "Please enter a number between 1 and 5."),
            status_code=422,
        )
    try:
        created_ids = _ds.create_random_orders(db, int(raw_count), actor=user.username)
    except _ds.DomainError as exc:
        return HTMLResponse(
            _action_banner("error", "Invalid Count", exc.message),
            status_code=exc.status_code,
        )
    return HTMLResponse(
        _action_banner(
            "success",
            f"Created {len(created_ids)} Internet Order(s)",
            f"New OrderIDs: {min(created_ids)} to {max(created_ids)}.",
        ),
        headers={"HX-Trigger": "ordersChanged"},
    )


@router.post("/forms/sfrm_admin_reset_dates/actions/reset_dates", response_class=HTMLResponse)
def action_reset_dates(
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> Response:
    shifted = _ds.set_dates_to_current(db, actor=user.username)
    return HTMLResponse(
        _action_banner(
            "success",
            "Dates Reset to Current",
            f"Shifted order and audit dates forward by {shifted} day(s).",
        ),
        headers={"HX-Trigger": "ordersChanged"},
    )


@router.post(
    "/forms/sfrm_admin_delete_test_data/actions/remove_test_data",
    response_class=HTMLResponse,
)
def action_remove_test_data(
    db: DbSession,
    user: AdminUser,
    _csrf: CsrfGuard,
) -> Response:
    res = _ds.remove_test_data(db, actor=user.username)
    return HTMLResponse(
        _action_banner("success", "Test Data Removed", res.message),
        headers={"HX-Trigger": "ordersChanged"},
    )
