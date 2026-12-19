---
doc_id: AREA-04
tier: 2
status: Proposed
owner: Data Platform Lead
supersedes:
  - v1.0-AREA-04-duckdb-local-federation
  - v2.0-AREA-04-trino-federation-over-replicas
depends_on:
  - docs/00-governance/04-program-assumptions-register.md
  - docs/01-architecture/04-oceanbase-htap-reporting-and-isolation.md
  - docs/02-adrs/AREA-03-oceanbase-oracle-mode-and-shared-pooling.md
ai_load_trigger: Stage 3, Stage 4a
ci_gate: python3 scripts/export_manifests.py --validate-only + pytest tests/test_queries.py
---

# AREA-04 — OceanBase HTAP Oracle Mode Columnstore, `DBMS_RLS` & Resource Isolation

## Y-Statement Summary

In the context of serving IT-authored operational reports, crosstabs, Archetype 2 reporting hubs, and external reference joins across 200+ migrated Access databases developed on **Oracle 23ai Free Docker (Months 1–3)** and running on **OceanBase Enterprise HTAP Oracle Mode (Month +3)** without starving OLTP transactions, facing the operational complexity of maintaining Trino, Cloudera Apache Iceberg, Apache Ranger, and separate MySQL Read Replicas, we decided for **OceanBase Enterprise HTAP Oracle Mode (Columnstore + Materialized Views + Read-Only Replicas + `DBMS_RESOURCE_MANAGER` + native `DBMS_RLS` + `CREATE DATABASE LINK`/OMS)** accessed strictly by IT-authored FastAPI/Celery pools (`SVC_FASTAPI_RO` under `BI_OLAP`, per `ASM-05`) and neglected Trino/Cloudera/Ranger, DuckDB, and Apache Impala, to collapse OLTP and OLAP into a single Oracle-compatible HTAP engine with kernel-level VPD security and native CPU/IOPS isolation, accepting OMS/ETL sync for non-Oracle external DBMS sources.

## Context and Problem Statement

Earlier architecture iterations routed BI and cross-DBMS federation through **Trino over MySQL Read Replicas + Cloudera Apache Iceberg + Apache Ranger**. While technically sound for a MySQL + Cloudera estate, operating four separate distributed data-platform tiers introduces substantial provisioning, policy-synchronization, Kerberos-delegation, and compaction overhead. Because the company will have **fully licensed OceanBase Enterprise (v4.3/v4.4 HTAP)** in ~3 months (`ASM-04`), OceanBase's built-in columnar engine, Read-Only Replicas, ODP routing, and Resource Manager eliminate the entire Trino + Cloudera + Ranger middleware stack.

## Considered Options

1. **OceanBase Enterprise HTAP (Hybrid Rowstore/Columnstore + Read-Only Replicas + ODP Routing + `DBMS_RESOURCE_MANAGER` + OMS/External Tables)**
2. **Trino over MySQL Read Replicas + Cloudera Iceberg + Apache Ranger**
3. **DuckDB embedded federation** *(rejected: single-process, no multi-user BI wire protocol/RLS)*
4. **Apache Impala external JDBC tables** *(rejected: no HMS persistence, limited type/pushdown support)*

## Decision Outcome

Chosen option: **Option 1 — OceanBase Enterprise HTAP**.

### Concrete Technical Mandates

- **HTAP Storage Engine:** Store operational tables in OceanBase Rowstore; enable hybrid columnstore (`WITH COLUMN GROUP(all columns, each column)`) or **Materialized Views (`MV_<SLUG>_*`)** for analytical tables, multi-step Make-Table chains, and Archetype 2 BI hubs upon Month +3 cutover to OceanBase.
- **Strict OLTP vs. OLAP Resource Isolation:**
  - Configure **`DBMS_RESOURCE_MANAGER`** with separate `OLTP_TP` (`SVC_FASTAPI_RW`) and `BI_OLAP` (`SVC_FASTAPI_RO`) Resource Groups enforcing hard `MAX_CPU`, `MAX_IOPS`, and query timeout caps.
  - Configure ODP (`:2883`) routing policies for `SVC_FASTAPI_RO` to prefer **Read-Only / Columnstore Replicas** (`WEAK` consistency / `READONLY_ZONE_FIRST`).
- **Native Kernel-Level Security (`DBMS_RLS`):** Enforce row-level security uniformly across Oracle Free Docker Dev (Months 1–3) and OceanBase Oracle Mode (Month +3) via FastAPI RBAC + **`DBMS_RLS.ADD_POLICY`** (`DBMS_SESSION.SET_IDENTIFIER` per checked-out `SVC_FASTAPI_RO` connection, `AREA-06`).
- **External Legacy DBMS Tables (Access Type 4 ODBC Links):** Use native **`CREATE DATABASE LINK`** for external corporate Oracle databases, or sync external SQL Server/PostgreSQL reference tables into read-only `REF_<SOURCE>` schemas via **OMS** / scheduled incremental ETL (or OceanBase External Tables on Corporate S3).
- **Retire Trino, Cloudera Iceberg, Apache Ranger, and Cloudera Ozone:** Do not provision `cm_trino`, `etc/resource-groups.json`, or Iceberg compaction jobs.

## Consequences

- **Positive:** Eliminates 4 distributed infrastructure systems (MySQL, Trino, Cloudera Iceberg, Apache Ranger); delivers real-time operational reporting without ETL lag; drastically reduces squad complexity and cutover time; unified Oracle SQL dialect across both OLTP and reporting.
- **Negative / Trade-offs:** External non-Oracle DBMS tables require OMS/ETL sync into OceanBase rather than live cross-DBMS JDBC federation; requires Month +3 Enterprise OceanBase delivery for production HTAP cutover (`DQ-01`).

## Automated Confirmation & CI Gate

- **Verification Command / Check:** `python3 scripts/export_manifests.py --validate-only` (verifies `oceanbase_tenant`, `wire_protocol_mode == "oracle"`, and rejects lingering `trino`/`cloudera`/`superset`/`tableau` configs) + `pytest tests/test_queries.py` (`EXPLAIN PLAN` against Oracle 23ai Free Docker in Months 1–3 and OceanBase Enterprise Oracle Mode staging at Month +3).
- **Failure Condition:** Heavy reporting/export queries routed via `SVC_FASTAPI_RW` without `BI_OLAP` Resource Group isolation, or unapproved Trino/Cloudera/Tableau dependencies reintroduced.

## Review Trigger

Re-evaluate upon Month-3 Enterprise OceanBase commissioning (`DQ-01`) or if a specific external legacy DBMS cannot be synced via OMS/ETL and strictly requires live ad-hoc JDBC federation.
