---
doc_id: ARCH-05
tier: 2
status: Proposed
owner: InfoSec Lead
supersedes: []
depends_on:
  - docs/00-governance/03-oss-license-and-security-policy.md
  - docs/02-adrs/AREA-01-identity-and-db-accounts.md
  - docs/02-adrs/AREA-05-valkey-and-celery-workers.md
ai_load_trigger: Stage 4b, Stage 4c, Stage 5
ci_gate: pytest tests/test_auth_and_audit.py
---

# Security, Identity, Concurrency & Audit Architecture

This document specifies end-to-end authentication, authorization (RBAC), database privilege separation, optimistic concurrency control, and immutable audit logging across all migrated operational applications.

## 1. End-User Authentication & Session Lifecycle

- **Ingress & TLS:** **Nginx OSS** terminates TLS 1.2+/1.3 and routes domain sub-paths (`/apps/<domain>/<slug>/`) to the corresponding modular FastAPI monolith (`AREA-02`).
- **SSO Integration:** FastAPI uses **Authlib (BSD-3-Clause)** integrated with the corporate Identity Provider (OIDC / Active Directory) to resolve the user's `sAMAccountName` / UPN and AD group memberships.
- **Server-Side Sessions in Valkey:** Session tokens are stored in **Valkey 8.1/9.x** (`HttpOnly`, `Secure`, `SameSite=Lax` cookies) rather than stateless long-lived JWTs so compromised or terminated employee sessions can be revoked instantaneously (`AREA-01`, `AREA-05`).
- **CSRF Protection:** All mutating HTMX/HTML form endpoints (`POST`, `PUT`, `PATCH`, `DELETE`) require double-submit or server-verified CSRF tokens tied to the Valkey session.
- **Dev/Test Auth Deferral (`ASM-06` — `AUTH_MODE` Switch):** To unblock Stages 2–4d without waiting for corporate OIDC client IDs or AD group provisioning, `app.platform.auth` supports two modes controlled strictly by environment configuration (zero route code changes at cutover):
  - `AUTH_MODE=oidc_prod` *(default, fail-closed)*: Enforces full Authlib OIDC SSO + Valkey session + AD group RBAC. Mandatory for UAT and Production.
  - `AUTH_MODE=dev_bypass` *(permitted **only** when `APP_ENV in {"dev", "test"}`)*: Injects a synthetic local user (`dev_admin` with `admin`/`editor`/`viewer` roles, overrideable per request via `X-Dev-User` and `X-Dev-Roles` headers so `pytest` and developers can exercise RBAC/RLS locally). **Mandatory Fail-Closed Guard:** Application startup **MUST raise `RuntimeError` and abort** if `AUTH_MODE == "dev_bypass"` when `APP_ENV not in {"dev", "test"}`.

## 2. Database Account Segregation (`AREA-01`)

Exactly **three Oracle / OceanBase Oracle-mode service accounts** exist per domain PDB/tenant (connected via Oracle `:1521` during Months 1–3 dev and OceanBase ODP `:2883` as `USER@<tenant>` at Month +3; legacy `svc_superset_meta` and `svc_trino_ro` are permanently retired):

| Service Account | Transport & Resource Group | ODP Route (Prod) | Granted Privileges |
| :--- | :--- | :--- | :--- |
| **`SVC_FASTAPI_RW`** | TLS (`tcps`), `OLTP_TP` Resource Group | Leader / Rowstore | `SELECT`, `INSERT`, `UPDATE`, `DELETE` on `ACCESS_<APP>.*` (no `DROP`/`ALTER`/`CREATE`; `SELECT`/`INSERT` only on `AUDIT_FIELD_LOG`) |
| **`SVC_MIGRATION_DDL`** | TLS (`tcps`), `OLTP_TP` Resource Group | Leader | Schema DDL (`CREATE`, `ALTER`, `INDEX`, `REFERENCES`) for Alembic migrations and ETL only |
| **`SVC_FASTAPI_RO`** | TLS (`tcps`), `BI_OLAP` Resource Group | Read-Only / Columnstore Replica | Read-only `SELECT` **only on governed reporting views (`V_<SLUG>_*`, `MV_<SLUG>_*`)** subject to `DBMS_RLS` (VPD) for FastAPI IT-authored reports and Celery PDF/Excel workers (`ASM-05` — zero end-user DB accounts or SQL clients) |

> **Audit & Identity:** Enable Unified Auditing (Oracle dev) / OceanBase Enterprise Tenant Audit Logging (prod) for all DDL, `SVC_FASTAPI_RO`, and sensitive-view queries, forwarded to corporate SIEM (`DQ-02`). End users never hold direct database credentials; DBAs/SREs access OceanBase ODC strictly via privileged IT break-glass/ops accounts.

## 3. Application Authorization (RBAC) & Row-Level Scoping

- **Role Mapping:** Each migrated app declares AD group-to-role mappings (`viewer`, `editor`, `bulk_editor`, `approver`, `admin`) in `migration_manifest.json` and enforces them via FastAPI dependency injection (`Depends(require_role(...))`).
- **Row-Level Scoping Parity:** When an app sets `row_level_scoping.enabled = true`, the FastAPI repository layer filters all OLTP and reporting queries by the authenticated user's authorized scope (e.g., `cost_center_id`, `region_code`), reinforced at the database layer via **`DBMS_RLS` (VPD)** predicates on `SVC_FASTAPI_RO` reporting views (`AREA-06`).

## 4. Optimistic Concurrency Control (`HTTP 409 Conflict`)

Legacy MS Access relied on page/record locking inside Jet/ACE, which cannot be replicated with long-held database locks over HTTP. Every mutable OLTP table **must** include an integer `version` column (`NUMBER(10) DEFAULT 1 NOT NULL`):

1. On `GET`, the form or Tabulator row receives the current `version`.
2. On `PUT`/`PATCH` (single-row edit, Tabulator bulk update, or Excel round-trip upload), the service executes:
   ```sql
   UPDATE ACCESS_<APP>.<TABLE_NAME>
      SET ..., version = version + 1, updated_at = SYS_EXTRACT_UTC(SYSTIMESTAMP), updated_by = :actor
    WHERE id = :record_id AND version = :expected_version;
   ```
3. If `rowcount == 0` (the record was modified concurrently by another user), the transaction rolls back and FastAPI returns **HTTP `409 Conflict`** with an HTMX conflict banner displaying the conflicting state and prompting a reload/merge. Silent last-write-wins overwrites are strictly prohibited.

## 5. Immutable Field-Level Audit Trail (`AUDIT_FIELD_LOG`)

Every single-row mutation, Tabulator bulk update, Excel round-trip commit, and ticketed data remediation script **must** write field-level deltas atomically inside the **same database transaction** as the business mutation:

```sql
CREATE TABLE AUDIT_FIELD_LOG (
    id              NUMBER(19) GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    app_slug        VARCHAR2(64 CHAR)  NOT NULL,
    table_name      VARCHAR2(128 CHAR) NOT NULL,
    record_pk       VARCHAR2(128 CHAR) NOT NULL,
    action_type     VARCHAR2(32 CHAR)  NOT NULL
                    CHECK (action_type IN ('INSERT', 'UPDATE', 'DELETE', 'BULK_UPDATE', 'EXCEL_IMPORT', 'REMEDIATION')),
    field_name      VARCHAR2(128 CHAR) NOT NULL,
    old_value       CLOB               NULL,
    new_value       CLOB               NULL,
    actor_username  VARCHAR2(128 CHAR) NOT NULL,
    actor_ip        VARCHAR2(64 CHAR)  NULL,
    ticket_ref      VARCHAR2(64 CHAR)  NULL,
    correlation_id  VARCHAR2(36 CHAR)  NOT NULL,
    changed_at      TIMESTAMP(6)       DEFAULT SYS_EXTRACT_UTC(SYSTIMESTAMP) NOT NULL
);
CREATE INDEX IDX_AUDIT_ENTITY ON AUDIT_FIELD_LOG (app_slug, table_name, record_pk, changed_at);
CREATE INDEX IDX_AUDIT_ACTOR  ON AUDIT_FIELD_LOG (actor_username, changed_at);
CREATE INDEX IDX_AUDIT_CORR   ON AUDIT_FIELD_LOG (correlation_id);
```

- **No `UPDATE`/`DELETE` on `AUDIT_FIELD_LOG`:** `SVC_FASTAPI_RW` receives only `SELECT` and `INSERT` privileges on `AUDIT_FIELD_LOG`.
- **Table Data Macro Parity:** Legacy Access `BeforeChange`, `AfterInsert`, and `AfterUpdate` auditing macros (`[Old].[Field]`, `Updated()`) are replaced cleanly by the FastAPI service-layer audit writer.
