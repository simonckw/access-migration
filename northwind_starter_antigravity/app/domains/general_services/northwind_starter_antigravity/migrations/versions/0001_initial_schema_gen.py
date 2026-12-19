# AUTO-GENERATED FROM APP_IR.json by scripts/generate_from_ir.py — DO NOT HAND-EDIT.


"""Initial deterministic schema migration (SPEC-01 Oracle Dev / OceanBase Oracle Mode)."""

from __future__ import annotations

import sqlalchemy as sa
from sqlalchemy.dialects import oracle as oracle_dialect

from alembic import op

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None
SCHEMA_NAME = "ACCESS_NORTHWIND_STARTER_ANTIGRAVITY"


def upgrade() -> None:
    op.create_table(
        "AUDIT_FIELD_LOG",
        sa.Column("ID", sa.BigInteger(), sa.Identity(always=False), primary_key=True),
        sa.Column("ACTOR_USERNAME", sa.String(128), nullable=False),
        sa.Column("APP_SLUG", sa.String(64), nullable=False),
        sa.Column("ENTITY_TYPE", sa.String(64), nullable=False),
        sa.Column("ENTITY_ID", sa.String(128), nullable=False),
        sa.Column("ACTION", sa.String(32), nullable=False),
        sa.Column("CHANGED_FIELDS_JSON", sa.Text(), nullable=False),
        sa.Column("REQUEST_ID", sa.String(64), nullable=True),
        sa.Column("CREATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        schema=SCHEMA_NAME,
    )
    op.create_table(
        "CUSTOMERS",
        sa.Column("CUSTOMER_ID", sa.BigInteger(), sa.Identity(always=False), primary_key=True, nullable=False),
        sa.Column("CUSTOMER_NAME", sa.String(50), nullable=False),
        sa.Column("PRIMARY_CONTACT_LAST_NAME", sa.String(30), nullable=True),
        sa.Column("PRIMARY_CONTACT_FIRST_NAME", sa.String(20), nullable=True),
        sa.Column("PRIMARY_CONTACT_JOB_TITLE", sa.String(50), nullable=True),
        sa.Column("PRIMARY_CONTACT_EMAIL_ADDRESS", sa.String(255), nullable=True),
        sa.Column("BUSINESS_PHONE", sa.String(20), nullable=True),
        sa.Column("ADDRESS", sa.String(255), nullable=False),
        sa.Column("CITY", sa.String(255), nullable=False),
        sa.Column("STATE", sa.String(2), nullable=False),
        sa.Column("ZIP", sa.String(10), nullable=False),
        sa.Column("WEBSITE", sa.String(2048), nullable=True),
        sa.Column("NOTES", sa.Text(), nullable=True),
        sa.Column("ADDED_BY", sa.String(255), nullable=True),
        sa.Column("ADDED_ON", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True),
        sa.Column("MODIFIED_BY", sa.String(255), nullable=True),
        sa.Column("MODIFIED_ON", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True),
        sa.Column("VERSION", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("CREATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("CREATED_BY", sa.String(128), nullable=False),
        sa.Column("UPDATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("UPDATED_BY", sa.String(128), nullable=False),
        schema=SCHEMA_NAME,
    )
    op.create_index("IX_CUSTOMERS_CUSTOMER_NAME", "CUSTOMERS", ["CUSTOMER_NAME"], unique=False, schema=SCHEMA_NAME)
    op.create_index("IX_CUSTOMERS_PRIMARY_CONTACT_LAST_NAM", "CUSTOMERS", ["PRIMARY_CONTACT_LAST_NAME"], unique=False, schema=SCHEMA_NAME)
    op.create_table(
        "EMPLOYEES",
        sa.Column("EMPLOYEE_ID", sa.BigInteger(), sa.Identity(always=False), primary_key=True, nullable=False),
        sa.Column("FIRST_NAME", sa.String(20), nullable=False),
        sa.Column("LAST_NAME", sa.String(30), nullable=False),
        sa.Column("FULL_NAME_FNLN", sa.String(243), nullable=True),
        sa.Column("FULL_NAME_LNFN", sa.String(243), nullable=True),
        sa.Column("EMAIL_ADDRESS", sa.String(255), nullable=True),
        sa.Column("JOB_TITLE", sa.String(50), nullable=False),
        sa.Column("PRIMARY_PHONE", sa.String(20), nullable=True),
        sa.Column("SECONDARY_PHONE", sa.String(20), nullable=True),
        sa.Column("TITLE", sa.String(20), nullable=True),
        sa.Column("NOTES", sa.Text(), nullable=True),
        sa.Column("WINDOWS_USER_NAME", sa.String(50), nullable=True),
        sa.Column("ADDED_BY", sa.String(255), nullable=True),
        sa.Column("ADDED_ON", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True),
        sa.Column("MODIFIED_BY", sa.String(255), nullable=True),
        sa.Column("MODIFIED_ON", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True),
        sa.Column("VERSION", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("CREATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("CREATED_BY", sa.String(128), nullable=False),
        sa.Column("UPDATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("UPDATED_BY", sa.String(128), nullable=False),
        schema=SCHEMA_NAME,
    )
    op.create_index("IX_EMPLOYEES_FIRST_NAME_LAST_NAME", "EMPLOYEES", ["FIRST_NAME", "LAST_NAME"], unique=True, schema=SCHEMA_NAME)
    op.create_index("IX_EMPLOYEES_LAST_NAME_FIRST_NAME", "EMPLOYEES", ["LAST_NAME", "FIRST_NAME"], unique=True, schema=SCHEMA_NAME)
    op.create_index("IX_EMPLOYEES_WINDOWS_USER_NAME", "EMPLOYEES", ["WINDOWS_USER_NAME"], unique=True, schema=SCHEMA_NAME)
    op.create_table(
        "NORTHWIND_FEATURES",
        sa.Column("NORTHWIND_FEATURES_ID", sa.BigInteger(), sa.Identity(always=False), primary_key=True, nullable=False),
        sa.Column("ITEM_NAME", sa.String(255), nullable=False),
        sa.Column("DESCRIPTION", sa.String(255), nullable=True),
        sa.Column("NAVIGATION", sa.String(255), nullable=False),
        sa.Column("LEARN_MORE", sa.String(2048), nullable=True),
        sa.Column("HELP_KEYWORDS", sa.String(255), nullable=True),
        sa.Column("VERSION", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("CREATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("CREATED_BY", sa.String(128), nullable=False),
        sa.Column("UPDATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("UPDATED_BY", sa.String(128), nullable=False),
        schema=SCHEMA_NAME,
    )
    op.create_table(
        "ORDER_DETAILS",
        sa.Column("ORDER_DETAIL_ID", sa.BigInteger(), sa.Identity(always=False), primary_key=True, nullable=False),
        sa.Column("ORDER_ID", sa.BigInteger(), nullable=False),
        sa.Column("PRODUCT_ID", sa.BigInteger(), nullable=False),
        sa.Column("QUANTITY", sa.SmallInteger(), nullable=False),
        sa.Column("UNIT_PRICE", sa.Numeric(19, 4), nullable=False),
        sa.Column("ADDED_BY", sa.String(255), nullable=True),
        sa.Column("ADDED_ON", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True),
        sa.Column("MODIFIED_BY", sa.String(255), nullable=True),
        sa.Column("MODIFIED_ON", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True),
        sa.Column("VERSION", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("CREATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("CREATED_BY", sa.String(128), nullable=False),
        sa.Column("UPDATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("UPDATED_BY", sa.String(128), nullable=False),
        schema=SCHEMA_NAME,
    )
    op.create_index("IX_ORDER_DETAILS_ORDER_ID", "ORDER_DETAILS", ["ORDER_ID"], unique=False, schema=SCHEMA_NAME)
    op.create_index("IX_ORDER_DETAILS_PRODUCT_ID", "ORDER_DETAILS", ["PRODUCT_ID"], unique=False, schema=SCHEMA_NAME)
    op.create_index("IX_ORDER_DETAILS_ORDER_ID_PRODUCT_ID", "ORDER_DETAILS", ["ORDER_ID", "PRODUCT_ID"], unique=True, schema=SCHEMA_NAME)
    op.create_table(
        "ORDER_STATUS",
        sa.Column("STATUS_ID", sa.BigInteger(), sa.Identity(always=False), primary_key=True, nullable=False),
        sa.Column("STATUS_CODE", sa.String(5), nullable=False),
        sa.Column("STATUS_NAME", sa.String(50), nullable=False),
        sa.Column("SORT_ORDER", sa.SmallInteger(), nullable=False),
        sa.Column("ADDED_BY", sa.String(255), nullable=True),
        sa.Column("ADDED_ON", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True),
        sa.Column("MODIFIED_BY", sa.String(255), nullable=True),
        sa.Column("MODIFIED_ON", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True),
        sa.Column("VERSION", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("CREATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("CREATED_BY", sa.String(128), nullable=False),
        sa.Column("UPDATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("UPDATED_BY", sa.String(128), nullable=False),
        schema=SCHEMA_NAME,
    )
    op.create_index("IX_ORDER_STATUS_SORT_ORDER", "ORDER_STATUS", ["SORT_ORDER"], unique=True, schema=SCHEMA_NAME)
    op.create_index("IX_ORDER_STATUS_STATUS_CODE", "ORDER_STATUS", ["STATUS_CODE"], unique=True, schema=SCHEMA_NAME)
    op.create_index("IX_ORDER_STATUS_STATUS_NAME", "ORDER_STATUS", ["STATUS_NAME"], unique=True, schema=SCHEMA_NAME)
    op.create_table(
        "ORDERS",
        sa.Column("ORDER_ID", sa.BigInteger(), sa.Identity(always=False), primary_key=True, nullable=False),
        sa.Column("EMPLOYEE_ID", sa.BigInteger(), nullable=False),
        sa.Column("CUSTOMER_ID", sa.BigInteger(), nullable=False),
        sa.Column("ORDER_DATE", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("SHIPPED_DATE", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True),
        sa.Column("PAID_DATE", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True),
        sa.Column("NOTES", sa.Text(), nullable=True),
        sa.Column("STATUS_ID", sa.BigInteger(), nullable=False),
        sa.Column("ADDED_BY", sa.String(255), nullable=True),
        sa.Column("ADDED_ON", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True),
        sa.Column("MODIFIED_BY", sa.String(255), nullable=True),
        sa.Column("MODIFIED_ON", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True),
        sa.Column("VERSION", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("CREATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("CREATED_BY", sa.String(128), nullable=False),
        sa.Column("UPDATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("UPDATED_BY", sa.String(128), nullable=False),
        schema=SCHEMA_NAME,
    )
    op.create_index("IX_ORDERS_CUSTOMER_ID", "ORDERS", ["CUSTOMER_ID"], unique=False, schema=SCHEMA_NAME)
    op.create_index("IX_ORDERS_EMPLOYEE_ID", "ORDERS", ["EMPLOYEE_ID"], unique=False, schema=SCHEMA_NAME)
    op.create_index("IX_ORDERS_STATUS_ID", "ORDERS", ["STATUS_ID"], unique=False, schema=SCHEMA_NAME)
    op.create_index("IX_ORDERS_ORDER_DATE", "ORDERS", ["ORDER_DATE"], unique=False, schema=SCHEMA_NAME)
    op.create_table(
        "PRODUCTS",
        sa.Column("PRODUCT_ID", sa.BigInteger(), sa.Identity(always=False), primary_key=True, nullable=False),
        sa.Column("PRODUCT_CODE", sa.String(20), nullable=False),
        sa.Column("PRODUCT_NAME", sa.String(50), nullable=False),
        sa.Column("PRODUCT_DESCRIPTION", sa.Text(), nullable=True),
        sa.Column("UNIT_PRICE", sa.Numeric(19, 4), nullable=False),
        sa.Column("ADDED_BY", sa.String(255), nullable=True),
        sa.Column("ADDED_ON", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True),
        sa.Column("MODIFIED_BY", sa.String(255), nullable=True),
        sa.Column("MODIFIED_ON", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=True),
        sa.Column("VERSION", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("CREATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("CREATED_BY", sa.String(128), nullable=False),
        sa.Column("UPDATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("UPDATED_BY", sa.String(128), nullable=False),
        schema=SCHEMA_NAME,
    )
    op.create_index("IX_PRODUCTS_PRODUCT_CODE", "PRODUCTS", ["PRODUCT_CODE"], unique=True, schema=SCHEMA_NAME)
    op.create_index("IX_PRODUCTS_PRODUCT_NAME", "PRODUCTS", ["PRODUCT_NAME"], unique=True, schema=SCHEMA_NAME)
    op.create_table(
        "SYSTEM_SETTINGS",
        sa.Column("SETTING_ID", sa.BigInteger(), sa.Identity(always=False), primary_key=True, nullable=False),
        sa.Column("SETTING_NAME", sa.String(50), nullable=False),
        sa.Column("SETTING_VALUE", sa.String(255), nullable=True),
        sa.Column("NOTES", sa.String(255), nullable=True),
        sa.Column("VERSION", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("CREATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("CREATED_BY", sa.String(128), nullable=False),
        sa.Column("UPDATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("UPDATED_BY", sa.String(128), nullable=False),
        schema=SCHEMA_NAME,
    )
    op.create_index("IX_SYSTEM_SETTINGS_SETTING_NAME", "SYSTEM_SETTINGS", ["SETTING_NAME"], unique=True, schema=SCHEMA_NAME)
    op.create_table(
        "WELCOME",
        sa.Column("ID", sa.BigInteger(), sa.Identity(always=False), primary_key=True, nullable=False),
        sa.Column("WELCOME", sa.Text(), nullable=True),
        sa.Column("ABOUT", sa.Text(), nullable=True),
        sa.Column("LEARN", sa.Text(), nullable=True),
        sa.Column("DATA_MACRO", sa.Text(), nullable=True),
        sa.Column("VERSION", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("CREATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("CREATED_BY", sa.String(128), nullable=False),
        sa.Column("UPDATED_AT", sa.DateTime().with_variant(oracle_dialect.TIMESTAMP(), "oracle"), nullable=False),
        sa.Column("UPDATED_BY", sa.String(128), nullable=False),
        schema=SCHEMA_NAME,
    )
    op.create_foreign_key("FK_ORDER_DETAILS_ORDER_ID", "ORDER_DETAILS", "ORDERS", ["ORDER_ID"], ["ORDER_ID"], source_schema=SCHEMA_NAME, referent_schema=SCHEMA_NAME)
    op.create_foreign_key("FK_ORDER_DETAILS_PRODUCT_ID", "ORDER_DETAILS", "PRODUCTS", ["PRODUCT_ID"], ["PRODUCT_ID"], source_schema=SCHEMA_NAME, referent_schema=SCHEMA_NAME)
    op.create_foreign_key("FK_ORDERS_CUSTOMER_ID", "ORDERS", "CUSTOMERS", ["CUSTOMER_ID"], ["CUSTOMER_ID"], source_schema=SCHEMA_NAME, referent_schema=SCHEMA_NAME)
    op.create_foreign_key("FK_ORDERS_EMPLOYEE_ID", "ORDERS", "EMPLOYEES", ["EMPLOYEE_ID"], ["EMPLOYEE_ID"], source_schema=SCHEMA_NAME, referent_schema=SCHEMA_NAME)
    op.create_foreign_key("FK_ORDERS_STATUS_ID", "ORDERS", "ORDER_STATUS", ["STATUS_ID"], ["STATUS_ID"], source_schema=SCHEMA_NAME, referent_schema=SCHEMA_NAME)


def downgrade() -> None:
    op.drop_table("WELCOME", schema=SCHEMA_NAME)
    op.drop_table("SYSTEM_SETTINGS", schema=SCHEMA_NAME)
    op.drop_table("PRODUCTS", schema=SCHEMA_NAME)
    op.drop_table("ORDERS", schema=SCHEMA_NAME)
    op.drop_table("ORDER_STATUS", schema=SCHEMA_NAME)
    op.drop_table("ORDER_DETAILS", schema=SCHEMA_NAME)
    op.drop_table("NORTHWIND_FEATURES", schema=SCHEMA_NAME)
    op.drop_table("EMPLOYEES", schema=SCHEMA_NAME)
    op.drop_table("CUSTOMERS", schema=SCHEMA_NAME)
    op.drop_table("AUDIT_FIELD_LOG", schema=SCHEMA_NAME)
