---
doc_id: TOOL-03
tier: 3
status: Proposed
owner: App Platform Lead
supersedes: []
depends_on:
  - docs/02-adrs/AREA-02-nginx-and-domain-monoliths.md
  - docs/02-adrs/AREA-08-factory-cli-and-manifests.md
  - docs/02-adrs/AREA-11-ui-fastapi-htmx-tabulator.md
  - docs/04-factory-tooling/02-manifest-and-mapping-contracts.md
ai_load_trigger: Stage 3, Stage 4c
ci_gate: pytest tests/test_scaffolder.py + ruff check . + mypy
---

# TOOL-03 — Factory CLI Scaffolder & Golden Template Standards

This document specifies `scripts/new_migrated_app.py` (`AREA-08`), the canonical sub-package layout inside each of the 8 domain monoliths (`AREA-02`), and the Golden Template review gate that keeps AI-generated code uniform across 200+ applications.

## 1. Per-Database Workspace Initializer & Scaffolder (`~/access-migration/init-db-project.sh` & `scripts/new_migrated_app.py`)

### Invocation
```bash
# Initialize a new self-contained per-DB workspace at ~/access-migration/<database_name>/
# (creates legacy_exports/, docs-ref, scripts-ref, .agents/plugins.json, .agents/skills,
#  opencode.json, FACTORY_AGENTS.md, pyproject.toml, and automatically invokes new_migrated_app.py).
# Only <database_name> is required; domain defaults to general_services and security metadata defers via ASM-06:
~/access-migration/init-db-project.sh \
  invoice_tracker [domain] [oceanbase_tenant] [owner_sam] [archetype] [tier]

# Or invoke the Python scaffolder directly inside an existing ~/access-migration/<database_name>/:
python3 scripts-ref/new_migrated_app.py \
  --project-root . \
  --slug invoice_tracker
```

### What the Scaffolder Generates (Idempotent)
1. **Canonical Sub-Package Metadata & Package Skeleton** under `app/domains/<domain>/<slug>/` *(all runnable Python code, `*_gen.py` modules, facade shims, `SCHEMA_MAPPING.json`, `UI_MACRO_NOTES.md`, templates, and contract tests are generated exclusively by `scripts/regenerate_app.py` — `new_migrated_app.py` never writes dummy Python stubs that could conflict with the compiler per `FIND-080`)*:
   ```text
   app/domains/<domain>/<slug>/
   ├── __init__.py
   ├── migration_manifest.json      # Validated v2.0 manifest stub (TOOL-02)
   ├── MIGRATION_PLAN.md            # Initialized from TMPL-01
   ├── CUTOVER_CHECKLIST.md         # Initialized from TMPL-04
   ├── services/__init__.py
   ├── templates/<slug>/partials/
   ├── reports/{weasyprint,typst}/
   └── tests/                       # Empty test_*.py placeholders (populated in Stages 4a–4d)
   ```
   After `python3 scripts-ref/regenerate_app.py` runs, the sub-package also contains:
   ```text
   ├── APP_IR.json                  # Deterministic v3.1 Intermediate Representation
   ├── SCHEMA_MAPPING.json          # Deterministic TMPL-02 Oracle/OceanBase mapping
   ├── UI_MACRO_NOTES.md            # Deterministic TMPL-03 macro & data-macro inventory
   ├── app_runtime_meta_gen.json    # Static per-app metadata loaded by ui_shell.runtime
   ├── {models,schemas,queries,nav_registry,crud_service,router}_gen.py  # Thin generated bindings
   ├── {models,schemas,queries,nav_registry,router}.py                   # Regeneration-safe facades
   └── services/{report_service_gen,vba_stubs_gen,domain_service,report_service}.py
   ```
2. **Domain Monolith Router Registration:** Registers `router` in `app/domains/<domain>/registry.py` with prefix `/apps/<domain>/<slug>` and shared OIDC/RBAC dependency guards.
3. **Alembic Branch Stub:** Generates an initial schema migration under `migrations/<oceanbase_tenant>/versions/` targeting `ACCESS_<SLUG>` (including `AUDIT_FIELD_LOG` hooks; runs identically on Oracle Dev PDBs in Months 1–3 and OceanBase Oracle Mode at Month +3).
4. **Validation Check:** Automatically runs `python scripts/export_manifests.py --validate-only` to verify no slug/schema collisions or policy violations exist.

## 1a. Deterministic IR Compiler & Shared Runtime Architecture (`scripts/compiler/`, `ui_shell/`, `regenerate_app.py`)

To eliminate LLM non-determinism and prevent per-app runtime duplication across 200+ databases (~75–80% of typical app code), the factory is organized into two cleanly decoupled layers (`FIND-080`):
1. **Modular IR Compiler (`scripts/compiler/`):** `scripts/parse_access_ir.py` and `scripts/generate_from_ir.py` are thin CLI entrypoints delegating to `scripts/compiler/ir/` (`naming`, `access_tree`, `tables`, `queries`, `forms`, `reports`, `vba_macros`, `builder`) and `scripts/compiler/codegen/` (`common`, `models`, `schemas`, `nav_registry`, `queries`, `crud`, `reporting`, `router`, `views_html`, `forms_html`, `vba_notes`, `tests_gen`, `host_files`, `shims`, `runner`).
2. **Shared Runtime Library (`ui_shell/`):** All non-database-specific CRUD, reporting, and FastAPI router logic lives once in `ui_shell/crud/` (`CrudEngine`), `ui_shell/reporting/` (`ReportEngine`, `SafeStaticURLFetcher`, inline SVG charts, `ROUND_HALF_EVEN` `DecimalPlaces` formatting), and `ui_shell/runtime/` (`create_app_router`, auth/RBAC, double-submit CSRF, Jinja templates), alongside `ui_shell/external_data/`, `ui_shell/relationships/`, and `ui_shell/design_inspector/`. Generated per-app `router_gen.py` (~155 lines), `crud_service_gen.py` (~75 lines), and `services/report_service_gen.py` (~75 lines) are thin declarative bindings loading static IR metadata from `app_runtime_meta_gen.json`.

Run the one-command regeneration-safe compiler immediately after Stage 2 secret scrubbing (and verify central factory changes with `./scripts/run_factory_ci.sh`):

```bash
# One-command regeneration-safe pipeline (auto-discovers domain/slug/tenant & ir_overrides.json):
python3 scripts-ref/regenerate_app.py

# Or run the two stages explicitly:
python3 scripts-ref/parse_access_ir.py \
  --exports-dir legacy_exports \
  --overrides app/domains/<domain>/<slug>/ir_overrides.json \
  --out app/domains/<domain>/<slug>/APP_IR.json \
  --emit-schema-mapping app/domains/<domain>/<slug>/SCHEMA_MAPPING.json
python3 scripts-ref/generate_from_ir.py \
  --ir app/domains/<domain>/<slug>/APP_IR.json
```

- **Regeneration-Safe Separation (`CUSTOM_EXTENSIONS` & Custom Form Template Auto-Discovery):** Machine-generated artifacts live in `*_gen.py` (`models_gen.py`, `schemas_gen.py`, `nav_registry_gen.py`, `queries_gen.py`, `crud_service_gen.py`, `services/report_service_gen.py`, `services/vba_stubs_gen.py`, `router_gen.py`, `migrations/versions/0001_initial_schema_gen.py`, `tests/test_generated_phase1.py`, `tests/test_generated_phase2.py`, `tests/test_vba_stubs_gen.py`), `UI_MACRO_NOTES.md`, `templates/<slug>/{tables,forms,queries,reports,reports_print,macros}/*.html`, and `reports/weasyprint/*.html`. Facade modules (`models.py`, `schemas.py`, `queries.py`, `nav_registry.py`, `services/domain_service.py`, `services/report_service.py`, `router.py`), `ir_overrides.json`, and `templates/<slug>/custom/*.html` are **never overwritten** by `regenerate_app.py` once customized. Whenever `templates/<slug>/custom/<form_slug>.html` exists, `router_gen._render_form_response` automatically prefers it across all `GET`, `POST` create/update, `422`/`409` error, and `delete` responses without needing duplicate `GET` route overrides in `router.py` (`FIND-064`).
- **Built-In Factory Invariants:** Every generated app automatically satisfies `SPEC-01` Oracle/OceanBase types, `SPEC-05` Python-side `ReportContext` grouping/subtotals/`RunningSum`/`HideDuplicates`, `SPEC-06` typed VBA backend stubs (with `ByRef` return tuples & trap annotations) vs. UI-event separation, `SPEC-07` light-mode `ui_shell/` + `factory-print.css` styling, `FIND-018` Pico CSS v2 search guardrails, `FIND-019` escaped case-insensitive substring `headerFilter` across every free-text column, `FIND-032`/`FIND-033` pre-implemented `ui_shell/external_data/` Import/Export/Saved Tasks with fail-closed per-DB toggles, `FIND-036`/`FIND-038` High-Fidelity Original MS Access Form Canvas (`.thmx` Office Theme palette, shapes/images, zero synthetic `Table Grid`/`Reset`/`Save` chrome), `FIND-037` MS Access-style Document Tab Bar multi-tab workspace, `FIND-039` shared `record_navigation_bar` across bound forms, tables, and queries, `FIND-040` unified MS Access Ribbon (`Home`, `External Data`, `Database Tools`) + Quick Access Toolbar (`Save`, `Refresh`, `Zoom %`) + multi-operator filtering + governed transactional `Replace All` + read-only visual `/relationships` ERD (`ui_shell/relationships/`), `FIND-042` frozen left Record Selector + governed `Bulk Update Selected…` / `Bulk Delete` + `Ctrl+C` TSV copy, `FIND-043` MS Access-style Column Selection + right-click Column Header Context Menu (`Filter by Values…` distinct checklist via `/distinct/{field}` + `in_list`, `Freeze`/`Unfreeze All`, `Hide`/`Reset Columns`, `Best Fit`/`Field Width…`, `Copy Column(s)`, and governed `/bulk-paste`), `FIND-079` pre-implemented read-only MS Access Design Inspector (`ui_shell/design_inspector/`: `Home` Ribbon `View ▾` switcher, 2-pane Table Design + on-demand Live Data Health enabled by default, 2-pane Query QBE/Joins/SQL View, and fail-closed per-DB toggles), HTTP `422`/`409 Conflict` optimistic locking, `AUDIT_FIELD_LOG`, `ASM-05` macro classification, and `openpyxl` Excel export.
- **Scoped AI Surface, Form Context Hooks & Overrides (`ir_overrides.json`):** Complex queries (`IIf`, `DateDiff`, `TRANSFORM/PIVOT`, `First/Last`, action DML), imperative VBA business bodies, and custom UX/print polish are reported explicitly as remaining `# AI-TODO` work items. Keep shared compiler scripts (`parse_access_ir.py`, `generate_from_ir.py`) **100% database-agnostic (`FIND-063`)**: supply app-specific form context (dashboard stats, login session cookies, default values) via `services/domain_service.py::get_form_context(db, form_slug, user, request, record)` or `router_gen.register_form_context_hook(...)` (exposing `form_extra` to Jinja/JS and `record_defaults` to forms), and declare per-DB UI/startup behavior in `ir_overrides.json` (`display_name`, `startup_form`, `startup_preference`, `exclude_tables`, `exclude_columns`, `readonly_tables`, `table_renames`, `exclude_queries`, `exclude_forms`, `exclude_reports`, `pdf_tracks`, `document_tabs`, `form_layouts`, `show_detail_pane`, `form_overrides.<slug>.{dynamic_labels, control_styles, column_titles, grid_height, show_grid_header, detail_form_slug, detail_pk_attr, option_group_modes}`, `external_data`, `design_inspector`) before re-running `python3 scripts-ref/regenerate_app.py`.

## 2. Shared Platform Primitives (Never Re-Implemented Per App)

Every scaffolded app imports these shared primitives from `app/platform/`—AI agents must **never** duplicate them inside an app directory:
- `app.platform.db`: Shared OceanBase-tenant-scoped SQLAlchemy 2.0 `Engine`/`QueuePool` over ODP (`:2883`) + PID-guard fork listener (`AREA-03`).
- `app.platform.auth`: `Authlib` OIDC session verification, `require_role(...)`, `apply_row_scope(...)`, CSRF middleware (`AREA-01`).
- `app.platform.audit`: `record_field_diff(session, actor, entity, before, after)` writing `audit_field_log` inside the caller's transaction (`ARCH-05`).
- `app.platform.storage`: Corporate S3 `boto3` client for Celery PDFs, Typst cache, and archives (`ASM-04`).
- `app.platform.pdf`: Locked-down WeasyPrint `safe_static_url_fetcher`, `typst-py` deterministic PDF wrapper, and Celery task dispatchers (`AREA-07`).
- `app.platform.excel`: Protected `openpyxl` round-trip exporter and diff-preview validator (`SPEC-04`).

## 2a. Deployment-Neutral Module Contract (Convert 1-by-1, Merge or Split Later)

Every migrated database **MUST** obey these six packaging-neutral rules so squads can convert databases one by one and later merge them into domain/tier monoliths—or split an outlier into a standalone container—with **zero business-logic, SQL, UI, or URL rewrites** (`AREA-02`, `ARCH-03`):

1. **Export `APIRouter` Only (Never `FastAPI()`):** Never instantiate `FastAPI()` or mount middleware inside `app/domains/<domain>/<slug>/`. Export a single `router = APIRouter(prefix="/apps/<domain>/<slug>")` mounted by either a standalone or merged container entrypoint.
2. **Injected DB Sessions Only (`Depends(get_db)`):** Never create a per-app SQLAlchemy `Engine`. Models declare `__table_args__ = {"schema": "ACCESS_<SLUG>"}` and receive sessions from the container's shared `QueuePool` (`AREA-03`).
3. **Namespaced Templates & Shared UI Shell:** Place all Jinja2 templates under `templates/<slug>/` extending `{% extends "ui_shell/base.html" %}` from `migration-ui-shell` (with global chrome loaded from `/portal/nav` and assets from `/static/ui-shell/`).
4. **Namespaced Celery Tasks:** Prefix every async task name as `<domain>.<slug>.<task_name>` on the shared Valkey broker so merged workers never collide.
5. **Isolated Per-Schema Alembic History:** Store each database's Alembic version table inside its own schema (`version_table_schema="ACCESS_<SLUG>"`) so merging or splitting web containers never affects schema migration lineage.
6. **Shared Pinned Constraints File Across Batches:** All batch repos pin the same platform dependency baseline (`constraints.txt` / `ARCH-02` versions for FastAPI, SQLAlchemy, `oracledb`, Pydantic v2, WeasyPrint, Typst, and `migration-ui-shell`) so merged containers never hit Python version conflicts.

## 3. Golden Template Review Protocol

To prevent AI agents from replicating subtle routing, auth, or CSS mistakes across 15–30 forms in an application:
1. **Pilot App #1 Gate (Program-Wide):** Before Wave 1 begins, Pilot App #1's complete scaffolded output must pass a formal sign-off by **SRE, InfoSec, App Platform, and Data Platform** (`AREA-08`).
2. **Per-App Golden Template Gate (Stage 4c):** Within each individual app migration (`SKILL-04C`), the engineer/AI builds **the MS Access-style Navigation Pane (`nav_registry.py`) + the simplest bound form + one Tabulator table grid first**, runs `pytest tests/test_ui_routes.py`, and **STOPS** for lead review of:
   - Collapsible MS Access Navigation Pane listing `Tables`, `Queries`, `Forms`, `Reports`, and `Macros` (RBAC-filtered, `type="text"` live object filter with empty-group hiding, live group-count updates & `Escape`/clear control, shared base CSS `[hidden] { display: none !important; }` + `input[type="search"]` icon reset per `FIND-018`, and HTMX main workspace swapping with `hx-push-url="true"`).
   - Sub-path URL generation (`request.url_for(...)` respecting `X-Forwarded-Prefix` / `/apps/<domain>/<slug>/`).
   - OIDC RBAC (`AUTH_MODE`) + CSRF + `422` inline error rendering + `409` optimistic locking conflict banner.
   - `AUDIT_FIELD_LOG` capture verified by unit test.
   - Tabulator remote pagination, `headerFilter`, inline/bulk edit, and `openpyxl` Excel download/upload wiring.
3. Once approved, all remaining forms in that app replicate the verified Golden Template verbatim.
