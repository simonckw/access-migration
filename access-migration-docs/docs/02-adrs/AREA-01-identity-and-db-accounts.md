---
doc_id: AREA-01
tier: 2
status: Proposed
owner: InfoSec Lead
supersedes:
  - v1.0-AREA-01-superset-meta-account
  - v2.0-AREA-01-mysql-trino-accounts
depends_on:
  - docs/01-architecture/05-security-identity-and-audit.md
ai_load_trigger: Stage 3, Stage 4b, Stage 5
ci_gate: pytest tests/test_auth_and_audit.py
---

# AREA-01 — Identity, Valkey Sessions & Three Oracle / OceanBase Service Accounts

## Y-Statement Summary

In the context of securing 200+ migrated Access applications developed on **Oracle Database 23ai Free Docker (Months 1–3)** and switched over to **OceanBase Enterprise (Oracle Mode, Month +3)** under a strictly IT-implemented model (`ASM-05`, zero Tableau/Superset/end-user SQL clients), facing least-privilege separation between OLTP, DDL, and heavy reporting workloads and enterprise session-revocation requirements, we decided for Authlib OIDC SSO backed by Valkey server-side sessions and exactly three TLS-enforced service accounts (`SVC_FASTAPI_RW`, `SVC_MIGRATION_DDL`, `SVC_FASTAPI_RO`) bound to separate `OLTP_TP` and `BI_OLAP` Resource Groups and neglected stateless JWTs, end-user database accounts, shared SYS/SYSTEM credentials, and legacy `svc_superset_meta`/`svc_trino_ro`/`svc_bi_ro`, to achieve least-privilege isolation and instant session revocation across both Oracle Dev and OceanBase Prod, accepting a Valkey dependency on the authentication path.

## Context and Problem Statement

Migrated Access databases previously relied on desktop OS logins, file-share ACLs, or obsolete `.mdw` workgroup files. With OceanBase Enterprise HTAP replacing MySQL + Trino + Cloudera (`ASM-04`) and strictly IT-implemented reporting replacing Tableau and end-user SQL clients (`ASM-05`), database account segregation must separate FastAPI OLTP writes, Alembic DDL migrations, and FastAPI/Celery heavy reporting reads inside each OceanBase Oracle-mode tenant via ODP (`:2883`).

## Considered Options

1. **Authlib OIDC SSO + Valkey sessions + 3 least-privilege TLS Oracle/OceanBase service accounts (`SVC_FASTAPI_RW`, `SVC_MIGRATION_DDL`, `SVC_FASTAPI_RO`) with zero end-user DB accounts**
2. **Stateless JWT cookies + single shared application/DDL/reporting account**
3. **Provisioning read-only database accounts for business users via DBeaver/ODC/Tableau** *(rejected per `ASM-05`)*

## Decision Outcome

Chosen option: **Option 1 — 3 Least-Privilege Service Accounts + Valkey Shared-Session OIDC SSO (Zero End-User DB Accounts)**.

### Concrete Technical Mandates

- Provision **exactly three** service accounts per Oracle Dev PDB (`FREEPDB1`) / OceanBase Oracle-mode tenant (prod via ODP `:2883` as `USER@<tenant>`):
  1. `SVC_FASTAPI_RW` (`OLTP_TP` Resource Group): DML only (`SELECT`, `INSERT`, `UPDATE`, `DELETE`) on `ACCESS_<APP>.*` + `SELECT`/`INSERT` only on `AUDIT_FIELD_LOG`.
  2. `SVC_MIGRATION_DDL` (`OLTP_TP` Resource Group): DDL privileges for Alembic and Stage 3 ETL runs only; never mounted in web pods.
  3. `SVC_FASTAPI_RO` (`BI_OLAP` Resource Group, ODP Read-Only / Columnstore route): Read-only `SELECT` granted **strictly on governed reporting views (`V_<SLUG>_*`, `MV_<SLUG>_*`)** subject to `DBMS_RLS` (VPD) for FastAPI reporting routes and Celery PDF/Excel workers, never raw masked base tables.
- Permanently retire `superset_meta`, `svc_superset_meta`, `svc_trino_ro`, and end-user BI/SQL database accounts (`SVC_BI_RO`). DBAs/SREs use privileged ops accounts strictly for IT operations.
- Enforce TLS (`tcps` / `require_secure_transport = ON`) on all accounts and enable Unified Auditing (Oracle dev) / OceanBase Enterprise Tenant Audit Logging (prod) forwarded to SIEM.
- Authenticate web users via corporate OIDC IdP using **Authlib (BSD-3-Clause)** and store opaque session IDs in **Valkey** with immediate revocation support (`AREA-02`).
- **Dev/Test Auth Deferral (`ASM-06`):** Every FastAPI route wires `Depends(get_current_user)` / `Depends(require_role(...))` from Day 1, while local development and CI may set `APP_ENV=dev` + `AUTH_MODE=dev_bypass` (with optional `X-Dev-User` / `X-Dev-Roles` test headers) so squads do not block on OIDC/AD provisioning during Stages 2–4d. Startup **MUST fail closed** if `AUTH_MODE=dev_bypass` is ever configured outside `dev`/`test`. Production cutover enforces `AUTH_MODE=oidc_prod` and `scripts/export_manifests.py --validate-only --prod`.

## Consequences

- **Positive:** Eliminates DDL risk from web app bugs, isolates heavy reporting/export reads from OLTP resources inside OceanBase, eliminates all end-user database credential risk, and satisfies InfoSec instant-logout requirements.
- **Negative / Trade-offs:** Requires HA Valkey availability for session validation and ODP `user@tenant` formatting in connection strings.

## Automated Confirmation & CI Gate

- **Verification Command / Check:** `pytest tests/test_auth_and_audit.py` + infrastructure compliance check verifying TLS and Resource Group assignments on all three tenant accounts.
- **Failure Condition:** Any container referencing `SVC_MIGRATION_DDL` at web runtime, `SVC_FASTAPI_RO` granted direct `SELECT` on masked/RLS base tables, any end-user DB account provisioned, or missing `AUDIT_FIELD_LOG` write on mutation.

## Review Trigger

Re-evaluate upon Month +3 Enterprise OceanBase commissioning (`DQ-01`, `DQ-02`) to confirm ODP `user@tenant` TLS and `DBMS_RLS` `CLIENT_IDENTIFIER` session handling.
