# AUTO-GENERATED FROM APP_IR.json by scripts/generate_from_ir.py — DO NOT HAND-EDIT.


from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from typing import Any, ClassVar

from sqlalchemy import (
    BigInteger,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    text,
)
from sqlalchemy.dialects import oracle as oracle_dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SCHEMA_NAME = "ACCESS_NORTHWIND_STARTER_ANTIGRAVITY"


def _utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class AuditFieldLog(Base):
    __tablename__ = "AUDIT_FIELD_LOG"
    __table_args__: ClassVar[Any] = {"schema": SCHEMA_NAME}  # type: ignore[misc]

    id: Mapped[int] = mapped_column("ID", BigInteger().with_variant(Integer(), "sqlite"), Identity(always=False), primary_key=True)
    actor_username: Mapped[str] = mapped_column("ACTOR_USERNAME", String(128), nullable=False)
    app_slug: Mapped[str] = mapped_column("APP_SLUG", String(64), nullable=False)
    entity_type: Mapped[str] = mapped_column("ENTITY_TYPE", String(64), nullable=False)
    entity_id: Mapped[str] = mapped_column("ENTITY_ID", String(128), nullable=False)
    action: Mapped[str] = mapped_column("ACTION", String(32), nullable=False)
    changed_fields_json: Mapped[str] = mapped_column("CHANGED_FIELDS_JSON", Text(), nullable=False)
    request_id: Mapped[str | None] = mapped_column("REQUEST_ID", String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column("CREATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)


class Customers(Base):
    __tablename__ = "CUSTOMERS"
    __table_args__: ClassVar[Any] = (  # type: ignore[misc]
        Index("IX_CUSTOMERS_CUSTOMER_NAME", "CUSTOMER_NAME"),
        Index("IX_CUSTOMERS_PRIMARY_CONTACT_LAST_NAM", "PRIMARY_CONTACT_LAST_NAME"),
        {"schema": SCHEMA_NAME},
    )

    customer_id: Mapped[int] = mapped_column("CUSTOMER_ID", BigInteger().with_variant(Integer(), 'sqlite'), Identity(always=False), primary_key=True, nullable=False)
    customer_name: Mapped[str] = mapped_column("CUSTOMER_NAME", String(50), nullable=False)
    primary_contact_last_name: Mapped[str | None] = mapped_column("PRIMARY_CONTACT_LAST_NAME", String(30), nullable=True)
    primary_contact_first_name: Mapped[str | None] = mapped_column("PRIMARY_CONTACT_FIRST_NAME", String(20), nullable=True)
    primary_contact_job_title: Mapped[str | None] = mapped_column("PRIMARY_CONTACT_JOB_TITLE", String(50), nullable=True)
    primary_contact_email_address: Mapped[str | None] = mapped_column("PRIMARY_CONTACT_EMAIL_ADDRESS", String(255), nullable=True)
    business_phone: Mapped[str | None] = mapped_column("BUSINESS_PHONE", String(20), nullable=True)
    address: Mapped[str] = mapped_column("ADDRESS", String(255), nullable=False)
    city: Mapped[str] = mapped_column("CITY", String(255), nullable=False)
    state: Mapped[str] = mapped_column("STATE", String(2), nullable=False)
    zip: Mapped[str] = mapped_column("ZIP", String(10), nullable=False)
    website: Mapped[str | None] = mapped_column("WEBSITE", String(2048), nullable=True)
    notes: Mapped[str | None] = mapped_column("NOTES", Text(), nullable=True)
    added_by: Mapped[str | None] = mapped_column("ADDED_BY", String(255), nullable=True)
    added_on: Mapped[datetime | None] = mapped_column("ADDED_ON", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True)
    modified_by: Mapped[str | None] = mapped_column("MODIFIED_BY", String(255), nullable=True)
    modified_on: Mapped[datetime | None] = mapped_column("MODIFIED_ON", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True)
    version: Mapped[int] = mapped_column("VERSION", Integer(), nullable=False, default=1, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column("CREATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    created_by: Mapped[str] = mapped_column("CREATED_BY", String(128), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column("UPDATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    updated_by: Mapped[str] = mapped_column("UPDATED_BY", String(128), nullable=False, default="system")


class Employees(Base):
    __tablename__ = "EMPLOYEES"
    __table_args__: ClassVar[Any] = (  # type: ignore[misc]
        Index("IX_EMPLOYEES_FIRST_NAME_LAST_NAME", "FIRST_NAME", "LAST_NAME", unique=True),
        Index("IX_EMPLOYEES_LAST_NAME_FIRST_NAME", "LAST_NAME", "FIRST_NAME", unique=True),
        Index("IX_EMPLOYEES_WINDOWS_USER_NAME", "WINDOWS_USER_NAME", unique=True),
        {"schema": SCHEMA_NAME},
    )

    employee_id: Mapped[int] = mapped_column("EMPLOYEE_ID", BigInteger().with_variant(Integer(), 'sqlite'), Identity(always=False), primary_key=True, nullable=False)
    first_name: Mapped[str] = mapped_column("FIRST_NAME", String(20), nullable=False)
    last_name: Mapped[str] = mapped_column("LAST_NAME", String(30), nullable=False)
    full_name_fnln: Mapped[str | None] = mapped_column("FULL_NAME_FNLN", String(243), nullable=True)
    full_name_lnfn: Mapped[str | None] = mapped_column("FULL_NAME_LNFN", String(243), nullable=True)
    email_address: Mapped[str | None] = mapped_column("EMAIL_ADDRESS", String(255), nullable=True)
    job_title: Mapped[str] = mapped_column("JOB_TITLE", String(50), nullable=False)
    primary_phone: Mapped[str | None] = mapped_column("PRIMARY_PHONE", String(20), nullable=True)
    secondary_phone: Mapped[str | None] = mapped_column("SECONDARY_PHONE", String(20), nullable=True)
    title: Mapped[str | None] = mapped_column("TITLE", String(20), nullable=True)
    notes: Mapped[str | None] = mapped_column("NOTES", Text(), nullable=True)
    windows_user_name: Mapped[str | None] = mapped_column("WINDOWS_USER_NAME", String(50), nullable=True)
    added_by: Mapped[str | None] = mapped_column("ADDED_BY", String(255), nullable=True)
    added_on: Mapped[datetime | None] = mapped_column("ADDED_ON", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True)
    modified_by: Mapped[str | None] = mapped_column("MODIFIED_BY", String(255), nullable=True)
    modified_on: Mapped[datetime | None] = mapped_column("MODIFIED_ON", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True)
    version: Mapped[int] = mapped_column("VERSION", Integer(), nullable=False, default=1, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column("CREATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    created_by: Mapped[str] = mapped_column("CREATED_BY", String(128), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column("UPDATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    updated_by: Mapped[str] = mapped_column("UPDATED_BY", String(128), nullable=False, default="system")


class NorthwindFeatures(Base):
    __tablename__ = "NORTHWIND_FEATURES"
    __table_args__: ClassVar[Any] = {"schema": SCHEMA_NAME}  # type: ignore[misc]

    northwind_features_id: Mapped[int] = mapped_column("NORTHWIND_FEATURES_ID", BigInteger().with_variant(Integer(), 'sqlite'), Identity(always=False), primary_key=True, nullable=False)
    item_name: Mapped[str] = mapped_column("ITEM_NAME", String(255), nullable=False)
    description: Mapped[str | None] = mapped_column("DESCRIPTION", String(255), nullable=True)
    navigation: Mapped[str] = mapped_column("NAVIGATION", String(255), nullable=False)
    learn_more: Mapped[str | None] = mapped_column("LEARN_MORE", String(2048), nullable=True)
    help_keywords: Mapped[str | None] = mapped_column("HELP_KEYWORDS", String(255), nullable=True)
    version: Mapped[int] = mapped_column("VERSION", Integer(), nullable=False, default=1, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column("CREATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    created_by: Mapped[str] = mapped_column("CREATED_BY", String(128), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column("UPDATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    updated_by: Mapped[str] = mapped_column("UPDATED_BY", String(128), nullable=False, default="system")


class OrderDetails(Base):
    __tablename__ = "ORDER_DETAILS"
    __table_args__: ClassVar[Any] = (  # type: ignore[misc]
        Index("IX_ORDER_DETAILS_ORDER_ID", "ORDER_ID"),
        Index("IX_ORDER_DETAILS_PRODUCT_ID", "PRODUCT_ID"),
        Index("IX_ORDER_DETAILS_ORDER_ID_PRODUCT_ID", "ORDER_ID", "PRODUCT_ID", unique=True),
        {"schema": SCHEMA_NAME},
    )

    order_detail_id: Mapped[int] = mapped_column("ORDER_DETAIL_ID", BigInteger().with_variant(Integer(), 'sqlite'), Identity(always=False), primary_key=True, nullable=False)
    order_id: Mapped[int] = mapped_column("ORDER_ID", BigInteger(), ForeignKey("ACCESS_NORTHWIND_STARTER_ANTIGRAVITY.ORDERS.ORDER_ID"), nullable=False)
    product_id: Mapped[int] = mapped_column("PRODUCT_ID", BigInteger(), ForeignKey("ACCESS_NORTHWIND_STARTER_ANTIGRAVITY.PRODUCTS.PRODUCT_ID"), nullable=False)
    quantity: Mapped[int] = mapped_column("QUANTITY", SmallInteger(), nullable=False)
    unit_price: Mapped[Decimal] = mapped_column("UNIT_PRICE", Numeric(19, 4), nullable=False)
    added_by: Mapped[str | None] = mapped_column("ADDED_BY", String(255), nullable=True)
    added_on: Mapped[datetime | None] = mapped_column("ADDED_ON", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True)
    modified_by: Mapped[str | None] = mapped_column("MODIFIED_BY", String(255), nullable=True)
    modified_on: Mapped[datetime | None] = mapped_column("MODIFIED_ON", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True)
    version: Mapped[int] = mapped_column("VERSION", Integer(), nullable=False, default=1, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column("CREATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    created_by: Mapped[str] = mapped_column("CREATED_BY", String(128), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column("UPDATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    updated_by: Mapped[str] = mapped_column("UPDATED_BY", String(128), nullable=False, default="system")


class OrderStatus(Base):
    __tablename__ = "ORDER_STATUS"
    __table_args__: ClassVar[Any] = (  # type: ignore[misc]
        Index("IX_ORDER_STATUS_SORT_ORDER", "SORT_ORDER", unique=True),
        Index("IX_ORDER_STATUS_STATUS_CODE", "STATUS_CODE", unique=True),
        Index("IX_ORDER_STATUS_STATUS_NAME", "STATUS_NAME", unique=True),
        {"schema": SCHEMA_NAME},
    )

    status_id: Mapped[int] = mapped_column("STATUS_ID", BigInteger().with_variant(Integer(), 'sqlite'), Identity(always=False), primary_key=True, nullable=False)
    status_code: Mapped[str] = mapped_column("STATUS_CODE", String(5), nullable=False)
    status_name: Mapped[str] = mapped_column("STATUS_NAME", String(50), nullable=False)
    sort_order: Mapped[int] = mapped_column("SORT_ORDER", SmallInteger(), nullable=False)
    added_by: Mapped[str | None] = mapped_column("ADDED_BY", String(255), nullable=True)
    added_on: Mapped[datetime | None] = mapped_column("ADDED_ON", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True)
    modified_by: Mapped[str | None] = mapped_column("MODIFIED_BY", String(255), nullable=True)
    modified_on: Mapped[datetime | None] = mapped_column("MODIFIED_ON", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True)
    version: Mapped[int] = mapped_column("VERSION", Integer(), nullable=False, default=1, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column("CREATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    created_by: Mapped[str] = mapped_column("CREATED_BY", String(128), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column("UPDATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    updated_by: Mapped[str] = mapped_column("UPDATED_BY", String(128), nullable=False, default="system")


class Orders(Base):
    __tablename__ = "ORDERS"
    __table_args__: ClassVar[Any] = (  # type: ignore[misc]
        Index("IX_ORDERS_CUSTOMER_ID", "CUSTOMER_ID"),
        Index("IX_ORDERS_EMPLOYEE_ID", "EMPLOYEE_ID"),
        Index("IX_ORDERS_STATUS_ID", "STATUS_ID"),
        Index("IX_ORDERS_ORDER_DATE", "ORDER_DATE"),
        {"schema": SCHEMA_NAME},
    )

    order_id: Mapped[int] = mapped_column("ORDER_ID", BigInteger().with_variant(Integer(), 'sqlite'), Identity(always=False), primary_key=True, nullable=False)
    employee_id: Mapped[int] = mapped_column("EMPLOYEE_ID", BigInteger(), ForeignKey("ACCESS_NORTHWIND_STARTER_ANTIGRAVITY.EMPLOYEES.EMPLOYEE_ID"), nullable=False)
    customer_id: Mapped[int] = mapped_column("CUSTOMER_ID", BigInteger(), ForeignKey("ACCESS_NORTHWIND_STARTER_ANTIGRAVITY.CUSTOMERS.CUSTOMER_ID"), nullable=False)
    order_date: Mapped[datetime] = mapped_column("ORDER_DATE", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False)
    shipped_date: Mapped[datetime | None] = mapped_column("SHIPPED_DATE", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True)
    paid_date: Mapped[datetime | None] = mapped_column("PAID_DATE", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True)
    notes: Mapped[str | None] = mapped_column("NOTES", Text(), nullable=True)
    status_id: Mapped[int] = mapped_column("STATUS_ID", BigInteger(), ForeignKey("ACCESS_NORTHWIND_STARTER_ANTIGRAVITY.ORDER_STATUS.STATUS_ID"), nullable=False)
    added_by: Mapped[str | None] = mapped_column("ADDED_BY", String(255), nullable=True)
    added_on: Mapped[datetime | None] = mapped_column("ADDED_ON", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True)
    modified_by: Mapped[str | None] = mapped_column("MODIFIED_BY", String(255), nullable=True)
    modified_on: Mapped[datetime | None] = mapped_column("MODIFIED_ON", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True)
    version: Mapped[int] = mapped_column("VERSION", Integer(), nullable=False, default=1, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column("CREATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    created_by: Mapped[str] = mapped_column("CREATED_BY", String(128), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column("UPDATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    updated_by: Mapped[str] = mapped_column("UPDATED_BY", String(128), nullable=False, default="system")


class Products(Base):
    __tablename__ = "PRODUCTS"
    __table_args__: ClassVar[Any] = (  # type: ignore[misc]
        Index("IX_PRODUCTS_PRODUCT_CODE", "PRODUCT_CODE", unique=True),
        Index("IX_PRODUCTS_PRODUCT_NAME", "PRODUCT_NAME", unique=True),
        {"schema": SCHEMA_NAME},
    )

    product_id: Mapped[int] = mapped_column("PRODUCT_ID", BigInteger().with_variant(Integer(), 'sqlite'), Identity(always=False), primary_key=True, nullable=False)
    product_code: Mapped[str] = mapped_column("PRODUCT_CODE", String(20), nullable=False)
    product_name: Mapped[str] = mapped_column("PRODUCT_NAME", String(50), nullable=False)
    product_description: Mapped[str | None] = mapped_column("PRODUCT_DESCRIPTION", Text(), nullable=True)
    unit_price: Mapped[Decimal] = mapped_column("UNIT_PRICE", Numeric(19, 4), nullable=False)
    added_by: Mapped[str | None] = mapped_column("ADDED_BY", String(255), nullable=True)
    added_on: Mapped[datetime | None] = mapped_column("ADDED_ON", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True)
    modified_by: Mapped[str | None] = mapped_column("MODIFIED_BY", String(255), nullable=True)
    modified_on: Mapped[datetime | None] = mapped_column("MODIFIED_ON", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True)
    version: Mapped[int] = mapped_column("VERSION", Integer(), nullable=False, default=1, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column("CREATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    created_by: Mapped[str] = mapped_column("CREATED_BY", String(128), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column("UPDATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    updated_by: Mapped[str] = mapped_column("UPDATED_BY", String(128), nullable=False, default="system")


class SystemSettings(Base):
    __tablename__ = "SYSTEM_SETTINGS"
    __table_args__: ClassVar[Any] = (  # type: ignore[misc]
        Index("IX_SYSTEM_SETTINGS_SETTING_NAME", "SETTING_NAME", unique=True),
        {"schema": SCHEMA_NAME},
    )

    setting_id: Mapped[int] = mapped_column("SETTING_ID", BigInteger().with_variant(Integer(), 'sqlite'), Identity(always=False), primary_key=True, nullable=False)
    setting_name: Mapped[str] = mapped_column("SETTING_NAME", String(50), nullable=False)
    setting_value: Mapped[str | None] = mapped_column("SETTING_VALUE", String(255), nullable=True)
    notes: Mapped[str | None] = mapped_column("NOTES", String(255), nullable=True)
    version: Mapped[int] = mapped_column("VERSION", Integer(), nullable=False, default=1, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column("CREATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    created_by: Mapped[str] = mapped_column("CREATED_BY", String(128), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column("UPDATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    updated_by: Mapped[str] = mapped_column("UPDATED_BY", String(128), nullable=False, default="system")


class Welcome(Base):
    __tablename__ = "WELCOME"
    __table_args__: ClassVar[Any] = {"schema": SCHEMA_NAME}  # type: ignore[misc]

    id: Mapped[int] = mapped_column("ID", BigInteger().with_variant(Integer(), 'sqlite'), Identity(always=False), primary_key=True, nullable=False)
    welcome: Mapped[str | None] = mapped_column("WELCOME", Text(), nullable=True)
    about: Mapped[str | None] = mapped_column("ABOUT", Text(), nullable=True)
    learn: Mapped[str | None] = mapped_column("LEARN", Text(), nullable=True)
    data_macro: Mapped[str | None] = mapped_column("DATA_MACRO", Text(), nullable=True)
    version: Mapped[int] = mapped_column("VERSION", Integer(), nullable=False, default=1, server_default=text("1"))
    created_at: Mapped[datetime] = mapped_column("CREATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    created_by: Mapped[str] = mapped_column("CREATED_BY", String(128), nullable=False, default="system")
    updated_at: Mapped[datetime] = mapped_column("UPDATED_AT", DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False, default=_utc_now)
    updated_by: Mapped[str] = mapped_column("UPDATED_BY", String(128), nullable=False, default="system")


MODEL_REGISTRY: dict[str, type[Base]] = {
    "customers": Customers,
    "employees": Employees,
    "northwind_features": NorthwindFeatures,
    "order_details": OrderDetails,
    "order_status": OrderStatus,
    "orders": Orders,
    "products": Products,
    "system_settings": SystemSettings,
    "welcome": Welcome,
}
