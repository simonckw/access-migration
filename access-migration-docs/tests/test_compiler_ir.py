"""Unit tests for scripts.compiler.ir (naming, Jet->Oracle types, QBE SQL, reports, where-used)."""

from __future__ import annotations

import sys
from pathlib import Path

DOCS_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = DOCS_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

from compiler.ir.access_tree import parse_access_tree
from compiler.ir.builder import build_ir, emit_schema_mapping
from compiler.ir.naming import map_jet_type, to_oracle_ident, to_pascal_case, to_slug
from compiler.ir.queries import _parse_query_design_ir


def test_naming_helpers() -> None:
    assert to_slug("Order Details") == "order_details"
    assert to_slug("123-Items") == "obj_123_items"
    assert to_pascal_case("order_details") == "OrderDetails"
    assert to_oracle_ident("Customer Name") == "CUSTOMER_NAME"
    assert len(to_oracle_ident("A" * 160)) <= 128


def test_jet_to_oracle_type_mapping() -> None:
    auto = map_jet_type("autonumber", max_length=None, not_null=True, target_col="ID")
    assert auto["is_identity"] is True
    assert auto["py_type"] == "int"
    assert "IDENTITY" in auto["oracle_type"]

    money = map_jet_type("currency", max_length=None, not_null=False, target_col="PRICE")
    assert money["py_type"] == "Decimal"
    assert money["oracle_type"] == "NUMBER(19,4)"

    flag = map_jet_type("yesno", max_length=None, not_null=False, target_col="IS_ACTIVE")
    assert flag["boolean_neg1_to_1"] is True
    assert "NUMBER(1)" in flag["oracle_type"]

    memo = map_jet_type("memo", max_length=None, not_null=False, target_col="NOTES")
    assert memo["oracle_type"] == "CLOB"


def test_access_tree_and_qbe_sql_parser() -> None:
    tree = parse_access_tree(
        'Version =20\nBegin Form\n    Caption ="Sample Form"\n    Begin TextBox\n        Name ="txtName"\n    End\nEnd\n'
    )
    assert tree["children"][0]["type"] == "Form"
    assert tree["children"][0]["props"]["Caption"] == "Sample Form"

    qbe = _parse_query_design_ir(
        "SELECT c.CustomerID, c.CustomerName, SUM(o.Amount) AS TotalAmt "
        "FROM Customers AS c INNER JOIN Orders AS o ON c.CustomerID = o.CustomerID "
        "WHERE o.Amount > 0 GROUP BY c.CustomerID, c.CustomerName ORDER BY c.CustomerName DESC;",
        [{"legacy_name": "Customers", "slug": "customers"}, {"legacy_name": "Orders", "slug": "orders"}],
        [],
        is_action=False,
        is_crosstab=False,
    )
    assert len(qbe["sources"]) == 2
    assert len(qbe["joins"]) == 1
    assert qbe["joins"][0]["join_type"] == "INNER"
    assert any(c["field"] == "TotalAmt" for c in qbe["columns"])

    # FIND-081: Nested MS Access parenthesized multi-table JOINs preserve exact endpoints and single ON clauses
    nested_sql = (
        "SELECT o.OrderID, c.CustomerName, s.StatusName, t.OrderTotal "
        "FROM (OrderStatus INNER JOIN (Customers INNER JOIN (qryStaff INNER JOIN Orders "
        "ON qryStaff.StaffID = Orders.StaffID) ON Customers.CustomerID = Orders.CustomerID) "
        "ON OrderStatus.StatusID = Orders.StatusID) LEFT JOIN qryTotals ON Orders.OrderID = qryTotals.OrderID;"
    )
    qbe_nested = _parse_query_design_ir(
        nested_sql,
        [
            {"legacy_name": "OrderStatus", "slug": "order_status"},
            {"legacy_name": "Customers", "slug": "customers"},
            {"legacy_name": "Orders", "slug": "orders"},
        ],
        ["qryStaff", "qryTotals"],
        is_action=False,
        is_crosstab=False,
    )
    assert len(qbe_nested["joins"]) == 4
    pairs = {(j["left_source"], j["right_source"], j["join_type"]) for j in qbe_nested["joins"]}
    assert ("qryStaff", "Orders", "INNER") in pairs
    assert ("Customers", "Orders", "INNER") in pairs
    assert ("OrderStatus", "Orders", "INNER") in pairs
    assert ("Orders", "qryTotals", "LEFT") in pairs
    for j in qbe_nested["joins"]:
        assert j["on_expr"].upper().count(" ON ") == 0


def test_build_ir_reports_modern_chart_decimal_places_and_where_used(tmp_path: Path) -> None:
    exports = tmp_path / "legacy_exports"
    (exports / "tbldefs").mkdir(parents=True)
    (exports / "queries").mkdir()
    (exports / "reports").mkdir()

    (exports / "tbldefs" / "Widgets.sql").write_text(
        "CREATE TABLE [Widgets] (\n"
        "  [WidgetID] AUTOINCREMENT CONSTRAINT [PrimaryKey] PRIMARY KEY,\n"
        "  [WidgetName] VARCHAR (80) NOT NULL,\n"
        "  [UnitPrice] CURRENCY\n"
        ");\n",
        encoding="utf-8",
    )
    (exports / "queries" / "qryWidgetSales.sql").write_text(
        "SELECT Widgets.WidgetID, Widgets.WidgetName, Widgets.UnitPrice FROM Widgets ORDER BY Widgets.WidgetName;\n",
        encoding="utf-8",
    )
    (exports / "reports" / "rptWidgetSales.report").write_text(
        "Version =20\n"
        "Begin Report\n"
        '    Caption ="Widget Sales"\n'
        '    RecordSource ="qryWidgetSales"\n'
        "    Begin FormHeader\n"
        "        Height =1200\n"
        "        Begin Label\n"
        '            Name ="lblTitle"\n'
        '            Caption ="Widget Sales Summary"\n'
        "            FontSize =18\n"
        "        End\n"
        "        Begin ModernChart\n"
        '            Name ="Chart0"\n'
        "            ChartType =9\n"
        '            RowSource ="SELECT WidgetName, UnitPrice FROM qryWidgetSales"\n'
        '            ChartAxis ="[WidgetName]"\n'
        '            ChartValues ="[UnitPrice]"\n'
        "            Width =4320\n"
        "            Height =2880\n"
        "        End\n"
        "    End\n"
        "    Begin Section\n"
        "        Height =360\n"
        "        Begin TextBox\n"
        '            Name ="txtWidgetName"\n'
        '            ControlSource ="WidgetName"\n'
        "            Left =0\n"
        "        End\n"
        "        Begin TextBox\n"
        '            Name ="txtUnitPrice"\n'
        '            ControlSource ="UnitPrice"\n'
        '            Format ="Currency"\n'
        "            DecimalPlaces =0\n"
        "            Left =2400\n"
        "        End\n"
        "    End\n"
        "End\n",
        encoding="utf-8",
    )

    ir = build_ir(
        exports_dir=exports,
        domain="general_services",
        app_slug="sample_widget_db",
        tenant="ob_tenant_01",
        exclude_attachments=True,
        overrides={},
    )
    mapping = emit_schema_mapping(ir)
    assert len(ir["tables"]) == 1
    assert mapping["oceanbase_schema"] == "ACCESS_SAMPLE_WIDGET_DB"

    rep = ir["objects"]["reports"][0]
    assert rep["header_title"] == "Widget Sales Summary"
    assert len(rep["charts"]) == 1
    assert rep["charts"][0]["chart_type"] == "pie"

    price_col = next(c for c in rep["columns"] if c["attr_name"] == "unit_price")
    assert price_col["format"] == "currency"
    assert price_col["decimal_places"] == 0

    where_used = ir["where_used"]
    assert "widgets" in where_used["tables"]
    assert any(ref["slug"] == "qry_widget_sales" for ref in where_used["tables"]["widgets"])
    assert "qry_widget_sales" in where_used["queries"]
    assert any(ref["slug"] == "rpt_widget_sales" for ref in where_used["queries"]["qry_widget_sales"])
