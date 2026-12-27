"""Thin services/report_service_gen.py generator delegating to ui_shell.reporting.ReportEngine (FIND-080)."""

from __future__ import annotations

from typing import Any

from .common import GEN_HEADER, UI_SHELL_BOOTSTRAP


def generate_report_service(ir: dict[str, Any]) -> str:
    app_slug = ir["app"]["slug"]
    app_title = ir["app"]["display_name"]
    return (
        GEN_HEADER
        + f'''"""Thin reporting facade binding {app_slug} metadata onto shared ui_shell.reporting.ReportEngine."""

from __future__ import annotations

from pathlib import Path
from typing import Any

{UI_SHELL_BOOTSTRAP}
from ui_shell.reporting import (  # type: ignore[import-not-found]
    ReportBand,
    ReportContext,
    ReportEngine,
    SafeStaticURLFetcher,
    SecurityError,
    export_report_xlsx,
)
from ui_shell.runtime import load_runtime_meta  # type: ignore[import-not-found]

from .. import models_gen, queries_gen

_APP_DIR = Path(__file__).resolve().parents[1]
_PRINT_TEMPLATES_DIR = _APP_DIR / "templates" / "{app_slug}" / "reports_print"
REPORT_META: dict[str, dict[str, Any]] = load_runtime_meta(_APP_DIR).get("reports", {{}})


def _load_custom_queries() -> Any | None:
    try:
        from .. import queries as _qmod

        return _qmod
    except ImportError:
        return None


_ENGINE = ReportEngine(
    app_title="{app_title}",
    report_meta=REPORT_META,
    print_templates_dir=_PRINT_TEMPLATES_DIR,
    model_registry=models_gen.MODEL_REGISTRY,
    saved_query_meta=queries_gen.SAVED_QUERY_META,
    execute_saved_query=queries_gen.execute_saved_query,
    custom_queries_loader=_load_custom_queries,
)

_PRINT_JINJA = _ENGINE._print_jinja
build_report_context = _ENGINE.build_report_context
render_weasyprint_pdf = _ENGINE.render_pdf
render_report_pdf_bytes = _ENGINE.render_report_pdf_bytes

__all__ = [
    "REPORT_META",
    "ReportBand",
    "ReportContext",
    "SafeStaticURLFetcher",
    "SecurityError",
    "build_report_context",
    "export_report_xlsx",
    "render_report_pdf_bytes",
    "render_weasyprint_pdf",
]
'''
    )
