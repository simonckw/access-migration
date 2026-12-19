"""Stage 4d verification: report data/PDF/Excel/print/SSRF/Celery/RBAC tests (SPEC-05)."""

from __future__ import annotations

import configparser
import io
import json
import os
from collections.abc import Generator
from dataclasses import replace
from pathlib import Path

import openpyxl
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlalchemy import create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.domains.general_services.northwind_starter_opencode import router, router_gen
from app.domains.general_services.northwind_starter_opencode.services import (
    report_service as rs,
)
from app.domains.general_services.northwind_starter_opencode.services import (
    report_tasks,
)

EXPECTED_REPORT_ROWS = {
    "design": 0,
    "rpt_invoice": 90,
    "rpt_sales_by_employee": 10,
    "rpt_sales_by_product": 39,
    "rpt_sales_by_product_quarterly": 39,
    "rpt_employee_email_list": 11,
    "rpt_employee_phone_list": 11,
}
MOUNT_PREFIX = "/apps/general_services/northwind_starter_opencode"
RO_DSN = (
    "oracle+oracledb://SVC_FASTAPI_RO:DevUser123@127.0.0.1:1521/?service_name=FREEPDB1"
)


def _dsn() -> str:
    for key in ("ALEMBIC_DATABASE_URL", "DATABASE_URL"):
        if os.environ.get(key):
            return os.environ[key]
    ini_path = Path("alembic.ini")
    if ini_path.is_file():
        parser = configparser.ConfigParser()
        parser.read(ini_path, encoding="utf-8")
        url = parser.get("alembic", "sqlalchemy.url", fallback="")
        if url:
            return url
    return ""


def _make_engine(dsn: str):
    engine = create_engine(dsn, pool_pre_ping=True)
    try:
        with engine.connect():
            pass
    except (SQLAlchemyError, OSError) as exc:
        engine.dispose()
        pytest.skip(f"Oracle target not reachable: {exc}")
    return engine


@pytest.fixture(scope="module")
def oracle_engine():
    dsn = _dsn()
    if not dsn:
        pytest.skip("No Oracle DSN configured for live report verification.")
    engine = _make_engine(dsn)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture(scope="module")
def oracle_session(oracle_engine) -> Generator[Session, None, None]:
    SessionLocal = sessionmaker(bind=oracle_engine, autoflush=False, autocommit=False)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture(scope="module")
def ro_engine() -> Generator[object, None, None]:
    engine = _make_engine(RO_DSN)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.mark.parametrize("report_slug", sorted(EXPECTED_REPORT_ROWS))
def test_report_context_pdf_and_excel_on_oracle(
    oracle_session: Session, report_slug: str
) -> None:
    ctx = rs.build_report_context(oracle_session, report_slug)
    assert ctx.total_rows == EXPECTED_REPORT_ROWS[report_slug]
    assert ctx.slug == report_slug
    assert rs.REPORT_META[report_slug]["pdf_track"] in ("weasyprint", "typst")
    assert rs.select_pdf_track(report_slug, ctx) == "weasyprint"

    pdf_bytes = rs.render_report_pdf_bytes(
        oracle_session, report_slug, app_title="Northwind Traders"
    )
    assert pdf_bytes[:5] == b"%PDF-"
    reader = PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) >= 1
    extracted = "\n".join((page.extract_text() or "") for page in reader.pages)
    assert "NaN" not in extracted
    assert "None" not in extracted

    xlsx_bytes = rs.export_report_xlsx(ctx)
    assert xlsx_bytes[:2] == b"PK"
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
    ws = wb.active
    assert ws.max_row >= max(1, ctx.total_rows)
    assert [c.value for c in ws[1]][: len(ctx.columns)] == [
        c["label"] for c in ctx.columns
    ]


def test_invoice_access_header_calculated_price_and_total(
    oracle_session: Session,
) -> None:
    ctx = rs.build_report_context(oracle_session, "rpt_invoice")
    assert [c["label"] for c in ctx.columns] == [
        "#",
        "Product",
        "Quantity",
        "Unit Price",
        "Price",
    ]
    assert ctx.grand_total_label == "Total Price"
    assert ctx.grand_totals["extended_price"] == "$46,232.96"
    custom = ctx.__dict__["custom"]
    assert custom["invoice_number"] == 1
    assert custom["sales_person"] == "Internet Sales"
    assert custom["bill_to"]["name"] == "Tailwind Traders"
    assert custom["ship_to"]["name"] == "Tailwind Traders"

    html = rs.render_report_print_html(ctx, app_title="Northwind Traders")
    for marker in (
        "Northwind Traders",
        "One Portals Way",
        "Invoice # 1",
        "Sales Person Internet Sales",
        "Ship To",
        "Bill To",
        "Tailwind Traders",
        "Dried Plums",
        "Total Price",
        "$46,232.96",
    ):
        assert marker in html

    pdf = rs.render_report_pdf_bytes(
        oracle_session, "rpt_invoice", app_title="Northwind Traders"
    )
    pdf_text = "\n".join(
        (page.extract_text() or "") for page in PdfReader(io.BytesIO(pdf)).pages
    )
    assert "Invoice # 1" in pdf_text
    assert "Total Price" in pdf_text
    assert "$46,232.96" in pdf_text

    xlsx = rs.export_report_xlsx(ctx)
    ws = openpyxl.load_workbook(io.BytesIO(xlsx)).active
    assert [c.value for c in ws[1]][:5] == [
        "#",
        "Product",
        "Quantity",
        "Unit Price",
        "Price",
    ]
    last_row_values = [c.value for c in ws[ws.max_row]]
    assert "Total Price" in last_row_values


def test_banded_reports_titles_subtotals_and_grand_totals(
    oracle_session: Session,
) -> None:
    emp = rs.build_report_context(oracle_session, "rpt_sales_by_employee")
    assert emp.title == "Northwind Traders Monthly Orders By Employee"
    assert emp.group_by_label == "Month"
    assert emp.grand_total_label == "Grand Total"
    assert emp.bands[0].subtotal_label == "Sum"
    assert emp.grand_totals["order_total"] == "$46,232.96"

    prod = rs.build_report_context(oracle_session, "rpt_sales_by_product")
    assert prod.title == "Northwind Traders Monthly Orders By Product"
    assert prod.group_by_label == "Month"
    assert prod.grand_total_label == "Grand Total"
    assert prod.bands[0].subtotal_label.startswith("Total Orders for")

    qtr = rs.build_report_context(oracle_session, "rpt_sales_by_product_quarterly")
    assert qtr.title == "Northwind Traders Quarterly Orders By Product"
    assert qtr.group_by_label == "Quarter"
    assert qtr.grand_total_label == "Grand Total"
    assert qtr.bands[0].subtotal_label.startswith("Total Orders for")

    for slug, title in (
        ("rpt_employee_email_list", "Northwind Employee Email List"),
        ("rpt_employee_phone_list", "Northwind Employee Phone List"),
    ):
        ctx = rs.build_report_context(oracle_session, slug)
        assert ctx.title == title
        assert ctx.grand_total_label == "Total"
        assert ctx.total_rows == 11


def test_report_context_works_over_restricted_svc_fastapi_ro(ro_engine) -> None:
    SessionLocal = sessionmaker(bind=ro_engine, autoflush=False, autocommit=False)
    with SessionLocal() as session:
        for slug, expected in EXPECTED_REPORT_ROWS.items():
            ctx = rs.build_report_context(session, slug)
            assert ctx.total_rows == expected, slug
        pdf = rs.render_report_pdf_bytes(
            session, "rpt_invoice", app_title="Northwind Traders"
        )
        assert pdf[:5] == b"%PDF-"


def test_report_routes_print_pdf_excel_and_rbac_live_oracle(oracle_engine) -> None:
    SessionLocal = sessionmaker(bind=oracle_engine, autoflush=False, autocommit=False)
    app = FastAPI()
    app.include_router(router.router)

    def _override_report_db() -> Generator[Session, None, None]:
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[router.get_report_db] = _override_report_db
    tc = TestClient(app)

    for slug in EXPECTED_REPORT_ROWS:
        web = tc.get(f"{MOUNT_PREFIX}/reports/{slug}")
        assert web.status_code == 200, slug
        assert "factory-theme.css" in web.text
        assert "data-mig-ext-menu" in web.text
        assert "Export Excel" not in web.text

        printable = tc.get(f"{MOUNT_PREFIX}/reports/{slug}/print")
        assert printable.status_code == 200, slug
        assert "factory-print.css" in printable.text

        pdf = tc.get(f"{MOUNT_PREFIX}/reports/{slug}/pdf")
        assert pdf.status_code == 200, slug
        assert pdf.headers["content-type"].startswith("application/pdf")
        assert pdf.content[:5] == b"%PDF-"
        assert len(PdfReader(io.BytesIO(pdf.content)).pages) >= 1

        xlsx = tc.get(f"{MOUNT_PREFIX}/reports/{slug}/export.xlsx")
        assert xlsx.status_code == 200, slug
        assert xlsx.content[:2] == b"PK"
        wb = openpyxl.load_workbook(io.BytesIO(xlsx.content))
        assert wb.active.max_row >= 1

    invoice_print = tc.get(f"{MOUNT_PREFIX}/reports/rpt_invoice/print")
    assert "Invoice # 1" in invoice_print.text
    assert "Total Price" in invoice_print.text
    assert "$46,232.96" in invoice_print.text

    viewer = tc.get(f"{MOUNT_PREFIX}/reports/rpt_invoice", headers={"X-Dev-Roles": "viewer"})
    assert viewer.status_code == 200
    denied = tc.get(f"{MOUNT_PREFIX}/reports/rpt_invoice", headers={"X-Dev-Roles": "guest"})
    assert denied.status_code == 403


def test_report_manifest_and_metadata_contract() -> None:
    manifest_path = Path(__file__).resolve().parents[1] / "migration_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    reporting = manifest["reporting"]
    assert reporting["enabled"] is True
    assert reporting["source_layer"] == "oceanbase_ro_view"
    assert reporting["html_report_views"] is True
    assert reporting["excel_download_enabled"] is True
    assert reporting["excel_upload_enabled"] is True
    assert reporting["excel_roundtrip_enabled"] is True
    assert "weasyprint" in reporting["pdf_engines"]
    assert "typst" in reporting["pdf_engines"]
    for rmeta in rs.REPORT_META.values():
        qslug = rmeta.get("resolved_query_slug")
        if qslug:
            assert qslug in router_gen.queries_gen.SAVED_QUERY_META


def test_weasyprint_ssrf_and_lfi_blocked(tmp_path: Path) -> None:
    fetcher = rs.SafeStaticURLFetcher(allowed_roots=[tmp_path])
    for bad_url in (
        "http://169.254.169.254/latest/meta-data/",
        "https://example.com/evil.css",
        "file:///etc/passwd",
    ):
        with pytest.raises(rs.SecurityError):
            fetcher.fetch(bad_url)
    with pytest.raises(rs.SecurityError):
        rs.render_weasyprint_pdf(
            '<html><body><img src="http://169.254.169.254/latest/meta-data/"></body></html>',
            allowed_roots=[tmp_path],
        )


def test_dual_pdf_track_selection_and_typst_renderer(oracle_session: Session) -> None:
    ctx = rs.build_report_context(oracle_session, "rpt_invoice")
    assert rs.select_pdf_track("rpt_invoice", ctx) == "weasyprint"
    large_ctx = replace(ctx, total_rows=5000)
    assert rs.select_pdf_track("rpt_invoice", large_ctx) == "typst"
    typst_bytes = report_tasks.render_typst_report_bytes(ctx, app_title="Northwind Traders")
    assert typst_bytes[:5] == b"%PDF-"


def test_celery_report_task_config_and_weasyprint_execution(
    oracle_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert report_tasks.pdf_weasyprint.name == "pdf_weasyprint"
    assert report_tasks.pdf_typst.name == "pdf_typst"
    assert report_tasks.celery_app.conf.task_routes["pdf_weasyprint"] == {
        "queue": "pdf_weasyprint"
    }
    assert report_tasks.celery_app.conf.task_routes["pdf_typst"] == {
        "queue": "pdf_typst"
    }
    monkeypatch.setenv("REPORT_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("REPORT_S3_BUCKET", raising=False)
    monkeypatch.delenv("S3_BUCKET", raising=False)
    result = report_tasks.pdf_weasyprint.run(
        "rpt_invoice",
        dsn=_dsn(),
        app_title="Northwind Traders",
        job_id="stage4d-job",
    )
    assert result["status"] == "complete"
    assert result["engine"] == "weasyprint"
    assert result["bytes"] > 1000
    assert result["storage_uri"].endswith("stage4d-job.pdf")
    saved = report_tasks.load_stored_pdf(result["storage_uri"])
    assert saved[:5] == b"%PDF-"
    assert len(PdfReader(io.BytesIO(saved)).pages) >= 1
    # Context build over the Oracle fixture still matches expected data.
    assert rs.build_report_context(oracle_session, "rpt_invoice").total_rows == 90


def test_sales_report_date_range_defaults_filters_and_validation(
    oracle_session: Session,
) -> None:
    full = rs.build_report_context(oracle_session, "rpt_sales_by_employee")
    df = full.__dict__["date_filter"]
    assert df is not None and df["is_filtered"] is True and df["all_dates"] is False
    assert df["end_date"] == rs._business_today()
    assert df["start_date"] == rs._months_ago(df["end_date"], 3)
    assert full.total_rows == 10
    assert full.grand_totals["order_total"] == "$46,232.96"

    dec = rs.build_report_context(
        oracle_session,
        "rpt_sales_by_employee",
        params={"start_date": "2026-12-01", "end_date": "2026-12-31"},
    )
    assert dec.total_rows == 7
    assert dec.grand_totals["order_total"] == "$39,237.19"
    assert dec.__dict__["date_filter"]["label"] == (
        "Order Dates between 01/12/2026 and 31/12/2026"
    )

    prod_dec = rs.build_report_context(
        oracle_session,
        "rpt_sales_by_product",
        params={"start_date": "2026-12-01", "end_date": "2026-12-31"},
    )
    assert prod_dec.total_rows == 26
    assert prod_dec.grand_totals["order_total"] == "$39,237.19"

    all_dates = rs.build_report_context(
        oracle_session, "rpt_sales_by_employee", params={"all_dates": "1"}
    )
    assert all_dates.total_rows == 10
    assert all_dates.__dict__["date_filter"]["all_dates"] is True
    assert all_dates.__dict__["date_filter"]["label"] == "Order Dates: All dates"

    blank_submit = rs.build_report_context(
        oracle_session,
        "rpt_sales_by_employee",
        params={"start_date": "", "end_date": ""},
    )
    assert blank_submit.__dict__["date_filter"]["all_dates"] is True
    assert blank_submit.total_rows == 10

    with pytest.raises(rs.ReportFilterError, match="start_date must be on or before end_date"):
        rs.build_report_context(
            oracle_session,
            "rpt_sales_by_employee",
            params={"start_date": "2026-12-31", "end_date": "2026-12-01"},
        )
    with pytest.raises(rs.ReportFilterError, match="YYYY-MM-DD"):
        rs.build_report_context(
            oracle_session,
            "rpt_sales_by_employee",
            params={"start_date": "not-a-date", "end_date": "2026-12-31"},
        )
    invoice = rs.build_report_context(
        oracle_session,
        "rpt_invoice",
        params={"start_date": "2020-01-01", "end_date": "2020-01-02"},
    )
    assert invoice.total_rows == 90
    assert invoice.__dict__["date_filter"] is None


def test_sales_report_date_range_routes_print_pdf_excel_and_async_params(
    oracle_engine, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    SessionLocal = sessionmaker(bind=oracle_engine, autoflush=False, autocommit=False)
    app = FastAPI()
    app.include_router(router.router)

    def _override_report_db() -> Generator[Session, None, None]:
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[router.get_report_db] = _override_report_db
    tc = TestClient(app)
    params = {"start_date": "2026-12-01", "end_date": "2026-12-31"}

    web = tc.get(f"{MOUNT_PREFIX}/reports/rpt_sales_by_employee", params=params)
    assert web.status_code == 200
    assert "data-mig-report-date-form" in web.text
    assert 'name="start_date"' in web.text and 'value="2026-12-01"' in web.text
    assert 'name="end_date"' in web.text and 'value="2026-12-31"' in web.text
    assert "Order Dates between 01/12/2026 and 31/12/2026" in web.text
    assert "all_dates=1" in web.text
    assert "start_date=2026-12-01&amp;end_date=2026-12-31" in web.text

    invoice_web = tc.get(f"{MOUNT_PREFIX}/reports/rpt_invoice")
    assert invoice_web.status_code == 200
    assert "data-mig-report-date-form" not in invoice_web.text

    printable = tc.get(f"{MOUNT_PREFIX}/reports/rpt_sales_by_employee/print", params=params)
    assert printable.status_code == 200
    assert "Order Dates between 01/12/2026 and 31/12/2026" in printable.text
    assert "$39,237.19" in printable.text

    pdf = tc.get(f"{MOUNT_PREFIX}/reports/rpt_sales_by_employee/pdf", params=params)
    assert pdf.status_code == 200
    pdf_text = "\n".join(
        (page.extract_text() or "")
        for page in PdfReader(io.BytesIO(pdf.content)).pages
    )
    assert "Order Dates between 01/12/2026 and 31/12/2026" in pdf_text
    assert "$39,237.19" in pdf_text

    xlsx_filtered = tc.get(
        f"{MOUNT_PREFIX}/reports/rpt_sales_by_employee/export.xlsx", params=params
    )
    xlsx_all = tc.get(
        f"{MOUNT_PREFIX}/reports/rpt_sales_by_employee/export.xlsx",
        params={"all_dates": "1"},
    )
    assert xlsx_filtered.status_code == 200 and xlsx_all.status_code == 200
    ws_filtered = openpyxl.load_workbook(io.BytesIO(xlsx_filtered.content)).active
    ws_all = openpyxl.load_workbook(io.BytesIO(xlsx_all.content)).active
    assert ws_filtered.max_row < ws_all.max_row
    assert "$39,237.19" in [
        str(c.value) for c in ws_filtered[ws_filtered.max_row]
    ]

    bad = tc.get(
        f"{MOUNT_PREFIX}/reports/rpt_sales_by_employee",
        params={"start_date": "2026-12-31", "end_date": "2026-12-01"},
    )
    assert bad.status_code == 422
    assert "Invalid date range" in bad.text
    bad_pdf = tc.get(
        f"{MOUNT_PREFIX}/reports/rpt_sales_by_employee/pdf",
        params={"start_date": "not-a-date", "end_date": "2026-12-31"},
    )
    assert bad_pdf.status_code == 422

    monkeypatch.setenv("REPORT_CACHE_DIR", str(tmp_path))
    monkeypatch.delenv("REPORT_S3_BUCKET", raising=False)
    monkeypatch.delenv("S3_BUCKET", raising=False)
    result = report_tasks.pdf_weasyprint.run(
        "rpt_sales_by_employee",
        dsn=_dsn(),
        app_title="Northwind Traders",
        job_id="date-filter-job",
        params=params,
    )
    assert result["status"] == "complete"
    assert (tmp_path / "date-filter-job.pdf").exists()
    job_pdf = report_tasks.load_stored_pdf(result["storage_uri"])
    assert job_pdf[:5] == b"%PDF-"
