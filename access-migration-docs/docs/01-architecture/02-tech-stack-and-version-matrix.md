---
doc_id: ARCH-02
tier: 2
status: Proposed
owner: Lead Architect
supersedes: []
depends_on:
  - docs/00-governance/03-oss-license-and-security-policy.md
  - docs/00-governance/04-program-assumptions-register.md
  - docs/01-architecture/01-reference-architecture.md
ai_load_trigger: Package selection, pyproject.toml, Dockerfiles, CI
ci_gate: pip-licenses allowlist
---

# Technology Stack, Version Matrix & 2026 License Audit

This document is the authoritative Bill of Materials (BOM) for the MS Access Migration Factory. Because all applications are strictly internal/in-house software (`GOV-003`, `ASM-02`) following a strictly **IT-implemented requirements model (`ASM-05`)**, both permissive (`MIT`, `Apache-2.0`, `BSD`, `0BSD`, `ISC`, `PSF-2.0`) and OSI-approved copyleft (`GPL`, `LGPL`, `AGPL`, `MPL-2.0`, `EPL-2.0`) open-source libraries are acceptable, integrated with corporate-licensed **OceanBase Enterprise HTAP** and **Existing Corporate S3 Object Storage** (`ASM-04`).

## 1. Master Component Bill of Materials

| Layer | Approved Component | Pinned Version / Baseline | License | Role in Platform | 2026 Revision / Caveat |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Runtime** | **Python** | `>=3.11` (3.12 recommended) | PSF-2.0 | FastAPI web apps, Celery workers, ETL & factory CLI | Required ≥3.11 by WeasyPrint 70.x. |
| **Export & Inventory (Stage 2)** | **`msaccess-vcs-addin`** (+ optional `msaccess-vcs-mcp`) | `v5.1.x` (format `5.1.0`) | Free OSS *(verify repo LICENSE)* | Deterministic `.sql`+`.json` queries, fixed 60-twip form layouts, headless Windows export | Run strictly on isolated Windows runner against snapshot copies via `export_access_vcs.ps1`; scrub `.env` immediately. |
| **Unified HTAP Database (OLTP + OLAP)** | **OceanBase Enterprise (Oracle Mode)** *(**Oracle Database 23ai Free Docker** during Months 1–3 Dev/CI)* | `v4.3.x` / `v4.4.x` + ODP (`:2883`); Dev/CI: `container-registry.oracle.com/database/free:latest` or `gvenzl/oracle-free:latest` (`FREEPDB1`, `:1521`) | Corporate OceanBase License / Oracle Free Use | Replaces MySQL, Trino, Cloudera Iceberg, and Apache Ranger: isolated `ACCESS_<APP>` schemas, Rowstore OLTP, Columnstore/MV OLAP, `DBMS_RESOURCE_MANAGER`, native `DBMS_RLS` (VPD), `DBLink`, Tenant Audit | Public `oceanbase/oceanbase-ce` Docker supports MySQL mode only; develop & test on Oracle Free Docker (`:1521/FREEPDB1`) in Months 1–3, then switch connection string to OceanBase ODP `:2883` at Month +3 (`ASM-04`). |
| **Python DB Driver & ORM** | **`python-oracledb` (Thin Mode)** + **SQLAlchemy** + **Alembic** | `oracledb` latest (Thin Mode), SQLAlchemy `2.0.x` (`oracle+oracledb://`) | Apache-2.0 / UPL-1.0 / MIT | Pure-Python Oracle wire-protocol driver (zero Instant Client binary needed), shared `QueuePool`, schema DDL migrations | Connects identically to Oracle (`:1521`) in dev and OceanBase Oracle Mode ODP (`:2883`) in prod. Replaces legacy `cx_Oracle` and `PyMySQL`. |
| **Reverse Proxy & SSO** | **Nginx OSS** + **Authlib** | Nginx OSS latest, Authlib latest | BSD-2-Clause / BSD-3-Clause | Domain sub-path routing (`/apps/<domain>/<slug>/`), TLS termination, OIDC SSO | Drops all `/superset/` proxy/iframe rules (`AREA-02`). |
| **Web UI & Forms** | **FastAPI** + **Jinja2** + **HTMX** + **Tabulator** + **Pico CSS** + **Pydantic v2** | FastAPI latest, HTMX `2.x`, Tabulator `6.x` | MIT / BSD-3 / 0BSD (HTMX) | IT-built forms, master-detail subforms, datasheets, bulk updates; zero JS build step | Avoids low-code SSO paywalls, source-available licenses, and multi-platform runtime sprawl. |
| **Sessions, Cache & Broker** | **Valkey** + **Celery** (`redis-py` / `kombu`) | Valkey `8.1` / `9.x`, Celery `5.x` | BSD-3-Clause / BSD | FastAPI sessions, KPI cache, async broker for PDF/Excel/email jobs | **Replaces Redis 7.2/8.x:** RS 7.2 hit EOL Feb 2026; avoids `RSALv2`/`SSPLv1` source-available terms. |
| **Paginated PDF (1–50 pg)** | **WeasyPrint** | `>=70.0` (70.x, Sept 2026+) | BSD-3-Clause | HTML/CSS `@page` invoices, statements, compliance letters | Pure-Python `pydyf`, requires OS Pango ≥1.44 & HarfBuzz. Pin ≥70.0 for CVE-2026-55073, CVE-2026-49452, CVE-2025-68616; lock down custom `url_fetcher`. |
| **Paginated PDF (100–500+ pg)** | **Typst (`typst-py`)** | Latest Apache-2.0 wheel | Apache-2.0 | High-volume banded ledgers, month-end batches, byte-deterministic archival PDFs | 55x faster than WeasyPrint on 500p ledgers (157 ms vs 8.7 s); single wheel, zero OS deps. |
| **Object Storage (PDFs, Archives, Snapshots)** | **Existing Corporate S3-Compatible Storage** + **`boto3`** | Corporate S3 / `boto3` latest | Corporate License / Apache-2.0 | Generated Celery PDFs, Typst PDF cache, frozen `.accdb`/`.mdb` cold archives, remediation snapshots | Already fully licensed (`ASM-04`). Replaces Cloudera Ozone S3 and archived MinIO CE. *(Access BLOB/Attachment columns remain out of scope per `ASM-01`.)* |
| **Reporting, Crosstabs & Excel Round-Trip** | **FastAPI + Tabulator + `openpyxl`** *(+ WeasyPrint/Typst PDF)* | FastAPI latest, Tabulator `6.x`, `openpyxl` latest | MIT | IT-authored operational reports, crosstab views, Excel downloads & controlled Excel uploads over OceanBase `SVC_FASTAPI_RO` / `SVC_FASTAPI_RW` | **Enterprise Tableau, Apache Superset, and end-user SQL clients (DBeaver/ODC) eliminated per `ASM-05`.** DBAs/SREs retain ODC strictly for IT ops. |
| **Factory Parsing, ETL & QA** | **`sqlglot`**, **`tree-sitter-vba`**, **`openpyxl`**, **`pypdf`**, **`pypdfium2`**, **`pytest`**, **`ruff`**, **`mypy`**, **`pip-licenses`** | `sqlglot` `30.x`, latest OSS releases | MIT / BSD-3 / Apache-2.0 | SQL AST pre-transpilation, VBA CST chunking, Excel round-trips, PDF assertions, license CI gate | Lightweight defaults; GPL/AGPL PDF tools (`Poppler`, `Ghostscript`, `PyMuPDF`) are permitted in-house if needed. |

## 2. Oracle Dev (Months 1–3) -> OceanBase Oracle-Mode (Month +3) Switchover Discipline

Because development runs on **Oracle Database** for Months 1–3 and switches over to **OceanBase Enterprise Oracle Mode** at Month +3 (`ASM-04`), every migrated schema, query, and service must obey strict **Oracle-to-OceanBase portable SQL rules** from Day 1:

1. **Zero-Code-Change Connection Switch (`oracle+oracledb://`):** Use `python-oracledb` Thin Mode against **Oracle Database Free Docker** (`localhost:1521/?service_name=FREEPDB1`) during Months 1–3 Dev/CI, switching purely via environment config to OceanBase ODP (`:2883/?service_name=<tenant>` with `user@<tenant>` + TLS) at Month +3. Never hardcode port `1521` or OCI Thick-Mode calls unless explicitly approved.
2. **Portable Oracle Data Types & Empty-String Trap:** Always use `VARCHAR2(N CHAR)` (never `BYTE`), `NUMBER(19, 4)` for `Currency`, `NUMBER(1)` with `CHECK (col IN (0, 1))` for `Yes/No`, `TIMESTAMP(3)`/`TIMESTAMP(6)` for dates, `CLOB` for Memo, and `GENERATED BY DEFAULT AS IDENTITY` for `AutoNumber`. Remember both Oracle and OceanBase Oracle Mode treat **`''` (empty string) as `NULL`**—normalize in ETL/Pydantic and rewrite `= ''` to `IS NULL` (`SPEC-01`).
3. **Avoid Non-Portable Oracle-Only Extensions:** Do **not** depend on Oracle-only OS/proprietary packages absent or restricted in OceanBase Oracle Mode (`UTL_FILE`, `UTL_HTTP`, Oracle Advanced Queuing, proprietary `XMLDB` quirks, or `SYS` internal views). Stick to ANSI/portable Oracle SQL, `DBMS_RLS`, `DBMS_SESSION`, `DBMS_RESOURCE_MANAGER`, and `CREATE DATABASE LINK`.
4. **Month +3 Cutover Smoke Test:** Run the full Alembic upgrade, `parity_check.py`, `DBMS_RLS` VPD test suite, and `EXPLAIN PLAN` benchmarks against OceanBase Enterprise Oracle Mode UAT before cutting over Wave 1.

## 3. Explicitly Excluded / Retired Technologies (Do Not Introduce)

| Excluded / Retired Component | Replacement | Reason for Exclusion |
| :--- | :--- | :--- |
| **Standalone MySQL 8.0 / 8.4 / 9.7 Clusters & `PyMySQL` / `cx_Oracle`** | Oracle Dev (Months 1–3) -> OceanBase Enterprise Oracle Mode + `python-oracledb` Thin Mode | Replaced by corporate-licensed OceanBase HTAP in Oracle wire-protocol mode (`ASM-04`); `cx_Oracle` is deprecated. |
| **Trino, Cloudera Iceberg, Apache Ranger, Cloudera Ozone, Apache Impala** | OceanBase HTAP (Columnstore + Resource Manager + RLS/Masking Views) + Existing Corporate S3 | Replaced by unified HTAP engine and existing Corporate S3 (`ASM-04`), drastically reducing moving parts. |
| **Enterprise Tableau, Apache Superset & End-User SQL Clients (DBeaver CE / ODC)** | IT-authored FastAPI reports + Tabulator grids + `openpyxl` Excel + WeasyPrint/Typst PDF over OceanBase `SVC_FASTAPI_RO` | Eliminated per `ASM-05` (strictly IT-implemented requirements model; zero end-user ad-hoc SQL or self-service BI authoring). DBAs/SREs retain ODC strictly for IT operations. |
| **DuckDB** *(for shared BI)* | OceanBase Columnstore / Read-Only Replicas | Embedded single-process engine lacking multi-user BI wire protocols and centralized RBAC/RLS. |
| **Redis 7.2 RS Cluster / 7.4+ (RSALv2/SSPLv1)** | Valkey 8.1 / 9.x | RS 7.2 EOL Feb 2026; source-available `RSALv2`/`SSPLv1` restrictions. |
| **MinIO Community Edition** | Existing Corporate S3-Compatible Storage | Maintenance-only/archived lifecycle status; redundant with existing Corporate S3. |
| **Appsmith CE, Budibase, ToolJet, Directus, NocoDB** | FastAPI + Jinja2 + HTMX + Tabulator | Source-available licenses (NocoDB/Directus), SSO/RBAC/audit paywalls (Appsmith CE), or low-code runtime sprawl across 200+ apps. |
