---
doc_id: AREA-05
tier: 2
status: Proposed
owner: App Platform Lead
supersedes:
  - v1.0-AREA-05-redis-7-2-and-superset-async
depends_on:
  - docs/00-governance/03-oss-license-and-security-policy.md
  - docs/01-architecture/02-tech-stack-and-version-matrix.md
ai_load_trigger: Stage 4b, Stage 4d, SRE operations
ci_gate: pip-licenses + pytest tests/test_celery_tasks.py
---

# AREA-05 — Valkey 8.1/9.x & Celery 5.x Workers (Replacing Redis 7.2/8.x)

## Y-Statement Summary

In the context of backing FastAPI OIDC sessions, KPI caching, and Celery asynchronous jobs (PDF rendering, Excel ETL, email dispatch), facing Redis Software cluster 7.2 EOL (Feb 2026) and Redis 7.4+/8.x source-available (`RSALv2`/`SSPLv1`) licensing shifts, we decided for Valkey 8.1/9.x (BSD-3-Clause) with Celery 5.x and neglected Redis 7.2/7.4+/8.x and legacy `superset_async` queues, to achieve clean community-governed OSS with full RESP2/RESP3 wire compatibility for `redis-py` and `kombu`, accepting minor operational tooling adjustments for Valkey packaging.

## Context and Problem Statement

CPU-bound PDF rendering (WeasyPrint/Typst), large `openpyxl` Excel round-trip imports, and Microsoft Graph/SMTP email notifications must execute asynchronously outside FastAPI's HTTP event loop. Earlier drafts specified Redis 7.2 and included a `superset_async` Celery queue. By 2026, Redis Software cluster 7.2 reached EOL (February 2026) and Redis 7.4+ moved to source-available `RSALv2`/`SSPLv1` terms (with Redis 8 adding a dual-licensed AGPLv3 option). Although AGPLv3 is acceptable for strictly internal use (`GOV-003`), standardizing on Linux Foundation-backed **Valkey** avoids source-available licensing ambiguity and vendor dual-license friction.

## Considered Options

1. **Valkey 8.1 / 9.x (BSD-3-Clause) + Celery 5.x (BSD)**
2. **Open-source Redis 7.2 (BSD-3-Clause, supported until Dec 2029, no feature upgrades)**
3. **Redis 8.x (`RSALv2`/`SSPLv1`/`AGPLv3`)**
4. **RabbitMQ + MySQL-backed sessions**

## Decision Outcome

Chosen option: **Option 1 — Valkey 8.1 / 9.x + Celery 5.x**.

### Concrete Technical Mandates

- Deploy **Valkey 8.1 or 9.x** in HA Sentinel/Cluster mode as the standard community-governed session store, cache, and Celery broker/result backend.
- Connect from Python via standard `redis-py` / `kombu` (RESP2/RESP3 wire-compatible).
- Configure dedicated Celery worker queues (`pdf_weasyprint`, `pdf_typst`, `excel_etl`, `notifications`) and permanently **remove the legacy `superset_async` queue**.
- Scale CPU-bound WeasyPrint workers via **separate OS processes** (`--pool=prefork`), never Python threads, and invoke `engine.dispose()` on `worker_process_init`.

## Consequences

- **Positive:** Eliminates EOL and source-available (`RSALv2`/`SSPLv1`) licensing exposure, preserves zero-code-change `redis-py`/Celery compatibility, and prevents heavy PDF/Excel workloads from starving FastAPI HTTP latency.
- **Negative / Trade-offs:** Requires Valkey container images/packages and monitoring exporters rather than vendor Redis Enterprise binaries.

## Automated Confirmation & CI Gate

- **Verification Command / Check:** `pip-licenses` allowlist + `pytest tests/test_celery_tasks.py` against Docker Valkey.
- **Failure Condition:** Any EOL Redis 7.2 or source-available Redis 7.4+ (`RSALv2`/`SSPLv1`) image reference, legacy `superset_async` queue definition, or synchronous PDF rendering inside a FastAPI route handler.

## Review Trigger

Re-evaluate if Valkey/Kombu protocol compatibility diverges or if enterprise messaging standards mandate Kafka/AMQP for cross-domain events.
