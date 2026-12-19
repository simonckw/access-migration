---
doc_id: TOOL-02
tier: 3
status: Proposed
owner: Lead Architect
supersedes: []
depends_on:
  - docs/02-adrs/AREA-06-it-authored-reporting-and-rls-policy.md
  - docs/02-adrs/AREA-08-factory-cli-and-manifests.md
  - docs/03-component-specs/01-tables-types-collations-and-etl.md
ai_load_trigger: Stage 2, Stage 3
ci_gate: python scripts/export_manifests.py --validate-only
---

# TOOL-02 — Declarative Manifest & Mapping Contracts

This document specifies the five machine-validated data contracts that bind code scaffolding, **OceanBase Enterprise HTAP** provisioning, Oracle/OceanBase `DBMS_RLS` & Resource Group security policies, Corporate S3 archival/PDF prefixes, IT-authored reporting, and the **Unified App Portal** catalog together across all 200+ migrations (`ASM-04`, `ASM-05`).

## 1. `migration_manifest.json` (Schema v2.0 — `migration_manifest.schema.json`)

Every migrated application owns `app/domains/<domain>/<slug>/migration_manifest.json`. It is the single declarative source of truth validated by `scripts/export_manifests.py --validate-only` (CI Gate #2).

### Field Specification

| Section / Field | Type | Required | Rules & Governance Constraints |
| :--- | :--- | :---: | :--- |
| `schema_version` | string | Yes | Must be `"2.0"` |
| `app.slug` | string | Yes | Globally unique lowercase snake/kebab slug (`^[a-z0-9][a-z0-9_]{1,40}$`) |
| `app.display_name` | string | Yes | Human-readable application title |
| `app.domain` | enum | Yes | One of: `finance`, `supply_chain`, `hr`, `compliance`, `operations`, `sales`, `rnd`, `general_services` |
| `app.archetype` | integer | Yes | `1`, `2`, `3`, or `4` (Archetype `0` retires without app manifest) |
| `app.criticality_tier` | enum | Yes | `tier_1_sox`, `tier_2_operational`, `tier_3_departmental` |
| `app.business_owner_sam` | string | Yes | AD `sAMAccountName` of accountable business owner |
| `database.oceanbase_tenant` | enum | Yes | Target domain-aligned OceanBase Oracle-mode tenant (`ob_tenant_01`..`04`, mapped 1:1 to Oracle Dev PDBs during Months 1–3) |
| `database.schema_name` | string | Yes | Strictly `ACCESS_<NORMALIZED_MS_ACCESS_DATABASE_NAME>` (`^ACCESS_[A-Z0-9_]{1,53}$`, e.g. `ACCESS_SALES_DATA_BE`) so every migrated Access schema is easily identifiable, avoids collisions with non-Access schemas, and resolves split-backend links deterministically (`SPEC-01` Sec. 0). *(Legacy `DB_<SLUG>` accepted only for pre-existing pilot apps.)* |
| `database.bi_resource_group` | string | Yes | OceanBase `DBMS_RESOURCE_MANAGER` group for BI/reporting (default `"BI_OLAP"`) |
| `database.external_oracle_dblinks` | array[string] | Yes | Read-only `CREATE DATABASE LINK` names for external Oracle reference systems |
| `database.synced_reference_schemas` | array[string] | Yes | Read-only Oracle/OceanBase schemas synced from non-Oracle external DBMS via OMS/ETL (e.g., `REF_SQLSERVER_ERP`) |
| `storage.s3_prefix` | string \| null | Yes | Corporate S3 prefix (`s3://<corp-bucket>/<domain>/<slug>/`) for generated PDFs, Typst cache, and archives (`ASM-04`) |
| `security.security_status` | enum | Yes | `"deferred_for_prod"` (default during Stages 2–4d dev/test per `ASM-06`) \| `"prod_ready"` (mandatory for Stage 5 production cutover via `--prod`) |
| `security.pii_rls_reviewed` | boolean | Yes | `false` while deferred in dev; MUST be `true` under `--prod` after InfoSec/Owner PII, `column_masking`, and `DBMS_RLS` sign-off |
| `security.ad_groups` | object | Yes | Maps `admin`, `editor`, `viewer` roles to AD security groups (placeholder `GRP_APP_*` allowed in dev; confirmed corporate groups required under `--prod`) |
| `security.row_level_scoping.enabled` | boolean | Yes | `true` if row-level security (OceanBase RLS view + FastAPI scope filter) applies |
| `security.row_level_scoping.filter_expression` | string \| null | Cond. | Required when `enabled == true` (e.g., `cost_center IN (...)`) |
| `security.column_masking` | array[object] | Yes | List of `{table, column, mask_type}` entries (`MASK_SHOW_LAST_4`, `MASK_HASH`, `MASK_NULL`); `[]` if none |
| `reporting.enabled` | boolean | Yes | `true` if the app exposes IT-authored report views, Excel downloads, or PDF exports (`AREA-06`, `ASM-05`) |
| `reporting.source_layer` | enum | Yes | `"oceanbase_ro_view"` \| `"oceanbase_olap_mv"` \| `"oltp_rowstore"` (apps with RLS or column masking MUST use `"oceanbase_ro_view"` governed views) |
| `reporting.excel_download_enabled` | boolean | Yes | `true` if `openpyxl` Excel download is enabled (`SPEC-05`) |
| `reporting.excel_upload_enabled` | boolean | Yes | `true` if controlled `openpyxl` Excel upload round-trip is enabled (`SPEC-04`) |
| `reporting.pdf_engines` | array[enum] | Yes | Subset of `["weasyprint", "typst"]` (`[]` if no paginated PDF reports) |
| `legacy_source` | object | Yes | `{original_path, retirement_date, archive_s3_uri}` |

### CI-Enforced `ASM-04` / `ASM-05` Manifest Invariants
`scripts/export_manifests.py --validate-only` **HARD-FAILS** if:
- Any retired stack key appears (`tableau`, `superset`, `trino`, `cloudera`, `ozone_prefix`, `minio`, `user_saved_views`).
- `database.wire_protocol_mode != "oracle"` or `database.bi_resource_group != "BI_OLAP"`.
- `security.row_level_scoping.enabled == true` without a non-empty `filter_expression`.
- An app with `row_level_scoping.enabled == true` or non-empty `column_masking` sets `reporting.source_layer == "oceanbase_olap_mv"` instead of governed `"oceanbase_ro_view"` (preventing unmasked/unscoped materialized views from bypassing `DBMS_RLS`).
- **Production Cutover Gate (`--validate-only --prod`, `ASM-06`):** Additionally **HARD-FAILS** if `security.security_status != "prod_ready"`, `security.pii_rls_reviewed != true`, or `app.business_owner_sam` is still a placeholder (`""`, `"tbd_owner"`, `"deferred_prod"`). During Stages 2–4d dev/test, omit `--prod` so placeholder owner/AD/PII settings never block engineering progress.

## 2. `SCHEMA_MAPPING.json` Contract (`TMPL-02`)

Instantiated in Stage 3 from `docs/06-operations-and-templates/templates/SCHEMA_MAPPING.template.json` and consumed deterministically by ETL scripts, `transpile_access_sql.py` (`SPEC-03`), and `scripts/parity_check.py`.

**Mandatory Top-Level Sections:**
- `app_slug`, `oceanbase_tenant`, `oceanbase_schema`, `generated_at`
- `tables`: Mapping of legacy Access table names -> `{target_table, source_type (1|6), synthetic_pk (bool), pk_columns, rtrim_columns, columnstore_enabled (bool), columns: {legacy_col: {target_col, access_type, oceanbase_type, boolean_neg1_to_1 (bool), date_truncation_notes}}}`
- `multi_value_fields`: List of `{legacy_table, legacy_column, junction_table, parent_fk, value_fk}`
- `split_access_links`: List of `{legacy_table, source_table_name, backend_db_name, target_oceanbase_schema ("ACCESS_<NORMALIZED_BACKEND_DB_NAME>"), target_oceanbase_table}` — populated from `;DATABASE=...` links in `tbldefs/*.json` so frontends resolve separately migrated backend schemas deterministically without duplicating DDL or CSV exports.
- `external_odbc_links`: List of `{legacy_table, source_dsn, sync_method ("oms"|"etl"|"external_table"), target_oceanbase_schema, target_oceanbase_table}`
  *(Per `GOV-004` `ASM-01`, no `attachments_and_ole` section is included; if any database surfaces BLOB/Attachment/OLE columns, halt and update `ASM-01`.)*

## 3. Platform Registry (`db_platform_registry`)

`scripts/export_manifests.py` synchronizes all validated manifests into the central platform metadata schema `db_platform_registry` (hosted on `ob_tenant_01`):
- `registered_apps`: `(slug, domain, archetype, criticality_tier, oceanbase_tenant, schema_name, bi_resource_group, reporting_source_layer, status, cutover_at)`
- `app_ad_group_bindings`: `(slug, role_name, ad_group_dn)`
- `app_cutover_audit`: `(slug, stage, parity_report_uri, approved_by, approved_at)`

Domain monolith startup checks verify that every mounted FastAPI sub-router matches an active entry in `db_platform_registry`.

## 4. Oracle / OceanBase Security Policy SQL Export (`--emit-ob-policies`)

`scripts/export_manifests.py --emit-ob-policies` renders deterministic Oracle-mode SQL/PLSQL DDL files (`ob_policy_<slug>.sql`) portable across **Oracle 23ai Free Docker (Months 1–3)** and **OceanBase Enterprise Oracle Mode (Month +3)**:
- Registers **`DBMS_RLS.ADD_POLICY`** row-level security predicates driven by `SYS_CONTEXT('USERENV', 'CLIENT_IDENTIFIER')` (populated per checked-out FastAPI reporting connection via `DBMS_SESSION.SET_IDENTIFIER`).
- Creates governed reporting/masking views (`ACCESS_<SLUG>.V_<SLUG>_RPT_*`) applying declared `column_masking` rules and grants `SELECT` to `SVC_FASTAPI_RO` strictly on governed views.
- Binds `SVC_FASTAPI_RO` to the `BI_OLAP` Resource Group (`DBMS_RESOURCE_MANAGER`) on OceanBase so heavy reports/exports never starve `OLTP_TP`.

No DBA hand-edits view grants in production; all security policy changes flow through PR-reviewed `migration_manifest.json` updates.

## 5. Unified App Portal Catalog Export (`--emit-portal-catalog`)

`scripts/export_manifests.py --emit-portal-catalog <out/portal_catalog.json>` aggregates all validated `migration_manifest.json` files across one or more batch repositories (repeatable `--root <path>`) into a single deterministic `portal_catalog.json` (schema v2.0) published to Valkey or Corporate S3 during CI/CD:

- **Per-App Catalog Entry:** `{slug, display_name, domain, archetype, entry_type ("oltp_web_app" | "reporting_hub"), criticality_tier, business_owner_sam, status, mount_path ("/apps/<domain>/<slug>/"), allowed_ad_groups, ad_groups, oceanbase_tenant, schema_name, rls_enabled, reporting}`.
- **Portal Consumption:** The Unified App Portal (`/` and `/portal/nav`, `AREA-02`, `SPEC-04`) filters `apps` at request time by intersecting each entry's `allowed_ad_groups` with the signed-in user's AD group memberships from the Valkey OIDC session, ensuring users see only the migrated databases and IT-authored reporting hubs they are permitted to access.
