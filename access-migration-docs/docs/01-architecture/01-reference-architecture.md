---
doc_id: ARCH-01
tier: 2
status: Proposed
owner: Lead Architect
supersedes: []
depends_on:
  - docs/00-governance/02-program-charter-and-triage.md
  - docs/00-governance/03-oss-license-and-security-policy.md
  - docs/00-governance/04-program-assumptions-register.md
ai_load_trigger: Onboarding, ARB review, architectural context
ci_gate: none
---

# Target Enterprise Reference Architecture (Oracle Free Docker Dev -> OceanBase Oracle Mode HTAP + Corporate S3 + Unified FastAPI)

## 1. Architectural Vision: Untangling Desktop MS Access Simply

Desktop Microsoft Access tightly coupled six distinct concerns inside a single `.accdb`/`.mdb` file on a shared network drive: transactional storage, cross-database federation (ODBC Linked Tables), data-entry UI forms/datasheets, VBA/macro automation, paginated print layout, and reporting.

By standardizing on the company's fully licensed **OceanBase Enterprise HTAP (v4.3/v4.4 Oracle Wire-Protocol Mode, available Month +3)**—developed and validated during **Months 1–3 on Oracle Database 23ai Free Docker (`FREEPDB1`)** using **`python-oracledb` Thin Mode**—paired with **Existing Fully-Licensed Corporate S3-Compatible Object Storage** and a **strictly IT-implemented FastAPI presentation/reporting plane (`ASM-05`, zero Enterprise Tableau or end-user SQL/design tools)**, we collapse the entire platform into a **remarkably simple, single-pane 3-plane enterprise architecture**:

```text
┌───────────────────────────────────────────────────────────────────────────────────────┐
│ PLANE 1: PRESENTATION, GATEWAY & UNIFIED PORTAL PLANE (100% IT-IMPLEMENTED — ASM-05)  │
│  ┌──────────────────────────────────────────────────────────────────────────────────┐ │
│  │ Nginx Reverse Proxy + TLS + Authlib OIDC (Valkey Shared-Session SSO)             │ │
│  │  • / & /portal/nav  (Unified App Portal — RBAC-filtered authorized DB launcher)  │ │
│  │  • /static/ui-shell/ (Shared migration-ui-shell Pico CSS + HTMX + Tabulator)     │ │
│  │  • /apps/<domain>/<slug>/ (IT-built Forms, Tabulator Data Grids, Reports, Excel) │ │
│  │  *(Zero end-user ad-hoc SQL, zero user design tools, zero Tableau/Superset)*     │ │
│  └────────────────────────────────────────┬─────────────────────────────────────────┘ │
└───────────────────────────────────────────┼───────────────────────────────────────────┘
                                            │ All User Traffic (OLTP + Reports + Exports)
                                            ▼
┌───────────────────────────────────────────────────────────────────────────────────────┐
│ PLANE 2: DOMAIN APPLICATION, REPORTING & ASYNC WORKER PLANE                           │
│  ┌───────────────────────────────────────────────┐   ┌──────────────────────────────┐ │
│  │ Modular FastAPI Apps (Domain / Tier Grouped   │   │ Valkey 8.1/9.x (BSD)         │ │
│  │ + Standalone Outlier Escape Hatch — AREA-02)  │   │ + Celery 5.x Workers         │ │
│  │  • Pydantic v2 validation + OIDC RBAC         ├──►│  • WeasyPrint 70.x (1–50p)   │ │
│  │  • Tabulator Operational Data Grids           │   │  • Typst (100–500+p ledgers) │ │
│  │  • Controlled Excel Download/Upload (openpyxl)│   │  • openpyxl large exports    │ │
│  │  • Optimistic Locking (HTTP 409) + Audit Log  │   │  • Graph API / SMTP notices  │ │
│  │  • python-oracledb Thin Mode + SQLAlchemy 2.0 │   └──────────────┬───────────────┘ │
│  │    - OLTP RW Pool (SVC_FASTAPI_RW -> OLTP_TP) │                  │                 │
│  │    - Report RO Pool (SVC_FASTAPI_RO -> BI_OLAP)                  │                 │
│  └──────────┬─────────────────────────┬──────────┘                  │                 │
└─────────────┼─────────────────────────┼─────────────────────────────┼─────────────────┘
              │ OLTP RW                 │ Reports / Crosstabs (RO)    │ PDFs / Archives
              │ Months 1–3: Oracle Free │ Months 1–3: Oracle Free     │ (boto3)
              │ :1521/FREEPDB1 ->       │ :1521/FREEPDB1 ->           │
              │ Month +3: ODP :2883     │ Month +3: ODP :2883 (RO)    │
              ▼                         ▼                             ▼
┌─────────────────────────────────────────────────────┐   ┌─────────────────────────────┐
│ PLANE 3: UNIFIED HTAP DATA & GOVERNANCE PLANE       │   │ EXISTING CORPORATE S3       │
│  ┌───────────────────────────────────────────────┐  │   │ (Fully Licensed, via boto3) │
│  │ Months 1–3 Dev/CI: Oracle 23ai Free Docker    │  │   │  • Generated Celery PDFs &  │
│  │ Month +3 Prod: OceanBase Enterprise v4.3/v4.4 │  │   │    Typst PDF Cache          │
│  │                (Oracle Wire-Protocol Mode)    │  │   │  • Frozen .accdb/.mdb Cold  │
│  │  • 3–4 Domain Tenants (ob_tenant_01..04)      │  │   │    Archives + Parity JSON   │
│  │  • Isolated Schemas: ACCESS_<SLUG>            │  │   │  • Remediation Snapshots    │
│  │  • OLTP Rowstore (SVC_FASTAPI_RW)             │  │   │  *(Zero Cloudera Ozone /    │
│  │  • OLAP Columnstore / Real-Time MVs           │  │   │    MinIO needed; ASM-01     │
│  │    + Read-Only Replicas (SVC_FASTAPI_RO)      │  │   │    still assumes no Access  │
│  │  • DBMS_RESOURCE_MANAGER (OLTP_TP vs BI_OLAP) │  │   │    BLOB/Attachment columns)*│
│  │  • DBMS_RLS (VPD) + Masking Views + Audit     │  │   │                             │
│  │  • External ERP sync via DBLink / OMS         │  │   │                             │
│  └───────────────────────────────────────────────┘  │   └─────────────────────────────┘
└─────────────────────────────────────────────────────┘
```

## 2. Strict Workload Isolation Inside Unified OceanBase Oracle-Mode HTAP

Even though all traffic flows through FastAPI into a unified OceanBase cluster, **strict logical and resource isolation** between OLTP writes and heavy reporting reads remains mandatory:

1. **All OLTP Writes & Operational Grids Flow Through FastAPI -> `SVC_FASTAPI_RW` (`OLTP_TP`):**
   - End users interact with IT-managed HTMX forms, **Tabulator operational data grids** (including inline/bulk editing), and **controlled Excel (`openpyxl`) download/upload round-trips**.
   - Every write enforces OIDC RBAC, Pydantic schema validation, optimistic concurrency (`VERSION` column -> HTTP `409 Conflict`), and atomic field-level change recording in `AUDIT_FIELD_LOG`.
   - During **Months 1–3**, FastAPI connects to **Oracle Database 23ai Free Docker** (`localhost:1521/FREEPDB1`); at **Month +3**, connection strings switch cleanly to **OceanBase Enterprise Oracle Mode ODP** (`:2883`) with zero application code rewrite.
2. **All Heavy Reports, Crosstabs & Exports Flow Through FastAPI/Celery -> `SVC_FASTAPI_RO` (`BI_OLAP`):**
   - **MySQL, Trino, Cloudera Iceberg, Apache Ranger, Cloudera Ozone, Apache Superset, Enterprise Tableau, and end-user DBeaver/ODC access are ALL eliminated** (`ASM-04`, `ASM-05`).
   - Heavy IT-authored report queries, crosstab aggregations, and batch Excel/PDF exports route via **ODP (`obproxy`, port `2883`)** to **Read-Only / Columnstore Replicas** under the capped **`BI_OLAP` Resource Group** (`DBMS_RESOURCE_MANAGER`), guaranteeing large reports never starve OLTP CPU or disk IOPS.
   - Row-level security and column masking are enforced uniformly by **FastAPI OIDC RBAC** plus native Oracle/OceanBase **`DBMS_RLS` (VPD)** / governed views (`V_<SLUG>_*`) for Tier-1 SOX defense-in-depth.

## 3. Core Architectural Simplifications (`ASM-01`–`ASM-06`)

1. **Oracle Free Docker (Months 1–3) -> OceanBase Enterprise Oracle Mode HTAP (Month +3) (`AREA-03`, `AREA-04`, `ASM-04`):** Single Oracle-compatible distributed engine accessed via **`python-oracledb` Thin Mode** (`oracle+oracledb://`) with native Rowstore + Columnstore, Real-Time Materialized Views, ODP read/write splitting, `DBMS_RESOURCE_MANAGER`, `DBMS_RLS` (VPD), and `CREATE DATABASE LINK`.
2. **Strictly IT-Implemented Requirements Model (`AREA-06`, `ASM-05`):** Eliminates Enterprise Tableau, Apache Superset, end-user SQL clients (DBeaver CE/ODC restricted to IT DBAs/SREs), and end-user "Design View" / custom layout builders (`user_saved_views`). Retains Tabulator operational data grids and `openpyxl` Excel download/upload round-trips.
3. **Existing Fully-Licensed Corporate S3 (`ASM-04`):** Accessed via `boto3` for Celery PDF delivery/caching, frozen `.accdb`/`.mdb` cold archives, and remediation snapshots—while `ASM-01` continues assuming zero Access BLOB/Attachment/OLE columns in initial scope.
4. **Valkey 8.1/9.x replaces Redis 7.2/8.x (`AREA-05`):** Clean BSD-3-Clause broker and shared-session SSO store.
5. **Dual-Track PDF Rendering (WeasyPrint 70.x + Typst `typst-py`) (`AREA-07`):** Offloads 100–500+ page banded ledgers to Typst (55x faster) while keeping WeasyPrint 70.x for 1–50 page HTML/CSS documents.
6. **Direct Windows Extraction (`msaccess-vcs-addin` v5.1) (`AREA-10`, `ASM-03`):** Exports active databases directly from snapshot copies with automated pre-Git secret scrubbing (`scrub_legacy_secrets.py`).
7. **Unified App Portal & Deployment-Agnostic UI Shell (`AREA-02`, `AREA-08`, `SPEC-04`):** Lightweight FastAPI **Unified App Portal** at `/` and `/portal/nav` consumes `portal_catalog.json` (`scripts/export_manifests.py --emit-portal-catalog`) to display every migrated database the signed-in user is authorized to access via AD groups—backed by **Valkey shared-session SSO** and `migration-ui-shell` so the UI stays unified regardless of backend packaging.
8. **Fail-Closed Dev Auth Bypass & Deferred Production Security (`ASM-06`, `AREA-01`, `TOOL-02`):** During local development and testing (`APP_ENV=dev|test`), `AUTH_MODE=dev_bypass` enables frictionless workspace execution without waiting for AD/OIDC/PII sign-off, while `export_manifests.py --prod` hard-blocks Stage 5 cutover until real owner, AD groups, PII/RLS review, and `AUTH_MODE=oidc_prod` are finalized.

## 4. Mapping MS Access Constructs to Target Planes

| Legacy MS Access Object | Target Plane & Implementation | Canonical Spec |
| :--- | :--- | :--- |
| Local Tables & Split Backends | Oracle 23ai Free Docker (Months 1–3) -> OceanBase Enterprise Oracle Mode (`ACCESS_<SLUG>`) via `python-oracledb` Thin Mode + SQLAlchemy 2.0 + Alembic | `docs/03-component-specs/01-tables-types-collations-and-etl.md` |
| External ODBC Linked Tables | OceanBase read-only synced reference tables (OMS / incremental ETL) or `CREATE DATABASE LINK` to external Oracle instances | `docs/01-architecture/04-oceanbase-htap-reporting-and-isolation.md` |
| Select, Crosstab & Action Queries | 4-lane routing: OLTP Rowstore SQLAlchemy (`SVC_FASTAPI_RW`), `DBLink`/ref-view joins, OceanBase Columnstore/MV IT-authored report views (`SVC_FASTAPI_RO`), Python Action Services | `docs/03-component-specs/03-queries-and-sql-dialect-rules.md` |
| Bound Forms, Subforms & Data Grids | FastAPI + Jinja2 + HTMX + **Tabulator operational data grids** (browse/filter/sort/inline & bulk edit) + **controlled `openpyxl` Excel download/upload** | `docs/03-component-specs/04-forms-datasheets-and-bulk-edits.md` |
| Operational Reports, Crosstabs & Print Layouts | IT-authored FastAPI HTML/Tabulator report views, `openpyxl` Excel exports, and Celery + WeasyPrint 70.x / Typst -> Corporate S3 PDFs | `docs/03-component-specs/05-reports-weasyprint-typst-and-excel.md` |
| VBA Modules, Macros & COM Calls | Typed Python domain services + Graph API/SMTP/`openpyxl`/Corporate S3 (`boto3`) | `docs/03-component-specs/06-vba-macros-and-com-replacements.md` |
