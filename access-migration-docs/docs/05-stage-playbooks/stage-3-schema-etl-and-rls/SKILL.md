---
name: stage-3-schema-etl-and-rls
description: Use during Stage 3 of the MS Access Migration Factory to generate Oracle Dev / OceanBase Oracle-Mode schemas, run deterministic ETL, verify parity, and emit DBMS_RLS & Resource Group SQL policies.
doc_id: SKILL-03
tier: 4
status: Proposed
owner: SRE / DBA Lead
supersedes: []
depends_on:
  - docs/00-governance/04-program-assumptions-register.md
  - docs/01-architecture/03-hosting-topology-and-oceanbase-scale.md
  - docs/02-adrs/AREA-01-identity-and-db-accounts.md
  - docs/02-adrs/AREA-03-oceanbase-oracle-mode-and-shared-pooling.md
  - docs/02-adrs/AREA-04-oceanbase-htap-isolation-and-dblinks.md
  - docs/03-component-specs/01-tables-types-collations-and-etl.md
  - docs/04-factory-tooling/02-manifest-and-mapping-contracts.md
ai_load_trigger: Stage 3 execution (Oracle/OceanBase Oracle-mode DDL, ETL, and DBMS_RLS security SQL)
ci_gate: alembic upgrade head + python3 scripts-ref/parity_check.py + python3 scripts-ref/export_manifests.py --validate-only
---

# SKILL-03 — Stage 3: Oracle / OceanBase Schema Generation, Deterministic ETL & `DBMS_RLS` Policies

> **Workspace Path Note:** When executing inside a per-database workspace (`~/access-migration/<database_name>/`), resolve central documentation paths under `docs/` via `docs-ref/` and shared scripts via `scripts-ref/`.

Use this playbook to generate the **`ACCESS_<NORMALIZED_MS_ACCESS_DATABASE_NAME>`** schema on **Oracle Database (Months 1–3 development)** and **OceanBase Enterprise Oracle Mode (Month +3 switchover)** using `python-oracledb` Thin Mode, execute deterministic ETL (local tables only — migrate split Access backends separately once into their own `ACCESS_<BACKEND>` schemas per `SPEC-01` Sec. 0), verify full parity, and emit portable **`DBMS_RLS` (VPD)** & Resource Group SQL policies *(assumes no BLOB/Attachment/OLE columns per `GOV-004` `ASM-01`)*.

## Prerequisites & Inputs
- Completed Stage 2 (`MIGRATION_PLAN.md`, validated `migration_manifest.json`, scrubbed exports under `legacy_exports/`).
- Target Oracle Dev PDB (`:1521`) during Months 1–3, or OceanBase Enterprise Oracle-mode tenant ODP (`:2883`, TLS enabled, `OLTP_TP` and `BI_OLAP` Resource Groups) at Month +3.

## Procedure
1. **Run the Deterministic IR Compiler (`scripts-ref/regenerate_app.py`) First:**
   - Run one command to produce `APP_IR.json`, `SCHEMA_MAPPING.json`, `ir_overrides.json`, `models_gen.py`, `migrations/versions/0001_initial_schema_gen.py`, `schemas_gen.py`, `nav_registry_gen.py`, `queries_gen.py` (`FIND-019`), `crud_service_gen.py`, `services/report_service_gen.py`, `services/vba_stubs_gen.py`, `router_gen.py` (`ui_shell/` `SPEC-07` + CSRF), `UI_MACRO_NOTES.md`, standalone `app/main.py`, `alembic.ini`, `alembic/env.py`, and contract tests with zero LLM drift (`TOOL-03` Sec. 1a):
     ```bash
     python3 scripts-ref/regenerate_app.py
     ```
   - **Never hand-edit `*_gen.py`.** Adjust exclusions, read-only tables, or renames in `ir_overrides.json` and re-run `regenerate_app.py`; place custom extensions below `# === CUSTOM_EXTENSIONS ===` in facade/service files.
2. **Verify SQLAlchemy 2.0 Models, Validation Rules & Alembic Migration:**
   - Review `models_gen.py` / `models.py` (`__table_args__ = {"schema": "ACCESS_<NORMALIZED_DB_NAME>"}`, shared tenant/PDB `Engine`/`QueuePool` via `oracle+oracledb://`, `AREA-03`), `schemas_gen.py` (deterministic `ValidationRule`/`ValidationText` Pydantic validators and `DefaultValue` literals from `tbldefs/*.xml`, `FIND-051`), and `migrations/versions/0001_initial_schema_gen.py`.
   - Check `UI_MACRO_NOTES.md` Section 3 (`APP_IR.json -> append_only_columns` and `data_macros`) to scaffold timestamped history log migrations for any `AppendOnly=1` columns and plan SQLAlchemy/service ports for any `tdmacros/` table data macros.
   - Confirm `AUDIT_FIELD_LOG` hooks and zero non-portable Oracle OS packages (`UTL_FILE`, `UTL_HTTP`).
   - Run `pytest app/domains/<domain>/<slug>/tests/test_generated_phase1.py` and validate `alembic upgrade head` against Oracle Dev (Months 1–3) and OceanBase Enterprise Oracle Mode at Month +3.
3. **Run Deterministic Data ETL & Parity Check (`SPEC-01` Sec. 6):**
   - **Step A — Extract source CSVs (Local Tables Only) into `./data_csv/`:** Extract **local tables only** (`TableDef.Connect = ""`; skip all linked tables — split Access backends are opened and exported directly once into their own `ACCESS_<BACKEND>` schema) into **`./data_csv/`** (gitignored) using the generic MS Access Add-In (`AccessMigrationDataExporter.accda`) or `scripts\windows\export_access_data.ps1`.
   - **Step B — Load, resync identity sequences & verify parity in one command** (`load_access_data.py` is symlinked at the project root and auto-discovers `./app/domains/<domain>/<slug>/SCHEMA_MAPPING.json`, `./data_csv/`, and the local Oracle Dev DSN; pass `--dsn` for OceanBase Oracle Mode `:2883` at Month +3):
     ```bash
     .venv/bin/python load_access_data.py --truncate --verify
     ```
     *(Use `--dry-run` to validate CSV transforms offline, `--source-dir <dir>` or `--mapping <path>` to override defaults, `--disable-fks` for cyclic FKs, or `--emit-obloader-dir <dir>` to emit pre-transformed target CSVs for OceanBase `OBLOADER --direct` on rare 1M+ row tables.)*
4. **Emit `DBMS_RLS` & Resource Group Policy SQL + Gather Stats:**
   - Run `python3 scripts-ref/export_manifests.py --root . --emit-ob-policies ob_policies/` to generate portable `ob_policy_<slug>.sql` (`DBMS_RLS.ADD_POLICY`, masking views `V_<SLUG>_RPT_*`, `SVC_FASTAPI_RO` view-only `GRANT SELECT`, and `BI_OLAP` Resource Group mapping).
   - Gather optimizer statistics (`DBMS_STATS.GATHER_SCHEMA_STATS('ACCESS_<NORMALIZED_DB_NAME>')`).

## Mandatory Exit Criteria
- [ ] `alembic upgrade head` passes cleanly on Oracle Dev (Months 1–3) and OceanBase Enterprise Oracle Mode (Month +3).
- [ ] `scripts-ref/parity_check.py` achieves 100% row-count, `NUMBER(19,4)` sum, null, and boolean parity (signed JSON report committed).
- [ ] Confirmed zero Attachment/OLE/BLOB columns (`GOV-004` `ASM-01`).
- [ ] `ob_policy_<slug>.sql` passes CI Gate #2.
