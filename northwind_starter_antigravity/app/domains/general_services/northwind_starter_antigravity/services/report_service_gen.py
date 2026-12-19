# AUTO-GENERATED FROM APP_IR.json by scripts/generate_from_ir.py — DO NOT HAND-EDIT.

"""Deterministic ReportContext (query-backed, lookup-resolved, banded/card, aggregates), WeasyPrint PDF & openpyxl exporter (SPEC-05 / FIND-045)."""

from __future__ import annotations

import html
import io
import math
import re
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from weasyprint import HTML
from weasyprint.urls import FatalURLFetchingError, URLFetcher

from .. import models_gen, queries_gen

REPORT_META: dict[str, dict[str, Any]] = {'design': {'legacy_name': '_Design',
            'slug': 'design',
            'label': '_Design',
            'header_logo_uri': 'data:image/png;base64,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',
            'header_title': 'Title',
            'header_subtitle': None,
            'charts': [],
            'record_source': None,
            'resolved_query_slug': None,
            'resolved_table_slug': None,
            'report_filter': None,
            'filter_on_load': False,
            'filter_spec': None,
            'layout_mode': 'tabular',
            'page_orientation': 'portrait',
            'page_setup': {'orientation': 'portrait',
                           'paper_size': 'Letter',
                           'left_in': 0.5,
                           'top_in': 0.5,
                           'right_in': 0.5,
                           'bottom_in': 0.5,
                           'columns': 1,
                           'column_spacing_in': 0.25,
                           'item_layout': None},
            'is_banded': False,
            'show_group_header': True,
            'pdf_track': 'weasyprint',
            'break_levels': [],
            'columns': [],
            'group_aggregates': [],
            'report_aggregates': [],
            'min_role': 'viewer',
            'source_file': 'reports/_Design.report'},
 'rpt_invoice': {'legacy_name': 'rptInvoice',
                 'slug': 'rpt_invoice',
                 'label': 'rptInvoice',
                 'header_logo_uri': 'data:image/png;base64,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',
                 'header_title': None,
                 'header_subtitle': None,
                 'charts': [],
                 'record_source': 'qryInvoice',
                 'resolved_query_slug': 'qry_invoice',
                 'resolved_table_slug': None,
                 'report_filter': 'OrderID=68',
                 'filter_on_load': False,
                 'filter_spec': None,
                 'layout_mode': 'tabular',
                 'page_orientation': 'portrait',
                 'page_setup': {'orientation': 'portrait',
                                'paper_size': 'Letter',
                                'left_in': 0.25,
                                'top_in': 0.25,
                                'right_in': 0.25,
                                'bottom_in': 0.25,
                                'columns': 1,
                                'column_spacing_in': 0.25,
                                'item_layout': 'Horizontal Columns'},
                 'is_banded': False,
                 'show_group_header': True,
                 'pdf_track': 'weasyprint',
                 'break_levels': [],
                 'columns': [{'control_source': 'ProductCode',
                              'attr_name': 'product_code',
                              'label': '#',
                              'py_type': 'str',
                              'format': None,
                              'decimal_places': None,
                              'text_align': 'left',
                              'lookup': None,
                              'drilldown': None,
                              'running_sum': None,
                              'hide_duplicates': False,
                              'left_twip': 60,
                              'top_twip': 0,
                              'width_twip': 960,
                              'height_twip': 360,
                              'is_wide': False,
                              'is_multiline': False},
                             {'control_source': 'ProductName',
                              'attr_name': 'product_name',
                              'label': 'Product',
                              'py_type': 'str',
                              'format': None,
                              'decimal_places': None,
                              'text_align': 'left',
                              'lookup': None,
                              'drilldown': None,
                              'running_sum': None,
                              'hide_duplicates': False,
                              'left_twip': 1080,
                              'top_twip': 0,
                              'width_twip': 3300,
                              'height_twip': 360,
                              'is_wide': False,
                              'is_multiline': False},
                             {'control_source': 'Quantity',
                              'attr_name': 'quantity',
                              'label': 'Quantity',
                              'py_type': 'str',
                              'format': None,
                              'decimal_places': None,
                              'text_align': 'left',
                              'lookup': None,
                              'drilldown': None,
                              'running_sum': None,
                              'hide_duplicates': False,
                              'left_twip': 4440,
                              'top_twip': 0,
                              'width_twip': 660,
                              'height_twip': 360,
                              'is_wide': False,
                              'is_multiline': False},
                             {'control_source': 'UnitPrice',
                              'attr_name': 'unit_price',
                              'label': 'Unit Price',
                              'py_type': 'str',
                              'format': 'currency',
                              'decimal_places': None,
                              'text_align': 'left',
                              'lookup': None,
                              'drilldown': None,
                              'running_sum': None,
                              'hide_duplicates': False,
                              'left_twip': 5160,
                              'top_twip': 0,
                              'width_twip': 1335,
                              'height_twip': 360,
                              'is_wide': False,
                              'is_multiline': False}],
                 'group_aggregates': [],
                 'report_aggregates': [],
                 'min_role': 'viewer',
                 'source_file': 'reports/rptInvoice.report'},
 'rpt_sales_by_employee': {'legacy_name': 'rptSalesByEmployee',
                           'slug': 'rpt_sales_by_employee',
                           'label': 'Monthly Sales By Employee',
                           'header_logo_uri': 'data:image/png;base64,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',
                           'header_title': 'Northwind Traders Monthly Orders By Employee',
                           'header_subtitle': 'Order Dates between 06.05.2023 and 06.08.2023',
                           'charts': [{'name': 'chrtEmplyeeSalesByMonth',
                                       'chart_type': 'pie',
                                       'title': 'Total Sales in Report',
                                       'axis_attr': 'full_name_fnln',
                                       'value_attr': 'order_total',
                                       'format': 'currency'}],
                           'record_source': 'qryrptSalesByEmployee',
                           'resolved_query_slug': 'qryrpt_sales_by_employee',
                           'resolved_table_slug': None,
                           'report_filter': None,
                           'filter_on_load': False,
                           'filter_spec': None,
                           'layout_mode': 'tabular',
                           'page_orientation': 'portrait',
                           'page_setup': {'orientation': 'portrait',
                                          'paper_size': 'Letter',
                                          'left_in': 0.2514,
                                          'top_in': 0.25,
                                          'right_in': 0.25,
                                          'bottom_in': 0.25,
                                          'columns': 1,
                                          'column_spacing_in': 0.25,
                                          'item_layout': 'Horizontal Columns'},
                           'is_banded': True,
                           'show_group_header': False,
                           'pdf_track': 'weasyprint',
                           'break_levels': [{'control_source': 'MonthYearSort',
                                             'attr_name': 'month_year_sort',
                                             'label': 'Monthyearsort',
                                             'group_header': True,
                                             'group_footer': True,
                                             'sort_desc': False,
                                             'group_on': 0,
                                             'group_interval': 1,
                                             'prefix_upper': False,
                                             'lookup': None},
                                            {'control_source': 'FullNameFNLN',
                                             'attr_name': 'full_name_fnln',
                                             'label': 'FullNameFNLN',
                                             'group_header': False,
                                             'group_footer': False,
                                             'sort_desc': False,
                                             'group_on': 0,
                                             'group_interval': 1,
                                             'prefix_upper': False,
                                             'lookup': None}],
                           'columns': [{'control_source': 'MonthYear',
                                        'attr_name': 'month_year',
                                        'label': 'Month',
                                        'py_type': 'str',
                                        'format': 'currency',
                                        'decimal_places': None,
                                        'text_align': 'left',
                                        'lookup': None,
                                        'drilldown': None,
                                        'running_sum': None,
                                        'hide_duplicates': False,
                                        'left_twip': 60,
                                        'top_twip': 0,
                                        'width_twip': 1680,
                                        'height_twip': 300,
                                        'is_wide': False,
                                        'is_multiline': False},
                                       {'control_source': 'FullNameFNLN',
                                        'attr_name': 'full_name_fnln',
                                        'label': 'Employee',
                                        'py_type': 'str',
                                        'format': 'currency',
                                        'decimal_places': None,
                                        'text_align': 'left',
                                        'lookup': None,
                                        'drilldown': None,
                                        'running_sum': None,
                                        'hide_duplicates': False,
                                        'left_twip': 1860,
                                        'top_twip': 0,
                                        'width_twip': 4500,
                                        'height_twip': 300,
                                        'is_wide': False,
                                        'is_multiline': False},
                                       {'control_source': 'OrderTotal',
                                        'attr_name': 'order_total',
                                        'label': 'Orders Total',
                                        'py_type': 'str',
                                        'format': 'currency',
                                        'decimal_places': 0,
                                        'text_align': 'right',
                                        'lookup': None,
                                        'drilldown': None,
                                        'running_sum': None,
                                        'hide_duplicates': False,
                                        'left_twip': 8220,
                                        'top_twip': 0,
                                        'width_twip': 1500,
                                        'height_twip': 300,
                                        'is_wide': False,
                                        'is_multiline': False}],
                           'group_aggregates': [{'kind': 'sum',
                                                 'source_attr': 'order_total',
                                                 'align_attr': 'order_total',
                                                 'label': 'Sum',
                                                 'format': 'currency',
                                                 'decimal_places': 0}],
                           'report_aggregates': [{'kind': 'sum',
                                                  'source_attr': 'order_total',
                                                  'align_attr': 'order_total',
                                                  'label': 'Grand Total',
                                                  'format': 'currency',
                                                  'decimal_places': 0}],
                           'min_role': 'viewer',
                           'source_file': 'reports/rptSalesByEmployee.report'},
 'rpt_sales_by_product': {'legacy_name': 'rptSalesByProduct',
                          'slug': 'rpt_sales_by_product',
                          'label': 'Monthly Sales By Product',
                          'header_logo_uri': 'data:image/png;base64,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',
                          'header_title': 'Northwind Traders Monthly Orders By Product',
                          'header_subtitle': 'Order Dates between 1/1/2023 and 4/1/2023',
                          'charts': [{'name': 'chrtSalesByProduct',
                                      'chart_type': 'pie',
                                      'title': 'Total Sales in Report',
                                      'axis_attr': 'product_name',
                                      'value_attr': 'order_total',
                                      'format': 'currency'}],
                          'record_source': 'qryrptSalesByProduct',
                          'resolved_query_slug': 'qryrpt_sales_by_product',
                          'resolved_table_slug': None,
                          'report_filter': None,
                          'filter_on_load': False,
                          'filter_spec': None,
                          'layout_mode': 'tabular',
                          'page_orientation': 'portrait',
                          'page_setup': {'orientation': 'portrait',
                                         'paper_size': 'Letter',
                                         'left_in': 0.2514,
                                         'top_in': 0.25,
                                         'right_in': 0.25,
                                         'bottom_in': 0.25,
                                         'columns': 1,
                                         'column_spacing_in': 0.25,
                                         'item_layout': 'Horizontal Columns'},
                          'is_banded': True,
                          'show_group_header': True,
                          'pdf_track': 'weasyprint',
                          'break_levels': [{'control_source': 'MonthYearSort',
                                            'attr_name': 'month_year_sort',
                                            'label': 'Monthyearsort',
                                            'group_header': True,
                                            'group_footer': True,
                                            'sort_desc': False,
                                            'group_on': 0,
                                            'group_interval': 1,
                                            'prefix_upper': False,
                                            'lookup': None},
                                           {'control_source': 'ProductName',
                                            'attr_name': 'product_name',
                                            'label': 'ProductName',
                                            'group_header': False,
                                            'group_footer': False,
                                            'sort_desc': False,
                                            'group_on': 0,
                                            'group_interval': 1,
                                            'prefix_upper': False,
                                            'lookup': None}],
                          'columns': [{'control_source': 'ProductName',
                                       'attr_name': 'product_name',
                                       'label': 'Product',
                                       'py_type': 'str',
                                       'format': 'currency',
                                       'decimal_places': None,
                                       'text_align': 'left',
                                       'lookup': None,
                                       'drilldown': None,
                                       'running_sum': None,
                                       'hide_duplicates': False,
                                       'left_twip': 1860,
                                       'top_twip': 0,
                                       'width_twip': 4500,
                                       'height_twip': 300,
                                       'is_wide': False,
                                       'is_multiline': False},
                                      {'control_source': 'OrderTotal',
                                       'attr_name': 'order_total',
                                       'label': 'Orders Total',
                                       'py_type': 'str',
                                       'format': 'currency',
                                       'decimal_places': 0,
                                       'text_align': 'right',
                                       'lookup': None,
                                       'drilldown': None,
                                       'running_sum': None,
                                       'hide_duplicates': False,
                                       'left_twip': 8220,
                                       'top_twip': 0,
                                       'width_twip': 1500,
                                       'height_twip': 300,
                                       'is_wide': False,
                                       'is_multiline': False}],
                          'group_aggregates': [{'kind': 'sum',
                                                'source_attr': 'order_total',
                                                'align_attr': 'order_total',
                                                'label': 'Subtotal',
                                                'format': 'currency',
                                                'decimal_places': 0}],
                          'report_aggregates': [{'kind': 'sum',
                                                 'source_attr': 'order_total',
                                                 'align_attr': 'order_total',
                                                 'label': 'Grand Total',
                                                 'format': 'currency',
                                                 'decimal_places': 0}],
                          'min_role': 'viewer',
                          'source_file': 'reports/rptSalesByProduct.report'},
 'rpt_sales_by_product_quarterly': {'legacy_name': 'rptSalesByProductQuarterly',
                                    'slug': 'rpt_sales_by_product_quarterly',
                                    'label': 'Quarterly Sales By Product',
                                    'header_logo_uri': 'data:image/png;base64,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',
                                    'header_title': 'Northwind Traders Quarterly Orders By Product',
                                    'header_subtitle': 'Order Dates between 1/1/2023 and 4/1/2023',
                                    'charts': [{'name': 'chrtSalesByProduct',
                                                'chart_type': 'pie',
                                                'title': 'Total Sales in Report',
                                                'axis_attr': 'product_name',
                                                'value_attr': 'order_total',
                                                'format': 'currency'}],
                                    'record_source': 'qryrptSalesByProduct',
                                    'resolved_query_slug': 'qryrpt_sales_by_product',
                                    'resolved_table_slug': None,
                                    'report_filter': None,
                                    'filter_on_load': False,
                                    'filter_spec': None,
                                    'layout_mode': 'tabular',
                                    'page_orientation': 'portrait',
                                    'page_setup': {'orientation': 'portrait',
                                                   'paper_size': 'Letter',
                                                   'left_in': 0.2514,
                                                   'top_in': 0.25,
                                                   'right_in': 0.25,
                                                   'bottom_in': 0.25,
                                                   'columns': 1,
                                                   'column_spacing_in': 0.25,
                                                   'item_layout': 'Horizontal Columns'},
                                    'is_banded': True,
                                    'show_group_header': True,
                                    'pdf_track': 'weasyprint',
                                    'break_levels': [{'control_source': 'QuarterYear',
                                                      'attr_name': 'quarter_year',
                                                      'label': 'Quarteryear',
                                                      'group_header': True,
                                                      'group_footer': True,
                                                      'sort_desc': False,
                                                      'group_on': 0,
                                                      'group_interval': 1,
                                                      'prefix_upper': False,
                                                      'lookup': None},
                                                     {'control_source': 'ProductName',
                                                      'attr_name': 'product_name',
                                                      'label': 'ProductName',
                                                      'group_header': False,
                                                      'group_footer': False,
                                                      'sort_desc': False,
                                                      'group_on': 0,
                                                      'group_interval': 1,
                                                      'prefix_upper': False,
                                                      'lookup': None}],
                                    'columns': [{'control_source': 'ProductName',
                                                 'attr_name': 'product_name',
                                                 'label': 'Product',
                                                 'py_type': 'str',
                                                 'format': 'currency',
                                                 'decimal_places': None,
                                                 'text_align': 'left',
                                                 'lookup': None,
                                                 'drilldown': None,
                                                 'running_sum': None,
                                                 'hide_duplicates': False,
                                                 'left_twip': 1860,
                                                 'top_twip': 0,
                                                 'width_twip': 4500,
                                                 'height_twip': 300,
                                                 'is_wide': False,
                                                 'is_multiline': False},
                                                {'control_source': 'OrderTotal',
                                                 'attr_name': 'order_total',
                                                 'label': 'Orders Total',
                                                 'py_type': 'str',
                                                 'format': 'currency',
                                                 'decimal_places': 0,
                                                 'text_align': 'right',
                                                 'lookup': None,
                                                 'drilldown': None,
                                                 'running_sum': None,
                                                 'hide_duplicates': False,
                                                 'left_twip': 8220,
                                                 'top_twip': 0,
                                                 'width_twip': 1500,
                                                 'height_twip': 300,
                                                 'is_wide': False,
                                                 'is_multiline': False}],
                                    'group_aggregates': [{'kind': 'sum',
                                                          'source_attr': 'order_total',
                                                          'align_attr': 'order_total',
                                                          'label': 'Subtotal',
                                                          'format': 'currency',
                                                          'decimal_places': 0}],
                                    'report_aggregates': [{'kind': 'sum',
                                                           'source_attr': 'order_total',
                                                           'align_attr': 'order_total',
                                                           'label': 'Grand Total',
                                                           'format': 'currency',
                                                           'decimal_places': 0}],
                                    'min_role': 'viewer',
                                    'source_file': 'reports/rptSalesByProductQuarterly.report'},
 'rpt_employee_email_list': {'legacy_name': 'rpt_Employee_Email_List',
                             'slug': 'rpt_employee_email_list',
                             'label': 'Northwoind Employee Email List',
                             'header_logo_uri': 'data:image/png;base64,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',
                             'header_title': 'Northwind Employee Email List',
                             'header_subtitle': None,
                             'charts': [],
                             'record_source': 'qryrptEmployeeEmailList',
                             'resolved_query_slug': 'qryrpt_employee_email_list',
                             'resolved_table_slug': 'employees',
                             'report_filter': None,
                             'filter_on_load': False,
                             'filter_spec': None,
                             'layout_mode': 'tabular',
                             'page_orientation': 'portrait',
                             'page_setup': {'orientation': 'portrait',
                                            'paper_size': 'Letter',
                                            'left_in': 0.2528,
                                            'top_in': 0.25,
                                            'right_in': 0.25,
                                            'bottom_in': 0.25,
                                            'columns': 1,
                                            'column_spacing_in': 0.25,
                                            'item_layout': 'Horizontal Columns'},
                             'is_banded': True,
                             'show_group_header': True,
                             'pdf_track': 'weasyprint',
                             'break_levels': [{'control_source': 'FullNameFNLN',
                                               'attr_name': 'full_name_fnln',
                                               'label': 'NameFirstLast',
                                               'group_header': False,
                                               'group_footer': False,
                                               'sort_desc': False,
                                               'group_on': 0,
                                               'group_interval': 1,
                                               'prefix_upper': False,
                                               'lookup': None}],
                             'columns': [{'control_source': 'EmployeeID',
                                          'attr_name': 'employee_id',
                                          'label': 'ID',
                                          'py_type': 'int',
                                          'format': None,
                                          'decimal_places': None,
                                          'text_align': 'left',
                                          'lookup': None,
                                          'drilldown': None,
                                          'running_sum': None,
                                          'hide_duplicates': False,
                                          'left_twip': 60,
                                          'top_twip': 30,
                                          'width_twip': 664,
                                          'height_twip': 360,
                                          'is_wide': False,
                                          'is_multiline': False},
                                         {'control_source': 'Employees.FullNameFNLN',
                                          'attr_name': 'full_name_fnln',
                                          'label': 'Full Name',
                                          'py_type': 'str',
                                          'format': None,
                                          'decimal_places': None,
                                          'text_align': 'left',
                                          'lookup': None,
                                          'drilldown': None,
                                          'running_sum': None,
                                          'hide_duplicates': False,
                                          'left_twip': 780,
                                          'top_twip': 30,
                                          'width_twip': 2880,
                                          'height_twip': 360,
                                          'is_wide': False,
                                          'is_multiline': False},
                                         {'control_source': 'EmailAddress',
                                          'attr_name': 'email_address',
                                          'label': 'Email Address',
                                          'py_type': 'str',
                                          'format': None,
                                          'decimal_places': None,
                                          'text_align': 'left',
                                          'lookup': None,
                                          'drilldown': None,
                                          'running_sum': None,
                                          'hide_duplicates': False,
                                          'left_twip': 3720,
                                          'top_twip': 30,
                                          'width_twip': 4070,
                                          'height_twip': 360,
                                          'is_wide': False,
                                          'is_multiline': False}],
                             'group_aggregates': [],
                             'report_aggregates': [{'kind': 'count',
                                                    'source_attr': None,
                                                    'align_attr': 'employee_id',
                                                    'label': 'Grand Total',
                                                    'format': None,
                                                    'decimal_places': None}],
                             'min_role': 'viewer',
                             'source_file': 'reports/rpt_Employee_Email_List.report'},
 'rpt_employee_phone_list': {'legacy_name': 'rpt_Employee_Phone_List',
                             'slug': 'rpt_employee_phone_list',
                             'label': 'Northwoind Employee Phone List',
                             'header_logo_uri': 'data:image/png;base64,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',
                             'header_title': 'Northwind Employee Phone List',
                             'header_subtitle': None,
                             'charts': [],
                             'record_source': 'qryrptEmployeePhoneList',
                             'resolved_query_slug': 'qryrpt_employee_phone_list',
                             'resolved_table_slug': 'employees',
                             'report_filter': None,
                             'filter_on_load': False,
                             'filter_spec': None,
                             'layout_mode': 'tabular',
                             'page_orientation': 'portrait',
                             'page_setup': {'orientation': 'portrait',
                                            'paper_size': 'Letter',
                                            'left_in': 0.2528,
                                            'top_in': 0.25,
                                            'right_in': 0.25,
                                            'bottom_in': 0.25,
                                            'columns': 1,
                                            'column_spacing_in': 0.25,
                                            'item_layout': 'Horizontal Columns'},
                             'is_banded': True,
                             'show_group_header': True,
                             'pdf_track': 'weasyprint',
                             'break_levels': [{'control_source': 'FullNameFNLN',
                                               'attr_name': 'full_name_fnln',
                                               'label': 'NameFirstLast',
                                               'group_header': False,
                                               'group_footer': False,
                                               'sort_desc': False,
                                               'group_on': 0,
                                               'group_interval': 1,
                                               'prefix_upper': False,
                                               'lookup': None}],
                             'columns': [{'control_source': 'EmployeeID',
                                          'attr_name': 'employee_id',
                                          'label': 'ID',
                                          'py_type': 'int',
                                          'format': None,
                                          'decimal_places': None,
                                          'text_align': 'left',
                                          'lookup': None,
                                          'drilldown': None,
                                          'running_sum': None,
                                          'hide_duplicates': False,
                                          'left_twip': 60,
                                          'top_twip': 30,
                                          'width_twip': 664,
                                          'height_twip': 360,
                                          'is_wide': False,
                                          'is_multiline': False},
                                         {'control_source': 'Employees.FullNameFNLN',
                                          'attr_name': 'full_name_fnln',
                                          'label': 'Full Name',
                                          'py_type': 'str',
                                          'format': None,
                                          'decimal_places': None,
                                          'text_align': 'left',
                                          'lookup': None,
                                          'drilldown': None,
                                          'running_sum': None,
                                          'hide_duplicates': False,
                                          'left_twip': 780,
                                          'top_twip': 30,
                                          'width_twip': 2880,
                                          'height_twip': 360,
                                          'is_wide': False,
                                          'is_multiline': False},
                                         {'control_source': 'PrimaryPhone',
                                          'attr_name': 'primary_phone',
                                          'label': 'Primary Phone',
                                          'py_type': 'str',
                                          'format': None,
                                          'decimal_places': None,
                                          'text_align': 'left',
                                          'lookup': None,
                                          'drilldown': None,
                                          'running_sum': None,
                                          'hide_duplicates': False,
                                          'left_twip': 3720,
                                          'top_twip': 30,
                                          'width_twip': 1800,
                                          'height_twip': 360,
                                          'is_wide': False,
                                          'is_multiline': False},
                                         {'control_source': 'SecondaryPhone',
                                          'attr_name': 'secondary_phone',
                                          'label': 'Secondary Phone',
                                          'py_type': 'str',
                                          'format': None,
                                          'decimal_places': None,
                                          'text_align': 'left',
                                          'lookup': None,
                                          'drilldown': None,
                                          'running_sum': None,
                                          'hide_duplicates': False,
                                          'left_twip': 5580,
                                          'top_twip': 30,
                                          'width_twip': 1800,
                                          'height_twip': 360,
                                          'is_wide': False,
                                          'is_multiline': False}],
                             'group_aggregates': [],
                             'report_aggregates': [{'kind': 'count',
                                                    'source_attr': None,
                                                    'align_attr': 'employee_id',
                                                    'label': 'Grand Total',
                                                    'format': None,
                                                    'decimal_places': None}],
                             'min_role': 'viewer',
                             'source_file': 'reports/rpt_Employee_Phone_List.report'}}
_APP_DIR = Path(__file__).resolve().parents[1]
_PRINT_TEMPLATES_DIR = _APP_DIR / "templates" / "northwind_starter_antigravity" / "reports_print"


def _resolve_ui_shell_static_dir() -> Path:
    for candidate in (
        Path.cwd() / "ui-shell-ref" / "static",
        _APP_DIR.parents[3] / "ui-shell-ref" / "static",
    ):
        if candidate.is_dir():
            return candidate.resolve()
    import ui_shell as _ui_shell_pkg  # type: ignore[import-not-found]

    return Path(_ui_shell_pkg.STATIC_DIR).resolve()


_UI_SHELL_STATIC_DIR = _resolve_ui_shell_static_dir()
_PRINT_JINJA = Environment(
    loader=FileSystemLoader(str(_PRINT_TEMPLATES_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
)


@dataclass
class ReportBand:
    group_key: str
    rows: list[dict[str, Any]] = field(default_factory=list)
    subtotals: dict[str, Any] = field(default_factory=dict)
    subtotal_label: str = "Subtotal"


@dataclass
class ReportContext:
    slug: str
    title: str
    generated_at_utc: str
    is_banded: bool
    group_by_label: str | None
    columns: list[dict[str, Any]]
    bands: list[ReportBand]
    grand_totals: dict[str, Any]
    total_rows: int
    layout_mode: str = "tabular"
    page_orientation: str = "portrait"
    page_setup: dict[str, Any] = field(default_factory=dict)
    group_prefix_mode: bool = False
    grand_total_label: str = "Total"
    header_logo_uri: str | None = None
    header_title: str | None = None
    header_subtitle: str | None = None
    show_group_header: bool = True
    chart_svgs: list[str] = field(default_factory=list)


class SecurityError(FatalURLFetchingError):
    """Raised when a WeasyPrint template attempts to fetch a blocked external or unauthorized URI (FIND-021)."""


class SafeStaticURLFetcher(URLFetcher):
    """Strict WeasyPrint 70.x URLFetcher blocking all network URIs and unauthorized filesystem paths."""

    def __init__(self, allowed_roots: Sequence[Path]) -> None:
        super().__init__(fail_on_errors=True)
        self._allowed_roots = tuple(root.resolve() for root in allowed_roots)

    def fetch(self, url: str, headers: dict[str, str] | None = None) -> Any:
        parsed = urlparse(url)
        scheme = (parsed.scheme or "").lower()
        if scheme == "data":
            return super().fetch(url, headers=headers)
        if scheme == "file":
            target = Path(unquote(parsed.path)).resolve()
            if any(target == root or root in target.parents for root in self._allowed_roots):
                return super().fetch(url, headers=headers)
            raise SecurityError(f"Blocked unauthorized local file URI in WeasyPrint: {url!r}")
        raise SecurityError(f"Blocked external or disallowed URI scheme ({scheme!r}) in WeasyPrint: {url!r}")


def _norm_key(key: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(key).strip().lower()).strip("_")


def _norm_row(row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in row.items():
        nk = _norm_key(k)
        if nk and nk not in out:
            out[nk] = v
    return out


def _to_decimal(val: Any) -> Decimal | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, Decimal):
        return val
    try:
        return Decimal(str(val))
    except (InvalidOperation, ValueError):
        return None


def _to_date_val(val: Any) -> date | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    s = str(val).strip()
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


def _format_report_value(val: Any, fmt: str | None, decimal_places: int | None = None) -> str:
    if val is None:
        return ""
    if fmt == "currency":
        d = _to_decimal(val)
        if d is not None:
            dp = 2 if decimal_places is None else max(0, int(decimal_places))
            quant = Decimal(1) if dp == 0 else Decimal(f"1.{'0' * dp}")
            dq = d.quantize(quant, rounding=ROUND_HALF_EVEN)
            return f"(${abs(dq):,.{dp}f})" if dq < 0 else f"${dq:,.{dp}f}"
    if fmt == "percent":
        d = _to_decimal(val)
        if d is not None:
            dp = 1 if decimal_places is None else max(0, int(decimal_places))
            return f"{d * Decimal(100):.{dp}f}%"
    if decimal_places is not None and not isinstance(val, (bool, date, datetime)):
        d = _to_decimal(val)
        if d is not None:
            dp = max(0, int(decimal_places))
            quant = Decimal(1) if dp == 0 else Decimal(f"1.{'0' * dp}")
            dq = d.quantize(quant, rounding=ROUND_HALF_EVEN)
            return f"{dq:,.{dp}f}"
    if fmt == "date":
        dv = _to_date_val(val)
        if dv is not None:
            return dv.isoformat()
    if isinstance(val, datetime):
        return val.date().isoformat() if (val.hour == 0 and val.minute == 0 and val.second == 0) else val.strftime("%Y-%m-%d %H:%M")
    if isinstance(val, date):
        return val.isoformat()
    return str(val)


def _load_source_rows(
    db: Session,
    *,
    query_slug: str | None,
    table_slug: str | None,
    filter_spec: dict[str, Any] | None = None,
    query_params: dict[str, Any] | None = None,
    limit: int = 5000,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] | None = None
    if query_slug:
        try:
            from .. import queries as _qmod

            if hasattr(_qmod, "execute_saved_query_ext"):
                _, qrows, qnote = _qmod.execute_saved_query_ext(
                    db, query_slug, limit=limit, params=query_params
                )
                if qnote is None:
                    rows = [_norm_row(r) for r in qrows]
        except (ImportError, AttributeError, SQLAlchemyError):
            rows = None
        if rows is None and query_slug in queries_gen.SAVED_QUERY_META:
            _, qrows, qnote = queries_gen.execute_saved_query(db, query_slug, limit=limit)
            if qnote is None:
                rows = [_norm_row(r) for r in qrows]

    if rows is None and table_slug and table_slug in models_gen.MODEL_REGISTRY:
        model = models_gen.MODEL_REGISTRY[table_slug]
        objs = list(db.execute(select(model).limit(limit)).scalars().all())
        col_names = [c.name.lower() for c in model.__table__.columns]
        rows = [{cn: getattr(obj, cn, None) for cn in col_names} for obj in objs]

    rows = rows or []
    if filter_spec:
        kind = filter_spec.get("kind")
        attr = filter_spec.get("attr")
        today = datetime.now(UTC).date()
        filtered: list[dict[str, Any]] = []
        for r in rows:
            v = r.get(attr) if attr else None
            dv = _to_date_val(v)
            if kind == "null_or_after_today":
                keep = v is None or (dv is not None and (dv >= today if filter_spec.get("inclusive") else dv > today))
            elif kind == "on_or_before_today":
                keep = dv is not None and (dv <= today if filter_spec.get("inclusive") else dv < today)
            elif kind == "is_null":
                keep = v is None or str(v).strip() == ""
            elif kind == "is_not_null":
                keep = v is not None and str(v).strip() != ""
            else:
                keep = True
            if keep:
                filtered.append(r)
        rows = filtered
    return rows


_CHART_PALETTE: tuple[str, ...] = (
    "#4472C4",
    "#ED7D31",
    "#A5A5A5",
    "#FFC000",
    "#5B9BD5",
    "#70AD47",
    "#264478",
    "#9E480E",
    "#636363",
    "#997300",
    "#255E91",
    "#43682B",
)


def _build_report_chart_svg(
    chart_spec: dict[str, Any],
    raw_rows: list[dict[str, Any]],
    col_lkp_maps: dict[str, dict[str, str]],
) -> str | None:
    """Render a zero-dependency print-safe inline SVG chart from Access ModernChart IR (FIND-077)."""
    axis_attr = str(chart_spec.get("axis_attr") or "").strip()
    val_attr = str(chart_spec.get("value_attr") or "").strip()
    if not axis_attr or not val_attr or not raw_rows:
        return None
    lmap = col_lkp_maps.get(axis_attr, {})
    totals: dict[str, Decimal] = {}
    for r in raw_rows:
        rv = r.get(axis_attr)
        lbl = lmap.get(str(rv), str(rv)) if rv is not None else "(Unspecified)"
        lbl = lbl.strip() or "(Unspecified)"
        dv = _to_decimal(r.get(val_attr))
        if dv is None:
            continue
        totals[lbl] = totals.get(lbl, Decimal(0)) + dv
    items = [(k, v) for k, v in sorted(totals.items(), key=lambda kv: kv[0].lower()) if v > 0]
    if not items:
        return None

    ctype = str(chart_spec.get("chart_type") or "column").lower()
    title = html.escape(str(chart_spec.get("title") or "").strip())
    fmt = chart_spec.get("format")

    if ctype in ("pie", "doughnut"):
        if len(items) > 12:
            top = sorted(items, key=lambda kv: kv[1], reverse=True)
            other_sum = sum((v for _, v in top[11:]), Decimal(0))
            items = sorted(top[:11], key=lambda kv: kv[0].lower()) + [("Other", other_sum)]
        grand = float(sum((v for _, v in items), Decimal(0)))
        if grand <= 0:
            return None
        cols_per_row = min(4, max(1, len(items)))
        legend_rows = (len(items) + cols_per_row - 1) // cols_per_row
        title_y = 22 if title else 6
        legend_y0 = (title_y + 18) if title else 14
        row_h = 18
        legend_h = legend_rows * row_h
        radius = 88.0
        cx = 320.0
        cy = float(legend_y0 + legend_h + 16) + radius
        svg_h = int(cy + radius + 16)
        parts: list[str] = [
            (
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 {svg_h}" '
                f'role="img" aria-label="{title or "Report Chart"}" '
                f'style="width:100%;max-width:640px;height:auto;display:block;margin:0 auto;">'
            )
        ]
        if title:
            parts.append(
                f'<text x="320" y="{title_y}" text-anchor="middle" '
                f'font-family="Calibri,system-ui,Arial,sans-serif" font-size="14" '
                f'font-weight="600" fill="#595959">{title}</text>'
            )
        col_w = 560.0 / float(cols_per_row)
        for idx, (lbl, _val) in enumerate(items):
            col_c = _CHART_PALETTE[idx % len(_CHART_PALETTE)]
            row_i = idx // cols_per_row
            col_i = idx % cols_per_row
            lx = 48.0 + col_i * col_w
            ly = float(legend_y0 + row_i * row_h)
            short_lbl = html.escape(lbl if len(lbl) <= 20 else lbl[:19] + "…")
            parts.append(
                f'<rect x="{lx:.1f}" y="{ly - 8:.1f}" width="9" height="9" fill="{col_c}"/>'
                f'<text x="{lx + 14:.1f}" y="{ly:.1f}" font-family="Calibri,system-ui,Arial,sans-serif" '
                f'font-size="10.5" fill="#595959">{short_lbl}</text>'
            )
        if len(items) == 1:
            col_c = _CHART_PALETTE[0]
            tip = html.escape(f"{items[0][0]}: {_format_report_value(items[0][1], fmt)}")
            parts.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius:.1f}" '
                f'fill="{col_c}" stroke="#ffffff" stroke-width="1"><title>{tip}</title></circle>'
            )
        else:
            angle = -math.pi / 2.0
            for idx, (lbl, val) in enumerate(items):
                col_c = _CHART_PALETTE[idx % len(_CHART_PALETTE)]
                sweep = (float(val) / grand) * 2.0 * math.pi
                end_a = angle + sweep
                x1 = cx + radius * math.cos(angle)
                y1 = cy + radius * math.sin(angle)
                x2 = cx + radius * math.cos(end_a)
                y2 = cy + radius * math.sin(end_a)
                large_arc = 1 if sweep > math.pi else 0
                pct = (float(val) / grand) * 100.0
                tip = html.escape(f"{lbl}: {_format_report_value(val, fmt)} ({pct:.1f}%)")
                parts.append(
                    f'<path d="M {cx:.2f} {cy:.2f} L {x1:.2f} {y1:.2f} '
                    f'A {radius:.2f} {radius:.2f} 0 {large_arc} 1 {x2:.2f} {y2:.2f} Z" '
                    f'fill="{col_c}" stroke="#ffffff" stroke-width="1"><title>{tip}</title></path>'
                )
                angle = end_a
        if ctype == "doughnut":
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="44" fill="#ffffff"/>')
        parts.append("</svg>")
        return "".join(parts)

    # Bar / Column / Line fallback: clean horizontal bar chart
    top_items = sorted(items, key=lambda kv: kv[1], reverse=True)[:12]
    max_v = float(max(v for _, v in top_items))
    if max_v <= 0:
        return None
    bar_h = 22
    top_pad = 32 if title else 12
    svg_h = top_pad + len(top_items) * bar_h + 12
    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 {svg_h}" '
            f'role="img" aria-label="{title or "Report Chart"}" '
            f'style="width:100%;max-width:640px;height:auto;display:block;margin:0 auto;">'
        )
    ]
    if title:
        parts.append(
            f'<text x="320" y="20" text-anchor="middle" font-family="Calibri,system-ui,Arial,sans-serif" '
            f'font-size="14" font-weight="600" fill="#595959">{title}</text>'
        )
    for idx, (lbl, val) in enumerate(top_items):
        y = top_pad + idx * bar_h
        bw = max(2.0, (float(val) / max_v) * 350.0)
        short_lbl = html.escape(lbl if len(lbl) <= 22 else lbl[:21] + "…")
        val_txt = html.escape(_format_report_value(val, fmt))
        col_c = _CHART_PALETTE[idx % len(_CHART_PALETTE)]
        parts.append(
            f'<text x="155" y="{y + 13}" text-anchor="end" font-family="Calibri,system-ui,Arial,sans-serif" '
            f'font-size="10.5" fill="#475569">{short_lbl}</text>'
            f'<rect x="165" y="{y + 2}" width="{bw:.1f}" height="14" rx="2" fill="{col_c}"/>'
            f'<text x="{172 + bw:.1f}" y="{y + 13}" font-family="Calibri,system-ui,Arial,sans-serif" '
            f'font-size="10.5" fill="#334155">{val_txt}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)


def _resolve_report_subtitle(
    raw_subtitle: str | None,
    query_params: dict[str, Any] | None,
) -> str | None:
    if not raw_subtitle:
        return None
    qp = query_params or {}
    sd = str(qp.get("start_date") or qp.get("txtStartDate") or "").strip()
    ed = str(qp.get("end_date") or qp.get("txtEndDate") or "").strip()
    if sd and ed and re.search(r"(?i)between\s+\S+\s+and\s+\S+", raw_subtitle):
        return re.sub(r"(?i)between\s+\S+\s+and\s+\S+", f"between {sd} and {ed}", raw_subtitle)
    if re.search(r"(?i)between\s+\d+[./-]\d+[./-]\d+\s+and\s+\d+[./-]\d+[./-]\d+", raw_subtitle):
        return None
    return raw_subtitle


def _eval_aggregate_list(rows: list[dict[str, Any]], aggs: list[dict[str, Any]]) -> tuple[dict[str, str], str]:
    out: dict[str, str] = {}
    lbl = "Subtotal"
    for agg in aggs:
        align_attr = agg.get("align_attr")
        if not align_attr:
            continue
        lbl = agg.get("label") or lbl
        kind = agg.get("kind")
        src = agg.get("source_attr")
        fmt = agg.get("format")
        dp = agg.get("decimal_places")
        if kind == "count":
            cnt = len(rows) if not src else sum(1 for r in rows if r.get(src) is not None and str(r.get(src)).strip() != "")
            out[align_attr] = str(cnt)
        else:
            vals = [d for r in rows if src and (d := _to_decimal(r.get(src))) is not None]
            if kind == "sum":
                res = sum(vals, Decimal(0))
                out[align_attr] = _format_report_value(res, fmt, decimal_places=dp)
            elif kind == "avg" and vals:
                res = sum(vals, Decimal(0)) / Decimal(len(vals))
                out[align_attr] = _format_report_value(res, fmt, decimal_places=dp)
            elif kind == "min" and vals:
                out[align_attr] = _format_report_value(min(vals), fmt, decimal_places=dp)
            elif kind == "max" and vals:
                out[align_attr] = _format_report_value(max(vals), fmt, decimal_places=dp)
    return out, lbl


def build_report_context(
    db: Session,
    report_slug: str,
    query_params: dict[str, Any] | None = None,
) -> ReportContext:
    meta = REPORT_META[report_slug]
    cols: list[dict[str, Any]] = list(meta.get("columns", []))
    break_levels: list[dict[str, Any]] = list(meta.get("break_levels", []))

    raw_rows = _load_source_rows(
        db,
        query_slug=meta.get("resolved_query_slug"),
        table_slug=meta.get("resolved_table_slug"),
        filter_spec=meta.get("filter_spec"),
        query_params=query_params,
    )

    # Resolve ComboBox lookups once per source so IDs render as human-readable names
    lkp_cache: dict[tuple[str | None, str | None, str, str], dict[str, str]] = {}

    def _get_lkp_map(lkp: dict[str, Any]) -> dict[str, str]:
        key = (lkp.get("source_query_slug"), lkp.get("source_table_slug"), str(lkp["key_attr"]), str(lkp["display_attr"]))
        if key not in lkp_cache:
            lrows = _load_source_rows(db, query_slug=key[0], table_slug=key[1])
            lkp_cache[key] = {
                str(lr[key[2]]): str(lr[key[3]])
                for lr in lrows
                if lr.get(key[2]) is not None and lr.get(key[3]) is not None
            }
        return lkp_cache[key]

    col_lkp_maps: dict[str, dict[str, str]] = {
        c["attr_name"]: _get_lkp_map(c["lookup"]) for c in cols if c.get("lookup")
    }
    bl_lkp_maps: dict[str, dict[str, str]] = {
        bl["attr_name"]: _get_lkp_map(bl["lookup"]) for bl in break_levels if bl.get("lookup") and bl.get("attr_name")
    }

    # Attach resolved lookup labels for sorting & grouping
    for r in raw_rows:
        for attr, lmap in bl_lkp_maps.items():
            rv = r.get(attr)
            if rv is not None:
                r[f"{attr}__group_disp"] = lmap.get(str(rv), str(rv))

    # Sort deterministically by break_levels (stable multi-key)
    for bl in reversed(break_levels):
        ba = bl.get("attr_name")
        if ba:
            use_key = f"{ba}__group_disp" if ba in bl_lkp_maps else ba
            raw_rows.sort(
                key=lambda r, attr=use_key: (r.get(attr) is None, str(r.get(attr) or "").lower()),  # type: ignore[misc]
                reverse=bool(bl.get("sort_desc")),
            )

    primary_group = next((bl for bl in break_levels if bl.get("group_header") and bl.get("attr_name")), None)
    group_prefix_mode = bool(primary_group and primary_group.get("prefix_upper"))
    grouped: OrderedDict[str, list[dict[str, Any]]] = OrderedDict()
    if primary_group:
        gattr = primary_group["attr_name"]
        interval = max(1, int(primary_group.get("group_interval") or 1))
        for r in raw_rows:
            raw_g = r.get(f"{gattr}__group_disp") if gattr in bl_lkp_maps else r.get(gattr)
            s_g = "" if raw_g is None else str(raw_g).strip()
            if group_prefix_mode:
                gval = s_g[:interval].upper() if s_g else "#"
            else:
                gval = s_g if s_g else "(Unspecified)"
            grouped.setdefault(gval, []).append(r)
    else:
        grouped["All Records"] = raw_rows

    grp_aggs: list[dict[str, Any]] = list(meta.get("group_aggregates") or [])
    rpt_aggs: list[dict[str, Any]] = list(meta.get("report_aggregates") or [])
    numeric_attrs = [c["attr_name"] for c in cols if c.get("py_type") == "Decimal"]
    running_all: dict[str, Decimal] = {a: Decimal(0) for a in numeric_attrs}
    bands: list[ReportBand] = []

    for gkey, grows in grouped.items():
        running_group: dict[str, Decimal] = {a: Decimal(0) for a in numeric_attrs}
        prev_vals: dict[str, Any] = {}
        enriched_rows: list[dict[str, Any]] = []
        for r in grows:
            er = dict(r)
            disp: dict[str, str] = {}
            for a in numeric_attrs:
                d = _to_decimal(r.get(a))
                if d is not None:
                    running_group[a] += d
                    running_all[a] += d
            for c in cols:
                attr = c["attr_name"]
                raw_v = r.get(attr)
                if attr in col_lkp_maps and raw_v is not None:
                    shown_v: Any = col_lkp_maps[attr].get(str(raw_v), str(raw_v))
                else:
                    shown_v = raw_v
                if c.get("running_sum") == "over_group" and attr in running_group:
                    er[f"{attr}__running"] = running_group[attr]
                    shown_v = running_group[attr]
                elif c.get("running_sum") == "over_all" and attr in running_all:
                    er[f"{attr}__running"] = running_all[attr]
                    shown_v = running_all[attr]
                show_flag = True
                if c.get("hide_duplicates"):
                    show_flag = raw_v != prev_vals.get(attr)
                    prev_vals[attr] = raw_v
                er[f"{attr}__show"] = show_flag
                disp[attr] = _format_report_value(shown_v, c.get("format"), decimal_places=c.get("decimal_places")) if show_flag else ""
            er["__disp"] = disp
            enriched_rows.append(er)

        subtotals, sub_lbl = _eval_aggregate_list(grows, grp_aggs) if grp_aggs else ({}, "Subtotal")
        bands.append(ReportBand(group_key=gkey, rows=enriched_rows, subtotals=subtotals, subtotal_label=sub_lbl))

    grand_totals, grand_lbl = _eval_aggregate_list(raw_rows, rpt_aggs) if rpt_aggs else ({}, "Grand Total")
    chart_svgs = [
        svg
        for cspec in (meta.get("charts") or [])
        if (svg := _build_report_chart_svg(cspec, raw_rows, col_lkp_maps)) is not None
    ]
    resolved_subtitle = _resolve_report_subtitle(meta.get("header_subtitle"), query_params)

    return ReportContext(
        slug=report_slug,
        title=meta.get("label") or report_slug,
        generated_at_utc=datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        is_banded=bool(primary_group),
        group_by_label=(primary_group.get("label") or primary_group.get("control_source")) if primary_group else None,
        columns=cols,
        bands=bands,
        grand_totals=grand_totals,
        total_rows=len(raw_rows),
        layout_mode=str(meta.get("layout_mode") or "tabular"),
        page_orientation=str(meta.get("page_orientation") or "portrait"),
        page_setup=dict(meta.get("page_setup") or {}),
        group_prefix_mode=group_prefix_mode,
        grand_total_label=grand_lbl,
        header_logo_uri=meta.get("header_logo_uri"),
        header_title=meta.get("header_title"),
        header_subtitle=resolved_subtitle,
        show_group_header=bool(meta.get("show_group_header", True)),
        chart_svgs=chart_svgs,
    )


def render_weasyprint_pdf(
    html_content: str,
    *,
    allowed_roots: Sequence[Path] | None = None,
) -> bytes:
    """Render HTML/CSS @page markup to PDF bytes using WeasyPrint 70.x with SSRF/LFI protection."""
    roots = list(allowed_roots) if allowed_roots is not None else [_PRINT_TEMPLATES_DIR, _UI_SHELL_STATIC_DIR]
    fetcher = SafeStaticURLFetcher(allowed_roots=roots)
    doc = HTML(string=html_content, url_fetcher=fetcher)
    pdf_bytes = doc.write_pdf()
    if pdf_bytes is None:
        raise RuntimeError("WeasyPrint returned empty PDF payload.")
    return bytes(pdf_bytes)


def render_report_pdf_bytes(
    db: Session,
    report_slug: str,
    *,
    app_title: str = "Northwind Starter Antigravity",
    query_params: dict[str, Any] | None = None,
) -> bytes:
    """Render any generated report via WeasyPrint 70.x using shared ui_shell/static/factory-print.css."""
    rctx = build_report_context(db, report_slug, query_params=query_params)
    tpl = _PRINT_JINJA.get_template(f"{report_slug}.html")
    raw_html = tpl.render(report=rctx, app_title=app_title)
    css_uri = (_UI_SHELL_STATIC_DIR / "factory-print.css").as_uri()
    pdf_html = raw_html.replace('href="/static/ui-shell/factory-print.css"', f'href="{css_uri}"')
    return render_weasyprint_pdf(pdf_html, allowed_roots=[_PRINT_TEMPLATES_DIR, _UI_SHELL_STATIC_DIR])


def export_report_xlsx(ctx: ReportContext) -> bytes:
    import openpyxl
    from openpyxl.styles import Font, PatternFill

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = ctx.title[:31]
    ws.append([c["label"] for c in ctx.columns])
    hdr_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = hdr_fill

    for band in ctx.bands:
        if ctx.is_banded and ctx.show_group_header:
            banner = band.group_key if ctx.group_prefix_mode else f"{ctx.group_by_label}: {band.group_key}"
            ws.append([banner])
            ws[ws.max_row][0].font = Font(bold=True)
        for r in band.rows:
            disp = r.get("__disp") or {}
            ws.append([disp.get(c["attr_name"], "") for c in ctx.columns])
        if ctx.is_banded and band.subtotals:
            sub_row = [
                band.subtotal_label if idx == 0 else band.subtotals.get(c["attr_name"], "")
                for idx, c in enumerate(ctx.columns)
            ]
            ws.append(sub_row)
            for cell in ws[ws.max_row]:
                cell.font = Font(bold=True)
    if ctx.grand_totals:
        gt_row = [
            ctx.grand_total_label if idx == 0 else ctx.grand_totals.get(c["attr_name"], "")
            for idx, c in enumerate(ctx.columns)
        ]
        ws.append(gt_row)
        for cell in ws[ws.max_row]:
            cell.font = Font(bold=True)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
