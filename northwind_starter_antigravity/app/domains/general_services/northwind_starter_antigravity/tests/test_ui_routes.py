"""Stage 4c Golden Template & UI Route Verification Suite (SKILL-04C / SPEC-07 / CI Gate #5)."""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Generator
from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.domains.general_services.northwind_starter_antigravity import (
    models,
    nav_registry,
    router_gen,
)
from app.domains.general_services.northwind_starter_antigravity import (
    router as app_router,
)
from app.domains.general_services.northwind_starter_antigravity.services import (
    domain_service as ds,
)

PREFIX = "/apps/general_services/northwind_starter_antigravity"


def _seed_test_db(sess: Session) -> None:
    for sid, code, name, order in (
        (1, "CLS", "Closed", 5),
        (2, "INV", "Invoiced", 2),
        (3, "NEW", "New", 1),
        (4, "SHP", "Shipped", 3),
        (5, "PAD", "Paid", 4),
    ):
        sess.add(models.OrderStatus(status_id=sid, status_code=code, status_name=name, sort_order=order))

    sess.add(
        models.Customers(
            customer_id=1,
            customer_name="Contoso Beverages",
            primary_contact_first_name="Jane",
            primary_contact_last_name="Doe",
            primary_contact_job_title="Buyer",
            primary_contact_email_address="jane@contoso.example",
            business_phone="555-0100",
            address="123 Harbor Way",
            city="Seattle",
            state="WA",
            zip="98101",
            notes="<div>VIP Account</div>",
        )
    )
    sess.add(
        models.Customers(
            customer_id=2,
            customer_name="Fabrikam Foods",
            primary_contact_first_name="John",
            primary_contact_last_name="Smith",
            primary_contact_job_title="Manager",
            primary_contact_email_address="john@fabrikam.example",
            business_phone="555-0200",
            address="456 Pine Ave",
            city="Portland",
            state="OR",
            zip="97201",
        )
    )
    sess.add(
        models.Employees(
            employee_id=2,
            first_name="Nancy",
            last_name="Freehafer",
            email_address="nancy@northwind.example",
            job_title="Sales Representative",
            primary_phone="555-0111",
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
            order_date=dt.datetime(2026, 6, 1, 9, 0, 0),
            status_id=int(ds.OrderStatusEnum.NEW),
        )
    )
    sess.add(
        models.OrderDetails(
            order_detail_id=10,
            order_id=10,
            product_id=1,
            quantity=4,
            unit_price=Decimal("18.0000"),
        )
    )
    sess.add(models.Welcome(id=1, welcome="<p>Welcome to Northwind!</p>", about="<p>About Northwind</p>"))
    sess.add(models.SystemSettings(setting_id=1, setting_name="TaxRate", setting_value="85"))
    sess.add(models.SystemSettings(setting_id=4, setting_name="LastResetDate", setting_value="2026-06-01 00:00:00"))
    sess.add(models.SystemSettings(setting_id=5, setting_name="ShowWelcome", setting_value="-1"))
    sess.add(models.SystemSettings(setting_id=6, setting_name="FirstTimeProcessingSuccess", setting_value="-1"))
    sess.commit()


@pytest.fixture()
def client() -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {models.SCHEMA_NAME: None}},
    )
    models.Base.metadata.create_all(bind=eng)
    session_factory = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    with session_factory() as s:
        _seed_test_db(s)

    def _override_db() -> Generator[Session, None, None]:
        db = session_factory()
        try:
            yield db
        finally:
            db.close()

    test_app = FastAPI()
    test_app.mount("/static/ui-shell", StaticFiles(directory="ui-shell-ref/static"), name="ui_shell_static")
    test_app.dependency_overrides[router_gen.get_db] = _override_db
    test_app.include_router(app_router.router)

    with TestClient(test_app) as tc:
        yield tc, session_factory


def _extract_csrf(html: str) -> str:
    m = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
    assert m is not None, "CSRF token not found in HTML"
    return m.group(1)


def test_startup_redirect_and_spec07_golden_shell(client: tuple[TestClient, sessionmaker[Session]]) -> None:
    tc, _ = client
    resp = tc.get(f"{PREFIX}/", follow_redirects=False)
    assert resp.status_code == 302
    assert resp.headers["location"].endswith("/forms/frm_main_menu")

    page = tc.get(f"{PREFIX}/forms/frm_main_menu")
    assert page.status_code == 200
    body = page.text
    # SPEC-07 style contract & Chrome checks
    assert 'data-theme="light"' in body
    assert "factory-theme.css" in body
    assert "factory-shell.js" in body
    assert "tabulator.min.js" in body
    assert "data-mig-ribbon" in body
    assert "data-mig-zoom-select" in body
    assert "data-mig-doc-workspace" in body
    assert "data-mig-doc-tabbar" in body
    assert "data-mig-ext-menu" in body
    assert "Main Navigation" in body

    # HTMX partial must NOT leak <title> tag or full shell chrome (FIND-031)
    partial = tc.get(f"{PREFIX}/forms/frm_about", headers={"HX-Request": "true"})
    assert partial.status_code == 200
    assert "<title>" not in partial.text
    assert "<html" not in partial.text


def test_nav_pane_rbac_filtering() -> None:
    viewer_nav = nav_registry.filter_nav_for_role("viewer")
    editor_nav = nav_registry.filter_nav_for_role("editor")
    assert len(viewer_nav["tables"]) == 9
    assert len(viewer_nav["queries"]) == 30
    assert len(viewer_nav["macros"]) == 0
    assert len(editor_nav["macros"]) == 3


def test_golden_table_grid_find019_filtering_and_crud(
    client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    tc, _ = client

    # Golden table view HTML contract (FIND-029 / FIND-035 / FIND-039)
    grid_page = tc.get(f"{PREFIX}/tables/customers")
    assert grid_page.status_code == 200
    html = grid_page.text
    assert 'class="tabulator"' in html
    assert "MigShell.mountTabulator" in html
    assert "data-mig-record-nav-bar" in html
    assert "paginationSizeSelector" not in html
    assert "mig-page-header" not in html

    # Remote partial substring filter matching (FIND-019)
    api = tc.get(
        f"{PREFIX}/api/tables/customers",
        params={"filter[0][field]": "customer_name", "filter[0][type]": "like", "filter[0][value]": "toso"},
    )
    assert api.status_code == 200
    data = api.json()
    assert data["last_row"] == 1
    assert data["data"][0]["customer_name"] == "Contoso Beverages"

    # Distinct values endpoint for column header filter checklist (FIND-043)
    dist = tc.get(f"{PREFIX}/api/tables/customers/distinct/city")
    assert dist.status_code == 200
    assert set(dist.json()["values"]) == {"Portland", "Seattle"}

    # Read-only Relationships ERD (FIND-040)
    rel = tc.get(f"{PREFIX}/relationships")
    assert rel.status_code == 200
    assert "ORDERS" in rel.text or "Orders" in rel.text


def test_golden_form_welcome_preference_and_optimistic_locking(
    client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    tc, sf = client

    # frm_welcome reads ShowWelcome preference from SystemSettings ID 5
    w_page = tc.get(f"{PREFIX}/forms/frm_welcome")
    assert w_page.status_code == 200
    assert "Welcome!" in w_page.text

    # Optimistic locking (409) & CSRF on Customers table API
    csrf = _extract_csrf(tc.get(f"{PREFIX}/forms/frm_about").text)
    stale = tc.patch(
        f"{PREFIX}/api/tables/customers/1",
        json={"customer_name": "Updated", "version": 999},
        headers={"X-CSRF-Token": csrf},
    )
    assert stale.status_code == 409

    # Valid update increments version and triggers BeforeChange audit hook
    ok = tc.patch(
        f"{PREFIX}/api/tables/customers/1",
        json={"customer_name": "Contoso Updated", "version": 1},
        headers={"X-CSRF-Token": csrf},
    )
    assert ok.status_code == 200
    assert ok.json()["version"] == 2
    with sf() as s:
        cust = s.get(models.Customers, 1)
        assert cust is not None
        assert cust.customer_name == "Contoso Updated"
        assert cust.modified_on is not None


def test_phase2_main_menu_kpis_and_subform_switching(
    client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    tc, _ = client
    page = tc.get(f"{PREFIX}/forms/frm_main_menu")
    assert page.status_code == 200
    body = page.text
    # Live KPI labels from domain_service.get_form_context
    assert "Open: 1" in body
    assert "All: 2, with Open Orders: 1" in body
    # HTMX subform switcher targets
    assert "sfrm_main_menu_order_list" in body
    assert "sfrm_main_menu_reports" in body
    assert "sfrm_main_menu_product_list" in body
    assert "sfrm_main_menu_learn" in body

    # Each embedded subform loads cleanly
    for sub in (
        "sfrm_main_menu_order_list",
        "sfrm_main_menu_reports",
        "sfrm_main_menu_product_list",
        "sfrm_main_menu_learn",
    ):
        r = tc.get(f"{PREFIX}/forms/{sub}?embedded=1", headers={"HX-Request": "true"})
        assert r.status_code == 200, f"{sub} failed with {r.status_code}"


def test_phase2_order_lifecycle_and_delete_guard_actions(
    client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    tc, sf = client
    order_page = tc.get(f"{PREFIX}/forms/frm_order_details/10")
    assert order_page.status_code == 200
    assert "New" in order_page.text  # Live parity regression: Order Status populated
    ol_sub = tc.get(f"{PREFIX}/forms/sfrm_main_menu_order_list?embedded=1")
    assert ol_sub.status_code == 200
    assert '"op": "!="' in ol_sub.text  # Live parity regression: Open Orders filter wired
    csrf = _extract_csrf(order_page.text)
    headers = {"X-CSRF-Token": csrf}

    # 1: Invoice -> 2: Ship -> 3: Pay -> 4: Close
    r_inv = tc.post(f"{PREFIX}/forms/frm_order_details/10/actions/invoice", headers=headers)
    assert r_inv.status_code == 200
    assert "Open Invoice" in r_inv.text

    r_ship = tc.post(f"{PREFIX}/forms/frm_order_details/10/actions/ship", headers=headers)
    assert r_ship.status_code == 200
    assert "Shipped" in r_ship.text

    # Delete blocked once Shipped (422)
    r_del = tc.post(f"{PREFIX}/forms/frm_order_details/10/actions/delete_order", headers=headers)
    assert r_del.status_code == 422
    assert "before it is Shipped or Closed" in r_del.text

    r_pay = tc.post(f"{PREFIX}/forms/frm_order_details/10/actions/pay", headers=headers)
    assert r_pay.status_code == 200
    assert "Paid" in r_pay.text

    r_cls = tc.post(f"{PREFIX}/forms/frm_order_details/10/actions/close", headers=headers)
    assert r_cls.status_code == 200
    assert "closed" in r_cls.text.lower()

    with sf() as s:
        ord_row = s.get(models.Orders, 10)
        assert ord_row is not None
        assert ord_row.status_id == int(ds.OrderStatusEnum.CLOSED)


def test_phase2_customer_product_login_and_admin_actions(
    client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    tc, sf = client
    cust_page = tc.get(f"{PREFIX}/forms/frm_customer_detail/1")
    assert cust_page.status_code == 200
    assert "Delete Customer" in cust_page.text  # FIND-071 force_visible_buttons
    csrf = _extract_csrf(cust_page.text)
    headers = {"X-CSRF-Token": csrf}

    # Customer 1 has Order 10 -> blocked (422)
    r_c1 = tc.post(f"{PREFIX}/forms/frm_customer_detail/1/actions/delete_customer", headers=headers)
    assert r_c1.status_code == 422

    # Customer 2 has no orders -> deleted with HX-Redirect
    r_c2 = tc.post(f"{PREFIX}/forms/frm_customer_detail/2/actions/delete_customer", headers=headers)
    assert r_c2.status_code == 200
    assert "frm_customer_list" in r_c2.headers.get("HX-Redirect", "")

    # Email & Map actions
    r_em = tc.post(f"{PREFIX}/forms/frm_customer_detail/1/actions/email_customer", headers=headers)
    assert r_em.status_code == 200
    assert "mailto:" in r_em.text
    r_mp = tc.post(f"{PREFIX}/forms/frm_customer_detail/1/actions/map_customer", headers=headers)
    assert r_mp.status_code == 200
    assert "openstreetmap.org" in r_mp.text

    # Product 1 referenced by OrderDetails -> blocked (422)
    r_p1 = tc.post(f"{PREFIX}/forms/frm_product_detail/1/actions/delete_product", headers=headers)
    assert r_p1.status_code == 422

    # Login action validation & cookie
    r_bad_login = tc.post(
        f"{PREFIX}/forms/frm_login/actions/login",
        data={"cbo_employee": "", "csrf_token": csrf},
    )
    assert r_bad_login.status_code == 422

    r_ok_login = tc.post(
        f"{PREFIX}/forms/frm_login/actions/login",
        data={"cbo_employee": "2", "csrf_token": csrf},
    )
    assert r_ok_login.status_code == 200
    assert r_ok_login.cookies.get("nw_employee_id") == "2"

    # Admin KPIs & actions
    admin_page = tc.get(f"{PREFIX}/forms/frm_admin")
    assert admin_page.status_code == 200
    assert "Count: 4" in admin_page.text

    r_bad_cnt = tc.post(
        f"{PREFIX}/forms/sfrm_admin_internet_orders/actions/create_orders",
        data={"txt_count": "9", "csrf_token": csrf},
    )
    assert r_bad_cnt.status_code == 422

    r_ok_cnt = tc.post(
        f"{PREFIX}/forms/sfrm_admin_internet_orders/actions/create_orders",
        data={"txt_count": "2", "csrf_token": csrf},
    )
    assert r_ok_cnt.status_code == 200
    assert "Created 2 Internet Order(s)" in r_ok_cnt.text

    r_rst = tc.post(f"{PREFIX}/forms/sfrm_admin_reset_dates/actions/reset_dates", headers=headers)
    assert r_rst.status_code == 200

    r_rm = tc.post(
        f"{PREFIX}/forms/sfrm_admin_delete_test_data/actions/remove_test_data",
        headers=headers,
    )
    assert r_rm.status_code == 200
    with sf() as s:
        # Ensure embedded order details lookup resolves product label (FIND-073)
        sub_od = tc.get(f"{PREFIX}/forms/sfrm_order_details?embedded=1&order_id=10")
        assert sub_od.status_code == 200
        assert "Northwind Chai" in sub_od.text
        # FIND-076: calculated Price column resolves sibling control names to bound attrs
        assert '"__calc_txt_price"' in sub_od.text
        assert '"left": "quantity"' in sub_od.text
        assert '"right": "unit_price"' in sub_od.text
        assert "c.mutator = function" in sub_od.text
        assert s.get(models.Orders, 10) is not None

    # FIND-076: editable rich-text memo renders contenteditable WYSIWYG div + hidden textarea
    prod_page = tc.get(f"{PREFIX}/forms/frm_product_detail/1")
    assert prod_page.status_code == 200
    assert 'contenteditable="true"' in prod_page.text
    assert 'data-mig-richtext-for="field-product_description"' in prod_page.text


def test_find079_design_inspector_live_health_and_custom_report_context(
    client: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """FIND-079: Read-only Table/Query Design Inspector, Live Data Health & View switcher."""
    tc, _ = client

    # 1. Custom parameterized report route renders with Design Inspector & External Data context
    rep_resp = tc.get(f"{PREFIX}/reports/rpt_sales_by_employee")
    assert rep_resp.status_code == 200
    assert "data-mig-ext-menu" in rep_resp.text

    # 2. Table Design View + Live Data Health on Orders
    td_resp = tc.get(f"{PREFIX}/design/tables/orders")
    assert td_resp.status_code == 200
    assert "OrderID" in td_resp.text or "order_id" in td_resp.text
    assert "Live Data Health" in td_resp.text

    health_resp = tc.get(f"{PREFIX}/design/tables/orders/health")
    assert health_resp.status_code == 200
    assert "OrderID" in health_resp.text or "ORDER_ID" in health_resp.text

    # 3. Query Design View (QBE Grid + SQL View) on qry_orders (FIND-081 nested JOIN parity)
    qd_resp = tc.get(f"{PREFIX}/design/queries/qry_orders")
    assert qd_resp.status_code == 200
    qd_flat = re.sub(r"\s+", " ", qd_resp.text)
    assert "qryOrders" in qd_flat or "qry_orders" in qd_flat
    assert "OrderStatus INNER JOIN Customers" not in qd_flat
    assert "OrderStatus INNER JOIN Orders" in qd_flat
    assert "Customers INNER JOIN Orders" in qd_flat

    # 4. frm_order_details populates Order Status display from get_form_context defaults (FIND-081)
    od_resp = tc.get(f"{PREFIX}/forms/frm_order_details/10")
    assert od_resp.status_code == 200
    assert 'value="New"' in od_resp.text

    # 5. Design config endpoint reflects fail-closed capabilities
    cfg_resp = tc.get(f"{PREFIX}/design/config")
    assert cfg_resp.status_code == 200
    assert cfg_resp.json()["config"]["enabled"] is True
