"""Stage 4d Report, WeasyPrint 70.x PDF, openpyxl Excel & SSRF Verification Suite (SKILL-04D)."""

from __future__ import annotations

import datetime as dt
import io
from collections.abc import Generator
from decimal import Decimal

import openpyxl
import pytest
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.domains.general_services.northwind_starter_antigravity import (
    models,
    router_gen,
)
from app.domains.general_services.northwind_starter_antigravity import (
    router as app_router,
)
from app.domains.general_services.northwind_starter_antigravity.services import (
    report_service as rs,
)

PREFIX = "/apps/general_services/northwind_starter_antigravity"
OPERATIONAL_REPORTS = [
    "rpt_invoice",
    "rpt_sales_by_employee",
    "rpt_sales_by_product",
    "rpt_sales_by_product_quarterly",
    "rpt_employee_email_list",
    "rpt_employee_phone_list",
]


def _seed_report_db(sess: Session) -> None:
    sess.add(models.OrderStatus(status_id=2, status_code="INV", status_name="Invoiced", sort_order=2))
    sess.add(
        models.Customers(
            customer_id=1,
            customer_name="Contoso Beverages",
            address="123 Harbor Way",
            city="Seattle",
            state="WA",
            zip="98101",
        )
    )
    sess.add(
        models.Employees(
            employee_id=2,
            first_name="Nancy",
            last_name="Freehafer",
            full_name_fnln="Nancy Freehafer",
            full_name_lnfn="Freehafer, Nancy",
            email_address="nancy@northwind.example",
            job_title="Sales Rep",
            primary_phone="123-555-0101",
            secondary_phone="123-555-0199",
            title="Ms.",
            windows_user_name="nfreehafer",
        )
    )
    sess.add(
        models.Products(
            product_id=1,
            product_code="NWTB-01",
            product_name="Northwind Chai",
            unit_price=Decimal("18.0000"),
        )
    )
    sess.add(
        models.Orders(
            order_id=10,
            employee_id=2,
            customer_id=1,
            order_date=dt.datetime(2026, 6, 15, 9, 0, 0),
            status_id=2,
        )
    )
    sess.add(
        models.Orders(
            order_id=11,
            employee_id=2,
            customer_id=1,
            order_date=dt.datetime(2026, 8, 20, 9, 0, 0),
            status_id=2,
        )
    )
    sess.add(
        models.OrderDetails(
            order_detail_id=10,
            order_id=10,
            product_id=1,
            quantity=5,
            unit_price=Decimal("18.0000"),
        )
    )
    sess.add(
        models.OrderDetails(
            order_detail_id=11,
            order_id=11,
            product_id=1,
            quantity=10,
            unit_price=Decimal("18.0000"),
        )
    )
    sess.commit()


@pytest.fixture()
def report_client() -> Generator[TestClient, None, None]:
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {models.SCHEMA_NAME: None}},
    )
    models.Base.metadata.create_all(bind=eng)
    sf = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    with sf() as s:
        _seed_report_db(s)

    def _override_db() -> Generator[Session, None, None]:
        db = sf()
        try:
            yield db
        finally:
            db.close()

    test_app = FastAPI()
    test_app.mount("/static/ui-shell", StaticFiles(directory="ui-shell-ref/static"), name="ui_shell_static")
    test_app.dependency_overrides[router_gen.get_db] = _override_db
    test_app.include_router(app_router.router)
    with TestClient(test_app) as tc:
        yield tc


@pytest.mark.parametrize("report_slug", OPERATIONAL_REPORTS)
def test_all_6_operational_reports_web_print_pdf_and_excel(
    report_client: TestClient, report_slug: str
) -> None:
    # 1. Web report view (FIND-032 / FIND-033: External Data menu present, no duplicate Export Excel btn)
    web = report_client.get(f"{PREFIX}/reports/{report_slug}")
    assert web.status_code == 200
    assert "data-mig-ext-menu" in web.text
    assert "None" not in web.text.split("<table")[-1] if "<table" in web.text else True

    # 2. Print Preview
    pr = report_client.get(f"{PREFIX}/reports/{report_slug}/print")
    assert pr.status_code == 200
    if report_slug in ("rpt_employee_email_list", "rpt_employee_phone_list"):
        assert "Nancy Freehafer" in pr.text

    # 3. WeasyPrint 70.x PDF
    pdf = report_client.get(f"{PREFIX}/reports/{report_slug}/pdf")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"].startswith("application/pdf")
    assert pdf.content.startswith(b"%PDF-")
    assert len(pdf.content) > 500

    # 4. openpyxl Excel export
    xlsx = report_client.get(f"{PREFIX}/reports/{report_slug}/export.xlsx")
    assert xlsx.status_code == 200
    assert xlsx.content.startswith(b"PK")
    wb = openpyxl.load_workbook(io.BytesIO(xlsx.content))
    ws = wb.active
    assert ws is not None
    assert ws.max_row >= 2


def test_report_parameter_filtering_and_422_validation(report_client: TestClient) -> None:
    # Invoice filtered to order_id=10 only
    inv = report_client.get(f"{PREFIX}/reports/rpt_invoice/print?order_id=10")
    assert inv.status_code == 200
    assert "Northwind Chai" in inv.text

    bad_inv = report_client.get(f"{PREFIX}/reports/rpt_invoice?order_id=abc")
    assert bad_inv.status_code == 422

    # Date-range filtering on sales reports (FIND-074)
    r_ok = report_client.get(
        f"{PREFIX}/reports/rpt_sales_by_employee?start_date=2026-06-01&end_date=2026-06-30"
    )
    assert r_ok.status_code == 200
    assert "Nancy Freehafer" in r_ok.text

    # Reversed dates -> HTTP 422
    r_rev = report_client.get(
        f"{PREFIX}/reports/rpt_sales_by_product?start_date=2026-09-01&end_date=2026-06-01"
    )
    assert r_rev.status_code == 422

    # Malformed date -> HTTP 422
    r_bad = report_client.get(
        f"{PREFIX}/reports/rpt_sales_by_product_quarterly/pdf?start_date=not-a-date"
    )
    assert r_bad.status_code == 422


def test_weasyprint_ssrf_url_fetcher_blocks_external_urls() -> None:
    """Mandatory AREA-07 / SKILL-04D SSRF negative test (WeasyPrint 70.x SafeStaticURLFetcher)."""
    fetcher = rs.SafeStaticURLFetcher(allowed_roots=[])
    with pytest.raises(rs.SecurityError):
        fetcher.fetch("https://evil.example/ssrf.png")
    with pytest.raises(rs.SecurityError):
        fetcher.fetch("http://169.254.169.254/latest/meta-data/")
    with pytest.raises(rs.SecurityError):
        fetcher.fetch("file:///etc/passwd")


def test_find076_table_qualified_report_columns_and_generated_query_params() -> None:
    """FIND-076: Table-qualified ControlSource resolves cleanly & generated PDF helper accepts query_params."""
    import inspect

    from app.domains.general_services.northwind_starter_antigravity.services import (
        report_service_gen,
    )

    for slug in ("rpt_employee_email_list", "rpt_employee_phone_list"):
        attrs = [c["attr_name"] for c in report_service_gen.REPORT_META[slug]["columns"]]
        assert "full_name_fnln" in attrs
        assert "employees_full_name_fnln" not in attrs

    sig = inspect.signature(report_service_gen.render_report_pdf_bytes)
    assert "query_params" in sig.parameters


def test_find077_report_banner_svg_chart_and_footer_labels(report_client: TestClient) -> None:
    """FIND-077: ReportHeader logo/banner, inline SVG ModernChart, zero-height BreakHeader suppression, and Sum/Grand Total labels."""
    web = report_client.get(
        f"{PREFIX}/reports/rpt_sales_by_employee?start_date=2026-06-01&end_date=2026-08-31"
    )
    assert web.status_code == 200
    assert "report-banner" in web.text
    assert "Northwind Traders Monthly Orders By Employee" in web.text
    assert "Order Dates between 2026-06-01 and 2026-08-31" in web.text
    assert "<svg " in web.text
    assert "Total Sales in Report" in web.text
    assert "Monthyearsort:" not in web.text
    assert "Grand Total" in web.text
    assert ">Sum<" in web.text or "Sum" in web.text

    pr = report_client.get(
        f"{PREFIX}/reports/rpt_sales_by_employee/print?start_date=2026-06-01&end_date=2026-08-31"
    )
    assert pr.status_code == 200
    assert "<svg " in pr.text
    assert "Grand Total" in pr.text
    # FIND-078: DecimalPlaces = 0 renders whole-dollar amounts in table ($90, $180, $270), not $90.00
    table_html = pr.text.split("<table", 1)[1]
    assert "$90" in table_html and "$90.00" not in table_html
    assert "$270" in table_html and "$270.00" not in table_html
    # Invoice keeps default 2 decimal places ($18.00)
    inv_pr = report_client.get(f"{PREFIX}/reports/rpt_invoice/print?order_id=10")
    assert inv_pr.status_code == 200
    assert "$18.00" in inv_pr.text
