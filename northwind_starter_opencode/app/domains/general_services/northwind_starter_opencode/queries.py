"""Facade over deterministic queries_gen (all 30 Northwind legacy queries below CUSTOM_EXTENSIONS)."""

from __future__ import annotations

import html as html_lib
import os
import re
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import models, queries_gen
from .queries_gen import *

# === CUSTOM_EXTENSIONS ===

_HTML_TAG_RE = re.compile(r"<[^>]+>")


def strip_plain_text(raw: Any) -> str:
    """Port of MS Access PlainText() UDF: strip HTML tags and unescape entities."""
    if raw is None:
        return ""
    s = str(raw)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>", " ", s)
    s = _HTML_TAG_RE.sub("", s)
    return re.sub(r"\s+", " ", html_lib.unescape(s)).strip()


def _parse_date_param(raw: Any) -> datetime | None:
    if raw is None or str(raw).strip() == "":
        return None
    if isinstance(raw, datetime):
        return raw.replace(tzinfo=None)
    if isinstance(raw, date):
        return datetime(raw.year, raw.month, raw.day)
    s = str(raw).strip()
    try:
        return datetime.fromisoformat(s[:10])
    except ValueError:
        return None


def _parse_int_param(raw: Any) -> int | None:
    if raw is None or str(raw).strip() == "":
        return None
    try:
        return int(str(raw).strip())
    except ValueError:
        return None


def _to_dec(val: Any) -> Decimal:
    if val is None:
        return Decimal(0)
    if isinstance(val, Decimal):
        return val
    return Decimal(str(val))


def _exec_rows(db: Session, stmt: Any) -> tuple[list[str], list[dict[str, Any]]]:
    res = db.execute(stmt)
    cols = list(res.keys())
    rows = [{c: r._mapping[c] for c in cols} for r in res.fetchall()]
    return cols, rows


def _order_totals_map(db: Session) -> dict[int, Decimal]:
    od = models.OrderDetails
    stmt = select(od.order_id, func.sum(od.quantity * od.unit_price).label("order_total")).group_by(od.order_id)
    return {int(r[0]): _to_dec(r[1]) for r in db.execute(stmt).fetchall() if r[0] is not None}


def _qry_orders_rows(db: Session, limit: int = 1000) -> tuple[list[str], list[dict[str, Any]]]:
    o = models.Orders
    e = models.Employees
    c = models.Customers
    s = models.OrderStatus
    totals = _order_totals_map(db)
    stmt = (
        select(
            o.order_id.label("order_id"),
            o.employee_id.label("employee_id"),
            o.customer_id.label("customer_id"),
            o.order_date.label("order_date"),
            o.shipped_date.label("shipped_date"),
            o.paid_date.label("paid_date"),
            o.notes.label("notes"),
            o.status_id.label("status_id"),
            o.added_by.label("added_by"),
            o.added_on.label("added_on"),
            o.modified_by.label("modified_by"),
            o.modified_on.label("modified_on"),
            e.full_name_fnln.label("full_name_fnln"),
            c.customer_name.label("customer_name"),
            s.status_name.label("status_name"),
        )
        .join(e, e.employee_id == o.employee_id)
        .join(c, c.customer_id == o.customer_id)
        .join(s, s.status_id == o.status_id)
        .order_by(o.order_id.desc())
        .limit(limit)
    )
    cols, rows = _exec_rows(db, stmt)
    out_cols = [*cols, "order_total", "plain_text_notes"]
    for r in rows:
        oid = int(r["order_id"]) if r.get("order_id") is not None else -1
        r["order_total"] = totals.get(oid)
        r["plain_text_notes"] = strip_plain_text(r.get("notes"))
    return out_cols, rows


def _now_naive() -> datetime:
    """Return business-local naive wall-clock time (matches Access local dates)."""
    tz_name = os.environ.get("APP_BUSINESS_TZ", "Asia/Hong_Kong")
    tz: ZoneInfo | None = None
    try:
        tz = ZoneInfo(tz_name)
    except (ZoneInfoNotFoundError, ValueError):
        tz = None
    if tz is None:
        return datetime.now(UTC).replace(tzinfo=None)
    return datetime.now(tz).replace(tzinfo=None)


def execute_saved_query_ext(
    db: Session,
    query_slug: str,
    limit: int = 1000,
    params: dict[str, Any] | None = None,
) -> tuple[list[str], list[dict[str, Any]], str | None]:
    """Execute all 30 migrated Northwind saved queries cleanly on Oracle and SQLite."""
    p = params or {}
    c = models.Customers
    e = models.Employees
    o = models.Orders
    od = models.OrderDetails
    os_ = models.OrderStatus
    pr = models.Products
    ss = models.SystemSettings
    stmt: Any

    if query_slug == "qry_active_customers":
        stmt = select(o.customer_id.label("customer_id")).where(o.status_id != 1).group_by(o.customer_id).limit(limit)
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qry_customer_list":
        stmt = (
            select(
                c.customer_id.label("customer_id"),
                c.customer_name.label("customer_name"),
                c.address.label("address"),
                c.city.label("city"),
                c.state.label("state"),
                c.zip.label("zip"),
                c.business_phone.label("business_phone"),
                c.primary_contact_last_name.label("primary_contact_last_name"),
                c.primary_contact_first_name.label("primary_contact_first_name"),
                c.primary_contact_job_title.label("primary_contact_job_title"),
                c.primary_contact_email_address.label("primary_contact_email_address"),
                c.notes.label("notes"),
                c.website.label("website"),
                c.added_by.label("added_by"),
                c.added_on.label("added_on"),
                c.modified_by.label("modified_by"),
                c.modified_on.label("modified_on"),
            )
            .order_by(c.customer_name.asc())
            .limit(limit)
        )
        cols, rows = _exec_rows(db, stmt)
        out_cols = [*cols, "primary_contact", "business_address", "plain_text_notes"]
        for r in rows:
            fn = str(r.get("primary_contact_first_name") or "").strip()
            ln = str(r.get("primary_contact_last_name") or "").strip()
            r["primary_contact"] = f"{fn} {ln}".strip()
            addr = str(r.get("address") or "").strip()
            city = str(r.get("city") or "").strip()
            st = str(r.get("state") or "").strip()
            zp = str(r.get("zip") or "").strip()
            r["business_address"] = f"{addr}  {city}, {st}  {zp}".strip()
            r["plain_text_notes"] = strip_plain_text(r.get("notes"))
        return out_cols, rows, None

    if query_slug == "qry_customer_product_summary":
        stmt = (
            select(
                o.customer_id.label("customer_id"),
                pr.product_id.label("product_id"),
                pr.product_name.label("product_name"),
                func.sum(od.quantity).label("quantity"),
                func.count(o.order_id).label("order_count"),
                func.min(o.order_date).label("first_ordered"),
                func.max(o.order_date).label("last_ordered"),
            )
            .join(od, od.product_id == pr.product_id)
            .join(o, o.order_id == od.order_id)
            .group_by(o.customer_id, pr.product_id, pr.product_name)
            .limit(limit)
        )
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qry_distinct_products_this_week":
        iso_now = _now_naive().isocalendar()[:2]
        stmt = select(o.order_id, o.order_date).distinct()
        rows_out = [
            {"order_id": int(r[0])}
            for r in db.execute(stmt).fetchall()
            if r[0] is not None and r[1] is not None and r[1].isocalendar()[:2] == iso_now
        ][:limit]
        return ["order_id"], rows_out, None

    if query_slug == "qry_employee_details":
        stmt = select(
            e.employee_id.label("employee_id"),
            e.first_name.label("first_name"),
            e.last_name.label("last_name"),
            e.full_name_fnln.label("full_name_fnln"),
            e.full_name_lnfn.label("full_name_lnfn"),
            e.email_address.label("email_address"),
            e.job_title.label("job_title"),
            e.primary_phone.label("primary_phone"),
            e.secondary_phone.label("secondary_phone"),
            e.title.label("title"),
            e.notes.label("notes"),
            e.windows_user_name.label("windows_user_name"),
            e.added_by.label("added_by"),
            e.added_on.label("added_on"),
            e.modified_by.label("modified_by"),
            e.modified_on.label("modified_on"),
        ).order_by(e.full_name_lnfn.asc()).limit(limit)
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qry_employee_list":
        stmt = select(
            e.employee_id.label("employee_id"),
            e.last_name.label("last_name"),
            e.first_name.label("first_name"),
            e.full_name_fnln.label("full_name_fnln"),
            e.email_address.label("email_address"),
            e.job_title.label("job_title"),
            e.primary_phone.label("primary_phone"),
            e.title.label("title"),
        ).order_by(e.full_name_fnln.asc()).limit(limit)
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qry_employee_login":
        stmt = select(
            e.employee_id.label("employee_id"),
            e.first_name.label("first_name"),
            e.last_name.label("last_name"),
            e.email_address.label("email_address"),
            e.job_title.label("job_title"),
            e.windows_user_name.label("windows_user_name"),
            e.full_name_lnfn.label("full_name_lnfn"),
            e.full_name_fnln.label("full_name_fnln"),
        ).order_by(e.full_name_lnfn.asc()).limit(limit)
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qry_invoice":
        stmt = (
            select(
                c.customer_name.label("customer_name"),
                c.address.label("address"),
                c.city.label("city"),
                c.state.label("state"),
                c.zip.label("zip"),
                o.order_id.label("order_id"),
                o.employee_id.label("employee_id"),
                o.customer_id.label("customer_id"),
                o.order_date.label("order_date"),
                o.shipped_date.label("shipped_date"),
                o.paid_date.label("paid_date"),
                o.notes.label("notes"),
                o.status_id.label("status_id"),
                e.full_name_fnln.label("sales_person"),
                od.product_id.label("product_id"),
                od.quantity.label("quantity"),
                od.unit_price.label("unit_price"),
                pr.product_code.label("product_code"),
                pr.product_name.label("product_name"),
            )
            .join(c, c.customer_id == o.customer_id)
            .join(e, e.employee_id == o.employee_id)
            .join(od, od.order_id == o.order_id)
            .join(pr, pr.product_id == od.product_id)
        )
        oid_p = _parse_int_param(p.get("order_id"))
        if oid_p is not None:
            stmt = stmt.where(o.order_id == oid_p)
        cols, rows = _exec_rows(db, stmt.order_by(o.order_id.asc(), od.order_detail_id.asc()).limit(limit))
        for r in rows:
            r["extended_price"] = _to_dec(r.get("quantity")) * _to_dec(r.get("unit_price"))
        return [*cols, "extended_price"], rows, None

    if query_slug == "qry_order":
        stmt = (
            select(
                o.order_id.label("order_id"),
                o.employee_id.label("employee_id"),
                o.customer_id.label("customer_id"),
                o.order_date.label("order_date"),
                o.shipped_date.label("shipped_date"),
                o.paid_date.label("paid_date"),
                o.notes.label("notes"),
                o.status_id.label("status_id"),
                o.added_by.label("added_by"),
                o.added_on.label("added_on"),
                o.modified_by.label("modified_by"),
                o.modified_on.label("modified_on"),
                os_.status_name.label("status_name"),
            )
            .join(os_, os_.status_id == o.status_id)
            .order_by(o.order_id.asc())
            .limit(limit)
        )
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qry_order_details":
        stmt = select(
            od.order_detail_id.label("order_detail_id"),
            od.order_id.label("order_id"),
            od.product_id.label("product_id"),
            od.quantity.label("quantity"),
            od.unit_price.label("unit_price"),
            od.added_by.label("added_by"),
            od.added_on.label("added_on"),
            od.modified_by.label("modified_by"),
            od.modified_on.label("modified_on"),
        ).order_by(od.order_detail_id.asc()).limit(limit)
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qry_order_total":
        stmt = (
            select(
                od.order_id.label("order_id"),
                func.sum(od.quantity * od.unit_price).label("order_total"),
            )
            .group_by(od.order_id)
            .order_by(od.order_id.asc())
            .limit(limit)
        )
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qry_orders":
        cols, rows = _qry_orders_rows(db, limit=limit)
        return cols, rows, None

    if query_slug in (
        "qry_orders_most_recent_order_date",
        "qry_orders_most_recent_modified_on",
        "qry_orders_most_recent_customer",
        "qry_orders_most_recent_employee",
    ):
        cols, rows = _qry_orders_rows(db, limit=max(limit, 500))
        if query_slug == "qry_orders_most_recent_customer":
            cid = _parse_int_param(p.get("customer_id"))
            if cid is not None:
                rows = [r for r in rows if r.get("customer_id") == cid]
            rows.sort(key=lambda r: r.get("order_date") or datetime.min, reverse=True)
        elif query_slug == "qry_orders_most_recent_employee":
            eid = _parse_int_param(p.get("employee_id"))
            if eid is not None:
                rows = [r for r in rows if r.get("employee_id") == eid]
            rows.sort(key=lambda r: r.get("order_date") or datetime.min, reverse=True)
        elif query_slug == "qry_orders_most_recent_modified_on":
            rows.sort(key=lambda r: r.get("modified_on") or datetime.min, reverse=True)
        else:
            rows.sort(key=lambda r: r.get("order_date") or datetime.min, reverse=True)
        return cols, rows[: min(20, limit)], None

    if query_slug == "qry_product_detail":
        stmt = select(
            pr.product_id.label("product_id"),
            pr.product_code.label("product_code"),
            pr.product_name.label("product_name"),
            pr.product_description.label("product_description"),
            pr.unit_price.label("unit_price"),
            pr.added_by.label("added_by"),
            pr.added_on.label("added_on"),
            pr.modified_by.label("modified_by"),
            pr.modified_on.label("modified_on"),
        ).order_by(pr.product_code.asc()).limit(limit)
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qry_product_orders":
        stmt = (
            select(
                od.order_id.label("order_id"),
                od.product_id.label("product_id"),
                o.order_date.label("order_date"),
                od.quantity.label("quantity"),
                od.unit_price.label("unit_price"),
                (od.quantity * od.unit_price).label("extended_price"),
            )
            .join(o, o.order_id == od.order_id)
            .join(pr, pr.product_id == od.product_id)
            .order_by(o.order_date.desc(), od.order_id.desc())
            .limit(limit)
        )
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qry_products":
        iso_now = _now_naive().isocalendar()[:2]
        weekly_orders = {
            int(r[0])
            for r in db.execute(select(o.order_id, o.order_date)).fetchall()
            if r[0] is not None and r[1] is not None and r[1].isocalendar()[:2] == iso_now
        }
        od_rows = db.execute(select(od.product_id, od.order_id)).fetchall()
        qty_sold_by_prod: dict[int, int] = {}
        sold_week_by_prod: dict[int, int] = {}
        for pid, oid in od_rows:
            if pid is None:
                continue
            ipid = int(pid)
            qty_sold_by_prod[ipid] = qty_sold_by_prod.get(ipid, 0) + 1
            if oid is not None and int(oid) in weekly_orders:
                sold_week_by_prod[ipid] = sold_week_by_prod.get(ipid, 0) + 1
        stmt = (
            select(
                pr.product_id.label("product_id"),
                pr.product_code.label("product_code"),
                pr.product_name.label("product_name"),
                pr.product_description.label("product_description"),
                pr.unit_price.label("unit_price"),
            )
            .order_by(pr.product_code.asc())
            .limit(limit)
        )
        cols, rows = _exec_rows(db, stmt)
        for r in rows:
            ipid = int(r["product_id"])
            r["qty_sold"] = qty_sold_by_prod.get(ipid, 0)
            r["sold_this_week"] = sold_week_by_prod.get(ipid, 0)
        return [*cols, "qty_sold", "sold_this_week"], rows, None

    if query_slug == "qry_sales_sales_rep":
        yr = _now_naive().year
        stmt = (
            select(e.full_name_fnln, o.order_date, od.quantity, od.unit_price)
            .join(o, o.employee_id == e.employee_id)
            .join(od, od.order_id == o.order_id)
        )
        totals_rep: dict[str, Decimal] = {}
        for fnln, odt, qty, up in db.execute(stmt).fetchall():
            if odt is not None and odt.year == yr:
                k = str(fnln or "")
                totals_rep[k] = totals_rep.get(k, Decimal(0)) + _to_dec(qty) * _to_dec(up)
        rows = [{"order_total": v, "full_name_fnln": k} for k, v in sorted(totals_rep.items())][:limit]
        return ["order_total", "full_name_fnln"], rows, None

    if query_slug == "qry_sales_ytd":
        yr = _now_naive().year
        stmt = select(o.order_date, od.quantity, od.unit_price).join(od, od.order_id == o.order_id)
        ytd = sum(
            (_to_dec(qty) * _to_dec(up) for odt, qty, up in db.execute(stmt).fetchall() if odt is not None and odt.year == yr),
            Decimal(0),
        )
        return ["order_total"], [{"order_total": ytd}], None

    if query_slug == "qry_system_settings":
        stmt = select(
            ss.setting_id.label("setting_id"),
            ss.setting_name.label("setting_name"),
            ss.setting_value.label("setting_value"),
            ss.notes.label("notes"),
        ).order_by(ss.setting_name.asc()).limit(limit)
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qrycbo_customers":
        stmt = select(c.customer_id.label("customer_id"), c.customer_name.label("customer_name")).order_by(c.customer_name.asc()).limit(limit)
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qrycbo_employees":
        stmt = (
            select(
                e.employee_id.label("employee_id"),
                e.full_name_fnln.label("full_name_fnln"),
                e.windows_user_name.label("windows_user_name"),
            )
            .order_by(e.first_name.asc(), e.last_name.asc())
            .limit(limit)
        )
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qrycbo_order_status":
        stmt = select(os_.status_id.label("status_id"), os_.status_name.label("status_name")).order_by(os_.sort_order.asc()).limit(limit)
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qrycbo_products":
        stmt = (
            select(
                pr.product_id.label("product_id"),
                pr.product_name.label("product_name"),
                pr.unit_price.label("unit_price"),
            )
            .order_by(pr.product_name.asc())
            .limit(limit)
        )
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qryrpt_employee_email_list":
        stmt = (
            select(
                e.employee_id.label("employee_id"),
                e.full_name_fnln.label("full_name_fnln"),
                e.full_name_fnln.label("employees_full_name_fnln"),
                e.email_address.label("email_address"),
            )
            .order_by(e.full_name_lnfn.asc())
            .limit(limit)
        )
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qryrpt_employee_phone_list":
        stmt = (
            select(
                e.employee_id.label("employee_id"),
                e.full_name_fnln.label("full_name_fnln"),
                e.full_name_fnln.label("employees_full_name_fnln"),
                e.primary_phone.label("primary_phone"),
                e.secondary_phone.label("secondary_phone"),
            )
            .order_by(e.full_name_lnfn.asc())
            .limit(limit)
        )
        cols, rows = _exec_rows(db, stmt)
        return cols, rows, None

    if query_slug == "qryrpt_sales_by_employee":
        start_dt = _parse_date_param(p.get("start_date"))
        end_dt = _parse_date_param(p.get("end_date"))
        end_bound = (end_dt + timedelta(days=1)) if end_dt else None
        totals = _order_totals_map(db)
        stmt = select(o.order_id, o.employee_id, e.full_name_fnln, o.order_date).join(e, e.employee_id == o.employee_id)
        grouped: dict[tuple[int, str, str, str], Decimal] = {}
        for oid, eid, fnln, odt in db.execute(stmt).fetchall():
            if oid is None or eid is None or odt is None:
                continue
            if start_dt and odt < start_dt:
                continue
            if end_bound and odt > end_bound:
                continue
            key = (int(eid), str(fnln or ""), odt.strftime("%b-%Y"), odt.strftime("%Y-%m"))
            grouped[key] = grouped.get(key, Decimal(0)) + totals.get(int(oid), Decimal(0))
        rows = [
            {
                "employee_id": k[0],
                "full_name_fnln": k[1],
                "month_year": k[2],
                "month_year_sort": k[3],
                "order_total": v,
            }
            for k, v in sorted(grouped.items(), key=lambda kv: (kv[0][3], kv[0][1]))
        ][:limit]
        return ["employee_id", "full_name_fnln", "month_year", "month_year_sort", "order_total"], rows, None

    if query_slug == "qryrpt_sales_by_product":
        start_dt = _parse_date_param(p.get("start_date"))
        end_dt = _parse_date_param(p.get("end_date"))
        end_bound = (end_dt + timedelta(days=1)) if end_dt else None
        stmt = (
            select(pr.product_id, pr.product_name, o.order_date, od.quantity, od.unit_price)
            .join(od, od.product_id == pr.product_id)
            .join(o, o.order_id == od.order_id)
        )
        grouped_p: dict[tuple[int, str, str, str, str], Decimal] = {}
        for pid, pname, odt, qty, up in db.execute(stmt).fetchall():
            if odt is None:
                continue
            if start_dt and odt < start_dt:
                continue
            if end_bound and odt > end_bound:
                continue
            qtr = (odt.month - 1) // 3 + 1
            key_p = (int(pid), str(pname or ""), odt.strftime("%b-%Y"), odt.strftime("%Y-%m"), f"{qtr}-{odt.year}")
            grouped_p[key_p] = grouped_p.get(key_p, Decimal(0)) + _to_dec(qty) * _to_dec(up)
        rows = [
            {
                "product_id": k[0],
                "product_name": k[1],
                "month_year": k[2],
                "month_year_sort": k[3],
                "quarter_year": k[4],
                "order_total": v,
            }
            for k, v in sorted(grouped_p.items(), key=lambda kv: (kv[0][3], kv[0][1]))
        ][:limit]
        return ["product_id", "product_name", "month_year", "month_year_sort", "quarter_year", "order_total"], rows, None

    return queries_gen.execute_saved_query(db, query_slug, limit=limit)
