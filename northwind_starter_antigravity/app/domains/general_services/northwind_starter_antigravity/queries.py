"""Facade over deterministic queries_gen (place custom Stage 4a queries below CUSTOM_EXTENSIONS)."""

from .queries_gen import *  # noqa: I001

# === CUSTOM_EXTENSIONS ===

import datetime as dt
import html
import re
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _strip_html(value: Any) -> str | None:
    if value is None:
        return None
    cleaned = html.unescape(_HTML_TAG_RE.sub("", str(value)))
    return cleaned.strip()


def _parse_optional_int(raw: Any) -> int | None:
    if raw is None or str(raw).strip() == "":
        return None
    try:
        return int(str(raw).strip())
    except ValueError:
        return None


def _parse_optional_date(raw: Any) -> dt.date | None:
    if raw is None or str(raw).strip() == "":
        return None
    if isinstance(raw, dt.datetime):
        return raw.date()
    if isinstance(raw, dt.date):
        return raw
    s = str(raw).strip()
    for fmt in ("%Y-%m-%d", "%m/%d/%Y", "%Y-%m-%d %H:%M:%S"):
        try:
            return dt.datetime.strptime(s[:19], fmt).date()
        except ValueError:
            continue
    return None


def _is_sqlite(db: Session) -> bool:
    bind = db.get_bind()
    return bool(bind is not None and bind.dialect.name == "sqlite")


# Oracle / OceanBase Oracle-Mode portable SQL for all 30 saved queries (SPEC-03).
# Zero non-portable Oracle OS packages; strictly bound parameters; schema resolved via
# CURRENT_SCHEMA = ACCESS_NORTHWIND_STARTER_ANTIGRAVITY (or SQLite schema_translate_map).
_ORACLE_QUERY_SQL: dict[str, str] = {
    "qry_active_customers": """
        SELECT o.CUSTOMER_ID
        FROM ORDERS o
        WHERE o.STATUS_ID <> 1
        GROUP BY o.CUSTOMER_ID
        ORDER BY o.CUSTOMER_ID
    """,
    "qry_customer_list": """
        SELECT
            c.CUSTOMER_ID,
            c.CUSTOMER_NAME,
            c.ADDRESS,
            c.CITY,
            c.STATE,
            c.ZIP,
            c.BUSINESS_PHONE,
            c.PRIMARY_CONTACT_LAST_NAME,
            c.PRIMARY_CONTACT_FIRST_NAME,
            c.PRIMARY_CONTACT_JOB_TITLE,
            c.PRIMARY_CONTACT_EMAIL_ADDRESS,
            TRIM(NVL(c.PRIMARY_CONTACT_FIRST_NAME, '') || ' ' || NVL(c.PRIMARY_CONTACT_LAST_NAME, '')) AS PRIMARY_CONTACT,
            NVL(c.ADDRESS, '') || '  ' || NVL(c.CITY, '') || ', ' || NVL(c.STATE, '') || '  ' || NVL(c.ZIP, '') AS BUSINESS_ADDRESS,
            c.NOTES,
            c.WEBSITE,
            c.ADDED_BY,
            c.ADDED_ON,
            c.MODIFIED_BY,
            c.MODIFIED_ON,
            REGEXP_REPLACE(DBMS_LOB.SUBSTR(c.NOTES, 4000, 1), '<[^>]+>', '') AS PLAIN_TEXT_NOTES
        FROM CUSTOMERS c
        ORDER BY c.CUSTOMER_NAME
    """,
    "qry_customer_product_summary": """
        SELECT
            o.CUSTOMER_ID,
            p.PRODUCT_ID,
            p.PRODUCT_NAME,
            SUM(od.QUANTITY) AS QUANTITY,
            COUNT(o.ORDER_ID) AS ORDER_COUNT,
            MIN(TRUNC(o.ORDER_DATE)) AS FIRST_ORDERED,
            MAX(TRUNC(o.ORDER_DATE)) AS LAST_ORDERED
        FROM PRODUCTS p
        INNER JOIN ORDER_DETAILS od ON p.PRODUCT_ID = od.PRODUCT_ID
        INNER JOIN ORDERS o ON o.ORDER_ID = od.ORDER_ID
        GROUP BY o.CUSTOMER_ID, p.PRODUCT_ID, p.PRODUCT_NAME
        ORDER BY o.CUSTOMER_ID, p.PRODUCT_NAME
    """,
    "qry_distinct_products_this_week": """
        SELECT DISTINCT o.ORDER_ID
        FROM ORDERS o
        LEFT JOIN ORDER_DETAILS od ON o.ORDER_ID = od.ORDER_ID
        WHERE TRUNC(o.ORDER_DATE + 1, 'IW') - 1 = TRUNC(CURRENT_DATE + 1, 'IW') - 1
        ORDER BY o.ORDER_ID
    """,
    "qry_employee_details": """
        SELECT
            e.EMPLOYEE_ID, e.FIRST_NAME, e.LAST_NAME, e.FULL_NAME_FNLN, e.FULL_NAME_LNFN,
            e.EMAIL_ADDRESS, e.JOB_TITLE, e.PRIMARY_PHONE, e.SECONDARY_PHONE, e.TITLE,
            e.NOTES, e.WINDOWS_USER_NAME, e.ADDED_BY, e.ADDED_ON, e.MODIFIED_BY, e.MODIFIED_ON
        FROM EMPLOYEES e
        ORDER BY e.FULL_NAME_LNFN
    """,
    "qry_employee_list": """
        SELECT
            e.EMPLOYEE_ID, e.LAST_NAME, e.FIRST_NAME, e.FULL_NAME_FNLN,
            e.EMAIL_ADDRESS, e.JOB_TITLE, e.PRIMARY_PHONE, e.TITLE
        FROM EMPLOYEES e
        ORDER BY e.FULL_NAME_FNLN
    """,
    "qry_employee_login": """
        SELECT
            e.EMPLOYEE_ID, e.FIRST_NAME, e.LAST_NAME, e.EMAIL_ADDRESS,
            e.JOB_TITLE, e.WINDOWS_USER_NAME, e.FULL_NAME_LNFN, e.FULL_NAME_FNLN
        FROM EMPLOYEES e
        ORDER BY e.FULL_NAME_FNLN
    """,
    "qry_invoice": """
        SELECT
            c.CUSTOMER_NAME,
            c.ADDRESS,
            c.CITY,
            c.STATE,
            c.ZIP,
            o.ORDER_ID,
            o.EMPLOYEE_ID,
            o.CUSTOMER_ID,
            o.ORDER_DATE,
            o.SHIPPED_DATE,
            o.PAID_DATE,
            o.NOTES,
            o.STATUS_ID,
            o.ADDED_BY,
            o.ADDED_ON,
            o.MODIFIED_BY,
            o.MODIFIED_ON,
            e.FULL_NAME_FNLN AS SALES_PERSON,
            od.PRODUCT_ID,
            od.QUANTITY,
            od.UNIT_PRICE,
            (od.QUANTITY * od.UNIT_PRICE) AS EXTENDED_PRICE,
            p.PRODUCT_CODE,
            p.PRODUCT_NAME
        FROM ORDERS o
        INNER JOIN CUSTOMERS c ON c.CUSTOMER_ID = o.CUSTOMER_ID
        INNER JOIN EMPLOYEES e ON e.EMPLOYEE_ID = o.EMPLOYEE_ID
        INNER JOIN ORDER_DETAILS od ON od.ORDER_ID = o.ORDER_ID
        INNER JOIN PRODUCTS p ON p.PRODUCT_ID = od.PRODUCT_ID
        WHERE (:order_id IS NULL OR o.ORDER_ID = :order_id)
        ORDER BY o.ORDER_ID, od.ORDER_DETAIL_ID
    """,
    "qry_order": """
        SELECT
            o.ORDER_ID, o.EMPLOYEE_ID, o.CUSTOMER_ID, o.ORDER_DATE, o.SHIPPED_DATE,
            o.PAID_DATE, o.NOTES, o.STATUS_ID, o.ADDED_BY, o.ADDED_ON, o.MODIFIED_BY, o.MODIFIED_ON,
            os.STATUS_NAME
        FROM ORDER_STATUS os
        INNER JOIN ORDERS o ON os.STATUS_ID = o.STATUS_ID
        ORDER BY o.ORDER_ID
    """,
    "qry_order_details": """
        SELECT
            od.ORDER_DETAIL_ID, od.ORDER_ID, od.PRODUCT_ID, od.QUANTITY, od.UNIT_PRICE,
            (od.QUANTITY * od.UNIT_PRICE) AS EXTENDED_PRICE,
            od.ADDED_BY, od.ADDED_ON, od.MODIFIED_BY, od.MODIFIED_ON
        FROM ORDER_DETAILS od
        ORDER BY od.ORDER_DETAIL_ID
    """,
    "qry_order_total": """
        SELECT
            od.ORDER_ID,
            SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL
        FROM ORDER_DETAILS od
        GROUP BY od.ORDER_ID
        ORDER BY od.ORDER_ID
    """,
    "qry_orders": """
        WITH order_totals AS (
            SELECT od.ORDER_ID, SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL
            FROM ORDER_DETAILS od
            GROUP BY od.ORDER_ID
        )
        SELECT
            o.ORDER_ID, o.EMPLOYEE_ID, o.CUSTOMER_ID, o.ORDER_DATE, o.SHIPPED_DATE,
            o.PAID_DATE, o.NOTES, o.STATUS_ID, o.ADDED_BY, o.ADDED_ON, o.MODIFIED_BY, o.MODIFIED_ON,
            e.FULL_NAME_FNLN,
            c.CUSTOMER_NAME,
            os.STATUS_NAME,
            NVL(ot.ORDER_TOTAL, 0) AS ORDER_TOTAL,
            REGEXP_REPLACE(DBMS_LOB.SUBSTR(o.NOTES, 4000, 1), '<[^>]+>', '') AS PLAIN_TEXT_NOTES
        FROM ORDERS o
        INNER JOIN ORDER_STATUS os ON os.STATUS_ID = o.STATUS_ID
        INNER JOIN CUSTOMERS c ON c.CUSTOMER_ID = o.CUSTOMER_ID
        INNER JOIN EMPLOYEES e ON e.EMPLOYEE_ID = o.EMPLOYEE_ID
        LEFT JOIN order_totals ot ON ot.ORDER_ID = o.ORDER_ID
        ORDER BY o.ORDER_ID DESC
    """,
    "qry_orders_most_recent_customer": """
        WITH order_totals AS (
            SELECT od.ORDER_ID, SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL
            FROM ORDER_DETAILS od
            GROUP BY od.ORDER_ID
        )
        SELECT
            o.ORDER_ID, o.EMPLOYEE_ID, o.CUSTOMER_ID, o.ORDER_DATE, o.SHIPPED_DATE,
            o.PAID_DATE, o.NOTES, o.STATUS_ID, o.ADDED_BY, o.ADDED_ON, o.MODIFIED_BY, o.MODIFIED_ON,
            e.FULL_NAME_FNLN,
            c.CUSTOMER_NAME,
            os.STATUS_NAME,
            NVL(ot.ORDER_TOTAL, 0) AS ORDER_TOTAL
        FROM ORDERS o
        INNER JOIN ORDER_STATUS os ON os.STATUS_ID = o.STATUS_ID
        INNER JOIN CUSTOMERS c ON c.CUSTOMER_ID = o.CUSTOMER_ID
        INNER JOIN EMPLOYEES e ON e.EMPLOYEE_ID = o.EMPLOYEE_ID
        LEFT JOIN order_totals ot ON ot.ORDER_ID = o.ORDER_ID
        WHERE (:customer_id IS NULL OR o.CUSTOMER_ID = :customer_id)
        ORDER BY o.ORDER_DATE DESC
        FETCH FIRST 20 ROWS WITH TIES
    """,
    "qry_orders_most_recent_employee": """
        WITH order_totals AS (
            SELECT od.ORDER_ID, SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL
            FROM ORDER_DETAILS od
            GROUP BY od.ORDER_ID
        )
        SELECT
            o.ORDER_ID, o.EMPLOYEE_ID, o.CUSTOMER_ID, o.ORDER_DATE, o.SHIPPED_DATE,
            o.PAID_DATE, o.NOTES, o.STATUS_ID, o.ADDED_BY, o.ADDED_ON, o.MODIFIED_BY, o.MODIFIED_ON,
            e.FULL_NAME_FNLN,
            c.CUSTOMER_NAME,
            os.STATUS_NAME,
            NVL(ot.ORDER_TOTAL, 0) AS ORDER_TOTAL
        FROM ORDERS o
        INNER JOIN ORDER_STATUS os ON os.STATUS_ID = o.STATUS_ID
        INNER JOIN CUSTOMERS c ON c.CUSTOMER_ID = o.CUSTOMER_ID
        INNER JOIN EMPLOYEES e ON e.EMPLOYEE_ID = o.EMPLOYEE_ID
        LEFT JOIN order_totals ot ON ot.ORDER_ID = o.ORDER_ID
        WHERE (:employee_id IS NULL OR o.EMPLOYEE_ID = :employee_id)
        ORDER BY o.ORDER_DATE DESC
        FETCH FIRST 20 ROWS WITH TIES
    """,
    "qry_orders_most_recent_modified_on": """
        WITH order_totals AS (
            SELECT od.ORDER_ID, SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL
            FROM ORDER_DETAILS od
            GROUP BY od.ORDER_ID
        )
        SELECT
            o.ORDER_ID, o.EMPLOYEE_ID, o.CUSTOMER_ID, o.ORDER_DATE, o.SHIPPED_DATE,
            o.PAID_DATE, o.NOTES, o.STATUS_ID, o.ADDED_BY, o.ADDED_ON, o.MODIFIED_BY, o.MODIFIED_ON,
            e.FULL_NAME_FNLN,
            c.CUSTOMER_NAME,
            os.STATUS_NAME,
            NVL(ot.ORDER_TOTAL, 0) AS ORDER_TOTAL
        FROM ORDERS o
        INNER JOIN ORDER_STATUS os ON os.STATUS_ID = o.STATUS_ID
        INNER JOIN CUSTOMERS c ON c.CUSTOMER_ID = o.CUSTOMER_ID
        INNER JOIN EMPLOYEES e ON e.EMPLOYEE_ID = o.EMPLOYEE_ID
        LEFT JOIN order_totals ot ON ot.ORDER_ID = o.ORDER_ID
        ORDER BY o.MODIFIED_ON DESC NULLS LAST
        FETCH FIRST 20 ROWS WITH TIES
    """,
    "qry_orders_most_recent_order_date": """
        WITH order_totals AS (
            SELECT od.ORDER_ID, SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL
            FROM ORDER_DETAILS od
            GROUP BY od.ORDER_ID
        )
        SELECT
            o.ORDER_ID, o.EMPLOYEE_ID, o.CUSTOMER_ID, o.ORDER_DATE, o.SHIPPED_DATE,
            o.PAID_DATE, o.NOTES, o.STATUS_ID, o.ADDED_BY, o.ADDED_ON, o.MODIFIED_BY, o.MODIFIED_ON,
            e.FULL_NAME_FNLN,
            c.CUSTOMER_NAME,
            os.STATUS_NAME,
            NVL(ot.ORDER_TOTAL, 0) AS ORDER_TOTAL
        FROM ORDERS o
        INNER JOIN ORDER_STATUS os ON os.STATUS_ID = o.STATUS_ID
        INNER JOIN CUSTOMERS c ON c.CUSTOMER_ID = o.CUSTOMER_ID
        INNER JOIN EMPLOYEES e ON e.EMPLOYEE_ID = o.EMPLOYEE_ID
        LEFT JOIN order_totals ot ON ot.ORDER_ID = o.ORDER_ID
        ORDER BY o.ORDER_DATE DESC
        FETCH FIRST 20 ROWS WITH TIES
    """,
    "qry_product_detail": """
        SELECT
            p.PRODUCT_ID, p.PRODUCT_CODE, p.PRODUCT_NAME, p.PRODUCT_DESCRIPTION,
            p.UNIT_PRICE, p.ADDED_BY, p.ADDED_ON, p.MODIFIED_BY, p.MODIFIED_ON
        FROM PRODUCTS p
        ORDER BY p.PRODUCT_CODE
    """,
    "qry_product_orders": """
        SELECT
            od.ORDER_ID,
            od.PRODUCT_ID,
            o.ORDER_DATE,
            od.QUANTITY,
            od.UNIT_PRICE,
            (od.QUANTITY * od.UNIT_PRICE) AS EXTENDED_PRICE
        FROM PRODUCTS p
        INNER JOIN ORDER_DETAILS od ON p.PRODUCT_ID = od.PRODUCT_ID
        INNER JOIN ORDERS o ON o.ORDER_ID = od.ORDER_ID
        ORDER BY o.ORDER_DATE DESC, od.ORDER_ID DESC
    """,
    "qry_products": """
        WITH this_week AS (
            SELECT DISTINCT o.ORDER_ID
            FROM ORDERS o
            WHERE TRUNC(o.ORDER_DATE + 1, 'IW') - 1 = TRUNC(CURRENT_DATE + 1, 'IW') - 1
        ),
        prod_counts AS (
            SELECT
                od.PRODUCT_ID,
                COUNT(od.QUANTITY) AS QTY_SOLD,
                COUNT(tw.ORDER_ID) AS SOLD_THIS_WEEK
            FROM ORDER_DETAILS od
            LEFT JOIN this_week tw ON od.ORDER_ID = tw.ORDER_ID
            GROUP BY od.PRODUCT_ID
        )
        SELECT
            p.PRODUCT_ID,
            p.PRODUCT_CODE,
            p.PRODUCT_NAME,
            p.PRODUCT_DESCRIPTION,
            p.UNIT_PRICE,
            NVL(pc.QTY_SOLD, 0) AS QTY_SOLD,
            NVL(pc.SOLD_THIS_WEEK, 0) AS SOLD_THIS_WEEK
        FROM PRODUCTS p
        LEFT JOIN prod_counts pc ON p.PRODUCT_ID = pc.PRODUCT_ID
        ORDER BY p.PRODUCT_CODE
    """,
    "qry_sales_sales_rep": """
        SELECT
            SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL,
            e.FULL_NAME_FNLN
        FROM EMPLOYEES e
        INNER JOIN ORDERS o ON e.EMPLOYEE_ID = o.EMPLOYEE_ID
        INNER JOIN ORDER_DETAILS od ON o.ORDER_ID = od.ORDER_ID
        WHERE EXTRACT(YEAR FROM o.ORDER_DATE) = EXTRACT(YEAR FROM CURRENT_DATE)
        GROUP BY e.FULL_NAME_FNLN
        ORDER BY ORDER_TOTAL DESC
    """,
    "qry_sales_ytd": """
        SELECT
            NVL(SUM(od.QUANTITY * od.UNIT_PRICE), 0) AS ORDER_TOTAL
        FROM ORDERS o
        INNER JOIN ORDER_DETAILS od ON o.ORDER_ID = od.ORDER_ID
        WHERE EXTRACT(YEAR FROM o.ORDER_DATE) = EXTRACT(YEAR FROM CURRENT_DATE)
    """,
    "qry_system_settings": """
        SELECT s.SETTING_ID, s.SETTING_NAME, s.SETTING_VALUE, s.NOTES
        FROM SYSTEM_SETTINGS s
        ORDER BY s.SETTING_NAME
    """,
    "qrycbo_customers": """
        SELECT c.CUSTOMER_ID, c.CUSTOMER_NAME
        FROM CUSTOMERS c
        ORDER BY c.CUSTOMER_NAME
    """,
    "qrycbo_employees": """
        SELECT e.EMPLOYEE_ID, e.FULL_NAME_FNLN, e.WINDOWS_USER_NAME
        FROM EMPLOYEES e
        ORDER BY e.FIRST_NAME, e.LAST_NAME
    """,
    "qrycbo_order_status": """
        SELECT os.STATUS_ID, os.STATUS_NAME
        FROM ORDER_STATUS os
        ORDER BY os.SORT_ORDER
    """,
    "qrycbo_products": """
        SELECT p.PRODUCT_ID, p.PRODUCT_NAME, p.UNIT_PRICE
        FROM PRODUCTS p
        ORDER BY p.PRODUCT_NAME
    """,
    "qryrpt_employee_email_list": """
        SELECT
            e.EMPLOYEE_ID,
            e.FULL_NAME_FNLN,
            e.EMAIL_ADDRESS
        FROM EMPLOYEES e
        ORDER BY e.FULL_NAME_LNFN
    """,
    "qryrpt_employee_phone_list": """
        SELECT
            e.EMPLOYEE_ID,
            e.FULL_NAME_FNLN,
            e.PRIMARY_PHONE,
            e.SECONDARY_PHONE
        FROM EMPLOYEES e
        ORDER BY e.FULL_NAME_LNFN
    """,
    "qryrpt_sales_by_employee": """
        WITH order_totals AS (
            SELECT od.ORDER_ID, SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL
            FROM ORDER_DETAILS od
            GROUP BY od.ORDER_ID
        )
        SELECT
            o.EMPLOYEE_ID,
            SUM(ot.ORDER_TOTAL) AS ORDER_TOTAL,
            e.FULL_NAME_FNLN,
            TO_CHAR(o.ORDER_DATE, 'Mon-YYYY') AS MONTH_YEAR,
            TO_CHAR(o.ORDER_DATE, 'YYYY-MM') AS MONTH_YEAR_SORT
        FROM EMPLOYEES e
        INNER JOIN ORDERS o ON e.EMPLOYEE_ID = o.EMPLOYEE_ID
        INNER JOIN order_totals ot ON ot.ORDER_ID = o.ORDER_ID
        WHERE (:start_date IS NULL OR o.ORDER_DATE >= :start_date)
          AND (:end_date_excl IS NULL OR o.ORDER_DATE <= :end_date_excl)
        GROUP BY
            o.EMPLOYEE_ID,
            e.FULL_NAME_FNLN,
            TO_CHAR(o.ORDER_DATE, 'Mon-YYYY'),
            TO_CHAR(o.ORDER_DATE, 'YYYY-MM')
        ORDER BY MONTH_YEAR_SORT, e.FULL_NAME_FNLN
    """,
    "qryrpt_sales_by_product": """
        SELECT
            p.PRODUCT_NAME,
            p.PRODUCT_ID,
            SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL,
            TO_CHAR(o.ORDER_DATE, 'Mon-YYYY') AS MONTH_YEAR,
            TO_CHAR(o.ORDER_DATE, 'YYYY-MM') AS MONTH_YEAR_SORT,
            TO_CHAR(o.ORDER_DATE, 'Q-YYYY') AS QUARTER_YEAR
        FROM PRODUCTS p
        INNER JOIN ORDER_DETAILS od ON p.PRODUCT_ID = od.PRODUCT_ID
        INNER JOIN ORDERS o ON o.ORDER_ID = od.ORDER_ID
        WHERE (:start_date IS NULL OR o.ORDER_DATE >= :start_date)
          AND (:end_date_excl IS NULL OR o.ORDER_DATE <= :end_date_excl)
        GROUP BY
            p.PRODUCT_NAME,
            p.PRODUCT_ID,
            TO_CHAR(o.ORDER_DATE, 'Mon-YYYY'),
            TO_CHAR(o.ORDER_DATE, 'YYYY-MM'),
            TO_CHAR(o.ORDER_DATE, 'Q-YYYY')
        ORDER BY MONTH_YEAR_SORT, p.PRODUCT_NAME
    """,
}

# SQLite-compatible equivalents for fast in-memory pytest runs (Oracle SQL is always used on Oracle/OceanBase).
_SQLITE_QUERY_SQL: dict[str, str] = {
    "qry_customer_list": """
        SELECT
            c.CUSTOMER_ID, c.CUSTOMER_NAME, c.ADDRESS, c.CITY, c.STATE, c.ZIP,
            c.BUSINESS_PHONE, c.PRIMARY_CONTACT_LAST_NAME, c.PRIMARY_CONTACT_FIRST_NAME,
            c.PRIMARY_CONTACT_JOB_TITLE, c.PRIMARY_CONTACT_EMAIL_ADDRESS,
            TRIM(COALESCE(c.PRIMARY_CONTACT_FIRST_NAME, '') || ' ' || COALESCE(c.PRIMARY_CONTACT_LAST_NAME, '')) AS PRIMARY_CONTACT,
            COALESCE(c.ADDRESS, '') || '  ' || COALESCE(c.CITY, '') || ', ' || COALESCE(c.STATE, '') || '  ' || COALESCE(c.ZIP, '') AS BUSINESS_ADDRESS,
            c.NOTES, c.WEBSITE, c.ADDED_BY, c.ADDED_ON, c.MODIFIED_BY, c.MODIFIED_ON,
            c.NOTES AS PLAIN_TEXT_NOTES
        FROM CUSTOMERS c
        ORDER BY c.CUSTOMER_NAME
    """,
    "qry_customer_product_summary": """
        SELECT
            o.CUSTOMER_ID, p.PRODUCT_ID, p.PRODUCT_NAME,
            SUM(od.QUANTITY) AS QUANTITY,
            COUNT(o.ORDER_ID) AS ORDER_COUNT,
            MIN(DATE(o.ORDER_DATE)) AS FIRST_ORDERED,
            MAX(DATE(o.ORDER_DATE)) AS LAST_ORDERED
        FROM PRODUCTS p
        INNER JOIN ORDER_DETAILS od ON p.PRODUCT_ID = od.PRODUCT_ID
        INNER JOIN ORDERS o ON o.ORDER_ID = od.ORDER_ID
        GROUP BY o.CUSTOMER_ID, p.PRODUCT_ID, p.PRODUCT_NAME
        ORDER BY o.CUSTOMER_ID, p.PRODUCT_NAME
    """,
    "qry_distinct_products_this_week": """
        SELECT DISTINCT o.ORDER_ID
        FROM ORDERS o
        LEFT JOIN ORDER_DETAILS od ON o.ORDER_ID = od.ORDER_ID
        WHERE strftime('%Y', o.ORDER_DATE) = strftime('%Y', 'now')
          AND strftime('%W', o.ORDER_DATE) = strftime('%W', 'now')
        ORDER BY o.ORDER_ID
    """,
    "qry_orders": """
        WITH order_totals AS (
            SELECT od.ORDER_ID, SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL
            FROM ORDER_DETAILS od
            GROUP BY od.ORDER_ID
        )
        SELECT
            o.ORDER_ID, o.EMPLOYEE_ID, o.CUSTOMER_ID, o.ORDER_DATE, o.SHIPPED_DATE,
            o.PAID_DATE, o.NOTES, o.STATUS_ID, o.ADDED_BY, o.ADDED_ON, o.MODIFIED_BY, o.MODIFIED_ON,
            e.FULL_NAME_FNLN, c.CUSTOMER_NAME, os.STATUS_NAME,
            COALESCE(ot.ORDER_TOTAL, 0) AS ORDER_TOTAL,
            o.NOTES AS PLAIN_TEXT_NOTES
        FROM ORDERS o
        INNER JOIN ORDER_STATUS os ON os.STATUS_ID = o.STATUS_ID
        INNER JOIN CUSTOMERS c ON c.CUSTOMER_ID = o.CUSTOMER_ID
        INNER JOIN EMPLOYEES e ON e.EMPLOYEE_ID = o.EMPLOYEE_ID
        LEFT JOIN order_totals ot ON ot.ORDER_ID = o.ORDER_ID
        ORDER BY o.ORDER_ID DESC
    """,
    "qry_orders_most_recent_customer": """
        WITH order_totals AS (
            SELECT od.ORDER_ID, SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL
            FROM ORDER_DETAILS od
            GROUP BY od.ORDER_ID
        )
        SELECT
            o.ORDER_ID, o.EMPLOYEE_ID, o.CUSTOMER_ID, o.ORDER_DATE, o.SHIPPED_DATE,
            o.PAID_DATE, o.NOTES, o.STATUS_ID, o.ADDED_BY, o.ADDED_ON, o.MODIFIED_BY, o.MODIFIED_ON,
            e.FULL_NAME_FNLN, c.CUSTOMER_NAME, os.STATUS_NAME,
            COALESCE(ot.ORDER_TOTAL, 0) AS ORDER_TOTAL
        FROM ORDERS o
        INNER JOIN ORDER_STATUS os ON os.STATUS_ID = o.STATUS_ID
        INNER JOIN CUSTOMERS c ON c.CUSTOMER_ID = o.CUSTOMER_ID
        INNER JOIN EMPLOYEES e ON e.EMPLOYEE_ID = o.EMPLOYEE_ID
        LEFT JOIN order_totals ot ON ot.ORDER_ID = o.ORDER_ID
        WHERE (:customer_id IS NULL OR o.CUSTOMER_ID = :customer_id)
        ORDER BY o.ORDER_DATE DESC
        LIMIT 20
    """,
    "qry_orders_most_recent_employee": """
        WITH order_totals AS (
            SELECT od.ORDER_ID, SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL
            FROM ORDER_DETAILS od
            GROUP BY od.ORDER_ID
        )
        SELECT
            o.ORDER_ID, o.EMPLOYEE_ID, o.CUSTOMER_ID, o.ORDER_DATE, o.SHIPPED_DATE,
            o.PAID_DATE, o.NOTES, o.STATUS_ID, o.ADDED_BY, o.ADDED_ON, o.MODIFIED_BY, o.MODIFIED_ON,
            e.FULL_NAME_FNLN, c.CUSTOMER_NAME, os.STATUS_NAME,
            COALESCE(ot.ORDER_TOTAL, 0) AS ORDER_TOTAL
        FROM ORDERS o
        INNER JOIN ORDER_STATUS os ON os.STATUS_ID = o.STATUS_ID
        INNER JOIN CUSTOMERS c ON c.CUSTOMER_ID = o.CUSTOMER_ID
        INNER JOIN EMPLOYEES e ON e.EMPLOYEE_ID = o.EMPLOYEE_ID
        LEFT JOIN order_totals ot ON ot.ORDER_ID = o.ORDER_ID
        WHERE (:employee_id IS NULL OR o.EMPLOYEE_ID = :employee_id)
        ORDER BY o.ORDER_DATE DESC
        LIMIT 20
    """,
    "qry_orders_most_recent_modified_on": """
        WITH order_totals AS (
            SELECT od.ORDER_ID, SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL
            FROM ORDER_DETAILS od
            GROUP BY od.ORDER_ID
        )
        SELECT
            o.ORDER_ID, o.EMPLOYEE_ID, o.CUSTOMER_ID, o.ORDER_DATE, o.SHIPPED_DATE,
            o.PAID_DATE, o.NOTES, o.STATUS_ID, o.ADDED_BY, o.ADDED_ON, o.MODIFIED_BY, o.MODIFIED_ON,
            e.FULL_NAME_FNLN, c.CUSTOMER_NAME, os.STATUS_NAME,
            COALESCE(ot.ORDER_TOTAL, 0) AS ORDER_TOTAL
        FROM ORDERS o
        INNER JOIN ORDER_STATUS os ON os.STATUS_ID = o.STATUS_ID
        INNER JOIN CUSTOMERS c ON c.CUSTOMER_ID = o.CUSTOMER_ID
        INNER JOIN EMPLOYEES e ON e.EMPLOYEE_ID = o.EMPLOYEE_ID
        LEFT JOIN order_totals ot ON ot.ORDER_ID = o.ORDER_ID
        ORDER BY o.MODIFIED_ON DESC
        LIMIT 20
    """,
    "qry_orders_most_recent_order_date": """
        WITH order_totals AS (
            SELECT od.ORDER_ID, SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL
            FROM ORDER_DETAILS od
            GROUP BY od.ORDER_ID
        )
        SELECT
            o.ORDER_ID, o.EMPLOYEE_ID, o.CUSTOMER_ID, o.ORDER_DATE, o.SHIPPED_DATE,
            o.PAID_DATE, o.NOTES, o.STATUS_ID, o.ADDED_BY, o.ADDED_ON, o.MODIFIED_BY, o.MODIFIED_ON,
            e.FULL_NAME_FNLN, c.CUSTOMER_NAME, os.STATUS_NAME,
            COALESCE(ot.ORDER_TOTAL, 0) AS ORDER_TOTAL
        FROM ORDERS o
        INNER JOIN ORDER_STATUS os ON os.STATUS_ID = o.STATUS_ID
        INNER JOIN CUSTOMERS c ON c.CUSTOMER_ID = o.CUSTOMER_ID
        INNER JOIN EMPLOYEES e ON e.EMPLOYEE_ID = o.EMPLOYEE_ID
        LEFT JOIN order_totals ot ON ot.ORDER_ID = o.ORDER_ID
        ORDER BY o.ORDER_DATE DESC
        LIMIT 20
    """,
    "qry_products": """
        WITH this_week AS (
            SELECT DISTINCT o.ORDER_ID
            FROM ORDERS o
            WHERE strftime('%Y', o.ORDER_DATE) = strftime('%Y', 'now')
              AND strftime('%W', o.ORDER_DATE) = strftime('%W', 'now')
        )
        SELECT
            p.PRODUCT_ID, p.PRODUCT_CODE, p.PRODUCT_NAME, p.PRODUCT_DESCRIPTION, p.UNIT_PRICE,
            COUNT(od.QUANTITY) AS QTY_SOLD,
            COUNT(tw.ORDER_ID) AS SOLD_THIS_WEEK
        FROM PRODUCTS p
        LEFT JOIN ORDER_DETAILS od ON p.PRODUCT_ID = od.PRODUCT_ID
        LEFT JOIN this_week tw ON od.ORDER_ID = tw.ORDER_ID
        GROUP BY p.PRODUCT_ID, p.PRODUCT_CODE, p.PRODUCT_NAME, p.PRODUCT_DESCRIPTION, p.UNIT_PRICE
        ORDER BY p.PRODUCT_CODE
    """,
    "qry_sales_sales_rep": """
        SELECT SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL, e.FULL_NAME_FNLN
        FROM EMPLOYEES e
        INNER JOIN ORDERS o ON e.EMPLOYEE_ID = o.EMPLOYEE_ID
        INNER JOIN ORDER_DETAILS od ON o.ORDER_ID = od.ORDER_ID
        WHERE strftime('%Y', o.ORDER_DATE) = strftime('%Y', 'now')
        GROUP BY e.FULL_NAME_FNLN
        ORDER BY ORDER_TOTAL DESC
    """,
    "qry_sales_ytd": """
        SELECT COALESCE(SUM(od.QUANTITY * od.UNIT_PRICE), 0) AS ORDER_TOTAL
        FROM ORDERS o
        INNER JOIN ORDER_DETAILS od ON o.ORDER_ID = od.ORDER_ID
        WHERE strftime('%Y', o.ORDER_DATE) = strftime('%Y', 'now')
    """,
    "qryrpt_sales_by_employee": """
        WITH order_totals AS (
            SELECT od.ORDER_ID, SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL
            FROM ORDER_DETAILS od
            GROUP BY od.ORDER_ID
        )
        SELECT
            o.EMPLOYEE_ID,
            SUM(ot.ORDER_TOTAL) AS ORDER_TOTAL,
            e.FULL_NAME_FNLN,
            strftime('%Y-%m', o.ORDER_DATE) AS MONTH_YEAR,
            strftime('%Y-%m', o.ORDER_DATE) AS MONTH_YEAR_SORT
        FROM EMPLOYEES e
        INNER JOIN ORDERS o ON e.EMPLOYEE_ID = o.EMPLOYEE_ID
        INNER JOIN order_totals ot ON ot.ORDER_ID = o.ORDER_ID
        WHERE (:start_date IS NULL OR DATE(o.ORDER_DATE) >= DATE(:start_date))
          AND (:end_date_excl IS NULL OR DATE(o.ORDER_DATE) <= DATE(:end_date_excl))
        GROUP BY o.EMPLOYEE_ID, e.FULL_NAME_FNLN, strftime('%Y-%m', o.ORDER_DATE)
        ORDER BY MONTH_YEAR_SORT, e.FULL_NAME_FNLN
    """,
    "qryrpt_sales_by_product": """
        SELECT
            p.PRODUCT_NAME,
            p.PRODUCT_ID,
            SUM(od.QUANTITY * od.UNIT_PRICE) AS ORDER_TOTAL,
            strftime('%Y-%m', o.ORDER_DATE) AS MONTH_YEAR,
            strftime('%Y-%m', o.ORDER_DATE) AS MONTH_YEAR_SORT,
            CAST(((CAST(strftime('%m', o.ORDER_DATE) AS INTEGER) - 1) / 3 + 1) AS TEXT) || '-' || strftime('%Y', o.ORDER_DATE) AS QUARTER_YEAR
        FROM PRODUCTS p
        INNER JOIN ORDER_DETAILS od ON p.PRODUCT_ID = od.PRODUCT_ID
        INNER JOIN ORDERS o ON o.ORDER_ID = od.ORDER_ID
        WHERE (:start_date IS NULL OR DATE(o.ORDER_DATE) >= DATE(:start_date))
          AND (:end_date_excl IS NULL OR DATE(o.ORDER_DATE) <= DATE(:end_date_excl))
        GROUP BY p.PRODUCT_NAME, p.PRODUCT_ID, strftime('%Y-%m', o.ORDER_DATE), QUARTER_YEAR
        ORDER BY MONTH_YEAR_SORT, p.PRODUCT_NAME
    """,
}


def get_query_sql(query_slug: str, *, sqlite: bool = False) -> str | None:
    """Return the dialect-appropriate parameterized SQL statement for a saved query."""
    if sqlite and query_slug in _SQLITE_QUERY_SQL:
        return _SQLITE_QUERY_SQL[query_slug]
    return _ORACLE_QUERY_SQL.get(query_slug)


def build_query_bind_params(query_slug: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    """Build strictly typed bind parameters for parameterized saved queries."""
    raw = params or {}
    if query_slug == "qry_invoice":
        return {"order_id": _parse_optional_int(raw.get("order_id") or raw.get("OrderID"))}
    if query_slug == "qry_orders_most_recent_customer":
        return {"customer_id": _parse_optional_int(raw.get("customer_id") or raw.get("CustomerID"))}
    if query_slug == "qry_orders_most_recent_employee":
        return {"employee_id": _parse_optional_int(raw.get("employee_id") or raw.get("EmployeeID"))}
    if query_slug in ("qryrpt_sales_by_employee", "qryrpt_sales_by_product"):
        start_d = _parse_optional_date(raw.get("start_date") or raw.get("txtStartDate"))
        end_d = _parse_optional_date(raw.get("end_date") or raw.get("txtEndDate"))
        # Mirror Access DateAdd("d", 1, txtEndDate) inclusive boundary
        end_excl = (end_d + dt.timedelta(days=1)) if end_d is not None else None
        return {"start_date": start_d, "end_date_excl": end_excl}
    return {}


def execute_saved_query_ext(
    db: Session,
    query_slug: str,
    *,
    limit: int = 500,
    params: dict[str, Any] | None = None,
) -> tuple[list[str], list[dict[str, Any]], str | None]:
    """Execute any of the 30 migrated saved queries with verified Oracle/OceanBase SQL."""
    sqlite = _is_sqlite(db)
    sql = get_query_sql(query_slug, sqlite=sqlite)
    if sql is None:
        return execute_saved_query(db, query_slug, limit=limit)
    bind_params = build_query_bind_params(query_slug, params)
    try:
        res = db.execute(text(sql), bind_params)
        cols = [str(k).lower() for k in list(res.keys())]
        rows: list[dict[str, Any]] = []
        for raw_row in res.fetchmany(limit):
            row = {cols[i]: raw_row[i] for i in range(len(cols))}
            if sqlite and "plain_text_notes" in row and row["plain_text_notes"] is not None:
                row["plain_text_notes"] = _strip_html(row["plain_text_notes"])
            rows.append(row)
        return cols, rows, None
    except SQLAlchemyError as exc:
        return [], [], f"SQL execution error for {query_slug}: {exc}"
