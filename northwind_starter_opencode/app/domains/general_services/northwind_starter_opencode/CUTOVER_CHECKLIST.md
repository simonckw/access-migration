---
doc_id: TMPL-04
tier: 4
status: Proposed
owner: Program Lead
supersedes: []
depends_on:
  - docs/04-factory-tooling/04-ci-cd-and-verification-gates.md
  - docs/05-stage-playbooks/stage-5-uat-cutover-and-archive/SKILL.md
  - docs/06-operations-and-templates/01-sre-observability-and-dr-runbook.md
  - docs/06-operations-and-templates/02-data-remediation-and-adoption-sop.md
ai_load_trigger: Instantiated in Stage 5 as app/domains/general_services/northwind_starter_opencode/CUTOVER_CHECKLIST.md
ci_gate: All 5 Blocking Factory CI Gates + Signed Cutover Approval
---

# Production Cutover & Legacy Retirement Checklist (`CUTOVER_CHECKLIST.md`)

> Instantiate during **Stage 5 (`SKILL-05`)**. All applicable boxes must be checked and signed off before switching production traffic and retiring the legacy MS Access binary.

## 1. Release Identification
- **App Slug & Domain:** `northwind_starter_opencode` (`/apps/general_services/northwind_starter_opencode/`)
- **Criticality Tier & Archetype:** `tier_2_operational` / `Archetype 3b`
- **Release Commit SHA & Image Tag:** `41df33a` (working tree includes Stages 2–4d changes; release commit/tag pending)
- **Planned Cutover Window:** `TBD — pending Business Owner, SRE/DBA, and InfoSec/Data Platform sign-off`

## 2. Pre-Cutover Engineering & Security Gates
- [x] **CI Gate #1 (Secrets):** `python3 scripts-ref/scrub_legacy_secrets.py --check .` green on working tree.
- [ ] **CI Gate #2 (`ASM-04`–`ASM-06` Prod Security Gate):** `python3 scripts-ref/export_manifests.py --root . --validate-only --prod` currently **BLOCKED** by `ASM-06` dev deferrals: `business_owner_sam='tbd_owner'`, `security_status='deferred_for_prod'`, `pii_rls_reviewed=false`. Requires real Business Owner SAM, production-readiness security review, and finalized AD groups.
- [x] **CI Gate #3 (Licenses):** `./scripts-ref/run_ci_gates.sh .` / `pip-licenses` allowlist green (`weasyprint>=70.0`, `celery`, `typst`, `pypdf`, zero archived MinIO, deprecated `cx_Oracle`, or retired `pymysql`/Trino/Superset/Tableau deps per `ASM-04`/`ASM-05`).
- [x] **CI Gate #4 (Schema & SQL Parity):** Alembic `upgrade head` applied; 30 live Oracle `EXPLAIN PLAN` checks green; `load_access_data.py --truncate --verify` **CI Gate #4 PARITY CHECK PASSED (9 tables, 234 rows, `parity_report.json` all_passed=true)**; `DBMS_STATS.GATHER_SCHEMA_STATS` run on Oracle Dev.
- [x] **CI Gate #5 (Logic, UI & PDF):** `pytest` **151 passed / 36 skipped** (`test_services`, `test_ui_routes`, `test_pdf_reports` with `pypdf` + SSRF test, `test_queries`, generated phase tests), `ruff check app/` clean, `mypy app/` clean.
- [ ] **Pilot App #1 Program Gate:** not evidenced in this workspace; requires Program/SRE confirmation before Wave 1+ production cutover.

## 3. UAT, Reporting & Identity Verification
- [x] Structured, component-deduplicated live side-by-side parity validation completed against original MS Access via `windows-mcp` (or documented fallback per `TOOL-05`) and recorded in `LIVE_ACCESS_PARITY.md`: forms, subforms, Navigation Pane, startup, tables, queries, write-workflow tests, invoice Print View/PDF; IT-controlled Start/End Date report filters mirror the Access date prompt (default 3 months, All Dates reset).
- [ ] Business Owner completed UAT across bound forms, subforms, **Tabulator operational data grids**, **controlled Excel download/upload round-trips**, IT-authored web reports, and PDF outputs. *(Formal UAT sign-off pending.)*
- [ ] OIDC login redirect (`302`), Unified App Portal (`/` & `/portal/nav`) tile visibility, AD group RBAC (`admin`/`editor`/`viewer`), `AUDIT_FIELD_LOG`, and HTTP `409 Conflict` locking verified in UAT. *(Dev `AUTH_MODE=dev_bypass` RBAC/409/audit tests pass; production OIDC redirect/portal tile verification pending UAT deployment.)*
- [ ] `DBMS_RLS` (VPD) policies, masking views (`V_NORTHWIND_STARTER_OPENCODE_RPT_*`), `ob_policy_northwind_starter_opencode.sql`, and `BI_OLAP` Resource Group isolation (`SVC_FASTAPI_RO`) deployed and verified with both privileged and restricted test users. *(Dev: `ob_policies/ob_policy_northwind_starter_opencode.sql` emitted; `SVC_FASTAPI_RO` report-read test passed; RLS/masking disabled per manifest; production deployment/verification pending.)*
- [x] Confirmed zero end-user ad-hoc SQL inputs, zero end-user DB accounts, and zero user design tools (`ASM-05`; validated by generated route/test suite).
- [ ] Parallel-run reconciliation complete (variance = `0`; 1–3 day Tier-2 window pending Business Owner scheduling; snapshot parity is 100% green).

## 4. Cutover Execution Steps
- [ ] Legacy MS Access file(s) frozen to **Read-Only** on network share / SharePoint.
- [ ] Final production ETL executed into `ACCESS_NORTHWIND_STARTER_OPENCODE` *(dev Oracle schema current, 9 tables / 234 rows verified).*
- [ ] Final `python3 scripts-ref/parity_check.py --mapping app/domains/general_services/northwind_starter_opencode/SCHEMA_MAPPING.json --source-dir <src_csv> --target-dir <tgt_csv> --report-out prod_parity_report.json` = **100% PASS** *(dev `parity_report.json` passed 9/9 tables; production target run pending).*
- [x] Confirmed zero Attachment/OLE/BLOB columns (`GOV-004` `ASM-01`; `Employees.Attachments` excluded via `ir_overrides.json`).
- [ ] `DBMS_STATS.GATHER_SCHEMA_STATS('ACCESS_NORTHWIND_STARTER_OPENCODE')` executed on OceanBase so rowstore/columnstore optimizer statistics start warm (and Month +3 Oracle Dev -> OceanBase Enterprise Oracle Mode switchover verified). *(Dev Oracle Free stats gathered; OceanBase production switchover pending.)*
- [ ] Production Nginx route live, `/apps/general_services/northwind_starter_opencode/healthz` returning `200`, unauthenticated `/` returning `302` OIDC redirect. *(Dev server verified: `/healthz` 200 `{"status":"ok",...}`, `/` 302 -> `forms/frm_welcome` in dev_bypass; prod OIDC/Nginx deploy pending.)*
- [ ] `portal_catalog.json` regenerated (`export_manifests.py --emit-portal-catalog`) and published; `db_platform_registry` status updated to `live`; Prometheus/SRE alerts active (`OPS-01`). *(Local `portal_catalog.json` emitted with 1 app, status `active`; production publish/registry/monitoring pending.)*

## 5. Legacy Archival & Decommissioning (Day +14 to +30)
- [ ] Final frozen `.accdb`/`.mdb` + parity report archived to immutable **Corporate S3** (`<archive_s3_uri>`, `ASM-04`; manifest `legacy_source.archive_s3_uri` currently `null`).
- [ ] Active shared-drive legacy file removed and replaced with web redirect link (`OPS-02`).
- [ ] Hypercare findings logged to `docs/06-operations-and-templates/03-findings-and-errata-log.md`.

## 6. Formal Sign-Offs

| Role | Name (`sAMAccountName`) | Date | Approval Status |
| :--- | :--- | :--- | :--- |
| **Business Owner** | `tbd_owner` | `TBD` | `Pending` |
| **App / Delivery Squad Lead** | `TBD` | `TBD` | `Pending` |
| **SRE / DBA Lead** | `TBD` | `TBD` | `Pending` |
| **InfoSec / Data Platform Lead** *(Required for Tier-1 / RLS)* | `TBD` | `TBD` | `Pending` |

## 7. Stage 5 Execution Notes (Current State)

- **Completed in dev/pre-production:** all 5 dev Factory CI gates green; final 9-table ETL/parity verification green; Alembic schema current; optimizer stats gathered; `ob_policies/ob_policy_northwind_starter_opencode.sql` and `portal_catalog.json` emitted; `/healthz` and root redirect verified; Stage 4d report PDFs/Excel/Print and Celery tasks verified; RBAC/report restricted-account tests green; live MS Access parity documented in `LIVE_ACCESS_PARITY.md`.
- **Hard blockers requiring human/production action:** confirm Business Owner SAM and production AD groups; complete `ASM-06` PII/RLS/security review and set `security_status: prod_ready`, `pii_rls_reviewed: true`; provision/publish production OceanBase Oracle-mode schema and switchover verification; publish Nginx/monolith route, OIDC auth, and portal catalog/db_platform_registry; obtain UAT + parallel-run sign-offs; archive frozen legacy `.accdb` to Corporate S3 and record `retirement_date`.
