---
doc_id: OPS-01
tier: 4
status: Proposed
owner: SRE / DBA Lead
supersedes: []
depends_on:
  - docs/01-architecture/03-hosting-topology-and-oceanbase-scale.md
  - docs/01-architecture/04-oceanbase-htap-reporting-and-isolation.md
  - docs/02-adrs/AREA-02-nginx-and-domain-monoliths.md
  - docs/02-adrs/AREA-03-oceanbase-oracle-mode-and-shared-pooling.md
  - docs/02-adrs/AREA-04-oceanbase-htap-isolation-and-dblinks.md
  - docs/02-adrs/AREA-05-valkey-and-celery-workers.md
ai_load_trigger: Production operations, capacity tuning, alerting, and incident response
ci_gate: Post-deploy /healthz smoke probes + Prometheus alert rule lint
---

# OPS-01 — SRE Observability, OceanBase HTAP Capacity Tuning & DR Runbook

This runbook governs day-2 reliability, monitoring, scaling thresholds, backup/recovery, and incident response across the 8 FastAPI domain monoliths, 3–4 **OceanBase Enterprise HTAP (Oracle Mode)** tenants behind ODP (`:2883`) (developed on Oracle Database during Months 1–3), Valkey/Celery workers, and **Existing Corporate S3** storage (`ASM-04`).

## 1. Golden Signals & Key Telemetry Dashboards

| Layer | Mandatory Metrics | Warning Threshold | Critical / Page Threshold |
| :--- | :--- | :--- | :--- |
| **Nginx & Domain Monoliths (16 HA Pods)** | HTTP 5xx rate, p95 latency per `/apps/<domain>/<slug>/`, pod RSS memory, OIDC callback errors | 5xx > 0.5% (5m); p95 > 1.0s; RSS > 75% limit | 5xx > 2% (5m); pod crashloop; `/healthz` failing |
| **OceanBase Enterprise Tenants & ODP (`:2883`)** | `memstore_used / memstore_limit`, minor/major compaction lag, ODP active connections vs. limit, `oltp_tp` vs. `bi_olap` Resource Group CPU/IOPS utilization, Read-Only replica lag | `memstore` > 65%; ODP connections > 75%; `bi_olap` throttling > 10m; replica lag > 10s | `memstore` > 80%; major compaction stalled; ODP > 90%; OLTP p95 impacted by BI |
| **SQLAlchemy Pool Health** | Pool checked-out count, overflow checkouts, `QueuePool` timeout errors, fork PID-guard resets | Overflow > 50% sustained | Any pool timeout (`TimeoutError`) or fork-shared socket error |
| **Valkey 8.1 / 9.x & Celery** | Memory utilization, evicted keys, queue depth (`pdf_weasyprint`, `pdf_typst`, `excel_etl`, `notifications`), task failure rate, worker OOMs | Queue depth > 50 or age > 60s; Valkey mem > 75% | Queue age > 5m; Valkey Sentinel failover failure; worker crashloop |
| **Existing Corporate S3** | S3 5xx rate, PDF upload/download p95 latency, bucket quota utilization | Quota > 80%; p95 > 2s | S3 endpoint unavailable; TLS/IAM auth failures |

## 2. OceanBase HTAP Tenant & Resource Isolation Checklist (`AREA-03`, `AREA-04`)

Before onboarding a new migration wave onto an OceanBase tenant (`ob_tenant_01`..`04`), SRE/DBA **MUST** verify:
1. **Tenant Resource Pool Headroom:** Confirm CPU, Memory (`MemStore`), and disk IOPS headroom for adding new `ACCESS_<SLUG>` schemas.
2. **HTAP Resource Groups (`DBMS_RESOURCE_MANAGER`):** Confirm `SVC_FASTAPI_RW` maps to `OLTP_TP` (priority CPU/IOPS) and `SVC_FASTAPI_RO` maps to capped `BI_OLAP` with `ob_query_timeout` enforced.
3. **ODP Read-Only / Columnstore Routing:** Confirm `SVC_FASTAPI_RO` sessions route to Read-Only / Columnstore replicas (`READONLY_ZONE_FIRST` / `WEAK` consistency) and never contend with OLTP leader writes.
4. **Optimizer Statistics:** Confirm scheduled `DBMS_STATS.GATHER_SCHEMA_STATS` and Materialized View refresh jobs are active after major bulk loads.
5. **Month +3 Oracle Free Docker -> OceanBase Oracle-Mode Switchover Drill:** Before production cutover, verify `alembic upgrade head`, `ob_policy_<slug>.sql` (`DBMS_RLS`), `parity_check.py`, `EXPLAIN PLAN`, and FastAPI `SVC_FASTAPI_RO` (`DBMS_SESSION.SET_IDENTIFIER`) against the OceanBase Enterprise Oracle-mode UAT tenant.

## 3. Incident Response Playbooks

### Incident A — OceanBase Connection Pool / ODP Exhaustion
1. Identify offending domain monolith pod and slug via structured logs (`app_slug`, `request_id`) and OceanBase `GV$OB_PROCESSLIST`.
2. Verify no app bypassed the shared tenant `Engine`/`QueuePool` (`AREA-03`) or leaked a connection inside a Celery prefork worker missing `engine.dispose()`.
3. Inspect `GV$OB_SQL_AUDIT`; if a heavy reporting/export query ran under `SVC_FASTAPI_RW` instead of `SVC_FASTAPI_RO`, terminate the query and tighten route/credential isolation immediately.

### Incident B — Slow or Stuck PDF Rendering
1. Inspect `pdf_weasyprint` vs. `pdf_typst` queue depths in Valkey.
2. Confirm no 100+ page report was misrouted to WeasyPrint instead of Typst (`AREA-07`).
3. Check worker memory (prefork `--max-tasks-per-child=100` recycles Pango/Cairo memory cleanly) and Corporate S3 upload latency.
4. Verify no WeasyPrint template triggered a blocked external URL attempt in `safe_static_url_fetcher`.

### Incident C — Reporting View / `DBMS_RLS` Access Failure
1. Confirm the FastAPI reporting pool connects to OceanBase ODP (`:2883`) as `SVC_FASTAPI_RO` targeting governed reporting views (`V_<SLUG>_RPT_*` / `MV_<SLUG>_*`).
2. Verify FastAPI's checkout listener executes `DBMS_SESSION.SET_IDENTIFIER(:actor_sam)` cleanly (and clears it on checkin) and confirm resolution in OceanBase Enterprise audit logs.
3. Verify `ob_policy_<slug>.sql` grants `SELECT` on the target view to `SVC_FASTAPI_RO` and check OceanBase `BI_OLAP` Resource Group queue metrics.

## 4. Backup, Point-in-Time Recovery (PITR) & DR Targets

- **OceanBase Enterprise Tenants:** Automated physical backups + continuous log archiving to **Corporate S3** (`ASM-04`) enabling PITR (RPO `<= 15 min`, RTO `<= 1 hr` for Tier-1 tenants; quarterly restore drill required).
- **Existing Corporate S3:** Versioning and corporate replication/lifecycle policies enabled on PDF cache and frozen `.accdb`/`.mdb` archive prefixes.
- **Configuration & Code:** 100% reproducible from Git (`migration_manifest.json`, Alembic revisions, `ob_policy_<slug>.sql`, Terraform/Helm charts).
- **Valkey:** Ephemeral session/cache state (non-authoritative); automatic recovery via HA Sentinel failover with graceful OIDC re-login.
