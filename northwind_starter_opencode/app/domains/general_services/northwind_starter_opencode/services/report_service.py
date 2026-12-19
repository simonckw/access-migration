"""Stage 4d custom report facade over deterministic report_service_gen.

All report-specific business logic (Access headers, calculated columns, totals,
titles, group/subtotal labels and PDF template selection) is pre-computed here
below ``# === CUSTOM_EXTENSIONS ===`` so Jinja2 templates only render prepared
values (SPEC-05 Sec. 2). Deterministic ``report_service_gen.py`` remains
untouched and is regenerated safely by ``scripts-ref/regenerate_app.py``.
"""

from __future__ import annotations

import calendar
from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .report_service_gen import (
    _PRINT_TEMPLATES_DIR,
    _UI_SHELL_STATIC_DIR,
    REPORT_META,
    ReportBand,
    ReportContext,
    SafeStaticURLFetcher,
    SecurityError,
    _format_report_value,
    export_report_xlsx,
    render_weasyprint_pdf,
)
from .report_service_gen import build_report_context as _base_build_report_context

__all__ = [
    "REPORT_META",
    "ReportBand",
    "ReportContext",
    "ReportFilterError",
    "SafeStaticURLFetcher",
    "SecurityError",
    "build_report_context",
    "export_report_xlsx",
    "render_report_pdf_bytes",
    "render_report_print_html",
    "render_report_print_html_for_db",
    "render_weasyprint_pdf",
    "resolve_date_filter",
    "select_pdf_track",
]

# === CUSTOM_EXTENSIONS ===

_APP_DIR = Path(__file__).resolve().parents[1]
_CUSTOM_PRINT_DIR = _APP_DIR / "reports" / "weasyprint_custom"
_CUSTOM_PRINT_JINJA = Environment(
    loader=FileSystemLoader(str(_CUSTOM_PRINT_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
)

REPORT_TITLE_OVERRIDES: dict[str, str] = {
    "rpt_sales_by_employee": "Northwind Traders Monthly Orders By Employee",
    "rpt_sales_by_product": "Northwind Traders Monthly Orders By Product",
    "rpt_sales_by_product_quarterly": "Northwind Traders Quarterly Orders By Product",
    "rpt_employee_email_list": "Northwind Employee Email List",
    "rpt_employee_phone_list": "Northwind Employee Phone List",
}

BANDED_REPORT_LABELS: dict[str, tuple[str, str]] = {
    "rpt_sales_by_employee": ("Month", "Sum"),
    "rpt_sales_by_product": ("Month", "Total Orders for"),
    "rpt_sales_by_product_quarterly": ("Quarter", "Total Orders for"),
}

# Track 2 threshold per SPEC-05: reports estimated at 100+ pages route to Typst.
TYPST_PAGE_THRESHOLD = 100

DATE_FILTERED_REPORTS = {
    "rpt_sales_by_employee",
    "rpt_sales_by_product",
    "rpt_sales_by_product_quarterly",
}


class ReportFilterError(ValueError):
    """Raised for invalid IT-controlled report filter parameters."""


def _business_today() -> date:
    return _custom_now().date()


def _months_ago(value: date, months: int) -> date:
    total = value.year * 12 + (value.month - 1) - months
    year, month_zero = divmod(total, 12)
    month = month_zero + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _parse_filter_date(raw: Any, field_name: str) -> date | None:
    if raw is None:
        return None
    text = str(raw).strip()
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise ReportFilterError(
            f"{field_name} must be a valid YYYY-MM-DD date."
        ) from exc


def resolve_date_filter(
    report_slug: str,
    raw_params: Mapping[str, Any] | None = None,
) -> tuple[dict[str, str], dict[str, Any] | None]:
    """Resolve Access-style 3-month default/report date-range query params.

    Returns ``(query_params_for_saved_query, date_filter_metadata)``.
    ``all_dates=1`` or submitting empty start/end values runs an unbounded report.
    Explicit dates are inclusive with end-of-day semantics in queries.py.
    """
    if report_slug not in DATE_FILTERED_REPORTS:
        return {}, None
    params = raw_params or {}
    all_flag = str(params.get("all_dates") or "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )
    has_start_key = "start_date" in params
    has_end_key = "end_date" in params
    raw_start = params.get("start_date")
    raw_end = params.get("end_date")
    blank_submit = (
        has_start_key
        and has_end_key
        and not str(raw_start or "").strip()
        and not str(raw_end or "").strip()
    )
    if all_flag or blank_submit:
        return {}, {
            "all_dates": True,
            "is_filtered": True,
            "start_date": None,
            "end_date": None,
            "start_iso": "",
            "end_iso": "",
            "label": "Order Dates: All dates",
            "query_string": "all_dates=1",
        }
    start = _parse_filter_date(raw_start, "start_date")
    end = _parse_filter_date(raw_end, "end_date")
    if end is None:
        end = _business_today()
    if start is None:
        start = _months_ago(end, 3)
    if start > end:
        raise ReportFilterError("start_date must be on or before end_date.")
    query_params = {"start_date": start.isoformat(), "end_date": end.isoformat()}
    label = (
        f"Order Dates between {start.strftime('%d/%m/%Y')} and "
        f"{end.strftime('%d/%m/%Y')}"
    )
    return query_params, {
        "all_dates": False,
        "is_filtered": True,
        "start_date": start,
        "end_date": end,
        "start_iso": start.isoformat(),
        "end_iso": end.isoformat(),
        "label": label,
        "query_string": (
            f"start_date={start.isoformat()}&end_date={end.isoformat()}"
        ),
    }


def _custom_now() -> datetime:
    tz_name = "Asia/Hong_Kong"
    tz: ZoneInfo | None = None
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError):
        tz = None
    if tz is None:
        return datetime.now()
    return datetime.now(tz)


def _decimal_value(value: Any) -> Decimal:
    if value is None or isinstance(value, bool):
        return Decimal(0)
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return Decimal(0)


def _clean_column_formats(ctx: ReportContext) -> None:
    """Drop parser-inherited currency formatting from non-numeric string columns."""
    for col in ctx.columns:
        if str(col.get("py_type") or "") in ("str", "int") and col.get("format") == "currency":
            col["format"] = None


def _enrich_invoice(ctx: ReportContext) -> None:
    """Add Access rptInvoice calculated Price column, header blocks and Total Price."""
    price_col = {
        "control_source": "=[Quantity]*[UnitPrice]",
        "attr_name": "extended_price",
        "label": "Price",
        "py_type": "Decimal",
        "format": "currency",
        "lookup": None,
        "drilldown": None,
        "running_sum": None,
        "hide_duplicates": False,
        "left_twip": 6500,
        "top_twip": 0,
        "width_twip": 1500,
        "height_twip": 360,
        "is_wide": False,
        "is_multiline": False,
    }
    if not any(c.get("attr_name") == "extended_price" for c in ctx.columns):
        ctx.columns = [*ctx.columns, price_col]

    grand_total = Decimal(0)
    first_row: dict[str, Any] = {}
    for band in ctx.bands:
        for row in band.rows:
            if not first_row:
                first_row = row
            extended = _decimal_value(row.get("quantity")) * _decimal_value(row.get("unit_price"))
            grand_total += extended
            row["extended_price"] = extended
            disp = row.setdefault("__disp", {})
            disp["extended_price"] = _format_report_value(extended, "currency")

    ctx.grand_totals = {"extended_price": _format_report_value(grand_total, "currency")}
    ctx.grand_total_label = "Total Price"
    ctx.__dict__["custom"] = {
        "invoice_number": first_row.get("order_id") or "",
        "invoice_date": f"Invoice Date {_custom_now().strftime('%d/%m/%Y')}",
        "sales_person": first_row.get("sales_person") or "",
        "bill_to": {
            "name": first_row.get("customer_name") or "",
            "address": first_row.get("address") or "",
            "line2": f"{first_row.get('city') or ''} {first_row.get('state') or ''}, {first_row.get('zip') or ''}".strip(),
        },
        "ship_to": {
            "name": first_row.get("customer_name") or "",
            "address": first_row.get("address") or "",
            "line2": f"{first_row.get('city') or ''} {first_row.get('state') or ''}, {first_row.get('zip') or ''}".strip(),
        },
    }


def _enrich_banded_report(ctx: ReportContext) -> None:
    slug = ctx.slug
    if slug not in BANDED_REPORT_LABELS:
        return
    group_label, subtotal_mode = BANDED_REPORT_LABELS[slug]
    ctx.group_by_label = group_label
    ctx.grand_total_label = "Grand Total"
    for band in ctx.bands:
        if subtotal_mode == "Sum":
            band.subtotal_label = "Sum"
        else:
            display_key = band.group_key
            if band.rows:
                disp = band.rows[0].get("__disp") or {}
                display_key = (
                    disp.get("month_year")
                    if slug == "rpt_sales_by_product"
                    else disp.get("quarter_year")
                ) or display_key
            band.subtotal_label = f"{subtotal_mode}  {display_key}"


def build_report_context(
    db: Any,
    report_slug: str,
    params: Mapping[str, Any] | None = None,
) -> ReportContext:
    """Build deterministic ReportContext then apply Access-specific Stage 4d logic."""
    query_params, date_filter = resolve_date_filter(report_slug, params)
    ctx = _base_build_report_context(
        db,
        report_slug,
        query_params=query_params or None,
    )
    ctx.__dict__["date_filter"] = date_filter
    _clean_column_formats(ctx)
    if report_slug in REPORT_TITLE_OVERRIDES:
        ctx.title = REPORT_TITLE_OVERRIDES[report_slug]
    if report_slug == "rpt_invoice":
        _enrich_invoice(ctx)
    elif report_slug in BANDED_REPORT_LABELS:
        _enrich_banded_report(ctx)
    elif report_slug in ("rpt_employee_email_list", "rpt_employee_phone_list"):
        ctx.is_banded = False
        ctx.grand_total_label = "Total"
    return ctx


def select_pdf_track(report_slug: str, ctx: ReportContext) -> str:
    """Route per SPEC-05/AREA-07: WeasyPrint 1–50 pages, Typst 100+ pages."""
    if report_slug not in REPORT_META:
        raise KeyError(report_slug)
    row_count = int(ctx.total_rows)
    estimated_pages = max(1, (row_count + 34) // 35)
    return "typst" if estimated_pages >= TYPST_PAGE_THRESHOLD else "weasyprint"


def render_report_print_html(
    ctx: ReportContext,
    *,
    app_title: str = "Northwind Traders",
) -> str:
    """Render Stage 4d custom print HTML for WeasyPrint/Print View."""
    return _CUSTOM_PRINT_JINJA.get_template("report_print.html").render(
        report=ctx,
        app_title=app_title,
    )


def render_report_print_html_for_db(
    db: Any,
    report_slug: str,
    *,
    app_title: str = "Northwind Traders",
    params: Mapping[str, Any] | None = None,
) -> str:
    return render_report_print_html(
        build_report_context(db, report_slug, params=params),
        app_title=app_title,
    )


def render_report_pdf_bytes(
    db: Any,
    report_slug: str,
    *,
    app_title: str = "Northwind Traders",
    params: Mapping[str, Any] | None = None,
) -> bytes:
    """Render report PDF via WeasyPrint 70.x with SSRF/LFI guard and custom templates."""
    ctx = build_report_context(db, report_slug, params=params)
    if select_pdf_track(report_slug, ctx) == "typst":
        from .report_tasks import render_typst_report_bytes

        return render_typst_report_bytes(ctx, app_title=app_title)
    print_html = render_report_print_html(ctx, app_title=app_title)
    css_uri = (_UI_SHELL_STATIC_DIR / "factory-print.css").as_uri()
    pdf_html = print_html.replace(
        'href="/static/ui-shell/factory-print.css"',
        f'href="{css_uri}"',
    )
    return render_weasyprint_pdf(
        pdf_html,
        allowed_roots=[_CUSTOM_PRINT_DIR, _UI_SHELL_STATIC_DIR, _PRINT_TEMPLATES_DIR],
    )
