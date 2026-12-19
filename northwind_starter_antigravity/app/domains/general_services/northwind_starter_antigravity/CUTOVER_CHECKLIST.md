---
doc_id: CUTOVER-NORTHWIND-STARTER-ANTIGRAVITY
tier: 4
status: Active
owner: tbd_owner
supersedes: []
depends_on:
  - docs-ref/04-factory-tooling/04-ci-cd-and-verification-gates.md
  - docs-ref/05-stage-playbooks/stage-5-uat-cutover-and-archive/SKILL.md
---

# Production Cutover & Legacy Retirement Checklist (`CUTOVER_CHECKLIST.md`)

## 1. Release Identification
- **App Slug & Domain:** `northwind_starter_antigravity` (`/apps/general_services/northwind_starter_antigravity/`)
- **Criticality Tier & Archetype:** `tier_2_operational` / `Archetype 3b`
- **Target Schema:** `ACCESS_NORTHWIND_STARTER_ANTIGRAVITY` (`ob_tenant_01`, Oracle Mode; Dev verified on Oracle 23ai Free `FREEPDB1`)
- **Planned Cutover Window:** `TBD (Dev/UAT Ready — awaiting live side-by-side parity & prod security sign-off)`

## 2. Pre-Cutover Engineering & Security Gates
- [x] **CI Gate #1 (Secrets):** `python3 scripts-ref/scrub_legacy_secrets.py --check .` green — zero `.env` files or unredacted secrets.
- [ ] **CI Gate #2 (`ASM-04`–`ASM-06` Prod Security Gate):** Dev validation green (`export_manifests.py --root . --validate-only`); pending `--prod` sign-off (`security_status == "prod_ready"`, `pii_rls_reviewed == true`, finalized `business_owner_sam`, corporate AD groups, `AUTH_MODE=oidc_prod`).
- [x] **CI Gate #3 (Licenses):** `pyproject.toml` verified green (`weasyprint==70.0`, `oracledb`, `openpyxl`, `boto3`; zero retired/proprietary packages).
- [x] **CI Gate #4 (Schema & SQL Parity):** `alembic upgrade head` passed on Oracle 23ai Free; `load_access_data.py --truncate --verify` achieved 100% parity across all 9 tables / 234 rows ([parity_report.json](parity_report.json)); all 30 saved queries passed live Oracle execution & `EXPLAIN PLAN`.
- [x] **CI Gate #5 (Logic, UI & PDF):** `pytest` (`test_generated_phase1`, `test_generated_phase2`, `test_queries`, `test_services`, `test_ui_routes`, `test_pdf_reports` including WeasyPrint 70.0 PDF + `openpyxl` + SSRF `SecurityError`), `ruff check app/`, and `mypy app/` 100% green.
- [x] **Upstream Factory Improvement (`FIND-075`):** Unbracketed CamelCase column transpilation, `ACCESS_SCALAR_FUNC`/`SAVED_QUERY_DEP` trap detection, `app/main.py` import sorting, and `pyproject.toml` mypy overrides promoted to `access-migration-docs` & `OPS-03`.

## 3. UAT, Reporting & Identity Verification
- [x] Structured, component-deduplicated 7-track live side-by-side parity validation completed against original MS Access (`TOOL-05`) and recorded in [LIVE_ACCESS_PARITY.md](LIVE_ACCESS_PARITY.md).
- [ ] Business Owner completed UAT across bound forms, subforms, Tabulator operational data grids, controlled Excel download/upload round-trips, IT-authored web reports, and PDF outputs.
- [ ] OIDC login redirect (`302`), Unified App Portal tile visibility, AD group RBAC (`admin`/`editor`/`viewer`), `AUDIT_FIELD_LOG`, and HTTP `409 Conflict` locking verified in UAT.
- [x] `ob_policy_northwind_starter_antigravity.sql` emitted (`ob_policies/`); pending production deployment & `BI_OLAP` Resource Group verification on OceanBase at Month +3.
- [x] Confirmed zero end-user ad-hoc SQL inputs, zero end-user DB accounts, and zero user design tools (`ASM-05`); `_Design` form/report retired.

## 4. Cutover Execution Steps
- [ ] Legacy MS Access file frozen to **Read-Only** on network share / SharePoint.
- [ ] Final production ETL executed into `ACCESS_NORTHWIND_STARTER_ANTIGRAVITY` and `prod_parity_report.json` = **100% PASS**.
- [x] Confirmed zero Attachment/OLE/BLOB columns in migrated schema (`Employees.Attachments` audited exclusion in `ir_overrides.json` per user instruction, `ASM-01`).
- [ ] `DBMS_STATS.GATHER_SCHEMA_STATS('ACCESS_NORTHWIND_STARTER_ANTIGRAVITY')` executed on OceanBase.
- [ ] Production Nginx route live, `/apps/general_services/northwind_starter_antigravity/healthz` returning `200`, `portal_catalog.json` published, Prometheus/SRE alerts active.

## 5. Legacy Archival & Decommissioning (Day +14 to +30)
- [ ] Final frozen `.accdb` + parity report archived to immutable Corporate S3 (`ASM-04`).
- [ ] Active shared-drive legacy file replaced with web redirect link (`OPS-02`).

## 6. Formal Sign-Offs

| Role | Name (`sAMAccountName`) | Date | Approval Status |
| :--- | :--- | :--- | :--- |
| **Business Owner** | `tbd_owner` | `Pending` | `Pending` |
| **App / Delivery Squad Lead** | `Pending` | `Pending` | `Pending` |
| **SRE / DBA Lead** | `Pending` | `Pending` | `Pending` |
