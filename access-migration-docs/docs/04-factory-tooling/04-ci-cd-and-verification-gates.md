---
doc_id: TOOL-04
tier: 3
status: Proposed
owner: QA / Tooling Lead
supersedes: []
depends_on:
  - docs/00-governance/03-oss-license-and-security-policy.md
  - docs/02-adrs/AREA-03-oceanbase-oracle-mode-and-shared-pooling.md
  - docs/02-adrs/AREA-06-it-authored-reporting-and-rls-policy.md
  - docs/02-adrs/AREA-07-dual-pdf-weasyprint-and-typst.md
  - docs/04-factory-tooling/01-extraction-and-secret-scrubbing.md
  - docs/04-factory-tooling/02-manifest-and-mapping-contracts.md
ai_load_trigger: Stages 2–5 (before opening or merging any PR)
ci_gate: All 5 Blocking Factory CI Gates
---

# TOOL-04 — CI/CD Pipeline & The 5 Mandatory Factory Verification Gates

Every pull request in the **MS Access Migration Factory**—whether authored by an engineer or an AI coding agent—must pass all **five blocking CI gates** plus documentation frontmatter validation. No PR may merge with skipped or bypassed gates.

## 1. Summary of the 5 Blocking CI Gates

| Gate # | Gate Name | Exact Command(s) | Blocking Failure Conditions |
| :---: | :--- | :--- | :--- |
| **Gate 1** | **Secret & Credential Gate** | `python3 scripts-ref/scrub_legacy_secrets.py --check .` | Any `.env` file, unredacted `PWD=` / `Password=` / ODBC credential string, private key, or token in source, exports, or tests |
| **Gate 2** | **OceanBase & Reporting Policy Gate (`ASM-04`–`ASM-06`)** | `python3 scripts-ref/export_manifests.py --root . --validate-only` *(add `--prod` at Stage 5 cutover)* | Invalid `migration_manifest.json` v2.0 schema, duplicate `slug`/`schema_name`, `wire_protocol_mode != "oracle"`, `row_level_scoping`/`column_masking` paired with unscoped `oceanbase_olap_mv`, lingering `tableau`/`superset`/`trino`/`cloudera`/`ozone`/`user_saved_views` config, or (under `--prod`) `security_status != "prod_ready"`, `pii_rls_reviewed != true`, or placeholder `business_owner_sam` |
| **Gate 3** | **OSS License Compliance Gate** | `pip-licenses --fail-on="SSPL;RSAL;BSL;Elastic;Proprietary;UNKNOWN"` (+ `./scripts-ref/run_ci_gates.sh` dependency scan) | Any non-OSS source-available, proprietary, or unknown license (`nocodb`, `directus`, source-available `redis>=7.4`), archived `minio`, deprecated `cx_Oracle`, retired `pymysql`/`trino`/`apache-superset`/`tableauserverclient`, low-code platforms (`tooljet`, `budibase`, `appsmith`), or `weasyprint<70.0`. *(OSI-approved permissive and copyleft licenses + `oracledb` + `boto3` + `openpyxl` are allowed per `GOV-003`, `ASM-04`, `ASM-05`.)* |
| **Gate 4** | **SQL, Schema & Data Parity Gate** | `alembic upgrade head` (Oracle Dev / OceanBase Oracle Mode) + `python3 scripts-ref/parity_check.py` + `pytest tests/test_queries.py` | Alembic failure, non-portable Oracle-only packages (`UTL_FILE`/`UTL_HTTP`), MySQL-only `DELETE JOIN` syntax, unhandled `'' IS NULL` check, failed `EXPLAIN PLAN`, row-count/sum/null/boolean parity mismatch, or missing PK/`VERSION` column |
| **Gate 5** | **Logic, UI, PDF & Static Quality Gate** | `pytest tests/test_services.py tests/test_ui_routes.py tests/test_pdf_reports.py` + `ruff check .` + `mypy app/` | Failed VBA golden rounding/logic tests, missing OIDC/RBAC/CSRF/`422`/`409`/`audit_field_log` assertions, failed `pypdf`/`pypdfium2` PDF checks, missing WeasyPrint SSRF `url_fetcher` test, or any `ruff`/`mypy` error |

*(Run all applicable batch gates together via `./scripts-ref/run_ci_gates.sh .`. Documentation PRs inside `access-migration-docs` additionally run `python3 scripts/validate_doc_frontmatter.py` to enforce the 8-key YAML frontmatter schema, JSON template syntax, and cross-document `depends_on` integrity defined in `GOV-001`.)*

## 2. Ephemeral CI Service Topology

GitHub Actions / GitLab CI spins up ephemeral containers matching target protocol versions:
- **Oracle Database 23ai Free Docker (`container-registry.oracle.com/database/free:latest` or `gvenzl/oracle-free:latest`, `FREEPDB1`, Months 1–3)** -> **OceanBase Enterprise Oracle Mode UAT/CI (Month +3)** tested identically via `python-oracledb` Thin Mode (`oracle+oracledb://`). *(Public `oceanbase/oceanbase-ce` Docker is MySQL-mode only and cannot run Oracle-mode CI.)*
- **Valkey 8.1 / 9.x** for session and Celery integration tests.
- **Mocked `boto3` (`moto` / stub)** or dev Corporate S3 test prefix for PDF caching and archival tests (never archived MinIO CE).

## 3. Stage-by-Stage Gate Activation Matrix

| Migration Stage | Mandatory Gates Before Stage Exit |
| :--- | :--- |
| **Stage 2 (Export & Inventory)** | Gate 1 (Secret scan on scrubbed Access exports) + Gate 2 (initial `migration_manifest.json` stub validation) |
| **Stage 3 (Schema, ETL & `DBMS_RLS` Policies)** | Gate 1 + Gate 2 (`ob_policy_<slug>.sql` dry-run) + Gate 3 + Gate 4 (Oracle/OceanBase DDL + ETL `parity_check.py`) |
| **Stage 4a (Queries & HTAP Routing)** | Gate 4 (`EXPLAIN PLAN` on Oracle Dev / OceanBase Oracle Mode + `tests/test_queries.py` row parity) |
| **Stage 4b (VBA & Services)** | Gate 1 + Gate 3 + Gate 5 (`tests/test_services.py` + `ruff` + `mypy`) |
| **Stage 4c (Forms & Datasheets)** | Gate 3 + Gate 5 (`tests/test_ui_routes.py` including Golden Template review + `ruff` + `mypy`) |
| **Stage 4d (Reports: PDF, Web Views & Excel Exports)** | Gate 2 (`reporting` manifest & RLS view check) + Gate 3 (`weasyprint>=70.0`, OSI-approved OSS compliance) + Gate 5 (`tests/test_pdf_reports.py` with `pypdf` + `pypdfium2` + SSRF test + Excel export test) |
| **Stage 5 (UAT, Cutover & Archive)** | All 5 Gates Green + `export_manifests.py --root . --validate-only --prod` (`ASM-06` security finalization) + Signed `CUTOVER_CHECKLIST.md` (`TMPL-04`) |

## 4. Deployment & Rollback Discipline

- **Artifact Immutability:** Domain monolith container images and Celery worker images are built once per commit SHA, SBOM-scanned (`pip-licenses` + CVE scan), and promoted across `dev -> uat -> prod`.
- **Zero-Downtime Alembic Migrations:** Additive-first DDL during parallel run; destructive legacy drops occur only after the post-cutover stabilization window (`SKILL-05`).
- **Automated Smoke Test:** Post-deploy probe checks `/apps/<domain>/<slug>/healthz`, verifies Oracle/OceanBase pool connectivity and Valkey ping, and confirms Nginx returns HTTP `302` OIDC redirect on unauthenticated requests (never `200` data leak).
