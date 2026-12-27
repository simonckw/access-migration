"""Canonical APP_IR.json builder, SCHEMA_MAPPING.json emitter, and CLI entrypoint."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
from pathlib import Path
from typing import Any

from .forms import (
    _extract_document_tabs_enabled,
    _parse_nav_pane_categories,
    parse_forms_ir,
)
from .naming import to_oracle_ident, to_pascal_case, to_slug
from .queries import _build_where_used_map, parse_queries_ir
from .reports import parse_reports_ir
from .tables import parse_relations, parse_table_sql, parse_table_xml
from .vba_macros import parse_macros_ir, parse_vba_ir


def scan_object_catalog(
    exports_dir: Path,
    local_tables: list[dict[str, Any]],
    overrides: dict[str, Any],
) -> dict[str, list[dict[str, Any]]]:
    excl_queries = {x.lower() for x in overrides.get("exclude_queries", [])}
    excl_forms = {x.lower() for x in overrides.get("exclude_forms", [])}
    excl_reports = {x.lower() for x in overrides.get("exclude_reports", [])}
    pdf_tracks: dict[str, str] = {k.lower(): v for k, v in overrides.get("pdf_tracks", {}).items()}

    queries_ir = [
        q
        for q in parse_queries_ir(exports_dir, local_tables)
        if q["legacy_name"].lower() not in excl_queries and q["slug"] not in excl_queries
    ]
    forms_ir = [
        f
        for f in parse_forms_ir(exports_dir, local_tables, queries_ir, overrides=overrides)
        if f["legacy_name"].lower() not in excl_forms and f["slug"] not in excl_forms
    ]
    reports_ir = []
    for r in parse_reports_ir(exports_dir, local_tables, queries_ir):
        if r["legacy_name"].lower() in excl_reports or r["slug"] in excl_reports:
            continue
        track_override = pdf_tracks.get(r["slug"]) or pdf_tracks.get(r["legacy_name"].lower())
        if track_override in ("weasyprint", "typst"):
            r["pdf_track"] = track_override
        reports_ir.append(r)

    macros_ir = parse_macros_ir(exports_dir)
    vba_procs = parse_vba_ir(exports_dir)

    modules: list[dict[str, Any]] = []
    mod_dir = exports_dir / "modules"
    if mod_dir.is_dir():
        for bf in sorted(list(mod_dir.glob("*.bas")) + list(mod_dir.glob("*.cls"))):
            lines = [ln for ln in bf.read_text(encoding="utf-8-sig", errors="replace").splitlines() if ln.strip()]
            modules.append(
                {
                    "legacy_name": bf.stem,
                    "kind": bf.suffix.lstrip("."),
                    "loc": len(lines),
                    "source_file": bf.relative_to(exports_dir).as_posix(),
                }
            )

    return {
        "tables": [
            {
                "legacy_name": tbl["legacy_name"],
                "slug": tbl["slug"],
                "target_table": tbl["target_table"],
                "label": tbl["legacy_name"],
                "readonly": tbl["readonly"],
                "min_role": "viewer",
            }
            for tbl in local_tables
        ],
        "queries": queries_ir,
        "forms": forms_ir,
        "reports": reports_ir,
        "macros": macros_ir,
        "modules": modules,
        "vba_procedures": vba_procs,
    }

def build_ir(
    exports_dir: Path,
    *,
    app_slug: str,
    domain: str,
    tenant: str,
    exclude_attachments: bool,
    overrides: dict[str, Any],
) -> dict[str, Any]:
    tbldefs_dir = exports_dir / "tbldefs"
    if not tbldefs_dir.is_dir():
        raise FileNotFoundError(f"tbldefs/ directory not found under {exports_dir}")

    excluded_tables = {t.lower() for t in overrides.get("exclude_tables", [])}
    excluded_col_pairs = {c.lower() for c in overrides.get("exclude_columns", [])}
    readonly_tables = {t.lower() for t in overrides.get("readonly_tables", [])}
    table_renames: dict[str, str] = overrides.get("table_renames", {})

    # Collect local tables (XML preferred, SQL fallback) and linked-table JSONs
    xml_by_stem = {p.stem: p for p in sorted(tbldefs_dir.glob("*.xml"))}
    sql_by_stem = {p.stem: p for p in sorted(tbldefs_dir.glob("*.sql"))}
    json_by_stem = {p.stem: p for p in sorted(tbldefs_dir.glob("*.json"))}

    external_odbc_links: list[dict[str, Any]] = []
    split_access_links: list[dict[str, Any]] = []
    local_tables: list[dict[str, Any]] = []
    used_target_tables: set[str] = set()

    all_stems = sorted(set(xml_by_stem) | set(sql_by_stem) | set(json_by_stem))
    for stem in all_stems:
        if stem.lower().startswith(("msys", "~tmp", "usys")):
            continue
        if stem.lower() in excluded_tables:
            continue

        # Check linked-table metadata JSON first if no XML/SQL exists
        if stem in json_by_stem and stem not in xml_by_stem and stem not in sql_by_stem:
            try:
                jobj = json.loads(json_by_stem[stem].read_text(encoding="utf-8-sig", errors="replace"))
                items = jobj.get("Items", jobj)
                conn = str(items.get("Connect", ""))
                if conn.upper().startswith("ODBC;"):
                    external_odbc_links.append(
                        {
                            "legacy_table": items.get("Name", stem),
                            "source_dsn": "<REDACTED_DSN_NAME>",
                            "sync_method": "dblink_or_oms",
                            "target_oceanbase_schema": "REF_EXTERNAL",
                            "target_oceanbase_table": to_oracle_ident(stem, suffix="TBL"),
                        }
                    )
                    continue
                if ";DATABASE=" in conn.upper():
                    db_match = re.search(r"(?i);DATABASE=([^;]+)", conn)
                    backend_path = db_match.group(1).strip() if db_match else ""
                    backend_clean = backend_path[4:] if backend_path.lower().startswith("rel:") else backend_path
                    backend_basename = re.split(r"[\\/]", backend_clean)[-1] if backend_clean else ""
                    backend_stem = re.sub(r"(?i)\.(accdb|mdb|accde|mde)$", "", backend_basename)
                    backend_norm = re.sub(r"[^A-Za-z0-9]+", "_", backend_stem).strip("_").upper()
                    linked_overrides = overrides.get("linked_backend_schemas") or {}
                    target_backend_schema = (
                        linked_overrides.get(backend_path)
                        or linked_overrides.get(backend_basename)
                        or (f"ACCESS_{backend_norm}"[:60].rstrip("_") if backend_norm else "ACCESS_LINKED_BACKEND")
                    )
                    src_tbl_name = str(items.get("SourceTableName", stem))
                    split_access_links.append(
                        {
                            "legacy_table": items.get("Name", stem),
                            "source_table_name": src_tbl_name,
                            "backend_db_path": backend_path,
                            "backend_db_name": backend_basename,
                            "target_oceanbase_schema": target_backend_schema,
                            "target_oceanbase_table": to_oracle_ident(src_tbl_name, suffix="TBL"),
                        }
                    )
                    continue
            except json.JSONDecodeError:
                pass

        parsed = (
            parse_table_xml(xml_by_stem[stem], exclude_attachments=exclude_attachments)
            if stem in xml_by_stem
            else parse_table_sql(sql_by_stem[stem], exclude_attachments=exclude_attachments)
        )

        # Apply user column exclusions from overrides
        if excluded_col_pairs:
            kept_cols = []
            for col in parsed["columns"]:
                key = f"{parsed['legacy_name']}.{col['legacy_name']}".lower()
                if key in excluded_col_pairs:
                    parsed["excluded_columns"].append(
                        {"legacy_column": col["legacy_name"], "reason": "Excluded via ir_overrides.json"}
                    )
                else:
                    kept_cols.append(col)
            parsed["columns"] = kept_cols

        target_tbl = (
            to_oracle_ident(table_renames[parsed["legacy_name"]], suffix="TBL")
            if parsed["legacy_name"] in table_renames
            else to_oracle_ident(parsed["legacy_name"], suffix="TBL")
        )
        base_tt = target_tbl
        idx_num = 2
        while target_tbl in used_target_tables:
            target_tbl = f"{base_tt}_{idx_num}"
            idx_num += 1
        used_target_tables.add(target_tbl)

        # Ensure every table has a primary key (SPEC-01 Sec. 4)
        pk_cols = [c["target_col"] for c in parsed["columns"] if c["is_pk"]]
        synthetic_pk = False
        if not pk_cols:
            synthetic_pk = True
            syn_col: dict[str, Any] = {
                "legacy_name": "ID",
                "target_col": "ID",
                "attr_name": "id",
                "label": "ID",
                "jet_type": "autonumber",
                "access_type": "AutoNumber (Synthetic PK)",
                "oracle_type": "NUMBER(19) GENERATED BY DEFAULT AS IDENTITY",
                "sa_type": "BigInteger",
                "py_type": "int",
                "max_length": None,
                "nullable": False,
                "is_pk": True,
                "is_identity": True,
                "boolean_neg1_to_1": False,
                "is_free_text": False,
                "append_only": False,
                "default_value": None,
                "validation_rule": None,
                "validation_text": None,
                "row_source_type": None,
                "row_source": None,
                "value_list": [],
                "column_width_twips": None,
                "width_px": 90,
                "min_width_px": 85,
                "column_order": 0,
                "column_hidden": False,
                "ordinal_position": -1,
            }
            parsed["columns"].insert(0, syn_col)
            pk_cols = ["ID"]

        # Determine rtrim_columns (short text VARCHAR2 <= 128 CHAR)
        rtrim_cols = [
            c["target_col"]
            for c in parsed["columns"]
            if c["is_free_text"] and c["max_length"] is not None and c["max_length"] <= 128
        ]

        # Build clean non-PK secondary indexes (deduplicated by target columns)
        legacy_to_target = {c["legacy_name"]: c["target_col"] for c in parsed["columns"]}
        clean_indexes: list[dict[str, Any]] = []
        # Oracle/OceanBase forbids duplicate indexes on the exact same column list (ORA-01408),
        # including secondary Access indexes duplicating the Primary Key column list (e.g. Filters.ID).
        seen_idx_col_tuples: set[tuple[str, ...]] = {tuple(pk_cols)} if pk_cols else set()
        for idx in parsed["indexes"]:
            if idx["primary"]:
                continue
            tcols = [legacy_to_target[lc] for lc in idx["legacy_columns"] if lc in legacy_to_target]
            if not tcols:
                continue
            col_tuple = tuple(tcols)
            if col_tuple in seen_idx_col_tuples:
                continue
            seen_idx_col_tuples.add(col_tuple)
            idx_name = f"IX_{target_tbl[:20]}_{'_'.join(tcols)[:24]}".upper()[:48]
            clean_indexes.append(
                {
                    "name": idx_name,
                    "columns": tcols,
                    "unique": bool(idx["unique"]),
                }
            )

        local_tables.append(
            {
                "legacy_name": parsed["legacy_name"],
                "slug": to_slug(parsed["legacy_name"]),
                "target_table": target_tbl,
                "model_name": to_pascal_case(target_tbl),
                "source_type": 1,
                "synthetic_pk": synthetic_pk,
                "pk_columns": pk_cols,
                "has_version_column": True,
                "columnstore_enabled": False,
                "readonly": parsed["legacy_name"].lower() in readonly_tables,
                "rtrim_columns": rtrim_cols,
                "columns": parsed["columns"],
                "excluded_columns": parsed["excluded_columns"],
                "mvf_columns": parsed["mvf_columns"],
                "indexes": clean_indexes,
                "foreign_keys": [],
                "table_validation_rule": parsed["table_validation_rule"],
                "table_validation_text": parsed["table_validation_text"],
            }
        )

    # Resolve relations/*.json into table foreign_keys & widen FK types to NUMBER(19) when referencing NUMBER(19) PKs
    tbl_by_legacy = {t["legacy_name"].lower(): t for t in local_tables}
    relations = parse_relations(exports_dir)
    for rel in relations:
        parent = tbl_by_legacy.get(rel["parent_legacy_table"].lower())
        child = tbl_by_legacy.get(rel["child_legacy_table"].lower())
        if not parent or not child:
            continue
        parent_cols = {c["legacy_name"].lower(): c for c in parent["columns"]}
        child_cols = {c["legacy_name"].lower(): c for c in child["columns"]}
        fk_pairs = []
        for f in rel["fields"]:
            pc = parent_cols.get(f["parent_col"].lower())
            cc = child_cols.get(f["child_col"].lower())
            if pc and cc:
                # SPEC-01: Widen Long Integer FK referencing NUMBER(19) PK to NUMBER(19)
                if "NUMBER(19)" in pc["oracle_type"] and cc["sa_type"] == "Integer":
                    nn = "" if cc["nullable"] else " NOT NULL"
                    cc["oracle_type"] = f"NUMBER(19){nn}"
                    cc["sa_type"] = "BigInteger"
                fk_pairs.append(
                    {
                        "child_col": cc["target_col"],
                        "parent_table": parent["target_table"],
                        "parent_col": pc["target_col"],
                    }
                )
        if fk_pairs:
            child["foreign_keys"].append(
                {
                    "name": f"FK_{child['target_table'][:18]}_{fk_pairs[0]['child_col'][:18]}".upper()[:48],
                    "parent_table": parent["target_table"],
                    "parent_legacy_table": parent["legacy_name"],
                    "columns": fk_pairs,
                    "on_delete": "CASCADE" if rel["cascade_delete"] else "SET NULL",
                }
            )

    # Build multi_value_fields list
    mvf_entries: list[dict[str, Any]] = []
    for tbl in local_tables:
        pk0 = tbl["pk_columns"][0]
        for mc in tbl["mvf_columns"]:
            col_ident = to_oracle_ident(mc["legacy_column"], suffix="VAL")
            mvf_entries.append(
                {
                    "legacy_table": tbl["legacy_name"],
                    "legacy_column": mc["legacy_column"],
                    "junction_table": f"{tbl['target_table']}_{col_ident}_MAP"[:56],
                    "parent_fk": f"{tbl['target_table']}_{pk0}"[:56],
                    "value_fk": f"{col_ident}_VALUE"[:56],
                }
            )

    default_schema = f"ACCESS_{re.sub(r'[^A-Za-z0-9]+', '_', app_slug).strip('_').upper()}"[:60].rstrip("_")
    schema_name = str(overrides.get("schema_name") or default_schema)
    catalog = scan_object_catalog(exports_dir, local_tables, overrides)
    display_name = str(overrides.get("display_name") or " ".join(w.capitalize() for w in app_slug.split("_")))

    default_ext_funcs = {
        "import_excel": True,
        "import_csv": True,
        "import_xml": False,
        "import_html": False,
        "export_excel": True,
        "export_csv": True,
        "export_pdf": True,
        "export_xml": False,
        "export_word": False,
        "export_html": False,
        "export_email": False,
        "saved_imports": True,
        "saved_exports": True,
    }
    ext_ov_raw = overrides.get("external_data")
    ext_ov: dict[str, Any] = ext_ov_raw if isinstance(ext_ov_raw, dict) else {}
    ext_funcs = dict(default_ext_funcs)
    if isinstance(ext_ov.get("functions"), dict):
        for fk, fv in ext_ov["functions"].items():
            if fk in ext_funcs:
                ext_funcs[fk] = bool(fv)
    external_data_cfg = {
        "enabled": bool(ext_ov.get("enabled", True)),
        "spec_storage_mode": str(ext_ov.get("spec_storage_mode") or "hybrid"),
        "server_spec_dir": str(ext_ov.get("server_spec_dir") or "./local_specs"),
        "max_import_rows": int(ext_ov.get("max_import_rows", 10000)),
        "max_export_rows": int(ext_ov.get("max_export_rows", 50000)),
        "functions": ext_funcs,
        "import_allowed_tables": list(ext_ov.get("import_allowed_tables") or ["*"]),
        "export_allowed_objects": list(ext_ov.get("export_allowed_objects") or ["*"]),
    }

    default_di_features = {
        "table_design": True,
        "query_design": True,
        "query_active_sql": True,
        "query_legacy_sql": True,
        "where_used": True,
        "live_data_health": True,
    }
    di_ov_raw = overrides.get("design_inspector")
    di_ov: dict[str, Any] = di_ov_raw if isinstance(di_ov_raw, dict) else {}
    di_feats = dict(default_di_features)
    if isinstance(di_ov.get("features"), dict):
        for fk, fv in di_ov["features"].items():
            if fk in di_feats:
                di_feats[fk] = bool(fv)
    design_inspector_cfg = {
        "enabled": bool(di_ov.get("enabled", True)),
        "min_role": str(di_ov.get("min_role") or "viewer").lower(),
        "features": di_feats,
        "live_health_min_role": str(di_ov.get("live_health_min_role") or "editor").lower(),
        "max_health_scan_rows": int(di_ov.get("max_health_scan_rows", 100000)),
        "health_timeout_seconds": int(di_ov.get("health_timeout_seconds", 5)),
        "hide_tables": list(di_ov.get("hide_tables") or []),
        "hide_queries": list(di_ov.get("hide_queries") or []),
        "hide_min_max_columns": list(di_ov.get("hide_min_max_columns") or []),
    }
    where_used = _build_where_used_map(local_tables, catalog)

    document_tabs_enabled = _extract_document_tabs_enabled(exports_dir, overrides)
    nav_pane_cfg = _parse_nav_pane_categories(exports_dir, local_tables, catalog, overrides)

    # Extract vbe-references.json, tdmacros/ (and legacy tmacros/), imexspecs/, dbs-properties.json metadata, and append-only fields (FIND-051, FIND-066)
    vbe_references: list[dict[str, Any]] = []
    vbe_refs_path = exports_dir / "vbe-references.json"
    if vbe_refs_path.is_file():
        try:
            vr_items = (json.loads(vbe_refs_path.read_text(encoding="utf-8-sig", errors="replace")).get("Items") or {})
            if isinstance(vr_items, dict):
                for rname, rmeta in vr_items.items():
                    if isinstance(rmeta, dict):
                        vbe_references.append(
                            {
                                "name": str(rname),
                                "guid": str(rmeta.get("GUID") or ""),
                                "version": str(rmeta.get("Version") or ""),
                                "is_external_com": str(rname).lower() not in {"vba", "access", "stdole", "dao", "adodb"},
                            }
                        )
        except (ValueError, TypeError):
            pass

    data_macros: list[dict[str, Any]] = []
    seen_data_macro_tables: set[str] = set()
    for tmacros_dir in (exports_dir / "tdmacros", exports_dir / "tmacros"):
        if not tmacros_dir.is_dir():
            continue
        for f in sorted(tmacros_dir.iterdir()):
            if not f.is_file() or f.stem in seen_data_macro_tables:
                continue
            seen_data_macro_tables.add(f.stem)
            events: list[str] = []
            try:
                dm_text = f.read_text(encoding="utf-8-sig", errors="replace")
                events = sorted(set(re.findall(r'Event="([^"]+)"', dm_text)))
            except OSError:
                pass
            entry: dict[str, Any] = {
                "table": f.stem,
                "source_file": f.relative_to(exports_dir).as_posix(),
            }
            if events:
                entry["events"] = events
            data_macros.append(entry)
    imex_dir = exports_dir / "imexspecs"
    imex_specs: list[dict[str, str]] = (
        [
            {"name": f.stem, "source_file": f.relative_to(exports_dir).as_posix()}
            for f in sorted(imex_dir.iterdir())
            if f.is_file()
        ]
        if imex_dir.is_dir()
        else []
    )
    dbs_meta: dict[str, Any] = {}
    dbs_props_path = exports_dir / "dbs-properties.json"
    if dbs_props_path.is_file():
        try:
            d_items = (json.loads(dbs_props_path.read_text(encoding="utf-8-sig", errors="replace")).get("Items") or {})
            if isinstance(d_items, dict):
                for pk, ok in (
                    ("AppTitle", "app_title"),
                    ("ANSI Query Mode", "ansi_query_mode"),
                    ("Default Zoom Level", "default_zoom_level"),
                    ("QueryTimeout", "query_timeout"),
                ):
                    ent = d_items.get(pk)
                    if isinstance(ent, dict) and ent.get("Value") not in (None, ""):
                        dbs_meta[ok] = ent.get("Value")
        except (ValueError, TypeError):
            pass

    append_only_columns: list[dict[str, str]] = [
        {
            "table_slug": tbl["slug"],
            "legacy_table": tbl["legacy_name"],
            "attr_name": col["attr_name"],
            "legacy_column": col["legacy_name"],
        }
        for tbl in local_tables
        for col in tbl["columns"]
        if col.get("append_only")
    ]

    if not overrides.get("display_name") and dbs_meta.get("app_title"):
        display_name = str(dbs_meta["app_title"])

    return {
        "ir_version": "3.1",
        "generated_at": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "app": {
            "slug": app_slug,
            "display_name": display_name,
            "domain": domain,
            "mount_prefix": f"/apps/{domain}/{app_slug}",
            "wire_protocol_mode": "oracle",
            "oceanbase_tenant": tenant,
            "oceanbase_schema": schema_name,
            "document_tabs": document_tabs_enabled,
            "startup_form": str(overrides.get("startup_form") or "").strip() or None,
            "startup_preference": (
                overrides.get("startup_preference")
                if isinstance(overrides.get("startup_preference"), dict)
                else None
            ),
            "dbs_properties": dbs_meta,
        },
        "nav_pane": nav_pane_cfg,
        "external_data": external_data_cfg,
        "design_inspector": design_inspector_cfg,
        "where_used": where_used,
        "tables": local_tables,
        "append_only_columns": append_only_columns,
        "multi_value_fields": mvf_entries,
        "external_odbc_links": external_odbc_links,
        "split_access_links": split_access_links,
        "vbe_references": vbe_references,
        "data_macros": data_macros,
        "imex_specs": imex_specs,
        "objects": catalog,
    }


def emit_schema_mapping(ir: dict[str, Any]) -> dict[str, Any]:
    """Convert APP_IR.json into a valid TMPL-02 SCHEMA_MAPPING.json."""
    tables_map: dict[str, Any] = {}
    for tbl in ir["tables"]:
        cols_map: dict[str, Any] = {}
        for col in tbl["columns"]:
            if tbl["synthetic_pk"] and col["target_col"] == "ID" and col["ordinal_position"] == -1:
                continue
            cols_map[col["legacy_name"]] = {
                "target_col": col["target_col"],
                "access_type": col["access_type"],
                "oracle_type": col["oracle_type"],
                "boolean_neg1_to_1": col["boolean_neg1_to_1"],
                "date_truncation_notes": None,
            }
        tables_map[tbl["legacy_name"]] = {
            "target_table": tbl["target_table"],
            "source_type": tbl["source_type"],
            "synthetic_pk": tbl["synthetic_pk"],
            "pk_columns": tbl["pk_columns"],
            "has_version_column": tbl["has_version_column"],
            "columnstore_enabled": tbl["columnstore_enabled"],
            "rtrim_columns": tbl["rtrim_columns"],
            "auto_increment_next": None,
            "columns": cols_map,
        }
    return {
        "schema_version": "2.0",
        "app_slug": ir["app"]["slug"],
        "domain": ir["app"]["domain"],
        "wire_protocol_mode": ir["app"]["wire_protocol_mode"],
        "oceanbase_tenant": ir["app"]["oceanbase_tenant"],
        "oceanbase_schema": ir["app"]["oceanbase_schema"],
        "generated_at": ir["generated_at"],
        "tables": tables_map,
        "multi_value_fields": ir["multi_value_fields"],
        "split_access_links": ir["split_access_links"],
        "external_odbc_links": ir["external_odbc_links"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Deterministically parse msaccess-vcs-addin v5.1 exports into APP_IR.json (+ SCHEMA_MAPPING.json)."
    )
    parser.add_argument("--exports-dir", type=Path, default=Path("legacy_exports"), help="Path to legacy_exports/")
    parser.add_argument("--slug", type=str, help="App slug (defaults to normalized current folder name)")
    parser.add_argument("--domain", type=str, default="general_services", help="Business domain (default: general_services)")
    parser.add_argument("--tenant", type=str, default="ob_tenant_01", help="OceanBase tenant (default: ob_tenant_01)")
    parser.add_argument(
        "--fail-on-attachments",
        action="store_true",
        help="Fail instead of excluding ASM-01 Attachment/OLE columns",
    )
    parser.add_argument("--overrides", type=Path, help="Optional ir_overrides.json path")
    parser.add_argument("--out", type=Path, help="Output APP_IR.json path")
    parser.add_argument("--emit-schema-mapping", type=Path, help="Optional output SCHEMA_MAPPING.json path")
    args = parser.parse_args()

    slug = args.slug or to_slug(Path.cwd().name)
    overrides: dict[str, Any] = {}
    if args.overrides and args.overrides.exists():
        overrides = json.loads(args.overrides.read_text(encoding="utf-8"))

    ir = build_ir(
        args.exports_dir.resolve(),
        app_slug=slug,
        domain=args.domain,
        tenant=args.tenant,
        exclude_attachments=not args.fail_on_attachments,
        overrides=overrides,
    )

    out_path = args.out or (Path("app") / "domains" / args.domain / slug / "APP_IR.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(ir, indent=2) + "\n", encoding="utf-8")
    print(
        f"Wrote APP_IR.json (v{ir['ir_version']}): {out_path} "
        f"({len(ir['tables'])} tables, {len(ir['objects']['queries'])} queries, "
        f"{len(ir['objects']['forms'])} forms, {len(ir['objects']['reports'])} reports, "
        f"{len(ir['objects']['macros'])} macros, {len(ir['objects']['vba_procedures'])} VBA procs)"
    )

    if args.emit_schema_mapping:
        sm = emit_schema_mapping(ir)
        args.emit_schema_mapping.parent.mkdir(parents=True, exist_ok=True)
        args.emit_schema_mapping.write_text(json.dumps(sm, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote SCHEMA_MAPPING.json: {args.emit_schema_mapping}")

    return 0

