"""Headless Playwright browser DOM/CSS/HTMX/Tabulator smoke test gate (FIND-082).

Closes the TestClient blind spot by running a real headless Chromium browser against a
freshly scaffolded + seeded Kitchen-Sink application and asserting:
- Zero JS pageerror / console.error / unexpected HTTP >= 400 responses
- Tabulator grids mount with real rows and survive repeat HTMX Navigation Pane clicks (FIND-035)
- Read-only calculated aggregate boxes (.mig-acc-readonly) have zero scrollbars/overflow (FIND-081)
- Form context hooks ('defaults') populate visible form controls (FIND-081)
- Editable TextFormat=1 rich-text memos render contenteditable WYSIWYG surfaces (FIND-076)
- HTMX 422 validation errors swap inline banners without wiping the tab (FIND-053)
- Banded reports render visible inline SVG ModernChart & 0-decimal currency (FIND-077 / FIND-078)
- Read-Only Design Inspector + Live Data Health + Nested MS Access JOIN badges work live (FIND-079 / FIND-081)
"""

from __future__ import annotations

import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest
from kitchen_sink_fixture import write_kitchen_sink_access_export

DOCS_ROOT = Path(__file__).resolve().parents[1]


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_for_server(url: str, timeout_s: float = 15.0) -> None:
    deadline = time.monotonic() + timeout_s
    last_err: Exception | None = None
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=1.0) as resp:
                if resp.status == 200:
                    return
        except Exception as exc:  # noqa: BLE001
            last_err = exc
        time.sleep(0.2)
    raise RuntimeError(f"Server did not become ready at {url}: {last_err}")


def _resolve_chromium_executable() -> str | None:
    """Fall back to an already-cached ms-playwright Chromium binary if exact build differs."""
    cache_root = Path.home() / ".cache" / "ms-playwright"
    if not cache_root.is_dir():
        return None
    for pat in (
        "chromium_headless_shell-*/chrome-headless-shell-linux64/chrome-headless-shell",
        "chromium-*/chrome-linux/chrome",
        "chromium-*/chrome-linux64/chrome",
    ):
        matches = sorted(cache_root.glob(pat), reverse=True)
        if matches:
            return str(matches[0])
    return None


def test_headless_browser_dom_css_htmx_tabulator_smoke(tmp_path: Path) -> None:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        if os.environ.get("REQUIRE_BROWSER_TESTS", "0") == "1":
            pytest.fail("REQUIRE_BROWSER_TESTS=1 but playwright is not installed.")
        pytest.skip("playwright not installed; skipping headless browser smoke test.")

    proj = tmp_path / "service_desk_browser"
    proj.mkdir()
    (proj / "docs-ref").symlink_to(DOCS_ROOT / "docs")
    (proj / "scripts-ref").symlink_to(DOCS_ROOT / "scripts")
    (proj / "ui-shell-ref").symlink_to(DOCS_ROOT / "ui_shell")
    write_kitchen_sink_access_export(proj / "legacy_exports")

    env = dict(os.environ)
    env["PYTHONPATH"] = str(proj)

    # 1. Scaffold & regenerate Kitchen-Sink app
    r1 = subprocess.run(
        [
            sys.executable,
            "scripts-ref/new_migrated_app.py",
            "--domain",
            "general_services",
            "--slug",
            "service_desk_browser",
            "--tenant",
            "ob_tenant_01",
            "--archetype",
            "2",
            "--tier",
            "tier_2_operational",
            "--owner",
            "ci_owner",
            "--display-name",
            "Service Desk Browser CI",
        ],
        cwd=proj,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r1.returncode == 0, f"{r1.stdout}\n{r1.stderr}"

    app_dir = proj / "app" / "domains" / "general_services" / "service_desk_browser"
    (app_dir / "ir_overrides.json").write_text(
        '{"startup_form": "frm_home"}\n',
        encoding="utf-8",
    )

    r2 = subprocess.run(
        [sys.executable, "scripts-ref/regenerate_app.py"],
        cwd=proj,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert r2.returncode == 0, f"{r2.stdout}\n{r2.stderr}"

    # 2. Add a realistic get_form_context hook returning 'defaults' (tests FIND-081 #4)
    ds_file = app_dir / "services" / "domain_service.py"
    ds_file.write_text(
        ds_file.read_text(encoding="utf-8")
        + "\n\ndef get_form_context(db, form_slug, user, request, record):\n"
        + '    if form_slug == "frm_ticket_detail":\n'
        + '        return {"defaults": {"status_name": "In Progress"}}\n'
        + "    return {}\n",
        encoding="utf-8",
    )

    # 3. Write a tiny self-contained SQLite-backed ASGI harness script for the live server
    db_file = proj / "ci_smoke.db"
    harness_py = proj / "run_smoke_asgi.py"
    harness_py.write_text(
        "import datetime as dt\n"
        "from decimal import Decimal\n"
        "from fastapi import FastAPI\n"
        "from fastapi.staticfiles import StaticFiles\n"
        "from sqlalchemy import create_engine\n"
        "from sqlalchemy.orm import sessionmaker\n"
        "from app.domains.general_services.service_desk_browser import models_gen, router, router_gen\n"
        "import ui_shell\n"
        "\n"
        f'eng = create_engine("sqlite:///{db_file}", connect_args={{"check_same_thread": False}}, '
        'execution_options={"schema_translate_map": {models_gen.SCHEMA_NAME: None}})\n'
        "models_gen.Base.metadata.create_all(bind=eng)\n"
        "SL = sessionmaker(bind=eng, autoflush=False, autocommit=False)\n"
        "with SL() as s:\n"
        "    if s.query(models_gen.Departments).count() == 0:\n"
        '        s.add_all([models_gen.Departments(department_id=1, department_name="Engineering"), '
        'models_gen.Departments(department_id=2, department_name="Operations")])\n'
        '        s.add_all([models_gen.Statuses(status_id=1, status_name="Open"), '
        'models_gen.Statuses(status_id=2, status_name="In Progress")])\n'
        '        s.add_all([models_gen.Staff(staff_id=1, staff_name="Alex Rivera", is_active=1, bio="Lead"), '
        'models_gen.Staff(staff_id=2, staff_name="Sam Chen", is_active=1, bio="Ops")])\n'
        "        s.add_all([\n"
        '            models_gen.Tickets(ticket_id=1, title="Upgrade Database Pool", department_id=1, status_id=2, '
        'assignee_id=1, opened_date=dt.datetime(2026, 11, 24, 9, 0), budget=Decimal("12450.75"), '
        'notes="<b>Priority</b> migration task"),\n'
        '            models_gen.Tickets(ticket_id=2, title="Audit Backup Retention", department_id=2, status_id=1, '
        'assignee_id=2, opened_date=dt.datetime(2026, 12, 10, 14, 0), budget=Decimal("4320.25"), notes=None),\n'
        "        ])\n"
        "        s.commit()\n"
        "\n"
        "app = FastAPI()\n"
        'app.mount("/static/ui-shell", StaticFiles(directory=str(ui_shell.STATIC_DIR)), name="ui_shell_static")\n'
        "app.include_router(router.router)\n"
        "def _get_db():\n"
        "    db = SL()\n"
        "    try:\n"
        "        yield db\n"
        "    finally:\n"
        "        db.close()\n"
        "app.dependency_overrides[router_gen.get_db] = _get_db\n",
        encoding="utf-8",
    )

    port = _find_free_port()
    base = f"http://127.0.0.1:{port}/apps/general_services/service_desk_browser"
    srv_env = {**env, "APP_ENV": "dev", "AUTH_MODE": "dev_bypass"}
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "run_smoke_asgi:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=proj,
        env=srv_env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    try:
        _wait_for_server(f"{base}/healthz")
        page_errors: list[str] = []
        console_errors: list[str] = []
        bad_responses: list[str] = []
        allow_422 = False

        with sync_playwright() as p:
            try:
                browser = p.chromium.launch(headless=True)
            except Exception:
                exe = _resolve_chromium_executable()
                if not exe:
                    raise
                browser = p.chromium.launch(headless=True, executable_path=exe)
            context = browser.new_context(viewport={"width": 1440, "height": 900})
            page = context.new_page()
            page.on("pageerror", lambda err: page_errors.append(str(err)))
            page.on(
                "console",
                lambda msg: console_errors.append(msg.text)
                if msg.type == "error" and not (allow_422 and "422" in msg.text)
                else None,
            )
            page.on(
                "response",
                lambda resp: bad_responses.append(f"{resp.status} {resp.url}")
                if resp.status >= 400 and not (allow_422 and resp.status == 422)
                else None,
            )

            # Check 1: Startup dashboard + embedded continuous subform + .mig-acc-readonly zero-overflow invariant
            page.goto(f"{base}/", wait_until="networkidle")
            page.wait_for_selector(".mig-acc-subform .tabulator-row", timeout=8000)
            row_cnt = page.locator(".mig-acc-subform .tabulator-row").count()
            assert row_cnt == 2, f"Expected 2 rows in embedded subform, got {row_cnt}"
            # Contextual Ribbon/QAT on unbound Form: View switcher & QAT Save disabled
            assert "is-disabled" in (page.locator('details[data-mig-cmd="view_switcher"]').get_attribute("class") or "")
            assert page.locator('.mig-qat button[data-mig-cmd="save"]').is_disabled()

            overflow_issues = page.evaluate(
                """() => {
                    const issues = [];
                    document.querySelectorAll('.mig-acc-readonly').forEach((el) => {
                        const cs = getComputedStyle(el);
                        if (cs.display === 'none') return;
                        if (el.scrollHeight > el.clientHeight + 2 || el.scrollWidth > el.clientWidth + 2) {
                            issues.push({
                                text: el.textContent.trim(),
                                sh: el.scrollHeight, ch: el.clientHeight,
                                sw: el.scrollWidth, cw: el.clientWidth,
                            });
                        }
                    });
                    return issues;
                }"""
            )
            assert overflow_issues == [], f"Overflow/scrollbar detected in .mig-acc-readonly: {overflow_issues}"

            # Check 2: Table Grid + repeat Navigation Pane click preserves .tabulator (FIND-035)
            page.goto(f"{base}/tables/tickets", wait_until="networkidle")
            page.wait_for_selector("#grid-tickets .tabulator-row", timeout=8000)
            assert page.locator("#grid-tickets .tabulator-row").count() == 2
            # Contextual Ribbon/QAT on writable Table: View enabled, SQL View disabled, Save & Bulk Update enabled
            assert "is-disabled" not in (page.locator('details[data-mig-cmd="view_switcher"]').get_attribute("class") or "")
            assert page.locator('button[data-mig-cmd="view_sql"]').is_disabled()
            assert not page.locator('.mig-qat button[data-mig-cmd="save"]').is_disabled()
            assert not page.locator('button[data-mig-cmd="bulk_update"]').is_disabled()
            nav_link = page.locator('.mig-sidebar a.mig-nav-link[href$="/tables/tickets"] >> visible=true').first
            nav_link.click()
            page.wait_for_timeout(300)
            assert page.locator("#grid-tickets.tabulator .tabulator-row").count() == 2

            # Check 3: Detail form -> defaults hook ('In Progress') + rich-text WYSIWYG + HTMX 422 swap (FIND-053/076/081)
            page.goto(f"{base}/forms/frm_ticket_detail/1", wait_until="networkidle")
            assert page.locator("#field-status_name").input_value() == "In Progress"
            assert page.locator('[contenteditable="true"][data-mig-richtext-for="field-notes"]').count() == 1
            # Contextual Ribbon/QAT on editable bound Form: View disabled, Save enabled, Bulk Update disabled
            assert "is-disabled" in (page.locator('details[data-mig-cmd="view_switcher"]').get_attribute("class") or "")
            assert not page.locator('.mig-qat button[data-mig-cmd="save"]').is_disabled()
            assert page.locator('button[data-mig-cmd="bulk_update"]').is_disabled()

            allow_422 = True
            page.locator("#field-title").fill("")
            page.evaluate("document.querySelector('form[hx-post]').requestSubmit()")
            page.wait_for_timeout(400)
            allow_422 = False
            assert "Could not load tab" not in page.content()

            # Check 4: Banded report -> inline SVG ModernChart + DecimalPlaces=0 (no .00) + no Export Excel dup
            page.goto(f"{base}/reports/rpt_tickets_by_dept", wait_until="networkidle")
            svg_box = page.locator("svg[role='img']").first.bounding_box()
            assert svg_box is not None and svg_box["width"] > 100 and svg_box["height"] > 100
            rep_txt = page.locator("#mig-workspace").inner_text()
            assert "Export Excel" not in rep_txt
            assert "$16,771" in rep_txt  # 12450.75 + 4320.25 = 16771.00 rounded to 0 decimals!
            # Contextual Ribbon/QAT on Report: View, Save, Bulk Update, New all disabled
            assert "is-disabled" in (page.locator('details[data-mig-cmd="view_switcher"]').get_attribute("class") or "")
            assert page.locator('.mig-qat button[data-mig-cmd="save"]').is_disabled()
            assert page.locator('button[data-mig-cmd="new_record"]').first.is_disabled()

            # Check 5: Design Inspector -> Table Live Data Health + Query Nested JOINs (FIND-079/081)
            page.goto(f"{base}/design/tables/tickets", wait_until="networkidle")
            assert "is-disabled" not in (page.locator('details[data-mig-cmd="view_switcher"]').get_attribute("class") or "")
            assert page.locator('button[data-mig-cmd="view_sql"]').is_disabled()
            assert page.locator('.mig-qat button[data-mig-cmd="save"]').is_disabled()
            page.locator('button[data-mig-tab-target="td-health"]').click()
            page.locator("button", has_text="Run Data Health Check").click()
            page.wait_for_selector(".mig-health-table tbody tr", timeout=8000)
            health_txt = re.sub(r"\s+", " ", page.locator("#mig-health-container-tickets").inner_text())
            assert "Total Rows: 2" in health_txt
            assert "— (CLOB)" in health_txt
            assert "Required!" not in health_txt

            page.goto(f"{base}/design/queries/qry_tickets_full?view=sql", wait_until="networkidle")
            assert "is-disabled" not in (page.locator('details[data-mig-cmd="view_switcher"]').get_attribute("class") or "")
            assert not page.locator('button[data-mig-cmd="view_sql"]').is_disabled()
            assert page.locator('.mig-qat button[data-mig-cmd="save"]').is_disabled()
            join_pills = [el.inner_text().strip() for el in page.locator(".mig-qjoin-legend .mig-badge").all()]
            assert len(join_pills) == 3, f"Expected 3 join pills, got {join_pills}"
            for jp in join_pills:
                assert jp.upper().count(" ON ") <= 1, f"Stacked ON clauses in pill: {jp}"
            sql_style = page.evaluate(
                """() => {
                    const pre = document.querySelector('.mig-sql-pre');
                    const code = document.querySelector('.mig-sql-pre code');
                    return {
                        bg: pre ? getComputedStyle(pre).backgroundColor : '',
                        fg: code ? getComputedStyle(code).color : '',
                    };
                }"""
            )
            assert sql_style["bg"] == "rgb(248, 250, 252)", f"Expected light SQL bg, got {sql_style}"
            assert sql_style["fg"] == "rgb(0, 0, 0)", f"Expected black SQL text, got {sql_style}"

            browser.close()

        assert page_errors == [], f"Uncaught JS page errors: {page_errors}"
        assert console_errors == [], f"Browser console errors: {console_errors}"
        assert bad_responses == [], f"Unexpected HTTP >= 400 responses: {bad_responses}"
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
