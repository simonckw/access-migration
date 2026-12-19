"""Domain business services & ported VBA logic (never overwritten by regeneration)."""

from .vba_stubs_gen import *  # noqa: I001

# === CUSTOM_EXTENSIONS ===

import datetime as dt
import logging
import random
from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN, Decimal
from enum import IntEnum
from pathlib import Path
from typing import Any

from sqlalchemy import CursorResult, delete, event, func, select
from sqlalchemy.orm import Session
from typing import cast

from .. import models

logger = logging.getLogger("northwind_starter_antigravity.domain_service")

APP_NAME = "Northwind Traders Starter Edition"
APP_VERSION = "2.5"
INTERNET_SALES_EMPLOYEE_ID = 10
DEFAULT_LOGIN_ID = 2

SEED_MAX_CUSTOMER_ID = 8
SEED_MAX_PRODUCT_ID = 45
SEED_MAX_EMPLOYEE_ID = 10

TWO_PLACES = Decimal("0.01")


class OrderStatusEnum(IntEnum):
    """Matches MS Access modGlobal.enumOrderStatus & OrderStatus table."""

    CLOSED = 1
    INVOICED = 2
    NEW = 3
    SHIPPED = 4
    PAID = 5


class SystemSettingEnum(IntEnum):
    """Matches MS Access modGlobal.enumSystemSettings & SystemSettings table."""

    TAX_RATE = 1
    LAST_RESET_DATE = 4
    SHOW_WELCOME = 5
    FIRST_TIME_RUN = 6


class DomainError(Exception):
    """Typed business-rule violation mapped to HTTP 400/409/422 in router.py."""

    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


@dataclass(frozen=True)
class InvoiceTotals:
    subtotal: Decimal
    tax_rate: Decimal
    tax_amount: Decimal
    grand_total: Decimal


@dataclass(frozen=True)
class AdminSummary:
    settings_count: int
    internet_orders_30d: int
    last_reset_date: dt.date | None


@dataclass(frozen=True)
class OrderActionResult:
    order_id: int
    status_id: int
    status_name: str
    shipped_date: dt.datetime | None
    paid_date: dt.datetime | None
    message: str


@dataclass(frozen=True)
class RemoveTestDataResult:
    deleted_order_details: int
    deleted_orders: int
    deleted_customers: int
    deleted_products: int
    deleted_employees: int
    message: str


def bankers_round(value: Decimal, places: Decimal = TWO_PLACES) -> Decimal:
    """Match VBA Round() Banker's Rounding (ROUND_HALF_EVEN) per SPEC-06."""
    return value.quantize(places, rounding=ROUND_HALF_EVEN)


def to_access_date(value: dt.datetime | dt.date) -> str:
    """Port of modGlobal.ToAccessDate -> yyyy-mm-dd HH:MM:SS."""
    if isinstance(value, dt.datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return dt.datetime.combine(value, dt.time.min).strftime("%Y-%m-%d %H:%M:%S")


def get_random_int(lower_bound: int, upper_bound: int, rng: random.Random | None = None) -> int:
    """Port of modOrders.GetRandom inclusive integer range."""
    if upper_bound < lower_bound:
        raise DomainError("upper_bound must be >= lower_bound", status_code=400)
    gen = rng or random
    return gen.randint(lower_bound, upper_bound)


def _parse_date_value(raw: str | None) -> dt.date | None:
    if not raw or not str(raw).strip():
        return None
    s = str(raw).strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%m/%d/%Y %H:%M:%S", "%m/%d/%Y"):
        try:
            return dt.datetime.strptime(s[:19], fmt).date()
        except ValueError:
            continue
    return None


def _parse_bool_value(raw: Any) -> bool:
    if isinstance(raw, bool):
        return raw
    return str(raw or "").strip().lower() in ("-1", "1", "true", "yes", "on")


def get_system_setting(db: Session, setting_id: int | SystemSettingEnum) -> Any:
    """Port of modStartup.GetSystemSetting with typed conversion."""
    sid = int(setting_id)
    row = db.get(models.SystemSettings, sid)
    if row is None:
        return None
    raw = row.setting_value
    if sid == SystemSettingEnum.TAX_RATE:
        return (Decimal(str(raw or "0")) / Decimal(1000)).normalize()
    if sid == SystemSettingEnum.LAST_RESET_DATE:
        return _parse_date_value(raw)
    if sid in (SystemSettingEnum.SHOW_WELCOME, SystemSettingEnum.FIRST_TIME_RUN):
        return _parse_bool_value(raw)
    return raw


def save_system_setting(
    db: Session,
    setting_id: int | SystemSettingEnum,
    value: Any,
    *,
    commit: bool = True,
) -> models.SystemSettings:
    """Port of modStartup.SaveSystemSetting using parameterized ORM update."""
    sid = int(setting_id)
    row = db.get(models.SystemSettings, sid)
    if row is None:
        raise DomainError(f"System setting {sid} not found.", status_code=404)
    if sid == SystemSettingEnum.LAST_RESET_DATE and isinstance(value, (dt.date, dt.datetime)):
        stored = to_access_date(value)
    elif sid in (SystemSettingEnum.SHOW_WELCOME, SystemSettingEnum.FIRST_TIME_RUN):
        stored = "-1" if _parse_bool_value(value) else "0"
    else:
        stored = str(value)
    row.setting_value = stored
    if commit:
        db.commit()
        db.refresh(row)
    return row


def get_employee_fnln(db: Session, employee_id: int) -> str:
    """Port of modStartup.Get_EmployeeFNLN."""
    emp = db.get(models.Employees, int(employee_id))
    if emp is None:
        return "Error Employee Not Found"
    if emp.full_name_fnln:
        return emp.full_name_fnln
    return f"{emp.first_name or ''} {emp.last_name or ''}".strip() or "Error Employee Not Found"


def format_app_title(db: Session, *, employee_id: int | None = None) -> str:
    """Port of modStartup.SetAppTitle."""
    base = f"{APP_NAME}  {APP_VERSION}"
    if employee_id is None:
        return base
    return f"{base}     {get_employee_fnln(db, employee_id)}"


def validate_order_dates(
    order_date: dt.datetime | dt.date | None,
    shipped_date: dt.datetime | dt.date | None,
    paid_date: dt.datetime | dt.date | None,
) -> None:
    """Enforce legacy Orders ValidationRule: [ShippedDate]>=DateValue([OrderDate]) And [PaidDate]>=DateValue([OrderDate])."""
    if order_date is None:
        return
    od_day = order_date.date() if isinstance(order_date, dt.datetime) else order_date
    if shipped_date is not None:
        sd_day = shipped_date.date() if isinstance(shipped_date, dt.datetime) else shipped_date
        if sd_day < od_day:
            raise DomainError(
                f"Shipped Date ({sd_day}) must be on or after Order Date ({od_day}).",
                status_code=422,
            )
    if paid_date is not None:
        pd_day = paid_date.date() if isinstance(paid_date, dt.datetime) else paid_date
        if pd_day < od_day:
            raise DomainError(
                f"Paid Date ({pd_day}) must be on or after Order Date ({od_day}).",
                status_code=422,
            )


def _status_name(db: Session, status_id: int) -> str:
    row = db.get(models.OrderStatus, status_id)
    return row.status_name if row is not None and row.status_name else str(status_id)


def invoice_order(db: Session, order_id: int, *, actor: str = "system") -> OrderActionResult:
    """Port of frmOrderDetails '1: Create Invoice' embedded macro."""
    order = db.get(models.Orders, order_id)
    if order is None:
        raise DomainError(f"Order #{order_id} not found.", status_code=404)
    line_count = int(
        db.execute(
            select(func.count(models.OrderDetails.order_detail_id)).where(
                models.OrderDetails.order_id == order_id
            )
        ).scalar_one()
    )
    if line_count == 0:
        raise DomainError(
            "First enter the order and line items. Then you can invoice it.",
            status_code=422,
        )
    if order.status_id == OrderStatusEnum.CLOSED:
        raise DomainError("Cannot invoice an order that is already Closed.", status_code=422)
    order.status_id = int(OrderStatusEnum.INVOICED)
    order.modified_by = actor
    order.modified_on = dt.datetime.now().replace(microsecond=0)
    db.commit()
    db.refresh(order)
    return OrderActionResult(
        order_id=order.order_id,
        status_id=order.status_id,
        status_name=_status_name(db, order.status_id),
        shipped_date=order.shipped_date,
        paid_date=order.paid_date,
        message=f"Order #{order.order_id} marked Invoiced.",
    )


def ship_order(
    db: Session,
    order_id: int,
    *,
    actor: str = "system",
    shipped_date: dt.datetime | None = None,
) -> OrderActionResult:
    """Port of frmOrderDetails.cmdShipOrder_Click."""
    order = db.get(models.Orders, order_id)
    if order is None:
        raise DomainError(f"Order #{order_id} not found.", status_code=404)
    eff_ship = shipped_date or dt.datetime.combine(dt.date.today(), dt.time.min)
    validate_order_dates(order.order_date, eff_ship, order.paid_date)
    order.shipped_date = eff_ship
    order.status_id = int(OrderStatusEnum.SHIPPED)
    order.modified_by = actor
    order.modified_on = dt.datetime.now().replace(microsecond=0)
    db.commit()
    db.refresh(order)
    return OrderActionResult(
        order_id=order.order_id,
        status_id=order.status_id,
        status_name=_status_name(db, order.status_id),
        shipped_date=order.shipped_date,
        paid_date=order.paid_date,
        message=f"Order #{order.order_id} marked Shipped on {eff_ship.date()}.",
    )


def receive_payment(
    db: Session,
    order_id: int,
    *,
    actor: str = "system",
    paid_date: dt.datetime | None = None,
) -> OrderActionResult:
    """Port of frmOrderDetails.cmdReceivePayment_Click."""
    order = db.get(models.Orders, order_id)
    if order is None:
        raise DomainError(f"Order #{order_id} not found.", status_code=404)
    eff_paid = paid_date or dt.datetime.combine(dt.date.today(), dt.time.min)
    validate_order_dates(order.order_date, order.shipped_date, eff_paid)
    order.paid_date = eff_paid
    order.status_id = int(OrderStatusEnum.PAID)
    order.modified_by = actor
    order.modified_on = dt.datetime.now().replace(microsecond=0)
    db.commit()
    db.refresh(order)
    return OrderActionResult(
        order_id=order.order_id,
        status_id=order.status_id,
        status_name=_status_name(db, order.status_id),
        shipped_date=order.shipped_date,
        paid_date=order.paid_date,
        message=f"Payment received for Order #{order.order_id} on {eff_paid.date()}.",
    )


def close_order(db: Session, order_id: int, *, actor: str = "system") -> OrderActionResult:
    """Port of frmOrderDetails '4: Close Order' embedded macro."""
    order = db.get(models.Orders, order_id)
    if order is None:
        raise DomainError(f"Order #{order_id} not found.", status_code=404)
    order.status_id = int(OrderStatusEnum.CLOSED)
    order.modified_by = actor
    order.modified_on = dt.datetime.now().replace(microsecond=0)
    db.commit()
    db.refresh(order)
    return OrderActionResult(
        order_id=order.order_id,
        status_id=order.status_id,
        status_name=_status_name(db, order.status_id),
        shipped_date=order.shipped_date,
        paid_date=order.paid_date,
        message="The order is closed.",
    )


def delete_order(db: Session, order_id: int, *, actor: str = "system") -> None:
    """Port of frmOrderDetails.cmdDeleteOrder_Click guard."""
    order = db.get(models.Orders, order_id)
    if order is None:
        raise DomainError(f"Order #{order_id} not found.", status_code=404)
    if order.status_id not in (OrderStatusEnum.NEW, OrderStatusEnum.INVOICED):
        raise DomainError(
            "An order can only be deleted before it is Shipped or Closed.",
            status_code=422,
        )
    db.execute(delete(models.OrderDetails).where(models.OrderDetails.order_id == order_id))
    db.delete(order)
    db.commit()
    logger.info("Deleted order %s by actor=%s", order_id, actor)


def delete_customer(db: Session, customer_id: int, *, actor: str = "system") -> None:
    """Port of frmCustomerDetail.cmdDeleteCustomer_Click guard."""
    cust = db.get(models.Customers, customer_id)
    if cust is None:
        raise DomainError(f"Customer #{customer_id} not found.", status_code=404)
    order_count = int(
        db.execute(
            select(func.count(models.Orders.order_id)).where(
                models.Orders.customer_id == customer_id
            )
        ).scalar_one()
    )
    if order_count > 0:
        raise DomainError(
            "A Customer can only be deleted if they do not have any orders.",
            status_code=422,
        )
    db.delete(cust)
    db.commit()
    logger.info("Deleted customer %s by actor=%s", customer_id, actor)


def delete_product(db: Session, product_id: int, *, actor: str = "system") -> None:
    """Port of frmProductDetail Delete Product guard."""
    prod = db.get(models.Products, product_id)
    if prod is None:
        raise DomainError(f"Product #{product_id} not found.", status_code=404)
    detail_count = int(
        db.execute(
            select(func.count(models.OrderDetails.order_detail_id)).where(
                models.OrderDetails.product_id == product_id
            )
        ).scalar_one()
    )
    if detail_count > 0:
        raise DomainError(
            "A Product cannot be deleted while referenced by existing order line items.",
            status_code=422,
        )
    db.delete(prod)
    db.commit()
    logger.info("Deleted product %s by actor=%s", product_id, actor)


def compute_invoice_totals(
    lines: list[dict[str, Any]],
    tax_rate: Decimal = Decimal(0),
) -> InvoiceTotals:
    """Compute invoice subtotal, tax, and grand total with Banker's Rounding (ROUND_HALF_EVEN)."""
    subtotal = Decimal("0.00")
    for ln in lines:
        qty = Decimal(str(ln.get("quantity") or 0))
        unit_price = Decimal(str(ln.get("unit_price") or 0))
        subtotal += bankers_round(qty * unit_price)
    tax_amount = bankers_round(subtotal * tax_rate)
    grand_total = bankers_round(subtotal + tax_amount)
    return InvoiceTotals(
        subtotal=subtotal,
        tax_rate=tax_rate,
        tax_amount=tax_amount,
        grand_total=grand_total,
    )


def get_admin_summary(db: Session) -> AdminSummary:
    """Port of frmAdmin.UpdateSubLabels."""
    settings_count = int(
        db.execute(select(func.count(models.SystemSettings.setting_id))).scalar_one()
    )
    cutoff = dt.datetime.combine(dt.date.today() - dt.timedelta(days=30), dt.time.min)
    internet_orders_30d = int(
        db.execute(
            select(func.count(models.Orders.order_id)).where(
                models.Orders.employee_id == INTERNET_SALES_EMPLOYEE_ID,
                models.Orders.order_date > cutoff,
            )
        ).scalar_one()
    )
    last_reset = get_system_setting(db, SystemSettingEnum.LAST_RESET_DATE)
    return AdminSummary(
        settings_count=settings_count,
        internet_orders_30d=internet_orders_30d,
        last_reset_date=last_reset if isinstance(last_reset, dt.date) else None,
    )


def create_random_orders(
    db: Session,
    order_count: int,
    *,
    actor: str = "system",
    rng: random.Random | None = None,
) -> list[int]:
    """Port of modOrders.CreateRandomOrders (1..5 simulated internet orders)."""
    if order_count < 1 or order_count > 5:
        raise DomainError("Please enter a number between 1 and 5.", status_code=422)
    customer_ids = list(db.execute(select(models.Customers.customer_id)).scalars().all())
    products = list(db.execute(select(models.Products)).scalars().all())
    if not customer_ids or not products:
        raise DomainError("Customers and Products must exist before generating orders.", status_code=422)

    emp = db.get(models.Employees, INTERNET_SALES_EMPLOYEE_ID)
    if emp is None:
        first_emp = db.execute(select(models.Employees.employee_id)).scalars().first()
        if first_emp is None:
            raise DomainError("No Employees found.", status_code=422)
        internet_emp_id = int(first_emp)
    else:
        internet_emp_id = INTERNET_SALES_EMPLOYEE_ID

    gen = rng or random
    now = dt.datetime.now().replace(microsecond=0)
    created_ids: list[int] = []

    for _ in range(order_count):
        order = models.Orders(
            employee_id=internet_emp_id,
            customer_id=gen.choice(customer_ids),
            order_date=now,
            status_id=int(OrderStatusEnum.NEW),
            notes="Internet Order",
            added_by=actor,
            added_on=now,
            modified_by=actor,
            modified_on=now,
        )
        db.add(order)
        db.flush()
        created_ids.append(int(order.order_id))

        # VBA: intDetails = GetRandom(2, 5); For intDetail = 2 To intDetails (1..4 distinct items)
        line_count = min(len(products), get_random_int(1, 4, rng=rng))
        chosen_products = gen.sample(products, k=line_count)
        for prod in chosen_products:
            detail = models.OrderDetails(
                order_id=order.order_id,
                product_id=prod.product_id,
                quantity=get_random_int(5, 50, rng=rng),
                unit_price=prod.unit_price or Decimal("0.00"),
                added_by=actor,
                added_on=now,
                modified_by=actor,
                modified_on=now,
            )
            db.add(detail)

    db.commit()
    return created_ids


def set_dates_to_current(
    db: Session,
    *,
    today: dt.date | None = None,
    actor: str = "system",
) -> int:
    """Port of modOrders.SetDatesToCurrent — shifts order/audit dates forward to today."""
    ref_today = today or dt.date.today()
    max_order_date = db.execute(select(func.max(models.Orders.order_date))).scalar_one()
    if max_order_date is None:
        save_system_setting(db, SystemSettingEnum.LAST_RESET_DATE, ref_today, commit=True)
        return 0
    max_day = max_order_date.date() if isinstance(max_order_date, dt.datetime) else max_order_date
    delta_days = (ref_today - max_day).days
    if delta_days <= 0:
        save_system_setting(db, SystemSettingEnum.LAST_RESET_DATE, ref_today, commit=True)
        return 0

    delta = dt.timedelta(days=delta_days)
    # Shift Orders date fields in a single pass preserving ShippedDate/PaidDate >= OrderDate
    for order in db.execute(select(models.Orders)).scalars().all():
        if order.order_date is not None:
            order.order_date = order.order_date + delta
        if order.shipped_date is not None:
            order.shipped_date = order.shipped_date + delta
        if order.paid_date is not None:
            order.paid_date = order.paid_date + delta
        if order.added_on is not None:
            order.added_on = order.added_on + delta
        if order.modified_on is not None:
            order.modified_on = order.modified_on + delta

    audit_models: tuple[Any, ...] = (
        models.Customers,
        models.Employees,
        models.OrderDetails,
        models.OrderStatus,
        models.Products,
    )
    for model_cls in audit_models:
        for obj in db.execute(select(model_cls)).scalars().all():
            added_val = getattr(obj, "added_on", None)
            if isinstance(added_val, dt.datetime):
                obj.added_on = added_val + delta
            mod_val = getattr(obj, "modified_on", None)
            if isinstance(mod_val, dt.datetime):
                obj.modified_on = mod_val + delta

    save_system_setting(db, SystemSettingEnum.LAST_RESET_DATE, ref_today, commit=False)
    db.commit()
    logger.info("Shifted dates by %d days (actor=%s)", delta_days, actor)
    return delta_days


def remove_test_data(db: Session, *, actor: str = "system") -> RemoveTestDataResult:
    """Port of sfrmAdmin_DeleteTestData.cmdRemoveTestData_Click (FK-safe transactional delete)."""
    test_order_ids = list(
        db.execute(
            select(models.Orders.order_id).where(
                (models.Orders.employee_id > SEED_MAX_EMPLOYEE_ID)
                | (models.Orders.customer_id > SEED_MAX_CUSTOMER_ID)
            )
        )
        .scalars()
        .all()
    )
    del_details = 0
    if test_order_ids:
        res = cast(
            CursorResult[Any],
            db.execute(
                delete(models.OrderDetails).where(models.OrderDetails.order_id.in_(test_order_ids))
            ),
        )
        del_details += int(res.rowcount or 0)
    res_p = cast(
        CursorResult[Any],
        db.execute(
            delete(models.OrderDetails).where(models.OrderDetails.product_id > SEED_MAX_PRODUCT_ID)
        ),
    )
    del_details += int(res_p.rowcount or 0)

    del_orders = 0
    if test_order_ids:
        res_o = cast(
            CursorResult[Any],
            db.execute(delete(models.Orders).where(models.Orders.order_id.in_(test_order_ids))),
        )
        del_orders = int(res_o.rowcount or 0)

    del_customers = int(
        cast(
            CursorResult[Any],
            db.execute(
                delete(models.Customers).where(models.Customers.customer_id > SEED_MAX_CUSTOMER_ID)
            ),
        ).rowcount
        or 0
    )
    del_products = int(
        cast(
            CursorResult[Any],
            db.execute(
                delete(models.Products).where(models.Products.product_id > SEED_MAX_PRODUCT_ID)
            ),
        ).rowcount
        or 0
    )
    del_employees = int(
        cast(
            CursorResult[Any],
            db.execute(
                delete(models.Employees).where(models.Employees.employee_id > SEED_MAX_EMPLOYEE_ID)
            ),
        ).rowcount
        or 0
    )

    show_welcome = db.get(models.SystemSettings, int(SystemSettingEnum.SHOW_WELCOME))
    if show_welcome is not None:
        show_welcome.setting_value = "-1"

    db.commit()
    logger.info("Removed test data by actor=%s", actor)
    return RemoveTestDataResult(
        deleted_order_details=del_details,
        deleted_orders=del_orders,
        deleted_customers=del_customers,
        deleted_products=del_products,
        deleted_employees=del_employees,
        message=(
            f"Test data removed: {del_orders} order(s), {del_details} line item(s), "
            f"{del_customers} customer(s), {del_products} product(s), {del_employees} employee(s)."
        ),
    )


# ---------------------------------------------------------------------------
# Table Data Macro BeforeChange ORM Hooks (tdmacros/*.xml for 6 tables)
# ---------------------------------------------------------------------------
_DATA_MACRO_MODELS = (
    models.Customers,
    models.Employees,
    models.OrderDetails,
    models.OrderStatus,
    models.Orders,
    models.Products,
)
_HOOKS_REGISTERED = False


def _stamp_before_insert(_mapper: Any, _connection: Any, target: Any) -> None:
    now = dt.datetime.now().replace(microsecond=0)
    actor = getattr(target, "added_by", None) or getattr(target, "created_by", None) or "system"
    if hasattr(target, "added_by") and not target.added_by:
        target.added_by = actor
    if hasattr(target, "added_on") and target.added_on is None:
        target.added_on = now
    if hasattr(target, "modified_by") and not target.modified_by:
        target.modified_by = actor
    if hasattr(target, "modified_on") and target.modified_on is None:
        target.modified_on = now
    if isinstance(target, models.Employees):
        fn = (target.first_name or "").strip()
        ln = (target.last_name or "").strip()
        if not target.full_name_fnln and (fn or ln):
            target.full_name_fnln = f"{fn} {ln}".strip()
        if not target.full_name_lnfn and (fn or ln):
            target.full_name_lnfn = f"{ln}, {fn}".strip(", ")
    if isinstance(target, models.Orders):
        validate_order_dates(target.order_date, target.shipped_date, target.paid_date)


def _stamp_before_update(_mapper: Any, _connection: Any, target: Any) -> None:
    now = dt.datetime.now().replace(microsecond=0)
    actor = getattr(target, "modified_by", None) or getattr(target, "updated_by", None) or "system"
    if hasattr(target, "modified_by"):
        target.modified_by = actor
    if hasattr(target, "modified_on"):
        target.modified_on = now
    if isinstance(target, models.Employees):
        fn = (target.first_name or "").strip()
        ln = (target.last_name or "").strip()
        if fn or ln:
            target.full_name_fnln = f"{fn} {ln}".strip()
            target.full_name_lnfn = f"{ln}, {fn}".strip(", ")
    if isinstance(target, models.Orders):
        validate_order_dates(target.order_date, target.shipped_date, target.paid_date)


def register_audit_hooks() -> None:
    """Idempotently attach SQLAlchemy BeforeChange listeners replicating tdmacros/*.xml."""
    global _HOOKS_REGISTERED
    if _HOOKS_REGISTERED:
        return
    for model_cls in _DATA_MACRO_MODELS:
        event.listen(model_cls, "before_insert", _stamp_before_insert)
        event.listen(model_cls, "before_update", _stamp_before_update)
    _HOOKS_REGISTERED = True


register_audit_hooks()


# ---------------------------------------------------------------------------
# Direct ports for vba_stubs_gen facade signatures (SPEC-06)
# ---------------------------------------------------------------------------
def mod_dao_has_field(td: Any, str_field: str) -> bool:  # type: ignore[no-redef]
    return hasattr(td, str_field) or (isinstance(td, dict) and str_field in td)


def mod_dao_has_property(o: Any, prop_name: str) -> bool:  # type: ignore[no-redef]
    return hasattr(o, prop_name) or (isinstance(o, dict) and prop_name in o)


def mod_debug_not_implemented(str_msg: str | None = None) -> None:  # type: ignore[no-redef]
    logger.warning("Feature not yet implemented: %s", str_msg or "")


def mod_files_string_to_file(str_path: str, the_string: Any) -> None:  # type: ignore[no-redef]
    target = Path(str_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(str(the_string or ""), encoding="utf-8")


def mod_global_get_windows_user_name(samaccountname: str = "dev_user") -> str:  # type: ignore[no-redef]
    return samaccountname[:255]


def mod_global_to_access_date(dt_val: dt.datetime) -> str:  # type: ignore[no-redef]
    return to_access_date(dt_val)


def mod_orders_get_random(lng_lower_bound: int, lng_upper_bound: int) -> int:  # type: ignore[no-redef]
    return get_random_int(lng_lower_bound, lng_upper_bound)


def mod_table_data_macro_get_audit_fields_us(samaccountname: str = "dev_user") -> str:  # type: ignore[no-redef]
    return samaccountname[:255]


def mod_table_data_macro_has_data_macro(td: Any) -> bool:  # type: ignore[no-redef]
    return td in _DATA_MACRO_MODELS


def cls_error_handler_handle_error(str_module_name: str, str_procedure_name: str) -> None:  # type: ignore[no-redef]
    logger.error("Handled domain error in %s.%s", str_module_name, str_procedure_name)


def cls_error_handler_log_error_to_file(  # type: ignore[no-redef]
    str_error: str,
    lng_error: int,
    lng_error_line: int,
    str_module_name: str,
    str_procedure_name: str,
) -> None:
    line_label = "<none>" if lng_error_line == 0 else str(lng_error_line)
    logger.error(
        "Error [%s] in %s.%s (line %s): %s",
        lng_error,
        str_module_name,
        str_procedure_name,
        line_label,
        str_error,
    )


def _format_time_ago(latest_dt: dt.datetime | None) -> str:
    if latest_dt is None:
        return "No orders yet."
    now = dt.datetime.now().replace(microsecond=0)
    delta = now - latest_dt
    days = max(0, delta.days)
    if days >= 2:
        return f"Last new: {days} days ago."
    if days == 1:
        return "Last new: 1 day ago."
    hours = max(1, delta.seconds // 3600)
    return f"Last new: {hours} hour{'s' if hours != 1 else ''} ago."


def get_form_context(
    db: Session,
    form_slug: str,
    _user: Any,
    _request: Any,
    _record: dict[str, Any],
) -> dict[str, Any]:
    """Compute live KPI labels for frmMainMenu & frmAdmin (macMainMenu_UpdateSubs / UpdateSubLabels)."""
    if form_slug == "frm_main_menu":
        open_orders = int(
            db.execute(
                select(func.count(models.Orders.order_id)).where(
                    models.Orders.status_id != int(OrderStatusEnum.CLOSED)
                )
            ).scalar_one()
        )
        latest_order_dt = db.execute(select(func.max(models.Orders.order_date))).scalar_one()
        all_customers = int(
            db.execute(select(func.count(models.Customers.customer_id))).scalar_one()
        )
        active_customers = int(
            db.execute(
                select(func.count(func.distinct(models.Orders.customer_id))).where(
                    models.Orders.status_id != int(OrderStatusEnum.CLOSED)
                )
            ).scalar_one()
        )
        emp_count = int(
            db.execute(select(func.count(models.Employees.employee_id))).scalar_one()
        )
        prod_count = int(
            db.execute(select(func.count(models.Products.product_id))).scalar_one()
        )
        from .. import queries as _queries

        _, _tw_rows, _tw_err = _queries.execute_saved_query_ext(
            db, "qry_distinct_products_this_week", limit=5000
        )
        sold_week = len(_tw_rows) if _tw_err is None else 0
        return {
            "extra": {
                "lbl_orders_sub": f"Open: {open_orders}",
                "lbl_add_order_sub": _format_time_ago(latest_order_dt),
                "lbl_customers_sub": f"All: {all_customers}, with Open Orders: {active_customers}",
                "lbl_employees_sub": f"Count: {emp_count}",
                "lbl_products_sub": f"Count: {prod_count}, Sold this week: {sold_week}",
            }
        }
    if form_slug == "frm_order_details":
        sid = _record.get("status_id")
        if sid is not None and str(sid).isdigit():
            return {"defaults": {"status_name": _status_name(db, int(sid))}}
        return {}
    if form_slug == "sfrm_main_menu_order_list":
        cookie_emp = (
            getattr(_request, "cookies", {}).get("nw_employee_id")
            if _request is not None
            else None
        )
        eff_emp = int(cookie_emp) if cookie_emp and str(cookie_emp).isdigit() else DEFAULT_LOGIN_ID
        return {"extra": {"current_employee_id": eff_emp}}
    if form_slug == "frm_admin":
        summary = get_admin_summary(db)
        last_reset_txt = (
            summary.last_reset_date.strftime("%Y-%m-%d")
            if summary.last_reset_date
            else "Never"
        )
        return {
            "extra": {
                "lbl_system_settings_sub": f"Count: {summary.settings_count}",
                "lbl_internet_orders_sub": f"Last 30 days: {summary.internet_orders_30d}",
                "lbl_reset_dates_sub": f"Last Reset: {last_reset_txt}",
            }
        }
    if form_slug == "frm_login":
        return {"defaults": {"cbo_employee": str(DEFAULT_LOGIN_ID)}}
    return {}
