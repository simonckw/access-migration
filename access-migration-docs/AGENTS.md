---
doc_id: AGENTS-001
tier: 1
status: Proposed
owner: Lead Architect
supersedes: []
depends_on:
  - docs/00-governance/00-doc-index-and-ripple-map.md
  - docs/00-governance/03-oss-license-and-security-policy.md
  - docs/00-governance/04-program-assumptions-register.md
ai_load_trigger: Always (session start)
ci_gate: all
---

# AGENTS.md — MS Access Migration Factory Control Plane

This repository houses the industrialized **Migration Factory** for reimplementing **200+ Microsoft Access databases** onto domain-grouped **FastAPI + HTMX + Tabulator**, **OceanBase Enterprise HTAP (v4.3/v4.4 Oracle Wire-Protocol Mode)** *(replacing MySQL, Trino, Cloudera Iceberg, and Apache Ranger; developed & tested during Months 1–3 on **Oracle Database 23ai Free Docker** [`container-registry.oracle.com/database/free` / `gvenzl/oracle-free`, PDB `FREEPDB1`, `:1521`] via **`python-oracledb` Thin Mode** + SQLAlchemy `oracle+oracledb://`, then switched to OceanBase Oracle Mode ODP `:2883` at Month +3)*, **Valkey + Celery**, **WeasyPrint 70.x + Typst + `openpyxl`**, and **Existing Fully-Licensed Corporate S3 Object Storage (`boto3`)** under a strictly **IT-implemented requirements model** (zero end-user ad-hoc queries, zero self-service BI/Tableau, and zero end-user design tools, while retaining Tabulator data grids and Excel download/upload — *see `GOV-004` `ASM-01`–`ASM-06`*).

## Non-Negotiable Prohibitions

1. **Read-Only Legacy Exports:** Never edit, reformat, or delete source artifacts under `legacy_exports/` (except the automated credential scrubber during Stage 2).
2. **Zero Plaintext Secrets:** Never commit `.env` files, `UID=`/`PWD=`/`Password=` strings, or live ODBC/AD credentials. Run `scrub_legacy_secrets.py` before Git commit or AI inspection.
3. **OSI-Approved OSS Licenses Only (In-House Use):** Because all migrated applications are strictly internal/in-house with no external sale or distribution (`ASM-02`), both permissive (`MIT`, `Apache-2.0`, `UPL-1.0`, `BSD-2-Clause`, `BSD-3-Clause`, `0BSD`, `ISC`, `PSF-2.0`) and OSI-approved copyleft (`GPL`, `LGPL`, `AGPL`, `MPL-2.0`, `EPL-2.0`) packages are allowed (`GOV-003`). **Blocked:** source-available/proprietary licenses (`SSPL`, `RSALv2`, `BSL`, `Elastic`), archived `MinIO`, EOL `Redis 7.2 RS` / source-available `Redis 7.4+`, `Apache Superset`, `Enterprise Tableau` (eliminated from migration stack per `ASM-05`), deprecated `cx_Oracle`, retired `PyMySQL`/`MySQL`/`Trino`/`Cloudera`/`Ranger`/`Ozone` (`ASM-04`), `DuckDB`, and low-code platforms (`Appsmith`/`Budibase`/`ToolJet`/`NocoDB`/`Directus`).
4. **No Raw SQL Writes & No End-User Ad-Hoc Queries or Design Tools (`ASM-05`):** All OLTP reads/writes and reports flow strictly through IT-authored FastAPI services enforcing OIDC RBAC, Pydantic validation, HTTP `409 Conflict` optimistic locking (`VERSION`), and `AUDIT_FIELD_LOG`. **Never** expose ad-hoc SQL query builders, end-user DBeaver/ODC credentials, self-service BI tools, or user-editable view/form/report designers (`user_saved_views`). *(Note: Tabulator operational data grids with inline/bulk editing and controlled `openpyxl` Excel download/upload are NOT "design" and ARE retained per `SPEC-04`.)*
5. **Governed IT-Authored Reporting & RLS (`AREA-06`):** All operational reports, crosstabs/pivots, Excel downloads, and PDFs (`WeasyPrint`/`Typst`) are IT-implemented inside FastAPI, routing analytical/columnstore workloads through `SVC_FASTAPI_RO` (`BI_OLAP` Resource Group) and enforcing row-level scoping & column masking via FastAPI RBAC + OceanBase `DBMS_RLS` (VPD) views.
6. **Immutable Accepted ADRs:** Never silently overwrite an `Accepted` ADR in `docs/02-adrs/`. Log field discoveries in `docs/06-operations-and-templates/03-findings-and-errata-log.md` first.
7. **Golden Template First:** In Stage 4c, build/review the Navigation Pane + simplest form & grid first and stop for human sign-off before customizing remaining forms.
8. **Deterministic Compiler First (`regenerate_app.py`):** Always run `python3 scripts-ref/regenerate_app.py` after Stage 2 secret scrubbing to generate `APP_IR.json`, `SCHEMA_MAPPING.json`, `*_gen.py`, `ui_shell/` templates, `UI_MACRO_NOTES.md`, `app/main.py`, and `alembic.ini` deterministically. **Never hand-edit `*_gen.py` files**—place all custom/AI code below `# === CUSTOM_EXTENSIONS ===` in facade/service files and record exclusions/overrides in `ir_overrides.json`.
9. **Structured Live MS Access Side-by-Side Verification When `windows-mcp` Is Connected (`TOOL-05` / `FIND-036B`):** During Stages 4c, 4d, and 5, if `windows-mcp` is configured (running on Windows host via `python -m windows_mcp serve --transport streamable-http --host 127.0.0.1 --port 9000 --no-control` with `opencv-python` and WSL2 `networkingMode=mirrored`), first author a **structured, component-deduplicated Live Parity Validation Plan** (`TOOL-05` Sec. 2.1 / `MIGRATION_PLAN.md` Sec. 8) synthesized from framework and database knowledge to cover all distinct functions without repeating identical component checks, then ask the user to open a disposable copy of the original MS Access database in Windows, execute the plan side-by-side against the FastAPI re-implementation, fix discrepancies before sign-off, and record results in `LIVE_ACCESS_PARITY.md`. **Always release `windows-mcp` desktop control (`ControlStatus(release=True)`) and disconnect when a task/validation session finishes or before prompting the user for permission/input, and reconnect `windows-mcp` when resuming side-by-side validation; retry/reconnect if it becomes unresponsive after the user disconnects it from Windows (`TOOL-05` / `FIND-072`).**
10. **Continuous Pipeline Improvement & Upstream Root-Cause Rule (`GOV-001` / `FIND-052`):** Whenever a user reports missing original MS Access functionality **or** you discover any defect, fidelity gap, or friction during re-implementation, **always diagnose the upstream factory cause before applying a one-off local patch**: (a) check `legacy_exports/` (`TOOL-01` Sec. 5) to see whether useful `msaccess-vcs-addin` metadata/files exist that are not yet being consumed, and (b) check whether the deterministic scripts (`scripts/analyze_access_export.py`, `scripts/parse_access_ir.py`, `scripts/generate_from_ir.py`), shared `ui_shell/`, or central playbooks/specs have a bug or gap. If the fix is reusable across future databases, explain the root cause and **ask the user for permission to fix it in the central repo (`access-migration-docs`), log it in `OPS-03`, and regenerate via `regenerate_app.py`**—never silently mutate central scripts or Tier 1–3 docs without user permission, and never bury reusable factory fixes inside a single app's custom files.

## Documentation Root Resolution (Per-Database Workspaces & Multi-Harness)

- When working inside the central docs repo (`~/access-migration/access-migration-docs/`), load files directly under `docs/`.
- Each MS Access database has its own self-contained workspace under `~/access-migration/<database_name>/` (initialized via `~/access-migration/init-db-project.sh`): it reads central docs via `docs-ref/`, runs shared automation via `scripts-ref/`, inherits shared templates/CSS/JS via `ui-shell-ref/` (`SPEC-07`), exposes all stage `SKILL.md` playbooks via `.agents/skills/` (Antigravity, OpenCode, DeepSeek Harness) and `.agents/plugins.json` (Antigravity), links central rules via `FACTORY_AGENTS.md` + `opencode.json`, stores scrubbed `msaccess-vcs-addin` v5.1 exports under `legacy_exports/`, stages local-table CSVs in gitignored `data_csv/` with a root `load_access_data.py` symlink (auto-discovering `data_csv/` + `SCHEMA_MAPPING.json`), targets schema `ACCESS_<NORMALIZED_MS_ACCESS_DATABASE_NAME>` (`SPEC-01` Sec. 0), and houses its re-implementation under `app/domains/<domain>/<database_name>/`.
- **Zero-Question Workspace Defaults:** Inside a per-database workspace, **never stop to ask the user for `db_slug`, `domain`, `oceanbase_tenant`, `owner`, AD groups, or PII/RLS settings**—infer `db_slug` automatically from the current workspace folder name (`basename "$PWD"`, lowercase snake_case), default `domain` to `general_services`, and retain `ASM-06` dev defaults (`ob_tenant_01`, `tbd_owner`, `deferred_for_prod`). Always create new per-database workspaces via `~/access-migration/init-db-project.sh <database_name>` (do not copy skeleton folders manually).
- **Context Hygiene:** `docs/01-architecture/Enterprise_MS_Access_Migration_Architecture.md` and `docs/00-governance/ms_access_migration_documentation_plan.md` are historical baseline documents—skip them during routine Stages 2–5 execution.

## Repository Map

- `docs/00-governance/` — Doc index, update protocol, portfolio triage charter, OSS/security policy, program assumptions register (`GOV-004`)
- `docs/01-architecture/` — Reference architecture, tech stack BOM, Oracle Dev -> OceanBase Oracle Mode HTAP scale, BI integration, security/audit
- `docs/02-adrs/` — Structured MADR architecture decision records (`AREA-01`–`AREA-08`, `AREA-10`, `AREA-11`)
- `docs/03-component-specs/` — Canonical MS Access translation specs (Oracle/OceanBase tables, SQL dialect, forms, reports, VBA/COM)
- `docs/04-factory-tooling/` — Extraction runners, manifest schemas, CLI scaffolder, CI/CD gates
- `docs/05-stage-playbooks/` — Invokable stage `SKILL.md` playbooks (Stages 2–5 + Archetype 4 exception track)
- `docs/06-operations-and-templates/` — SRE/DR runbook & Month +3 switchover drill, data remediation SOP, findings log, per-app templates

## Progressive Disclosure Routing (Load Only What Your Task Needs)

| Current Task / Stage | Load These Documents |
| :--- | :--- |
| **Doc updates / governance / assumptions** | `docs/00-governance/00-doc-index-and-ripple-map.md`, `01-human-ai-doc-update-protocol.md`, `04-program-assumptions-register.md` |
| **Stage 2 — Export, Triage & Manifest *(Entry Stage)*** | `docs/05-stage-playbooks/stage-2-export-and-inventory/SKILL.md`, `docs/00-governance/02-program-charter-and-triage.md`, `docs/04-factory-tooling/01-extraction-and-secret-scrubbing.md`, `02-manifest-and-mapping-contracts.md`, `06-windows-workstation-setup.md` |
| **Stage 3 — Oracle/OceanBase Schema, ETL & `DBMS_RLS`** | `docs/05-stage-playbooks/stage-3-schema-etl-and-rls/SKILL.md`, `docs/01-architecture/03-hosting-topology-and-oceanbase-scale.md`, `docs/03-component-specs/01-tables-types-collations-and-etl.md` |
| **Stage 4a — Queries & Oracle/OceanBase HTAP Routing** | `docs/05-stage-playbooks/stage-4a-queries-and-htap-routing/SKILL.md`, `docs/03-component-specs/03-queries-and-sql-dialect-rules.md`, `docs/01-architecture/04-oceanbase-htap-reporting-and-isolation.md` |
| **Stage 4b — VBA & Services** | `docs/05-stage-playbooks/stage-4b-vba-and-python-services/SKILL.md`, `docs/03-component-specs/06-vba-macros-and-com-replacements.md`, `docs/01-architecture/05-security-identity-and-audit.md` |
| **Stage 4c — Forms & Datasheets** | `docs/05-stage-playbooks/stage-4c-forms-and-datasheets/SKILL.md`, `docs/03-component-specs/04-forms-datasheets-and-bulk-edits.md`, `docs/03-component-specs/07-ui-design-system-and-style-contract.md`, `docs/04-factory-tooling/03-scaffolder-and-golden-template.md`, `docs/04-factory-tooling/05-live-access-ui-parity-windows-mcp.md` |
| **Stage 4d — Reports, PDF & Excel Exports** | `docs/05-stage-playbooks/stage-4d-reports-pdf-and-exports/SKILL.md`, `docs/03-component-specs/05-reports-weasyprint-typst-and-excel.md`, `docs/03-component-specs/07-ui-design-system-and-style-contract.md`, `docs/04-factory-tooling/05-live-access-ui-parity-windows-mcp.md`, `docs/02-adrs/AREA-06-it-authored-reporting-and-rls-policy.md`, `AREA-07-dual-pdf-weasyprint-and-typst.md` |
| **Stage 5 — UAT & Cutover** | `docs/05-stage-playbooks/stage-5-uat-cutover-and-archive/SKILL.md`, `docs/04-factory-tooling/04-ci-cd-and-verification-gates.md`, `docs/04-factory-tooling/05-live-access-ui-parity-windows-mcp.md`, `docs/06-operations-and-templates/02-data-remediation-and-adoption-sop.md` |
| **Archetype 4 Exceptions** | `docs/05-stage-playbooks/exception-archetype-4/SKILL.md` |

## Required Verification & CI Gate Commands

```bash
# Run all 5 blocking factory CI gates in one command (from ~/access-migration/<database_name>/):
./scripts-ref/run_ci_gates.sh .

# Or invoke individual gates directly:
# 1. Secret & credential scan
python3 scripts-ref/scrub_legacy_secrets.py --check legacy_exports/

# 2. Manifest, OceanBase Oracle-mode & Unified Portal policy gate
python3 scripts-ref/export_manifests.py --root . --validate-only

# 3. OSI-approved OSS license compliance gate
pip-licenses --fail-on="SSPL;RSAL;BSL;Elastic;Proprietary;UNKNOWN"

# 4. Data parity & SQL live EXPLAIN PLAN gate (Oracle Dev Months 1–3 / OceanBase Oracle Mode Month +3)
python3 scripts-ref/parity_check.py --mapping app/domains/<domain>/<slug>/SCHEMA_MAPPING.json --source-dir <src_csv> --target-dir <tgt_csv>
pytest tests/test_queries.py

# 5. Services, forms, PDF, lint & static typing gate
pytest tests/
ruff check .
mypy app/
```
