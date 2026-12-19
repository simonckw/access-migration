"""Stage 4a query verification for northwind_starter_opencode (SPEC-03).

All 30 legacy ``QueryDef`` objects are Lane-1 operational/reporting SELECT queries.
This module documents the mandatory 8-trap Oracle/OceanBase audit and verifies
row parity against ``data_csv/`` plus live ``EXPLAIN PLAN`` on Oracle Dev.

8-trap audit summary
--------------------
1. ``SELECT TOP N`` ties: ``qryOrders_MostRecent_*`` use deterministic Python-side
   sort + cap at 20 rows (no Access ``TOP`` syntax emitted); documented deviation:
   deterministic tie (order_id DESC stable) instead of nondeterministic Access ties.
2. ``DateDiff()``: no legacy query uses ``DateDiff``; no rewrite required.
3. ``LIKE`` wildcards (``#``/``?``/``[A-Z]``): no legacy query uses Access LIKE patterns.
4. ``First()`` / ``Last()``: no legacy query uses ``First``/``Last`` aggregates.
5. ``&`` concat / ``+`` NULL propagation / ``'' IS NULL``:
   ``qryCustomerList`` concatenates ``PrimaryContact`` and ``BusinessAddress`` with
   Python NVL-safe helpers (blank names become ``""``, never NULL propagation);
   no Oracle ``= ''`` predicate is emitted.
6. ``DELETE DISTINCTROW`` / multi-table ``UPDATE``: zero action queries in this DB
   (all 30 QueryDefs are read-only SELECT queries).
7. ``TRANSFORM ... PIVOT``: zero crosstab queries; ``qryrptSalesByProduct`` emulates
   Access ``Format(..., "q-yyyy")`` quarter labels in Python (e.g. ``4-2026``).
8. Embedded VBA UDF calls (``PlainText()``): replaced with ``strip_plain_text``
   HTML-tag/entity stripper in ``queries.py``; no ``PlainText`` SQL function emitted.
"""

from __future__ import annotations

import csv
import os
import re
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

import oracledb
import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy.sql import Select

from app.domains.general_services.northwind_starter_opencode import queries
from app.domains.general_services.northwind_starter_opencode.queries_gen import (
    SAVED_QUERY_META,
)

ROOT = Path(__file__).resolve().parents[5]
CSV_DIR = ROOT / "data_csv"
DEFAULT_URL = (
    "oracle+oracledb://ACCESS_NORTHWIND_STARTER_OPENCODE:DevUser123@"
    "127.0.0.1:1521/?service_name=FREEPDB1"
)

ALL_SLUGS = list(SAVED_QUERY_META.keys())

QUERY_PARAMS: dict[str, dict[str, Any]] = {
    "qry_invoice": {"order_id": 1},
    "qry_orders_most_recent_customer": {"customer_id": 1},
    "qry_orders_most_recent_employee": {"employee_id": 1},
    "qryrpt_sales_by_employee": {"start_date": "2026-01-01", "end_date": "2026-12-31"},
    "qryrpt_sales_by_product": {"start_date": "2026-01-01", "end_date": "2026-12-31"},
}

EXPECTED_COUNTS: dict[str, int] = {
    "qry_active_customers": 6,
    "qry_customer_list": 8,
    "qry_customer_product_summary": 44,
    "qry_employee_details": 11,
    "qry_employee_list": 11,
    "qry_employee_login": 11,
    "qry_invoice": 4,
    "qry_order": 38,
    "qry_order_details": 90,
    "qry_order_total": 33,
    "qry_orders": 38,
    "qry_orders_most_recent_customer": 5,
    "qry_orders_most_recent_employee": 9,
    "qry_orders_most_recent_modified_on": 20,
    "qry_orders_most_recent_order_date": 20,
    "qry_product_detail": 43,
    "qry_product_orders": 90,
    "qry_products": 43,
    "qry_sales_sales_rep": 7,
    "qry_sales_ytd": 1,
    "qry_system_settings": 4,
    "qrycbo_customers": 8,
    "qrycbo_employees": 11,
    "qrycbo_order_status": 5,
    "qrycbo_products": 43,
    "qryrpt_employee_email_list": 11,
    "qryrpt_employee_phone_list": 11,
    "qryrpt_sales_by_employee": 10,
    "qryrpt_sales_by_product": 39,
}


def _db_url() -> str:
    return (
        os.environ.get("TEST_DATABASE_URL")
        or os.environ.get("ALEMBIC_DATABASE_URL")
        or DEFAULT_URL
    )


@pytest.fixture(scope="module")
def engine() -> Any:
    eng: Engine = create_engine(_db_url(), pool_pre_ping=True)
    try:
        with eng.connect() as conn:
            conn.execute(text("SELECT 1 FROM DUAL"))
    except (oracledb.Error, SQLAlchemyError, OSError) as exc:  # pragma: no cover
        pytest.fail(f"Oracle Dev database required for test_queries.py: {exc}")
    yield eng
    eng.dispose()


@pytest.fixture(scope="module")
def csv_data() -> dict[str, list[dict[str, str]]]:
    tables: dict[str, list[dict[str, str]]] = {}
    for name in (
        "Orders",
        "OrderDetails",
        "Customers",
        "Products",
        "Employees",
        "SystemSettings",
        "OrderStatus",
        "NorthwindFeatures",
        "Welcome",
    ):
        with (CSV_DIR / f"{name}.csv").open(encoding="utf-8-sig", newline="") as fh:
            tables[name] = list(csv.DictReader(fh))
    return tables


def _dec(raw: Any) -> Decimal:
    return Decimal(str(raw)) if raw not in (None, "") else Decimal(0)


def _parse_dt(raw: str | None) -> datetime | None:
    if not raw:
        return None
    return datetime.fromisoformat(raw.strip()[:19])


def _run(
    db: Session, slug: str, limit: int = 1000
) -> tuple[list[str], list[dict[str, Any]]]:
    cols, rows, _ = queries.execute_saved_query_ext(
        db, slug, limit=limit, params=QUERY_PARAMS.get(slug)
    )
    return cols, rows


def test_all_queries_registered_and_lane_1() -> None:
    assert len(ALL_SLUGS) == 30
    missing = [
        slug
        for slug in ALL_SLUGS
        if slug not in EXPECTED_COUNTS and slug != "qry_distinct_products_this_week"
    ]
    assert missing == []
    for slug in ALL_SLUGS:
        meta = SAVED_QUERY_META[slug]
        assert meta["lane"] == 1, slug
        assert meta["kind"] == "select_query", slug
    # All 7 AI-flagged queries are explicitly handled by the custom facade.
    ai_flagged = [
        slug for slug, meta in SAVED_QUERY_META.items() if meta.get("needs_ai_review")
    ]
    assert len(ai_flagged) == 7
    assert queries.execute_saved_query_ext.__module__.endswith(".queries")


def test_all_30_queries_execute_with_expected_counts(engine: Any) -> None:
    with Session(engine) as db:
        for slug in ALL_SLUGS:
            cols, rows = _run(db, slug)
            assert cols, f"{slug} returned no columns"
            if slug == "qry_distinct_products_this_week":
                assert len(rows) > 0
            else:
                assert len(rows) == EXPECTED_COUNTS[slug], slug


def test_qry_active_customers_parity(csv_data: Any, engine: Any) -> None:
    expected = sorted(
        {int(r["CustomerID"]) for r in csv_data["Orders"] if int(r["StatusID"]) != 1}
    )
    with Session(engine) as db:
        _, rows = _run(db, "qry_active_customers")
    assert sorted(int(r["customer_id"]) for r in rows) == expected


def test_qry_customer_list_parity_and_concat(csv_data: Any, engine: Any) -> None:
    expected = {
        int(r["CustomerID"]): r for r in csv_data["Customers"]
    }
    with Session(engine) as db:
        cols, rows = _run(db, "qry_customer_list")
    assert rows
    assert [r["customer_name"] for r in rows] == sorted(
        r["CustomerName"] for r in csv_data["Customers"]
    )
    assert {"primary_contact", "business_address", "plain_text_notes"} <= set(cols)
    for row in rows:
        src = expected[int(row["customer_id"])]
        first = (src["PrimaryContactFirstName"] or "").strip()
        last = (src["PrimaryContactLastName"] or "").strip()
        assert row["primary_contact"] == f"{first} {last}".strip()
        assert row["primary_contact"] is not None
        assert "None" not in row["primary_contact"]
        addr = (src["Address"] or "").strip()
        city = (src["City"] or "").strip()
        state = (src["State"] or "").strip()
        zipc = (src["Zip"] or "").strip()
        assert row["business_address"] == (
            f"{addr}  {city}, {state}  {zipc}".strip()
        )
        assert "<" not in row["plain_text_notes"]


def test_strip_plain_text_port() -> None:
    assert queries.strip_plain_text("<div>Hello &amp; <b>World</b></div>") == (
        "Hello & World"
    )
    assert queries.strip_plain_text("<div>Hello <b>World</b>&amp; Co</div>") == (
        "Hello World& Co"
    )
    assert queries.strip_plain_text(None) == ""
    assert queries.strip_plain_text("<p>Line 1</p><p>Line 2</p>") == "Line 1 Line 2"


def test_qry_customer_product_summary_parity(csv_data: Any, engine: Any) -> None:
    products = {int(r["ProductID"]): r["ProductName"] for r in csv_data["Products"]}
    orders = {int(r["OrderID"]): int(r["CustomerID"]) for r in csv_data["Orders"]}
    expected: dict[tuple[int, int, str], dict[str, Any]] = {}
    for d in csv_data["OrderDetails"]:
        oid = int(d["OrderID"])
        if oid not in orders:
            continue
        pid = int(d["ProductID"])
        key = (orders[oid], pid, products[pid])
        order_date = _parse_dt(
            next(o["OrderDate"] for o in csv_data["Orders"] if int(o["OrderID"]) == oid)
        )
        assert order_date is not None
        entry = expected.setdefault(
            key,
            {"qty": 0, "orders": set(), "first": order_date, "last": order_date},
        )
        entry["qty"] += int(d["Quantity"])
        entry["orders"].add(oid)
        entry["first"] = min(entry["first"], order_date)
        entry["last"] = max(entry["last"], order_date)
    with Session(engine) as db:
        _, rows = _run(db, "qry_customer_product_summary")
    actual = {
        (int(r["customer_id"]), int(r["product_id"]), r["product_name"]): r
        for r in rows
    }
    assert set(actual) == set(expected)
    for key, exp in expected.items():
        row = actual[key]
        assert int(row["quantity"]) == exp["qty"]
        assert int(row["order_count"]) == len(exp["orders"])
        assert row["first_ordered"].date() == exp["first"].date()
        assert row["last_ordered"].date() == exp["last"].date()


def test_qry_distinct_products_this_week_parity(
    csv_data: Any, engine: Any
) -> None:
    iso_now = queries._now_naive().isocalendar()[:2]
    expected = sorted(
        {
            int(o["OrderID"])
            for o in csv_data["Orders"]
            if (dt := _parse_dt(o["OrderDate"])) is not None
            and dt.isocalendar()[:2] == iso_now
        }
    )
    with Session(engine) as db:
        _, rows = _run(db, "qry_distinct_products_this_week")
    assert sorted(int(r["order_id"]) for r in rows) == expected


def test_qry_invoice_filter_and_parity(csv_data: Any, engine: Any) -> None:
    expected_lines = [d for d in csv_data["OrderDetails"] if int(d["OrderID"]) == 1]
    expected_total = sum(
        (_dec(d["Quantity"]) * _dec(d["UnitPrice"]) for d in expected_lines),
        Decimal(0),
    )
    with Session(engine) as db:
        cols, rows = _run(db, "qry_invoice")
        _, all_rows = queries.execute_saved_query_ext(
            db, "qry_invoice", limit=1000, params={}
        )[:2]
    assert len(rows) == len(expected_lines)
    assert all(int(r["order_id"]) == 1 for r in rows)
    assert sum((_dec(r["extended_price"]) for r in rows), Decimal(0)) == expected_total
    assert len(all_rows) == len(csv_data["OrderDetails"])
    assert "extended_price" in cols


def test_qry_order_total_and_orders_parity(csv_data: Any, engine: Any) -> None:
    expected: dict[int, Decimal] = defaultdict(lambda: Decimal(0))
    for d in csv_data["OrderDetails"]:
        expected[int(d["OrderID"])] += _dec(d["Quantity"]) * _dec(d["UnitPrice"])
    with Session(engine) as db:
        _, total_rows = _run(db, "qry_order_total")
        _, order_rows = _run(db, "qry_orders")
    actual_totals = {int(r["order_id"]): _dec(r["order_total"]) for r in total_rows}
    assert actual_totals == dict(expected)
    assert len(order_rows) == len(csv_data["Orders"])
    assert [int(r["order_id"]) for r in order_rows] == sorted(
        (int(o["OrderID"]) for o in csv_data["Orders"]), reverse=True
    )
    for r in order_rows:
        assert _dec(r["order_total"]) == expected.get(int(r["order_id"]), Decimal(0))


def test_most_recent_queries_top_20_and_filters(csv_data: Any, engine: Any) -> None:
    with Session(engine) as db:
        _, by_date = _run(db, "qry_orders_most_recent_order_date")
        _, by_mod = _run(db, "qry_orders_most_recent_modified_on")
        _, by_cust = _run(db, "qry_orders_most_recent_customer")
        _, by_emp = _run(db, "qry_orders_most_recent_employee")
    assert len(by_date) == 20
    assert len(by_mod) == 20
    date_vals = [r["order_date"] for r in by_date]
    assert date_vals == sorted(date_vals, reverse=True)
    mod_vals = [r["modified_on"] for r in by_mod]
    assert mod_vals == sorted(mod_vals, reverse=True)
    expected_cust = sorted(
        (int(o["OrderID"]) for o in csv_data["Orders"] if int(o["CustomerID"]) == 1),
        reverse=True,
    )
    assert all(int(r["customer_id"]) == 1 for r in by_cust)
    assert sorted((int(r["order_id"]) for r in by_cust), reverse=True) == expected_cust
    expected_emp = sorted(
        (int(o["OrderID"]) for o in csv_data["Orders"] if int(o["EmployeeID"]) == 1),
        reverse=True,
    )
    assert all(int(r["employee_id"]) == 1 for r in by_emp)
    assert sorted((int(r["order_id"]) for r in by_emp), reverse=True) == expected_emp


def test_qry_products_counts_parity(csv_data: Any, engine: Any) -> None:
    iso_now = queries._now_naive().isocalendar()[:2]
    weekly_orders = {
        int(o["OrderID"])
        for o in csv_data["Orders"]
        if (dt := _parse_dt(o["OrderDate"])) is not None
        and dt.isocalendar()[:2] == iso_now
    }
    qty_sold: dict[int, int] = defaultdict(int)
    sold_week: dict[int, int] = defaultdict(int)
    for d in csv_data["OrderDetails"]:
        pid = int(d["ProductID"])
        qty_sold[pid] += 1
        if int(d["OrderID"]) in weekly_orders:
            sold_week[pid] += 1
    with Session(engine) as db:
        _, rows = _run(db, "qry_products")
    assert len(rows) == len(csv_data["Products"])
    assert [r["product_code"] for r in rows] == sorted(
        r["ProductCode"] for r in csv_data["Products"]
    )
    for r in rows:
        pid = int(r["product_id"])
        assert int(r["qty_sold"]) == qty_sold.get(pid, 0)
        assert int(r["sold_this_week"]) == sold_week.get(pid, 0)


def test_sales_year_to_date_parity(csv_data: Any, engine: Any) -> None:
    year = queries._now_naive().year
    orders = {
        int(o["OrderID"]): o for o in csv_data["Orders"]
    }
    employees = {int(e["EmployeeID"]): e["FullNameFNLN"] for e in csv_data["Employees"]}
    expected_by_rep: dict[str, Decimal] = defaultdict(lambda: Decimal(0))
    expected_total = Decimal(0)
    for d in csv_data["OrderDetails"]:
        order = orders.get(int(d["OrderID"]))
        if order is None:
            continue
        dt = _parse_dt(order["OrderDate"])
        if dt is None or dt.year != year:
            continue
        line_total = _dec(d["Quantity"]) * _dec(d["UnitPrice"])
        expected_total += line_total
        expected_by_rep[employees[int(order["EmployeeID"])]] += line_total
    with Session(engine) as db:
        _, reps = _run(db, "qry_sales_sales_rep")
        _, ytd = _run(db, "qry_sales_ytd")
    assert {r["full_name_fnln"]: _dec(r["order_total"]) for r in reps} == dict(
        expected_by_rep
    )
    assert _dec(ytd[0]["order_total"]) == expected_total


def test_report_queries_parity(csv_data: Any, engine: Any) -> None:
    orders = {int(o["OrderID"]): o for o in csv_data["Orders"]}
    employees = {int(e["EmployeeID"]): e["FullNameFNLN"] for e in csv_data["Employees"]}
    products = {int(p["ProductID"]): p["ProductName"] for p in csv_data["Products"]}
    order_totals: dict[int, Decimal] = defaultdict(lambda: Decimal(0))
    for d in csv_data["OrderDetails"]:
        order_totals[int(d["OrderID"])] += _dec(d["Quantity"]) * _dec(d["UnitPrice"])
    start = datetime(2026, 1, 1)
    end = datetime(2026, 12, 31)
    expected_emp: dict[tuple[int, str, str], Decimal] = defaultdict(lambda: Decimal(0))
    for oid, order in orders.items():
        dt = _parse_dt(order["OrderDate"])
        if dt is None or not (start <= dt <= end):
            continue
        key = (
            int(order["EmployeeID"]),
            employees[int(order["EmployeeID"])],
            dt.strftime("%b-%Y"),
        )
        expected_emp[key] += order_totals[oid]
    expected_prod: dict[tuple[int, str, str, str], Decimal] = defaultdict(
        lambda: Decimal(0)
    )
    for d in csv_data["OrderDetails"]:
        order = orders.get(int(d["OrderID"]))
        if order is None:
            continue
        dt = _parse_dt(order["OrderDate"])
        if dt is None or not (start <= dt <= end):
            continue
        qtr = (dt.month - 1) // 3 + 1
        key_p = (
            int(d["ProductID"]),
            products[int(d["ProductID"])],
            dt.strftime("%b-%Y"),
            f"{qtr}-{dt.year}",
        )
        expected_prod[key_p] += _dec(d["Quantity"]) * _dec(d["UnitPrice"])
    with Session(engine) as db:
        _, emp_rows = _run(db, "qryrpt_sales_by_employee")
        _, prod_rows = _run(db, "qryrpt_sales_by_product")
    actual_emp = {
        (int(r["employee_id"]), r["full_name_fnln"], r["month_year"]): _dec(
            r["order_total"]
        )
        for r in emp_rows
    }
    assert actual_emp == dict(expected_emp)
    actual_prod = {
        (
            int(r["product_id"]),
            r["product_name"],
            r["month_year"],
            r["quarter_year"],
        ): _dec(r["order_total"])
        for r in prod_rows
    }
    assert actual_prod == dict(expected_prod)
    assert {r["quarter_year"] for r in prod_rows} <= {"1-2026", "2-2026", "3-2026", "4-2026"}


def test_parameterized_queries_reject_invalid_params_and_bind_values(
    engine: Any,
) -> None:
    with Session(engine) as db:
        _, rows = queries.execute_saved_query_ext(
            db, "qry_invoice", limit=1000, params={"order_id": "1' OR '1'='1"}
        )[:2]
        assert len(rows) == 90  # invalid int ignored, no SQL injection
        _, report_rows = queries.execute_saved_query_ext(
            db,
            "qryrpt_sales_by_product",
            limit=1000,
            params={"start_date": "not-a-date", "end_date": ""},
        )[:2]
        assert len(report_rows) == 39


def test_eight_sql_semantic_traps_audited(engine: Any) -> None:
    traps_by_query = {
        slug: meta.get("detected_traps", [])
        for slug, meta in SAVED_QUERY_META.items()
    }
    expected_trapped = {
        "qry_customer_list": ["AMPERSAND_CONCAT"],
        "qry_orders_most_recent_customer": ["TOP_N_TIES", "FORM_PARAM_REF"],
        "qry_orders_most_recent_employee": ["TOP_N_TIES", "FORM_PARAM_REF"],
        "qry_orders_most_recent_modified_on": ["TOP_N_TIES"],
        "qry_orders_most_recent_order_date": ["TOP_N_TIES"],
        "qryrpt_sales_by_employee": ["FORM_PARAM_REF"],
        "qryrpt_sales_by_product": ["FORM_PARAM_REF"],
    }
    for slug, expected in expected_trapped.items():
        assert traps_by_query[slug] == expected
    for slug in ALL_SLUGS:
        if slug not in expected_trapped:
            assert traps_by_query[slug] == []
    assert not any("DATEDIFF_BOUNDARY" in t for ts in traps_by_query.values() for t in ts)
    assert not any("FIRST_LAST_AGG" in t for ts in traps_by_query.values() for t in ts)
    assert not any("CROSSTAB_PIVOT" in t for ts in traps_by_query.values() for t in ts)
    assert all(SAVED_QUERY_META[s]["kind"] == "select_query" for s in ALL_SLUGS)

    captured = _capture_sql(engine, "qry_orders_most_recent_order_date")
    joined = " ".join(captured).upper()
    assert "TOP " not in joined
    assert "DATEADD" not in joined
    assert "DATEDIFF" not in joined
    assert "PLAINTEXT" not in joined
    assert "FIRST(" not in joined and "LAST(" not in joined
    assert "TRANSFORM" not in joined and "DISTINCTROW" not in joined

    html_sql = " ".join(_capture_sql(engine, "qry_customer_list")).upper()
    assert "= ''" not in html_sql
    assert "<" not in html_sql  # no HTML literal; stripped in Python
    with Session(engine) as db:
        _, rows = _run(db, "qry_customer_list")
    assert all(r["plain_text_notes"] is not None for r in rows)


def _capture_sql(engine: Engine, slug: str) -> list[str]:
    captured: list[Select[Any]] = []

    def _listener(state: Any) -> None:
        if isinstance(state.statement, Select):
            captured.append(state.statement)

    event.listen(Session, "do_orm_execute", _listener)
    try:
        with Session(engine) as db:
            _run(db, slug)
    finally:
        event.remove(Session, "do_orm_execute", _listener)
    return [
        str(stmt.compile(dialect=engine.dialect, compile_kwargs={"literal_binds": True}))
        for stmt in captured
    ]


def test_explain_plan_all_30_queries_on_oracle_dev(engine: Any) -> None:
    """CI Gate #4: every Lane-1 query compiles and succeeds EXPLAIN PLAN on Oracle Dev."""
    assert len(ALL_SLUGS) == 30
    plan_checks = 0
    with Session(engine) as db:
        for idx, slug in enumerate(ALL_SLUGS):
            captured: list[Select[Any]] = []

            def _listener(
                state: Any, bucket: list[Select[Any]] = captured
            ) -> None:
                if isinstance(state.statement, Select):
                    bucket.append(state.statement)

            event.listen(Session, "do_orm_execute", _listener)
            try:
                queries.execute_saved_query_ext(
                    db, slug, limit=1000, params=QUERY_PARAMS.get(slug)
                )
            finally:
                event.remove(Session, "do_orm_execute", _listener)
            assert captured, f"{slug} executed no SQLAlchemy SELECT"
            for sub_idx, stmt in enumerate(captured):
                sql = str(
                    stmt.compile(
                        dialect=engine.dialect,
                        compile_kwargs={"literal_binds": True},
                    )
                )
                assert not re.search(
                    r"\b(PLAINTEXT|DATEDIFF|DATEADD)\s*\(", sql, re.IGNORECASE
                )
                sid = f"Q{idx:02d}_{sub_idx}"
                try:
                    db.execute(
                        text(f"EXPLAIN PLAN SET STATEMENT_ID = '{sid}' FOR {sql}")
                    )
                    plan_rows = db.execute(
                        text(
                            "SELECT COUNT(*) FROM PLAN_TABLE WHERE statement_id = :sid"
                        ),
                        {"sid": sid},
                    ).scalar_one()
                    assert int(plan_rows) > 0, f"empty plan for {slug}"
                    plan_checks += 1
                finally:
                    db.execute(
                        text("DELETE FROM PLAN_TABLE WHERE statement_id = :sid"),
                        {"sid": sid},
                    )
                    db.commit()
    assert plan_checks >= 30
