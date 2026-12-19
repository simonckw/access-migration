"""Stage 4b Golden Parity Unit Tests for Domain Services & Ported VBA Logic (SKILL-04B)."""

from __future__ import annotations

import datetime as dt
import random
from collections.abc import Generator
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.domains.general_services.northwind_starter_antigravity import models
from app.domains.general_services.northwind_starter_antigravity.services import (
    domain_service as ds,
)


@pytest.fixture()
def db() -> Generator[Session, None, None]:
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {models.SCHEMA_NAME: None}},
    )
    models.Base.metadata.create_all(bind=eng)
    sess = sessionmaker(bind=eng)()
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
            customer_name="Seed Customer",
            address="100 Main St",
            city="Seattle",
            state="WA",
            zip="98101",
        )
    )
    sess.add(
        models.Customers(
            customer_id=2,
            customer_name="Deletable Customer",
            address="200 Pine St",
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
            primary_phone="555-0101",
            title="Ms.",
            windows_user_name="nfreehafer",
        )
    )
    sess.add(
        models.Employees(
            employee_id=10,
            first_name="Internet",
            last_name="Sales",
            email_address="web@northwind.example",
            job_title="Automated Channel",
            primary_phone="555-0199",
            title="System",
            windows_user_name="internetsales",
        )
    )
    sess.add(
        models.Products(
            product_id=1,
            product_code="NW-01",
            product_name="Chai",
            unit_price=Decimal("18.0000"),
        )
    )
    sess.add(
        models.Products(
            product_id=2,
            product_code="NW-02",
            product_name="Unused Tea",
            unit_price=Decimal("12.5000"),
        )
    )
    sess.add(
        models.SystemSettings(setting_id=1, setting_name="TaxRate", setting_value="85")
    )
    sess.add(
        models.SystemSettings(
            setting_id=4, setting_name="LastResetDate", setting_value="2025-01-01 00:00:00"
        )
    )
    sess.add(
        models.SystemSettings(setting_id=5, setting_name="ShowWelcome", setting_value="-1")
    )
    sess.add(
        models.SystemSettings(
            setting_id=6, setting_name="FirstTimeProcessingSuccess", setting_value="-1"
        )
    )
    order_dt = dt.datetime(2025, 6, 1, 10, 0, 0)
    sess.add(
        models.Orders(
            order_id=1,
            employee_id=2,
            customer_id=1,
            order_date=order_dt,
            status_id=int(ds.OrderStatusEnum.NEW),
        )
    )
    sess.add(
        models.OrderDetails(
            order_detail_id=1,
            order_id=1,
            product_id=1,
            quantity=3,
            unit_price=Decimal("18.0000"),
        )
    )
    sess.commit()
    try:
        yield sess
    finally:
        sess.close()


def test_bankers_rounding_matches_vba_round_ties() -> None:
    # SPEC-06: Banker's rounding ties round to even digit
    assert ds.bankers_round(Decimal("0.235")) == Decimal("0.24")
    assert ds.bankers_round(Decimal("0.245")) == Decimal("0.24")
    assert ds.bankers_round(Decimal("0.255")) == Decimal("0.26")
    totals = ds.compute_invoice_totals(
        [{"quantity": 2, "unit_price": "10.00"}, {"quantity": 1, "unit_price": "5.00"}],
        tax_rate=Decimal("0.085"),
    )
    assert totals.subtotal == Decimal("25.00")
    # 25.00 * 0.085 = 2.125 -> Banker's round to 2.12
    assert totals.tax_amount == Decimal("2.12")
    assert totals.grand_total == Decimal("27.12")


def test_system_settings_and_employee_helpers(db: Session) -> None:
    assert ds.get_system_setting(db, ds.SystemSettingEnum.TAX_RATE) == Decimal("0.085")
    assert ds.get_system_setting(db, ds.SystemSettingEnum.SHOW_WELCOME) is True
    assert ds.get_system_setting(db, ds.SystemSettingEnum.LAST_RESET_DATE) == dt.date(2025, 1, 1)

    ds.save_system_setting(db, ds.SystemSettingEnum.SHOW_WELCOME, False)
    assert ds.get_system_setting(db, ds.SystemSettingEnum.SHOW_WELCOME) is False

    # Data macro auto-populated FullNameFNLN on insert!
    assert ds.get_employee_fnln(db, 2) == "Nancy Freehafer"
    assert ds.get_employee_fnln(db, 9999) == "Error Employee Not Found"
    assert "Nancy Freehafer" in ds.format_app_title(db, employee_id=2)


def test_before_change_data_macro_stamps_audit_fields(db: Session) -> None:
    cust = db.get(models.Customers, 1)
    assert cust is not None
    assert cust.added_by is not None
    assert cust.added_on is not None
    assert cust.modified_on is not None
    orig_added_on = cust.added_on

    cust.city = "Portland"
    cust.modified_by = "tester"
    db.commit()
    db.refresh(cust)
    assert cust.added_on == orig_added_on
    assert cust.modified_by == "tester"


def test_order_lifecycle_and_validation_rules(db: Session) -> None:
    # Cannot ship before OrderDate (2025-06-01)
    with pytest.raises(ds.DomainError) as exc:
        ds.ship_order(db, 1, shipped_date=dt.datetime(2025, 5, 31))
    assert exc.value.status_code == 422

    # 1: Invoice -> 2: Ship -> 3: Receive Payment -> 4: Close
    r1 = ds.invoice_order(db, 1, actor="alice")
    assert r1.status_id == ds.OrderStatusEnum.INVOICED

    r2 = ds.ship_order(db, 1, actor="alice", shipped_date=dt.datetime(2025, 6, 2))
    assert r2.status_id == ds.OrderStatusEnum.SHIPPED
    assert r2.shipped_date == dt.datetime(2025, 6, 2)

    # Cannot delete after Shipped
    with pytest.raises(ds.DomainError) as exc_del:
        ds.delete_order(db, 1, actor="alice")
    assert exc_del.value.status_code == 422

    r3 = ds.receive_payment(db, 1, actor="alice", paid_date=dt.datetime(2025, 6, 3))
    assert r3.status_id == ds.OrderStatusEnum.PAID

    r4 = ds.close_order(db, 1, actor="alice")
    assert r4.status_id == ds.OrderStatusEnum.CLOSED


def test_customer_and_product_delete_guards(db: Session) -> None:
    # Customer 1 has Order 1 -> blocked
    with pytest.raises(ds.DomainError):
        ds.delete_customer(db, 1, actor="alice")
    # Customer 2 has no orders -> allowed
    ds.delete_customer(db, 2, actor="alice")
    assert db.get(models.Customers, 2) is None

    # Product 1 is referenced by OrderDetail 1 -> blocked
    with pytest.raises(ds.DomainError):
        ds.delete_product(db, 1, actor="alice")
    # Product 2 unused -> allowed
    ds.delete_product(db, 2, actor="alice")
    assert db.get(models.Products, 2) is None


def test_admin_workflows_create_random_reset_dates_and_remove_test_data(db: Session) -> None:
    # Invalid count -> 422
    with pytest.raises(ds.DomainError):
        ds.create_random_orders(db, 0)
    with pytest.raises(ds.DomainError):
        ds.create_random_orders(db, 6)

    # Reset dates forward to 2026-06-01
    shifted = ds.set_dates_to_current(db, today=dt.date(2026, 6, 1), actor="admin")
    assert shifted == 365
    assert ds.get_system_setting(db, ds.SystemSettingEnum.LAST_RESET_DATE) == dt.date(2026, 6, 1)

    # Create 2 random internet orders
    new_ids = ds.create_random_orders(db, 2, actor="admin", rng=random.Random(42))
    assert len(new_ids) == 2
    summary = ds.get_admin_summary(db)
    assert summary.settings_count == 4
    assert summary.internet_orders_30d == 2

    # Add synthetic test records above seed IDs and verify remove_test_data cleans them
    db.add(
        models.Customers(
            customer_id=99,
            customer_name="Test Customer",
            address="999 Test Rd",
            city="Tacoma",
            state="WA",
            zip="98401",
        )
    )
    db.add(
        models.Employees(
            employee_id=99,
            first_name="Temp",
            last_name="Emp",
            email_address="t@example.com",
            job_title="Temp",
            primary_phone="555",
            title="Mr.",
        )
    )
    db.add(models.Orders(order_id=999, employee_id=99, customer_id=99, order_date=dt.datetime.now(), status_id=3))
    db.commit()

    res = ds.remove_test_data(db, actor="admin")
    assert res.deleted_orders == 1
    assert res.deleted_customers == 1
    assert res.deleted_employees == 1
    assert ds.get_system_setting(db, ds.SystemSettingEnum.SHOW_WELCOME) is True
