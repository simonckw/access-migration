# AUTO-GENERATED FROM APP_IR.json by scripts/generate_from_ir.py — DO NOT HAND-EDIT.

"""Automated Phase 2 Contract Tests verifying generated forms, queries, reports, macros & UI_MACRO_NOTES."""

from __future__ import annotations

import os
from collections.abc import Generator
from pathlib import Path
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.domains.general_services.northwind_starter_antigravity import (
    models_gen,
    router_gen,
)

MOUNT_PREFIX = "/apps/general_services/northwind_starter_antigravity"
FORM_SLUGS: list[dict[str, Any]] = [{'slug': 'design',
  'resolved_table_slug': None,
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': True,
  'has_tabs': True},
 {'slug': 'frm_about',
  'resolved_table_slug': 'welcome',
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': False,
  'has_tabs': False},
 {'slug': 'frm_admin',
  'resolved_table_slug': None,
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': False,
  'has_tabs': False},
 {'slug': 'frm_credentials',
  'resolved_table_slug': 'employees',
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': False,
  'has_tabs': False},
 {'slug': 'frm_customer_detail',
  'resolved_table_slug': 'customers',
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': True,
  'has_tabs': False},
 {'slug': 'frm_customer_list',
  'resolved_table_slug': 'customers',
  'layout_mode': 'canvas',
  'default_view': 5,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': True,
  'has_tabs': False},
 {'slug': 'frm_employee_detail',
  'resolved_table_slug': 'employees',
  'layout_mode': 'canvas',
  'default_view': 5,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': True,
  'has_tabs': False},
 {'slug': 'frm_hidden',
  'resolved_table_slug': None,
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': True,
  'has_tabs': False},
 {'slug': 'frm_login',
  'resolved_table_slug': None,
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': False,
  'has_tabs': False},
 {'slug': 'frm_main_menu',
  'resolved_table_slug': None,
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': False,
  'has_tabs': False},
 {'slug': 'frm_northwind_features',
  'resolved_table_slug': 'northwind_features',
  'layout_mode': 'canvas',
  'default_view': 5,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': False,
  'has_tabs': False},
 {'slug': 'frm_order_details',
  'resolved_table_slug': 'orders',
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': True,
  'has_tabs': False},
 {'slug': 'frm_product_detail',
  'resolved_table_slug': 'products',
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': True,
  'has_tabs': False},
 {'slug': 'frm_startup',
  'resolved_table_slug': None,
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': False,
  'has_tabs': False},
 {'slug': 'frm_welcome',
  'resolved_table_slug': 'welcome',
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': False,
  'has_tabs': False},
 {'slug': 'sfrm_admin_delete_test_data',
  'resolved_table_slug': None,
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': False,
  'has_tabs': False},
 {'slug': 'sfrm_admin_internet_orders',
  'resolved_table_slug': 'system_settings',
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': False,
  'has_tabs': False},
 {'slug': 'sfrm_admin_reset_dates',
  'resolved_table_slug': None,
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': False,
  'has_tabs': False},
 {'slug': 'sfrm_admin_system_settings',
  'resolved_table_slug': 'system_settings',
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': True,
  'navigation_buttons': True,
  'has_tabs': False},
 {'slug': 'sfrm_customer_detail_order_list',
  'resolved_table_slug': 'order_status',
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': True,
  'navigation_buttons': True,
  'has_tabs': False},
 {'slug': 'sfrm_customer_detail_product_list',
  'resolved_table_slug': None,
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': True,
  'navigation_buttons': True,
  'has_tabs': False},
 {'slug': 'sfrm_employee_detail_order_list',
  'resolved_table_slug': 'order_status',
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': True,
  'navigation_buttons': True,
  'has_tabs': False},
 {'slug': 'sfrm_main_menu_learn',
  'resolved_table_slug': None,
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': True,
  'has_tabs': False},
 {'slug': 'sfrm_main_menu_order_list',
  'resolved_table_slug': 'order_status',
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': True,
  'navigation_buttons': True,
  'has_tabs': False},
 {'slug': 'sfrm_main_menu_product_list',
  'resolved_table_slug': 'products',
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': True,
  'navigation_buttons': True,
  'has_tabs': False},
 {'slug': 'sfrm_main_menu_reports',
  'resolved_table_slug': None,
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': False,
  'navigation_buttons': False,
  'has_tabs': False},
 {'slug': 'sfrm_order_details',
  'resolved_table_slug': 'order_details',
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': True,
  'navigation_buttons': True,
  'has_tabs': False},
 {'slug': 'sfrm_orders_by_customer',
  'resolved_table_slug': 'order_status',
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': True,
  'navigation_buttons': True,
  'has_tabs': False},
 {'slug': 'sfrm_orders_most_recent',
  'resolved_table_slug': None,
  'layout_mode': 'canvas',
  'default_view': 0,
  'detail_pane_hidden': False,
  'is_continuous': True,
  'navigation_buttons': True,
  'has_tabs': False},
 {'slug': 'sfrm_product_detail_order_list',
  'resolved_table_slug': None,
  'layout_mode': 'canvas',
  'default_view': 2,
  'detail_pane_hidden': False,
  'is_continuous': True,
  'navigation_buttons': True,
  'has_tabs': False}]
QUERY_SLUGS: list[str] = ['qry_active_customers',
 'qry_customer_list',
 'qry_customer_product_summary',
 'qry_distinct_products_this_week',
 'qry_employee_details',
 'qry_employee_list',
 'qry_employee_login',
 'qry_invoice',
 'qry_order',
 'qry_order_details',
 'qry_order_total',
 'qry_orders',
 'qry_orders_most_recent_customer',
 'qry_orders_most_recent_employee',
 'qry_orders_most_recent_modified_on',
 'qry_orders_most_recent_order_date',
 'qry_product_detail',
 'qry_product_orders',
 'qry_products',
 'qry_sales_sales_rep',
 'qry_sales_ytd',
 'qry_system_settings',
 'qrycbo_customers',
 'qrycbo_employees',
 'qrycbo_order_status',
 'qrycbo_products',
 'qryrpt_employee_email_list',
 'qryrpt_employee_phone_list',
 'qryrpt_sales_by_employee',
 'qryrpt_sales_by_product']
REPORT_SLUGS: list[str] = ['design',
 'rpt_invoice',
 'rpt_sales_by_employee',
 'rpt_sales_by_product',
 'rpt_sales_by_product_quarterly',
 'rpt_employee_email_list',
 'rpt_employee_phone_list']
MACRO_SLUGS: list[str] = ['mac_filter_orders', 'mac_main_menu_update_subs', 'mac_order_details_set_color']


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    os.environ["APP_ENV"] = "test"
    os.environ["AUTH_MODE"] = "dev_bypass"

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {models_gen.SCHEMA_NAME: None}},
    )
    models_gen.Base.metadata.create_all(bind=engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    app = FastAPI()
    app.include_router(router_gen.router)

    def _override_db() -> Generator[Session, None, None]:
        db = SessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[router_gen.get_db] = _override_db
    yield TestClient(app)


@pytest.mark.parametrize("finfo", FORM_SLUGS, ids=[f["slug"] for f in FORM_SLUGS])
def test_generated_form_views(client: TestClient, finfo: dict[str, Any]) -> None:
    resp = client.get(f"{MOUNT_PREFIX}/forms/{finfo['slug']}")
    assert resp.status_code == 200
    html = resp.text
    assert 'data-theme="light"' in html
    assert "factory-theme.css" in html
    assert "Table Grid" not in html
    if not finfo.get("navigation_buttons", True):
        assert "mig-record-nav" not in html
    # High-fidelity original MS Access form layout assertions (FIND-030 / FIND-031 / FIND-036 / FIND-038)
    fslug = finfo["slug"]
    if finfo.get("is_continuous") or (finfo["default_view"] in (1, 2) and finfo["resolved_table_slug"]):
        assert 'layout: "fitDataFill"' in html
        assert f'id="grid-form-{fslug}" class="tabulator"' in html
    elif finfo["default_view"] == 5 and finfo["resolved_table_slug"]:
        if finfo.get("detail_pane_hidden"):
            assert "mig-split-pane-form" not in html
        else:
            assert "mig-split-form" in html
        assert 'layout: "fitDataFill"' in html
        assert f'id="grid-form-{fslug}" class="tabulator"' in html
        if finfo["layout_mode"] == "canvas":
            assert "mig-canvas-section" in html
    elif finfo["layout_mode"] == "canvas":
        assert "mig-canvas-section" in html
        assert ">Reset<" not in html
    else:
        assert "mig-spatial-grid" in html or "Unbound or display-only form" in html
    if finfo["has_tabs"]:
        assert "data-mig-tab-group" in html
        assert "data-mig-tab-panel" in html

    partial = client.get(f"{MOUNT_PREFIX}/forms/{finfo['slug']}", headers={"HX-Request": "true"})
    assert partial.status_code == 200
    assert "<!DOCTYPE html>" not in partial.text

    # FIND-041: Verify bound form POST /forms/<slug>/<pk>/delete passes expected_version (no HTTP 500)
    if finfo["default_view"] == 0 and finfo["resolved_table_slug"] and finfo.get("allow_edits", True):
        tslug = finfo["resolved_table_slug"]
        tmeta = router_gen.TABLE_META.get(tslug)
        if tmeta and not tmeta["readonly"]:
            sample_payload: dict[str, Any] = {}
            for c in tmeta["columns"]:
                if c["is_pk"] or c["is_identity"] or c["nullable"]:
                    continue
                if c["py_type"] == "str":
                    sample_payload[c["attr_name"]] = "FormDeleteProbe"
                elif c["py_type"] == "int":
                    sample_payload[c["attr_name"]] = 1
                else:
                    sample_payload[c["attr_name"]] = "1"
            cr = client.post(f"{MOUNT_PREFIX}/api/tables/{tslug}", json=sample_payload)
            if cr.status_code == 201:
                pk_val = cr.json()[tmeta["pk_attr"]]
                ver_val = cr.json().get("version", 1)
                dr = client.post(
                    f"{MOUNT_PREFIX}/forms/{fslug}/{pk_val}/delete",
                    data={"version": str(ver_val)},
                )
                assert dr.status_code == 200, dr.text
                assert "Record deleted." in dr.text


@pytest.mark.parametrize("qslug", QUERY_SLUGS)
def test_generated_query_views(client: TestClient, qslug: str) -> None:
    resp = client.get(f"{MOUNT_PREFIX}/queries/{qslug}")
    assert resp.status_code == 200
    assert "factory-theme.css" in resp.text
    assert "mig-page-header" not in resp.text


@pytest.mark.parametrize("rslug", REPORT_SLUGS)
def test_generated_report_web_print_and_excel(client: TestClient, rslug: str) -> None:
    resp = client.get(f"{MOUNT_PREFIX}/reports/{rslug}")
    assert resp.status_code == 200
    assert "factory-theme.css" in resp.text
    assert "Export Excel" not in resp.text

    print_resp = client.get(f"{MOUNT_PREFIX}/reports/{rslug}/print")
    assert print_resp.status_code == 200
    assert "factory-print.css" in print_resp.text

    pdf_resp = client.get(f"{MOUNT_PREFIX}/reports/{rslug}/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:5] == b"%PDF-"

    xlsx_resp = client.get(f"{MOUNT_PREFIX}/reports/{rslug}/export.xlsx")
    assert xlsx_resp.status_code == 200
    assert xlsx_resp.content[:2] == b"PK"


@pytest.mark.parametrize("mslug", MACRO_SLUGS)
def test_generated_macro_rbac_and_view(client: TestClient, mslug: str) -> None:
    denied = client.get(f"{MOUNT_PREFIX}/macros/{mslug}", headers={"X-Dev-Roles": "viewer"})
    assert denied.status_code == 403
    allowed = client.get(f"{MOUNT_PREFIX}/macros/{mslug}", headers={"X-Dev-Roles": "editor"})
    assert allowed.status_code == 200
    assert "factory-theme.css" in allowed.text


def test_ui_macro_notes_generated() -> None:
    notes = Path(__file__).resolve().parents[1] / "UI_MACRO_NOTES.md"
    assert notes.is_file()
    assert "UI Macro Notes" in notes.read_text(encoding="utf-8")


def test_external_data_feature_gates_and_local_folder_specs(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Isolate host local folder spec storage into tmp_path (zero DB tables)
    monkeypatch.setenv("EXTERNAL_DATA_SPEC_DIR", str(tmp_path))

    cfg_resp = client.get(f"{MOUNT_PREFIX}/external-data/config")
    assert cfg_resp.status_code == 200
    cfg_body = cfg_resp.json()["config"]
    assert cfg_body["enabled"] is True

    # Default-enabled Export & Saved Exports pages render cleanly
    exp_page = client.get(f"{MOUNT_PREFIX}/external-data/export?format=csv")
    assert exp_page.status_code == 200
    assert "External Data" in exp_page.text

    # Default-disabled opt-in function (export_xml) fails closed with HTTP 403
    if not cfg_body["functions"].get("export_xml"):
        xml_denied = client.get(f"{MOUNT_PREFIX}/external-data/export?format=xml")
        assert xml_denied.status_code == 403

    # Save an Export Spec to local folder, download it, run it, and delete it (with double-submit CSRF)
    csrf_hdrs = {"X-CSRF-Token": exp_page.cookies.get("mig_csrf", "")}
    first_tbl = next(iter(router_gen.TABLE_META.keys()), None)
    if first_tbl:
        save_resp = client.post(
            f"{MOUNT_PREFIX}/external-data/saved/exports/save",
            data={"name": "CI Test Export", "object_type": "table", "object_slug": first_tbl, "format": "csv"},
            headers=csrf_hdrs,
        )
        assert save_resp.status_code == 200
        assert (tmp_path / router_gen.APP_SLUG / "saved_exports" / "ci_test_export.export.json").is_file()

        dl_resp = client.get(f"{MOUNT_PREFIX}/external-data/saved/exports/ci_test_export/download")
        assert dl_resp.status_code == 200
        assert dl_resp.json()["slug"] == "ci_test_export"

        run_resp = client.post(f"{MOUNT_PREFIX}/external-data/saved/exports/ci_test_export/run", headers=csrf_hdrs)
        assert run_resp.status_code == 200
        assert "text/csv" in run_resp.headers["content-type"]

        del_resp = client.post(f"{MOUNT_PREFIX}/external-data/saved/exports/ci_test_export/delete", headers=csrf_hdrs)
        assert del_resp.status_code == 200
        assert not (tmp_path / router_gen.APP_SLUG / "saved_exports" / "ci_test_export.export.json").exists()


def test_design_inspector_table_query_health_and_feature_gates(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_resp = client.get(f"{MOUNT_PREFIX}/design/config")
    assert cfg_resp.status_code == 200
    cfg_body = cfg_resp.json()["config"]
    assert cfg_body["enabled"] is True
    assert cfg_body["features"]["live_data_health"] is True

    first_tbl = next(iter(router_gen.TABLE_META.keys()), None)
    if first_tbl:
        td = client.get(f"{MOUNT_PREFIX}/design/tables/{first_tbl}")
        assert td.status_code == 200
        assert "Read-Only (ASM-05)" in td.text
        assert "mig-design-field-table" in td.text
        td_part = client.get(f"{MOUNT_PREFIX}/design/tables/{first_tbl}", headers={"HX-Request": "true"})
        assert td_part.status_code == 200
        assert "<!DOCTYPE html>" not in td_part.text

        # Seed at least 1 row into first_tbl (when writable) so Live Data Health proves real non-null metrics
        tmeta = router_gen.TABLE_META[first_tbl]
        seeded_row = False
        if not tmeta.get("readonly"):
            seed_payload: dict[str, Any] = {}
            for c in tmeta["columns"]:
                if c["is_pk"] or c["is_identity"] or c["nullable"]:
                    continue
                if c["py_type"] == "str":
                    seed_payload[c["attr_name"]] = "HealthProbe"
                elif c["py_type"] == "int":
                    seed_payload[c["attr_name"]] = 1
                elif c["py_type"] in ("Decimal", "float"):
                    seed_payload[c["attr_name"]] = "10.00"
                else:
                    seed_payload[c["attr_name"]] = "2026-01-15"
            cr = client.post(f"{MOUNT_PREFIX}/api/tables/{first_tbl}", json=seed_payload)
            seeded_row = cr.status_code == 201

        # Live Data Health defaults ON for editor+, blocked (403) for viewer
        h_viewer = client.get(
            f"{MOUNT_PREFIX}/design/tables/{first_tbl}/health", headers={"X-Dev-Roles": "viewer"}
        )
        assert h_viewer.status_code == 403
        h_editor = client.get(
            f"{MOUNT_PREFIX}/design/tables/{first_tbl}/health", headers={"X-Dev-Roles": "editor"}
        )
        assert h_editor.status_code == 200
        assert "Total Rows:" in h_editor.text
        if seeded_row:
            assert "Total Rows: <strong>0</strong>" not in h_editor.text
            assert "Required!" not in h_editor.text

    # Verify EVERY query's Design View & nested JOIN invariants (FIND-081)
    for qslug, qmeta in router_gen.QUERY_DESIGN_META.items():
        qd = client.get(f"{MOUNT_PREFIX}/design/queries/{qslug}")
        assert qd.status_code == 200
        assert "Design Grid (QBE)" in qd.text
        assert "SQL View (Read-Only)" in qd.text
        design_ir = qmeta.get("design") or {}
        src_names = {s.get("name") for s in (design_ir.get("sources") or [])}
        for j in design_ir.get("joins") or []:
            assert j.get("left_source") in src_names, f"Unknown join left_source in {qslug}: {j}"
            assert j.get("right_source") in src_names, f"Unknown join right_source in {qslug}: {j}"
            assert str(j.get("on_expr") or "").upper().count(" ON ") == 0, f"Stacked ON clauses in {qslug}: {j}"

    # Runtime JSON kill-switch via DESIGN_INSPECTOR_CONFIG_PATH fails closed with HTTP 403
    override_file = tmp_path / "di_off.json"
    override_file.write_text('{"enabled": false}', encoding="utf-8")
    monkeypatch.setenv("DESIGN_INSPECTOR_CONFIG_PATH", str(override_file))
    if first_tbl:
        assert client.get(f"{MOUNT_PREFIX}/design/tables/{first_tbl}").status_code == 403
