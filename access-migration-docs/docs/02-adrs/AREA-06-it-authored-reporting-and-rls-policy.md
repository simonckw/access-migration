---
doc_id: AREA-06
tier: 2
status: Proposed
owner: App Platform Lead
supersedes:
  - v1.0-AREA-06-apache-superset-embedded-bi
  - v2.0-AREA-06-tableau-over-trino-ranger
  - v3.0-AREA-06-tableau-rls-and-extract-policy
depends_on:
  - docs/00-governance/03-oss-license-and-security-policy.md
  - docs/00-governance/04-program-assumptions-register.md
  - docs/01-architecture/04-oceanbase-htap-reporting-and-isolation.md
  - docs/02-adrs/AREA-01-identity-and-db-accounts.md
  - docs/02-adrs/AREA-04-oceanbase-htap-isolation-and-dblinks.md
ai_load_trigger: Stage 2, Stage 3, Stage 4d
ci_gate: python3 scripts/export_manifests.py --validate-only
---

# AREA-06 — Strictly IT-Authored FastAPI Reporting, Zero End-User Ad-Hoc/Design Policy & `DBMS_RLS` (`ASM-05`)

## Y-Statement Summary

In the context of reimplementing 200+ MS Access databases under a strictly **"user raises requirements; IT implements"** operating model (`ASM-05`), facing the integration overhead, dual-UI friction, and security risk of maintaining external self-service BI tools (Enterprise Tableau, Apache Superset), end-user SQL clients (DBeaver CE / OceanBase ODC), and user-editable view/layout designers (`user_saved_views`), we decided for **100% IT-authored reporting, crosstabs, Excel downloads/uploads (`openpyxl`), and paginated PDFs (`WeasyPrint`/`Typst`) built directly inside FastAPI over OceanBase HTAP (`SVC_FASTAPI_RO` + `BI_OLAP` + `DBMS_RLS` views)**—while retaining **Tabulator operational data grids** and **controlled Excel round-trips**—and neglected Enterprise Tableau, Apache Superset, end-user SQL clients, and user design tools, to simplify the architecture to a single unified web plane with one security boundary, accepting that new reports or layout changes flow through IT change requests.

## Context and Problem Statement

Desktop MS Access blurred the line between using an application and designing it—letting business users open Design View, author ad-hoc queries, or modify layouts. Earlier architecture iterations retained **Enterprise Tableau** and read-only **DBeaver CE / ODC** access to replace Access's ad-hoc querying, which in turn required Published Data Source workflows, Tableau `Initial SQL` (`DBMS_SESSION.SET_IDENTIFIER`), Tableau URL Actions, and `ADR-06-4` Hyper extract auditing.

Under **`ASM-05`**, the company explicitly adopts a **"user raises requirements; IT implements"** model: end users do **not** run ad-hoc SQL or perform application/report design, while continuing to rely on operational **Tabulator data grids** (browsing, filtering, sorting, inline/bulk editing) and **Excel download/upload (`openpyxl`)** for day-to-day work.

## Considered Options

1. **100% IT-Authored FastAPI Reporting + Tabulator Data Grids + `openpyxl` Excel Round-Trip + WeasyPrint/Typst PDFs over OceanBase `SVC_FASTAPI_RO` (`BI_OLAP`) & `DBMS_RLS` views (Zero Tableau / Superset / End-User SQL / Design Tools)**
2. **Keep Enterprise Tableau in Viewer-only mode** *(adds dual-UI hops, Published Data Source lifecycle, Tableau `Initial SQL`, and extract governance without self-service benefit)*
3. **Retain self-service Tableau + DBeaver CE / ODC for end users** *(rejected per `ASM-05`)*
4. **Apache Superset embedded via Nginx `/superset/` iframe proxy** *(eliminated)*

## Decision Outcome

Chosen option: **Option 1 — 100% IT-Authored FastAPI Reporting + Retained Operational Data Grids & Excel Round-Trip (`ASM-05`)**.

### Concrete Technical Mandates

- **Eliminate External BI & End-User SQL/Design Tools:**
  - Permanently exclude **Enterprise Tableau**, **Apache Superset**, end-user **DBeaver CE / OceanBase ODC** accounts, ad-hoc SQL query builders, and user-created view/layout designers (`user_saved_views`).
  - DBAs and SREs retain OceanBase ODC strictly under privileged IT operations accounts.
- **Retain Operational Data Grids & Excel Round-Trip (Not "Design"):**
  - Retain dense **Tabulator (MIT)** operational data grids (table browsing, sorting, runtime `headerFilter`, `bottomCalc` totals, column-scoped inline/clipboard editing, and selected-row bulk updates) and **controlled `openpyxl` Excel download & upload** (`SPEC-04`).
  - All mutations flow strictly through FastAPI Pydantic validation, OIDC RBAC, HTTP `409 Conflict` (`VERSION`), and `AUDIT_FIELD_LOG`.
- **IT-Authored Reporting Over OceanBase HTAP (`SVC_FASTAPI_RO`):**
  - Implement all operational reports, crosstabs (`TRANSFORM/PIVOT`), Archetype 2 reporting hubs, Excel downloads (`openpyxl`), and paginated PDFs (`WeasyPrint` 70.x / `Typst`) inside FastAPI/Celery (`SPEC-05`).
  - Route heavy reporting and export queries through `SVC_FASTAPI_RO` bound to the capped **`BI_OLAP`** Resource Group (`DBMS_RESOURCE_MANAGER`) targeting Read-Only / Columnstore replicas (`AREA-04`).
- **Unified FastAPI RBAC + `DBMS_RLS` (VPD) Defense-in-Depth:**
  - Enforce AD-group RBAC and parameterized row-level scoping in FastAPI repositories.
  - For apps declaring `row_level_scoping.enabled == true` or non-empty `column_masking`, `scripts/export_manifests.py --emit-ob-policies` generates **`DBMS_RLS.ADD_POLICY`** predicates and governed masking views (`ACCESS_<SLUG>.V_<SLUG>_RPT_*`), with `SVC_FASTAPI_RO` granted `SELECT` strictly on governed views and FastAPI binding `DBMS_SESSION.SET_IDENTIFIER(:actor_sam)` per checked-out reporting connection.

## Consequences

- **Positive:** Eliminates an entire BI platform tier (Tableau publishing, `Initial SQL`, URL Actions, `ADR-06-4` extract auditing) and end-user SQL credential exposure; unifies all apps and reports inside the single Unified App Portal; preserves the Tabulator grids and Excel download/upload workflows business users depend on.
- **Negative / Trade-offs:** Any new ad-hoc report, crosstab, or column addition requires an IT requirement ticket and FastAPI release (mitigated by fast modular deployment via `AREA-02` and `TOOL-03`).

## Automated Confirmation & CI Gate

- **Verification Command / Check:** `python3 scripts/export_manifests.py --root . --validate-only` (CI Gate #2).
- **Failure Condition:** Any manifest referencing retired `tableau`, `superset`, `trino`, or `cloudera` configs; missing `reporting` section or `BI_OLAP` Resource Group; or any app code exposing raw SQL inputs or `user_saved_views` design persistence.

## Review Trigger

Re-evaluate only if `ASM-05` is formally revised by business leadership to reintroduce self-service BI authoring.
