# AUTO-GENERATED FROM APP_IR.json by scripts/generate_from_ir.py — DO NOT HAND-EDIT.


"""Deterministic remote Tabulator query builders (FIND-019) & saved Access query runners (Phase 2)."""

from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import (
    Date,
    DateTime,
    String,
    Text,
    asc,
    cast,
    desc,
    func,
    or_,
    select,
    text,
)
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from . import models_gen


def escape_like(value: str) -> str:
    """Escape SQL LIKE metacharacters so user input is treated literally (SPEC-03 / FIND-019)."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


SAVED_QUERY_META: dict[str, dict[str, Any]] = {'qry_active_customers': {'slug': 'qry_active_customers',
                          'legacy_name': 'qryActiveCustomers',
                          'label': 'qryActiveCustomers',
                          'lane': 1,
                          'kind': 'select_query',
                          'detected_traps': [],
                          'needs_ai_review': False,
                          'transpiled_sql': 'SELECT\n'
                                            '  ORDERS.CUSTOMER_ID\n'
                                            'FROM\n'
                                            '  ORDERS\n'
                                            'WHERE\n'
                                            '  (\n'
                                            '    (\n'
                                            '      (ORDERS.STATUS_ID) <> 1\n'
                                            '    )\n'
                                            '  )\n'
                                            'GROUP BY\n'
                                            '  ORDERS.CUSTOMER_ID'},
 'qry_customer_list': {'slug': 'qry_customer_list',
                       'legacy_name': 'qryCustomerList',
                       'label': 'qryCustomerList',
                       'lane': 1,
                       'kind': 'select_query',
                       'detected_traps': ['AMPERSAND_CONCAT', 'ACCESS_SCALAR_FUNC'],
                       'needs_ai_review': True,
                       'transpiled_sql': 'SELECT\n'
                                         '  CUSTOMERS.CUSTOMER_ID,\n'
                                         '  CUSTOMERS.CUSTOMER_NAME,\n'
                                         '  CUSTOMERS.Address,\n'
                                         '  CUSTOMERS.City,\n'
                                         '  CUSTOMERS.State,\n'
                                         '  CUSTOMERS.Zip,\n'
                                         '  CUSTOMERS.BUSINESS_PHONE,\n'
                                         '  CUSTOMERS.PRIMARY_CONTACT_LAST_NAME,\n'
                                         '  CUSTOMERS.PRIMARY_CONTACT_FIRST_NAME,\n'
                                         '  CUSTOMERS.PRIMARY_CONTACT_JOB_TITLE,\n'
                                         '  CUSTOMERS.PRIMARY_CONTACT_EMAIL_ADDRESS,\n'
                                         '  Trim$(\n'
                                         '    CUSTOMERS!PRIMARY_CONTACT_FIRST_NAME & " " & '
                                         'CUSTOMERS!PRIMARY_CONTACT_LAST_NAME\n'
                                         '  ) AS PrimaryContact,\n'
                                         '  ADDRESS & Space(2)& CITY & ", " & STATE & Space(2)& '
                                         'ZIP AS BusinessAddress,\n'
                                         '  CUSTOMERS.Notes,\n'
                                         '  CUSTOMERS.Website,\n'
                                         '  CUSTOMERS.ADDED_BY,\n'
                                         '  CUSTOMERS.ADDED_ON,\n'
                                         '  CUSTOMERS.MODIFIED_BY,\n'
                                         '  CUSTOMERS.MODIFIED_ON,\n'
                                         '  PlainText(NOTES) AS PlainTextNotes\n'
                                         'FROM\n'
                                         '  CUSTOMERS\n'
                                         'ORDER BY\n'
                                         '  CUSTOMERS.CUSTOMER_NAME'},
 'qry_customer_product_summary': {'slug': 'qry_customer_product_summary',
                                  'legacy_name': 'qryCustomerProductSummary',
                                  'label': 'qryCustomerProductSummary',
                                  'lane': 1,
                                  'kind': 'select_query',
                                  'detected_traps': ['ACCESS_SCALAR_FUNC'],
                                  'needs_ai_review': True,
                                  'transpiled_sql': 'SELECT\n'
                                                    '  ORDERS.CUSTOMER_ID,\n'
                                                    '  PRODUCTS.PRODUCT_ID,\n'
                                                    '  PRODUCTS.PRODUCT_NAME,\n'
                                                    '  Sum(ORDER_DETAILS.Quantity) AS Quantity,\n'
                                                    '  Count(ORDERS.ORDER_ID) AS OrderCount,\n'
                                                    '  Min(\n'
                                                    '    DateValue(ORDER_DATE)\n'
                                                    '  ) AS FirstOrdered,\n'
                                                    '  Max(\n'
                                                    '    DateValue(ORDER_DATE)\n'
                                                    '  ) AS LastOrdered\n'
                                                    'FROM\n'
                                                    '  PRODUCTS\n'
                                                    '  INNER JOIN (\n'
                                                    '    ORDERS\n'
                                                    '    INNER JOIN ORDER_DETAILS ON '
                                                    'ORDERS.ORDER_ID = ORDER_DETAILS.ORDER_ID\n'
                                                    '  ) ON PRODUCTS.PRODUCT_ID = '
                                                    'ORDER_DETAILS.PRODUCT_ID\n'
                                                    'GROUP BY\n'
                                                    '  ORDERS.CUSTOMER_ID,\n'
                                                    '  PRODUCTS.PRODUCT_ID,\n'
                                                    '  PRODUCTS.PRODUCT_NAME'},
 'qry_distinct_products_this_week': {'slug': 'qry_distinct_products_this_week',
                                     'legacy_name': 'qryDistinctProductsThisWeek',
                                     'label': 'qryDistinctProductsThisWeek',
                                     'lane': 1,
                                     'kind': 'select_query',
                                     'detected_traps': ['ACCESS_SCALAR_FUNC'],
                                     'needs_ai_review': True,
                                     'transpiled_sql': 'SELECT DISTINCT\n'
                                                       '  ORDERS.ORDER_ID\n'
                                                       'FROM\n'
                                                       '  ORDERS\n'
                                                       '  LEFT JOIN ORDER_DETAILS ON '
                                                       'ORDERS.ORDER_ID = ORDER_DETAILS.ORDER_ID\n'
                                                       'WHERE\n'
                                                       '  (\n'
                                                       '    (\n'
                                                       '      (\n'
                                                       '        Year(ORDER_DATE)\n'
                                                       '      ) = Year(\n'
                                                       '        CURRENT_DATE\n'
                                                       '      )\n'
                                                       '    )\n'
                                                       '    AND (\n'
                                                       '      (\n'
                                                       '        Format(ORDER_DATE, "ww")\n'
                                                       '      ) = Format(\n'
                                                       '        CURRENT_DATE,\n'
                                                       '        "ww"\n'
                                                       '      )\n'
                                                       '    )\n'
                                                       '  )'},
 'qry_employee_details': {'slug': 'qry_employee_details',
                          'legacy_name': 'qryEmployeeDetails',
                          'label': 'qryEmployeeDetails',
                          'lane': 1,
                          'kind': 'select_query',
                          'detected_traps': [],
                          'needs_ai_review': False,
                          'transpiled_sql': 'SELECT\n'
                                            '  EMPLOYEES.*\n'
                                            'FROM\n'
                                            '  EMPLOYEES\n'
                                            'ORDER BY\n'
                                            '  EMPLOYEES.FULL_NAME_LNFN'},
 'qry_employee_list': {'slug': 'qry_employee_list',
                       'legacy_name': 'qryEmployeeList',
                       'label': 'qryEmployeeList',
                       'lane': 1,
                       'kind': 'select_query',
                       'detected_traps': [],
                       'needs_ai_review': False,
                       'transpiled_sql': 'SELECT\n'
                                         '  EMPLOYEES.EMPLOYEE_ID,\n'
                                         '  EMPLOYEES.LAST_NAME,\n'
                                         '  EMPLOYEES.FIRST_NAME,\n'
                                         '  EMPLOYEES.FULL_NAME_FNLN,\n'
                                         '  EMPLOYEES.EMAIL_ADDRESS,\n'
                                         '  EMPLOYEES.JOB_TITLE,\n'
                                         '  EMPLOYEES.PRIMARY_PHONE,\n'
                                         '  EMPLOYEES.Title\n'
                                         'FROM\n'
                                         '  EMPLOYEES\n'
                                         'ORDER BY\n'
                                         '  EMPLOYEES.FULL_NAME_FNLN'},
 'qry_employee_login': {'slug': 'qry_employee_login',
                        'legacy_name': 'qryEmployeeLogin',
                        'label': 'qryEmployeeLogin',
                        'lane': 1,
                        'kind': 'select_query',
                        'detected_traps': [],
                        'needs_ai_review': False,
                        'transpiled_sql': 'SELECT\n'
                                          '  EMPLOYEES.EMPLOYEE_ID,\n'
                                          '  EMPLOYEES.FIRST_NAME,\n'
                                          '  EMPLOYEES.LAST_NAME,\n'
                                          '  EMPLOYEES.EMAIL_ADDRESS,\n'
                                          '  EMPLOYEES.JOB_TITLE,\n'
                                          '  EMPLOYEES.WINDOWS_USER_NAME,\n'
                                          '  EMPLOYEES.FULL_NAME_LNFN,\n'
                                          '  EMPLOYEES.FULL_NAME_FNLN\n'
                                          'FROM\n'
                                          '  EMPLOYEES'},
 'qry_invoice': {'slug': 'qry_invoice',
                 'legacy_name': 'qryInvoice',
                 'label': 'qryInvoice',
                 'lane': 1,
                 'kind': 'select_query',
                 'detected_traps': [],
                 'needs_ai_review': False,
                 'transpiled_sql': 'SELECT\n'
                                   '  CUSTOMERS.CUSTOMER_NAME,\n'
                                   '  CUSTOMERS.Address,\n'
                                   '  CUSTOMERS.City,\n'
                                   '  CUSTOMERS.State,\n'
                                   '  CUSTOMERS.Zip,\n'
                                   '  ORDERS.*,\n'
                                   '  EMPLOYEES.FULL_NAME_FNLN AS SalesPerson,\n'
                                   '  ORDER_DETAILS.PRODUCT_ID,\n'
                                   '  ORDER_DETAILS.Quantity,\n'
                                   '  ORDER_DETAILS.UNIT_PRICE,\n'
                                   '  PRODUCTS.PRODUCT_CODE,\n'
                                   '  PRODUCTS.PRODUCT_NAME\n'
                                   'FROM\n'
                                   '  PRODUCTS\n'
                                   '  INNER JOIN (\n'
                                   '    (\n'
                                   '      EMPLOYEES\n'
                                   '      INNER JOIN (\n'
                                   '        CUSTOMERS\n'
                                   '        INNER JOIN ORDERS ON CUSTOMERS.CUSTOMER_ID = '
                                   'ORDERS.CUSTOMER_ID\n'
                                   '      ) ON EMPLOYEES.EMPLOYEE_ID = ORDERS.EMPLOYEE_ID\n'
                                   '    )\n'
                                   '    INNER JOIN ORDER_DETAILS ON ORDERS.ORDER_ID = '
                                   'ORDER_DETAILS.ORDER_ID\n'
                                   '  ) ON PRODUCTS.PRODUCT_ID = ORDER_DETAILS.PRODUCT_ID'},
 'qry_order': {'slug': 'qry_order',
               'legacy_name': 'qryOrder',
               'label': 'qryOrder',
               'lane': 1,
               'kind': 'select_query',
               'detected_traps': [],
               'needs_ai_review': False,
               'transpiled_sql': 'SELECT\n'
                                 '  ORDERS.*,\n'
                                 '  ORDER_STATUS.STATUS_NAME\n'
                                 'FROM\n'
                                 '  ORDER_STATUS\n'
                                 '  INNER JOIN ORDERS ON ORDER_STATUS.STATUS_ID = '
                                 'ORDERS.STATUS_ID\n'
                                 'ORDER BY\n'
                                 '  ORDERS.ORDER_ID'},
 'qry_order_details': {'slug': 'qry_order_details',
                       'legacy_name': 'qryOrderDetails',
                       'label': 'qryOrderDetails',
                       'lane': 1,
                       'kind': 'select_query',
                       'detected_traps': [],
                       'needs_ai_review': False,
                       'transpiled_sql': 'SELECT\n'
                                         '  ORDER_DETAILS.*\n'
                                         'FROM\n'
                                         '  ORDER_DETAILS\n'
                                         'ORDER BY\n'
                                         '  ORDER_DETAILS.ORDER_DETAIL_ID'},
 'qry_order_total': {'slug': 'qry_order_total',
                     'legacy_name': 'qryOrderTotal',
                     'label': 'qryOrderTotal',
                     'lane': 1,
                     'kind': 'select_query',
                     'detected_traps': [],
                     'needs_ai_review': False,
                     'transpiled_sql': 'SELECT\n'
                                       '  ORDER_DETAILS.ORDER_ID,\n'
                                       '  Sum(QUANTITY * UNIT_PRICE) AS OrderTotal\n'
                                       'FROM\n'
                                       '  ORDER_DETAILS\n'
                                       'GROUP BY\n'
                                       '  ORDER_DETAILS.ORDER_ID'},
 'qry_orders': {'slug': 'qry_orders',
                'legacy_name': 'qryOrders',
                'label': 'qryOrders',
                'lane': 1,
                'kind': 'select_query',
                'detected_traps': ['ACCESS_SCALAR_FUNC', 'SAVED_QUERY_DEP'],
                'needs_ai_review': True,
                'transpiled_sql': 'SELECT\n'
                                  '  ORDERS.*,\n'
                                  '  qrycboEmployees.FULL_NAME_FNLN,\n'
                                  '  CUSTOMERS.CUSTOMER_NAME,\n'
                                  '  ORDER_STATUS.STATUS_NAME,\n'
                                  '  qryOrderTotal.OrderTotal,\n'
                                  '  PlainText(ORDERS.NOTES) AS PlainTextNotes\n'
                                  'FROM\n'
                                  '  ORDER_STATUS\n'
                                  '  INNER JOIN (\n'
                                  '    CUSTOMERS\n'
                                  '    INNER JOIN (\n'
                                  '      qrycboEmployees\n'
                                  '      INNER JOIN (\n'
                                  '        ORDERS\n'
                                  '        LEFT JOIN qryOrderTotal ON ORDERS.ORDER_ID = '
                                  'qryOrderTotal.ORDER_ID\n'
                                  '      ) ON qrycboEmployees.EMPLOYEE_ID = ORDERS.EMPLOYEE_ID\n'
                                  '    ) ON CUSTOMERS.CUSTOMER_ID = ORDERS.CUSTOMER_ID\n'
                                  '  ) ON ORDER_STATUS.STATUS_ID = ORDERS.STATUS_ID\n'
                                  'ORDER BY\n'
                                  '  ORDERS.ORDER_ID DESC'},
 'qry_orders_most_recent_customer': {'slug': 'qry_orders_most_recent_customer',
                                     'legacy_name': 'qryOrders_MostRecent_Customer',
                                     'label': 'qryOrders_MostRecent_Customer',
                                     'lane': 1,
                                     'kind': 'select_query',
                                     'detected_traps': ['TOP_N_TIES',
                                                        'FORM_PARAM_REF',
                                                        'SAVED_QUERY_DEP'],
                                     'needs_ai_review': True,
                                     'transpiled_sql': 'SELECT TOP 20\n'
                                                       '  qryOrders.*\n'
                                                       'FROM\n'
                                                       '  qryOrders\n'
                                                       'WHERE\n'
                                                       '  (\n'
                                                       '    (\n'
                                                       '      (qryOrders.CUSTOMER_ID) = '
                                                       '[forms]![frmOrderDetails]!CUSTOMER_ID\n'
                                                       '    )\n'
                                                       '  )\n'
                                                       'ORDER BY\n'
                                                       '  qryOrders.ORDER_DATE DESC'},
 'qry_orders_most_recent_employee': {'slug': 'qry_orders_most_recent_employee',
                                     'legacy_name': 'qryOrders_MostRecent_Employee',
                                     'label': 'qryOrders_MostRecent_Employee',
                                     'lane': 1,
                                     'kind': 'select_query',
                                     'detected_traps': ['TOP_N_TIES',
                                                        'FORM_PARAM_REF',
                                                        'SAVED_QUERY_DEP'],
                                     'needs_ai_review': True,
                                     'transpiled_sql': 'SELECT TOP 20\n'
                                                       '  qryOrders.*\n'
                                                       'FROM\n'
                                                       '  qryOrders\n'
                                                       'WHERE\n'
                                                       '  (\n'
                                                       '    (\n'
                                                       '      (qryOrders.EMPLOYEE_ID) = '
                                                       '[forms]![frmOrderDetails]!EMPLOYEE_ID\n'
                                                       '    )\n'
                                                       '  )\n'
                                                       'ORDER BY\n'
                                                       '  qryOrders.ORDER_DATE DESC'},
 'qry_orders_most_recent_modified_on': {'slug': 'qry_orders_most_recent_modified_on',
                                        'legacy_name': 'qryOrders_MostRecent_ModifiedOn',
                                        'label': 'qryOrders_MostRecent_ModifiedOn',
                                        'lane': 1,
                                        'kind': 'select_query',
                                        'detected_traps': ['TOP_N_TIES', 'SAVED_QUERY_DEP'],
                                        'needs_ai_review': True,
                                        'transpiled_sql': 'SELECT TOP 20\n'
                                                          '  qryOrders.*\n'
                                                          'FROM\n'
                                                          '  qryOrders\n'
                                                          'ORDER BY\n'
                                                          '  qryOrders.MODIFIED_ON DESC'},
 'qry_orders_most_recent_order_date': {'slug': 'qry_orders_most_recent_order_date',
                                       'legacy_name': 'qryOrders_MostRecent_OrderDate',
                                       'label': 'qryOrders_MostRecent_OrderDate',
                                       'lane': 1,
                                       'kind': 'select_query',
                                       'detected_traps': ['TOP_N_TIES', 'SAVED_QUERY_DEP'],
                                       'needs_ai_review': True,
                                       'transpiled_sql': 'SELECT TOP 20\n'
                                                         '  qryOrders.*\n'
                                                         'FROM\n'
                                                         '  qryOrders\n'
                                                         'ORDER BY\n'
                                                         '  qryOrders.ORDER_DATE DESC'},
 'qry_product_detail': {'slug': 'qry_product_detail',
                        'legacy_name': 'qryProductDetail',
                        'label': 'qryProductDetail',
                        'lane': 1,
                        'kind': 'select_query',
                        'detected_traps': [],
                        'needs_ai_review': False,
                        'transpiled_sql': 'SELECT\n'
                                          '  PRODUCTS.*\n'
                                          'FROM\n'
                                          '  PRODUCTS\n'
                                          'ORDER BY\n'
                                          '  PRODUCTS.PRODUCT_CODE'},
 'qry_product_orders': {'slug': 'qry_product_orders',
                        'legacy_name': 'qryProductOrders',
                        'label': 'qryProductOrders',
                        'lane': 1,
                        'kind': 'select_query',
                        'detected_traps': [],
                        'needs_ai_review': False,
                        'transpiled_sql': 'SELECT\n'
                                          '  ORDER_DETAILS.ORDER_ID,\n'
                                          '  ORDER_DETAILS.PRODUCT_ID,\n'
                                          '  ORDERS.ORDER_DATE,\n'
                                          '  ORDER_DETAILS.Quantity,\n'
                                          '  ORDER_DETAILS.UNIT_PRICE,\n'
                                          '  ORDER_DETAILS.QUANTITY * ORDER_DETAILS.UNIT_PRICE AS '
                                          'ExtendedPrice\n'
                                          'FROM\n'
                                          '  PRODUCTS\n'
                                          '  INNER JOIN (\n'
                                          '    ORDERS\n'
                                          '    INNER JOIN ORDER_DETAILS ON ORDERS.ORDER_ID = '
                                          'ORDER_DETAILS.ORDER_ID\n'
                                          '  ) ON PRODUCTS.PRODUCT_ID = ORDER_DETAILS.PRODUCT_ID'},
 'qry_products': {'slug': 'qry_products',
                  'legacy_name': 'qryProducts',
                  'label': 'qryProducts',
                  'lane': 1,
                  'kind': 'select_query',
                  'detected_traps': ['SAVED_QUERY_DEP'],
                  'needs_ai_review': True,
                  'transpiled_sql': 'SELECT\n'
                                    '  PRODUCTS.PRODUCT_ID,\n'
                                    '  PRODUCTS.PRODUCT_CODE,\n'
                                    '  PRODUCTS.PRODUCT_NAME,\n'
                                    '  PRODUCTS.PRODUCT_DESCRIPTION,\n'
                                    '  PRODUCTS.UNIT_PRICE,\n'
                                    '  Count(ORDER_DETAILS.Quantity) AS QtySold,\n'
                                    '  Count(\n'
                                    '    qryDistinctProductsThisWeek.ORDER_ID\n'
                                    '  ) AS SoldThisWeek\n'
                                    'FROM\n'
                                    '  PRODUCTS\n'
                                    '  LEFT JOIN (\n'
                                    '    ORDER_DETAILS\n'
                                    '    LEFT JOIN qryDistinctProductsThisWeek ON '
                                    'ORDER_DETAILS.ORDER_ID = '
                                    'qryDistinctProductsThisWeek.ORDER_ID\n'
                                    '  ) ON PRODUCTS.PRODUCT_ID = ORDER_DETAILS.PRODUCT_ID\n'
                                    'GROUP BY\n'
                                    '  PRODUCTS.PRODUCT_ID,\n'
                                    '  PRODUCTS.PRODUCT_CODE,\n'
                                    '  PRODUCTS.PRODUCT_NAME,\n'
                                    '  PRODUCTS.PRODUCT_DESCRIPTION,\n'
                                    '  PRODUCTS.UNIT_PRICE\n'
                                    'ORDER BY\n'
                                    '  PRODUCTS.PRODUCT_CODE'},
 'qry_sales_sales_rep': {'slug': 'qry_sales_sales_rep',
                         'legacy_name': 'qrySales_SalesRep',
                         'label': 'qrySales_SalesRep',
                         'lane': 1,
                         'kind': 'select_query',
                         'detected_traps': ['ACCESS_SCALAR_FUNC'],
                         'needs_ai_review': True,
                         'transpiled_sql': 'SELECT\n'
                                           '  Sum(QUANTITY * UNIT_PRICE) AS OrderTotal,\n'
                                           '  EMPLOYEES.FULL_NAME_FNLN\n'
                                           'FROM\n'
                                           '  (\n'
                                           '    EMPLOYEES\n'
                                           '    INNER JOIN ORDERS ON EMPLOYEES.EMPLOYEE_ID = '
                                           'ORDERS.EMPLOYEE_ID\n'
                                           '  )\n'
                                           '  INNER JOIN ORDER_DETAILS ON ORDERS.ORDER_ID = '
                                           'ORDER_DETAILS.ORDER_ID\n'
                                           'WHERE\n'
                                           '  (\n'
                                           '    (\n'
                                           '      (\n'
                                           '        Year(ORDER_DATE)\n'
                                           '      ) = Year(\n'
                                           '        CURRENT_DATE\n'
                                           '      )\n'
                                           '    )\n'
                                           '  )\n'
                                           'GROUP BY\n'
                                           '  EMPLOYEES.FULL_NAME_FNLN'},
 'qry_sales_ytd': {'slug': 'qry_sales_ytd',
                   'legacy_name': 'qrySales_YTD',
                   'label': 'qrySales_YTD',
                   'lane': 1,
                   'kind': 'select_query',
                   'detected_traps': ['ACCESS_SCALAR_FUNC'],
                   'needs_ai_review': True,
                   'transpiled_sql': 'SELECT\n'
                                     '  Sum(QUANTITY * UNIT_PRICE) AS OrderTotal\n'
                                     'FROM\n'
                                     '  ORDERS\n'
                                     '  INNER JOIN ORDER_DETAILS ON ORDERS.ORDER_ID = '
                                     'ORDER_DETAILS.ORDER_ID\n'
                                     'WHERE\n'
                                     '  (\n'
                                     '    (\n'
                                     '      (\n'
                                     '        Year(ORDER_DATE)\n'
                                     '      ) = Year(\n'
                                     '        CURRENT_DATE\n'
                                     '      )\n'
                                     '    )\n'
                                     '  )'},
 'qry_system_settings': {'slug': 'qry_system_settings',
                         'legacy_name': 'qrySystemSettings',
                         'label': 'qrySystemSettings',
                         'lane': 1,
                         'kind': 'select_query',
                         'detected_traps': [],
                         'needs_ai_review': False,
                         'transpiled_sql': 'SELECT\n'
                                           '  SYSTEM_SETTINGS.*\n'
                                           'FROM\n'
                                           '  SYSTEM_SETTINGS\n'
                                           'ORDER BY\n'
                                           '  SYSTEM_SETTINGS.SETTING_NAME'},
 'qrycbo_customers': {'slug': 'qrycbo_customers',
                      'legacy_name': 'qrycboCustomers',
                      'label': 'qrycboCustomers',
                      'lane': 1,
                      'kind': 'select_query',
                      'detected_traps': [],
                      'needs_ai_review': False,
                      'transpiled_sql': 'SELECT\n'
                                        '  CUSTOMERS.CUSTOMER_ID,\n'
                                        '  CUSTOMERS.CUSTOMER_NAME\n'
                                        'FROM\n'
                                        '  CUSTOMERS\n'
                                        'ORDER BY\n'
                                        '  CUSTOMERS.CUSTOMER_NAME'},
 'qrycbo_employees': {'slug': 'qrycbo_employees',
                      'legacy_name': 'qrycboEmployees',
                      'label': 'qrycboEmployees',
                      'lane': 1,
                      'kind': 'select_query',
                      'detected_traps': [],
                      'needs_ai_review': False,
                      'transpiled_sql': 'SELECT\n'
                                        '  EMPLOYEES.EMPLOYEE_ID,\n'
                                        '  EMPLOYEES.FULL_NAME_FNLN,\n'
                                        '  EMPLOYEES.WINDOWS_USER_NAME\n'
                                        'FROM\n'
                                        '  EMPLOYEES\n'
                                        'ORDER BY\n'
                                        '  EMPLOYEES.FIRST_NAME,\n'
                                        '  EMPLOYEES.LAST_NAME'},
 'qrycbo_order_status': {'slug': 'qrycbo_order_status',
                         'legacy_name': 'qrycboOrderStatus',
                         'label': 'qrycboOrderStatus',
                         'lane': 1,
                         'kind': 'select_query',
                         'detected_traps': [],
                         'needs_ai_review': False,
                         'transpiled_sql': 'SELECT\n'
                                           '  ORDER_STATUS.STATUS_ID,\n'
                                           '  ORDER_STATUS.STATUS_NAME\n'
                                           'FROM\n'
                                           '  ORDER_STATUS\n'
                                           'ORDER BY\n'
                                           '  ORDER_STATUS.SORT_ORDER'},
 'qrycbo_products': {'slug': 'qrycbo_products',
                     'legacy_name': 'qrycboProducts',
                     'label': 'qrycboProducts',
                     'lane': 1,
                     'kind': 'select_query',
                     'detected_traps': [],
                     'needs_ai_review': False,
                     'transpiled_sql': 'SELECT\n'
                                       '  PRODUCTS.PRODUCT_ID,\n'
                                       '  PRODUCTS.PRODUCT_NAME,\n'
                                       '  PRODUCTS.UNIT_PRICE\n'
                                       'FROM\n'
                                       '  PRODUCTS\n'
                                       'ORDER BY\n'
                                       '  PRODUCTS.PRODUCT_NAME'},
 'qryrpt_employee_email_list': {'slug': 'qryrpt_employee_email_list',
                                'legacy_name': 'qryrptEmployeeEmailList',
                                'label': 'qryrptEmployeeEmailList',
                                'lane': 1,
                                'kind': 'select_query',
                                'detected_traps': [],
                                'needs_ai_review': False,
                                'transpiled_sql': 'SELECT\n'
                                                  '  EMPLOYEES.EMPLOYEE_ID,\n'
                                                  '  EMPLOYEES.FULL_NAME_FNLN,\n'
                                                  '  EMPLOYEES.EMAIL_ADDRESS\n'
                                                  'FROM\n'
                                                  '  EMPLOYEES\n'
                                                  'ORDER BY\n'
                                                  '  EMPLOYEES.FULL_NAME_LNFN'},
 'qryrpt_employee_phone_list': {'slug': 'qryrpt_employee_phone_list',
                                'legacy_name': 'qryrptEmployeePhoneList',
                                'label': 'qryrptEmployeePhoneList',
                                'lane': 1,
                                'kind': 'select_query',
                                'detected_traps': [],
                                'needs_ai_review': False,
                                'transpiled_sql': 'SELECT\n'
                                                  '  EMPLOYEES.EMPLOYEE_ID,\n'
                                                  '  EMPLOYEES.FULL_NAME_FNLN,\n'
                                                  '  EMPLOYEES.PRIMARY_PHONE,\n'
                                                  '  EMPLOYEES.SECONDARY_PHONE\n'
                                                  'FROM\n'
                                                  '  EMPLOYEES\n'
                                                  'ORDER BY\n'
                                                  '  EMPLOYEES.FULL_NAME_LNFN'},
 'qryrpt_sales_by_employee': {'slug': 'qryrpt_sales_by_employee',
                              'legacy_name': 'qryrptSalesByEmployee',
                              'label': 'qryrptSalesByEmployee',
                              'lane': 1,
                              'kind': 'select_query',
                              'detected_traps': ['FORM_PARAM_REF', 'ACCESS_SCALAR_FUNC'],
                              'needs_ai_review': True,
                              'transpiled_sql': 'SELECT\n'
                                                '  ORDERS.EMPLOYEE_ID,\n'
                                                '  Sum(qryOrderTotal.OrderTotal) AS OrderTotal,\n'
                                                '  EMPLOYEES.FULL_NAME_FNLN,\n'
                                                '  Format(ORDER_DATE, "mmm-yyyy") AS MonthYear,\n'
                                                '  Format(ORDER_DATE, "yyyy-mm") AS MonthYearSort\n'
                                                'FROM\n'
                                                '  EMPLOYEES\n'
                                                '  INNER JOIN (\n'
                                                '    qryOrderTotal\n'
                                                '    INNER JOIN ORDERS ON qryOrderTotal.ORDER_ID = '
                                                'ORDERS.ORDER_ID\n'
                                                '  ) ON EMPLOYEES.EMPLOYEE_ID = '
                                                'ORDERS.EMPLOYEE_ID\n'
                                                'WHERE\n'
                                                '  (\n'
                                                '    (\n'
                                                '      (ORDERS.ORDER_DATE) Between '
                                                '[Forms]![frmMainMenu]![sfrmMainMenu].[Form].[txtStartDate]\n'
                                                '      And DateAdd(\n'
                                                '        "d", 1, '
                                                '[Forms]![frmMainMenu]![sfrmMainMenu].[Form]![txtEndDate]\n'
                                                '      )\n'
                                                '    )\n'
                                                '  )\n'
                                                'GROUP BY\n'
                                                '  ORDERS.EMPLOYEE_ID,\n'
                                                '  EMPLOYEES.FULL_NAME_FNLN,\n'
                                                '  Format(ORDER_DATE, "mmm-yyyy"),\n'
                                                '  Format(ORDER_DATE, "yyyy-mm")'},
 'qryrpt_sales_by_product': {'slug': 'qryrpt_sales_by_product',
                             'legacy_name': 'qryrptSalesByProduct',
                             'label': 'qryrptSalesByProduct',
                             'lane': 1,
                             'kind': 'select_query',
                             'detected_traps': ['FORM_PARAM_REF', 'ACCESS_SCALAR_FUNC'],
                             'needs_ai_review': True,
                             'transpiled_sql': 'SELECT\n'
                                               '  PRODUCTS.PRODUCT_NAME,\n'
                                               '  PRODUCTS.PRODUCT_ID,\n'
                                               '  Sum(\n'
                                               '    ORDER_DETAILS!QUANTITY * '
                                               'ORDER_DETAILS!UNIT_PRICE\n'
                                               '  ) AS OrderTotal,\n'
                                               '  Format(ORDER_DATE, "mmm-yyyy") AS MonthYear,\n'
                                               '  Format(ORDER_DATE, "yyyy-mm") AS MonthYearSort,\n'
                                               '  Format(ORDER_DATE, "q-yyyy") AS QuarterYear\n'
                                               'FROM\n'
                                               '  PRODUCTS\n'
                                               '  INNER JOIN (\n'
                                               '    ORDERS\n'
                                               '    INNER JOIN ORDER_DETAILS ON ORDERS.ORDER_ID = '
                                               'ORDER_DETAILS.ORDER_ID\n'
                                               '  ) ON PRODUCTS.PRODUCT_ID = '
                                               'ORDER_DETAILS.PRODUCT_ID\n'
                                               'WHERE\n'
                                               '  (\n'
                                               '    (\n'
                                               '      (ORDERS.ORDER_DATE) Between '
                                               '[Forms]![frmMainMenu]![sfrmMainMenu].[Form].[txtStartDate]\n'
                                               '      And DateAdd(\n'
                                               '        "d", 1, '
                                               '[Forms]![frmMainMenu]![sfrmMainMenu].[Form]![txtEndDate]\n'
                                               '      )\n'
                                               '    )\n'
                                               '  )\n'
                                               'GROUP BY\n'
                                               '  PRODUCTS.PRODUCT_NAME,\n'
                                               '  PRODUCTS.PRODUCT_ID,\n'
                                               '  Format(ORDER_DATE, "mmm-yyyy"),\n'
                                               '  Format(ORDER_DATE, "yyyy-mm"),\n'
                                               '  Format(ORDER_DATE, "q-yyyy")'}}


TABLE_QUERY_CONFIG: dict[str, dict[str, Any]] = {
    "customers": {
        "model": models_gen.Customers,
        "pk_attr": "customer_id",
        "free_text_cols": ['customer_name', 'primary_contact_last_name', 'primary_contact_first_name', 'primary_contact_job_title', 'primary_contact_email_address', 'business_phone', 'address', 'city', 'state', 'zip', 'website', 'notes', 'added_by', 'modified_by'],
        "exact_cols": ['customer_id', 'added_on', 'modified_on'],
    },
    "employees": {
        "model": models_gen.Employees,
        "pk_attr": "employee_id",
        "free_text_cols": ['first_name', 'last_name', 'full_name_fnln', 'full_name_lnfn', 'email_address', 'job_title', 'primary_phone', 'secondary_phone', 'title', 'notes', 'windows_user_name', 'added_by', 'modified_by'],
        "exact_cols": ['employee_id', 'added_on', 'modified_on'],
    },
    "northwind_features": {
        "model": models_gen.NorthwindFeatures,
        "pk_attr": "northwind_features_id",
        "free_text_cols": ['item_name', 'description', 'navigation', 'learn_more', 'help_keywords'],
        "exact_cols": ['northwind_features_id'],
    },
    "order_details": {
        "model": models_gen.OrderDetails,
        "pk_attr": "order_detail_id",
        "free_text_cols": ['added_by', 'modified_by'],
        "exact_cols": ['order_detail_id', 'order_id', 'product_id', 'quantity', 'unit_price', 'added_on', 'modified_on'],
    },
    "order_status": {
        "model": models_gen.OrderStatus,
        "pk_attr": "status_id",
        "free_text_cols": ['status_code', 'status_name', 'added_by', 'modified_by'],
        "exact_cols": ['status_id', 'sort_order', 'added_on', 'modified_on'],
    },
    "orders": {
        "model": models_gen.Orders,
        "pk_attr": "order_id",
        "free_text_cols": ['notes', 'added_by', 'modified_by'],
        "exact_cols": ['order_id', 'employee_id', 'customer_id', 'order_date', 'shipped_date', 'paid_date', 'status_id', 'added_on', 'modified_on'],
    },
    "products": {
        "model": models_gen.Products,
        "pk_attr": "product_id",
        "free_text_cols": ['product_code', 'product_name', 'product_description', 'added_by', 'modified_by'],
        "exact_cols": ['product_id', 'unit_price', 'added_on', 'modified_on'],
    },
    "system_settings": {
        "model": models_gen.SystemSettings,
        "pk_attr": "setting_id",
        "free_text_cols": ['setting_name', 'setting_value', 'notes'],
        "exact_cols": ['setting_id'],
    },
    "welcome": {
        "model": models_gen.Welcome,
        "pk_attr": "id",
        "free_text_cols": ['welcome', 'about', 'learn', 'data_macro'],
        "exact_cols": ['id'],
    },
}


def _comparable_col(col: Any) -> Any:
    """Cast CLOB/Text columns to VARCHAR2(4000) for equality/order comparisons to avoid Oracle ORA-22848."""
    return cast(col, String(4000)) if isinstance(getattr(col, "type", None), Text) else col


def _coerce_exact_value(col: Any, raw: str) -> Any:
    """Coerce filter literals to native date/datetime/int/Decimal/str so Oracle/OceanBase bind types match (FIND-044)."""
    s = raw.strip()
    col_type = getattr(col, "type", None)
    if isinstance(col_type, String):
        return s
    if isinstance(col_type, DateTime):
        norm = s.replace("Z", "+00:00")
        if len(norm) == 10 and norm[4:5] == "-" and norm[7:8] == "-":
            return datetime.fromisoformat(norm + "T00:00:00")
        return datetime.fromisoformat(norm)
    if isinstance(col_type, Date):
        return date.fromisoformat(s[:10]) if len(s) >= 10 else date.fromisoformat(s)
    return int(s) if s.lstrip("-").isdigit() else Decimal(s)


def _apply_filter_predicate(stmt: Any, col: Any, op: str, raw_val: Any, *, is_free_text: bool) -> Any:
    op_low = (op or "like").strip().lower()
    if op_low == "is_null":
        return stmt.where(col.is_(None) | (func.length(col) == 0)) if is_free_text else stmt.where(col.is_(None))
    if op_low == "not_null":
        return stmt.where(col.is_not(None) & (func.length(col) > 0)) if is_free_text else stmt.where(col.is_not(None))
    if op_low == "in_list":
        try:
            parsed_raw = json.loads(str(raw_val)) if raw_val not in (None, '') else []
            items_list = parsed_raw if isinstance(parsed_raw, list) else [parsed_raw]
        except (json.JSONDecodeError, TypeError, ValueError):
            items_list = [str(raw_val)] if raw_val not in (None, '') else []
        want_blank = "__NULL__" in items_list
        non_blanks = [x for x in items_list if x != "__NULL__"]
        preds: list[Any] = []
        if want_blank:
            preds.append(col.is_(None) | (func.length(col) == 0)) if is_free_text else preds.append(col.is_(None))
        if non_blanks:
            if is_free_text:
                preds.append(_comparable_col(col).in_([str(x) for x in non_blanks]))
            else:
                typed_vals: list[Any] = []
                for nv in non_blanks:
                    try:
                        typed_vals.append(_coerce_exact_value(col, str(nv)))
                    except (InvalidOperation, ValueError):
                        continue
                if typed_vals:
                    preds.append(col.in_(typed_vals))
        if not preds:
            return stmt.where(col.is_(None) & col.is_not(None))
        return stmt.where(or_(*preds))
    if raw_val is None or str(raw_val).strip() == '':
        return stmt
    val = str(raw_val).strip()
    if is_free_text:
        esc = escape_like(val).upper()
        cmp_col = _comparable_col(col)
        if op_low == "=":
            return stmt.where(func.upper(cmp_col) == val.upper())
        if op_low == "!=":
            return stmt.where(col.is_(None) | (func.upper(cmp_col) != val.upper()))
        if op_low == "not_like":
            return stmt.where(col.is_(None) | (~func.upper(col).like(f"%{esc}%", escape="\\")))
        if op_low == "starts":
            return stmt.where(func.upper(col).like(f"{esc}%", escape="\\"))
        if op_low == "ends":
            return stmt.where(func.upper(col).like(f"%{esc}", escape="\\"))
        if op_low == ">":
            return stmt.where(func.upper(cmp_col) > val.upper())
        if op_low == "<":
            return stmt.where(func.upper(cmp_col) < val.upper())
        return stmt.where(func.upper(col).like(f"%{esc}%", escape="\\"))
    try:
        typed_val: Any = _coerce_exact_value(col, val)
        if op_low == "!=":
            return stmt.where(col.is_(None) | (col != typed_val))
        if op_low == ">":
            return stmt.where(col > typed_val)
        if op_low == "<":
            return stmt.where(col < typed_val)
        if op_low == ">=":
            return stmt.where(col >= typed_val)
        if op_low == "<=":
            return stmt.where(col <= typed_val)
        return stmt.where(col == typed_val)
    except (InvalidOperation, ValueError):
        return stmt.where(col.is_(None) & col.is_not(None))


def query_table_page(
    db: Session,
    table_slug: str,
    *,
    page: int = 1,
    size: int = 50,
    sort_field: str | None = None,
    sort_dir: str = "asc",
    filters: dict[str, str] | None = None,
    filter_specs: list[tuple[str, str, str]] | None = None,
    quick_search: str | None = None,
) -> tuple[list[Any], int]:
    cfg = TABLE_QUERY_CONFIG[table_slug]
    model = cfg["model"]
    pk_attr: str = cfg["pk_attr"]
    free_text_cols: list[str] = cfg["free_text_cols"]
    exact_cols: list[str] = cfg["exact_cols"]
    allowed_cols = set(free_text_cols) | set(exact_cols)

    stmt = select(model)
    # Apply remote headerFilter & Ribbon Selection predicates (FIND-019 / FIND-040)
    specs: list[tuple[str, str, str]] = list(filter_specs or [])
    for field, raw_val in (filters or {}).items():
        specs.append((field, "like" if field.strip().lower() in free_text_cols else "=", str(raw_val) if raw_val is not None else ""))
    for field, op, raw_val in specs:
        attr = field.strip().lower()
        if attr not in allowed_cols:
            continue
        stmt = _apply_filter_predicate(stmt, getattr(model, attr), op, raw_val, is_free_text=(attr in free_text_cols))

    if quick_search and quick_search.strip() and free_text_cols:
        qpat = f"%{escape_like(quick_search.strip()).upper()}%"
        stmt = stmt.where(or_(*(func.upper(getattr(model, c)).like(qpat, escape="\\") for c in free_text_cols)))

    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = int(db.execute(count_stmt).scalar_one())

    order_attr = sort_field.strip().lower() if sort_field and sort_field.strip().lower() in allowed_cols else pk_attr
    order_col = _comparable_col(getattr(model, order_attr))
    stmt = stmt.order_by(desc(order_col) if sort_dir.lower() == "desc" else asc(order_col))

    safe_page = max(1, page)
    safe_size = max(1, min(size, 500))
    rows = list(db.execute(stmt.offset((safe_page - 1) * safe_size).limit(safe_size)).scalars().all())
    return rows, total


def query_distinct_values(db: Session, table_slug: str, field: str, *, limit: int = 200) -> dict[str, Any]:
    """Return sorted distinct non-null values and blank flag for MS Access column filter checklist (FIND-043)."""
    cfg = TABLE_QUERY_CONFIG[table_slug]
    model = cfg["model"]
    allowed_cols = set(cfg["free_text_cols"]) | set(cfg["exact_cols"])
    attr = field.strip().lower()
    if attr not in allowed_cols or not hasattr(model, attr):
        raise ValueError(f"Unknown column: {field}")
    raw_col = getattr(model, attr)
    cmp_col = _comparable_col(raw_col)
    safe_limit = max(1, min(limit, 500))
    raw_vals = list(db.execute(select(cmp_col).distinct().order_by(asc(cmp_col)).limit(safe_limit + 1)).scalars().all())
    has_blank = False
    values: list[str] = []
    for v in raw_vals:
        if v is None or (isinstance(v, str) and v == ''):
            has_blank = True
        else:
            values.append(str(v))
    truncated = len(raw_vals) > safe_limit
    return {
        "field": attr,
        "values": values[:safe_limit],
        "has_blank": has_blank,
        "truncated": truncated,
    }


def execute_saved_query(db: Session, query_slug: str, *, limit: int = 500) -> tuple[list[str], list[dict[str, Any]], str | None]:
    """Execute clean read-only saved queries deterministically; return review note for AI-TODO queries."""
    meta = SAVED_QUERY_META[query_slug]
    if meta["kind"] == "action_query":
        return [], [], "Lane 4 Action Query requires governed transactional service implementation (AI-TODO)."
    if meta["needs_ai_review"]:
        traps = ", ".join(meta["detected_traps"]) or "COMPLEX_SQL"
        return [], [], f"Pending Stage 4a SQL review for traps: {traps} (AI-TODO)."
    sql = meta["transpiled_sql"]
    if not sql:
        return [], [], "Empty SQL statement."
    try:
        res = db.execute(text(sql))
        cols = list(res.keys())
        rows = [dict(zip(cols, r, strict=False)) for r in res.fetchmany(limit)]
        return cols, rows, None
    except SQLAlchemyError as exc:
        return [], [], f"SQL execution requires Stage 4a dialect tuning: {exc}"
