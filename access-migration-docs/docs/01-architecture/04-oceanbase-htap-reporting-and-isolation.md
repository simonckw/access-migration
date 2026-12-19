---
doc_id: ARCH-04
tier: 2
status: Proposed
owner: Data Platform Lead
supersedes: []
depends_on:
  - docs/01-architecture/01-reference-architecture.md
  - docs/02-adrs/AREA-04-oceanbase-htap-isolation-and-dblinks.md
  - docs/02-adrs/AREA-06-it-authored-reporting-and-rls-policy.md
ai_load_trigger: Stage 3, Stage 4a, Stage 4d
ci_gate: python3 scripts/export_manifests.py --validate-only
---

# OceanBase HTAP Reporting, Resource Isolation & Security Policies

## 1. Unified OceanBase HTAP for Strictly IT-Authored Reporting (`ASM-04`, `ASM-05`)

With fully licensed **OceanBase Enterprise (v4.3/v4.4 Oracle Wire-Protocol Mode)** arriving at Month +3 (and **Oracle Database 23ai Free Docker** serving as the Months 1–3 Dev/CI engine per `ASM-04`), paired with our strictly **IT-implemented requirements model (`ASM-05`)**, all operational reports, crosstabs, summaries, Excel exports, and paginated PDFs are implemented by IT inside **FastAPI + Celery** directly over **OceanBase HTAP**:

- **Zero External BI Middleware:** **Trino, Cloudera Iceberg, Apache Ranger, Apache Superset, Enterprise Tableau, and end-user SQL clients (DBeaver CE / OceanBase ODC for business users) are all eliminated.** DBAs and SREs use OceanBase ODC strictly for IT administration and ticketed operations.
- **Zero ETL Delay for Operational Reporting:** Transactional writes land in OceanBase Rowstore (`SVC_FASTAPI_RW`) and are immediately queryable via OceanBase Columnstore / Read-Only Replicas and Materialized Views (`SVC_FASTAPI_RO`).
- **Native Oracle VPD (`DBMS_RLS`) & `DBLink` Portability:** Both Oracle 23ai Free Docker (Months 1–3 Dev/CI) and OceanBase Enterprise Oracle Mode (Month +3 Prod) implement **`DBMS_RLS`**, **`DBMS_SESSION.SET_IDENTIFIER`**, and **`CREATE DATABASE LINK`**, keeping reporting SQL and security policies portable across the Month +3 switchover.

## 2. Control 1 — HTAP Workload Isolation (Columnstore, ODP Routing & Resource Manager)

Heavy IT-authored reports, crosstabs, and batch PDF/Excel exports **must never starve FastAPI OLTP transactions**. Enforce three-layer HTAP isolation inside every OceanBase tenant:

1. **ODP Read-Only / Columnstore Routing (`SVC_FASTAPI_RO`):**
   - Configure FastAPI read-only reporting endpoints and Celery PDF/Excel export workers to connect through ODP (`:2883`) using `SVC_FASTAPI_RO@<tenant>` with weak-read / Read-Only Replica routing (`ob_read_consistency = WEAK` / `ob_route_policy = COLUMN_STORE_ONLY` or `READONLY_ZONE_FIRST`).
2. **Columnstore & Real-Time Materialized Views:**
   - For heavy multi-table joins, crosstab aggregations, and Archetype 2 reporting hubs, define hybrid columnstore storage (`WITH COLUMN GROUP(all columns, each column)`) or OceanBase **Real-Time / Scheduled Materialized Views** (`MV_<SLUG>_*`) so analytical scans execute vectorized columnar reads with zero rowstore lock contention.
3. **OceanBase Resource Manager (`DBMS_RESOURCE_MANAGER`):**
   - Assign `SVC_FASTAPI_RW` to the high-priority `OLTP_TP` Resource Group (guaranteed CPU & disk IOPS).
   - Assign `SVC_FASTAPI_RO` (reporting endpoints & Celery batch exports) to the capped `BI_OLAP` Resource Group with explicit `MAX_CPU`, `MAX_IOPS`, and `ob_query_timeout` ceilings so heavy month-end exports cannot degrade OLTP p95 latency.

## 3. Control 2 — External Legacy DBMS Integration (Access Type 4 Linked Tables)

When a legacy MS Access database contains external ODBC Linked Tables (Type `4`: Oracle, SQL Server, PostgreSQL):
- **External Oracle Databases (Native):** Use **`CREATE DATABASE LINK`** (supported identically in Oracle Free Docker Dev and OceanBase Enterprise Oracle Mode) for real-time read-only reference lookups, or sync high-concurrency tables via **OMS** into read-only `REF_<SOURCE>` schemas.
- **External Non-Oracle Databases (SQL Server / PostgreSQL):** Sync required read-only reference tables into dedicated OceanBase `REF_<SOURCE>` schemas via **OMS** or scheduled incremental Python ETL (or mount **OceanBase External Tables** backed by existing **Corporate S3**).

## 4. Control 3 — Unified FastAPI RBAC + Native `DBMS_RLS` (VPD) & Column Masking (`AREA-06`)

Because all business access flows exclusively through FastAPI (`ASM-05`), security enforcement is unified in one control plane with database-level defense-in-depth:

1. **Application-Layer RBAC & Scoping:** Every FastAPI report, data-grid, Excel export, and PDF endpoint enforces corporate OIDC AD-group authorization (`Depends(require_role(...))`) and parameterized row-level predicates matching `migration_manifest.json`.
2. **Kernel-Level `DBMS_RLS` (VPD) & Governed Views (`SVC_FASTAPI_RO`):** For apps declaring `row_level_scoping.enabled == true` or non-empty `column_masking`, `scripts/export_manifests.py --emit-ob-policies` generates deterministic **`DBMS_RLS.ADD_POLICY`** DDL and governed masking views (`ACCESS_<SLUG>.V_<SLUG>_RPT_*`). FastAPI sets `DBMS_SESSION.SET_IDENTIFIER(:actor_sam)` on the checked-out `SVC_FASTAPI_RO` connection (clearing it on return to the pool), and `SVC_FASTAPI_RO` receives `SELECT` **strictly on governed views**, never raw masked base tables.
3. **Enterprise Audit:** Enable Unified Auditing (Oracle dev) / OceanBase Enterprise Tenant Audit Logging (prod) for all DDL, `SVC_FASTAPI_RO` sensitive-view reads, and `AUDIT_FIELD_LOG` mutations, forwarded to corporate SIEM.
