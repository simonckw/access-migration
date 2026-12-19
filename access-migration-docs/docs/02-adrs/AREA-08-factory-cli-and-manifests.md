---
doc_id: AREA-08
tier: 2
status: Proposed
owner: Lead Architect
supersedes: []
depends_on:
  - docs/00-governance/02-program-charter-and-triage.md
  - docs/02-adrs/AREA-02-nginx-and-domain-monoliths.md
  - docs/02-adrs/AREA-06-it-authored-reporting-and-rls-policy.md
ai_load_trigger: Stage 2, Stage 3, Stage 5
ci_gate: python scripts/export_manifests.py --validate-only + pytest tests/test_scaffolder.py
---

# AREA-08 — Factory CLI Scaffolder & Declarative `migration_manifest.json` (`ADR-08-1`)

## Y-Statement Summary

In the context of migrating 200+ MS Access databases reproducibly across multiple delivery squads and AI coding agents, facing configuration drift across Nginx routes, Oracle/OceanBase schemas, `DBMS_RLS` policies, reporting configs, and Unified App Portal entries, we decided for a single declarative **`migration_manifest.json` (v2.0)** paired with an idempotent factory CLI scaffolder (`scripts/new_migrated_app.py`) and manifest exporter (`scripts/export_manifests.py`) validated by a mandatory Pilot App #1 SRE/InfoSec gate, and neglected manual per-app boilerplate and ad-hoc infrastructure tickets, to guarantee zero-drift provisioning and machine-checkable governance across all 200+ migrations, accepting upfront investment in schema and CLI maintenance.

## Context and Problem Statement

When migrating 200+ applications across domain monoliths and 3–4 OceanBase Oracle-mode tenants, manual creation of sub-package directories, Alembic branches, `DBMS_RLS` policies, Unified App Portal entries, and `db_platform_registry` records inevitably leads to naming drift, missing RBAC guards, and broken cutovers. Furthermore, AI agents require deterministic, machine-validated contracts so that generated artifacts cannot silently violate architectural rules (`ASM-01`–`ASM-06`).

## Considered Options

1. **Declarative `migration_manifest.json` (v2.0) + `scripts/new_migrated_app.py` scaffolder + `scripts/export_manifests.py` registry / OceanBase policy / Unified App Portal catalog sync + Pilot App #1 Gate (`ADR-08-1`)**
2. **Manual Cookiecutter/copier scaffolding with independent spreadsheets for DBA/Security/Portal teams**
3. **Runtime dynamic metadata engine interpreting JSON forms on the fly**

## Decision Outcome

Chosen option: **Option 1 — Declarative `migration_manifest.json` + Factory CLI Scaffolder (`ADR-08-1`)**.

### Concrete Technical Mandates

- **Single Source of Truth (`migration_manifest.json` v2.0):** Every migrated database owns a validated `migration_manifest.json` containing app identity (`slug`, `domain`, `archetype`, `tier`), target `oceanbase_tenant`, `wire_protocol_mode` (`"oracle"`), `schema_name` (`ACCESS_<SLUG>`), RBAC/AD group mappings, `row_level_scoping`, `column_masking`, `reporting` (IT-authored HTML/Tabulator report views, `openpyxl` Excel download/upload flags, and WeasyPrint/Typst PDF specs per `AREA-06` & `ASM-05`), Corporate S3 prefix (`storage.s3_prefix`), and legacy retirement metadata (`archive_s3_uri`).
- **Scaffolder CLI (`scripts/new_migrated_app.py`):** Generates the canonical sub-package under `app/domains/<domain>/<slug>/` (`router.py`, `models.py`, `schemas.py`, `queries.py`, `services/`, `templates/`, `reports/`, `tests/`), registers the sub-router in the domain monolith, and creates an Alembic revision stub.
- **Registry, OceanBase Policy & Unified Portal Exporter (`scripts/export_manifests.py`):**
  - `--validate-only`: Validates all manifests against `migration_manifest.schema.json` and blocks retired stack configs (`tableau`, `superset`, `trino`, `cloudera`, `minio`) in CI.
  - `--emit-ob-policies`: Generates `db_platform_registry` seed updates and declarative Oracle/OceanBase SQL security policies (`DBMS_RLS.ADD_POLICY`, masking views `ACCESS_<SLUG>.V_<SLUG>_RPT_*`, `SVC_FASTAPI_RO` view-only `GRANT SELECT`, and `BI_OLAP` Resource Group bindings) for IaC deployment.
  - `--emit-portal-catalog`: Aggregates all validated manifests (across one or multiple batch roots via repeatable `--root`) into `portal_catalog.json` for the **Unified App Portal** (`/` and `/portal/nav`), listing each app's display name, mount path (`/apps/<domain>/<slug>/`), AD group RBAC bindings, and reporting/export capabilities.
- **Pilot App #1 Gate:** Before Wave 1 factory scaling begins, Pilot App #1 must pass an end-to-end **SRE + InfoSec + Data Platform** review validating scaffolder output, Nginx routing, Unified App Portal discovery, OceanBase ODP pool isolation (`SVC_FASTAPI_RW` & `SVC_FASTAPI_RO`), `DBMS_RLS`/masking views, Corporate S3 PDF/archive hooks, and Excel round-trip verification.

## Consequences

- **Positive:** Uniform codebase layout across all 200+ apps; automated enforcement of `ASM-04`/`ASM-05` and naming conventions; zero manual drift between code, DB registry, `DBMS_RLS` policies, and the Unified App Portal catalog.
- **Negative / Trade-offs:** Breaking changes to `migration_manifest.schema.json` require a version bump and automated migration script across existing app manifests.

## Automated Confirmation & CI Gate

- **Verification Command / Check:** `python scripts/export_manifests.py --validate-only` + `pytest tests/test_scaffolder.py`.
- **Failure Condition:** Schema validation error, duplicate `slug` or `schema_name`, invalid domain assignment, or lingering retired-stack (`tableau`/`superset`/`trino`/`cloudera`) fields.

## Review Trigger

Re-evaluate after Pilot App #1 SRE/InfoSec sign-off and again after Wave 1 (first 20 apps) to incorporate factory friction findings from `OPS-03`.
