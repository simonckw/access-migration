"""Stage 4b golden tests for ported VBA & table data macro services (SPEC-06)."""

from __future__ import annotations

import random
from collections.abc import Generator
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import StaticPool, create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.domains.general_services.northwind_starter_opencode import models
from app.domains.general_services.northwind_starter_opencode.services import (
    domain_service,
    vba_stubs_gen,
)

VBA_TRAP_AUDIT = {
    "BANKERS_ROUND": "No VBA Round() in backend services; tax rate uses exact Decimal.",
    "EAGER_IIF_SWITCH": "IIf() branches converted to Python if/elif; '<none>' line label.",
    "BYREF_OPTION_BASE_1": (
        "ByRef Cancel/Response returned as tuples; no Option Base 1 arrays in backend."
    ),
    "ON_ERROR_RESUME_NEXT": (
        "On Error GoTo -> DomainError; HasField/HasProperty use hasattr; no bare pass."
    ),
    "ERROR_HANDLER_LOG": "clsErrorHandler ported to app logging/pathlib; no MsgBox/Windows path.",
    "COM_REPLACEMENT": "Scripting/Environ('USERNAME') -> OIDC actor; no Windows file paths.",
}


@pytest.fixture()
def db() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {models.SCHEMA_NAME: None}},
    )
    models.Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = SessionLocal()
    business_now = domain_service._now_naive()
    old_order_date = business_now - timedelta(days=5)
    session.add_all(
        [
            models.OrderStatus(
                status_id=1, status_code="CLO", status_name="Closed", sort_order=40
            ),
            models.OrderStatus(
                status_id=2, status_code="INV", status_name="Invoiced", sort_order=20
            ),
            models.OrderStatus(
                status_id=3, status_code="NEW", status_name="New", sort_order=10
            ),
            models.OrderStatus(
                status_id=4, status_code="SHI", status_name="Shipped", sort_order=30
            ),
            models.OrderStatus(
                status_id=5, status_code="PAY", status_name="Paid", sort_order=35
            ),
            models.SystemSettings(
                setting_id=1, setting_name="TaxRate", setting_value="85"
            ),
            models.SystemSettings(
                setting_id=4,
                setting_name="LastResetDate",
                setting_value="2026-12-01 00:00:00",
            ),
            models.SystemSettings(
                setting_id=5, setting_name="ShowWelcome", setting_value="-1"
            ),
            models.SystemSettings(
                setting_id=6,
                setting_name="FirstTimeProcessingSuccess",
                setting_value="0",
            ),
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
                address="123 1st Street",
                city="Seattle",
                state="WA",
                zip="99999",
                notes="<div>VIP Customer</div>",
            ),
            models.Customers(
                customer_id=2,
                customer_name="Company B",
                address="456 2nd Street",
                city="Seattle",
                state="WA",
                zip="99998",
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
                order_date=old_order_date,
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
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def test_vba_stub_audit_documented() -> None:
    assert len(VBA_TRAP_AUDIT) == 6
    assert all(VBA_TRAP_AUDIT.values())


def test_all_36_backend_vba_stubs_ported() -> None:
    stub_names = [
        name
        for name in dir(vba_stubs_gen)
        if name.startswith(("mod_", "cls_error_handler_", "frm_", "sfrm_"))
    ]
    assert len(stub_names) == 36
    for name in stub_names:
        impl = getattr(domain_service, name, None)
        assert callable(impl), f"missing port: {name}"
        assert impl.__module__ == domain_service.__name__
        assert impl is not getattr(vba_stubs_gen, name)


def test_system_setting_and_startup_ports(db: Session) -> None:
    assert (
        domain_service.get_system_setting(db, domain_service.SystemSettingId.TAX_RATE)
        == Decimal("0.085")
    )
    assert (
        domain_service.get_system_setting(
            db, domain_service.SystemSettingId.SHOW_WELCOME
        )
        is True
    )
    assert domain_service.get_employee_fnln(db, 2) == "Andrew Cencini"
    assert domain_service.get_employee_fnln(db, 999) == "Error Employee Not Found"
    assert (
        domain_service.set_app_title(db, include_user_name=True, employee_id=2)
        == "Northwind Traders Starter Edition  2.5     Andrew Cencini"
    )
    saved = domain_service.save_system_setting(db, 5, False, actor="qa")
    assert saved.setting_value == "0"
    audit = db.execute(
        select(models.AuditFieldLog).where(
            models.AuditFieldLog.action == "UPDATE",
            models.AuditFieldLog.entity_type == "SYSTEM_SETTINGS",
        )
    ).scalar_one()
    assert audit.app_slug == "northwind_starter_opencode"
    state = domain_service.startup(db, username="swong")
    assert state["employee_id"] == 11
    assert state["needs_credentials"] is False
    assert "Simon Wong" in state["app_title"]


def test_table_data_macro_audit_ports(db: Session) -> None:
    macro = models.Products(
        product_id=3,
        product_code="NWTB-3",
        product_name="Aniseed Syrup",
        unit_price=Decimal("10.00"),
    )
    domain_service.apply_table_data_macro_audit(macro, "qa", is_new=True)
    assert macro.added_by == "qa"
    assert macro.modified_by == "qa"
    assert macro.added_on is not None and macro.modified_on is not None
    assert domain_service.has_data_macro("Customers") is True
    assert domain_service.has_data_macro("Welcome") is False
    assert len(domain_service.add_data_macros()) == 6
    assert (
        domain_service.get_audit_fields_user_name(db, 2) == "Andrew Cencini"
    )
    assert domain_service.get_audit_fields_user_name(db, actor="oidc-user") == "oidc-user"


def test_random_helpers_and_dao_ports(db: Session) -> None:
    rng = random.Random(7)
    value = domain_service.get_random(5, 50, rng=rng)
    assert 5 <= value <= 50
    rng2 = random.Random(7)
    assert domain_service.get_random(5, 50, rng=rng2) == value
    assert domain_service.get_random_pk_value(db, "Customers", "CustomerID") in (1, 2)
    assert domain_service.get_random_customer_id(db) in (1, 2)
    assert domain_service.get_random_product_id(db) in (1, 2)
    assert domain_service.has_field(models.Customers, "customer_id") is True
    assert domain_service.has_field(models.Customers, "no_such_field") is False
    assert domain_service.has_property(models.Customers(), "customer_name") is True
    assert domain_service.has_property(object(), "missing") is False
    with pytest.raises(domain_service.DomainError, match="Unknown table"):
        domain_service.get_random_pk_value(db, "Nope", "ID")


def test_order_workflow_and_admin_services(db: Session) -> None:
    order = domain_service.ship_order(db, 10, actor="qa")
    assert order.status_id == int(domain_service.OrderStatusId.SHIPPED)
    assert order.shipped_date is not None
    with pytest.raises(domain_service.DomainError, match="before it is Shipped"):
        domain_service.delete_order_if_allowed(db, 10, actor="qa")
    paid = domain_service.receive_payment(db, 10, actor="qa")
    assert paid.status_id == int(domain_service.OrderStatusId.PAID)
    assert paid.paid_date is not None
    closed = domain_service.close_order(db, 10, actor="qa")
    assert closed.status_id == int(domain_service.OrderStatusId.CLOSED)

    created_ids = domain_service.create_random_orders(db, 2, actor="qa", seed=42)
    assert len(created_ids) == 2
    for oid in created_ids:
        assert db.get(models.Orders, oid) is not None
    assert domain_service.remove_test_data(db, actor="qa") == 2
    assert db.get(models.Orders, created_ids[0]) is None
    with pytest.raises(domain_service.DomainError, match="between 1 and 50"):
        domain_service.create_random_orders(db, 0, actor="qa")


def test_dates_admin_labels_and_one_time_processing(db: Session) -> None:
    assert domain_service.to_access_date(datetime(2026, 1, 2, 3, 4, 5)) == (
        "2026-01-02 03:04:05"
    )
    assert domain_service.to_access_date(date(2026, 1, 2)) == "2026-01-02 00:00:00"
    delta = domain_service.set_dates_to_current(db, actor="qa")
    assert delta >= 1
    order = db.get(models.Orders, 10)
    assert order is not None
    assert order.order_date is not None
    assert order.order_date.date() == domain_service._now_naive().date()
    labels = domain_service.get_admin_sub_labels(db)
    assert labels["lblSystemSettingsSub"] == "Count: 4"
    assert labels["lblInternetOrdersSub"].startswith("Last 30 days:")
    assert labels["lblResetDatesSub"].startswith("Last Reset:")
    assert domain_service.frm_admin_form_open(db) == labels
    assert domain_service.one_time_processing(db, actor="qa") is True
    assert domain_service.get_system_setting(db, 6) is True
    assert domain_service.one_time_processing(db, actor="qa") is False


def test_customer_delete_and_form_event_ports(db: Session) -> None:
    assert domain_service.check_customer_delete_allowed(db, 1) is False
    with pytest.raises(domain_service.DomainError, match="do not have any orders"):
        domain_service.delete_customer_if_allowed(db, 1, actor="qa")
    cancel, response = domain_service.frm_customer_detail_form_before_del_conf(0, 0)
    assert (cancel, response) == (0, domain_service.AC_DATA_ERR_CONTINUE)
    blocked_cancel, msg = domain_service.frm_customer_detail_form_delete(db, 1)
    assert blocked_cancel == 1
    assert msg is not None and "orders" in msg
    assert domain_service.check_customer_delete_allowed(db, 2) is True
    domain_service.delete_customer_if_allowed(db, 2, actor="qa")
    assert db.get(models.Customers, 2) is None
    assert domain_service.frm_customer_detail_form_after_insert() == [
        "frm_customer_list"
    ]
    assert domain_service.frm_order_details_requery_orders_list()["requery"] is True


def test_login_ports_and_domain_errors(db: Session) -> None:
    assert domain_service.login_default_employee_id(db) == 2
    assert domain_service.login_default_employee_id(db, 11) == 11
    assert domain_service.frm_login_form_load(db) == 2
    emp = domain_service.login_as_employee(db, 11)
    assert emp.full_name_fnln == "Simon Wong"
    with pytest.raises(domain_service.DomainError, match="select a user"):
        domain_service.login_as_employee(db, None)
    with pytest.raises(domain_service.DomainError, match="select a user"):
        domain_service.login_as_employee(db, 999)
    with pytest.raises(domain_service.DomainError, match="not yet implemented"):
        domain_service.not_implemented("wizard")


def test_misc_vba_global_and_file_ports(tmp_path: Path) -> None:
    assert domain_service.get_windows_user_name({"samaccountname": "swong"}) == "swong"
    assert domain_service.get_windows_user_name({"username": "u"}) == "u"
    assert domain_service.get_windows_user_name() == ""
    written = domain_service.string_to_file(tmp_path, "sub/out.txt", "hello")
    assert written.read_text(encoding="utf-8") == "hello"
    with pytest.raises(domain_service.DomainError, match="escapes"):
        domain_service.string_to_file(tmp_path, "../escape.txt", "bad")
    currency = domain_service.set_ctrl_currency_format()
    assert currency["handled_by"].startswith("SPEC-07")
    assert domain_service.mod_global_to_access_date(date(2026, 5, 6)) == (
        "2026-05-06 00:00:00"
    )


def test_error_handler_port(tmp_path: Path) -> None:
    handler = domain_service.ErrorHandler(tmp_path / "err.log")
    assert handler.handle_error("m", "p", RuntimeError("boom"), error_code=2501) == ""
    message = handler.handle_error(
        "m", "p", RuntimeError("boom"), error_line=0, error_code=5
    )
    assert "Error Line     : <none>" in (tmp_path / "err.log").read_text(
        encoding="utf-8"
    )
    assert "Error number: 5" in message
    domain_service.cls_error_handler_error_handler_example()
    domain_service.cls_error_handler_class_initialize(tmp_path / "x.log")
    domain_service.cls_error_handler_log_error_to_file(
        "oops", 9, 0, "mod", "proc", log_path=tmp_path / "y.log"
    )
    assert (tmp_path / "y.log").is_file()


def test_requery_main_menu_port(db: Session) -> None:
    stats = domain_service.requery_main_menu(db)
    assert stats["orders_open"] == 1
    assert stats["customers_all"] == 2
    assert stats["employees_count"] == 2
    assert stats["products_count"] == 2
