---
name: stage-5-uat-cutover-and-archive
description: Use during Stage 5 of the MS Access Migration Factory to execute UAT, parallel-run reconciliation, production cutover, and read-only archival of legacy MS Access binaries.
doc_id: SKILL-05
tier: 4
status: Proposed
owner: Program Lead
supersedes: []
depends_on:
  - docs/00-governance/02-program-charter-and-triage.md
  - docs/01-architecture/05-security-identity-and-audit.md
  - docs/04-factory-tooling/04-ci-cd-and-verification-gates.md
  - docs/04-factory-tooling/05-live-access-ui-parity-windows-mcp.md
  - docs/06-operations-and-templates/02-data-remediation-and-adoption-sop.md
ai_load_trigger: Stage 5 execution (UAT, parallel run, production cutover, and legacy archival)
ci_gate: All 5 Blocking Factory CI Gates + Signed CUTOVER_CHECKLIST.md
---

# SKILL-05 — Stage 5: UAT, Parallel Run, Production Cutover & Legacy Archival

> **Workspace Path Note:** When executing inside a per-database workspace (`~/access-migration/<database_name>/`), resolve central documentation paths under `docs/` via `docs-ref/` and shared scripts via `scripts-ref/`.

Use this playbook to execute business User Acceptance Testing (UAT), controlled parallel run, production cutover, and read-only retirement of the legacy MS Access database.

## Prerequisites & Inputs
- Stages 2–4d complete with **all 5 Factory CI Gates green** (`./scripts-ref/run_ci_gates.sh .`, `TOOL-04`).
- Instantiated `CUTOVER_CHECKLIST.md` (`TMPL-04`) for the target application.
- Pilot App #1 SRE/InfoSec gate passed (`AREA-08`) before any Wave 1+ production cutover.

## Procedure
1. **Deploy to UAT & Verify Access Controls:**
   - Deploy the domain monolith image and Alembic migration to UAT.
   - Verify Nginx `/apps/<domain>/<slug>/` routing, Unified App Portal (`/` & `/portal/nav`) discovery, OIDC login redirect (`302`), AD group role enforcement (`admin`, `editor`, `viewer`), row-level scoping, and OceanBase reporting views (`V_<SLUG>_RPT_*`) + `BI_OLAP` Resource Group isolation (`SVC_FASTAPI_RO`) under both privileged and restricted test user identities.
2. **Execute Structured UAT & Power-User Onboarding (`OPS-02`):**
   - Run Business Owner UAT script covering bound forms, subforms, **Tabulator operational data grids** (browse/filter/sort/inline & bulk edit), **controlled Excel download/upload round-trips**, IT-authored web reports, and PDF output comparison against legacy Access prints. Where `windows-mcp` is available on the workstation (`TOOL-05`), develop and execute a structured, component-deduplicated 7-track Live Parity Validation Plan (`TOOL-05` Sec. 2.1 / `MIGRATION_PLAN.md` Sec. 8) covering all distinct functions without repeating identical component checks against a disposable copy of the original Access database on Windows, recording outcomes in `LIVE_ACCESS_PARITY.md`.
   - Collect formal UAT sign-off in `CUTOVER_CHECKLIST.md`.
3. **Parallel Run (Mandatory for Tier-1 / SOX & High-Complexity Apps):**
   - Run dual-verification window (typically 5–10 business days for Tier-1/SOX; 1–3 days for Tier-2) comparing end-of-day Oracle/OceanBase totals and generated PDF/Excel report outputs against legacy Access.
   - Log any discovered edge cases into `docs/06-operations-and-templates/03-findings-and-errata-log.md`.
4. **Production Cutover Window:**
   - Freeze legacy MS Access writes (revoke NTFS/SharePoint write permissions -> read-only).
   - Execute final incremental/full ETL into production `ACCESS_<SLUG>` (Oracle Dev/UAT during Months 1–3; OceanBase Enterprise Oracle Mode at Month +3).
   - Run `python scripts/parity_check.py --env prod --app <slug>` and archive the signed parity report.
   - Run `BEGIN DBMS_STATS.GATHER_SCHEMA_STATS('ACCESS_<SLUG>'); END;` on `ACCESS_<SLUG>` tables in Oracle/OceanBase so rowstore/columnstore optimizer statistics start warm.
   - Enable production route in Nginx/monolith, verify `/apps/<domain>/<slug>/healthz`, publish updated `portal_catalog.json` (`export_manifests.py --emit-portal-catalog`), and update `db_platform_registry` status to `live`.
5. **Legacy Archival & Decommissioning (Day +14 to +30):**
   - Archive the frozen final `.accdb`/`.mdb` binary and the final parity report into immutable **Corporate S3** cold storage (`legacy_source.archive_s3_uri`, `ASM-04`).
   - Record `retirement_date` in `migration_manifest.json` and remove the active network share copy after Business Owner sign-off so users cannot silently revert to the old Access file.

## Mandatory Exit Criteria
- [ ] All 5 Factory CI Gates green on the production release commit.
- [ ] Final production `parity_check.py` (100% match) and `CUTOVER_CHECKLIST.md` signed by Business Owner, SRE/DBA Lead, and InfoSec/Data Platform Lead (for Tier-1/RLS apps).
- [ ] Legacy MS Access file switched to read-only at cutover and archived to Corporate S3.
- [ ] Application registered as `live` in `db_platform_registry` and monitored via SRE dashboards (`OPS-01`).
