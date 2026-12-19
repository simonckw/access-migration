# AUTO-GENERATED FROM APP_IR.json by scripts/generate_from_ir.py — DO NOT HAND-EDIT.

"""Deployment-Neutral FastAPI APIRouter for northwind_starter_antigravity (/apps/general_services/northwind_starter_antigravity) wired to ui_shell (SPEC-04 / SPEC-07 / ASM-06)."""

from __future__ import annotations

import math
import os
import re
import secrets
import sys
from collections.abc import Generator
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from jinja2 import ChoiceLoader, FileSystemLoader
from pydantic import ValidationError
from sqlalchemy.orm import Session

from . import (
    crud_service_gen,
    models_gen,
    nav_registry,
    queries,
    queries_gen,
    schemas_gen,
)
from .services import report_service_gen

APP_SLUG = "northwind_starter_antigravity"
APP_TITLE = "Northwind Traders Starter Edition 2.5"
MOUNT_PREFIX = "/apps/general_services/northwind_starter_antigravity"
FIRST_TABLE_SLUG = "customers"
STARTUP_FORM_SLUG = "frm_main_menu"
STARTUP_PREFERENCE: dict[str, Any] | None = {'form_slug': 'frm_welcome', 'table_slug': 'system_settings', 'pk_value': 5, 'value_attr': 'setting_value', 'checkbox_attr': 'show_welcome', 'true_value': '-1', 'false_value': '0'}
SHOW_DOCUMENT_TABS = True
APP_DIR = Path(__file__).resolve().parent

TABLE_META: dict[str, dict[str, Any]] = {'customers': {'slug': 'customers',
               'title': 'Customers',
               'pk_attr': 'customer_id',
               'readonly': False,
               'columns': [{'attr_name': 'customer_id',
                            'label': 'CustomerID',
                            'py_type': 'int',
                            'is_pk': True,
                            'is_identity': True,
                            'is_free_text': False,
                            'boolean_neg1_to_1': False,
                            'nullable': False,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'customer_name',
                            'label': 'Customer Name',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': False,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'primary_contact_last_name',
                            'label': 'Last Name',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'primary_contact_first_name',
                            'label': 'First Name',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'primary_contact_job_title',
                            'label': 'Job Title',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'primary_contact_email_address',
                            'label': 'PrimaryContactEmailAddress',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'business_phone',
                            'label': 'Business Phone',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'address',
                            'label': 'Address',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': False,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'city',
                            'label': 'City',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': False,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'state',
                            'label': 'State',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': False,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'zip',
                            'label': 'Zip',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': False,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'website',
                            'label': 'Website',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'notes',
                            'label': 'Notes',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'added_by',
                            'label': 'AddedBy',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'added_on',
                            'label': 'AddedOn',
                            'py_type': 'datetime',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': False,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'modified_by',
                            'label': 'ModifiedBy',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'modified_on',
                            'label': 'ModifiedOn',
                            'py_type': 'datetime',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': False,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None}]},
 'employees': {'slug': 'employees',
               'title': 'Employees',
               'pk_attr': 'employee_id',
               'readonly': False,
               'columns': [{'attr_name': 'employee_id',
                            'label': 'EmployeeID',
                            'py_type': 'int',
                            'is_pk': True,
                            'is_identity': True,
                            'is_free_text': False,
                            'boolean_neg1_to_1': False,
                            'nullable': False,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'first_name',
                            'label': 'First Name',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': False,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'last_name',
                            'label': 'Last Name',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': False,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'full_name_fnln',
                            'label': 'NameFirstLast',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'full_name_lnfn',
                            'label': 'NameLastFirst',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'email_address',
                            'label': 'Email',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'job_title',
                            'label': 'Job Title',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': False,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'primary_phone',
                            'label': 'Primary Phone',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'secondary_phone',
                            'label': 'Secondary Phone',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'title',
                            'label': 'Title',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': ['Mr.', 'Ms.', 'Dr.'],
                            'default_value': None},
                           {'attr_name': 'notes',
                            'label': 'Notes',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'windows_user_name',
                            'label': 'WindowsUserName',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'added_by',
                            'label': 'AddedBy',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'added_on',
                            'label': 'AddedOn',
                            'py_type': 'datetime',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': False,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'modified_by',
                            'label': 'ModifiedBy',
                            'py_type': 'str',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': True,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None},
                           {'attr_name': 'modified_on',
                            'label': 'ModifiedOn',
                            'py_type': 'datetime',
                            'is_pk': False,
                            'is_identity': False,
                            'is_free_text': False,
                            'boolean_neg1_to_1': False,
                            'nullable': True,
                            'value_list': [],
                            'default_value': None}]},
 'northwind_features': {'slug': 'northwind_features',
                        'title': 'NorthwindFeatures',
                        'pk_attr': 'northwind_features_id',
                        'readonly': False,
                        'columns': [{'attr_name': 'northwind_features_id',
                                     'label': 'NorthwindFeaturesID',
                                     'py_type': 'int',
                                     'is_pk': True,
                                     'is_identity': True,
                                     'is_free_text': False,
                                     'boolean_neg1_to_1': False,
                                     'nullable': False,
                                     'value_list': [],
                                     'default_value': None},
                                    {'attr_name': 'item_name',
                                     'label': 'ItemName',
                                     'py_type': 'str',
                                     'is_pk': False,
                                     'is_identity': False,
                                     'is_free_text': True,
                                     'boolean_neg1_to_1': False,
                                     'nullable': False,
                                     'value_list': [],
                                     'default_value': None},
                                    {'attr_name': 'description',
                                     'label': 'Description',
                                     'py_type': 'str',
                                     'is_pk': False,
                                     'is_identity': False,
                                     'is_free_text': True,
                                     'boolean_neg1_to_1': False,
                                     'nullable': True,
                                     'value_list': [],
                                     'default_value': None},
                                    {'attr_name': 'navigation',
                                     'label': 'Navigation',
                                     'py_type': 'str',
                                     'is_pk': False,
                                     'is_identity': False,
                                     'is_free_text': True,
                                     'boolean_neg1_to_1': False,
                                     'nullable': False,
                                     'value_list': [],
                                     'default_value': None},
                                    {'attr_name': 'learn_more',
                                     'label': 'LearnMore',
                                     'py_type': 'str',
                                     'is_pk': False,
                                     'is_identity': False,
                                     'is_free_text': True,
                                     'boolean_neg1_to_1': False,
                                     'nullable': True,
                                     'value_list': [],
                                     'default_value': None},
                                    {'attr_name': 'help_keywords',
                                     'label': 'HelpKeywords',
                                     'py_type': 'str',
                                     'is_pk': False,
                                     'is_identity': False,
                                     'is_free_text': True,
                                     'boolean_neg1_to_1': False,
                                     'nullable': True,
                                     'value_list': [],
                                     'default_value': None}]},
 'order_details': {'slug': 'order_details',
                   'title': 'OrderDetails',
                   'pk_attr': 'order_detail_id',
                   'readonly': False,
                   'columns': [{'attr_name': 'order_detail_id',
                                'label': 'OrderDetailID',
                                'py_type': 'int',
                                'is_pk': True,
                                'is_identity': True,
                                'is_free_text': False,
                                'boolean_neg1_to_1': False,
                                'nullable': False,
                                'value_list': [],
                                'default_value': None},
                               {'attr_name': 'order_id',
                                'label': 'OrderID',
                                'py_type': 'int',
                                'is_pk': False,
                                'is_identity': False,
                                'is_free_text': False,
                                'boolean_neg1_to_1': False,
                                'nullable': False,
                                'value_list': [],
                                'default_value': None},
                               {'attr_name': 'product_id',
                                'label': 'ProductID',
                                'py_type': 'int',
                                'is_pk': False,
                                'is_identity': False,
                                'is_free_text': False,
                                'boolean_neg1_to_1': False,
                                'nullable': False,
                                'value_list': [],
                                'default_value': None},
                               {'attr_name': 'quantity',
                                'label': 'Quantity',
                                'py_type': 'int',
                                'is_pk': False,
                                'is_identity': False,
                                'is_free_text': False,
                                'boolean_neg1_to_1': False,
                                'nullable': False,
                                'value_list': [],
                                'default_value': None},
                               {'attr_name': 'unit_price',
                                'label': 'UnitPrice',
                                'py_type': 'Decimal',
                                'is_pk': False,
                                'is_identity': False,
                                'is_free_text': False,
                                'boolean_neg1_to_1': False,
                                'nullable': False,
                                'value_list': [],
                                'default_value': None},
                               {'attr_name': 'added_by',
                                'label': 'AddedBy',
                                'py_type': 'str',
                                'is_pk': False,
                                'is_identity': False,
                                'is_free_text': True,
                                'boolean_neg1_to_1': False,
                                'nullable': True,
                                'value_list': [],
                                'default_value': None},
                               {'attr_name': 'added_on',
                                'label': 'AddedOn',
                                'py_type': 'datetime',
                                'is_pk': False,
                                'is_identity': False,
                                'is_free_text': False,
                                'boolean_neg1_to_1': False,
                                'nullable': True,
                                'value_list': [],
                                'default_value': None},
                               {'attr_name': 'modified_by',
                                'label': 'ModifiedBy',
                                'py_type': 'str',
                                'is_pk': False,
                                'is_identity': False,
                                'is_free_text': True,
                                'boolean_neg1_to_1': False,
                                'nullable': True,
                                'value_list': [],
                                'default_value': None},
                               {'attr_name': 'modified_on',
                                'label': 'ModifiedOn',
                                'py_type': 'datetime',
                                'is_pk': False,
                                'is_identity': False,
                                'is_free_text': False,
                                'boolean_neg1_to_1': False,
                                'nullable': True,
                                'value_list': [],
                                'default_value': None}]},
 'order_status': {'slug': 'order_status',
                  'title': 'OrderStatus',
                  'pk_attr': 'status_id',
                  'readonly': False,
                  'columns': [{'attr_name': 'status_id',
                               'label': 'StatusID',
                               'py_type': 'int',
                               'is_pk': True,
                               'is_identity': True,
                               'is_free_text': False,
                               'boolean_neg1_to_1': False,
                               'nullable': False,
                               'value_list': [],
                               'default_value': None},
                              {'attr_name': 'status_code',
                               'label': 'StatusCode',
                               'py_type': 'str',
                               'is_pk': False,
                               'is_identity': False,
                               'is_free_text': True,
                               'boolean_neg1_to_1': False,
                               'nullable': False,
                               'value_list': [],
                               'default_value': None},
                              {'attr_name': 'status_name',
                               'label': 'StatusName',
                               'py_type': 'str',
                               'is_pk': False,
                               'is_identity': False,
                               'is_free_text': True,
                               'boolean_neg1_to_1': False,
                               'nullable': False,
                               'value_list': [],
                               'default_value': None},
                              {'attr_name': 'sort_order',
                               'label': 'SortOrder',
                               'py_type': 'int',
                               'is_pk': False,
                               'is_identity': False,
                               'is_free_text': False,
                               'boolean_neg1_to_1': False,
                               'nullable': False,
                               'value_list': [],
                               'default_value': None},
                              {'attr_name': 'added_by',
                               'label': 'AddedBy',
                               'py_type': 'str',
                               'is_pk': False,
                               'is_identity': False,
                               'is_free_text': True,
                               'boolean_neg1_to_1': False,
                               'nullable': True,
                               'value_list': [],
                               'default_value': None},
                              {'attr_name': 'added_on',
                               'label': 'AddedOn',
                               'py_type': 'datetime',
                               'is_pk': False,
                               'is_identity': False,
                               'is_free_text': False,
                               'boolean_neg1_to_1': False,
                               'nullable': True,
                               'value_list': [],
                               'default_value': None},
                              {'attr_name': 'modified_by',
                               'label': 'ModifiedBy',
                               'py_type': 'str',
                               'is_pk': False,
                               'is_identity': False,
                               'is_free_text': True,
                               'boolean_neg1_to_1': False,
                               'nullable': True,
                               'value_list': [],
                               'default_value': None},
                              {'attr_name': 'modified_on',
                               'label': 'ModifiedOn',
                               'py_type': 'datetime',
                               'is_pk': False,
                               'is_identity': False,
                               'is_free_text': False,
                               'boolean_neg1_to_1': False,
                               'nullable': True,
                               'value_list': [],
                               'default_value': None}]},
 'orders': {'slug': 'orders',
            'title': 'Orders',
            'pk_attr': 'order_id',
            'readonly': False,
            'columns': [{'attr_name': 'order_id',
                         'label': 'OrderID',
                         'py_type': 'int',
                         'is_pk': True,
                         'is_identity': True,
                         'is_free_text': False,
                         'boolean_neg1_to_1': False,
                         'nullable': False,
                         'value_list': [],
                         'default_value': None},
                        {'attr_name': 'employee_id',
                         'label': 'Sales Person',
                         'py_type': 'int',
                         'is_pk': False,
                         'is_identity': False,
                         'is_free_text': False,
                         'boolean_neg1_to_1': False,
                         'nullable': False,
                         'value_list': [],
                         'default_value': None},
                        {'attr_name': 'customer_id',
                         'label': 'Customer',
                         'py_type': 'int',
                         'is_pk': False,
                         'is_identity': False,
                         'is_free_text': False,
                         'boolean_neg1_to_1': False,
                         'nullable': False,
                         'value_list': [],
                         'default_value': None},
                        {'attr_name': 'order_date',
                         'label': 'Order Date',
                         'py_type': 'datetime',
                         'is_pk': False,
                         'is_identity': False,
                         'is_free_text': False,
                         'boolean_neg1_to_1': False,
                         'nullable': False,
                         'value_list': [],
                         'default_value': None},
                        {'attr_name': 'shipped_date',
                         'label': 'Shipped Date',
                         'py_type': 'datetime',
                         'is_pk': False,
                         'is_identity': False,
                         'is_free_text': False,
                         'boolean_neg1_to_1': False,
                         'nullable': True,
                         'value_list': [],
                         'default_value': None},
                        {'attr_name': 'paid_date',
                         'label': 'Paid Date',
                         'py_type': 'datetime',
                         'is_pk': False,
                         'is_identity': False,
                         'is_free_text': False,
                         'boolean_neg1_to_1': False,
                         'nullable': True,
                         'value_list': [],
                         'default_value': None},
                        {'attr_name': 'notes',
                         'label': 'Notes',
                         'py_type': 'str',
                         'is_pk': False,
                         'is_identity': False,
                         'is_free_text': True,
                         'boolean_neg1_to_1': False,
                         'nullable': True,
                         'value_list': [],
                         'default_value': None},
                        {'attr_name': 'status_id',
                         'label': 'StatusID',
                         'py_type': 'int',
                         'is_pk': False,
                         'is_identity': False,
                         'is_free_text': False,
                         'boolean_neg1_to_1': False,
                         'nullable': False,
                         'value_list': [],
                         'default_value': None},
                        {'attr_name': 'added_by',
                         'label': 'AddedBy',
                         'py_type': 'str',
                         'is_pk': False,
                         'is_identity': False,
                         'is_free_text': True,
                         'boolean_neg1_to_1': False,
                         'nullable': True,
                         'value_list': [],
                         'default_value': None},
                        {'attr_name': 'added_on',
                         'label': 'AddedOn',
                         'py_type': 'datetime',
                         'is_pk': False,
                         'is_identity': False,
                         'is_free_text': False,
                         'boolean_neg1_to_1': False,
                         'nullable': True,
                         'value_list': [],
                         'default_value': None},
                        {'attr_name': 'modified_by',
                         'label': 'ModifiedBy',
                         'py_type': 'str',
                         'is_pk': False,
                         'is_identity': False,
                         'is_free_text': True,
                         'boolean_neg1_to_1': False,
                         'nullable': True,
                         'value_list': [],
                         'default_value': None},
                        {'attr_name': 'modified_on',
                         'label': 'ModifiedOn',
                         'py_type': 'datetime',
                         'is_pk': False,
                         'is_identity': False,
                         'is_free_text': False,
                         'boolean_neg1_to_1': False,
                         'nullable': True,
                         'value_list': [],
                         'default_value': None}]},
 'products': {'slug': 'products',
              'title': 'Products',
              'pk_attr': 'product_id',
              'readonly': False,
              'columns': [{'attr_name': 'product_id',
                           'label': 'ProductID',
                           'py_type': 'int',
                           'is_pk': True,
                           'is_identity': True,
                           'is_free_text': False,
                           'boolean_neg1_to_1': False,
                           'nullable': False,
                           'value_list': [],
                           'default_value': None},
                          {'attr_name': 'product_code',
                           'label': 'Product Code',
                           'py_type': 'str',
                           'is_pk': False,
                           'is_identity': False,
                           'is_free_text': True,
                           'boolean_neg1_to_1': False,
                           'nullable': False,
                           'value_list': [],
                           'default_value': None},
                          {'attr_name': 'product_name',
                           'label': 'Product Name',
                           'py_type': 'str',
                           'is_pk': False,
                           'is_identity': False,
                           'is_free_text': True,
                           'boolean_neg1_to_1': False,
                           'nullable': False,
                           'value_list': [],
                           'default_value': None},
                          {'attr_name': 'product_description',
                           'label': 'Product Description',
                           'py_type': 'str',
                           'is_pk': False,
                           'is_identity': False,
                           'is_free_text': True,
                           'boolean_neg1_to_1': False,
                           'nullable': True,
                           'value_list': [],
                           'default_value': None},
                          {'attr_name': 'unit_price',
                           'label': 'Unit Price',
                           'py_type': 'Decimal',
                           'is_pk': False,
                           'is_identity': False,
                           'is_free_text': False,
                           'boolean_neg1_to_1': False,
                           'nullable': False,
                           'value_list': [],
                           'default_value': None},
                          {'attr_name': 'added_by',
                           'label': 'AddedBy',
                           'py_type': 'str',
                           'is_pk': False,
                           'is_identity': False,
                           'is_free_text': True,
                           'boolean_neg1_to_1': False,
                           'nullable': True,
                           'value_list': [],
                           'default_value': None},
                          {'attr_name': 'added_on',
                           'label': 'AddedOn',
                           'py_type': 'datetime',
                           'is_pk': False,
                           'is_identity': False,
                           'is_free_text': False,
                           'boolean_neg1_to_1': False,
                           'nullable': True,
                           'value_list': [],
                           'default_value': None},
                          {'attr_name': 'modified_by',
                           'label': 'ModifiedBy',
                           'py_type': 'str',
                           'is_pk': False,
                           'is_identity': False,
                           'is_free_text': True,
                           'boolean_neg1_to_1': False,
                           'nullable': True,
                           'value_list': [],
                           'default_value': None},
                          {'attr_name': 'modified_on',
                           'label': 'ModifiedOn',
                           'py_type': 'datetime',
                           'is_pk': False,
                           'is_identity': False,
                           'is_free_text': False,
                           'boolean_neg1_to_1': False,
                           'nullable': True,
                           'value_list': [],
                           'default_value': None}]},
 'system_settings': {'slug': 'system_settings',
                     'title': 'SystemSettings',
                     'pk_attr': 'setting_id',
                     'readonly': False,
                     'columns': [{'attr_name': 'setting_id',
                                  'label': 'SettingID',
                                  'py_type': 'int',
                                  'is_pk': True,
                                  'is_identity': True,
                                  'is_free_text': False,
                                  'boolean_neg1_to_1': False,
                                  'nullable': False,
                                  'value_list': [],
                                  'default_value': None},
                                 {'attr_name': 'setting_name',
                                  'label': 'SettingName',
                                  'py_type': 'str',
                                  'is_pk': False,
                                  'is_identity': False,
                                  'is_free_text': True,
                                  'boolean_neg1_to_1': False,
                                  'nullable': False,
                                  'value_list': [],
                                  'default_value': None},
                                 {'attr_name': 'setting_value',
                                  'label': 'SettingValue',
                                  'py_type': 'str',
                                  'is_pk': False,
                                  'is_identity': False,
                                  'is_free_text': True,
                                  'boolean_neg1_to_1': False,
                                  'nullable': True,
                                  'value_list': [],
                                  'default_value': None},
                                 {'attr_name': 'notes',
                                  'label': 'Notes',
                                  'py_type': 'str',
                                  'is_pk': False,
                                  'is_identity': False,
                                  'is_free_text': True,
                                  'boolean_neg1_to_1': False,
                                  'nullable': True,
                                  'value_list': [],
                                  'default_value': None}]},
 'welcome': {'slug': 'welcome',
             'title': 'Welcome',
             'pk_attr': 'id',
             'readonly': False,
             'columns': [{'attr_name': 'id',
                          'label': 'ID',
                          'py_type': 'int',
                          'is_pk': True,
                          'is_identity': True,
                          'is_free_text': False,
                          'boolean_neg1_to_1': False,
                          'nullable': False,
                          'value_list': [],
                          'default_value': None},
                         {'attr_name': 'welcome',
                          'label': 'Welcome',
                          'py_type': 'str',
                          'is_pk': False,
                          'is_identity': False,
                          'is_free_text': True,
                          'boolean_neg1_to_1': False,
                          'nullable': True,
                          'value_list': [],
                          'default_value': None},
                         {'attr_name': 'about',
                          'label': 'About',
                          'py_type': 'str',
                          'is_pk': False,
                          'is_identity': False,
                          'is_free_text': True,
                          'boolean_neg1_to_1': False,
                          'nullable': True,
                          'value_list': [],
                          'default_value': None},
                         {'attr_name': 'learn',
                          'label': 'Learn',
                          'py_type': 'str',
                          'is_pk': False,
                          'is_identity': False,
                          'is_free_text': True,
                          'boolean_neg1_to_1': False,
                          'nullable': True,
                          'value_list': [],
                          'default_value': None},
                         {'attr_name': 'data_macro',
                          'label': 'DataMacro',
                          'py_type': 'str',
                          'is_pk': False,
                          'is_identity': False,
                          'is_free_text': True,
                          'boolean_neg1_to_1': False,
                          'nullable': True,
                          'value_list': [],
                          'default_value': None}]}}
RELATIONS_META: list[dict[str, Any]] = [{'name': 'FK_ORDER_DETAILS_ORDER_ID',
  'parent_table': 'Orders',
  'parent_table_slug': 'orders',
  'parent_col': 'order_id',
  'child_table': 'OrderDetails',
  'child_table_slug': 'order_details',
  'child_col': 'order_id',
  'on_delete': 'CASCADE'},
 {'name': 'FK_ORDER_DETAILS_PRODUCT_ID',
  'parent_table': 'Products',
  'parent_table_slug': 'products',
  'parent_col': 'product_id',
  'child_table': 'OrderDetails',
  'child_table_slug': 'order_details',
  'child_col': 'product_id',
  'on_delete': 'SET NULL'},
 {'name': 'FK_ORDERS_CUSTOMER_ID',
  'parent_table': 'Customers',
  'parent_table_slug': 'customers',
  'parent_col': 'customer_id',
  'child_table': 'Orders',
  'child_table_slug': 'orders',
  'child_col': 'customer_id',
  'on_delete': 'SET NULL'},
 {'name': 'FK_ORDERS_EMPLOYEE_ID',
  'parent_table': 'Employees',
  'parent_table_slug': 'employees',
  'parent_col': 'employee_id',
  'child_table': 'Orders',
  'child_table_slug': 'orders',
  'child_col': 'employee_id',
  'on_delete': 'SET NULL'},
 {'name': 'FK_ORDERS_STATUS_ID',
  'parent_table': 'OrderStatus',
  'parent_table_slug': 'order_status',
  'parent_col': 'status_id',
  'child_table': 'Orders',
  'child_table_slug': 'orders',
  'child_col': 'status_id',
  'on_delete': 'SET NULL'}]
FORM_META: dict[str, dict[str, Any]] = {'design': {'slug': 'design',
            'legacy_name': '_Design',
            'label': 'Order {0}',
            'resolved_table_slug': None,
            'resolved_query_slug': None,
            'is_continuous': False,
            'layout_mode': 'canvas',
            'default_view': 0,
            'split_form_orientation': 1,
            'allow_edits': True,
            'allow_additions': True,
            'allow_deletions': True,
            'tabs': ['Product Vendors', 'Customer Orders', 'Purchase Orders', 'Stock Takes'],
            'lookup_sources': {'customer_id': {'query_slug': 'qrycbo_customers',
                                               'value_attr': 'customer_id',
                                               'label_attr': 'customer_name',
                                               'table_slug': 'customers'}},
            'option_group_modes': None},
 'frm_about': {'slug': 'frm_about',
               'legacy_name': 'frmAbout',
               'label': 'About Northwind Starter Edition',
               'resolved_table_slug': 'welcome',
               'resolved_query_slug': None,
               'is_continuous': False,
               'layout_mode': 'canvas',
               'default_view': 0,
               'split_form_orientation': 1,
               'allow_edits': True,
               'allow_additions': False,
               'allow_deletions': False,
               'tabs': [],
               'lookup_sources': {},
               'option_group_modes': None},
 'frm_admin': {'slug': 'frm_admin',
               'legacy_name': 'frmAdmin',
               'label': 'Admin Tasks',
               'resolved_table_slug': None,
               'resolved_query_slug': None,
               'is_continuous': False,
               'layout_mode': 'canvas',
               'default_view': 0,
               'split_form_orientation': 1,
               'allow_edits': True,
               'allow_additions': True,
               'allow_deletions': True,
               'tabs': [],
               'lookup_sources': {},
               'option_group_modes': None},
 'frm_credentials': {'slug': 'frm_credentials',
                     'legacy_name': 'frmCredentials',
                     'label': 'Login - New User',
                     'resolved_table_slug': 'employees',
                     'resolved_query_slug': 'qry_employee_login',
                     'is_continuous': False,
                     'layout_mode': 'canvas',
                     'default_view': 0,
                     'split_form_orientation': 1,
                     'allow_edits': False,
                     'allow_additions': True,
                     'allow_deletions': False,
                     'tabs': [],
                     'lookup_sources': {},
                     'option_group_modes': None},
 'frm_customer_detail': {'slug': 'frm_customer_detail',
                         'legacy_name': 'frmCustomerDetail',
                         'label': 'Customer Details',
                         'resolved_table_slug': 'customers',
                         'resolved_query_slug': 'qry_customer_list',
                         'is_continuous': False,
                         'layout_mode': 'canvas',
                         'default_view': 0,
                         'split_form_orientation': 1,
                         'allow_edits': True,
                         'allow_additions': True,
                         'allow_deletions': True,
                         'tabs': [],
                         'lookup_sources': {},
                         'option_group_modes': None},
 'frm_customer_list': {'slug': 'frm_customer_list',
                       'legacy_name': 'frmCustomerList',
                       'label': 'Customer List',
                       'resolved_table_slug': 'customers',
                       'resolved_query_slug': 'qry_customer_list',
                       'is_continuous': False,
                       'layout_mode': 'canvas',
                       'default_view': 5,
                       'split_form_orientation': 1,
                       'allow_edits': False,
                       'allow_additions': False,
                       'allow_deletions': False,
                       'tabs': [],
                       'lookup_sources': {},
                       'option_group_modes': None},
 'frm_employee_detail': {'slug': 'frm_employee_detail',
                         'legacy_name': 'frmEmployeeDetail',
                         'label': 'Employee Details',
                         'resolved_table_slug': 'employees',
                         'resolved_query_slug': 'qry_employee_details',
                         'is_continuous': False,
                         'layout_mode': 'canvas',
                         'default_view': 5,
                         'split_form_orientation': 1,
                         'allow_edits': True,
                         'allow_additions': True,
                         'allow_deletions': True,
                         'tabs': [],
                         'lookup_sources': {},
                         'option_group_modes': None},
 'frm_hidden': {'slug': 'frm_hidden',
                'legacy_name': 'frmHidden',
                'label': 'frmHidden',
                'resolved_table_slug': None,
                'resolved_query_slug': None,
                'is_continuous': False,
                'layout_mode': 'canvas',
                'default_view': 0,
                'split_form_orientation': 1,
                'allow_edits': True,
                'allow_additions': True,
                'allow_deletions': True,
                'tabs': [],
                'lookup_sources': {},
                'option_group_modes': None},
 'frm_login': {'slug': 'frm_login',
               'legacy_name': 'frmLogin',
               'label': 'Login',
               'resolved_table_slug': None,
               'resolved_query_slug': None,
               'is_continuous': False,
               'layout_mode': 'canvas',
               'default_view': 0,
               'split_form_orientation': 1,
               'allow_edits': True,
               'allow_additions': True,
               'allow_deletions': False,
               'tabs': [],
               'lookup_sources': {'cbo_employee': {'query_slug': 'qrycbo_employees',
                                                   'value_attr': 'employee_id',
                                                   'label_attr': 'full_name_fnln',
                                                   'table_slug': 'employees'}},
               'option_group_modes': None},
 'frm_main_menu': {'slug': 'frm_main_menu',
                   'legacy_name': 'frmMainMenu',
                   'label': 'Main Menu',
                   'resolved_table_slug': None,
                   'resolved_query_slug': None,
                   'is_continuous': False,
                   'layout_mode': 'canvas',
                   'default_view': 0,
                   'split_form_orientation': 1,
                   'allow_edits': True,
                   'allow_additions': True,
                   'allow_deletions': True,
                   'tabs': [],
                   'lookup_sources': {},
                   'option_group_modes': None},
 'frm_northwind_features': {'slug': 'frm_northwind_features',
                            'legacy_name': 'frmNorthwindFeatures',
                            'label': 'Northwind Features',
                            'resolved_table_slug': 'northwind_features',
                            'resolved_query_slug': None,
                            'is_continuous': False,
                            'layout_mode': 'canvas',
                            'default_view': 5,
                            'split_form_orientation': 1,
                            'allow_edits': True,
                            'allow_additions': False,
                            'allow_deletions': False,
                            'tabs': [],
                            'lookup_sources': {},
                            'option_group_modes': None},
 'frm_order_details': {'slug': 'frm_order_details',
                       'legacy_name': 'frmOrderDetails',
                       'label': 'Order Details',
                       'resolved_table_slug': 'orders',
                       'resolved_query_slug': 'qry_order',
                       'is_continuous': False,
                       'layout_mode': 'canvas',
                       'default_view': 0,
                       'split_form_orientation': 1,
                       'allow_edits': True,
                       'allow_additions': True,
                       'allow_deletions': True,
                       'tabs': [],
                       'lookup_sources': {'customer_id': {'query_slug': 'qrycbo_customers',
                                                          'value_attr': 'customer_id',
                                                          'label_attr': 'customer_name',
                                                          'table_slug': 'customers'},
                                          'employee_id': {'query_slug': 'qrycbo_employees',
                                                          'value_attr': 'employee_id',
                                                          'label_attr': 'full_name_fnln',
                                                          'table_slug': 'employees'}},
                       'option_group_modes': None},
 'frm_product_detail': {'slug': 'frm_product_detail',
                        'legacy_name': 'frmProductDetail',
                        'label': 'Product Details',
                        'resolved_table_slug': 'products',
                        'resolved_query_slug': 'qry_product_detail',
                        'is_continuous': False,
                        'layout_mode': 'canvas',
                        'default_view': 0,
                        'split_form_orientation': 1,
                        'allow_edits': True,
                        'allow_additions': True,
                        'allow_deletions': True,
                        'tabs': [],
                        'lookup_sources': {},
                        'option_group_modes': None},
 'frm_startup': {'slug': 'frm_startup',
                 'legacy_name': 'frmStartup',
                 'label': 'Startup',
                 'resolved_table_slug': None,
                 'resolved_query_slug': None,
                 'is_continuous': False,
                 'layout_mode': 'canvas',
                 'default_view': 0,
                 'split_form_orientation': 1,
                 'allow_edits': False,
                 'allow_additions': False,
                 'allow_deletions': False,
                 'tabs': [],
                 'lookup_sources': {},
                 'option_group_modes': None},
 'frm_welcome': {'slug': 'frm_welcome',
                 'legacy_name': 'frmWelcome',
                 'label': 'Welcome!',
                 'resolved_table_slug': 'welcome',
                 'resolved_query_slug': None,
                 'is_continuous': False,
                 'layout_mode': 'canvas',
                 'default_view': 0,
                 'split_form_orientation': 1,
                 'allow_edits': True,
                 'allow_additions': False,
                 'allow_deletions': True,
                 'tabs': [],
                 'lookup_sources': {},
                 'option_group_modes': None},
 'sfrm_admin_delete_test_data': {'slug': 'sfrm_admin_delete_test_data',
                                 'legacy_name': 'sfrmAdmin_DeleteTestData',
                                 'label': 'Remove Test Data',
                                 'resolved_table_slug': None,
                                 'resolved_query_slug': None,
                                 'is_continuous': False,
                                 'layout_mode': 'canvas',
                                 'default_view': 0,
                                 'split_form_orientation': 1,
                                 'allow_edits': True,
                                 'allow_additions': False,
                                 'allow_deletions': False,
                                 'tabs': [],
                                 'lookup_sources': {},
                                 'option_group_modes': None},
 'sfrm_admin_internet_orders': {'slug': 'sfrm_admin_internet_orders',
                                'legacy_name': 'sfrmAdmin_InternetOrders',
                                'label': 'sfrmAdmin_InternetOrders',
                                'resolved_table_slug': 'system_settings',
                                'resolved_query_slug': 'qry_system_settings',
                                'is_continuous': False,
                                'layout_mode': 'canvas',
                                'default_view': 0,
                                'split_form_orientation': 1,
                                'allow_edits': True,
                                'allow_additions': False,
                                'allow_deletions': False,
                                'tabs': [],
                                'lookup_sources': {},
                                'option_group_modes': None},
 'sfrm_admin_reset_dates': {'slug': 'sfrm_admin_reset_dates',
                            'legacy_name': 'sfrmAdmin_ResetDates',
                            'label': 'Reset Dates',
                            'resolved_table_slug': None,
                            'resolved_query_slug': None,
                            'is_continuous': False,
                            'layout_mode': 'canvas',
                            'default_view': 0,
                            'split_form_orientation': 1,
                            'allow_edits': True,
                            'allow_additions': False,
                            'allow_deletions': False,
                            'tabs': [],
                            'lookup_sources': {},
                            'option_group_modes': None},
 'sfrm_admin_system_settings': {'slug': 'sfrm_admin_system_settings',
                                'legacy_name': 'sfrmAdmin_SystemSettings',
                                'label': 'sfrmAdmin_SystemSettings',
                                'resolved_table_slug': 'system_settings',
                                'resolved_query_slug': 'qry_system_settings',
                                'is_continuous': True,
                                'layout_mode': 'canvas',
                                'default_view': 0,
                                'split_form_orientation': 1,
                                'allow_edits': True,
                                'allow_additions': False,
                                'allow_deletions': False,
                                'tabs': [],
                                'lookup_sources': {},
                                'option_group_modes': None},
 'sfrm_customer_detail_order_list': {'slug': 'sfrm_customer_detail_order_list',
                                     'legacy_name': 'sfrmCustomerDetail_OrderList',
                                     'label': 'sfrmCustomerDetail_OrderList',
                                     'resolved_table_slug': 'order_status',
                                     'resolved_query_slug': 'qry_orders',
                                     'is_continuous': True,
                                     'layout_mode': 'canvas',
                                     'default_view': 0,
                                     'split_form_orientation': 1,
                                     'allow_edits': True,
                                     'allow_additions': False,
                                     'allow_deletions': False,
                                     'tabs': [],
                                     'lookup_sources': {},
                                     'option_group_modes': None},
 'sfrm_customer_detail_product_list': {'slug': 'sfrm_customer_detail_product_list',
                                       'legacy_name': 'sfrmCustomerDetail_ProductList',
                                       'label': 'sfrmCustomerDetail_ProductList',
                                       'resolved_table_slug': None,
                                       'resolved_query_slug': 'qry_customer_product_summary',
                                       'is_continuous': True,
                                       'layout_mode': 'canvas',
                                       'default_view': 0,
                                       'split_form_orientation': 1,
                                       'allow_edits': True,
                                       'allow_additions': False,
                                       'allow_deletions': False,
                                       'tabs': [],
                                       'lookup_sources': {},
                                       'option_group_modes': None},
 'sfrm_employee_detail_order_list': {'slug': 'sfrm_employee_detail_order_list',
                                     'legacy_name': 'sfrmEmployeeDetail_OrderList',
                                     'label': 'sfrmEmployeeDetail_OrderList',
                                     'resolved_table_slug': 'order_status',
                                     'resolved_query_slug': 'qry_orders',
                                     'is_continuous': True,
                                     'layout_mode': 'canvas',
                                     'default_view': 0,
                                     'split_form_orientation': 1,
                                     'allow_edits': True,
                                     'allow_additions': False,
                                     'allow_deletions': False,
                                     'tabs': [],
                                     'lookup_sources': {},
                                     'option_group_modes': None},
 'sfrm_main_menu_learn': {'slug': 'sfrm_main_menu_learn',
                          'legacy_name': 'sfrmMainMenu_Learn',
                          'label': 'Learn About Northwind',
                          'resolved_table_slug': None,
                          'resolved_query_slug': None,
                          'is_continuous': False,
                          'layout_mode': 'canvas',
                          'default_view': 0,
                          'split_form_orientation': 1,
                          'allow_edits': True,
                          'allow_additions': True,
                          'allow_deletions': True,
                          'tabs': [],
                          'lookup_sources': {},
                          'option_group_modes': None},
 'sfrm_main_menu_order_list': {'slug': 'sfrm_main_menu_order_list',
                               'legacy_name': 'sfrmMainMenu_OrderList',
                               'label': 'Order List',
                               'resolved_table_slug': 'order_status',
                               'resolved_query_slug': 'qry_orders',
                               'is_continuous': True,
                               'layout_mode': 'canvas',
                               'default_view': 0,
                               'split_form_orientation': 1,
                               'allow_edits': True,
                               'allow_additions': False,
                               'allow_deletions': False,
                               'tabs': [],
                               'lookup_sources': {},
                               'option_group_modes': {'mode': 'filter',
                                                      'options': {'1': {'field': 'status_id',
                                                                        'op': '!=',
                                                                        'value': 1},
                                                                  '2': {'field': 'order_date',
                                                                        'op': 'last_n_days',
                                                                        'days': 30},
                                                                  '3': {'field': 'employee_id',
                                                                        'op': '==',
                                                                        'extra_key': 'current_employee_id'}}}},
 'sfrm_main_menu_product_list': {'slug': 'sfrm_main_menu_product_list',
                                 'legacy_name': 'sfrmMainMenu_ProductList',
                                 'label': 'Product List',
                                 'resolved_table_slug': 'products',
                                 'resolved_query_slug': 'qry_products',
                                 'is_continuous': True,
                                 'layout_mode': 'canvas',
                                 'default_view': 0,
                                 'split_form_orientation': 1,
                                 'allow_edits': True,
                                 'allow_additions': False,
                                 'allow_deletions': False,
                                 'tabs': [],
                                 'lookup_sources': {},
                                 'option_group_modes': None},
 'sfrm_main_menu_reports': {'slug': 'sfrm_main_menu_reports',
                            'legacy_name': 'sfrmMainMenu_Reports',
                            'label': 'Reports',
                            'resolved_table_slug': None,
                            'resolved_query_slug': None,
                            'is_continuous': False,
                            'layout_mode': 'canvas',
                            'default_view': 0,
                            'split_form_orientation': 1,
                            'allow_edits': True,
                            'allow_additions': True,
                            'allow_deletions': True,
                            'tabs': [],
                            'lookup_sources': {},
                            'option_group_modes': None},
 'sfrm_order_details': {'slug': 'sfrm_order_details',
                        'legacy_name': 'sfrmOrderDetails',
                        'label': 'sfrmOrderDetails',
                        'resolved_table_slug': 'order_details',
                        'resolved_query_slug': 'qry_order_details',
                        'is_continuous': True,
                        'layout_mode': 'canvas',
                        'default_view': 0,
                        'split_form_orientation': 1,
                        'allow_edits': True,
                        'allow_additions': True,
                        'allow_deletions': True,
                        'tabs': [],
                        'lookup_sources': {'product_id': {'query_slug': 'qrycbo_products',
                                                          'value_attr': 'product_id',
                                                          'label_attr': 'product_name',
                                                          'table_slug': 'products'}},
                        'option_group_modes': None},
 'sfrm_orders_by_customer': {'slug': 'sfrm_orders_by_customer',
                             'legacy_name': 'sfrmOrders_ByCustomer',
                             'label': 'sfrmOrders_ByCustomer',
                             'resolved_table_slug': 'order_status',
                             'resolved_query_slug': 'qry_orders',
                             'is_continuous': True,
                             'layout_mode': 'canvas',
                             'default_view': 0,
                             'split_form_orientation': 1,
                             'allow_edits': True,
                             'allow_additions': False,
                             'allow_deletions': False,
                             'tabs': [],
                             'lookup_sources': {},
                             'option_group_modes': None},
 'sfrm_orders_most_recent': {'slug': 'sfrm_orders_most_recent',
                             'legacy_name': 'sfrmOrders_MostRecent',
                             'label': 'sfrmOrders_MostRecent',
                             'resolved_table_slug': None,
                             'resolved_query_slug': 'qry_orders_most_recent_order_date',
                             'is_continuous': True,
                             'layout_mode': 'canvas',
                             'default_view': 0,
                             'split_form_orientation': 1,
                             'allow_edits': True,
                             'allow_additions': False,
                             'allow_deletions': False,
                             'tabs': [],
                             'lookup_sources': {},
                             'option_group_modes': {'mode': 'query',
                                                    'options': {'1': {'query_slug': 'qry_orders_most_recent_order_date'},
                                                                '2': {'query_slug': 'qry_orders_most_recent_modified_on'},
                                                                '3': {'query_slug': 'qry_orders_most_recent_customer'},
                                                                '4': {'query_slug': 'qry_orders_most_recent_employee'}}}},
 'sfrm_product_detail_order_list': {'slug': 'sfrm_product_detail_order_list',
                                    'legacy_name': 'sfrmProductDetail_OrderList',
                                    'label': 'sfrmProductDetail_OrderList',
                                    'resolved_table_slug': None,
                                    'resolved_query_slug': 'qry_product_orders',
                                    'is_continuous': True,
                                    'layout_mode': 'canvas',
                                    'default_view': 2,
                                    'split_form_orientation': 1,
                                    'allow_edits': False,
                                    'allow_additions': False,
                                    'allow_deletions': False,
                                    'tabs': [],
                                    'lookup_sources': {},
                                    'option_group_modes': None}}
MACRO_META: dict[str, dict[str, Any]] = {'auto_exec': {'legacy_name': 'AutoExec',
               'slug': 'auto_exec',
               'label': 'AutoExec',
               'is_startup_macro': True,
               'classification': 'startup',
               'actions': ['OpenForm', 'RunCode'],
               'com_traps': [],
               'steps': [{'sub_macro': 'Main',
                          'action': 'OpenForm',
                          'condition': None,
                          'argument': '1',
                          'comment': None},
                         {'sub_macro': 'Main',
                          'action': 'OpenForm',
                          'condition': 'Not [CurrentProject].[IsTrusted]',
                          'argument': '0',
                          'comment': None},
                         {'sub_macro': 'Main',
                          'action': 'RunCode',
                          'condition': '[CurrentProject].[IsTrusted]',
                          'argument': 'Startup()',
                          'comment': None}],
               'min_role': 'editor',
               'source_file': 'macros/AutoExec.macro'},
 'mac_filter_orders': {'legacy_name': 'macFilterOrders',
                       'slug': 'mac_filter_orders',
                       'label': 'macFilterOrders',
                       'is_startup_macro': False,
                       'classification': 'business_workflow',
                       'actions': ['SetFilter', 'SetLocalVar'],
                       'com_traps': [],
                       'steps': [{'sub_macro': 'Main',
                                  'action': 'SetLocalVar',
                                  'condition': None,
                                  'argument': '[fraFilter]=1',
                                  'comment': None},
                                 {'sub_macro': 'Main',
                                  'action': 'SetLocalVar',
                                  'condition': None,
                                  'argument': '[LocalVars]![__*L0_]',
                                  'comment': None},
                                 {'sub_macro': 'Main',
                                  'action': 'SetFilter',
                                  'condition': '[LocalVars]![__*L0C_]',
                                  'argument': '[StatusID]<>1',
                                  'comment': None},
                                 {'sub_macro': 'Main',
                                  'action': 'SetLocalVar',
                                  'condition': None,
                                  'argument': '(Not [LocalVars]![__*L0_]) And ([fraFilter]=2)',
                                  'comment': None},
                                 {'sub_macro': 'Main',
                                  'action': 'SetLocalVar',
                                  'condition': None,
                                  'argument': '[LocalVars]![__*L0_] Or [LocalVars]![__*L0E_]',
                                  'comment': None},
                                 {'sub_macro': 'Main',
                                  'action': 'SetLocalVar',
                                  'condition': None,
                                  'argument': '[LocalVars]![__*L0E_]',
                                  'comment': None},
                                 {'sub_macro': 'Main',
                                  'action': 'SetFilter',
                                  'condition': '[LocalVars]![__*L0C_]',
                                  'argument': '[OrderDate]>=DateAdd("d",-30,Date())',
                                  'comment': None},
                                 {'sub_macro': 'Main',
                                  'action': 'SetLocalVar',
                                  'condition': None,
                                  'argument': '(Not [LocalVars]![__*L0_]) And ([fraFilter]=3)',
                                  'comment': None},
                                 {'sub_macro': 'Main',
                                  'action': 'SetLocalVar',
                                  'condition': None,
                                  'argument': '[LocalVars]![__*L0_] Or [LocalVars]![__*L0E_]',
                                  'comment': None},
                                 {'sub_macro': 'Main',
                                  'action': 'SetLocalVar',
                                  'condition': None,
                                  'argument': '[LocalVars]![__*L0E_]',
                                  'comment': None},
                                 {'sub_macro': 'Main',
                                  'action': 'SetFilter',
                                  'condition': '[LocalVars]![__*L0C_]',
                                  'argument': '[EmployeeID]=[TempVars]![UserID]',
                                  'comment': None},
                                 {'sub_macro': 'Main',
                                  'action': 'SetLocalVar',
                                  'condition': None,
                                  'argument': 'False',
                                  'comment': None}],
                       'min_role': 'editor',
                       'source_file': 'macros/macFilterOrders.macro'},
 'mac_main_menu_update_subs': {'legacy_name': 'macMainMenu_UpdateSubs',
                               'slug': 'mac_main_menu_update_subs',
                               'label': 'macMainMenu_UpdateSubs',
                               'is_startup_macro': False,
                               'classification': 'business_workflow',
                               'actions': ['OnError',
                                           'RunCode',
                                           'SetLocalVar',
                                           'SetTempVar',
                                           'SetValue'],
                               'com_traps': [],
                               'steps': [{'sub_macro': 'Main',
                                          'action': 'SetValue',
                                          'condition': None,
                                          'argument': '"Open: " & '
                                                      'DCount("*","Orders","StatusID<>1")',
                                          'comment': 'Open Orders: count the orders that are not '
                                                     'in a status of Closed.'},
                                         {'sub_macro': 'Main',
                                          'action': 'SetTempVar',
                                          'condition': None,
                                          'argument': 'DateDiff("n",DMax("OrderDate","Orders"),Now())',
                                          'comment': 'Last new order: Get the most recent order '
                                                     'date/time using DMax, then calculate the '
                                                     'difference between that date and right now.'},
                                         {'sub_macro': 'Main',
                                          'action': 'SetLocalVar',
                                          'condition': None,
                                          'argument': '[TempVars]![Minutes]>60*24*30',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetLocalVar',
                                          'condition': None,
                                          'argument': '[LocalVars]![__*L0_]',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetValue',
                                          'condition': '[LocalVars]![__*L0C_]',
                                          'argument': '"Last new: " & '
                                                      'DateDiff("m",DMax("OrderDate","Orders"),Now()) '
                                                      '& " months ago."',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetLocalVar',
                                          'condition': None,
                                          'argument': '(Not [LocalVars]![__*L0_]) And '
                                                      '([TempVars]![Minutes]>60*24)',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetLocalVar',
                                          'condition': None,
                                          'argument': '[LocalVars]![__*L0_] Or '
                                                      '[LocalVars]![__*L0E_]',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetLocalVar',
                                          'condition': None,
                                          'argument': '[LocalVars]![__*L0E_]',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetValue',
                                          'condition': '[LocalVars]![__*L0C_]',
                                          'argument': '"Last new: " & '
                                                      'DateDiff("d",DMax("OrderDate","Orders"),Now()) '
                                                      '& " days ago."',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetLocalVar',
                                          'condition': None,
                                          'argument': '(Not [LocalVars]![__*L0_]) And '
                                                      '([TempVars]![Minutes]>60)',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetLocalVar',
                                          'condition': None,
                                          'argument': '[LocalVars]![__*L0_] Or '
                                                      '[LocalVars]![__*L0E_]',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetLocalVar',
                                          'condition': None,
                                          'argument': '[LocalVars]![__*L0E_]',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetValue',
                                          'condition': '[LocalVars]![__*L0C_]',
                                          'argument': '"Last new: " & '
                                                      'DateDiff("h",DMax("OrderDate","Orders"),Now()) '
                                                      '& " hours ago."',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetLocalVar',
                                          'condition': None,
                                          'argument': '(Not [LocalVars]![__*L0_])',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetValue',
                                          'condition': '[LocalVars]![__*L0C_]',
                                          'argument': '"Last new: " & '
                                                      'DateDiff("n",DMax("OrderDate","Orders"),Now()) '
                                                      '& " min ago."',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetLocalVar',
                                          'condition': None,
                                          'argument': 'False',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetValue',
                                          'condition': None,
                                          'argument': '"All: " & DCount("*","Customers") & ", with '
                                                      'Open Orders: " & '
                                                      'DCount("*","qryActiveCustomers")',
                                          'comment': 'Customers with Open Orders: Count the number '
                                                     'of Customers with an order that is not in a '
                                                     'status of Closed'},
                                         {'sub_macro': 'Main',
                                          'action': 'SetValue',
                                          'condition': None,
                                          'argument': '"Count: " & DCount("*","Employees")',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetTempVar',
                                          'condition': None,
                                          'argument': 'DCount("*","qryDistinctProductsThisWeek")',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetTempVar',
                                          'condition': None,
                                          'argument': 'DCount("*","Products")',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetValue',
                                          'condition': None,
                                          'argument': '"Count: " & [TempVars]![ProductsCount] & ", '
                                                      'Sold this week: " & '
                                                      '[TempVars]![ProductsSoldThisWeek]',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'RunCode',
                                          'condition': None,
                                          'argument': 'RequeryMainMenu ()',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'OnError',
                                          'condition': None,
                                          'argument': '0',
                                          'comment': 'Set the ControlTipText so Screen Readers can '
                                                     'read the label. This is required to pass '
                                                     'Accessibility. First invocation may raise '
                                                     'error 2001 so OnError is in place to '
                                                     'suppress that.'},
                                         {'sub_macro': 'Main',
                                          'action': 'SetValue',
                                          'condition': None,
                                          'argument': '[Forms]![frmMainMenu]![lblOrdersSub].[Caption]',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetValue',
                                          'condition': None,
                                          'argument': '[Forms]![frmMainMenu]![lblAddOrderSub].[Caption]',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetValue',
                                          'condition': None,
                                          'argument': '[Forms]![frmMainMenu]![lblCustomersSub].[Caption]',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetValue',
                                          'condition': None,
                                          'argument': '[Forms]![frmMainMenu]![lblEmployeesSub].[Caption]',
                                          'comment': None},
                                         {'sub_macro': 'Main',
                                          'action': 'SetValue',
                                          'condition': None,
                                          'argument': '[Forms]![frmMainMenu]![lblProductsSub].[Caption]',
                                          'comment': None}],
                               'min_role': 'editor',
                               'source_file': 'macros/macMainMenu_UpdateSubs.macro'},
 'mac_order_details_set_color': {'legacy_name': 'macOrderDetails_SetColor',
                                 'slug': 'mac_order_details_set_color',
                                 'label': 'macOrderDetails_SetColor',
                                 'is_startup_macro': False,
                                 'classification': 'ui_only',
                                 'actions': ['SetProperty', 'StopMacro'],
                                 'com_traps': [],
                                 'steps': [{'sub_macro': 'Main',
                                            'action': 'StopMacro',
                                            'condition': '[NewRecord]',
                                            'argument': None,
                                            'comment': None},
                                           {'sub_macro': 'Main',
                                            'action': 'SetProperty',
                                            'condition': None,
                                            'argument': '15921906',
                                            'comment': None},
                                           {'sub_macro': 'Main',
                                            'action': 'SetProperty',
                                            'condition': None,
                                            'argument': '15921906',
                                            'comment': None},
                                           {'sub_macro': 'Main',
                                            'action': 'SetProperty',
                                            'condition': None,
                                            'argument': '15921906',
                                            'comment': None},
                                           {'sub_macro': 'Main',
                                            'action': 'SetProperty',
                                            'condition': None,
                                            'argument': '15921906',
                                            'comment': None},
                                           {'sub_macro': 'Main',
                                            'action': 'StopMacro',
                                            'condition': '[StatusID]=3',
                                            'argument': None,
                                            'comment': None},
                                           {'sub_macro': 'Main',
                                            'action': 'SetProperty',
                                            'condition': None,
                                            'argument': '11776947',
                                            'comment': None},
                                           {'sub_macro': 'Main',
                                            'action': 'StopMacro',
                                            'condition': '[StatusID]=2',
                                            'argument': None,
                                            'comment': None},
                                           {'sub_macro': 'Main',
                                            'action': 'SetProperty',
                                            'condition': None,
                                            'argument': '11776947',
                                            'comment': None},
                                           {'sub_macro': 'Main',
                                            'action': 'StopMacro',
                                            'condition': '[StatusID]=4',
                                            'argument': None,
                                            'comment': None},
                                           {'sub_macro': 'Main',
                                            'action': 'SetProperty',
                                            'condition': None,
                                            'argument': '11776947',
                                            'comment': None},
                                           {'sub_macro': 'Main',
                                            'action': 'StopMacro',
                                            'condition': '[StatusID]=5',
                                            'argument': None,
                                            'comment': None},
                                           {'sub_macro': 'Main',
                                            'action': 'SetProperty',
                                            'condition': None,
                                            'argument': '11776947',
                                            'comment': None}],
                                 'min_role': 'editor',
                                 'source_file': 'macros/macOrderDetails_SetColor.macro'}}
EXTERNAL_DATA_CONFIG: dict[str, Any] = {'enabled': True,
 'spec_storage_mode': 'hybrid',
 'server_spec_dir': './local_specs',
 'max_import_rows': 10000,
 'max_export_rows': 50000,
 'functions': {'import_excel': True,
               'import_csv': True,
               'import_xml': False,
               'import_html': False,
               'export_excel': True,
               'export_csv': True,
               'export_pdf': True,
               'export_xml': False,
               'export_word': False,
               'export_html': False,
               'export_email': False,
               'saved_imports': True,
               'saved_exports': True},
 'import_allowed_tables': ['*'],
 'export_allowed_objects': ['*']}

FILTER_KEY_RE = re.compile(r"^filter\[(\d+)\]\[(field|type|value)\]$")
SORT_KEY_RE = re.compile(r"^sort\[(\d+)\]\[(field|dir)\]$")


@dataclass(frozen=True)
class CurrentUser:
    username: str
    role: str  # viewer | editor | admin


def get_db() -> Generator[Session, None, None]:
    """Dependency placeholder overridden by the host FastAPI container (TOOL-03 Sec. 2a)."""
    raise RuntimeError("get_db dependency must be overridden by the host application container.")


def get_current_user(request: Request) -> CurrentUser:
    """Fail-closed ASM-06 authentication dependency (dev_bypass allowed strictly in dev/test)."""
    app_env = os.environ.get("APP_ENV", "dev").lower()
    auth_mode = os.environ.get("AUTH_MODE", "dev_bypass" if app_env in ("dev", "test") else "oidc_prod").lower()
    if app_env == "prod" and auth_mode == "dev_bypass":
        raise RuntimeError("SECURITY FATAL: AUTH_MODE=dev_bypass is forbidden when APP_ENV=prod (ASM-06).")
    if auth_mode == "dev_bypass":
        user = request.headers.get("X-Dev-User", "dev_admin")
        roles_hdr = request.headers.get("X-Dev-Roles", "admin")
        role = roles_hdr.split(",")[0].strip().lower() or "admin"
        return CurrentUser(username=user, role=role)
    session_user = getattr(request.state, "user", None)
    if session_user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    return CurrentUser(username=str(session_user.username), role=str(session_user.role))


def require_role(min_role: str):
    rank_map = nav_registry.ROLE_RANK

    def _checker(user: Annotated[CurrentUser, Depends(get_current_user)]) -> CurrentUser:
        if rank_map.get(user.role.lower(), 0) < rank_map.get(min_role.lower(), 1):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=f"Requires role >= {min_role}")
        return user

    return _checker


DbSession = Annotated[Session, Depends(get_db)]
ViewerUser = Annotated[CurrentUser, Depends(require_role("viewer"))]
EditorUser = Annotated[CurrentUser, Depends(require_role("editor"))]

CSRF_COOKIE_NAME = "mig_csrf"

_FORM_CONTEXT_HOOKS: list[Any] = []


def register_form_context_hook(fn: Any) -> Any:
    """Register a custom (db, form_slug, user, request, record) -> dict hook from router.py (CUSTOM_EXTENSIONS)."""
    if fn not in _FORM_CONTEXT_HOOKS:
        _FORM_CONTEXT_HOOKS.append(fn)
    return fn


def _ensure_csrf_token(request: Request) -> str:
    return request.cookies.get(CSRF_COOKIE_NAME) or secrets.token_urlsafe(24)


def _attach_csrf_cookie(response: Response, token: str) -> Response:
    response.set_cookie(CSRF_COOKIE_NAME, token, httponly=False, samesite="lax", path="/")
    return response


async def verify_csrf(request: Request) -> None:
    """Double-submit cookie CSRF guard (SPEC-04 Sec. 2): always enforced in prod and whenever cookie is set."""
    cookie_tok = request.cookies.get(CSRF_COOKIE_NAME)
    app_env = os.environ.get("APP_ENV", "dev").lower()
    if not cookie_tok and app_env != "prod":
        return
    submitted = request.headers.get("X-CSRF-Token")
    ctype = request.headers.get("content-type", "")
    if not submitted and ("application/x-www-form-urlencoded" in ctype or "multipart/form-data" in ctype):
        form = await request.form()
        raw = form.get("csrf_token")
        submitted = str(raw) if raw is not None else None
    if not cookie_tok or not submitted or not secrets.compare_digest(cookie_tok, submitted):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF token validation failed.")


CsrfGuard = Annotated[None, Depends(verify_csrf)]


def _build_templates() -> Jinja2Templates:
    app_tpl_dir = Path(__file__).resolve().parent / "templates"
    loaders = [FileSystemLoader(str(app_tpl_dir))]
    # Discover central ui_shell/templates via ui-shell-ref symlink or installed package
    for candidate in (
        Path.cwd() / "ui-shell-ref" / "templates",
        Path(__file__).resolve().parents[4] / "ui-shell-ref" / "templates",
    ):
        if candidate.is_dir():
            loaders.append(FileSystemLoader(str(candidate)))
            break
    else:
        try:
            import ui_shell  # type: ignore

            loaders.append(FileSystemLoader(str(ui_shell.TEMPLATES_DIR)))
        except ImportError:
            pass
    templates = Jinja2Templates(directory=str(app_tpl_dir))
    templates.env.loader = ChoiceLoader(loaders)
    return templates


templates = _build_templates()
router = APIRouter(prefix=MOUNT_PREFIX, tags=["general_services:northwind_starter_antigravity"])


def _load_external_data_module() -> Any | None:
    try:
        from ui_shell import external_data as ext_mod  # type: ignore[import-not-found]
        return ext_mod
    except ImportError:
        for cand in (Path.cwd() / "ui-shell-ref", Path(__file__).resolve().parents[4] / "ui-shell-ref"):
            if cand.is_dir():
                parent = str(cand.resolve().parent)
                if parent not in sys.path:
                    sys.path.insert(0, parent)
                try:
                    from ui_shell import external_data as ext_mod  # type: ignore[import-not-found]
                    return ext_mod
                except ImportError:
                    pass
    return None


_EXT_MOD = _load_external_data_module()
_GET_EXT_CFG = (
    _EXT_MOD.attach_external_data_routes(
        router,
        app_slug=APP_SLUG,
        app_title=APP_TITLE,
        mount_prefix=MOUNT_PREFIX,
        app_dir=APP_DIR,
        compiled_config=EXTERNAL_DATA_CONFIG,
        templates=templates,
        table_meta=TABLE_META,
        query_meta=queries_gen.SAVED_QUERY_META,
        report_meta=report_service_gen.REPORT_META,
        get_db=get_db,
        require_viewer=require_role("viewer"),
        require_editor=require_role("editor"),
        verify_csrf=verify_csrf,
        queries_mod=queries_gen,
        crud_mod=crud_service_gen,
        schemas_mod=schemas_gen,
        models_mod=models_gen,
        report_mod=report_service_gen,
        nav_filter_fn=nav_registry.filter_nav_for_role,
        nav_categories_fn=nav_registry.filter_nav_categories_for_role,
        ensure_csrf_fn=_ensure_csrf_token,
        attach_csrf_fn=_attach_csrf_cookie,
    )
    if _EXT_MOD is not None
    else None
)


def _get_external_data_menu(user_role: str) -> list[dict[str, Any]]:
    if _EXT_MOD is None or _GET_EXT_CFG is None:
        return []
    return list(_EXT_MOD.build_external_data_menu(_GET_EXT_CFG(), mount_prefix=MOUNT_PREFIX, user_role=user_role))


def _load_relationships_module() -> Any | None:
    try:
        from ui_shell import relationships as rel_mod  # type: ignore[import-not-found]
        return rel_mod
    except ImportError:
        for cand in (Path.cwd() / "ui-shell-ref", Path(__file__).resolve().parents[4] / "ui-shell-ref"):
            if cand.is_dir():
                parent = str(cand.resolve().parent)
                if parent not in sys.path:
                    sys.path.insert(0, parent)
                try:
                    from ui_shell import relationships as rel_mod  # type: ignore[import-not-found]
                    return rel_mod
                except ImportError:
                    pass
    return None


_REL_MOD = _load_relationships_module()
if _REL_MOD is not None:
    _REL_MOD.attach_relationships_route(
        router,
        app_slug=APP_SLUG,
        app_title=APP_TITLE,
        mount_prefix=MOUNT_PREFIX,
        templates=templates,
        table_meta=TABLE_META,
        relations_meta=RELATIONS_META,
        require_viewer=require_role("viewer"),
        nav_groups_fn=nav_registry.filter_nav_for_role,
        nav_categories_fn=nav_registry.filter_nav_categories_for_role,
        external_data_menu_fn=_get_external_data_menu,
        show_document_tabs=SHOW_DOCUMENT_TABS,
    )


@router.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok", "app": APP_SLUG, "domain": "general_services"}


@router.get("/", response_class=HTMLResponse)
def app_index() -> RedirectResponse:
    if STARTUP_FORM_SLUG and STARTUP_FORM_SLUG in FORM_META:
        return RedirectResponse(url=f"{MOUNT_PREFIX}/forms/{STARTUP_FORM_SLUG}", status_code=302)
    if FIRST_TABLE_SLUG:
        return RedirectResponse(url=f"{MOUNT_PREFIX}/tables/{FIRST_TABLE_SLUG}", status_code=302)
    raise HTTPException(status_code=404, detail="No tables configured.")


@router.get("/tables/{table_slug}", response_class=HTMLResponse)
def table_view(
    table_slug: str,
    request: Request,
    user: ViewerUser,
) -> Response:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
    is_htmx = request.headers.get("HX-Request", "").lower() == "true"
    csrf_tok = _ensure_csrf_token(request)
    ctx = {
        "request": request,
        "app_title": APP_TITLE,
        "app_home_url": f"{MOUNT_PREFIX}/",
        "mount_prefix": MOUNT_PREFIX,
        "current_user": user,
        "nav_groups": nav_registry.filter_nav_for_role(user.role),
        "nav_categories": nav_registry.filter_nav_categories_for_role(user.role),
        "external_data_menu": _get_external_data_menu(user.role),
        "show_document_tabs": SHOW_DOCUMENT_TABS,
        "active_nav_slug": table_slug,
        "table_meta": meta,
        "csrf_token": csrf_tok,
        "is_htmx_partial": is_htmx,
        "can_edit": (not meta["readonly"]) and nav_registry.ROLE_RANK.get(user.role.lower(), 0) >= 2,
    }
    resp = templates.TemplateResponse(request, f"northwind_starter_antigravity/tables/{table_slug}.html", ctx)
    return _attach_csrf_cookie(resp, csrf_tok)


def _extract_tabulator_params(request: Request) -> tuple[list[tuple[str, str, str]], str | None, str]:
    raw_filters: dict[str, dict[str, str]] = {}
    raw_sorts: dict[str, dict[str, str]] = {}
    for k, v in request.query_params.items():
        mf = FILTER_KEY_RE.match(k)
        if mf:
            raw_filters.setdefault(mf.group(1), {})[mf.group(2)] = v
            continue
        ms = SORT_KEY_RE.match(k)
        if ms:
            raw_sorts.setdefault(ms.group(1), {})[ms.group(2)] = v

    filter_specs: list[tuple[str, str, str]] = []
    for key in sorted(raw_filters.keys(), key=int):
        item = raw_filters[key]
        if "field" in item and ("value" in item or item.get("type") in ("is_null", "not_null")):
            filter_specs.append((item["field"], item.get("type") or "like", item.get("value", "")))

    sort_field: str | None = None
    sort_dir = "asc"
    if raw_sorts:
        first_sort = raw_sorts[min(raw_sorts.keys(), key=int)]
        sort_field = first_sort.get("field")
        sort_dir = first_sort.get("dir", "asc")
    return filter_specs, sort_field, sort_dir


@router.get("/api/tables/{table_slug}")
def api_list_table(
    table_slug: str,
    request: Request,
    db: DbSession,
    user: ViewerUser,
    page: int = 1,
    size: int = 50,
    q: str | None = None,
) -> dict[str, Any]:
    if table_slug not in TABLE_META:
        raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
    filter_specs, sort_field, sort_dir = _extract_tabulator_params(request)
    rows, total = queries_gen.query_table_page(
        db,
        table_slug,
        page=page,
        size=size,
        sort_field=sort_field,
        sort_dir=sort_dir,
        filter_specs=filter_specs,
        quick_search=q,
    )
    out_schema = schemas_gen.SCHEMA_REGISTRY[table_slug]["out"]
    data = [out_schema.model_validate(r).model_dump(mode="json") for r in rows]
    last_page = max(1, math.ceil(total / max(1, size)))
    return {"last_page": last_page, "last_row": total, "data": data}


@router.post("/api/tables/{table_slug}/replace-preview")
async def api_replace_preview(
    table_slug: str,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> dict[str, Any]:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
    if meta["readonly"]:
        raise HTTPException(status_code=403, detail="Table is read-only.")
    body = await request.json()
    field = str(body.get("field") or "").strip().lower()
    find_text = str(body.get("find_text") or "")
    replace_text = str(body.get("replace_text") or "")
    match_mode = str(body.get("match_mode") or "any").lower()
    match_case = bool(body.get("match_case", False))
    editable_str_cols = {c["attr_name"] for c in meta["columns"] if c["py_type"] == "str" and not c["is_pk"] and not c["is_identity"]}
    if field not in editable_str_cols:
        raise HTTPException(status_code=422, detail=f"Column '{field}' does not support text replace.")
    if not find_text:
        raise HTTPException(status_code=422, detail="find_text is required.")
    return crud_service_gen.preview_replace_field(
        db,
        table_slug,
        field=field,
        find_text=find_text,
        replace_text=replace_text,
        match_mode=match_mode,
        match_case=match_case,
    )


@router.post("/api/tables/{table_slug}/replace-commit")
async def api_replace_commit(
    table_slug: str,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> dict[str, Any]:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
    if meta["readonly"]:
        raise HTTPException(status_code=403, detail="Table is read-only.")
    body = await request.json()
    field = str(body.get("field") or "").strip().lower()
    find_text = str(body.get("find_text") or "")
    replace_text = str(body.get("replace_text") or "")
    match_mode = str(body.get("match_mode") or "any").lower()
    match_case = bool(body.get("match_case", False))
    editable_str_cols = {c["attr_name"] for c in meta["columns"] if c["py_type"] == "str" and not c["is_pk"] and not c["is_identity"]}
    if field not in editable_str_cols:
        raise HTTPException(status_code=422, detail=f"Column '{field}' does not support text replace.")
    if not find_text:
        raise HTTPException(status_code=422, detail="find_text is required.")
    updated_count = crud_service_gen.commit_replace_field(
        db,
        table_slug,
        field=field,
        find_text=find_text,
        replace_text=replace_text,
        match_mode=match_mode,
        match_case=match_case,
        actor=user.username,
        request_id=request.headers.get("X-Request-ID"),
    )
    return {"updated_count": updated_count}


@router.post("/api/tables/{table_slug}", status_code=status.HTTP_201_CREATED)
async def api_create_record(
    table_slug: str,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> JSONResponse:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
    if meta["readonly"]:
        raise HTTPException(status_code=403, detail="Table is read-only.")
    payload = await request.json()
    try:
        obj = crud_service_gen.create_record(
            db, table_slug, payload, actor=user.username, request_id=request.headers.get("X-Request-ID")
        )
    except ValidationError as exc:
        return JSONResponse(status_code=422, content={"detail": exc.errors()})
    out_schema = schemas_gen.SCHEMA_REGISTRY[table_slug]["out"]
    return JSONResponse(
        status_code=201,
        content=out_schema.model_validate(obj).model_dump(mode="json"),
        headers={"HX-Trigger": '{"toast": "Record created"}'},
    )


@router.patch("/api/tables/{table_slug}/{pk_value}")
async def api_update_record(
    table_slug: str,
    pk_value: str,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> JSONResponse:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
    if meta["readonly"]:
        raise HTTPException(status_code=403, detail="Table is read-only.")
    payload = await request.json()
    typed_pk: Any = int(pk_value) if pk_value.lstrip("-").isdigit() else pk_value
    try:
        obj = crud_service_gen.update_record(
            db, table_slug, typed_pk, payload, actor=user.username, request_id=request.headers.get("X-Request-ID")
        )
    except ValidationError as exc:
        return JSONResponse(status_code=422, content={"detail": exc.errors()})
    except crud_service_gen.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except crud_service_gen.ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    out_schema = schemas_gen.SCHEMA_REGISTRY[table_slug]["out"]
    return JSONResponse(
        status_code=200,
        content=out_schema.model_validate(obj).model_dump(mode="json"),
        headers={"HX-Trigger": '{"toast": "Record updated"}'},
    )


@router.delete("/api/tables/{table_slug}/{pk_value}")
def api_delete_record(
    table_slug: str,
    pk_value: str,
    version: int,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> JSONResponse:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
    if meta["readonly"]:
        raise HTTPException(status_code=403, detail="Table is read-only.")
    typed_pk: Any = int(pk_value) if pk_value.lstrip("-").isdigit() else pk_value
    try:
        crud_service_gen.delete_record(
            db,
            table_slug,
            typed_pk,
            expected_version=version,
            actor=user.username,
            request_id=request.headers.get("X-Request-ID"),
        )
    except crud_service_gen.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except crud_service_gen.ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return JSONResponse(
        status_code=200,
        content={"deleted": True, "id": typed_pk},
        headers={"HX-Trigger": '{"toast": "Record deleted"}'},
    )


@router.post("/api/tables/{table_slug}/bulk-update")
def api_bulk_update(
    table_slug: str,
    body: schemas_gen.BulkUpdateRequest,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> JSONResponse:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
    if meta["readonly"]:
        raise HTTPException(status_code=403, detail="Table is read-only.")
    try:
        updated = crud_service_gen.bulk_update_records(
            db, table_slug, body, actor=user.username, request_id=request.headers.get("X-Request-ID")
        )
    except ValidationError as exc:
        detail_msg = "; ".join(
            f"{'.'.join(str(p) for p in e.get('loc', ()))}: {e.get('msg', '')}" for e in exc.errors()
        )
        return JSONResponse(status_code=422, content={"detail": detail_msg})
    except crud_service_gen.ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return JSONResponse(
        status_code=200,
        content={"updated": updated},
        headers={"HX-Trigger": f'{{"toast": "Updated {updated} record(s)"}}'},
    )


@router.post("/api/tables/{table_slug}/bulk-delete")
def api_bulk_delete(
    table_slug: str,
    body: schemas_gen.BulkDeleteRequest,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> JSONResponse:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
    if meta["readonly"]:
        raise HTTPException(status_code=403, detail="Table is read-only.")
    if not body.items:
        raise HTTPException(status_code=422, detail="At least one record must be selected.")
    try:
        deleted = crud_service_gen.bulk_delete_records(
            db, table_slug, body, actor=user.username, request_id=request.headers.get("X-Request-ID")
        )
    except crud_service_gen.ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return JSONResponse(
        status_code=200,
        content={"deleted": deleted},
        headers={"HX-Trigger": f'{{"toast": "Deleted {deleted} record(s)"}}'},
    )


@router.get("/api/tables/{table_slug}/distinct/{field}")
def api_table_distinct_values(
    table_slug: str,
    field: str,
    db: DbSession,
    user: ViewerUser,
    limit: int = 200,
) -> dict[str, Any]:
    _ = user
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
    try:
        return queries_gen.query_distinct_values(db, table_slug, field, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/api/tables/{table_slug}/bulk-paste")
def api_bulk_paste(
    table_slug: str,
    body: schemas_gen.BulkPasteRequest,
    request: Request,
    db: DbSession,
    user: EditorUser,
    _csrf: CsrfGuard,
) -> JSONResponse:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
    if meta["readonly"]:
        raise HTTPException(status_code=403, detail="Table is read-only.")
    if not body.items:
        raise HTTPException(status_code=422, detail="At least one row is required for column paste.")
    editable_cols = {c["attr_name"] for c in meta["columns"] if not c["is_pk"] and not c["is_identity"]}
    target_field = body.field.strip().lower()
    if target_field not in editable_cols:
        raise HTTPException(status_code=422, detail=f"Column '{target_field}' is read-only or unknown.")
    try:
        updated = crud_service_gen.bulk_paste_column(
            db, table_slug, body, actor=user.username, request_id=request.headers.get("X-Request-ID")
        )
    except ValidationError as exc:
        detail_msg = "; ".join(
            f"{'.'.join(str(p) for p in e.get('loc', ()))}: {e.get('msg', '')}" for e in exc.errors()
        )
        return JSONResponse(status_code=422, content={"detail": detail_msg})
    except crud_service_gen.ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return JSONResponse(
        status_code=200,
        content={"updated": updated},
        headers={"HX-Trigger": f'{{"toast": "Pasted {updated} value(s)"}}'},
    )


@router.get("/tables/{table_slug}/export.xlsx")
def export_table_excel(
    table_slug: str,
    request: Request,
    db: DbSession,
    user: ViewerUser,
) -> Response:
    meta = TABLE_META.get(table_slug)
    if not meta:
        raise HTTPException(status_code=404, detail=f"Unknown table: {table_slug}")
    filter_specs, sort_field, sort_dir = _extract_tabulator_params(request)
    rows, _ = queries_gen.query_table_page(
        db, table_slug, page=1, size=10000, sort_field=sort_field, sort_dir=sort_dir, filter_specs=filter_specs
    )
    xlsx_bytes = crud_service_gen.export_table_xlsx(rows, meta["columns"], table_title=meta["title"])
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{table_slug}.xlsx"'},
    )


def _extract_form_view_params(request: Request) -> tuple[str, str, str, str, str]:
    search_q = (request.query_params.get("q") or "").strip()
    sort_spec = (request.query_params.get("sort") or "").strip()
    filter_field = (request.query_params.get("filter_field") or "").strip().lower()
    filter_op = (request.query_params.get("filter_op") or "=").strip().lower()
    filter_val = request.query_params.get("filter_val")
    if filter_val is None:
        filter_val = request.query_params.get("filter_value") or ""
    return search_q, sort_spec, filter_field, filter_op, str(filter_val)


def _apply_form_search_filter(
    stmt: Any,
    model: Any,
    tmeta: dict[str, Any],
    search_q: str,
    *,
    filter_field: str = "",
    filter_op: str = "=",
    filter_val: str = "",
) -> Any:
    if filter_field:
        col_map = {c["attr_name"]: c for c in tmeta["columns"]}
        col_meta = col_map.get(filter_field)
        if col_meta and hasattr(model, filter_field):
            stmt = queries_gen._apply_filter_predicate(
                stmt,
                getattr(model, filter_field),
                filter_op,
                filter_val,
                is_free_text=bool(col_meta.get("is_free_text") or col_meta.get("py_type") == "str"),
            )
    if not search_q:
        return stmt
    from sqlalchemy import func as sa_func
    from sqlalchemy import or_ as sa_or

    esc = search_q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pat = f"%{esc.upper()}%"
    preds = []
    for col_meta in tmeta["columns"]:
        if col_meta["py_type"] == "str" and hasattr(model, col_meta["attr_name"]):
            preds.append(sa_func.upper(getattr(model, col_meta["attr_name"])).like(pat, escape="\\"))
    return stmt.where(sa_or(*preds)) if preds else stmt


def _resolve_form_order_cols(model: Any, tmeta: dict[str, Any], sort_spec: str) -> tuple[list[Any], bool]:
    pk_attr = tmeta["pk_attr"]
    pk_col = getattr(model, pk_attr)
    if not sort_spec:
        return [pk_col.asc()], False
    parts = sort_spec.split(":", 1)
    fld = parts[0].strip().lower()
    direction = parts[1].strip().lower() if len(parts) > 1 else "asc"
    valid_attrs = {c["attr_name"] for c in tmeta["columns"]}
    if fld not in valid_attrs or not hasattr(model, fld):
        return [pk_col.asc()], False
    col = queries_gen._comparable_col(getattr(model, fld))
    primary = col.desc() if direction == "desc" else col.asc()
    if fld == pk_attr:
        return [primary], True
    return [primary, pk_col.asc()], True


def _load_form_nav_and_lookups(
    db: Session,
    fmeta: dict[str, Any],
    current_pk: Any = None,
    search_q: str = "",
    *,
    sort_spec: str = "",
    filter_field: str = "",
    filter_op: str = "=",
    filter_val: str = "",
) -> tuple[dict[str, Any], dict[str, list[tuple[str, str]]]]:
    from sqlalchemy import func as sa_func
    from sqlalchemy import select as sa_select

    is_filtered = bool(search_q or filter_field)
    record_nav: dict[str, Any] = {
        "total": 0,
        "pos": 0,
        "first_pk": None,
        "prev_pk": None,
        "next_pk": None,
        "last_pk": None,
        "options": [],
        "search_q": search_q,
        "is_filtered": is_filtered,
    }
    tslug = fmeta.get("resolved_table_slug")
    if tslug and tslug in TABLE_META and tslug in models_gen.MODEL_REGISTRY:
        model = models_gen.MODEL_REGISTRY[tslug]
        tmeta = TABLE_META[tslug]
        pk_attr = tmeta["pk_attr"]
        lbl_attr = next((c["attr_name"] for c in tmeta["columns"] if c["py_type"] == "str"), pk_attr)
        pk_col = getattr(model, pk_attr)
        fkwargs = {"filter_field": filter_field, "filter_op": filter_op, "filter_val": filter_val}

        cnt_stmt = _apply_form_search_filter(
            sa_select(sa_func.count()).select_from(model), model, tmeta, search_q, **fkwargs
        )
        total = int(db.execute(cnt_stmt).scalar_one() or 0)
        order_cols, has_custom_sort = _resolve_form_order_cols(model, tmeta, sort_spec)

        pos = 0
        first_pk = None
        prev_pk = None
        next_pk = None
        last_pk = None

        if has_custom_sort and total > 0:
            pk_list = list(
                db.execute(
                    _apply_form_search_filter(
                        sa_select(pk_col).order_by(*order_cols).limit(5000),
                        model,
                        tmeta,
                        search_q,
                        **fkwargs,
                    )
                ).scalars().all()
            )
            if pk_list:
                first_pk = pk_list[0]
                last_pk = pk_list[-1]
                if current_pk is not None:
                    typed_cur: Any = int(current_pk) if str(current_pk).lstrip("-").isdigit() else current_pk
                    if typed_cur in pk_list:
                        idx = pk_list.index(typed_cur)
                        pos = idx + 1
                        prev_pk = pk_list[idx - 1] if idx > 0 else None
                        next_pk = pk_list[idx + 1] if idx + 1 < len(pk_list) else None
        else:
            first_pk = db.execute(
                _apply_form_search_filter(
                    sa_select(pk_col).order_by(pk_col.asc()).limit(1), model, tmeta, search_q, **fkwargs
                )
            ).scalar_one_or_none()
            last_pk = db.execute(
                _apply_form_search_filter(
                    sa_select(pk_col).order_by(pk_col.desc()).limit(1), model, tmeta, search_q, **fkwargs
                )
            ).scalar_one_or_none()
            if current_pk is not None and total > 0:
                typed_cur = int(current_pk) if str(current_pk).lstrip("-").isdigit() else current_pk
                pos = int(
                    db.execute(
                        _apply_form_search_filter(
                            sa_select(sa_func.count()).select_from(model).where(pk_col <= typed_cur),
                            model,
                            tmeta,
                            search_q,
                            **fkwargs,
                        )
                    ).scalar_one()
                    or 0
                )
                prev_pk = db.execute(
                    _apply_form_search_filter(
                        sa_select(pk_col).where(pk_col < typed_cur).order_by(pk_col.desc()).limit(1),
                        model,
                        tmeta,
                        search_q,
                        **fkwargs,
                    )
                ).scalar_one_or_none()
                next_pk = db.execute(
                    _apply_form_search_filter(
                        sa_select(pk_col).where(pk_col > typed_cur).order_by(pk_col.asc()).limit(1),
                        model,
                        tmeta,
                        search_q,
                        **fkwargs,
                    )
                ).scalar_one_or_none()

        rows = db.execute(sa_select(model).order_by(*order_cols).limit(100)).scalars().all()
        opts: list[tuple[str, str]] = []
        for r in rows:
            pk_v = getattr(r, pk_attr)
            lbl_v = getattr(r, lbl_attr, None)
            disp = f"{lbl_v} (#{pk_v})" if lbl_v not in (None, "") and lbl_attr != pk_attr else f"#{pk_v}"
            opts.append((str(pk_v), disp))

        record_nav = {
            "total": total,
            "pos": pos,
            "first_pk": first_pk,
            "prev_pk": prev_pk,
            "next_pk": next_pk,
            "last_pk": last_pk,
            "options": opts,
            "search_q": search_q,
            "is_filtered": is_filtered,
        }

    lookup_options: dict[str, list[tuple[str, str]]] = {}
    for attr_name, lk in (fmeta.get("lookup_sources") or {}).items():
        val_attr = str(lk.get("value_attr", "id"))
        lbl_attr = str(lk.get("label_attr", val_attr))
        lk_qslug = lk.get("query_slug")
        if lk_qslug:
            if hasattr(queries, "execute_saved_query_ext"):
                _qcols, _qrows, _qerr = queries.execute_saved_query_ext(db, str(lk_qslug), limit=200)
            else:
                _qcols, _qrows, _qerr = queries.execute_saved_query(db, str(lk_qslug), limit=200)
            if not _qerr and _qrows:
                lk_opts_q: list[tuple[str, str]] = []
                for qr in _qrows:
                    low_map = {str(k).lower(): v for k, v in qr.items()}
                    v = low_map.get(val_attr.lower())
                    if v is None and _qcols:
                        v = qr.get(_qcols[0])
                    if v is None:
                        continue
                    lv = low_map.get(lbl_attr.lower())
                    if lv is None and len(_qcols) >= 2:
                        lv = qr.get(_qcols[1])
                    lk_opts_q.append((str(v), str(lv) if lv not in (None, "") else str(v)))
                if lk_opts_q:
                    lookup_options[attr_name] = lk_opts_q
                    continue
        lk_tbl = lk.get("table_slug")
        if not lk_tbl or lk_tbl not in models_gen.MODEL_REGISTRY:
            continue
        lk_model = models_gen.MODEL_REGISTRY[lk_tbl]
        if not hasattr(lk_model, val_attr):
            continue
        lk_rows = db.execute(sa_select(lk_model).limit(200)).scalars().all()
        lk_opts: list[tuple[str, str]] = []
        lk_tmeta = TABLE_META.get(lk_tbl, {})
        fallback_str_attr = next(
            (c["attr_name"] for c in lk_tmeta.get("columns", []) if c["py_type"] == "str"),
            val_attr,
        )
        for lr in lk_rows:
            v = getattr(lr, val_attr, None)
            if v is None:
                continue
            l_val = getattr(lr, lbl_attr, None) if hasattr(lk_model, lbl_attr) else None
            if lbl_attr == val_attr:
                fn = str(getattr(lr, "first_name", "") or "").strip() if hasattr(lk_model, "first_name") else ""
                ln = str(getattr(lr, "last_name", "") or "").strip() if hasattr(lk_model, "last_name") else ""
                comp = str(getattr(lr, "company", "") or "").strip() if hasattr(lk_model, "company") else ""
                if fn and ln:
                    l_val = f"{fn} {ln}"
                elif ln or fn or comp:
                    l_val = ln or fn or comp
                elif fallback_str_attr != val_attr:
                    l_val = getattr(lr, fallback_str_attr, None)
            lk_opts.append((str(v), str(l_val) if l_val not in (None, "") else str(v)))
        lookup_options[attr_name] = lk_opts

    return record_nav, lookup_options


def _json_safe_cell(v: Any) -> Any:
    from datetime import date, datetime
    from decimal import Decimal
    if isinstance(v, datetime):
        return v.isoformat(sep=" ", timespec="seconds")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, Decimal):
        return float(v)
    if hasattr(v, "read"):
        return str(v.read())
    return v


def _collect_form_extra_context(
    db: Session,
    form_slug: str,
    user: CurrentUser,
    request: Request,
    record: dict[str, Any],
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Invoke optional domain_service.get_form_context and registered hooks; returns (form_extra, rec_defaults)."""
    extra: dict[str, Any] = {}
    rec_defaults: dict[str, Any] = {}
    hooks: list[Any] = list(_FORM_CONTEXT_HOOKS)
    try:
        from .services import domain_service as _ds

        ds_hook = getattr(_ds, "get_form_context", None)
    except ImportError:
        ds_hook = None
    if callable(ds_hook) and ds_hook not in hooks:
        hooks.insert(0, ds_hook)
    for hook in hooks:
        res = hook(db, form_slug, user, request, record)
        if isinstance(res, dict):
            if isinstance(res.get("extra"), dict):
                extra.update(res["extra"])
            if isinstance(res.get("record_defaults"), dict):
                rec_defaults.update(res["record_defaults"])
            for k, v in res.items():
                if k not in ("extra", "record_defaults"):
                    extra[k] = v
    return extra, rec_defaults


def _render_form_response(
    request: Request,
    form_slug: str,
    user: CurrentUser,
    *,
    db: Session | None = None,
    record: dict[str, Any] | None = None,
    errors: dict[str, str] | None = None,
    banner: tuple[str, str, str] | None = None,
    status_code: int = 200,
    search_q: str = "",
) -> Response:
    fmeta = FORM_META[form_slug]
    is_htmx = request.headers.get("HX-Request", "").lower() == "true"
    embedded = request.query_params.get("embedded") == "1"
    q_param, sort_spec, filter_field, filter_op, filter_value = _extract_form_view_params(request)
    eff_q = search_q or q_param
    csrf_tok = _ensure_csrf_token(request)
    tmeta = TABLE_META.get(fmeta.get("resolved_table_slug") or "")
    rec = record or {}
    if tmeta:
        pk_attr = tmeta["pk_attr"]
    else:
        pk_attr = next((k for k in rec if str(k).endswith("_id")), None) or "id"
    record_nav: dict[str, Any] = {
        "total": 0,
        "pos": 0,
        "first_pk": None,
        "prev_pk": None,
        "next_pk": None,
        "last_pk": None,
        "options": [],
        "search_q": eff_q,
        "is_filtered": bool(eff_q or filter_field),
    }
    lookup_options: dict[str, list[tuple[str, str]]] = {}
    if db is not None:
        record_nav, lookup_options = _load_form_nav_and_lookups(
            db,
            fmeta,
            current_pk=rec.get(pk_attr),
            search_q=eff_q,
            sort_spec=sort_spec,
            filter_field=filter_field,
            filter_op=filter_op,
            filter_val=filter_value,
        )
    if (
        isinstance(STARTUP_PREFERENCE, dict)
        and db is not None
        and form_slug == str(STARTUP_PREFERENCE.get("form_slug") or STARTUP_FORM_SLUG)
    ):
        _sp_tbl = str(STARTUP_PREFERENCE.get("table_slug") or "")
        _sp_pk = STARTUP_PREFERENCE.get("pk_value")
        _sp_val_attr = str(STARTUP_PREFERENCE.get("value_attr") or "")
        _sp_chk_attr = str(STARTUP_PREFERENCE.get("checkbox_attr") or "show_welcome")
        _sp_model = models_gen.MODEL_REGISTRY.get(_sp_tbl)
        if _sp_model is not None and _sp_pk is not None and _sp_val_attr:
            _sp_row = db.get(_sp_model, _sp_pk)
            if _sp_row is not None:
                _sw_raw = getattr(_sp_row, _sp_val_attr, None)
                rec = {
                    **rec,
                    _sp_chk_attr: (
                        bool(_sw_raw)
                        if isinstance(_sw_raw, bool)
                        else str(_sw_raw or "").strip().lower() in ("-1", "1", "true", "yes")
                    ),
                }
    form_extra: dict[str, Any] = {}
    form_grid_rows: list[dict[str, Any]] = []
    form_grid_rows_alt: dict[str, Any] = {}
    if db is not None:
        form_extra, _rec_defaults = _collect_form_extra_context(db, form_slug, user, request, rec)
        for _dk, _dv in _rec_defaults.items():
            if not rec.get(_dk):
                rec = {**rec, _dk: _dv}
        if fmeta.get("is_continuous"):
            from sqlalchemy import select as sa_select
            _rows_q: list[dict[str, Any]] | None = None
            _qslug = fmeta.get("resolved_query_slug")
            if _qslug:
                if hasattr(queries, "execute_saved_query_ext"):
                    _qc, _qr, _qn = queries.execute_saved_query_ext(db, _qslug, limit=1000)
                else:
                    _qc, _qr, _qn = queries_gen.execute_saved_query(db, _qslug, limit=1000)
                if _qn is None:
                    _rows_q = _qr
            _tslug_c = fmeta.get("resolved_table_slug")
            if _rows_q is None and _tslug_c and _tslug_c in models_gen.MODEL_REGISTRY:
                _cmodel = models_gen.MODEL_REGISTRY[_tslug_c]
                _objs = list(db.execute(sa_select(_cmodel).limit(1000)).scalars().all())
                _rows_q = [
                    {prop.key: getattr(_obj, prop.key, None) for prop in _obj.__mapper__.column_attrs}
                    for _obj in _objs
                ]
            form_grid_rows = [
                {str(k): _json_safe_cell(v) for k, v in _r.items()}
                for _r in (_rows_q or [])
            ]
            _ogm = fmeta.get("option_group_modes")
            if isinstance(_ogm, dict) and _ogm.get("mode") == "query" and isinstance(_ogm.get("options"), dict):
                for _opt_val, _opt_cfg in _ogm["options"].items():
                    _aqslug = (
                        str(_opt_cfg.get("query_slug") or "").strip()
                        if isinstance(_opt_cfg, dict)
                        else ""
                    )
                    if not _aqslug:
                        continue
                    if hasattr(queries, "execute_saved_query_ext"):
                        _ac, _ar, _an = queries.execute_saved_query_ext(db, _aqslug, limit=1000)
                    else:
                        _ac, _ar, _an = queries_gen.execute_saved_query(db, _aqslug, limit=1000)
                    if _an is None:
                        form_grid_rows_alt[str(_opt_val)] = [
                            {str(k): _json_safe_cell(v) for k, v in _r.items()}
                            for _r in _ar
                        ]
    ctx = {
        "request": request,
        "app_title": APP_TITLE,
        "app_home_url": f"{MOUNT_PREFIX}/",
        "mount_prefix": MOUNT_PREFIX,
        "current_user": user,
        "nav_groups": nav_registry.filter_nav_for_role(user.role),
        "nav_categories": nav_registry.filter_nav_categories_for_role(user.role),
        "external_data_menu": _get_external_data_menu(user.role),
        "show_document_tabs": SHOW_DOCUMENT_TABS,
        "active_nav_slug": form_slug,
        "form_meta": fmeta,
        "table_meta": tmeta,
        "pk_attr": pk_attr,
        "form_extra": form_extra,
        "form_grid_rows": form_grid_rows,
        "form_grid_rows_alt": form_grid_rows_alt,
        "record": rec,
        "record_nav": record_nav,
        "lookup_options": lookup_options,
        "errors": errors or {},
        "banner": banner,
        "csrf_token": csrf_tok,
        "is_htmx_partial": is_htmx or embedded,
        "embedded": embedded,
        "filter_field": filter_field,
        "filter_value": filter_value,
        "can_edit": bool(
            tmeta
            and not tmeta["readonly"]
            and fmeta.get("allow_edits", True)
            and nav_registry.ROLE_RANK.get(user.role.lower(), 0) >= 2
        ),
    }
    _custom_tpl = APP_DIR / "templates" / APP_SLUG / "custom" / f"{form_slug}.html"
    _tpl_name = f"northwind_starter_antigravity/custom/{form_slug}.html" if _custom_tpl.is_file() else f"northwind_starter_antigravity/forms/{form_slug}.html"
    resp = templates.TemplateResponse(request, _tpl_name, ctx, status_code=status_code)
    return _attach_csrf_cookie(resp, csrf_tok)


@router.get("/forms/{form_slug}", response_class=HTMLResponse)
def form_new_view(form_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
    if form_slug not in FORM_META:
        raise HTTPException(status_code=404, detail=f"Unknown form: {form_slug}")
    fmeta = FORM_META[form_slug]
    rec: dict[str, Any] | None = None
    mode = (request.query_params.get("mode") or "").lower()
    embedded = request.query_params.get("embedded") == "1"
    search_q, sort_spec, filter_field, filter_op, filter_val = _extract_form_view_params(request)
    pos_raw = (request.query_params.get("pos") or "").strip()
    pos_idx = int(pos_raw) if pos_raw.isdigit() and int(pos_raw) >= 1 else 1
    tslug = fmeta.get("resolved_table_slug")
    qslug = fmeta.get("resolved_query_slug")
    _qloaded = False
    if (
        not embedded
        and mode != "new"
        and fmeta.get("default_view", 0) in (0, 5)
        and qslug
    ):
        _qcols, qrows, qnote = (
            queries.execute_saved_query_ext(db, qslug, limit=max(1, pos_idx + 50))
            if hasattr(queries, "execute_saved_query_ext")
            else queries_gen.execute_saved_query(db, qslug, limit=max(1, pos_idx + 50))
        )
        if qnote is None and qrows:
            _idx = min(max(0, pos_idx - 1), len(qrows) - 1)
            _raw_qrow = dict(qrows[_idx])
            rec = dict(_raw_qrow)
            for _qk, _qv in _raw_qrow.items():
                _snk = re.sub(r"[^a-z0-9]+", "_", str(_qk).strip().lower()).strip("_")
                if _snk and _snk not in rec:
                    rec[_snk] = _qv
            if tslug and tslug in TABLE_META:
                _pk_a = TABLE_META[tslug]["pk_attr"]
                _qpk = rec.get(_pk_a)
                if _qpk is not None:
                    _orm_obj = db.get(models_gen.MODEL_REGISTRY[tslug], _qpk)
                    if _orm_obj is not None:
                        _out_s = schemas_gen.SCHEMA_REGISTRY[tslug]["out"]
                        rec = {**rec, **_out_s.model_validate(_orm_obj).model_dump(mode="json")}
            _qloaded = True
    if (
        not _qloaded
        and not embedded
        and mode != "new"
        and fmeta.get("default_view", 0) in (0, 5)
        and tslug
        and tslug in TABLE_META
    ):
        from sqlalchemy import select as sa_select

        model = models_gen.MODEL_REGISTRY[tslug]
        tmeta = TABLE_META[tslug]
        order_cols, _ = _resolve_form_order_cols(model, tmeta, sort_spec)
        fkwargs = {"filter_field": filter_field, "filter_op": filter_op, "filter_val": filter_val}
        stmt = _apply_form_search_filter(
            sa_select(model).order_by(*order_cols),
            model,
            tmeta,
            search_q,
            **fkwargs,
        )
        target_obj = db.execute(stmt.offset(pos_idx - 1).limit(1)).scalar_one_or_none()
        if target_obj is None and pos_idx > 1:
            pk_col = getattr(model, tmeta["pk_attr"])
            target_obj = db.execute(
                _apply_form_search_filter(
                    sa_select(model).order_by(pk_col.desc()).limit(1),
                    model,
                    tmeta,
                    search_q,
                    **fkwargs,
                )
            ).scalar_one_or_none()
        if target_obj is not None:
            out_schema = schemas_gen.SCHEMA_REGISTRY[tslug]["out"]
            rec = out_schema.model_validate(target_obj).model_dump(mode="json")
    if rec is None and tslug and tslug in TABLE_META and (mode == "new" or fmeta.get("default_view", 0) == 0):
        defaults = {
            c["attr_name"]: c["default_value"]
            for c in TABLE_META[tslug]["columns"]
            if c.get("default_value") is not None
        }
        if defaults:
            rec = defaults
    return _render_form_response(request, form_slug, user, db=db, record=rec, search_q=search_q)


@router.get("/forms/{form_slug}/{pk_value}", response_class=HTMLResponse)
def form_edit_view(form_slug: str, pk_value: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
    fmeta = FORM_META.get(form_slug)
    if not fmeta:
        raise HTTPException(status_code=404, detail=f"Unknown form: {form_slug}")
    search_q = (request.query_params.get("q") or "").strip()
    tslug = fmeta.get("resolved_table_slug")
    qslug = fmeta.get("resolved_query_slug")
    rec: dict[str, Any] | None = None
    if tslug and tslug in TABLE_META:
        from sqlalchemy import select as sa_select

        model = models_gen.MODEL_REGISTRY[tslug]
        pk_attr = TABLE_META[tslug]["pk_attr"]
        typed_pk: Any = int(pk_value) if pk_value.lstrip("-").isdigit() else pk_value
        obj = db.execute(sa_select(model).where(getattr(model, pk_attr) == typed_pk)).scalar_one_or_none()
        if obj is None:
            raise HTTPException(status_code=404, detail=f"Record {pk_value} not found")
        out_schema = schemas_gen.SCHEMA_REGISTRY[tslug]["out"]
        rec = out_schema.model_validate(obj).model_dump(mode="json")
    elif qslug:
        # Query-only forms (e.g. a detail form backed by a saved query) resolve the
        # requested PK against normalized saved-query rows (FIND-071).
        _qcols, qrows, qnote = (
            queries.execute_saved_query_ext(db, qslug, limit=1000)
            if hasattr(queries, "execute_saved_query_ext")
            else queries_gen.execute_saved_query(db, qslug, limit=1000)
        )
        if qnote is None:
            def _norm_query_row(raw: dict[str, Any]) -> dict[str, Any]:
                out = dict(raw)
                for _qk, _qv in raw.items():
                    _sn = re.sub(r"[^a-z0-9]+", "_", str(_qk).strip().lower()).strip("_")
                    if _sn and _sn not in out:
                        out[_sn] = _qv
                return out

            _pk_ctrl = next(
                (
                    str(c.get("attr_name"))
                    for c in (fmeta.get("controls") or [])
                    if c.get("attr_name")
                    and (
                        str(c.get("attr_name")).endswith("_id")
                        or str(c.get("attr_name")) == "id"
                    )
                ),
                None,
            )
            for _r in qrows:
                _nr = _norm_query_row(_r)
                _pk_attr = _pk_ctrl or next(
                    (
                        str(k)
                        for k in _nr
                        if str(k).endswith("_id") or str(k) == "id"
                    ),
                    None,
                )
                if _pk_attr and str(_nr.get(_pk_attr)) == str(pk_value):
                    rec = _nr
                    break
            if rec is None:
                raise HTTPException(status_code=404, detail=f"Record {pk_value} not found")
    if rec is None:
        return _render_form_response(request, form_slug, user, db=db, search_q=search_q)
    return _render_form_response(request, form_slug, user, db=db, record=rec, search_q=search_q)


def _save_startup_pref(db: Session, form_slug: str, form_data: dict[str, Any]) -> str | None:
    """Persist generic STARTUP_PREFERENCE checkbox if configured in ir_overrides.json; returns consumed field name."""
    if not isinstance(STARTUP_PREFERENCE, dict):
        return None
    if form_slug != str(STARTUP_PREFERENCE.get("form_slug") or STARTUP_FORM_SLUG):
        return None
    chk_attr = str(STARTUP_PREFERENCE.get("checkbox_attr") or "show_welcome")
    if chk_attr not in form_data:
        return None
    tbl_slug = str(STARTUP_PREFERENCE.get("table_slug") or "")
    pk_val = STARTUP_PREFERENCE.get("pk_value")
    val_attr = str(STARTUP_PREFERENCE.get("value_attr") or "")
    model = models_gen.MODEL_REGISTRY.get(tbl_slug)
    if model is not None and pk_val is not None and val_attr:
        row = db.get(model, pk_val)
        if row is not None:
            raw = str(form_data.get(chk_attr) or "").strip().lower()
            is_true = raw in ("1", "-1", "true", "on")
            true_v = STARTUP_PREFERENCE.get("true_value", "-1")
            false_v = STARTUP_PREFERENCE.get("false_value", "0")
            setattr(row, val_attr, true_v if is_true else false_v)
            db.commit()
    return chk_attr


@router.post("/forms/{form_slug}", response_class=HTMLResponse)
async def form_create_submit(form_slug: str, request: Request, db: DbSession, user: EditorUser, _csrf: CsrfGuard) -> Response:
    fmeta = FORM_META.get(form_slug)
    if not fmeta:
        raise HTTPException(status_code=404, detail=f"Unknown form: {form_slug}")
    tslug = fmeta.get("resolved_table_slug")
    if not tslug or tslug not in TABLE_META:
        raise HTTPException(status_code=400, detail="Unbound form cannot persist records.")
    form_data = dict(await request.form())
    _consumed_pref = _save_startup_pref(db, form_slug, form_data)
    action_flag = str(form_data.get("_action") or "")
    _skip_keys = {"version", "csrf_token", "_action"}
    if _consumed_pref:
        _skip_keys.add(_consumed_pref)
    cleaned = {
        k: v
        for k, v in form_data.items()
        if str(v).strip() != "" and k not in _skip_keys
    }
    try:
        obj = crud_service_gen.create_record(
            db, tslug, cleaned, actor=user.username, request_id=request.headers.get("X-Request-ID")
        )
    except ValidationError as exc:
        field_errs = {str(e["loc"][0]): str(e["msg"]) for e in exc.errors() if e.get("loc")}
        return _render_form_response(
            request,
            form_slug,
            user,
            db=db,
            record=form_data,
            errors=field_errs,
            banner=("error", "Validation Error", "Please correct the highlighted fields."),
            status_code=422,
        )
    out_schema = schemas_gen.SCHEMA_REGISTRY[tslug]["out"]
    rec = {} if action_flag == "save_and_new" else out_schema.model_validate(obj).model_dump(mode="json")
    msg = "Record created. Ready for next entry." if action_flag == "save_and_new" else "Record created successfully."
    resp = _render_form_response(
        request, form_slug, user, db=db, record=rec, banner=("success", "Saved", msg)
    )
    resp.headers["HX-Trigger"] = '{"toast": "Saved"}'
    return resp


@router.post("/forms/{form_slug}/{pk_value}", response_class=HTMLResponse)
async def form_update_submit(
    form_slug: str, pk_value: str, request: Request, db: DbSession, user: EditorUser, _csrf: CsrfGuard
) -> Response:
    fmeta = FORM_META.get(form_slug)
    if not fmeta:
        raise HTTPException(status_code=404, detail=f"Unknown form: {form_slug}")
    tslug = fmeta.get("resolved_table_slug")
    if not tslug or tslug not in TABLE_META:
        raise HTTPException(status_code=400, detail="Unbound form cannot persist records.")
    form_data = dict(await request.form())
    _consumed_pref = _save_startup_pref(db, form_slug, form_data)
    action_flag = str(form_data.get("_action") or "")
    _skip_keys = {"csrf_token", "_action"}
    if _consumed_pref:
        _skip_keys.add(_consumed_pref)
    req_missing = {
        c["attr_name"]: f"{c['label']} is required."
        for c in TABLE_META[tslug]["columns"]
        if (
            not c["nullable"]
            and not c["is_pk"]
            and not c["is_identity"]
            and not c["boolean_neg1_to_1"]
            and c["attr_name"] in form_data
            and str(form_data[c["attr_name"]]).strip() == ""
        )
    }
    if req_missing:
        return _render_form_response(
            request,
            form_slug,
            user,
            db=db,
            record=form_data,
            errors=req_missing,
            banner=("error", "Validation Error", "Please correct the highlighted fields."),
            status_code=422,
        )
    cleaned: dict[str, Any] = {
        k: v
        for k, v in form_data.items()
        if str(v).strip() != "" and k not in _skip_keys
    }
    typed_pk: Any = int(pk_value) if pk_value.lstrip("-").isdigit() else pk_value
    try:
        obj = crud_service_gen.update_record(
            db, tslug, typed_pk, cleaned, actor=user.username, request_id=request.headers.get("X-Request-ID")
        )
    except ValidationError as exc:
        field_errs = {str(e["loc"][0]): str(e["msg"]) for e in exc.errors() if e.get("loc")}
        return _render_form_response(
            request,
            form_slug,
            user,
            db=db,
            record=form_data,
            errors=field_errs,
            banner=("error", "Validation Error", "Please correct the highlighted fields."),
            status_code=422,
        )
    except crud_service_gen.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except crud_service_gen.ConflictError as exc:
        return _render_form_response(
            request,
            form_slug,
            user,
            db=db,
            record=form_data,
            banner=("conflict", "Concurrency Conflict (HTTP 409)", str(exc)),
            status_code=409,
        )
    out_schema = schemas_gen.SCHEMA_REGISTRY[tslug]["out"]
    rec = {} if action_flag == "save_and_new" else out_schema.model_validate(obj).model_dump(mode="json")
    msg = "Changes saved. Ready for next entry." if action_flag == "save_and_new" else "Changes saved."
    resp = _render_form_response(
        request, form_slug, user, db=db, record=rec, banner=("success", "Updated", msg)
    )
    resp.headers["HX-Trigger"] = '{"toast": "Updated"}'
    return resp


@router.post("/forms/{form_slug}/{pk_value}/delete", response_class=HTMLResponse)
async def form_delete_submit(
    form_slug: str, pk_value: str, request: Request, db: DbSession, user: EditorUser, _csrf: CsrfGuard
) -> Response:
    fmeta = FORM_META.get(form_slug)
    if not fmeta:
        raise HTTPException(status_code=404, detail=f"Unknown form: {form_slug}")
    tslug = fmeta.get("resolved_table_slug")
    if not tslug or tslug not in TABLE_META:
        raise HTTPException(status_code=400, detail="Unbound form cannot delete records.")
    form_data = dict(await request.form())
    typed_pk: Any = int(pk_value) if pk_value.lstrip("-").isdigit() else pk_value
    raw_ver = str(form_data.get("version") or "").strip()
    if raw_ver.lstrip("-").isdigit():
        expected_version = int(raw_ver)
    else:
        from sqlalchemy import select as sa_select

        model = models_gen.MODEL_REGISTRY[tslug]
        pk_attr = TABLE_META[tslug]["pk_attr"]
        existing = db.execute(sa_select(model).where(getattr(model, pk_attr) == typed_pk)).scalar_one_or_none()
        if existing is None:
            raise HTTPException(status_code=404, detail=f"Record {pk_value} not found")
        expected_version = int(getattr(existing, "version", 1))
    try:
        crud_service_gen.delete_record(
            db,
            tslug,
            typed_pk,
            expected_version=expected_version,
            actor=user.username,
            request_id=request.headers.get("X-Request-ID"),
        )
    except crud_service_gen.NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except crud_service_gen.ConflictError as exc:
        return _render_form_response(
            request,
            form_slug,
            user,
            db=db,
            record=form_data,
            banner=("conflict", "Concurrency Conflict (HTTP 409)", str(exc)),
            status_code=409,
        )
    resp = _render_form_response(
        request, form_slug, user, db=db, record={}, banner=("success", "Deleted", "Record deleted.")
    )
    resp.headers["HX-Trigger"] = '{"toast": "Record deleted"}'
    return resp


@router.get("/queries/{query_slug}", response_class=HTMLResponse)
def query_view(query_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
    qmeta = queries_gen.SAVED_QUERY_META.get(query_slug)
    if not qmeta:
        raise HTTPException(status_code=404, detail=f"Unknown query: {query_slug}")
    if hasattr(queries, "execute_saved_query_ext"):
        query_params = dict(request.query_params)
        try:
            cols, rows, review_note = queries.execute_saved_query_ext(db, query_slug, params=query_params)
        except TypeError:
            cols, rows, review_note = queries.execute_saved_query_ext(db, query_slug)
    else:
        cols, rows, review_note = queries_gen.execute_saved_query(db, query_slug)
    is_htmx = request.headers.get("HX-Request", "").lower() == "true"
    ctx = {
        "request": request,
        "app_title": APP_TITLE,
        "app_home_url": f"{MOUNT_PREFIX}/",
        "mount_prefix": MOUNT_PREFIX,
        "current_user": user,
        "nav_groups": nav_registry.filter_nav_for_role(user.role),
        "nav_categories": nav_registry.filter_nav_categories_for_role(user.role),
        "external_data_menu": _get_external_data_menu(user.role),
        "show_document_tabs": SHOW_DOCUMENT_TABS,
        "active_nav_slug": query_slug,
        "query_meta": qmeta,
        "columns": cols,
        "rows": rows,
        "review_note": review_note,
        "is_htmx_partial": is_htmx,
    }
    return templates.TemplateResponse(request, f"northwind_starter_antigravity/queries/{query_slug}.html", ctx)


@router.get("/reports/{report_slug}", response_class=HTMLResponse)
def report_view(report_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
    if report_slug not in report_service_gen.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
    qparams = dict(request.query_params) or None
    rctx = report_service_gen.build_report_context(db, report_slug, query_params=qparams)
    is_htmx = request.headers.get("HX-Request", "").lower() == "true"
    ctx = {
        "request": request,
        "app_title": APP_TITLE,
        "app_home_url": f"{MOUNT_PREFIX}/",
        "mount_prefix": MOUNT_PREFIX,
        "current_user": user,
        "nav_groups": nav_registry.filter_nav_for_role(user.role),
        "nav_categories": nav_registry.filter_nav_categories_for_role(user.role),
        "external_data_menu": _get_external_data_menu(user.role),
        "show_document_tabs": SHOW_DOCUMENT_TABS,
        "active_nav_slug": report_slug,
        "report": rctx,
        "is_htmx_partial": is_htmx,
    }
    return templates.TemplateResponse(request, f"northwind_starter_antigravity/reports/{report_slug}.html", ctx)


@router.get("/reports/{report_slug}/print", response_class=HTMLResponse)
def report_print_view(report_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
    if report_slug not in report_service_gen.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
    qparams = dict(request.query_params) or None
    rctx = report_service_gen.build_report_context(db, report_slug, query_params=qparams)
    return templates.TemplateResponse(
        request,
        f"northwind_starter_antigravity/reports_print/{report_slug}.html",
        {"request": request, "report": rctx, "app_title": APP_TITLE},
    )


@router.get("/reports/{report_slug}/pdf")
def report_download_pdf(report_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
    _ = user
    if report_slug not in report_service_gen.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
    qparams = dict(request.query_params) or None
    pdf_bytes = report_service_gen.render_report_pdf_bytes(
        db, report_slug, app_title=APP_TITLE, query_params=qparams
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{report_slug}.pdf"'},
    )


@router.get("/reports/{report_slug}/export.xlsx")
def report_export_excel(report_slug: str, request: Request, db: DbSession, user: ViewerUser) -> Response:
    if report_slug not in report_service_gen.REPORT_META:
        raise HTTPException(status_code=404, detail=f"Unknown report: {report_slug}")
    qparams = dict(request.query_params) or None
    rctx = report_service_gen.build_report_context(db, report_slug, query_params=qparams)
    xlsx_bytes = report_service_gen.export_report_xlsx(rctx)
    return Response(
        content=xlsx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{report_slug}.xlsx"'},
    )


@router.get("/macros/{macro_slug}", response_class=HTMLResponse)
def macro_view(macro_slug: str, request: Request, user: EditorUser) -> Response:
    mmeta = MACRO_META.get(macro_slug)
    if not mmeta:
        raise HTTPException(status_code=404, detail=f"Unknown macro: {macro_slug}")
    is_htmx = request.headers.get("HX-Request", "").lower() == "true"
    ctx = {
        "request": request,
        "app_title": APP_TITLE,
        "app_home_url": f"{MOUNT_PREFIX}/",
        "mount_prefix": MOUNT_PREFIX,
        "current_user": user,
        "nav_groups": nav_registry.filter_nav_for_role(user.role),
        "nav_categories": nav_registry.filter_nav_categories_for_role(user.role),
        "external_data_menu": _get_external_data_menu(user.role),
        "show_document_tabs": SHOW_DOCUMENT_TABS,
        "active_nav_slug": macro_slug,
        "macro_meta": mmeta,
        "is_htmx_partial": is_htmx,
    }
    return templates.TemplateResponse(request, f"northwind_starter_antigravity/macros/{macro_slug}.html", ctx)
