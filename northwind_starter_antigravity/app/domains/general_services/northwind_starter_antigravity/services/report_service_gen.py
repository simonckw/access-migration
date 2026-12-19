# AUTO-GENERATED FROM APP_IR.json by scripts/generate_from_ir.py — DO NOT HAND-EDIT.

"""Deterministic ReportContext (query-backed, lookup-resolved, banded/card, aggregates), WeasyPrint PDF & openpyxl exporter (SPEC-05 / FIND-045)."""

from __future__ import annotations

import io
import re
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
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
                 'pdf_track': 'weasyprint',
                 'break_levels': [],
                 'columns': [{'control_source': 'ProductCode',
                              'attr_name': 'product_code',
                              'label': '#',
                              'py_type': 'str',
                              'format': None,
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
                                                 'format': 'currency'}],
                           'report_aggregates': [{'kind': 'sum',
                                                  'source_attr': 'order_total',
                                                  'align_attr': 'order_total',
                                                  'label': 'Subtotal',
                                                  'format': 'currency'}],
                           'min_role': 'viewer',
                           'source_file': 'reports/rptSalesByEmployee.report'},
 'rpt_sales_by_product': {'legacy_name': 'rptSalesByProduct',
                          'slug': 'rpt_sales_by_product',
                          'label': 'Monthly Sales By Product',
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
                                                'format': 'currency'}],
                          'report_aggregates': [{'kind': 'sum',
                                                 'source_attr': 'order_total',
                                                 'align_attr': 'order_total',
                                                 'label': 'Subtotal',
                                                 'format': 'currency'}],
                          'min_role': 'viewer',
                          'source_file': 'reports/rptSalesByProduct.report'},
 'rpt_sales_by_product_quarterly': {'legacy_name': 'rptSalesByProductQuarterly',
                                    'slug': 'rpt_sales_by_product_quarterly',
                                    'label': 'Quarterly Sales By Product',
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
                                                          'format': 'currency'}],
                                    'report_aggregates': [{'kind': 'sum',
                                                           'source_attr': 'order_total',
                                                           'align_attr': 'order_total',
                                                           'label': 'Subtotal',
                                                           'format': 'currency'}],
                                    'min_role': 'viewer',
                                    'source_file': 'reports/rptSalesByProductQuarterly.report'},
 'rpt_employee_email_list': {'legacy_name': 'rpt_Employee_Email_List',
                             'slug': 'rpt_employee_email_list',
                             'label': 'Northwoind Employee Email List',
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
                                                    'label': 'Total',
                                                    'format': None}],
                             'min_role': 'viewer',
                             'source_file': 'reports/rpt_Employee_Email_List.report'},
 'rpt_employee_phone_list': {'legacy_name': 'rpt_Employee_Phone_List',
                             'slug': 'rpt_employee_phone_list',
                             'label': 'Northwoind Employee Phone List',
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
                                                    'label': 'Total',
                                                    'format': None}],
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


def _format_report_value(val: Any, fmt: str | None) -> str:
    if val is None:
        return ""
    if fmt == "currency":
        d = _to_decimal(val)
        if d is not None:
            return f"(${abs(d):,.2f})" if d < 0 else f"${d:,.2f}"
    if fmt == "percent":
        d = _to_decimal(val)
        if d is not None:
            return f"{d * Decimal(100):.1f}%"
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
        if kind == "count":
            cnt = len(rows) if not src else sum(1 for r in rows if r.get(src) is not None and str(r.get(src)).strip() != "")
            out[align_attr] = str(cnt)
        else:
            vals = [d for r in rows if src and (d := _to_decimal(r.get(src))) is not None]
            if kind == "sum":
                res = sum(vals, Decimal(0))
                out[align_attr] = _format_report_value(res, fmt)
            elif kind == "avg" and vals:
                res = sum(vals, Decimal(0)) / Decimal(len(vals))
                out[align_attr] = _format_report_value(res, fmt)
            elif kind == "min" and vals:
                out[align_attr] = _format_report_value(min(vals), fmt)
            elif kind == "max" and vals:
                out[align_attr] = _format_report_value(max(vals), fmt)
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
                disp[attr] = _format_report_value(shown_v, c.get("format")) if show_flag else ""
            er["__disp"] = disp
            enriched_rows.append(er)

        subtotals, sub_lbl = _eval_aggregate_list(grows, grp_aggs) if grp_aggs else ({}, "Subtotal")
        bands.append(ReportBand(group_key=gkey, rows=enriched_rows, subtotals=subtotals, subtotal_label=sub_lbl))

    grand_totals, grand_lbl = _eval_aggregate_list(raw_rows, rpt_aggs) if rpt_aggs else ({}, "Total")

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
        if ctx.is_banded:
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
