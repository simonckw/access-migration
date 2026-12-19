---
doc_id: ARCH-03
tier: 2
status: Proposed
owner: SRE / DBA Lead
supersedes: []
depends_on:
  - docs/01-architecture/01-reference-architecture.md
  - docs/01-architecture/02-tech-stack-and-version-matrix.md
  - docs/02-adrs/AREA-02-nginx-and-domain-monoliths.md
  - docs/02-adrs/AREA-03-oceanbase-oracle-mode-and-shared-pooling.md
ai_load_trigger: Stage 3, infra provisioning, OceanBase tenant & pool sizing
ci_gate: pytest tests/test_db_pooling.py
---

# Hosting Topology & OceanBase Multi-Tenant HTAP Scale Engineering

## 1. Domain-Grouped Modular FastAPI Monoliths (vs. Microservice Sprawl)

After portfolio triage retires inactive files and routes read-only reporting hubs to OceanBase Columnstore + IT-authored FastAPI report/export views (`ASM-05`), the OLTP hosting tier must cleanly support **~85 surviving operational schemas** and scale safely to an upper-bound scenario of **220 active schemas**.

| Metric | 200 Standalone Microservices (Rejected) | 8 Domain Modular FastAPI Monoliths (Target) |
| :--- | :---: | :---: |
| **HA Web Pods (2 replicas/service)** | 400 web pods | **16 web pods** |
| **Baseline Python RSS (~350 MB/pod)** | ~140 GB baseline RAM | **~5.6 GB baseline RAM** |
| **CI/CD Pipelines & Auth/TLS Configs** | 200 independent pipelines | **8 domain pipelines** |
| **Nginx Sub-Path Mount** | 200 upstream blocks | `/apps/<domain>/<slug>/` across 8 upstreams |

**8 Recommended Business-Domain Monoliths:**
1. `finance` (`/apps/finance/<slug>/`)
2. `supply_chain` (`/apps/supply_chain/<slug>/`)
3. `hr` (`/apps/hr/<slug>/`)
4. `compliance` (`/apps/compliance/<slug>/`)
5. `operations` (`/apps/operations/<slug>/`)
6. `sales` (`/apps/sales/<slug>/`)
7. `rnd` (`/apps/rnd/<slug>/`)
8. `general_services` (`/apps/general_services/<slug>/`)

### 1a. Deployment-Independent Conversion (Convert 1-by-1 -> Merge or Split Later)

Because every migrated database adheres to the **Deployment-Neutral Module Contract** (`TOOL-03` Section 2a), squads convert databases **one by one** and decide deployment grouping independently at packaging time via a thin FastAPI entrypoint:

```python
# Standalone deployment entrypoint (1 converted DB) vs. Merged deployment entrypoint (N converted DBs):
app = create_platform_app()  # Attaches Authlib OIDC + Valkey shared-session SSO + shared QueuePool
for router in SELECTED_APP_ROUTERS:  # [invoice_router] standalone OR all finance routers merged
    app.include_router(router)
```

- **Zero Rewrites on Merge or Split:** Moving an app between a standalone container and a merged domain/tier monolith requires only updating `SELECTED_APP_ROUTERS` and the Nginx `/apps/<domain>/<slug>/` upstream—zero changes to SQL, models, templates, bookmarks, Unified App Portal entries, or Tableau URL Actions.
- **Two Mandatory Merge Rules:** (1) All merged apps must share the same pinned Python constraints baseline (`ARCH-02`); (2) only merge apps targeting the **same OceanBase tenant** (`ob_tenant_01..04`) and **same compliance/change-freeze cadence** (e.g., keep Tier-1 SOX Finance apps isolated from fast-changing Tier-3 departmental trackers).

## 2. OceanBase Multi-Tenant Oracle-Mode Topology (3–4 Domain Tenants Behind ODP)

Provision **3 to 4 domain-aligned OceanBase Enterprise Oracle-mode tenants** (`ob_tenant_01` through `ob_tenant_04`) on the corporate OceanBase cluster, accessed through **OceanBase Database Proxy (ODP / `obproxy`, port `2883`)**. During **Months 1–3 Dev/CI**, squads run **Oracle Database 23ai Free Docker** (`container-registry.oracle.com/database/free:latest` or `gvenzl/oracle-free:latest`, default PDB `FREEPDB1`, port `1521`) because the public `oceanbase/oceanbase-ce` Docker image supports MySQL mode only:

- **Schema Isolation:** Assign one isolated Oracle/OceanBase schema (`ACCESS_<APP>`) per surviving operational Access database (~29–55 schemas and ~725–1,375 tables per tenant assuming ~25 tables/DB).
- **Hard Tenant Resource Pools:** Each OceanBase tenant receives dedicated CPU, Memory (`MemStore`), and disk IOPS units (`RESOURCE UNIT` + `RESOURCE POOL`), preventing noisy-neighbor cross-domain contention at the storage engine level.
- **Built-In HTAP Read/Write Isolation:** Within each tenant, configure **Read-Only / Columnstore Replicas** and **OceanBase Resource Manager (`DBMS_RESOURCE_MANAGER`)** groups (`OLTP_TP` for `SVC_FASTAPI_RW` vs. `BI_OLAP` for `SVC_FASTAPI_RO`) so IT-authored reporting/export queries routed via ODP never degrade FastAPI OLTP latency (`AREA-04`, `AREA-06`).
- **Archetype 1 Consolidation (`tenant_id`):** When multiple Access databases share nearly identical schemas across departments or regions, consolidate into shared tables keyed by `tenant_id` with composite `(tenant_id, ...)` PKs/unique indexes rather than multiplying redundant tables.

## 3. Pattern 1: One Shared SQLAlchemy `Engine`/`QueuePool` per Oracle PDB / OceanBase Tenant

**NEVER** instantiate one SQLAlchemy `Engine` per migrated Access database inside a domain monolith (55 schemas × 20 pool connections × 2 pods = 2,200 idle sockets).

### Mandatory Pooling Pattern (`AREA-03`)
1. Instantiate **exactly one** SQLAlchemy 2.0 `Engine` (backed by `QueuePool` with `pool_recycle=3600`, `pool_pre_ping=True`) per **Oracle PDB (dev) / OceanBase Oracle-mode tenant ODP endpoint (prod)** inside each domain monolith using **`python-oracledb` Thin Mode**:
   ```python
   # Months 1–3 (Local Dev & CI — Persistent Oracle Free Docker, PDB FREEPDB1):
   # Start once via: ./scripts-ref/setup_dev_oracle.sh --schema ACCESS_<SLUG>
   # DATABASE_URL = "oracle+oracledb://DevUser:DevUser123@127.0.0.1:1521/?service_name=FREEPDB1"

   # Month +3 (OceanBase Enterprise Oracle Mode via ODP :2883 — config-only switchover!):
   DATABASE_URL = (
       "oracle+oracledb://SVC_FASTAPI_RW%40ob_tenant_01:<vault_pwd>@odp.corp.internal:2883/"
       "?service_name=ob_tenant_01"
   )
   ```
2. Qualify each migrated app's ORM models using `__table_args__ = {"schema": "ACCESS_<APP>"}` (or `Connection.execution_options(schema_translate_map={"APP_BASE": f"ACCESS_{slug.upper()}"})` for consolidated Archetype 1 blueprints).
3. **Result:** Onboarding additional migrated Access schemas adds **zero extra TCP sockets**, holding tenant OLTP connection demand flat at **320 steady / 480 peak connections** across two HA pods.
4. **Mandatory Fork Safety (Uvicorn & Celery Workers):** Register a SQLAlchemy PID-guard checkout listener AND invoke `engine.dispose()` on `worker_process_init` so forked processes never share raw `oracledb` connections.

## 4. Pattern 2: OceanBase Storage, Compaction & Month +3 Switchover Readiness

1. **Tenant Memory & `MemStore` Headroom (OceanBase):** Monitor `memstore_used / memstore_limit` (alert > 70%), `freeze_trigger_percentage`, and minor/major compaction duration so bulk ETL or heavy OLTP bursts never trigger write throttling.
2. **ODP (`obproxy` `:2883`) Connection & Routing Limits:** Size ODP `client_max_connections` and `server_max_connections` cleanly above peak FastAPI + Celery concurrency; configure ODP to route `SVC_FASTAPI_RW` to partition leaders and `SVC_FASTAPI_RO` to Read-Only / Columnstore replicas.
3. **Partitioning & Columnstore Hygiene:** Keep small departmental Access tables (<10M rows) unpartitioned or lightly partitioned to avoid excess tablet metadata overhead; enable hybrid columnstore (`WITH COLUMN GROUP(all columns, each column)`) selectively on analytical/reporting tables and Archetype 2 marts upon Month +3 cutover to OceanBase.
4. **Months 1–3 Oracle Database Free Docker Bridge (`ASM-04`):** Develop and run CI against **Oracle Database 23ai Free Docker** (`container-registry.oracle.com/database/free:latest` or `gvenzl/oracle-free:latest`, `FREEPDB1`, `:1521`) enforcing portable Oracle SQL/DDL (`ARCH-02` Section 2) so Month +3 switchover to OceanBase Enterprise Oracle Mode requires **only a connection-URL change and full parity re-verification**.
