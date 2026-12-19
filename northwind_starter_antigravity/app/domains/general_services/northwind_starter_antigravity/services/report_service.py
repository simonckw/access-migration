"""Facade over deterministic report_service_gen (place custom report builders below CUSTOM_EXTENSIONS)."""

from .report_service_gen import *  # noqa: I001

# === CUSTOM_EXTENSIONS ===

import datetime as dt
from typing import Any

from sqlalchemy.orm import Session

DATE_RANGE_REPORTS: frozenset[str] = frozenset(
    {
        "rpt_sales_by_employee",
        "rpt_sales_by_product",
        "rpt_sales_by_product_quarterly",
    }
)


class ReportParamError(ValueError):
    """Raised when report query parameters (dates/IDs) are malformed or reversed."""


def _parse_iso_date(raw: str | None, field_name: str) -> dt.date | None:
    if raw is None or not str(raw).strip():
        return None
    s = str(raw).strip()
    try:
        return dt.date.fromisoformat(s[:10])
    except ValueError as exc:
        raise ReportParamError(f"Invalid {field_name}: '{s}'. Expected YYYY-MM-DD.") from exc


def validate_report_query_params(
    report_slug: str,
    raw_params: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate and normalize report filter parameters (FIND-074)."""
    params = raw_params or {}
    out: dict[str, Any] = {}
    if report_slug == "rpt_invoice":
        raw_oid = params.get("order_id") or params.get("OrderID")
        if raw_oid is not None and str(raw_oid).strip() != "":
            if not str(raw_oid).strip().isdigit():
                raise ReportParamError(f"Invalid order_id: '{raw_oid}'. Must be an integer.")
            out["order_id"] = int(str(raw_oid).strip())
        return out
    if report_slug in DATE_RANGE_REPORTS:
        start_d = _parse_iso_date(params.get("start_date"), "start_date")
        end_d = _parse_iso_date(params.get("end_date"), "end_date")
        if start_d is not None and end_d is not None and start_d > end_d:
            raise ReportParamError(
                f"start_date ({start_d.isoformat()}) cannot be after end_date ({end_d.isoformat()})."
            )
        if start_d is not None:
            out["start_date"] = start_d.isoformat()
        if end_d is not None:
            out["end_date"] = end_d.isoformat()
        return out
    return out


def build_parameterized_report_context(
    db: Session,
    report_slug: str,
    *,
    raw_params: dict[str, Any] | None = None,
) -> ReportContext:
    """Validate parameters and build a report context via report_service_gen."""
    qparams = validate_report_query_params(report_slug, raw_params)
    return build_report_context(db, report_slug, query_params=qparams or None)


def render_parameterized_report_pdf(
    db: Session,
    report_slug: str,
    *,
    app_title: str,
    raw_params: dict[str, Any] | None = None,
) -> bytes:
    """Render a WeasyPrint 70.x PDF with SSRF-protected SafeStaticURLFetcher and bound parameters."""
    from . import report_service_gen as _rsg

    rctx = build_parameterized_report_context(db, report_slug, raw_params=raw_params)
    tpl = _rsg._PRINT_JINJA.get_template(f"{report_slug}.html")
    raw_html = tpl.render(report=rctx, app_title=app_title)
    css_uri = (_rsg._UI_SHELL_STATIC_DIR / "factory-print.css").as_uri()
    pdf_html = raw_html.replace('href="/static/ui-shell/factory-print.css"', f'href="{css_uri}"')
    return render_weasyprint_pdf(
        pdf_html,
        allowed_roots=[_rsg._PRINT_TEMPLATES_DIR, _rsg._UI_SHELL_STATIC_DIR],
    )


def export_parameterized_report_xlsx(
    db: Session,
    report_slug: str,
    *,
    raw_params: dict[str, Any] | None = None,
) -> bytes:
    """Export a governed report to openpyxl Excel bytes honoring validated query parameters."""
    rctx = build_parameterized_report_context(db, report_slug, raw_params=raw_params)
    return export_report_xlsx(rctx)
