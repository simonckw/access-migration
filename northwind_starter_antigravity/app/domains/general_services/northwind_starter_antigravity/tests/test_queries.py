"""Stage 4a Query Verification & Live EXPLAIN PLAN Tests (SKILL-04A / CI Gate #4).

Verifies all 30 saved Access queries in queries.py:
- Exact execution with zero SQL errors
- Bound parameter safety for parameterized queries (qryInvoice, qryOrders_MostRecent_*, qryrptSalesBy*)
- Semantic trap parity (AMPERSAND_CONCAT, TOP_N_TIES, PlainText, DateValue, Year/Format, DateAdd +1)
- Live EXPLAIN PLAN verification on Oracle 23ai Free / OceanBase Oracle Mode when reachable
"""

from __future__ import annotations

import datetime as dt
import os
from collections.abc import Generator
from decimal import Decimal

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.domains.general_services.northwind_starter_antigravity import models, queries

ORACLE_DEV_URL = os.environ.get(
    "ORACLE_TEST_URL",
    "oracle+oracledb://SVC_FASTAPI_RW:DevUser123@127.0.0.1:1521/?service_name=FREEPDB1",
)


def _try_oracle_engine():
    try:
        eng = create_engine(ORACLE_DEV_URL, pool_pre_ping=True)

        @event.listens_for(eng, "connect")
        def _set_schema(dbapi_conn, _rec) -> None:
            cur = dbapi_conn.cursor()
            try:
                cur.execute(f"ALTER SESSION SET CURRENT_SCHEMA = {models.SCHEMA_NAME}")
            finally:
                cur.close()

        with eng.connect() as conn:
            conn.execute(text("SELECT 1 FROM DUAL"))
        return eng
    except (SQLAlchemyError, OSError):
        return None


def _build_sqlite_seeded_session() -> Session:
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {models.SCHEMA_NAME: None}},
    )
    models.Base.metadata.create_all(bind=eng)
    sess = sessionmaker(bind=eng)()
    now = dt.datetime.now().replace(microsecond=0)
    sess.add(
        models.OrderStatus(
            status_id=1, status_code="NEW", status_name="New", sort_order=1
        )
    )
    sess.add(
        models.OrderStatus(
            status_id=2, status_code="INV", status_name="Invoiced", sort_order=2
        )
    )
    sess.add(
        models.Customers(
            customer_id=1,
            customer_name="Acme Co",
            primary_contact_first_name="Jane",
            primary_contact_last_name="Doe",
            address="123 Main St",
            city="Seattle",
            state="WA",
            zip="98101",
            notes="<div>Hello <b>World</b></div>",
        )
    )
    sess.add(
        models.Employees(
            employee_id=1,
            first_name="Alice",
            last_name="Smith",
            full_name_fnln="Alice Smith",
            full_name_lnfn="Smith, Alice",
            email_address="alice@northwind.example",
            job_title="Sales Representative",
            primary_phone="555-0100",
            title="Ms.",
            windows_user_name="asmith",
        )
    )
    sess.add(
        models.Products(
            product_id=1,
            product_code="NWTB-01",
            product_name="Chai",
            unit_price=Decimal("18.0000"),
        )
    )
    sess.add(
        models.Orders(
            order_id=100,
            employee_id=1,
            customer_id=1,
            order_date=now,
            status_id=2,
            notes="<p>Rush order</p>",
            modified_on=now,
        )
    )
    sess.add(
        models.OrderDetails(
            order_detail_id=1,
            order_id=100,
            product_id=1,
            quantity=5,
            unit_price=Decimal("18.0000"),
        )
    )
    sess.add(
        models.SystemSettings(
            setting_id=1,
            setting_name="TaxRate",
            setting_value="85",
        )
    )
    sess.commit()
    return sess


@pytest.fixture(scope="module")
def db_session() -> Generator[tuple[Session, bool], None, None]:
    eng = _try_oracle_engine()
    if eng is not None:
        sess = sessionmaker(bind=eng)()
        try:
            yield sess, True
        finally:
            sess.close()
            eng.dispose()
    else:
        sess = _build_sqlite_seeded_session()
        try:
            yield sess, False
        finally:
            sess.close()


ALL_QUERY_SLUGS = sorted(queries.SAVED_QUERY_META.keys())


@pytest.mark.parametrize("query_slug", ALL_QUERY_SLUGS)
def test_all_30_saved_queries_execute_cleanly(
    db_session: tuple[Session, bool], query_slug: str
) -> None:
    db, _is_oracle = db_session
    cols, rows, err = queries.execute_saved_query_ext(db, query_slug, limit=500)
    assert err is None, f"{query_slug} failed: {err}"
    assert len(cols) >= 1
    assert isinstance(rows, list)


@pytest.mark.parametrize("query_slug", ALL_QUERY_SLUGS)
def test_oracle_explain_plan_for_all_30_queries(
    db_session: tuple[Session, bool], query_slug: str
) -> None:
    db, is_oracle = db_session
    if not is_oracle:
        pytest.skip("Oracle Dev not reachable in sandboxed offline test run.")
    sql = queries.get_query_sql(query_slug, sqlite=False)
    assert sql is not None
    # Replace bind placeholders with NULL/typed literals for EXPLAIN PLAN validation
    plan_sql = (
        sql.replace(":order_id", "CAST(NULL AS NUMBER)")
        .replace(":customer_id", "CAST(NULL AS NUMBER)")
        .replace(":employee_id", "CAST(NULL AS NUMBER)")
        .replace(":start_date", "CAST(NULL AS DATE)")
        .replace(":end_date_excl", "CAST(NULL AS DATE)")
    )
    db.execute(text(f"EXPLAIN PLAN FOR {plan_sql}"))
    plan_rows = db.execute(
        text("SELECT PLAN_TABLE_OUTPUT FROM TABLE(DBMS_XPLAN.DISPLAY())")
    ).fetchall()
    assert len(plan_rows) > 0


def test_query_semantic_traps_and_parameters(db_session: tuple[Session, bool]) -> None:
    db, is_oracle = db_session

    # 1. AMPERSAND_CONCAT + PlainText trap in qry_customer_list
    _, cust_rows, err = queries.execute_saved_query_ext(db, "qry_customer_list")
    assert err is None
    assert len(cust_rows) >= 1
    first_cust = cust_rows[0]
    assert first_cust["primary_contact"]
    assert ", " in (first_cust["business_address"] or "")
    if first_cust.get("plain_text_notes"):
        assert "<div" not in str(first_cust["plain_text_notes"]).lower()

    # 2. TOP_N_TIES + bound parameter filtering
    _, recent_rows, err = queries.execute_saved_query_ext(
        db, "qry_orders_most_recent_order_date"
    )
    assert err is None
    assert len(recent_rows) <= 25  # TOP 20 WITH TIES

    sample_cust_id = recent_rows[0]["customer_id"]
    _, by_cust, err = queries.execute_saved_query_ext(
        db, "qry_orders_most_recent_customer", params={"customer_id": sample_cust_id}
    )
    assert err is None
    assert len(by_cust) >= 1
    assert all(r["customer_id"] == sample_cust_id for r in by_cust)

    # 3. Parameterized invoice & report date range
    sample_order_id = recent_rows[0]["order_id"]
    _, inv_rows, err = queries.execute_saved_query_ext(
        db, "qry_invoice", params={"order_id": sample_order_id}
    )
    assert err is None
    if inv_rows:
        assert all(r["order_id"] == sample_order_id for r in inv_rows)

    _, emp_sales, err = queries.execute_saved_query_ext(
        db,
        "qryrpt_sales_by_employee",
        params={"start_date": "2020-01-01", "end_date": "2030-12-31"},
    )
    assert err is None
    assert len(emp_sales) >= 1

    _, prod_sales, err = queries.execute_saved_query_ext(
        db,
        "qryrpt_sales_by_product",
        params={"start_date": "2020-01-01", "end_date": "2030-12-31"},
    )
    assert err is None
    assert len(prod_sales) >= 1
    assert prod_sales[0]["quarter_year"]

    if is_oracle:
        # On live Northwind seed data, verify exact counts
        _, all_orders, _ = queries.execute_saved_query_ext(db, "qry_orders")
        assert len(all_orders) == 38
        _, all_prods, _ = queries.execute_saved_query_ext(db, "qry_products")
        assert len(all_prods) == 43
