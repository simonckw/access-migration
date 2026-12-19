"""Shared UI Shell assets & Jinja2 template helpers for the MS Access Migration Factory (SPEC-07 / AREA-02).

Provides a single source of truth for:
  - ui_shell/base.html (slim Title Bar + Quick Access Toolbar, collapsible 3-tab MS Access Ribbon,
    5-group Navigation Pane, MS Access-style Document Tab Bar & HTMX workspace)
  - ui_shell/macros.html (reusable headers, alerts, status badges, compact form fields, empty states,
    and unified MS Access record_navigation_bar)
  - ui_shell/external_data/ (fail-closed Import/Export/Saved Tasks wizards wired into External Data Ribbon tab)
  - ui_shell/relationships/ (read-only visual ERD canvas wired into Database Tools Ribbon tab)
  - static/factory-theme.css (pinned light-mode tokens, compact Pico CSS v2 density, Ribbon & Tabulator overrides)
  - static/factory-print.css (standardized WeasyPrint @page print report stylesheet)
  - static/factory-shell.js (Navigation Pane search, Document Tab Bar, Ribbon Sort/Filter/Records/Find-Replace/Zoom,
    record navigation bar controller, HTMX/Tabulator lifecycle, and Relationships ERD interactivity)
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

UI_SHELL_ROOT = Path(__file__).resolve().parent
TEMPLATES_DIR = UI_SHELL_ROOT / "templates"
STATIC_DIR = UI_SHELL_ROOT / "static"

DEFAULT_TABULATOR_OPTIONS: dict[str, Any] = {
    "layout": "fitDataFill",
    "resizableColumns": True,
    "headerTooltip": True,
    "height": "calc(100vh - 220px)",
    "pagination": True,
    "paginationMode": "remote",
    "paginationSize": 100,
    "filterMode": "remote",
    "sortMode": "remote",
    "placeholder": "No matching records found.",
    "headerFilterLiveFilterDelay": 250,
}


def get_template_search_paths(app_templates_dir: Path | str) -> list[str]:
    """Return Jinja2 loader search paths prioritizing app templates while exposing ui_shell/*."""
    return [str(Path(app_templates_dir).resolve()), str(TEMPLATES_DIR)]


def mount_ui_shell(app: Any, static_url: str = "/static/ui-shell") -> None:
    """Mount shared static assets onto a FastAPI/Starlette app if not already mounted."""
    from fastapi.staticfiles import StaticFiles  # local import keeps stdlib-only checks lightweight

    existing = {getattr(r, "path", None) for r in getattr(app, "routes", [])}
    if static_url not in existing:
        app.mount(static_url, StaticFiles(directory=str(STATIC_DIR)), name="ui_shell_static")
