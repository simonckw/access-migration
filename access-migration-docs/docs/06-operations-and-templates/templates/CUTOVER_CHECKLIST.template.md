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
ai_load_trigger: Instantiated in Stage 5 as app/domains/<domain>/<slug>/CUTOVER_CHECKLIST.md
ci_gate: All 5 Blocking Factory CI Gates + Signed Cutover Approval
---

# Production Cutover & Legacy Retirement Checklist (`CUTOVER_CHECKLIST.md`)

> Instantiate during **Stage 5 (`SKILL-05`)**. All applicable boxes must be checked and signed off before switching production traffic and retiring the legacy MS Access binary.

## 1. Release Identification
- **App Slug & Domain:** `<slug>` (`/apps/<domain>/<slug>/`)
- **Criticality Tier & Archetype:** `<tier_1_sox | tier_2_operational | tier_3_departmental>` / `Archetype <1-4>`
- **Release Commit SHA & Image Tag:** `<git_sha>` / `<image_tag>`
- **Planned Cutover Window:** `<YYYY-MM-DD HH:MM UTC>`

## 2. Pre-Cutover Engineering & Security Gates
- [ ] **CI Gate #1 (Secrets):** `python3 scripts-ref/scrub_legacy_secrets.py --check .` green on release commit.
- [ ] **CI Gate #2 (`ASM-04`–`ASM-06` Prod Security Gate):** `python3 scripts-ref/export_manifests.py --root . --validate-only --prod` green (`security_status == "prod_ready"`, `pii_rls_reviewed == true`, real `business_owner_sam` & corporate AD groups finalized, and `AUTH_MODE=oidc_prod` configured).
- [ ] **CI Gate #3 (Licenses):** `./scripts-ref/run_ci_gates.sh .` / `pip-licenses` allowlist green (`weasyprint>=70.0`, zero archived MinIO, deprecated `cx_Oracle`, or retired `pymysql`/Trino/Superset/Tableau deps per `ASM-04`/`ASM-05`, zero source-available/proprietary/unknown dependencies; OSI permissive & copyleft + `oracledb` + `boto3` + `openpyxl` allowed per `GOV-003`).
- [ ] **CI Gate #4 (Schema & SQL Parity):** Alembic `upgrade head`, Oracle/OceanBase `EXPLAIN PLAN`, and staging `python3 scripts-ref/parity_check.py` 100% green.
- [ ] **CI Gate #5 (Logic, UI & PDF):** `pytest` (`test_services`, `test_ui_routes`, `test_pdf_reports` with `pypdf`/`pypdfium2` + SSRF test), `ruff check .`, and `mypy` 100% green.
- [ ] **Pilot App #1 Program Gate** passed (prereq for Wave 1+ production cutovers).

## 3. UAT, Reporting & Identity Verification
- [ ] Structured, component-deduplicated live side-by-side parity validation completed against original MS Access (or documented fallback per `TOOL-05`) and recorded in `LIVE_ACCESS_PARITY.md`.
- [ ] Business Owner completed UAT across bound forms, subforms, **Tabulator operational data grids**, **controlled Excel download/upload round-trips**, IT-authored web reports, and PDF outputs.
- [ ] OIDC login redirect (`302`), Unified App Portal (`/` & `/portal/nav`) tile visibility, AD group RBAC (`admin`/`editor`/`viewer`), `AUDIT_FIELD_LOG`, and HTTP `409 Conflict` locking verified in UAT.
- [ ] `DBMS_RLS` (VPD) policies, masking views (`V_<SLUG>_RPT_*`), `ob_policy_<slug>.sql`, and `BI_OLAP` Resource Group isolation (`SVC_FASTAPI_RO`) deployed and verified with both privileged and restricted test users.
- [ ] Confirmed zero end-user ad-hoc SQL inputs, zero end-user DB accounts, and zero user design tools (`ASM-05`).
- [ ] Parallel-run reconciliation complete (mandatory for Tier-1/SOX; variance = `0`).

## 4. Cutover Execution Steps
- [ ] Legacy MS Access file(s) frozen to **Read-Only** on network share / SharePoint.
- [ ] Final production ETL executed into `ACCESS_<SLUG>`.
- [ ] Final `python3 scripts-ref/parity_check.py --mapping app/domains/<domain>/<slug>/SCHEMA_MAPPING.json --source-dir <src_csv> --target-dir <tgt_csv> --report-out prod_parity_report.json` = **100% PASS**.
- [ ] Confirmed zero Attachment/OLE/BLOB columns (`GOV-004` `ASM-01`).
- [ ] `DBMS_STATS.GATHER_SCHEMA_STATS('ACCESS_<SLUG>')` executed on OceanBase so rowstore/columnstore optimizer statistics start warm (and Month +3 Oracle Dev -> OceanBase Enterprise Oracle Mode switchover verified).
- [ ] Production Nginx route live, `/apps/<domain>/<slug>/healthz` returning `200`, unauthenticated `/` returning `302` OIDC redirect.
- [ ] `portal_catalog.json` regenerated (`export_manifests.py --emit-portal-catalog`) and published; `db_platform_registry` status updated to `live`; Prometheus/SRE alerts active (`OPS-01`).

## 5. Legacy Archival & Decommissioning (Day +14 to +30)
- [ ] Final frozen `.accdb`/`.mdb` + parity report archived to immutable **Corporate S3** (`<archive_s3_uri>`, `ASM-04`).
- [ ] Active shared-drive legacy file removed and replaced with web redirect link (`OPS-02`).
- [ ] Hypercare findings logged to `docs/06-operations-and-templates/03-findings-and-errata-log.md`.

## 6. Formal Sign-Offs

| Role | Name (`sAMAccountName`) | Date | Approval Status |
| :--- | :--- | :--- | :--- |
| **Business Owner** | `<sam>` | `<YYYY-MM-DD>` | `Pending` |
| **App / Delivery Squad Lead** | `<sam>` | `<YYYY-MM-DD>` | `Pending` |
| **SRE / DBA Lead** | `<sam>` | `<YYYY-MM-DD>` | `Pending` |
| **InfoSec / Data Platform Lead** *(Required for Tier-1 / RLS)* | `<sam>` | `<YYYY-MM-DD>` | `Pending` |
