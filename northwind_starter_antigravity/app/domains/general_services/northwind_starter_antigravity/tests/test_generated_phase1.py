# AUTO-GENERATED FROM APP_IR.json by scripts/generate_from_ir.py — DO NOT HAND-EDIT.

"""Automated Phase 1 Contract Tests verifying SPEC-01, SPEC-04, SPEC-07, FIND-018, and FIND-019."""

from __future__ import annotations

import os
from collections.abc import Generator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.domains.general_services.northwind_starter_antigravity import (
    models_gen,
    router_gen,
)

MOUNT_PREFIX = "/apps/general_services/northwind_starter_antigravity"
TABLE_FIXTURES: list[dict[str, Any]] = [{'slug': 'customers',
  'pk_attr': 'customer_id',
  'readonly': False,
  'sample_create': {'customer_name': 'AlphaBeta_customer_n   ',
                    'primary_contact_last_name': 'AlphaBeta_primary_co   ',
                    'primary_contact_first_name': 'AlphaBeta_primary_co   ',
                    'primary_contact_job_title': 'AlphaBeta_primary_co   ',
                    'primary_contact_email_address': 'AlphaBeta_primary_co',
                    'business_phone': 'AlphaBeta_business_p   ',
                    'address': 'AlphaBeta_address',
                    'city': 'AlphaBeta_city',
                    'state': 'Al   ',
                    'zip': 'AlphaBeta_   ',
                    'website': 'AlphaBeta_website',
                    'notes': 'AlphaBeta_notes',
                    'added_by': 'AlphaBeta_added_by',
                    'added_on': '2026-01-15T10:30:00',
                    'modified_by': 'AlphaBeta_modified_b',
                    'modified_on': '2026-01-15T10:30:00'},
  'sample_create_2': {'customer_name': 'AlphaBeta_customer_n_2   ',
                      'primary_contact_last_name': 'AlphaBeta_primary_co_2   ',
                      'primary_contact_first_name': 'AlphaBeta_primary__2   ',
                      'primary_contact_job_title': 'AlphaBeta_primary_co_2   ',
                      'primary_contact_email_address': 'AlphaBeta_primary_co_2',
                      'business_phone': 'AlphaBeta_business_2   ',
                      'address': 'AlphaBeta_address_2',
                      'city': 'AlphaBeta_city_2',
                      'state': 'Bl   ',
                      'zip': 'AlphaBet_2   ',
                      'website': 'AlphaBeta_website_2',
                      'notes': 'AlphaBeta_notes_2',
                      'added_by': 'AlphaBeta_added_by_2',
                      'added_on': '2026-01-15T10:30:00',
                      'modified_by': 'AlphaBeta_modified_b_2',
                      'modified_on': '2026-01-15T10:30:00'},
  'free_text_probes': [('customer_name', 'AlphaBeta_customer_n'),
                       ('primary_contact_last_name', 'AlphaBeta_primary_co'),
                       ('primary_contact_first_name', 'AlphaBeta_primary_co'),
                       ('primary_contact_job_title', 'AlphaBeta_primary_co'),
                       ('primary_contact_email_address', 'AlphaBeta_primary_co'),
                       ('business_phone', 'AlphaBeta_business_p'),
                       ('address', 'AlphaBeta_address'),
                       ('city', 'AlphaBeta_city'),
                       ('zip', 'AlphaBeta_'),
                       ('website', 'AlphaBeta_website'),
                       ('notes', 'AlphaBeta_notes'),
                       ('added_by', 'AlphaBeta_added_by'),
                       ('modified_by', 'AlphaBeta_modified_b')],
  'patch_probe_attr': 'customer_name',
  'bulk_probe_attr': 'customer_name',
  'date_attrs': ['added_on', 'modified_on'],
  'numeric_attrs': [],
  'rtrim_attrs': ['customer_name',
                  'primary_contact_last_name',
                  'primary_contact_first_name',
                  'primary_contact_job_title',
                  'business_phone',
                  'state',
                  'zip']},
 {'slug': 'employees',
  'pk_attr': 'employee_id',
  'readonly': False,
  'sample_create': {'first_name': 'AlphaBeta_first_name   ',
                    'last_name': 'AlphaBeta_last_name   ',
                    'full_name_fnln': 'AlphaBeta_full_name_',
                    'full_name_lnfn': 'AlphaBeta_full_name_',
                    'email_address': 'AlphaBeta_email_addr',
                    'job_title': 'AlphaBeta_job_title   ',
                    'primary_phone': 'AlphaBeta_primary_ph   ',
                    'secondary_phone': 'AlphaBeta_secondary_   ',
                    'title': 'AlphaBeta_title   ',
                    'notes': 'AlphaBeta_notes',
                    'windows_user_name': 'AlphaBeta_windows_us   ',
                    'added_by': 'AlphaBeta_added_by',
                    'added_on': '2026-01-15T10:30:00',
                    'modified_by': 'AlphaBeta_modified_b',
                    'modified_on': '2026-01-15T10:30:00'},
  'sample_create_2': {'first_name': 'AlphaBeta_first_na_2   ',
                      'last_name': 'AlphaBeta_last_name_2   ',
                      'full_name_fnln': 'AlphaBeta_full_name__2',
                      'full_name_lnfn': 'AlphaBeta_full_name__2',
                      'email_address': 'AlphaBeta_email_addr_2',
                      'job_title': 'AlphaBeta_job_title_2   ',
                      'primary_phone': 'AlphaBeta_primary__2   ',
                      'secondary_phone': 'AlphaBeta_secondar_2   ',
                      'title': 'AlphaBeta_title_2   ',
                      'notes': 'AlphaBeta_notes_2',
                      'windows_user_name': 'AlphaBeta_windows_us_2   ',
                      'added_by': 'AlphaBeta_added_by_2',
                      'added_on': '2026-01-15T10:30:00',
                      'modified_by': 'AlphaBeta_modified_b_2',
                      'modified_on': '2026-01-15T10:30:00'},
  'free_text_probes': [('first_name', 'AlphaBeta_first_name'),
                       ('last_name', 'AlphaBeta_last_name'),
                       ('full_name_fnln', 'AlphaBeta_full_name_'),
                       ('full_name_lnfn', 'AlphaBeta_full_name_'),
                       ('email_address', 'AlphaBeta_email_addr'),
                       ('job_title', 'AlphaBeta_job_title'),
                       ('primary_phone', 'AlphaBeta_primary_ph'),
                       ('secondary_phone', 'AlphaBeta_secondary_'),
                       ('title', 'AlphaBeta_title'),
                       ('notes', 'AlphaBeta_notes'),
                       ('windows_user_name', 'AlphaBeta_windows_us'),
                       ('added_by', 'AlphaBeta_added_by'),
                       ('modified_by', 'AlphaBeta_modified_b')],
  'patch_probe_attr': 'first_name',
  'bulk_probe_attr': 'first_name',
  'date_attrs': ['added_on', 'modified_on'],
  'numeric_attrs': [],
  'rtrim_attrs': ['first_name',
                  'last_name',
                  'job_title',
                  'primary_phone',
                  'secondary_phone',
                  'title',
                  'windows_user_name']},
 {'slug': 'northwind_features',
  'pk_attr': 'northwind_features_id',
  'readonly': False,
  'sample_create': {'item_name': 'AlphaBeta_item_name',
                    'description': 'AlphaBeta_descriptio',
                    'navigation': 'AlphaBeta_navigation',
                    'learn_more': 'AlphaBeta_learn_more',
                    'help_keywords': 'AlphaBeta_help_keywo'},
  'sample_create_2': {'item_name': 'AlphaBeta_item_name_2',
                      'description': 'AlphaBeta_descriptio_2',
                      'navigation': 'AlphaBeta_navigation_2',
                      'learn_more': 'AlphaBeta_learn_more_2',
                      'help_keywords': 'AlphaBeta_help_keywo_2'},
  'free_text_probes': [('item_name', 'AlphaBeta_item_name'),
                       ('description', 'AlphaBeta_descriptio'),
                       ('navigation', 'AlphaBeta_navigation'),
                       ('learn_more', 'AlphaBeta_learn_more'),
                       ('help_keywords', 'AlphaBeta_help_keywo')],
  'patch_probe_attr': 'item_name',
  'bulk_probe_attr': 'item_name',
  'date_attrs': [],
  'numeric_attrs': [],
  'rtrim_attrs': []},
 {'slug': 'order_details',
  'pk_attr': 'order_detail_id',
  'readonly': False,
  'sample_create': {'order_id': 1,
                    'product_id': 1,
                    'quantity': 1,
                    'unit_price': '123.45',
                    'added_by': 'AlphaBeta_added_by',
                    'added_on': '2026-01-15T10:30:00',
                    'modified_by': 'AlphaBeta_modified_b',
                    'modified_on': '2026-01-15T10:30:00'},
  'sample_create_2': {'order_id': 2,
                      'product_id': 2,
                      'quantity': 2,
                      'unit_price': '123.45',
                      'added_by': 'AlphaBeta_added_by_2',
                      'added_on': '2026-01-15T10:30:00',
                      'modified_by': 'AlphaBeta_modified_b_2',
                      'modified_on': '2026-01-15T10:30:00'},
  'free_text_probes': [('added_by', 'AlphaBeta_added_by'), ('modified_by', 'AlphaBeta_modified_b')],
  'patch_probe_attr': 'added_by',
  'bulk_probe_attr': 'added_by',
  'date_attrs': ['added_on', 'modified_on'],
  'numeric_attrs': ['order_id', 'product_id', 'quantity', 'unit_price'],
  'rtrim_attrs': []},
 {'slug': 'order_status',
  'pk_attr': 'status_id',
  'readonly': False,
  'sample_create': {'status_code': 'Alpha   ',
                    'status_name': 'AlphaBeta_status_nam   ',
                    'sort_order': 1,
                    'added_by': 'AlphaBeta_added_by',
                    'added_on': '2026-01-15T10:30:00',
                    'modified_by': 'AlphaBeta_modified_b',
                    'modified_on': '2026-01-15T10:30:00'},
  'sample_create_2': {'status_code': 'Alp_2   ',
                      'status_name': 'AlphaBeta_status_nam_2   ',
                      'sort_order': 2,
                      'added_by': 'AlphaBeta_added_by_2',
                      'added_on': '2026-01-15T10:30:00',
                      'modified_by': 'AlphaBeta_modified_b_2',
                      'modified_on': '2026-01-15T10:30:00'},
  'free_text_probes': [('status_name', 'AlphaBeta_status_nam'),
                       ('added_by', 'AlphaBeta_added_by'),
                       ('modified_by', 'AlphaBeta_modified_b')],
  'patch_probe_attr': 'status_name',
  'bulk_probe_attr': 'added_by',
  'date_attrs': ['added_on', 'modified_on'],
  'numeric_attrs': ['sort_order'],
  'rtrim_attrs': ['status_code', 'status_name']},
 {'slug': 'orders',
  'pk_attr': 'order_id',
  'readonly': False,
  'sample_create': {'employee_id': 1,
                    'customer_id': 1,
                    'order_date': '2026-01-15T10:30:00',
                    'shipped_date': '2026-01-15T10:30:00',
                    'paid_date': '2026-01-15T10:30:00',
                    'notes': 'AlphaBeta_notes',
                    'status_id': 1,
                    'added_by': 'AlphaBeta_added_by',
                    'added_on': '2026-01-15T10:30:00',
                    'modified_by': 'AlphaBeta_modified_b',
                    'modified_on': '2026-01-15T10:30:00'},
  'sample_create_2': {'employee_id': 2,
                      'customer_id': 2,
                      'order_date': '2026-01-15T10:30:00',
                      'shipped_date': '2026-01-15T10:30:00',
                      'paid_date': '2026-01-15T10:30:00',
                      'notes': 'AlphaBeta_notes_2',
                      'status_id': 2,
                      'added_by': 'AlphaBeta_added_by_2',
                      'added_on': '2026-01-15T10:30:00',
                      'modified_by': 'AlphaBeta_modified_b_2',
                      'modified_on': '2026-01-15T10:30:00'},
  'free_text_probes': [('notes', 'AlphaBeta_notes'),
                       ('added_by', 'AlphaBeta_added_by'),
                       ('modified_by', 'AlphaBeta_modified_b')],
  'patch_probe_attr': 'notes',
  'bulk_probe_attr': 'notes',
  'date_attrs': ['order_date', 'shipped_date', 'paid_date', 'added_on', 'modified_on'],
  'numeric_attrs': ['employee_id', 'customer_id', 'status_id'],
  'rtrim_attrs': []},
 {'slug': 'products',
  'pk_attr': 'product_id',
  'readonly': False,
  'sample_create': {'product_code': 'AlphaBeta_product_co   ',
                    'product_name': 'AlphaBeta_product_na   ',
                    'product_description': 'AlphaBeta_product_de',
                    'unit_price': '123.45',
                    'added_by': 'AlphaBeta_added_by',
                    'added_on': '2026-01-15T10:30:00',
                    'modified_by': 'AlphaBeta_modified_b',
                    'modified_on': '2026-01-15T10:30:00'},
  'sample_create_2': {'product_code': 'AlphaBeta_product__2   ',
                      'product_name': 'AlphaBeta_product_na_2   ',
                      'product_description': 'AlphaBeta_product_de_2',
                      'unit_price': '123.45',
                      'added_by': 'AlphaBeta_added_by_2',
                      'added_on': '2026-01-15T10:30:00',
                      'modified_by': 'AlphaBeta_modified_b_2',
                      'modified_on': '2026-01-15T10:30:00'},
  'free_text_probes': [('product_code', 'AlphaBeta_product_co'),
                       ('product_name', 'AlphaBeta_product_na'),
                       ('product_description', 'AlphaBeta_product_de'),
                       ('added_by', 'AlphaBeta_added_by'),
                       ('modified_by', 'AlphaBeta_modified_b')],
  'patch_probe_attr': 'product_code',
  'bulk_probe_attr': 'product_description',
  'date_attrs': ['added_on', 'modified_on'],
  'numeric_attrs': ['unit_price'],
  'rtrim_attrs': ['product_code', 'product_name']},
 {'slug': 'system_settings',
  'pk_attr': 'setting_id',
  'readonly': False,
  'sample_create': {'setting_name': 'AlphaBeta_setting_na   ',
                    'setting_value': 'AlphaBeta_setting_va',
                    'notes': 'AlphaBeta_notes'},
  'sample_create_2': {'setting_name': 'AlphaBeta_setting_na_2   ',
                      'setting_value': 'AlphaBeta_setting_va_2',
                      'notes': 'AlphaBeta_notes_2'},
  'free_text_probes': [('setting_name', 'AlphaBeta_setting_na'),
                       ('setting_value', 'AlphaBeta_setting_va'),
                       ('notes', 'AlphaBeta_notes')],
  'patch_probe_attr': 'setting_name',
  'bulk_probe_attr': 'setting_value',
  'date_attrs': [],
  'numeric_attrs': [],
  'rtrim_attrs': ['setting_name']},
 {'slug': 'welcome',
  'pk_attr': 'id',
  'readonly': False,
  'sample_create': {'welcome': 'AlphaBeta_welcome',
                    'about': 'AlphaBeta_about',
                    'learn': 'AlphaBeta_learn',
                    'data_macro': 'AlphaBeta_data_macro'},
  'sample_create_2': {'welcome': 'AlphaBeta_welcome_2',
                      'about': 'AlphaBeta_about_2',
                      'learn': 'AlphaBeta_learn_2',
                      'data_macro': 'AlphaBeta_data_macro_2'},
  'free_text_probes': [('welcome', 'AlphaBeta_welcome'),
                       ('about', 'AlphaBeta_about'),
                       ('learn', 'AlphaBeta_learn'),
                       ('data_macro', 'AlphaBeta_data_macro')],
  'patch_probe_attr': 'welcome',
  'bulk_probe_attr': 'welcome',
  'date_attrs': [],
  'numeric_attrs': [],
  'rtrim_attrs': []}]


@pytest.fixture()
def client_and_session() -> Generator[tuple[TestClient, sessionmaker], None, None]:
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
    yield TestClient(app), SessionLocal


@pytest.mark.parametrize("tbl", TABLE_FIXTURES, ids=[t["slug"] for t in TABLE_FIXTURES])
def test_table_ui_style_and_find018_guardrails(client_and_session, tbl) -> None:
    client, _ = client_and_session
    resp = client.get(f"{MOUNT_PREFIX}/tables/{tbl['slug']}")
    assert resp.status_code == 200
    html = resp.text
    # SPEC-07, FIND-018 & high-fidelity column-width checks (no fitColumns squeezing)
    assert 'data-theme="light"' in html
    assert "factory-theme.css" in html
    assert "factory-shell.js" in html
    assert "tabulator_simple" in html
    assert 'layout: "fitDataFill"' in html
    assert 'layout: "fitColumns"' not in html
    assert '"minWidth":' in html
    assert 'type="search"' not in html
    # FIND-033 / FIND-034 / FIND-035 / FIND-037 / FIND-039 / FIND-040 guardrails
    tslug = tbl["slug"]
    assert "Export Excel" not in html
    assert "+ New Record" not in html
    assert "mig-page-header" not in html
    assert "paginationSizeSelector" not in html
    assert "data-mig-record-nav-bar" in html
    assert "data-mig-ribbon" in html
    assert 'data-ribbon-tab="home"' in html
    assert 'data-ribbon-tab="database_tools"' in html
    assert "data-mig-zoom-select" in html
    assert "openZoomBox()" not in html
    assert "data-mig-totals-btn" not in html
    qat_start = html.index('class="mig-qat"')
    qat_end = html.index("</div>", qat_start)
    qat_html = html[qat_start:qat_end]
    assert "data-mig-zoom-select" in qat_html
    assert "/relationships" not in qat_html
    assert "MigShell.renderCreateModalFields(modalFields)" in html
    assert f'id="grid-{tslug}" class="tabulator"' in html
    assert "data-mig-doc-workspace" in html
    assert "data-mig-doc-tab-trigger" in html
    if True:
        assert "data-mig-doc-tabbar" in html

    # Prevent stray vertical scrollbar in .mig-doc-tabs-list & FIND-041 UI shell contract guards
    import ui_shell as _ui_shell  # type: ignore[import-not-found]
    _theme_css = (_ui_shell.STATIC_DIR / "factory-theme.css").read_text(encoding="utf-8")
    _tabs_css_start = _theme_css.index(".mig-doc-tabs-list {")
    _tabs_css_block = _theme_css[_tabs_css_start : _theme_css.index("}", _tabs_css_start)]
    assert "overflow-y: hidden;" in _tabs_css_block
    _canvas_inp_start = _theme_css.index(".mig-canvas-input {")
    _canvas_inp_block = _theme_css[_canvas_inp_start : _theme_css.index("}", _canvas_inp_start)]
    assert "width: 100% !important;" not in _canvas_inp_block
    assert "height: 100% !important;" not in _canvas_inp_block
    assert "select {" in _theme_css and "background-image: none !important;" in _theme_css
    _shell_js = (_ui_shell.STATIC_DIR / "factory-shell.js").read_text(encoding="utf-8")
    assert "ensureTabulatorCustomFilters" in _shell_js
    assert "not_like:" in _shell_js and "is_null:" in _shell_js and "not_null:" in _shell_js and "in_list:" in _shell_js
    assert "openBulkUpdateModal" in _shell_js and "rowSelection" in _shell_js
    assert "openColumnContextMenu" in _shell_js and "openColumnFilterChecklist" in _shell_js and "openColumnPasteModal" in _shell_js
    assert "_reorderFrozenColumnsLeft" in _shell_js and "ev.stopPropagation();" in _shell_js
    assert '"Find / Replace in " : "Find in "' in _shell_js
    assert "openBulkUpdateModal()" in html
    assert "ribbonHideShowFields(this)" in html and "ribbonToggleFreezeField()" in html
    assert "More &#9662;" not in html
    assert "data-nav-sel-wrap" in html
    _rel_tpl = (_ui_shell.TEMPLATES_DIR / "ui_shell" / "relationships.html").read_text(encoding="utf-8")
    assert "ondblclick=" not in _rel_tpl and "data-rel-open-url=" in _rel_tpl
    _macros_tpl = (_ui_shell.TEMPLATES_DIR / "ui_shell" / "macros.html").read_text(encoding="utf-8")
    assert "jumpFormRecord({{" not in _macros_tpl and "searchFormRecords({{" not in _macros_tpl

    # FIND-040: Read-only visual Relationships endpoint
    rel_resp = client.get(f"{MOUNT_PREFIX}/relationships")
    assert rel_resp.status_code == 200
    assert "data-mig-relationships-canvas" in rel_resp.text

    # HTMX partial swap should NOT re-render full HTML shell or leak page title
    partial = client.get(f"{MOUNT_PREFIX}/tables/{tbl['slug']}", headers={"HX-Request": "true"})
    assert partial.status_code == 200
    assert "<!DOCTYPE html>" not in partial.text
    assert "— " not in partial.text.splitlines()[0] if partial.text.splitlines() else True


@pytest.mark.parametrize("tbl", TABLE_FIXTURES, ids=[t["slug"] for t in TABLE_FIXTURES])
def test_table_crud_optimistic_lock_audit_excel_and_find019_filters(client_and_session, tbl) -> None:
    if tbl["readonly"]:
        pytest.skip("Read-only table")
    client, SessionLocal = client_and_session
    slug = tbl["slug"]
    pk_attr = tbl["pk_attr"]

    # 1. Create record & verify RTRIM + AUDIT_FIELD_LOG
    create_resp = client.post(f"{MOUNT_PREFIX}/api/tables/{slug}", json=tbl["sample_create"])
    assert create_resp.status_code == 201, create_resp.text
    created = create_resp.json()
    pk_val = created[pk_attr]
    assert created["version"] == 1
    for ra in tbl["rtrim_attrs"]:
        if isinstance(created.get(ra), str):
            assert created[ra] == created[ra].rstrip()

    # 2. FIND-019: Prefix & inner substring case-insensitive headerFilter across EVERY free-text column
    for attr, full_val in tbl["free_text_probes"]:
        prefix_probe = full_val[:4].lower()
        sub_probe = full_val[2:6].upper()
        for probe in (prefix_probe, sub_probe):
            fresp = client.get(
                f"{MOUNT_PREFIX}/api/tables/{slug}",
                params={"filter[0][field]": attr, "filter[0][value]": probe},
            )
            assert fresp.status_code == 200
            payload = fresp.json()
            assert payload["last_row"] >= 1, f"FIND-019 failure on {slug}.{attr} with probe {probe!r}"

    # 3. Update (version 1 -> 2) & verify HTTP 409 Conflict on stale version
    patch_body: dict[str, Any] = {"version": 1}
    patch_attr = tbl.get("patch_probe_attr")
    if patch_attr:
        patch_body[patch_attr] = "UpdatedVal"
    elif tbl.get("numeric_attrs"):
        patch_body[tbl["numeric_attrs"][0]] = 2
    upd_resp = client.patch(f"{MOUNT_PREFIX}/api/tables/{slug}/{pk_val}", json=patch_body)
    assert upd_resp.status_code == 200, upd_resp.text
    assert upd_resp.json()["version"] == 2
    expected_ver = 2

    stale_resp = client.patch(f"{MOUNT_PREFIX}/api/tables/{slug}/{pk_val}", json=patch_body)
    assert stale_resp.status_code == 409

    # 3b. FIND-040 / FIND-041: Extended filter operators (!=, not_like, is_null, not_null) & Replace Preview/Commit
    if patch_attr:
        r_field = patch_attr
        neq_resp = client.get(
            f"{MOUNT_PREFIX}/api/tables/{slug}",
            params={"filter[0][field]": r_field, "filter[0][type]": "!=", "filter[0][value]": "UpdatedVal"},
        )
        assert neq_resp.status_code == 200
        assert neq_resp.json()["last_row"] == 0

        nlike_resp = client.get(
            f"{MOUNT_PREFIX}/api/tables/{slug}",
            params={"filter[0][field]": r_field, "filter[0][type]": "not_like", "filter[0][value]": "Updated"},
        )
        assert nlike_resp.status_code == 200
        assert nlike_resp.json()["last_row"] == 0

        nn_resp = client.get(
            f"{MOUNT_PREFIX}/api/tables/{slug}",
            params={"filter[0][field]": r_field, "filter[0][type]": "not_null", "filter[0][value]": "1"},
        )
        assert nn_resp.status_code == 200
        assert nn_resp.json()["last_row"] >= 1

        null_resp = client.get(
            f"{MOUNT_PREFIX}/api/tables/{slug}",
            params={"filter[0][field]": r_field, "filter[0][type]": "is_null", "filter[0][value]": "1"},
        )
        assert null_resp.status_code == 200
        assert null_resp.json()["last_row"] == 0

        rp_body = {"field": r_field, "find_text": "UpdatedVal", "replace_text": "ReplacedVal", "match_mode": "whole"}
        prev_resp = client.post(f"{MOUNT_PREFIX}/api/tables/{slug}/replace-preview", json=rp_body)
        assert prev_resp.status_code == 200, prev_resp.text
        assert prev_resp.json()["match_count"] == 1

        comm_resp = client.post(f"{MOUNT_PREFIX}/api/tables/{slug}/replace-commit", json=rp_body)
        assert comm_resp.status_code == 200, comm_resp.text
        assert comm_resp.json()["updated_count"] == 1
        expected_ver = 3

    # 4. Export Excel (.xlsx)
    xlsx_resp = client.get(f"{MOUNT_PREFIX}/tables/{slug}/export.xlsx")
    assert xlsx_resp.status_code == 200
    assert "spreadsheetml" in xlsx_resp.headers["content-type"]
    assert xlsx_resp.content[:2] == b"PK"

    # 5. Delete & verify AUDIT_FIELD_LOG captured CREATE, UPDATE, DELETE
    del_resp = client.delete(f"{MOUNT_PREFIX}/api/tables/{slug}/{pk_val}", params={"version": expected_ver})
    assert del_resp.status_code == 200

    # 5b. FIND-042: Governed Bulk Update & Bulk Delete (with HTTP 409 stale-version check)
    b1 = client.post(f"{MOUNT_PREFIX}/api/tables/{slug}", json=tbl["sample_create"])
    b2 = client.post(f"{MOUNT_PREFIX}/api/tables/{slug}", json=tbl["sample_create_2"])
    if b1.status_code == 201 and b2.status_code == 201:
        r1, r2 = b1.json(), b2.json()
        bf = tbl.get("bulk_probe_attr")
        if bf:
            bu = client.post(
                f"{MOUNT_PREFIX}/api/tables/{slug}/bulk-update",
                json={
                    "items": [{"id": r1[pk_attr], "version": r1["version"]}, {"id": r2[pk_attr], "version": r2["version"]}],
                    "patch": {bf: "BulkUpdatedVal"},
                },
            )
            assert bu.status_code == 200, bu.text
            assert bu.json()["updated"] == 2
            # FIND-043: Distinct values & in_list filter & governed bulk-paste
            dist_resp = client.get(f"{MOUNT_PREFIX}/api/tables/{slug}/distinct/{bf}")
            assert dist_resp.status_code == 200, dist_resp.text
            assert "BulkUpdatedVal" in dist_resp.json()["values"]
            in_resp = client.get(
                f"{MOUNT_PREFIX}/api/tables/{slug}",
                params={"filter[0][field]": bf, "filter[0][type]": "in_list", "filter[0][value]": '["BulkUpdatedVal"]'},
            )
            assert in_resp.status_code == 200
            assert in_resp.json()["last_row"] == 2
            bp = client.post(
                f"{MOUNT_PREFIX}/api/tables/{slug}/bulk-paste",
                json={
                    "field": bf,
                    "items": [
                        {"id": r1[pk_attr], "version": 2, "value": "PastedOne"},
                        {"id": r2[pk_attr], "version": 2, "value": "PastedTwo"},
                    ],
                },
            )
            assert bp.status_code == 200, bp.text
            assert bp.json()["updated"] == 2
            # FIND-044: Date in_list & exact filter coercion + invalid-type bulk-paste HTTP 422 guard
            for df in tbl.get("date_attrs", [])[:1]:
                d_dist = client.get(f"{MOUNT_PREFIX}/api/tables/{slug}/distinct/{df}")
                assert d_dist.status_code == 200, d_dist.text
                d_vals = d_dist.json()["values"]
                assert d_vals
                d_in = client.get(
                    f"{MOUNT_PREFIX}/api/tables/{slug}",
                    params={"filter[0][field]": df, "filter[0][type]": "in_list", "filter[0][value]": f'["{d_vals[0]}"]'},
                )
                assert d_in.status_code == 200, d_in.text
                assert d_in.json()["last_row"] == 2
                d_eq = client.get(
                    f"{MOUNT_PREFIX}/api/tables/{slug}",
                    params={"filter[0][field]": df, "filter[0][type]": "=", "filter[0][value]": d_vals[0]},
                )
                assert d_eq.status_code == 200, d_eq.text
                assert d_eq.json()["last_row"] == 2
            for nf in tbl.get("numeric_attrs", [])[:1]:
                bad_bp = client.post(
                    f"{MOUNT_PREFIX}/api/tables/{slug}/bulk-paste",
                    json={"field": nf, "items": [{"id": r1[pk_attr], "version": 3, "value": "not-a-number"}]},
                )
                assert bad_bp.status_code == 422, bad_bp.text
            stale_bp = client.post(
                f"{MOUNT_PREFIX}/api/tables/{slug}/bulk-paste",
                json={"field": bf, "items": [{"id": r1[pk_attr], "version": 1, "value": "StaleShouldFail"}]},
            )
            assert stale_bp.status_code == 409, stale_bp.text
            # Stale version must fail closed with HTTP 409
            stale_bd = client.post(
                f"{MOUNT_PREFIX}/api/tables/{slug}/bulk-delete",
                json={"items": [{"id": r1[pk_attr], "version": 2}]},
            )
            assert stale_bd.status_code == 409
            bd = client.post(
                f"{MOUNT_PREFIX}/api/tables/{slug}/bulk-delete",
                json={"items": [{"id": r1[pk_attr], "version": 3}, {"id": r2[pk_attr], "version": 3}]},
            )
            assert bd.status_code == 200, bd.text
            assert bd.json()["deleted"] == 2
        else:
            bd = client.post(
                f"{MOUNT_PREFIX}/api/tables/{slug}/bulk-delete",
                json={"items": [{"id": r1[pk_attr], "version": r1["version"]}, {"id": r2[pk_attr], "version": r2["version"]}]},
            )
            assert bd.status_code == 200, bd.text
            assert bd.json()["deleted"] == 2

    with SessionLocal() as db:
        actions = [
            row.action
            for row in db.execute(
                select(models_gen.AuditFieldLog).where(models_gen.AuditFieldLog.entity_type == slug)
            ).scalars().all()
        ]
        assert set(actions) >= {"CREATE", "UPDATE", "DELETE"}

    # 6. Verify CSRF guard rejects mismatched double-submit cookie vs header
    client.cookies.set("mig_csrf", "valid-token")
    csrf_bad = client.post(
        f"{MOUNT_PREFIX}/api/tables/{slug}",
        json=tbl["sample_create"],
        headers={"X-CSRF-Token": "wrong-token"},
    )
    assert csrf_bad.status_code == 403
    client.cookies.clear()
