"""Phase 1 & Phase 2 deterministic contract test generators."""

from __future__ import annotations

import pprint
from typing import Any

from .common import GEN_HEADER


def generate_phase1_tests(ir: dict[str, Any]) -> str:
    app_info = ir["app"]
    slug = app_info["slug"]
    domain = app_info["domain"]
    prefix = app_info["mount_prefix"]

    # Build deterministic sample payloads per table
    sample_tables = []
    for tbl in ir["tables"]:
        sample_create: dict[str, Any] = {}
        free_text_probes: list[tuple[str, str]] = []
        for col in tbl["columns"]:
            if col["is_identity"]:
                continue
            attr = col["attr_name"]
            if col["boolean_neg1_to_1"] or col["py_type"] == "int":
                sample_create[attr] = 1
            elif col["py_type"] == "Decimal":
                sample_create[attr] = "123.45"
            elif col["py_type"] == "float":
                sample_create[attr] = 12.5
            elif col["py_type"] == "datetime":
                sample_create[attr] = "2026-01-15T10:30:00"
            else:
                val = f"AlphaBeta_{attr[:10]}"
                if col["max_length"] and len(val) > col["max_length"]:
                    val = val[: col["max_length"]]
                # Append trailing space for rtrim_columns to verify RTRIM normalization
                sample_create[attr] = val + ("   " if col["target_col"] in set(tbl["rtrim_columns"]) else "")
                if col["is_free_text"] and len(val) >= 6:
                    free_text_probes.append((attr, val))
        pk_attr_name = tbl["pk_columns"][0].lower()
        single_unique_cols = {
            idx["columns"][0].lower()
            for idx in tbl.get("indexes", [])
            if idx.get("unique") and len(idx.get("columns", [])) == 1
        }
        non_pk_free_text_probes = [(attr, val) for attr, val in free_text_probes if attr != pk_attr_name]
        patch_probe_attr = non_pk_free_text_probes[0][0] if non_pk_free_text_probes else None
        non_unique_probe = next(
            (attr for attr, _ in non_pk_free_text_probes if attr not in single_unique_cols),
            None,
        )
        sample_create_2: dict[str, Any] = {}
        for col in tbl["columns"]:
            attr = col["attr_name"]
            if attr not in sample_create:
                continue
            v = sample_create[attr]
            if col["py_type"] == "int" and not col["boolean_neg1_to_1"] and isinstance(v, int):
                sample_create_2[attr] = v + 1
            elif isinstance(v, str) and col["py_type"] not in ("Decimal", "datetime"):
                trimmed = v.rstrip()
                max_len = col["max_length"] or 0
                if max_len and max_len <= 2:
                    alt = ("B" + trimmed[1:]) if not trimmed.startswith("B") else ("C" + trimmed[1:])
                    alt = alt[:max_len]
                elif max_len and len(trimmed) + 2 > max_len:
                    alt = f"{trimmed[: max(1, max_len - 2)]}_2"
                else:
                    alt = f"{trimmed}_2"
                sample_create_2[attr] = alt + ("   " if col["target_col"] in set(tbl["rtrim_columns"]) else "")
            else:
                sample_create_2[attr] = v
        sample_tables.append(
            {
                "slug": tbl["slug"],
                "pk_attr": pk_attr_name,
                "readonly": tbl["readonly"],
                "sample_create": sample_create,
                "sample_create_2": sample_create_2,
                "free_text_probes": free_text_probes,
                "patch_probe_attr": patch_probe_attr,
                "bulk_probe_attr": non_unique_probe,
                "date_attrs": [c["attr_name"] for c in tbl["columns"] if c["py_type"] == "datetime" and not c["is_identity"]],
                "numeric_attrs": [
                    c["attr_name"]
                    for c in tbl["columns"]
                    if c["py_type"] in ("Decimal", "float", "int") and not c["is_pk"] and not c["is_identity"] and not c["boolean_neg1_to_1"]
                ],
                "rtrim_attrs": [c["attr_name"] for c in tbl["columns"] if c["target_col"] in set(tbl["rtrim_columns"])],
            }
        )

    return (
        GEN_HEADER
        + f'''"""Automated Phase 1 Contract Tests verifying SPEC-01, SPEC-04, SPEC-07, FIND-018, and FIND-019."""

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

from app.domains.{domain}.{slug} import (
    models_gen,
    router_gen,
)

MOUNT_PREFIX = "{prefix}"
TABLE_FIXTURES: list[dict[str, Any]] = {pprint.pformat(sample_tables, width=100, sort_dicts=False)}


@pytest.fixture()
def client_and_session() -> Generator[tuple[TestClient, sessionmaker], None, None]:
    os.environ["APP_ENV"] = "test"
    os.environ["AUTH_MODE"] = "dev_bypass"

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={{"check_same_thread": False}},
        poolclass=StaticPool,
        execution_options={{"schema_translate_map": {{models_gen.SCHEMA_NAME: None}}}},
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
    resp = client.get(f"{{MOUNT_PREFIX}}/tables/{{tbl['slug']}}")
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
    assert f'id="grid-{{tslug}}" class="tabulator"' in html
    assert "data-mig-doc-workspace" in html
    assert "data-mig-doc-tab-trigger" in html
    if {bool(app_info.get("document_tabs", True))!r}:
        assert "data-mig-doc-tabbar" in html

    # Prevent stray vertical scrollbar in .mig-doc-tabs-list & FIND-041 UI shell contract guards
    import ui_shell as _ui_shell  # type: ignore[import-not-found]
    _theme_css = (_ui_shell.STATIC_DIR / "factory-theme.css").read_text(encoding="utf-8")
    _tabs_css_start = _theme_css.index(".mig-doc-tabs-list {{")
    _tabs_css_block = _theme_css[_tabs_css_start : _theme_css.index("}}", _tabs_css_start)]
    assert "overflow-y: hidden;" in _tabs_css_block
    _canvas_inp_start = _theme_css.index(".mig-canvas-input {{")
    _canvas_inp_block = _theme_css[_canvas_inp_start : _theme_css.index("}}", _canvas_inp_start)]
    assert "width: 100% !important;" not in _canvas_inp_block
    assert "height: 100% !important;" not in _canvas_inp_block
    assert "select {{" in _theme_css and "background-image: none !important;" in _theme_css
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
    assert "jumpFormRecord({{{{" not in _macros_tpl and "searchFormRecords({{{{" not in _macros_tpl

    # FIND-040: Read-only visual Relationships endpoint
    rel_resp = client.get(f"{{MOUNT_PREFIX}}/relationships")
    assert rel_resp.status_code == 200
    assert "data-mig-relationships-canvas" in rel_resp.text

    # HTMX partial swap should NOT re-render full HTML shell or leak page title
    partial = client.get(f"{{MOUNT_PREFIX}}/tables/{{tbl['slug']}}", headers={{"HX-Request": "true"}})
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
    create_resp = client.post(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}", json=tbl["sample_create"])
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
                f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
                params={{"filter[0][field]": attr, "filter[0][value]": probe}},
            )
            assert fresp.status_code == 200
            payload = fresp.json()
            assert payload["last_row"] >= 1, f"FIND-019 failure on {{slug}}.{{attr}} with probe {{probe!r}}"

    # 3. Update (version 1 -> 2) & verify HTTP 409 Conflict on stale version
    patch_body: dict[str, Any] = {{"version": 1}}
    patch_attr = tbl.get("patch_probe_attr")
    if patch_attr:
        patch_body[patch_attr] = "UpdatedVal"
    elif tbl.get("numeric_attrs"):
        patch_body[tbl["numeric_attrs"][0]] = 2
    upd_resp = client.patch(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/{{pk_val}}", json=patch_body)
    assert upd_resp.status_code == 200, upd_resp.text
    assert upd_resp.json()["version"] == 2
    expected_ver = 2

    stale_resp = client.patch(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/{{pk_val}}", json=patch_body)
    assert stale_resp.status_code == 409

    # 3b. FIND-040 / FIND-041: Extended filter operators (!=, not_like, is_null, not_null) & Replace Preview/Commit
    if patch_attr:
        r_field = patch_attr
        neq_resp = client.get(
            f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
            params={{"filter[0][field]": r_field, "filter[0][type]": "!=", "filter[0][value]": "UpdatedVal"}},
        )
        assert neq_resp.status_code == 200
        assert neq_resp.json()["last_row"] == 0

        nlike_resp = client.get(
            f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
            params={{"filter[0][field]": r_field, "filter[0][type]": "not_like", "filter[0][value]": "Updated"}},
        )
        assert nlike_resp.status_code == 200
        assert nlike_resp.json()["last_row"] == 0

        nn_resp = client.get(
            f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
            params={{"filter[0][field]": r_field, "filter[0][type]": "not_null", "filter[0][value]": "1"}},
        )
        assert nn_resp.status_code == 200
        assert nn_resp.json()["last_row"] >= 1

        null_resp = client.get(
            f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
            params={{"filter[0][field]": r_field, "filter[0][type]": "is_null", "filter[0][value]": "1"}},
        )
        assert null_resp.status_code == 200
        assert null_resp.json()["last_row"] == 0

        rp_body = {{"field": r_field, "find_text": "UpdatedVal", "replace_text": "ReplacedVal", "match_mode": "whole"}}
        prev_resp = client.post(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/replace-preview", json=rp_body)
        assert prev_resp.status_code == 200, prev_resp.text
        assert prev_resp.json()["match_count"] == 1

        comm_resp = client.post(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/replace-commit", json=rp_body)
        assert comm_resp.status_code == 200, comm_resp.text
        assert comm_resp.json()["updated_count"] == 1
        expected_ver = 3

    # 4. Export Excel (.xlsx)
    xlsx_resp = client.get(f"{{MOUNT_PREFIX}}/tables/{{slug}}/export.xlsx")
    assert xlsx_resp.status_code == 200
    assert "spreadsheetml" in xlsx_resp.headers["content-type"]
    assert xlsx_resp.content[:2] == b"PK"

    # 5. Delete & verify AUDIT_FIELD_LOG captured CREATE, UPDATE, DELETE
    del_resp = client.delete(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/{{pk_val}}", params={{"version": expected_ver}})
    assert del_resp.status_code == 200

    # 5b. FIND-042: Governed Bulk Update & Bulk Delete (with HTTP 409 stale-version check)
    b1 = client.post(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}", json=tbl["sample_create"])
    b2 = client.post(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}", json=tbl["sample_create_2"])
    if b1.status_code == 201 and b2.status_code == 201:
        r1, r2 = b1.json(), b2.json()
        bf = tbl.get("bulk_probe_attr")
        if bf:
            bu = client.post(
                f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/bulk-update",
                json={{
                    "items": [{{"id": r1[pk_attr], "version": r1["version"]}}, {{"id": r2[pk_attr], "version": r2["version"]}}],
                    "patch": {{bf: "BulkUpdatedVal"}},
                }},
            )
            assert bu.status_code == 200, bu.text
            assert bu.json()["updated"] == 2
            # FIND-043: Distinct values & in_list filter & governed bulk-paste
            dist_resp = client.get(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/distinct/{{bf}}")
            assert dist_resp.status_code == 200, dist_resp.text
            assert "BulkUpdatedVal" in dist_resp.json()["values"]
            in_resp = client.get(
                f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
                params={{"filter[0][field]": bf, "filter[0][type]": "in_list", "filter[0][value]": '["BulkUpdatedVal"]'}},
            )
            assert in_resp.status_code == 200
            assert in_resp.json()["last_row"] == 2
            bp = client.post(
                f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/bulk-paste",
                json={{
                    "field": bf,
                    "items": [
                        {{"id": r1[pk_attr], "version": 2, "value": "PastedOne"}},
                        {{"id": r2[pk_attr], "version": 2, "value": "PastedTwo"}},
                    ],
                }},
            )
            assert bp.status_code == 200, bp.text
            assert bp.json()["updated"] == 2
            # FIND-044: Date in_list & exact filter coercion + invalid-type bulk-paste HTTP 422 guard
            for df in tbl.get("date_attrs", [])[:1]:
                d_dist = client.get(f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/distinct/{{df}}")
                assert d_dist.status_code == 200, d_dist.text
                d_vals = d_dist.json()["values"]
                assert d_vals
                d_in = client.get(
                    f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
                    params={{"filter[0][field]": df, "filter[0][type]": "in_list", "filter[0][value]": f'["{{d_vals[0]}}"]'}},
                )
                assert d_in.status_code == 200, d_in.text
                assert d_in.json()["last_row"] == 2
                d_eq = client.get(
                    f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
                    params={{"filter[0][field]": df, "filter[0][type]": "=", "filter[0][value]": d_vals[0]}},
                )
                assert d_eq.status_code == 200, d_eq.text
                assert d_eq.json()["last_row"] == 2
            for nf in tbl.get("numeric_attrs", [])[:1]:
                bad_bp = client.post(
                    f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/bulk-paste",
                    json={{"field": nf, "items": [{{"id": r1[pk_attr], "version": 3, "value": "not-a-number"}}]}},
                )
                assert bad_bp.status_code == 422, bad_bp.text
            stale_bp = client.post(
                f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/bulk-paste",
                json={{"field": bf, "items": [{{"id": r1[pk_attr], "version": 1, "value": "StaleShouldFail"}}]}},
            )
            assert stale_bp.status_code == 409, stale_bp.text
            # Stale version must fail closed with HTTP 409
            stale_bd = client.post(
                f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/bulk-delete",
                json={{"items": [{{"id": r1[pk_attr], "version": 2}}]}},
            )
            assert stale_bd.status_code == 409
            bd = client.post(
                f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/bulk-delete",
                json={{"items": [{{"id": r1[pk_attr], "version": 3}}, {{"id": r2[pk_attr], "version": 3}}]}},
            )
            assert bd.status_code == 200, bd.text
            assert bd.json()["deleted"] == 2
        else:
            bd = client.post(
                f"{{MOUNT_PREFIX}}/api/tables/{{slug}}/bulk-delete",
                json={{"items": [{{"id": r1[pk_attr], "version": r1["version"]}}, {{"id": r2[pk_attr], "version": r2["version"]}}]}},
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
        assert set(actions) >= {{"CREATE", "UPDATE", "DELETE"}}

    # 6. Verify CSRF guard rejects mismatched double-submit cookie vs header
    client.cookies.set("mig_csrf", "valid-token")
    csrf_bad = client.post(
        f"{{MOUNT_PREFIX}}/api/tables/{{slug}}",
        json=tbl["sample_create"],
        headers={{"X-CSRF-Token": "wrong-token"}},
    )
    assert csrf_bad.status_code == 403
    client.cookies.clear()
'''
    )


def generate_phase2_tests(ir: dict[str, Any]) -> str:
    app_info = ir["app"]
    slug = app_info["slug"]
    domain = app_info["domain"]
    prefix = app_info["mount_prefix"]
    forms = [
        {
            "slug": f["slug"],
            "resolved_table_slug": f.get("resolved_table_slug"),
            "layout_mode": f.get("layout_mode", "grid"),
            "default_view": f.get("default_view", 0),
            "detail_pane_hidden": bool(f.get("detail_pane_hidden", False)),
            "is_continuous": bool(f.get("is_continuous", False)),
            "navigation_buttons": bool(f.get("navigation_buttons", True)),
            "has_tabs": bool(f.get("tabs")),
        }
        for f in ir.get("objects", {}).get("forms", [])
    ]
    queries = [q["slug"] for q in ir.get("objects", {}).get("queries", [])]
    reports = [r["slug"] for r in ir.get("objects", {}).get("reports", [])]
    macros = [
        m["slug"]
        for m in ir.get("objects", {}).get("macros", [])
        if not m.get("is_startup_macro")
    ]

    return (
        GEN_HEADER
        + f'''"""Automated Phase 2 Contract Tests verifying generated forms, queries, reports, macros & UI_MACRO_NOTES."""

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

from app.domains.{domain}.{slug} import (
    models_gen,
    router_gen,
)

MOUNT_PREFIX = "{prefix}"
FORM_SLUGS: list[dict[str, Any]] = {pprint.pformat(forms, width=100, sort_dicts=False)}
QUERY_SLUGS: list[str] = {pprint.pformat(queries, width=100, sort_dicts=False)}
REPORT_SLUGS: list[str] = {pprint.pformat(reports, width=100, sort_dicts=False)}
MACRO_SLUGS: list[str] = {pprint.pformat(macros, width=100, sort_dicts=False)}


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    os.environ["APP_ENV"] = "test"
    os.environ["AUTH_MODE"] = "dev_bypass"

    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={{"check_same_thread": False}},
        poolclass=StaticPool,
        execution_options={{"schema_translate_map": {{models_gen.SCHEMA_NAME: None}}}},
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
    resp = client.get(f"{{MOUNT_PREFIX}}/forms/{{finfo['slug']}}")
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
        assert f'id="grid-form-{{fslug}}" class="tabulator"' in html
    elif finfo["default_view"] == 5 and finfo["resolved_table_slug"]:
        if finfo.get("detail_pane_hidden"):
            assert "mig-split-pane-form" not in html
        else:
            assert "mig-split-form" in html
        assert 'layout: "fitDataFill"' in html
        assert f'id="grid-form-{{fslug}}" class="tabulator"' in html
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

    partial = client.get(f"{{MOUNT_PREFIX}}/forms/{{finfo['slug']}}", headers={{"HX-Request": "true"}})
    assert partial.status_code == 200
    assert "<!DOCTYPE html>" not in partial.text

    # FIND-041: Verify bound form POST /forms/<slug>/<pk>/delete passes expected_version (no HTTP 500)
    if finfo["default_view"] == 0 and finfo["resolved_table_slug"] and finfo.get("allow_edits", True):
        tslug = finfo["resolved_table_slug"]
        tmeta = router_gen.TABLE_META.get(tslug)
        if tmeta and not tmeta["readonly"]:
            sample_payload: dict[str, Any] = {{}}
            for c in tmeta["columns"]:
                if c["is_pk"] or c["is_identity"] or c["nullable"]:
                    continue
                if c["py_type"] == "str":
                    sample_payload[c["attr_name"]] = "FormDeleteProbe"
                elif c["py_type"] == "int":
                    sample_payload[c["attr_name"]] = 1
                else:
                    sample_payload[c["attr_name"]] = "1"
            cr = client.post(f"{{MOUNT_PREFIX}}/api/tables/{{tslug}}", json=sample_payload)
            if cr.status_code == 201:
                pk_val = cr.json()[tmeta["pk_attr"]]
                ver_val = cr.json().get("version", 1)
                dr = client.post(
                    f"{{MOUNT_PREFIX}}/forms/{{fslug}}/{{pk_val}}/delete",
                    data={{"version": str(ver_val)}},
                )
                assert dr.status_code == 200, dr.text
                assert "Record deleted." in dr.text


@pytest.mark.parametrize("qslug", QUERY_SLUGS)
def test_generated_query_views(client: TestClient, qslug: str) -> None:
    resp = client.get(f"{{MOUNT_PREFIX}}/queries/{{qslug}}")
    assert resp.status_code == 200
    assert "factory-theme.css" in resp.text
    assert "mig-page-header" not in resp.text


@pytest.mark.parametrize("rslug", REPORT_SLUGS)
def test_generated_report_web_print_and_excel(client: TestClient, rslug: str) -> None:
    resp = client.get(f"{{MOUNT_PREFIX}}/reports/{{rslug}}")
    assert resp.status_code == 200
    assert "factory-theme.css" in resp.text
    assert "Export Excel" not in resp.text

    print_resp = client.get(f"{{MOUNT_PREFIX}}/reports/{{rslug}}/print")
    assert print_resp.status_code == 200
    assert "factory-print.css" in print_resp.text

    pdf_resp = client.get(f"{{MOUNT_PREFIX}}/reports/{{rslug}}/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.content[:5] == b"%PDF-"

    xlsx_resp = client.get(f"{{MOUNT_PREFIX}}/reports/{{rslug}}/export.xlsx")
    assert xlsx_resp.status_code == 200
    assert xlsx_resp.content[:2] == b"PK"


@pytest.mark.parametrize("mslug", MACRO_SLUGS)
def test_generated_macro_rbac_and_view(client: TestClient, mslug: str) -> None:
    denied = client.get(f"{{MOUNT_PREFIX}}/macros/{{mslug}}", headers={{"X-Dev-Roles": "viewer"}})
    assert denied.status_code == 403
    allowed = client.get(f"{{MOUNT_PREFIX}}/macros/{{mslug}}", headers={{"X-Dev-Roles": "editor"}})
    assert allowed.status_code == 200
    assert "factory-theme.css" in allowed.text


def test_ui_macro_notes_generated() -> None:
    notes = Path(__file__).resolve().parents[1] / "UI_MACRO_NOTES.md"
    assert notes.is_file()
    assert "UI Macro Notes" in notes.read_text(encoding="utf-8")


def test_external_data_feature_gates_and_local_folder_specs(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Isolate host local folder spec storage into tmp_path (zero DB tables)
    monkeypatch.setenv("EXTERNAL_DATA_SPEC_DIR", str(tmp_path))

    cfg_resp = client.get(f"{{MOUNT_PREFIX}}/external-data/config")
    assert cfg_resp.status_code == 200
    cfg_body = cfg_resp.json()["config"]
    assert cfg_body["enabled"] is True

    # Default-enabled Export & Saved Exports pages render cleanly
    exp_page = client.get(f"{{MOUNT_PREFIX}}/external-data/export?format=csv")
    assert exp_page.status_code == 200
    assert "External Data" in exp_page.text

    # Default-disabled opt-in function (export_xml) fails closed with HTTP 403
    if not cfg_body["functions"].get("export_xml"):
        xml_denied = client.get(f"{{MOUNT_PREFIX}}/external-data/export?format=xml")
        assert xml_denied.status_code == 403

    # Save an Export Spec to local folder, download it, run it, and delete it (with double-submit CSRF)
    csrf_hdrs = {{"X-CSRF-Token": exp_page.cookies.get("mig_csrf", "")}}
    first_tbl = next(iter(router_gen.TABLE_META.keys()), None)
    if first_tbl:
        save_resp = client.post(
            f"{{MOUNT_PREFIX}}/external-data/saved/exports/save",
            data={{"name": "CI Test Export", "object_type": "table", "object_slug": first_tbl, "format": "csv"}},
            headers=csrf_hdrs,
        )
        assert save_resp.status_code == 200
        assert (tmp_path / router_gen.APP_SLUG / "saved_exports" / "ci_test_export.export.json").is_file()

        dl_resp = client.get(f"{{MOUNT_PREFIX}}/external-data/saved/exports/ci_test_export/download")
        assert dl_resp.status_code == 200
        assert dl_resp.json()["slug"] == "ci_test_export"

        run_resp = client.post(f"{{MOUNT_PREFIX}}/external-data/saved/exports/ci_test_export/run", headers=csrf_hdrs)
        assert run_resp.status_code == 200
        assert "text/csv" in run_resp.headers["content-type"]

        del_resp = client.post(f"{{MOUNT_PREFIX}}/external-data/saved/exports/ci_test_export/delete", headers=csrf_hdrs)
        assert del_resp.status_code == 200
        assert not (tmp_path / router_gen.APP_SLUG / "saved_exports" / "ci_test_export.export.json").exists()


def test_design_inspector_table_query_health_and_feature_gates(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    cfg_resp = client.get(f"{{MOUNT_PREFIX}}/design/config")
    assert cfg_resp.status_code == 200
    cfg_body = cfg_resp.json()["config"]
    assert cfg_body["enabled"] is True
    assert cfg_body["features"]["live_data_health"] is True

    first_tbl = next(iter(router_gen.TABLE_META.keys()), None)
    if first_tbl:
        td = client.get(f"{{MOUNT_PREFIX}}/design/tables/{{first_tbl}}")
        assert td.status_code == 200
        assert "Read-Only (ASM-05)" in td.text
        assert "mig-design-field-table" in td.text
        td_part = client.get(f"{{MOUNT_PREFIX}}/design/tables/{{first_tbl}}", headers={{"HX-Request": "true"}})
        assert td_part.status_code == 200
        assert "<!DOCTYPE html>" not in td_part.text

        # Seed at least 1 row into first_tbl (when writable) so Live Data Health proves real non-null metrics
        tmeta = router_gen.TABLE_META[first_tbl]
        seeded_row = False
        if not tmeta.get("readonly"):
            seed_payload: dict[str, Any] = {{}}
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
            cr = client.post(f"{{MOUNT_PREFIX}}/api/tables/{{first_tbl}}", json=seed_payload)
            seeded_row = cr.status_code == 201

        # Live Data Health defaults ON for editor+, blocked (403) for viewer
        h_viewer = client.get(
            f"{{MOUNT_PREFIX}}/design/tables/{{first_tbl}}/health", headers={{"X-Dev-Roles": "viewer"}}
        )
        assert h_viewer.status_code == 403
        h_editor = client.get(
            f"{{MOUNT_PREFIX}}/design/tables/{{first_tbl}}/health", headers={{"X-Dev-Roles": "editor"}}
        )
        assert h_editor.status_code == 200
        assert "Total Rows:" in h_editor.text
        if seeded_row:
            assert "Total Rows: <strong>0</strong>" not in h_editor.text
            assert "Required!" not in h_editor.text

    # Verify EVERY query's Design View & nested JOIN invariants (FIND-081)
    for qslug, qmeta in router_gen.QUERY_DESIGN_META.items():
        qd = client.get(f"{{MOUNT_PREFIX}}/design/queries/{{qslug}}")
        assert qd.status_code == 200
        assert "Design Grid (QBE)" in qd.text
        assert "SQL View (Read-Only)" in qd.text
        design_ir = qmeta.get("design") or {{}}
        src_names = {{s.get("name") for s in (design_ir.get("sources") or [])}}
        for j in design_ir.get("joins") or []:
            assert j.get("left_source") in src_names, f"Unknown join left_source in {{qslug}}: {{j}}"
            assert j.get("right_source") in src_names, f"Unknown join right_source in {{qslug}}: {{j}}"
            assert str(j.get("on_expr") or "").upper().count(" ON ") == 0, f"Stacked ON clauses in {{qslug}}: {{j}}"

    # Runtime JSON kill-switch via DESIGN_INSPECTOR_CONFIG_PATH fails closed with HTTP 403
    override_file = tmp_path / "di_off.json"
    override_file.write_text('{{"enabled": false}}', encoding="utf-8")
    monkeypatch.setenv("DESIGN_INSPECTOR_CONFIG_PATH", str(override_file))
    if first_tbl:
        assert client.get(f"{{MOUNT_PREFIX}}/design/tables/{{first_tbl}}").status_code == 403
'''
    )

