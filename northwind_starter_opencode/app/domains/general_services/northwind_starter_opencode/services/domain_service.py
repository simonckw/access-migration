"""Domain business logic, ported VBA procedures & FIND-063 form-context hook.

Stage 4b port of all 36 ``backend_service`` VBA procedures plus the six
``BeforeChange`` table data macros. VBA traps handled explicitly:

* ``EAGER_IIF_SWITCH``: error-line ``"<none>"`` and login labels use ``if``
  branches instead of eagerly evaluating both sides.
* ``ON_ERROR_RESUME_NEXT``: ``HasField``/``HasProperty`` use Python
  ``hasattr`` without exceptions; mutating services raise typed
  :class:`DomainError` and never swallow errors with bare ``pass``.
* ``DAO_RECORDSET_LOOP`` / ``DLookup``: replaced by parameterized SQLAlchemy
  selects/updates and set-based operations.
* ``ByRef``/1-based strings: ``Response``/``Cancel`` form args return tuples,
  ``Mid$``/``Left$`` OpenArgs parsing is not needed by backend services;
  no ``Option Base 1`` arrays remain.
* Rounding: tax rate uses exact ``Decimal`` scaling (no float/Bankers traps).
* COM ``Scripting``/``MsgBox``/Windows paths: replaced by OIDC actor,
  ``DomainError`` responses, and jailed ``pathlib`` writes.
"""

from __future__ import annotations

import json
import logging
import os
import random
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from enum import IntEnum
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import DateTime as SADateTime
from sqlalchemy import delete, func, select
from sqlalchemy import inspect as sa_inspect
from sqlalchemy.orm import Session

from .. import models

# === CUSTOM_EXTENSIONS ===

logger = logging.getLogger(__name__)

APP_NAME = "Northwind Traders Starter Edition"
APP_VERSION = "2.5"
LOGIN_EMPLOYEE_COOKIE_NAME = "mig_employee_id"
INTERNET_SALES_EMPLOYEE_ID = 10
DEFAULT_LOGIN_ID = 2
AC_DATA_ERR_CONTINUE = 2
AUDITED_TABLES = (
    "Customers",
    "Employees",
    "OrderDetails",
    "OrderStatus",
    "Orders",
    "Products",
)
_TABLE_MODELS: dict[str, Any] = {
    "Customers": models.Customers,
    "Employees": models.Employees,
    "NorthwindFeatures": models.NorthwindFeatures,
    "OrderDetails": models.OrderDetails,
    "OrderStatus": models.OrderStatus,
    "Orders": models.Orders,
    "Products": models.Products,
    "SystemSettings": models.SystemSettings,
    "Welcome": models.Welcome,
}
_PK_ATTRS: dict[str, str] = {
    "CustomerID": "customer_id",
    "EmployeeID": "employee_id",
    "NorthwindFeaturesID": "northwind_features_id",
    "OrderDetailID": "order_detail_id",
    "StatusID": "status_id",
    "OrderID": "order_id",
    "ProductID": "product_id",
    "SettingID": "setting_id",
    "ID": "id",
}
_DOMAIN_MODELS = tuple(_TABLE_MODELS.values())


class DomainError(ValueError):
    """Typed domain validation / business rule error."""


class OrderStatusId(IntEnum):
    CLOSED = 1
    INVOICED = 2
    NEW = 3
    SHIPPED = 4
    PAID = 5


class SystemSettingId(IntEnum):
    TAX_RATE = 1
    LAST_RESET_DATE = 4
    SHOW_WELCOME = 5
    FIRST_TIME_RUN = 6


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


def _record_audit(
    db: Session,
    *,
    actor: str,
    entity_type: str,
    entity_id: str,
    action: str,
    changes: dict[str, Any],
    request_id: str | None = None,
) -> None:
    db.add(
        models.AuditFieldLog(
            actor_username=actor,
            app_slug="northwind_starter_opencode",
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            changed_fields_json=json.dumps(changes, default=str),
            request_id=request_id,
        )
    )


def apply_table_data_macro_audit(obj: Any, actor: str, *, is_new: bool = False) -> None:
    """Port of the six BeforeChange table data macros (AddedBy/AddedOn, ModifiedBy/ModifiedOn)."""
    now = _now_naive()
    if is_new:
        if hasattr(obj, "added_by") and not getattr(obj, "added_by", None):
            obj.added_by = actor
        if hasattr(obj, "added_on") and getattr(obj, "added_on", None) is None:
            obj.added_on = now
    if hasattr(obj, "modified_by"):
        obj.modified_by = actor
    if hasattr(obj, "modified_on"):
        obj.modified_on = now


def get_system_setting(db: Session, setting_id: int) -> Any:
    """Port of modStartup.GetSystemSetting."""
    row = db.get(models.SystemSettings, int(setting_id))
    if row is None or row.setting_value is None:
        return None
    raw = str(row.setting_value).strip()
    if int(setting_id) == SystemSettingId.TAX_RATE:
        return Decimal(raw) / Decimal(1000)
    if int(setting_id) in (SystemSettingId.SHOW_WELCOME, SystemSettingId.FIRST_TIME_RUN):
        return raw.lower() in ("-1", "1", "true", "yes")
    return raw


def save_system_setting(
    db: Session,
    setting_id: int,
    value: Any,
    *,
    actor: str = "system",
    request_id: str | None = None,
) -> models.SystemSettings:
    """Port of modStartup.SaveSystemSetting."""
    row = db.get(models.SystemSettings, int(setting_id))
    if row is None:
        raise DomainError(f"SystemSetting {setting_id} not found.")
    old_val = row.setting_value
    if isinstance(value, bool):
        new_val = "-1" if value else "0"
    elif isinstance(value, datetime):
        new_val = value.strftime("%Y-%m-%d %H:%M:%S")
    else:
        new_val = str(value)
    row.setting_value = new_val
    _record_audit(
        db,
        actor=actor,
        entity_type="SYSTEM_SETTINGS",
        entity_id=str(setting_id),
        action="UPDATE",
        changes={"setting_value": {"old": old_val, "new": new_val}},
        request_id=request_id,
    )
    db.commit()
    db.refresh(row)
    return row


def get_employee_fnln(db: Session, employee_id: int | None) -> str:
    """Port of modStartup.Get_EmployeeFNLN."""
    if employee_id is None:
        return "Error Employee Not Found"
    emp = db.get(models.Employees, int(employee_id))
    if emp is None or not emp.full_name_fnln:
        return "Error Employee Not Found"
    return str(emp.full_name_fnln)


def set_app_title(db: Session, include_user_name: bool = False, employee_id: int | None = None) -> str:
    """Port of modStartup.SetAppTitle."""
    base = f"{APP_NAME}  {APP_VERSION}"
    if not include_user_name:
        return base
    return f"{base}     {get_employee_fnln(db, employee_id)}"


def ship_order(
    db: Session,
    order_id: int,
    *,
    actor: str,
    request_id: str | None = None,
) -> models.Orders:
    """Port of frmOrderDetails.cmdShipOrder_Click."""
    order = db.get(models.Orders, order_id)
    if order is None:
        raise DomainError(f"Order {order_id} not found.")
    old_status = order.status_id
    old_shipped = order.shipped_date
    order.shipped_date = _now_naive()
    order.status_id = int(OrderStatusId.SHIPPED)
    order.version = int(order.version or 1) + 1
    apply_table_data_macro_audit(order, actor)
    _record_audit(
        db,
        actor=actor,
        entity_type="ORDERS",
        entity_id=str(order_id),
        action="SHIP_ORDER",
        changes={
            "status_id": {"old": old_status, "new": order.status_id},
            "shipped_date": {"old": old_shipped, "new": order.shipped_date},
        },
        request_id=request_id,
    )
    db.commit()
    db.refresh(order)
    return order


def receive_payment(
    db: Session,
    order_id: int,
    *,
    actor: str,
    request_id: str | None = None,
) -> models.Orders:
    """Port of frmOrderDetails.cmdReceivePayment_Click."""
    order = db.get(models.Orders, order_id)
    if order is None:
        raise DomainError(f"Order {order_id} not found.")
    old_status = order.status_id
    old_paid = order.paid_date
    order.paid_date = _now_naive()
    order.status_id = int(OrderStatusId.PAID)
    order.version = int(order.version or 1) + 1
    apply_table_data_macro_audit(order, actor)
    _record_audit(
        db,
        actor=actor,
        entity_type="ORDERS",
        entity_id=str(order_id),
        action="RECEIVE_PAYMENT",
        changes={
            "status_id": {"old": old_status, "new": order.status_id},
            "paid_date": {"old": old_paid, "new": order.paid_date},
        },
        request_id=request_id,
    )
    db.commit()
    db.refresh(order)
    return order


def close_order(
    db: Session,
    order_id: int,
    *,
    actor: str,
    request_id: str | None = None,
) -> models.Orders:
    """Close an order (StatusID = 1 Closed)."""
    order = db.get(models.Orders, order_id)
    if order is None:
        raise DomainError(f"Order {order_id} not found.")
    old_status = order.status_id
    order.status_id = int(OrderStatusId.CLOSED)
    order.version = int(order.version or 1) + 1
    apply_table_data_macro_audit(order, actor)
    _record_audit(
        db,
        actor=actor,
        entity_type="ORDERS",
        entity_id=str(order_id),
        action="CLOSE_ORDER",
        changes={"status_id": {"old": old_status, "new": order.status_id}},
        request_id=request_id,
    )
    db.commit()
    db.refresh(order)
    return order


def delete_order_if_allowed(
    db: Session,
    order_id: int,
    *,
    actor: str,
    request_id: str | None = None,
) -> None:
    """Port of frmOrderDetails.cmdDeleteOrder_Click."""
    order = db.get(models.Orders, order_id)
    if order is None:
        raise DomainError(f"Order {order_id} not found.")
    if int(order.status_id or 0) not in (OrderStatusId.NEW, OrderStatusId.INVOICED):
        raise DomainError("An order can only be deleted before it is Shipped or Closed.")
    db.execute(delete(models.OrderDetails).where(models.OrderDetails.order_id == order_id))
    db.delete(order)
    _record_audit(
        db,
        actor=actor,
        entity_type="ORDERS",
        entity_id=str(order_id),
        action="DELETE_ORDER",
        changes={"status_id": order.status_id},
        request_id=request_id,
    )
    db.commit()


def create_random_orders(
    db: Session,
    order_count: int,
    *,
    actor: str,
    request_id: str | None = None,
    seed: int | None = None,
) -> list[int]:
    """Port of modOrders.CreateRandomOrders (1..50 simulated internet orders)."""
    if order_count < 1 or order_count > 50:
        raise DomainError("Order count must be between 1 and 50.")
    rng = random.Random(seed)
    cust_ids = list(db.execute(select(models.Customers.customer_id)).scalars().all())
    prod_rows = list(db.execute(select(models.Products.product_id, models.Products.unit_price)).fetchall())
    if not cust_ids or not prod_rows:
        raise DomainError("Cannot generate orders without Customers and Products.")
    emp_id = INTERNET_SALES_EMPLOYEE_ID
    if db.get(models.Employees, emp_id) is None:
        first_emp = db.execute(select(models.Employees.employee_id).limit(1)).scalar_one_or_none()
        if first_emp is None:
            raise DomainError("Cannot generate orders without an Employee record.")
        emp_id = int(first_emp)

    created_ids: list[int] = []
    now = _now_naive()
    for _ in range(order_count):
        order = models.Orders(
            employee_id=emp_id,
            customer_id=int(rng.choice(cust_ids)),
            order_date=now,
            status_id=int(OrderStatusId.NEW),
            notes="Internet Order",
            created_by=actor,
            updated_by=actor,
        )
        apply_table_data_macro_audit(order, actor, is_new=True)
        db.add(order)
        db.flush()
        created_ids.append(int(order.order_id))

        line_count = min(len(prod_rows), rng.randint(2, 5))
        for pid, uprice in rng.sample(prod_rows, k=line_count):
            detail = models.OrderDetails(
                order_id=order.order_id,
                product_id=int(pid),
                quantity=rng.randint(5, 50),
                unit_price=uprice if uprice is not None else Decimal("10.00"),
                created_by=actor,
                updated_by=actor,
            )
            apply_table_data_macro_audit(detail, actor, is_new=True)
            db.add(detail)

    _record_audit(
        db,
        actor=actor,
        entity_type="ORDERS",
        entity_id=",".join(str(x) for x in created_ids),
        action="CREATE_RANDOM_ORDERS",
        changes={"count": len(created_ids), "order_ids": created_ids},
        request_id=request_id,
    )
    db.commit()
    return created_ids


def set_dates_to_current(
    db: Session,
    *,
    actor: str,
    request_id: str | None = None,
) -> int:
    """Port of modOrders.SetDatesToCurrent.

    Shifts every legacy Date/Time column in all user tables by the day delta
    between the maximum ``Orders.OrderDate`` and today (skipping platform
    ``created_at``/``updated_at`` audit columns), then records the reset date.
    """
    now = _now_naive()
    max_dt = db.execute(select(func.max(models.Orders.order_date))).scalar_one_or_none()
    if max_dt is None:
        return 0
    delta_days = (now.date() - max_dt.date()).days
    if delta_days <= 0:
        return 0
    delta = timedelta(days=delta_days)
    skip_attrs = {"created_at", "updated_at"}
    updated_rows = 0
    for model in _DOMAIN_MODELS:
        date_attrs = [
            attr.key
            for attr in sa_inspect(model).column_attrs
            if attr.key not in skip_attrs
            and isinstance(attr.columns[0].type, SADateTime)
        ]
        if not date_attrs:
            continue
        for obj in db.execute(select(model)).scalars().all():
            for attr_name in date_attrs:
                value = getattr(obj, attr_name)
                if isinstance(value, datetime):
                    setattr(obj, attr_name, value + delta)
            updated_rows += 1
    _record_audit(
        db,
        actor=actor,
        entity_type="ORDERS",
        entity_id="*",
        action="RESET_DATES",
        changes={"delta_days": delta_days, "updated_rows": updated_rows},
        request_id=request_id,
    )
    save_system_setting(
        db,
        SystemSettingId.LAST_RESET_DATE,
        now,
        actor=actor,
        request_id=request_id,
    )
    return delta_days


def remove_test_data(
    db: Session,
    *,
    actor: str,
    request_id: str | None = None,
) -> int:
    """Port of sfrmAdmin_DeleteTestData: remove simulated 'Internet Order' test records."""
    test_order_ids = [
        int(oid)
        for oid, notes in db.execute(select(models.Orders.order_id, models.Orders.notes)).fetchall()
        if str(notes or "").strip() == "Internet Order"
    ]
    if not test_order_ids:
        return 0
    db.execute(delete(models.OrderDetails).where(models.OrderDetails.order_id.in_(test_order_ids)))
    db.execute(delete(models.Orders).where(models.Orders.order_id.in_(test_order_ids)))
    _record_audit(
        db,
        actor=actor,
        entity_type="ORDERS",
        entity_id=",".join(str(x) for x in test_order_ids),
        action="REMOVE_TEST_DATA",
        changes={"deleted_count": len(test_order_ids)},
        request_id=request_id,
    )
    db.commit()
    return len(test_order_ids)


def compute_main_menu_stats(db: Session) -> dict[str, Any]:
    """Port of macMainMenu_UpdateSubs live KPI subtitles for frmMainMenu."""
    now = _now_naive()
    orders = db.execute(
        select(
            models.Orders.order_id,
            models.Orders.customer_id,
            models.Orders.status_id,
            models.Orders.order_date,
        )
    ).all()
    orders_open = sum(1 for o in orders if int(o[2] or 0) != OrderStatusId.CLOSED)
    customers_open = len({o[1] for o in orders if int(o[2] or 0) != OrderStatusId.CLOSED and o[1] is not None})
    max_dt = max((o[3] for o in orders if o[3] is not None), default=None)
    if max_dt is None:
        last_new = "Last new: never."
    else:
        seconds = max(0.0, (now - max_dt).total_seconds())
        minutes = int(seconds // 60)
        if minutes > 60 * 24 * 30:
            months = max(1, (now.year - max_dt.year) * 12 + (now.month - max_dt.month))
            last_new = f"Last new: {months} months ago."
        elif minutes > 60 * 24:
            days = max(1, (now.date() - max_dt.date()).days)
            last_new = f"Last new: {days} days ago."
        elif minutes > 60:
            hours = int(seconds // 3600)
            last_new = f"Last new: {hours} hours ago."
        else:
            last_new = f"Last new: {minutes} min ago."
    customers_all = int(db.execute(select(func.count()).select_from(models.Customers)).scalar_one() or 0)
    employees_count = int(db.execute(select(func.count()).select_from(models.Employees)).scalar_one() or 0)
    products_count = int(db.execute(select(func.count()).select_from(models.Products)).scalar_one() or 0)
    iso_now = now.isocalendar()[:2]
    sold_this_week = sum(1 for o in orders if o[3] is not None and o[3].isocalendar()[:2] == iso_now)
    return {
        "orders_open": orders_open,
        "last_new": last_new,
        "customers_all": customers_all,
        "customers_open": customers_open,
        "employees_count": employees_count,
        "products_count": products_count,
        "sold_this_week": sold_this_week,
    }


def resolve_current_employee_id(db: Session, username: str, request: Any = None) -> int | None:
    """Resolve Access TempVars!UserID: login cookie -> WindowsUserName -> EmailAddress -> None."""
    if request is not None:
        raw_cookie = str(request.cookies.get(LOGIN_EMPLOYEE_COOKIE_NAME) or "").strip()
        if raw_cookie.isdigit():
            cookie_eid = db.execute(
                select(models.Employees.employee_id).where(models.Employees.employee_id == int(raw_cookie))
            ).scalar_one_or_none()
            if cookie_eid is not None:
                return int(cookie_eid)
    uname = (username or "").strip().lower()
    if uname:
        eid = db.execute(
            select(models.Employees.employee_id).where(func.lower(models.Employees.windows_user_name) == uname)
        ).scalar_one_or_none()
        if eid is not None:
            return int(eid)
        eid = db.execute(
            select(models.Employees.employee_id).where(func.lower(models.Employees.email_address) == uname)
        ).scalar_one_or_none()
        if eid is not None:
            return int(eid)
    return None


def get_form_context(
    db: Session,
    form_slug: str,
    user: Any,
    request: Any,
    record: dict[str, Any],
) -> dict[str, Any]:
    """Generic FIND-063 form-context hook: supplies login cookie employee ID & Main Menu KPIs."""
    extra: dict[str, Any] = {}
    record_defaults: dict[str, Any] = {}
    emp_id = resolve_current_employee_id(db, getattr(user, "username", ""), request)
    extra["current_employee_id"] = emp_id
    if form_slug == "frm_login" and emp_id is not None and not record.get("cbo_employee"):
        record_defaults["cbo_employee"] = emp_id
    if form_slug == "frm_main_menu":
        extra.update(compute_main_menu_stats(db))
    return {"extra": extra, "record_defaults": record_defaults}


# ---------------------------------------------------------------------------
# Stage 4b ports of remaining backend VBA procedures (modDAO/modDebug/
# modFiles/modGlobal/modOrders/modStartup/modTableDataMacro/clsErrorHandler
# and form code-behind events).
# ---------------------------------------------------------------------------


def not_implemented(message: str = "") -> None:
    """Port of modDebug.NotImplemented: typed error instead of MsgBox."""
    raise DomainError(f"This feature is not yet implemented.\n{message}")


def get_random(
    lower_bound: int,
    upper_bound: int,
    rng: random.Random | None = None,
) -> int:
    """Port of modOrders.GetRandom (inclusive integer range)."""
    if upper_bound < lower_bound:
        raise DomainError("upper_bound must be >= lower_bound")
    return (rng or random).randint(int(lower_bound), int(upper_bound))


def get_random_pk_value(
    db: Session,
    table_name: str,
    pk_field: str,
    rng: random.Random | None = None,
) -> int:
    """Port of modDAO.GetRandomPkValue using parameterized SQLAlchemy select."""
    model = _TABLE_MODELS.get(table_name)
    if model is None:
        raise DomainError(f"Unknown table: {table_name}")
    pk_attr = _PK_ATTRS.get(pk_field, pk_field)
    column = getattr(model, pk_attr, None)
    if column is None:
        raise DomainError(f"Unknown primary key field: {table_name}.{pk_field}")
    values = [int(v) for v in db.execute(select(column)).scalars().all() if v is not None]
    if not values:
        raise DomainError(f"No rows available in {table_name}.")
    return (rng or random).choice(values)


def get_random_customer_id(db: Session, rng: random.Random | None = None) -> int:
    """Port of modOrders.GetRandomCustomerID."""
    return get_random_pk_value(db, "Customers", "CustomerID", rng=rng)


def get_random_product_id(db: Session, rng: random.Random | None = None) -> int:
    """Port of modOrders.GetRandomProductID."""
    return get_random_pk_value(db, "Products", "ProductID", rng=rng)


def has_field(model_or_table: Any, field_name: str) -> bool:
    """Port of modDAO.HasField without On Error Resume Next."""
    return hasattr(model_or_table, field_name)


def has_property(obj: Any, prop_name: str) -> bool:
    """Port of modDAO.HasProperty without On Error Resume Next."""
    return hasattr(obj, prop_name)


def to_access_date(value: date | datetime) -> str:
    """Port of modGlobal.ToAccessDate (VBA yyyy-mm-dd hh:nn:ss)."""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return f"{value.strftime('%Y-%m-%d')} 00:00:00"
    raise DomainError(f"Unsupported date value: {value!r}")


def string_to_file(base_dir: Path | str, relative_path: str, content: Any) -> Path:
    """Jailed Python replacement for modFiles.StringToFile (no UNC/Windows paths)."""
    root = Path(base_dir).resolve()
    target = (root / relative_path).resolve()
    if not target.is_relative_to(root):
        raise DomainError("Path escapes the allowed artifact directory.")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(str(content), encoding="utf-8")
    return target


def get_windows_user_name(user: Any = None) -> str:
    """Replace Environ$("USERNAME") with OIDC user identity (samaccountname/username)."""
    if user is None:
        return ""
    if isinstance(user, dict):
        raw = user.get("samaccountname") or user.get("username") or ""
        return str(raw)[:255]
    raw = getattr(user, "samaccountname", None) or getattr(user, "username", "")
    return str(raw or "")[:255]


def one_time_processing(db: Session, *, actor: str = "system") -> bool:
    """Port of modGlobal.OneTimeProcessing (no UI status/hourglass calls)."""
    if get_system_setting(db, SystemSettingId.FIRST_TIME_RUN):
        return False
    set_dates_to_current(db, actor=actor)
    save_system_setting(db, SystemSettingId.FIRST_TIME_RUN, True, actor=actor)
    return True


def requery_main_menu(db: Session) -> dict[str, Any]:
    """Port of modGlobal.RequeryMainMenu via server-computed fresh KPI stats."""
    return compute_main_menu_stats(db)


def set_ctrl_currency_format() -> dict[str, Any]:
    """Port of modGlobal.SetCtrlCurrencyFormat as declarative SPEC-07 metadata.

    MS Access design-time control-property edits are retired per ASM-05; the
    shared factory theme formats currency controls consistently instead.
    """
    return {
        "applied": False,
        "handled_by": "SPEC-07 shared factory theme currency formatting",
        "forms": [
            "frmProductDetail",
            "sfrmCustomerDetail_OrderList",
            "sfrmEmployeeDetail_OrderList",
            "sfrmMainMenu_OrderList",
            "sfrmMainMenu_ProductList",
            "sfrmOrderDetails",
            "sfrmOrders_ByCustomer",
            "sfrmOrders_MostRecent",
            "sfrmProductDetail_OrderList",
        ],
        "reports": [
            "rptInvoice",
            "rptSalesByEmployee",
            "rptSalesByProduct",
            "rptSalesByProductQuarterly",
        ],
    }


def get_admin_sub_labels(db: Session) -> dict[str, str]:
    """Port of frmAdmin.UpdateSubLabels live captions."""
    setting_count = int(
        db.execute(select(func.count()).select_from(models.SystemSettings)).scalar_one()
        or 0
    )
    cutoff = _now_naive() - timedelta(days=30)
    internet_count = int(
        db.execute(
            select(func.count())
            .select_from(models.Orders)
            .where(
                models.Orders.employee_id == INTERNET_SALES_EMPLOYEE_ID,
                models.Orders.order_date > cutoff,
            )
        ).scalar_one()
        or 0
    )
    last_reset = get_system_setting(db, SystemSettingId.LAST_RESET_DATE)
    last_reset_text = "" if last_reset is None else str(last_reset)
    return {
        "lblSystemSettingsSub": f"Count: {setting_count}",
        "lblInternetOrdersSub": f"Last 30 days: {internet_count}",
        "lblResetDatesSub": f"Last Reset: {last_reset_text}",
    }


def get_audit_fields_user_name(
    db: Session,
    employee_id: int | None = None,
    *,
    actor: str | None = None,
) -> str:
    """Port of modTableDataMacro.GetAuditFieldsUserName (no TempVars/Windows login)."""
    if actor:
        return actor
    if employee_id is None:
        return "system"
    return get_employee_fnln(db, employee_id)


def has_data_macro(table_or_name: Any) -> bool:
    """Port of modTableDataMacro.HasDataMacro against registered audit data macros."""
    if isinstance(table_or_name, str):
        name = table_or_name
    else:
        name = str(getattr(table_or_name, "name", "") or "")
    return name in AUDITED_TABLES


def add_data_macros() -> list[dict[str, str]]:
    """Port of modTableDataMacro.AddDataMacros: SQLAlchemy audit hooks always installed."""
    return [
        {
            "table": table_name,
            "event": "BeforeChange",
            "handler": "apply_table_data_macro_audit",
        }
        for table_name in AUDITED_TABLES
    ]


class ErrorHandler:
    """Typed replacement for clsErrorHandler (no MsgBox/Windows paths)."""

    def __init__(self, log_path: Path | str | None = None) -> None:
        if log_path is not None:
            self.log_path = Path(log_path)
        else:
            log_dir = Path(os.environ.get("APP_LOG_DIR", "logs"))
            self.log_path = log_dir / "Northwind-Starter.log"

    def handle_error(
        self,
        module_name: str,
        procedure_name: str,
        error: BaseException,
        *,
        error_line: int = 0,
        error_code: int | None = None,
    ) -> str:
        code = error_code if error_code is not None else 0
        if code == 2501:  # Legacy "OpenForm cancelled" is not a real error.
            return ""
        message = "The following error has occurred:\n"
        message += f"{error}\n"
        if error_line:
            message += f"On line {error_line}\n"
        message += f"Error number: {code}"
        self.log_error_to_file(
            str(error), code, error_line, module_name, procedure_name
        )
        return message

    def log_error_to_file(
        self,
        error_text: str,
        error_code: int = 0,
        error_line: int = 0,
        module_name: str = "",
        procedure_name: str = "",
        *,
        actor: str = "unknown",
    ) -> None:
        line_label = "<none>" if error_line == 0 else str(error_line)
        lines = [
            f"Current Time   : {_now_naive().isoformat(sep=' ', timespec='seconds')}",
            f"Module         : {module_name}",
            f"Procedure      : {procedure_name}",
            f"Error String   : {error_text}",
            f"Error Number   : {error_code}",
            f"Error Line     : {line_label}",
            f"User           : {actor}",
            "---------------",
        ]
        try:
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            with self.log_path.open("a", encoding="utf-8") as handle:
                handle.write("\n".join(lines) + "\n")
        except OSError as exc:
            logger.warning("Unable to log VBA-equivalent error: %s", exc)


def error_handler_example() -> None:
    """Port of clsErrorHandler.ErrorHandlerExample (no-op skeleton)."""


def check_customer_delete_allowed(db: Session, customer_id: int) -> bool:
    """Port of frmCustomerDetail.cmdDeleteCustomer/Form_Delete guard."""
    customer = db.get(models.Customers, int(customer_id))
    if customer is None:
        raise DomainError(f"Customer {customer_id} not found.")
    order_count = int(
        db.execute(
            select(func.count())
            .select_from(models.Orders)
            .where(models.Orders.customer_id == int(customer_id))
        ).scalar_one()
        or 0
    )
    return order_count == 0


def delete_customer_if_allowed(
    db: Session,
    customer_id: int,
    *,
    actor: str = "system",
    request_id: str | None = None,
) -> None:
    """Port of frmCustomerDetail.cmdDeleteCustomer_Click."""
    if not check_customer_delete_allowed(db, customer_id):
        raise DomainError(
            "A Customer can only be deleted if they do not have any orders."
        )
    customer = db.get(models.Customers, int(customer_id))
    if customer is None:
        raise DomainError(f"Customer {customer_id} not found.")
    db.delete(customer)
    _record_audit(
        db,
        actor=actor,
        entity_type="CUSTOMERS",
        entity_id=str(customer_id),
        action="DELETE_CUSTOMER",
        changes={"customer_name": customer.customer_name},
        request_id=request_id,
    )
    db.commit()


def customer_after_insert_refresh_targets() -> list[str]:
    """Port of frmCustomerDetail.Form_AfterInsert / frmCustomerList requery."""
    return ["frm_customer_list"]


def login_default_employee_id(
    db: Session, current_employee_id: int | None = None
) -> int:
    """Port of frmLogin.Form_Load default TempVars!UserID = DEFAULT_LOGIN_ID."""
    if (
        current_employee_id is not None
        and db.get(models.Employees, int(current_employee_id)) is not None
    ):
        return int(current_employee_id)
    default_emp = db.get(models.Employees, DEFAULT_LOGIN_ID)
    if default_emp is not None:
        return int(default_emp.employee_id)
    first_id = (
        db.execute(
            select(models.Employees.employee_id).order_by(models.Employees.employee_id)
        )
        .scalars()
        .first()
    )
    if first_id is None:
        raise DomainError("No employees are available for login.")
    return int(first_id)


def login_as_employee(db: Session, employee_id: int | None) -> models.Employees:
    """Port of frmLogin.cmdLogin_Click validation and TempVars!UserID assignment."""
    if employee_id is None:
        raise DomainError(
            "You must select a user to login as.  Please select someone now."
        )
    emp = db.get(models.Employees, int(employee_id))
    if emp is None:
        raise DomainError(
            "You must select a user to login as.  Please select someone now."
        )
    return emp


def startup(
    db: Session,
    username: str | None = None,
    request: Any = None,
) -> dict[str, Any]:
    """Port of modStartup.Startup (server-safe startup decision result)."""
    show_welcome = bool(get_system_setting(db, SystemSettingId.SHOW_WELCOME))
    employee_id = resolve_current_employee_id(db, username or "", request)
    return {
        "show_welcome": show_welcome,
        "employee_id": employee_id,
        "needs_credentials": employee_id is None,
        "app_title": set_app_title(
            db, include_user_name=employee_id is not None, employee_id=employee_id
        ),
    }


# Legacy stub-name wrappers (explicit Session/parameters instead of Access globals).
def mod_dao_get_random_pk_value(
    db: Session, str_table: str, str_pk_field: str, rng: random.Random | None = None
) -> int:
    return get_random_pk_value(db, str_table, str_pk_field, rng=rng)


def mod_dao_has_field(model_or_table: Any, str_field: str) -> bool:
    return has_field(model_or_table, str_field)


def mod_dao_has_property(o: Any, prop_name: str) -> bool:
    return has_property(o, prop_name)


def mod_debug_not_implemented(str_msg: str = "") -> None:
    not_implemented(str_msg)


def mod_files_string_to_file(
    str_path: str, the_string: Any, *, base_dir: Path | str | None = None
) -> str:
    root = Path(base_dir) if base_dir is not None else Path(
        os.environ.get("APP_ARTIFACT_DIR", "artifacts")
    )
    return str(string_to_file(root, str_path, the_string))


def mod_global_get_windows_user_name(user: Any = None) -> str:
    return get_windows_user_name(user)


def mod_global_one_time_processing(db: Session, *, actor: str = "system") -> bool:
    return one_time_processing(db, actor=actor)


def mod_global_requery_main_menu(db: Session) -> dict[str, Any]:
    return requery_main_menu(db)


def mod_global_set_ctrl_currency_format() -> dict[str, Any]:
    return set_ctrl_currency_format()


def mod_global_to_access_date(dt: date | datetime) -> str:
    return to_access_date(dt)


def mod_orders_create_random_orders(
    db: Session, int_order_count: int, *, actor: str, seed: int | None = None
) -> list[int]:
    return create_random_orders(db, int_order_count, actor=actor, seed=seed)


def mod_orders_get_random(
    lng_lower_bound: int,
    lng_upper_bound: int,
    rng: random.Random | None = None,
) -> int:
    return get_random(lng_lower_bound, lng_upper_bound, rng=rng)


def mod_orders_get_random_customer_id(
    db: Session, rng: random.Random | None = None
) -> int:
    return get_random_customer_id(db, rng=rng)


def mod_orders_get_random_product_id(
    db: Session, rng: random.Random | None = None
) -> int:
    return get_random_product_id(db, rng=rng)


def mod_orders_set_dates_to_current(
    db: Session, *, actor: str = "system"
) -> int:
    return set_dates_to_current(db, actor=actor)


def mod_startup_get_system_setting(db: Session, system_setting_id: int) -> Any:
    return get_system_setting(db, int(system_setting_id))


def mod_startup_get_employee_fnln(db: Session, employee_id: int | None) -> str:
    return get_employee_fnln(db, employee_id)


def mod_startup_save_system_setting(
    db: Session,
    system_setting_id: int,
    var_value: Any,
    *,
    actor: str = "system",
) -> models.SystemSettings:
    return save_system_setting(db, int(system_setting_id), var_value, actor=actor)


def mod_startup_set_app_title(
    db: Session, bol_include_user_name: bool, employee_id: int | None = None
) -> str:
    return set_app_title(db, bol_include_user_name, employee_id=employee_id)


def mod_startup_startup(
    db: Session, username: str | None = None, request: Any = None
) -> dict[str, Any]:
    return startup(db, username=username, request=request)


def mod_table_data_macro_add_data_macros() -> list[dict[str, str]]:
    return add_data_macros()


def mod_table_data_macro_get_audit_fields_us(
    db: Session, employee_id: int | None = None, *, actor: str | None = None
) -> str:
    return get_audit_fields_user_name(db, employee_id, actor=actor)


def mod_table_data_macro_has_data_macro(td: Any) -> bool:
    return has_data_macro(td)


def cls_error_handler_error_handler_example() -> None:
    error_handler_example()


def cls_error_handler_class_initialize(log_path: Path | str | None = None) -> str:
    return str(ErrorHandler(log_path).log_path)


def cls_error_handler_handle_error(
    db: Session,
    str_module_name: str,
    str_procedure_name: str,
    error: BaseException | None = None,
) -> str:
    del db
    return ErrorHandler().handle_error(
        str_module_name, str_procedure_name, error or DomainError("Unknown error")
    )


def cls_error_handler_log_error_to_file(
    str_error: str,
    lng_error: int,
    lng_error_line: int,
    str_module_name: str = "",
    str_procedure_name: str = "",
    *,
    log_path: Path | str | None = None,
) -> None:
    ErrorHandler(log_path).log_error_to_file(
        str_error,
        lng_error,
        lng_error_line,
        str_module_name,
        str_procedure_name,
    )


def frm_admin_form_open(db: Session, cancel: int = 0) -> dict[str, str]:
    del cancel
    return get_admin_sub_labels(db)


def frm_admin_update_sub_labels(db: Session) -> dict[str, str]:
    return get_admin_sub_labels(db)


def frm_customer_detail_cmd_delete_customer(
    db: Session, customer_id: int, *, actor: str = "system"
) -> None:
    delete_customer_if_allowed(db, customer_id, actor=actor)


def frm_customer_detail_form_after_insert() -> list[str]:
    return customer_after_insert_refresh_targets()


def frm_customer_detail_form_before_del_conf(
    cancel: int = 0, response: int = 0
) -> tuple[int, int]:
    del response
    return int(cancel), AC_DATA_ERR_CONTINUE


def frm_customer_detail_form_delete(
    db: Session,
    customer_id: int,
    cancel: int = 0,
) -> tuple[int, str | None]:
    if check_customer_delete_allowed(db, customer_id):
        return int(cancel), None
    return 1, "A Customer can only be deleted if they do not have any orders."


def frm_login_form_load(
    db: Session, current_employee_id: int | None = None
) -> int:
    return login_default_employee_id(db, current_employee_id)


def frm_order_details_requery_orders_list() -> dict[str, Any]:
    return {"requery": True, "form_slug": "frm_main_menu", "subform": "sfrmOrders"}


def sfrm_admin_delete_test_data_cmd_remove_t(
    db: Session, *, actor: str = "system"
) -> int:
    return remove_test_data(db, actor=actor)
