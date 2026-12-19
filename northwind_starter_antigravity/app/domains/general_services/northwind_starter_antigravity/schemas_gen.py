# AUTO-GENERATED FROM APP_IR.json by scripts/generate_from_ir.py — DO NOT HAND-EDIT.


from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BulkUpdateItem(BaseModel):
    id: Any
    version: int


class BulkUpdateRequest(BaseModel):
    items: list[BulkUpdateItem]
    patch: dict[str, Any]


class BulkDeleteRequest(BaseModel):
    items: list[BulkUpdateItem]


class BulkPasteItem(BaseModel):
    id: Any
    version: int
    value: Any = None


class BulkPasteRequest(BaseModel):
    field: str
    items: list[BulkPasteItem]


class CustomersCreate(BaseModel):
    customer_name: str
    primary_contact_last_name: str | None = None
    primary_contact_first_name: str | None = None
    primary_contact_job_title: str | None = None
    primary_contact_email_address: str | None = None
    business_phone: str | None = None
    address: str
    city: str
    state: str
    zip: str
    website: str | None = None
    notes: str | None = None
    added_by: str | None = None
    added_on: datetime | None = None
    modified_by: str | None = None
    modified_on: datetime | None = None
    @field_validator("customer_name", "primary_contact_last_name", "primary_contact_first_name", "primary_contact_job_title", "business_phone", "state", "zip", mode="before")
    @classmethod
    def _rtrim_and_null_empty(cls, v: Any) -> Any:
        if isinstance(v, str):
            s = v.rstrip()
            return None if s == "" else s
        return v


class CustomersUpdate(BaseModel):
    version: int = Field(..., ge=1)
    customer_name: str | None = None
    primary_contact_last_name: str | None = None
    primary_contact_first_name: str | None = None
    primary_contact_job_title: str | None = None
    primary_contact_email_address: str | None = None
    business_phone: str | None = None
    address: str | None = None
    city: str | None = None
    state: str | None = None
    zip: str | None = None
    website: str | None = None
    notes: str | None = None
    added_by: str | None = None
    added_on: datetime | None = None
    modified_by: str | None = None
    modified_on: datetime | None = None
    @field_validator("customer_name", "primary_contact_last_name", "primary_contact_first_name", "primary_contact_job_title", "business_phone", "state", "zip", mode="before")
    @classmethod
    def _rtrim_and_null_empty(cls, v: Any) -> Any:
        if isinstance(v, str):
            s = v.rstrip()
            return None if s == "" else s
        return v


class CustomersOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customer_id: int
    customer_name: str
    primary_contact_last_name: str | None
    primary_contact_first_name: str | None
    primary_contact_job_title: str | None
    primary_contact_email_address: str | None
    business_phone: str | None
    address: str
    city: str
    state: str
    zip: str
    website: str | None
    notes: str | None
    added_by: str | None
    added_on: datetime | None
    modified_by: str | None
    modified_on: datetime | None
    version: int
    created_at: datetime | None = None
    created_by: str | None = None
    updated_at: datetime | None = None
    updated_by: str | None = None


class EmployeesCreate(BaseModel):
    first_name: str
    last_name: str
    full_name_fnln: str | None = None
    full_name_lnfn: str | None = None
    email_address: str | None = None
    job_title: str
    primary_phone: str | None = None
    secondary_phone: str | None = None
    title: str | None = None
    notes: str | None = None
    windows_user_name: str | None = None
    added_by: str | None = None
    added_on: datetime | None = None
    modified_by: str | None = None
    modified_on: datetime | None = None
    @field_validator("first_name", "last_name", "job_title", "primary_phone", "secondary_phone", "title", "windows_user_name", mode="before")
    @classmethod
    def _rtrim_and_null_empty(cls, v: Any) -> Any:
        if isinstance(v, str):
            s = v.rstrip()
            return None if s == "" else s
        return v


class EmployeesUpdate(BaseModel):
    version: int = Field(..., ge=1)
    first_name: str | None = None
    last_name: str | None = None
    full_name_fnln: str | None = None
    full_name_lnfn: str | None = None
    email_address: str | None = None
    job_title: str | None = None
    primary_phone: str | None = None
    secondary_phone: str | None = None
    title: str | None = None
    notes: str | None = None
    windows_user_name: str | None = None
    added_by: str | None = None
    added_on: datetime | None = None
    modified_by: str | None = None
    modified_on: datetime | None = None
    @field_validator("first_name", "last_name", "job_title", "primary_phone", "secondary_phone", "title", "windows_user_name", mode="before")
    @classmethod
    def _rtrim_and_null_empty(cls, v: Any) -> Any:
        if isinstance(v, str):
            s = v.rstrip()
            return None if s == "" else s
        return v


class EmployeesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    employee_id: int
    first_name: str
    last_name: str
    full_name_fnln: str | None
    full_name_lnfn: str | None
    email_address: str | None
    job_title: str
    primary_phone: str | None
    secondary_phone: str | None
    title: str | None
    notes: str | None
    windows_user_name: str | None
    added_by: str | None
    added_on: datetime | None
    modified_by: str | None
    modified_on: datetime | None
    version: int
    created_at: datetime | None = None
    created_by: str | None = None
    updated_at: datetime | None = None
    updated_by: str | None = None


class NorthwindFeaturesCreate(BaseModel):
    item_name: str
    description: str | None = None
    navigation: str
    learn_more: str | None = None
    help_keywords: str | None = None


class NorthwindFeaturesUpdate(BaseModel):
    version: int = Field(..., ge=1)
    item_name: str | None = None
    description: str | None = None
    navigation: str | None = None
    learn_more: str | None = None
    help_keywords: str | None = None


class NorthwindFeaturesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    northwind_features_id: int
    item_name: str
    description: str | None
    navigation: str
    learn_more: str | None
    help_keywords: str | None
    version: int
    created_at: datetime | None = None
    created_by: str | None = None
    updated_at: datetime | None = None
    updated_by: str | None = None


class OrderDetailsCreate(BaseModel):
    order_id: int
    product_id: int
    quantity: int
    unit_price: Decimal
    added_by: str | None = None
    added_on: datetime | None = None
    modified_by: str | None = None
    modified_on: datetime | None = None


class OrderDetailsUpdate(BaseModel):
    version: int = Field(..., ge=1)
    order_id: int | None = None
    product_id: int | None = None
    quantity: int | None = None
    unit_price: Decimal | None = None
    added_by: str | None = None
    added_on: datetime | None = None
    modified_by: str | None = None
    modified_on: datetime | None = None


class OrderDetailsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_detail_id: int
    order_id: int
    product_id: int
    quantity: int
    unit_price: Decimal
    added_by: str | None
    added_on: datetime | None
    modified_by: str | None
    modified_on: datetime | None
    version: int
    created_at: datetime | None = None
    created_by: str | None = None
    updated_at: datetime | None = None
    updated_by: str | None = None


class OrderStatusCreate(BaseModel):
    status_code: str
    status_name: str
    sort_order: int
    added_by: str | None = None
    added_on: datetime | None = None
    modified_by: str | None = None
    modified_on: datetime | None = None
    @field_validator("status_code", "status_name", mode="before")
    @classmethod
    def _rtrim_and_null_empty(cls, v: Any) -> Any:
        if isinstance(v, str):
            s = v.rstrip()
            return None if s == "" else s
        return v


class OrderStatusUpdate(BaseModel):
    version: int = Field(..., ge=1)
    status_code: str | None = None
    status_name: str | None = None
    sort_order: int | None = None
    added_by: str | None = None
    added_on: datetime | None = None
    modified_by: str | None = None
    modified_on: datetime | None = None
    @field_validator("status_code", "status_name", mode="before")
    @classmethod
    def _rtrim_and_null_empty(cls, v: Any) -> Any:
        if isinstance(v, str):
            s = v.rstrip()
            return None if s == "" else s
        return v


class OrderStatusOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status_id: int
    status_code: str
    status_name: str
    sort_order: int
    added_by: str | None
    added_on: datetime | None
    modified_by: str | None
    modified_on: datetime | None
    version: int
    created_at: datetime | None = None
    created_by: str | None = None
    updated_at: datetime | None = None
    updated_by: str | None = None


class OrdersCreate(BaseModel):
    employee_id: int
    customer_id: int
    order_date: datetime
    shipped_date: datetime | None = None
    paid_date: datetime | None = None
    notes: str | None = None
    status_id: int
    added_by: str | None = None
    added_on: datetime | None = None
    modified_by: str | None = None
    modified_on: datetime | None = None


class OrdersUpdate(BaseModel):
    version: int = Field(..., ge=1)
    employee_id: int | None = None
    customer_id: int | None = None
    order_date: datetime | None = None
    shipped_date: datetime | None = None
    paid_date: datetime | None = None
    notes: str | None = None
    status_id: int | None = None
    added_by: str | None = None
    added_on: datetime | None = None
    modified_by: str | None = None
    modified_on: datetime | None = None


class OrdersOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_id: int
    employee_id: int
    customer_id: int
    order_date: datetime
    shipped_date: datetime | None
    paid_date: datetime | None
    notes: str | None
    status_id: int
    added_by: str | None
    added_on: datetime | None
    modified_by: str | None
    modified_on: datetime | None
    version: int
    created_at: datetime | None = None
    created_by: str | None = None
    updated_at: datetime | None = None
    updated_by: str | None = None


class ProductsCreate(BaseModel):
    product_code: str
    product_name: str
    product_description: str | None = None
    unit_price: Decimal
    added_by: str | None = None
    added_on: datetime | None = None
    modified_by: str | None = None
    modified_on: datetime | None = None
    @field_validator("product_code", "product_name", mode="before")
    @classmethod
    def _rtrim_and_null_empty(cls, v: Any) -> Any:
        if isinstance(v, str):
            s = v.rstrip()
            return None if s == "" else s
        return v


class ProductsUpdate(BaseModel):
    version: int = Field(..., ge=1)
    product_code: str | None = None
    product_name: str | None = None
    product_description: str | None = None
    unit_price: Decimal | None = None
    added_by: str | None = None
    added_on: datetime | None = None
    modified_by: str | None = None
    modified_on: datetime | None = None
    @field_validator("product_code", "product_name", mode="before")
    @classmethod
    def _rtrim_and_null_empty(cls, v: Any) -> Any:
        if isinstance(v, str):
            s = v.rstrip()
            return None if s == "" else s
        return v


class ProductsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id: int
    product_code: str
    product_name: str
    product_description: str | None
    unit_price: Decimal
    added_by: str | None
    added_on: datetime | None
    modified_by: str | None
    modified_on: datetime | None
    version: int
    created_at: datetime | None = None
    created_by: str | None = None
    updated_at: datetime | None = None
    updated_by: str | None = None


class SystemSettingsCreate(BaseModel):
    setting_name: str
    setting_value: str | None = None
    notes: str | None = None
    @field_validator("setting_name", mode="before")
    @classmethod
    def _rtrim_and_null_empty(cls, v: Any) -> Any:
        if isinstance(v, str):
            s = v.rstrip()
            return None if s == "" else s
        return v


class SystemSettingsUpdate(BaseModel):
    version: int = Field(..., ge=1)
    setting_name: str | None = None
    setting_value: str | None = None
    notes: str | None = None
    @field_validator("setting_name", mode="before")
    @classmethod
    def _rtrim_and_null_empty(cls, v: Any) -> Any:
        if isinstance(v, str):
            s = v.rstrip()
            return None if s == "" else s
        return v


class SystemSettingsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    setting_id: int
    setting_name: str
    setting_value: str | None
    notes: str | None
    version: int
    created_at: datetime | None = None
    created_by: str | None = None
    updated_at: datetime | None = None
    updated_by: str | None = None


class WelcomeCreate(BaseModel):
    welcome: str | None = None
    about: str | None = None
    learn: str | None = None
    data_macro: str | None = None


class WelcomeUpdate(BaseModel):
    version: int = Field(..., ge=1)
    welcome: str | None = None
    about: str | None = None
    learn: str | None = None
    data_macro: str | None = None


class WelcomeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    welcome: str | None
    about: str | None
    learn: str | None
    data_macro: str | None
    version: int
    created_at: datetime | None = None
    created_by: str | None = None
    updated_at: datetime | None = None
    updated_by: str | None = None


SCHEMA_REGISTRY: dict[str, dict[str, type[BaseModel]]] = {
    "customers": {"create": CustomersCreate, "update": CustomersUpdate, "out": CustomersOut},
    "employees": {"create": EmployeesCreate, "update": EmployeesUpdate, "out": EmployeesOut},
    "northwind_features": {"create": NorthwindFeaturesCreate, "update": NorthwindFeaturesUpdate, "out": NorthwindFeaturesOut},
    "order_details": {"create": OrderDetailsCreate, "update": OrderDetailsUpdate, "out": OrderDetailsOut},
    "order_status": {"create": OrderStatusCreate, "update": OrderStatusUpdate, "out": OrderStatusOut},
    "orders": {"create": OrdersCreate, "update": OrdersUpdate, "out": OrdersOut},
    "products": {"create": ProductsCreate, "update": ProductsUpdate, "out": ProductsOut},
    "system_settings": {"create": SystemSettingsCreate, "update": SystemSettingsUpdate, "out": SystemSettingsOut},
    "welcome": {"create": WelcomeCreate, "update": WelcomeUpdate, "out": WelcomeOut},
}
