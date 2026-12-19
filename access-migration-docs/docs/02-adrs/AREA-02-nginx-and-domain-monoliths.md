---
doc_id: AREA-02
tier: 2
status: Proposed
owner: App Platform Lead
supersedes:
  - v1.0-AREA-02-superset-iframe-proxy
depends_on:
  - docs/01-architecture/03-hosting-topology-and-oceanbase-scale.md
ai_load_trigger: Stage 3, Stage 4c, Nginx configuration
ci_gate: nginx -t && pytest tests/test_routing.py
---

# AREA-02 — Nginx Sub-Path Routing, Unified App Portal Shell & Domain-Grouped Monoliths

## Y-Statement Summary

In the context of hosting ~85 to 220 surviving operational Access applications under a single cohesive user experience while supporting flexible backend deployment boundaries, facing severe container/memory sprawl from one-pod-per-database deployments and the removal of Apache Superset iframes, we decided for **domain-grouped modular FastAPI monoliths behind Nginx (`/apps/<domain>/<slug>/`) fronted by a Unified App Portal (`/` & `/portal/nav`) using `migration-ui-shell` and Valkey shared-session SSO** (preserving a standalone container escape hatch for outliers) and neglected 200 standalone microservices and `/superset/` iframe proxy rules, to achieve a ~25x reduction in baseline memory and CI/CD sprawl with a single unified login and navigation experience across all deployment topologies, accepting coordinated domain-level deployments.

## Context and Problem Statement

Capacity modeling (assuming 2 HA replicas per service and ~350 MB RSS per Python container) shows that deploying 200 standalone containerized FastAPI microservices requires **400 web pods**, **~140 GB baseline memory**, and **200 separate CI/CD pipelines**. Furthermore, v1.0 Nginx templates included `/superset/` reverse-proxy rules, `X-Script-Name` rewrites, and `X-Frame-Options` stripping solely to embed Superset dashboards.

## Considered Options

1. **8 Domain-Grouped Modular FastAPI Monoliths behind Nginx (`/apps/<domain>/<slug>/`)**
2. **One Standalone Containerized FastAPI Microservice per Migrated Access DB (200 services)**
3. **Single Enterprise-Wide Monolith for All 200+ Databases**

## Decision Outcome

Chosen option: **Option 1 — 8 Domain-Grouped Modular FastAPI Monoliths** (`finance`, `supply-chain`, `hr`, `compliance`, `operations`, `sales`, `rnd`, `general-services`).

### Concrete Technical Mandates

- Mount each migrated application as a standardized sub-package (`app/domains/<domain>/<slug>/`) exposed at `/apps/<domain>/<slug>/`.
- Run 2 HA web replicas per domain monolith (16 web pods total, ~5.6 GB baseline RAM across the fleet).
- **Remove all Superset Nginx directives** from v1.0 configs: delete `/superset/` location blocks, `X-Script-Name` Superset rewrites, and `X-Frame-Options` stripping; enforce strict `X-Frame-Options: DENY` and Content-Security-Policy headers.
- **Unified App Portal (`/` & `/portal/nav`):** Deploy a lightweight Portal Service behind Nginx on the same origin (`https://apps.corp.internal/`) that reads `portal_catalog.json` (emitted by `scripts/export_manifests.py --emit-portal-catalog` and cached in Valkey/Corporate S3). On login, `/` filters the catalog by the user's AD groups from the Valkey OIDC session to display only authorized OLTP web apps and Archetype 2 IT-authored reporting apps (`/apps/<domain>/<slug>/`), with search, department grouping, and favorites (zero user-customizable dashboard/view design tools per `ASM-05`).
- **Unified Portal Shell (`migration-ui-shell` + `/portal/nav` + `/static/ui-shell/`):**
  - Package the shared Jinja2 base template (`ui_shell/base.html`), Pico CSS theme, HTMX/Tabulator pinned assets, toast/modal partials, and standard CRUD macros as one internal Python package (`migration-ui-shell`) consumed by every backend deployment.
  - Load dynamic global chrome (top navbar, RBAC-filtered app switcher, announcements, user profile menu) via a cached HTMX fragment (`hx-get="/portal/nav" hx-trigger="load"`) and serve shared static assets from a single Nginx `/static/ui-shell/` path so adding a new app or updating global navigation takes effect immediately across every running deployment without visual drift.
- **Valkey Shared-Session SSO:** All domain monoliths, the Unified App Portal, and any popped-out standalone outlier services share the same origin hostname, Authlib OIDC configuration, and **Valkey-backed HttpOnly session store**, guaranteeing zero re-authentication prompts when switching between apps hosted on different backend pods.
- **Deployment-Independent Conversion & Standalone Escape Hatch:** Every converted database strictly obeys the **Deployment-Neutral Module Contract** (`TOOL-03` Section 2a: `APIRouter`-only export, `Depends(get_db)`, namespaced `templates/<slug>/` + Celery tasks, per-schema Alembic `version_table_schema="ACCESS_<SLUG>"`, and a shared pinned Python constraints file). Squads convert databases **one by one** and choose deployment packaging later—either merging multiple modules into a domain/tier container (strictly along **same OceanBase tenant + same compliance/release-freeze cadence** boundaries) or popping any high-load, SOX-isolated, or Archetype 4 outlier into its own standalone container via a thin ~10-line entrypoint and a 1-line Nginx `/apps/<domain>/<slug>/` route override with zero URL, UI, or bookmark changes.

## Consequences

- **Positive:** Cuts baseline pod count from 400 to 16, reduces baseline memory from ~140 GB to ~5.6 GB, consolidates CI/CD to 8 domain pipelines, and hardens clickjacking protection by restoring `X-Frame-Options`.
- **Negative / Trade-offs:** Shared Python dependency tree within each domain requires disciplined `pyproject.toml` pinning and domain-scoped regression suites before deployment.

## Automated Confirmation & CI Gate

- **Verification Command / Check:** `nginx -t` + automated header test asserting `X-Frame-Options: DENY` and absence of `/superset/` routes.
- **Failure Condition:** Any Nginx config exposing `/superset/` or stripping frame-ancestors protections, or any app route outside `/apps/<domain>/<slug>/`.

## Review Trigger

Re-evaluate if any single business domain exceeds 40 high-traffic operational apps or requires conflicting Python runtime versions.
