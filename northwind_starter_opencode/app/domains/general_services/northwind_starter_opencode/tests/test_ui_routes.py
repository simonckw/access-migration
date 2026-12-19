"""Custom UI routes, queries, VBA services & FIND-063 generic hook tests for northwind_starter_opencode."""

from __future__ import annotations

import os
from collections.abc import Generator
from datetime import datetime
from decimal import Decimal
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import StaticPool, create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.domains.general_services.northwind_starter_opencode import (
    models,
    models_gen,
    nav_registry,
    queries,
    router,
    router_gen,
)
from app.domains.general_services.northwind_starter_opencode.services import (
    domain_service,
)

MOUNT_PREFIX = router_gen.MOUNT_PREFIX


@pytest.fixture()
def seeded_db_and_client() -> Generator[tuple[Session, TestClient], None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {models.SCHEMA_NAME: None}},
    )
    models.Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = SessionLocal()

    session.add_all(
        [
            models.OrderStatus(status_id=1, status_code="CLO", status_name="Closed", sort_order=40),
            models.OrderStatus(status_id=2, status_code="INV", status_name="Invoiced", sort_order=20),
            models.OrderStatus(status_id=3, status_code="NEW", status_name="New", sort_order=10),
            models.OrderStatus(status_id=4, status_code="SHI", status_name="Shipped", sort_order=30),
            models.OrderStatus(status_id=5, status_code="PAY", status_name="Paid", sort_order=35),
            models.SystemSettings(setting_id=1, setting_name="TaxRate", setting_value="85"),
            models.SystemSettings(setting_id=4, setting_name="LastResetDate", setting_value="2026-12-01 00:00:00"),
            models.SystemSettings(setting_id=5, setting_name="ShowWelcome", setting_value="-1"),
            models.Welcome(id=1, welcome="Welcome to Northwind"),
            models.Employees(
                employee_id=2,
                first_name="Andrew",
                last_name="Cencini",
                full_name_fnln="Andrew Cencini",
                full_name_lnfn="Cencini, Andrew",
                email_address="andrew@northwind.test",
                job_title="Vice President, Sales",
                primary_phone="555-0101",
                windows_user_name="acencini",
            ),
            models.Employees(
                employee_id=11,
                first_name="Simon",
                last_name="Wong",
                full_name_fnln="Simon Wong",
                full_name_lnfn="Wong, Simon",
                email_address="simon@northwind.test",
                job_title="Sales Representative",
                primary_phone="555-0111",
                windows_user_name="swong",
            ),
            models.Customers(
                customer_id=1,
                customer_name="Company A",
                primary_contact_first_name="Anna",
                primary_contact_last_name="Bedecs",
                primary_contact_email_address="anna@companya.test",
                address="123 1st Street",
                city="Seattle",
                state="WA",
                zip="99999",
                notes="<div>VIP Customer</div>",
            ),
            models.Products(
                product_id=1,
                product_code="NWTB-1",
                product_name="Chai",
                unit_price=Decimal("18.00"),
            ),
            models.Products(
                product_id=2,
                product_code="NWTB-2",
                product_name="Chang",
                unit_price=Decimal("19.00"),
            ),
            models.Orders(
                order_id=10,
                employee_id=2,
                customer_id=1,
                order_date=datetime(2026, 12, 18, 9, 0),
                status_id=3,
                notes="<p>Rush delivery</p>",
            ),
            models.OrderDetails(
                order_detail_id=100,
                order_id=10,
                product_id=1,
                quantity=5,
                unit_price=Decimal("18.00"),
            ),
        ]
    )
    session.commit()

    app = FastAPI()
    app.include_router(router.router)

    def _override_db() -> Generator[Session, None, None]:
        yield session

    app.dependency_overrides[router_gen.get_db] = _override_db
    with TestClient(app) as client:
        yield session, client

    session.close()
    engine.dispose()


def test_all_30_saved_queries_execute_cleanly(seeded_db_and_client: tuple[Session, TestClient]) -> None:
    db, _ = seeded_db_and_client
    for qslug in queries.SAVED_QUERY_META:
        cols, rows, err = queries.execute_saved_query_ext(db, qslug, limit=50)
        assert err is None, f"Query {qslug} returned error: {err}"
        assert isinstance(cols, list) and isinstance(rows, list)
    _, cust_rows, _ = queries.execute_saved_query_ext(db, "qry_customer_list")
    assert cust_rows[0]["plain_text_notes"] == "VIP Customer"
    assert cust_rows[0]["primary_contact"] == "Anna Bedecs"


def test_login_cookie_and_main_menu_generic_hooks(seeded_db_and_client: tuple[Session, TestClient]) -> None:
    _, client = seeded_db_and_client
    welcome_r = client.get(f"{MOUNT_PREFIX}/forms/frm_welcome")
    assert welcome_r.status_code == 200
    assert "checked" in welcome_r.text

    csrf_tok = client.cookies.get("mig_csrf", "")
    bad_login = client.post(
        f"{MOUNT_PREFIX}/forms/frm_login/actions/login",
        data={"cbo_employee": "", "csrf_token": csrf_tok},
        headers={"HX-Request": "true"},
    )
    assert bad_login.status_code == 422
    assert "select a user to login as" in bad_login.text.lower()

    csrf_tok = client.cookies.get("mig_csrf", "")
    ok_login = client.post(
        f"{MOUNT_PREFIX}/forms/frm_login/actions/login",
        data={"cbo_employee": "11", "csrf_token": csrf_tok},
        headers={"HX-Request": "true"},
    )
    assert ok_login.status_code == 200
    assert ok_login.headers["HX-Redirect"].endswith("/forms/frm_main_menu")
    assert client.cookies.get("mig_employee_id") == "11"

    mm = client.get(f"{MOUNT_PREFIX}/forms/frm_main_menu")
    assert mm.status_code == 200
    assert "Open: 1" in mm.text
    assert "All: 1, with Open Orders: 1" in mm.text
    assert "Count: 2" in mm.text

    sfrm_orders = client.get(f"{MOUNT_PREFIX}/forms/sfrm_main_menu_order_list?embedded=1")
    assert sfrm_orders.status_code == 200
    assert '"current_employee_id": 11' in sfrm_orders.text
    assert '"extra_key": "current_employee_id"' in sfrm_orders.text

    sfrm_recent = client.get(f"{MOUNT_PREFIX}/forms/sfrm_orders_most_recent?embedded=1")
    assert sfrm_recent.status_code == 200
    assert '"mode": "query"' in sfrm_recent.text
    assert '"modified_on"' in sfrm_recent.text


def test_order_workflow_and_admin_domain_services(seeded_db_and_client: tuple[Session, TestClient]) -> None:
    db, client = seeded_db_and_client
    assert domain_service.get_system_setting(db, domain_service.SystemSettingId.TAX_RATE) == Decimal("0.085")
    assert domain_service.get_system_setting(db, domain_service.SystemSettingId.SHOW_WELCOME) is True

    ship_r = client.post(f"{MOUNT_PREFIX}/forms/frm_order_details/10/actions/ship", headers={"HX-Request": "true"})
    assert ship_r.status_code == 200
    assert "marked Shipped" in ship_r.text

    with pytest.raises(domain_service.DomainError, match="before it is Shipped or Closed"):
        domain_service.delete_order_if_allowed(db, 10, actor="qa_admin")

    pay_r = client.post(
        f"{MOUNT_PREFIX}/forms/frm_order_details/10/actions/payment",
        headers={"HX-Request": "true", "X-CSRF-Token": client.cookies.get("mig_csrf", "")},
    )
    assert pay_r.status_code == 200

    close_r = client.post(
        f"{MOUNT_PREFIX}/forms/frm_order_details/10/actions/close_order",
        headers={"HX-Request": "true", "X-CSRF-Token": client.cookies.get("mig_csrf", "")},
    )
    assert close_r.status_code == 200

    created_ids = domain_service.create_random_orders(db, 2, actor="qa_admin", seed=42)
    assert len(created_ids) == 2
    removed = domain_service.remove_test_data(db, actor="qa_admin")
    assert removed == 2

# === Stage 4c Phase 1 Golden Template / SPEC-07 / RBAC tests ===
NOW = datetime(2026, 12, 18, 12, 0, 0)


def _audit(actor: str = "seed") -> dict[str, Any]:
    return {
        "version": 1,
        "created_at": NOW,
        "created_by": actor,
        "updated_at": NOW,
        "updated_by": actor,
    }


@pytest.fixture()
def client() -> Generator[tuple[TestClient, sessionmaker], None, None]:
    os.environ["APP_ENV"] = "test"
    os.environ["AUTH_MODE"] = "dev_bypass"
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {models_gen.SCHEMA_NAME: None}},
    )
    models_gen.Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    seed = SessionLocal()
    seed.add_all(
        [
            models_gen.SystemSettings(
                setting_id=1, setting_name="TaxRate", setting_value="85", notes="[percent]", **_audit()
            ),
            models_gen.SystemSettings(
                setting_id=4, setting_name="LastResetDate", setting_value="2026-12-18 00:00:00", notes="[date]", **_audit()
            ),
            models_gen.SystemSettings(
                setting_id=5, setting_name="ShowWelcome", setting_value="-1", notes="[boolean]", **_audit()
            ),
            models_gen.SystemSettings(
                setting_id=6,
                setting_name="FirstTimeProcessingSuccess",
                setting_value="-1",
                notes="[boolean]",
                **_audit(),
            ),
            models_gen.Welcome(id=1, welcome="Welcome to Northwind Starter", about="About", **_audit()),
            models_gen.NorthwindFeatures(
                northwind_features_id=1,
                item_name="Feature One",
                description="First feature description",
                navigation="Main Menu",
                learn_more="https://example.com/feature-one",
                help_keywords="feature",
                **_audit(),
            ),
            models_gen.NorthwindFeatures(
                northwind_features_id=2,
                item_name="Feature Two",
                description="Second feature description",
                navigation="Orders",
                learn_more="https://example.com/feature-two",
                help_keywords="orders",
                **_audit(),
            ),
        ]
    )
    seed.commit()
    seed.close()

    app = FastAPI()
    app.include_router(router_gen.router)

    def _override_db() -> Generator[Session, None, None]:
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[router_gen.get_db] = _override_db
    try:
        yield TestClient(app), SessionLocal
    finally:
        engine.dispose()


def test_navigation_pane_registry_and_rbac_counts() -> None:
    assert len(nav_registry.NAV_REGISTRY["tables"]) == 9
    assert len(nav_registry.NAV_REGISTRY["queries"]) == 30
    assert len(nav_registry.NAV_REGISTRY["forms"]) == 30
    assert len(nav_registry.NAV_REGISTRY["reports"]) == 7
    assert len(nav_registry.NAV_REGISTRY["macros"]) == 3
    assert nav_registry.DEFAULT_NAV_CATEGORY == "cat_northwind_traders_2_5"
    cat_ids = {c["id"] for c in nav_registry.NAV_CUSTOM_CATEGORIES}
    assert "cat_northwind_traders_2_5" in cat_ids
    assert all(item.url.startswith(MOUNT_PREFIX) for items in nav_registry.NAV_REGISTRY.values() for item in items)


def test_navigation_pane_rendered_and_spec07_chrome(client: tuple[TestClient, sessionmaker]) -> None:
    tc, _ = client
    resp = tc.get(f"{MOUNT_PREFIX}/tables/northwind_features")
    assert resp.status_code == 200
    html = resp.text
    for marker in (
        'data-theme="light"',
        "factory-theme.css",
        "factory-shell.js",
        "tabulator_simple",
        "data-mig-doc-workspace",
        "data-mig-doc-tabbar",
        "data-mig-ribbon",
        "data-mig-zoom-select",
        "data-mig-ext-menu",
        "data-mig-nav-category-select",
        "Northwind Traders 2.5",
        'data-mig-record-nav-bar',
        'class="tabulator"',
        "MigShell.mountTabulator",
        'layout: "fitDataFill"',
        '"minWidth":',
    ):
        assert marker in html, f"Missing SPEC-07 marker: {marker}"
    assert "paginationSizeSelector" not in html
    assert "mig-page-header" not in html
    assert "Export Excel" not in html
    partial = tc.get(f"{MOUNT_PREFIX}/tables/northwind_features", headers={"HX-Request": "true"})
    assert partial.status_code == 200
    assert "<!DOCTYPE html>" not in partial.text


def test_startup_flow_welcome_dialog_and_preference_persistence(client: tuple[TestClient, sessionmaker]) -> None:
    tc, SessionLocal = client
    root = tc.get(f"{MOUNT_PREFIX}/", follow_redirects=False)
    assert root.status_code == 302
    assert root.headers["location"] == f"{MOUNT_PREFIX}/forms/frm_welcome"

    resp = tc.get(f"{MOUNT_PREFIX}/forms/frm_welcome")
    assert resp.status_code == 200
    html = resp.text
    assert "Welcome to the Northwind Starter Edition!" in html
    assert 'name="show_welcome"' in html
    assert "Show Welcome when this database is opened" in html
    assert "checked" in html.split('name="show_welcome"', 1)[1][:400]
    assert f'href="{MOUNT_PREFIX}/forms/frm_login"' in html
    assert "Continue" in html

    # Continue route (frm_login) and its Login button link to Main Menu.
    login = tc.get(f"{MOUNT_PREFIX}/forms/frm_login")
    assert login.status_code == 200
    assert f'href="{MOUNT_PREFIX}/forms/frm_main_menu"' in login.text
    assert 'name="cbo_employee"' in login.text

    # Saving the welcome dialog persists ShowWelcome to SystemSettings(5).
    csrf = tc.cookies.get("mig_csrf") or ""
    saved = tc.post(
        f"{MOUNT_PREFIX}/forms/frm_welcome/1",
        data={
            "welcome": "Welcome to Northwind Starter",
            "show_welcome": "0",
            "version": "1",
            "csrf_token": csrf,
        },
    )
    assert saved.status_code == 200, saved.text
    assert saved.headers.get("HX-Trigger") == '{"toast": "Updated"}'
    with SessionLocal() as db:
        row = db.get(models_gen.SystemSettings, 5)
        assert row is not None and row.setting_value == "0"


def test_golden_template_split_form_and_table_grid(client: tuple[TestClient, sessionmaker]) -> None:
    tc, _ = client
    form = tc.get(f"{MOUNT_PREFIX}/forms/frm_northwind_features")
    assert form.status_code == 200
    fhtml = form.text
    for marker in (
        "mig-split-form",
        "mig-split-ds-bottom",
        "mig-canvas-section",
        "mig-acc-form-frame",
        "grid-form-frm_northwind_features",
        'class="tabulator"',
        "MigShell.mountTabulator",
        "Northwind Features",
    ):
        assert marker in fhtml
    assert "Table Grid" not in fhtml
    assert ">Reset<" not in fhtml
    assert "page_header" not in fhtml
    assert "Feature One" in fhtml or "frm_northwind_features" in fhtml

    table = tc.get(f"{MOUNT_PREFIX}/tables/northwind_features")
    assert table.status_code == 200
    assert 'id="grid-northwind_features" class="tabulator"' in table.text
    assert "openCreateModal_northwind_features()" in table.text
    api = tc.get(f"{MOUNT_PREFIX}/api/tables/northwind_features", params={"page": 1, "size": 50})
    assert api.status_code == 200
    body = api.json()
    assert body["last_row"] >= 2
    assert len(body["data"]) >= 2


def test_rbac_validation_conflict_filters_and_audit(client: tuple[TestClient, sessionmaker]) -> None:
    tc, SessionLocal = client
    new_payload = {
        "item_name": "Alpha_Feature",
        "description": "Unique Description Row",
        "navigation": "Customers",
        "learn_more": "https://example.com/alpha",
        "help_keywords": "alpha",
    }
    denied = tc.post(f"{MOUNT_PREFIX}/api/tables/northwind_features", json=new_payload, headers={"X-Dev-Roles": "viewer"})
    assert denied.status_code == 403

    invalid = tc.post(
        f"{MOUNT_PREFIX}/api/tables/northwind_features",
        json={"description": "missing required fields"},
        headers={"X-Dev-Roles": "editor"},
    )
    assert invalid.status_code == 422

    created = tc.post(
        f"{MOUNT_PREFIX}/api/tables/northwind_features",
        json=new_payload,
        headers={"X-Dev-Roles": "editor", "X-Request-ID": "ui-test-create"},
    )
    assert created.status_code == 201, created.text
    assert created.headers.get("HX-Trigger") == '{"toast": "Record created"}'
    rec = created.json()
    pk_val = rec["northwind_features_id"]
    assert rec["version"] == 1

    # Case-insensitive substring header filter (FIND-019)
    filtered = tc.get(
        f"{MOUNT_PREFIX}/api/tables/northwind_features",
        params={"filter[0][field]": "item_name", "filter[0][value]": "alpha_"},
    )
    assert filtered.status_code == 200
    assert any(r["item_name"] == "Alpha_Feature" for r in filtered.json()["data"])
    desc_filtered = tc.get(
        f"{MOUNT_PREFIX}/api/tables/northwind_features",
        params={"filter[0][field]": "description", "filter[0][value]": "UNIQUE DESCRIPTION"},
    )
    assert desc_filtered.status_code == 200
    assert desc_filtered.json()["last_row"] == 1

    stale = tc.patch(
        f"{MOUNT_PREFIX}/api/tables/northwind_features/{pk_val}",
        json={"version": 99, "item_name": "Stale"},
        headers={"X-Dev-Roles": "editor"},
    )
    assert stale.status_code == 409
    updated = tc.patch(
        f"{MOUNT_PREFIX}/api/tables/northwind_features/{pk_val}",
        json={"version": 1, "item_name": "Alpha_Feature_Updated"},
        headers={"X-Dev-Roles": "editor"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["version"] == 2

    with SessionLocal() as db:
        audits = db.execute(
            select(models_gen.AuditFieldLog).where(models_gen.AuditFieldLog.entity_id == str(pk_val))
        ).scalars().all()
        actions = {a.action for a in audits}
        assert "CREATE" in actions and "UPDATE" in actions


def test_remaining_shell_routes_and_form_parity_document(client: tuple[TestClient, sessionmaker]) -> None:
    from pathlib import Path

    tc, _ = client
    assert tc.get(f"{MOUNT_PREFIX}/relationships").status_code == 200
    assert tc.get(f"{MOUNT_PREFIX}/external-data/config").status_code == 200
    for rel in ("/tables/customers", "/queries/qry_customer_list", "/forms/frm_customer_list", "/reports/design"):
        resp = tc.get(f"{MOUNT_PREFIX}{rel}")
        assert resp.status_code == 200, f"{rel}: {resp.status_code}"
        assert "factory-theme.css" in resp.text
    macro = tc.get(f"{MOUNT_PREFIX}/macros/mac_filter_orders", headers={"X-Dev-Roles": "editor"})
    assert macro.status_code == 200
    denied_macro = tc.get(f"{MOUNT_PREFIX}/macros/mac_filter_orders", headers={"X-Dev-Roles": "viewer"})
    assert denied_macro.status_code == 403
    parity = Path(__file__).resolve().parents[1] / "FORM_CONTROL_PARITY.md"
    assert parity.is_file()
    text = parity.read_text(encoding="utf-8")
    for form_name in ("frmWelcome", "frmNorthwindFeatures", "frmCustomerList", "frmLogin", "frmMainMenu"):
        assert form_name in text
    assert "AutoExec.macro" in text and "chkShowWelcome" in text


# === Live parity regression tests (FIND-071 / G1-G4) ===


def test_frm_customer_list_uses_query_backed_columns(
    client: tuple[TestClient, sessionmaker],
) -> None:
    tc, _ = client
    resp = tc.get(f"{MOUNT_PREFIX}/forms/frm_customer_list")
    assert resp.status_code == 200
    html = resp.text
    assert '"field": "primary_contact"' in html
    assert '"field": "business_address"' in html
    assert '"title": "Primary Contact"' in html
    assert '"title": "Business Address"' in html
    assert "form_grid_rows" not in html


def test_query_only_order_details_form_loads_pk_record(
    seeded_db_and_client: tuple[Session, TestClient],
) -> None:
    _, client = seeded_db_and_client
    resp = client.get(f"{MOUNT_PREFIX}/forms/frm_order_details/10")
    assert resp.status_code == 200
    html = resp.text
    assert 'value="10"' in html
    assert "Company A" in html
    assert "2: Ship Order" in html
    assert "3: Receive Payment" in html
    assert "4: Close Order" in html
    assert "Save or select a record to view sfrmOrderDetails" not in html
    assert "filter_value=10" in html


def test_customer_detail_dynamic_header_buttons_and_labels(
    seeded_db_and_client: tuple[Session, TestClient],
) -> None:
    _, client = seeded_db_and_client
    resp = client.get(f"{MOUNT_PREFIX}/forms/frm_customer_detail/1")
    assert resp.status_code == 200
    html = resp.text
    assert "Email Customer List" in html
    assert "Add Customer" in html
    assert "Delete Customer" in html
    assert "white-space:nowrap;overflow:visible;" in html


def test_embedded_subform_dynamic_grid_height_and_footer_counters(
    seeded_db_and_client: tuple[Session, TestClient],
) -> None:
    _, client = seeded_db_and_client
    resp = client.get(
        f"{MOUNT_PREFIX}/forms/sfrm_customer_detail_order_list",
        params={
            "embedded": "1",
            "filter_field": "customer_id",
            "filter_value": "1",
        },
    )
    assert resp.status_code == 200
    html = resp.text
    assert "resolveGridHeight()" in html
    assert "const isEmbeddedView = true;" in html
    assert "Order Count" in html
    assert "height:24px" in html
    assert "height:32px" in html


def test_main_menu_last_new_uses_business_wall_clock(
    seeded_db_and_client: tuple[Session, TestClient],
) -> None:
    db, _ = seeded_db_and_client
    stats = domain_service.compute_main_menu_stats(db)
    assert stats["last_new"].startswith("Last new:")
    assert stats["last_new"] != "Last new: 0 min ago."


def test_embedded_order_details_lookup_column_displays_product_name(
    seeded_db_and_client: tuple[Session, TestClient],
) -> None:
    _, client = seeded_db_and_client
    resp = client.get(
        f"{MOUNT_PREFIX}/forms/sfrm_order_details",
        params={
            "embedded": "1",
            "filter_field": "order_id",
            "filter_value": "10",
        },
    )
    assert resp.status_code == 200
    html = resp.text
    assert "const lookupOpts =" in html
    assert '"product_id": [["1", "Chai"], ["2", "Chang"]]' in html
    assert 'c.editor = "list";' in html
    assert "return map[String(v)] || String(v);" in html
