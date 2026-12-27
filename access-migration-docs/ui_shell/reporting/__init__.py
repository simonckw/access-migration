"""Shared reporting, SVG charting, WeasyPrint PDF, and openpyxl Excel engine (SPEC-05 / FIND-080)."""

from .charts import CHART_PALETTE, build_report_chart_svg
from .context import (
    ReportBand,
    ReportContext,
    ReportEngine,
    eval_aggregate_list,
    export_report_xlsx,
    format_report_value,
    norm_key,
    norm_row,
    resolve_report_subtitle,
    to_date_val,
    to_decimal,
)
from .pdf import SafeStaticURLFetcher, SecurityError, render_weasyprint_pdf

__all__ = [
    "CHART_PALETTE",
    "ReportBand",
    "ReportContext",
    "ReportEngine",
    "SafeStaticURLFetcher",
    "SecurityError",
    "build_report_chart_svg",
    "eval_aggregate_list",
    "export_report_xlsx",
    "format_report_value",
    "norm_key",
    "norm_row",
    "render_weasyprint_pdf",
    "resolve_report_subtitle",
    "to_date_val",
    "to_decimal",
]
