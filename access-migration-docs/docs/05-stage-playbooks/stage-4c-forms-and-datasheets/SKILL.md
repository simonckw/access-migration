---
name: stage-4c-forms-and-datasheets
description: Use during Stage 4c of the MS Access Migration Factory to build the MS Access-style Navigation Pane (Tables, Queries, Forms, Reports, Macros), Golden Template bound form, and Tabulator data grid first (stopping for review), then implement remaining objects and governed bulk/Excel workflows.
doc_id: SKILL-04C
tier: 4
status: Proposed
owner: App Platform Lead
supersedes: []
depends_on:
  - docs/02-adrs/AREA-02-nginx-and-domain-monoliths.md
  - docs/02-adrs/AREA-11-ui-fastapi-htmx-tabulator.md
  - docs/03-component-specs/04-forms-datasheets-and-bulk-edits.md
  - docs/03-component-specs/07-ui-design-system-and-style-contract.md
  - docs/04-factory-tooling/03-scaffolder-and-golden-template.md
  - docs/04-factory-tooling/05-live-access-ui-parity-windows-mcp.md
ai_load_trigger: Stage 4c execution (bound forms, subforms, Tabulator datasheets, bulk edits)
ci_gate: pytest tests/test_ui_routes.py + ruff check . + mypy app/
---

# SKILL-04C — Stage 4c: Forms, Subforms, Tabulator Datasheets & Golden Template Gate

> **Workspace Path Note:** When executing inside a per-database workspace (`~/access-migration/<database_name>/`), resolve central documentation paths under `docs/` via `docs-ref/` and shared scripts via `scripts-ref/`.

Use this playbook to build the FastAPI routes, Jinja2/HTMX bound forms, master-detail subforms, Tabulator datasheets, and governed bulk-edit workflows under `/apps/<domain>/<slug>/`.

## Prerequisites & Inputs
- Completed Stage 4a (`queries.py`) and Stage 4b (`services/`, `UI_MACRO_NOTES.md`).
- Exported form `.txt` definitions from `msaccess-vcs-addin` v5.1.

## Procedure

### Phase 1 — MS Access Navigation Pane, Startup Fidelity & Golden Template Build (**MANDATORY STOP**)
1. **Audit 100% of Legacy Startup Behavior & Form Controls (`SPEC-04` Sec. 1c / `FIND-023`):**
   - Create `app/domains/<domain>/<slug>/FORM_CONTROL_PARITY.md` from `analyze_access_export.py` output and `legacy_exports/forms/*.form`, accounting for **every** `.form` file, `dbs-properties.json -> StartUpForm`, `macros/AutoExec.macro`, and every `CommandButton`, `ComboBox`, `CheckBox`, `Subform`, `Page`, and `OnClick`/`AfterUpdate` event (`In-Place`, `Adapted In-Place`, or `Explicitly Retired + Rule/Decision ID`).
   - Populate **`nav_registry.py`** with the app's RBAC-tagged **Tables**, **Queries**, **Forms** (including non-retired startup/dialog forms), **Reports**, and **Macros** (`SPEC-04` Sec. 1b), and select the **simplest bound form** plus its companion **Tabulator table grid**.
2. **Build on Deterministic Compiler Output (`regenerate_app.py`) & `ui_shell/` (`ui-shell-ref/`, `SPEC-07`)** — do **not** hand-edit `*_gen.py` or hand-code custom `base.html`, color palettes, or duplicate Navigation Pane CSS/JS; place custom routes/overrides below `# === CUSTOM_EXTENSIONS ===` in `router.py` and `nav_registry.py`:
   - `python3 scripts-ref/regenerate_app.py` already generates `app/main.py` (mounting `/static/ui-shell`), `nav_registry_gen.py`, `router_gen.py` (with CSRF + `ASM-06` + `422`/`409` + `AUDIT_FIELD_LOG`), and starter `templates/<slug>/{tables,forms,queries,reports,macros}/*.html` extending `ui_shell/base.html` and importing `ui_shell/macros.html`.
   - **Startup Form & `AutoExec.macro` Parity:** Ensure `/apps/<domain>/<slug>/` opens the exact legacy startup form and replicates any non-retired startup popup/dialog (e.g., an informational startup dialog with a user-dismissible *"Show on startup"* preference).
   - `router.py` routes prefixed cleanly under `/apps/<domain>/<slug>/` (`tables/`, `queries/`, `forms/`, `reports/`, `macros/`, respecting `X-Forwarded-Prefix`, never hardcoding root `/` paths; returning workspace inner partials when `HX-Request: true`).
   - OIDC RBAC dependency (`require_role`, respecting `ASM-06` `AUTH_MODE`), row-level scoping (if enabled in `migration_manifest.json`), and CSRF verification.
   - Bound form (`templates/<slug>/forms/*.html`) rendering the **High-Fidelity Original MS Access Form Canvas** (`layout_mode: "canvas"`, `.mig-acc-form-frame` + `.mig-canvas-section`, `.thmx` Office Theme palette, `Rectangle`/`Line`/`Image`, `HorizontalAnchor`, exact `TabCtl` page coordinates, `Save & Close` via `MigShell.saveAndCloseDocTab`, `Ctrl+S` save, and bottom shared `record_navigation_bar` macro strictly when `NavigationButtons = True`; opt-in `.mig-spatial-grid` via `ir_overrides.json` `form_layouts`; `FIND-036`/`FIND-038`/`FIND-039`), **preserving all non-retired legacy buttons directly on the form header/canvas** (`Print`, `Close`, `Save & New`, `E-mail`, `Go To`, cross-form jumps, etc. per `FORM_CONTROL_PARITY.md`, with zero synthetic `Table Grid`, `page_header`, or `Reset`/`Save` chrome), with Pydantic v2 validation (`HTTP 200` partial or `HTTP 422` inline errors + alert banner), optimistic locking (`VERSION` -> `HTTP 409 Conflict` banner), and `AUDIT_FIELD_LOG` write.
   - Tabulator operational data grid (`templates/<slug>/tables/*.html`, `templates/<slug>/queries/*.html`) inheriting `tabulator_simple` + `ui_shell.DEFAULT_TABULATOR_OPTIONS` (`layout: "fitDataFill"`, `resizableColumns: true`, `headerTooltip: true`, MS Access column `width`/`minWidth` per `FIND-029`, container pre-declaring `class="tabulator"` per `FIND-035`, mounted via `MigShell.mountTabulator` scoped to `#mig-workspace` with `htmx:beforeSwap` ID-detach cleanup and `htmx:afterSettle` guard per `FIND-031`/`FIND-035`/`FIND-037`) with remote pagination (`paginationSize: 100`, no `paginationSizeSelector` drop-down, no synthetic `page_header` or `+ New Record` chrome; replaced by the shared `record_navigation_bar` macro per `FIND-039`), multi-operator remote `headerFilter`, Ribbon Selection & column distinct-value checklist filtering (`=`, `!=`, `like`, `not_like`, `starts`, `ends`, `>`, `<`, `is_null`, `not_null`, `in_list` via `/api/tables/{slug}/distinct/{field}`, with every free-text `headerFilter: "input"` column backed by escaped case-insensitive substring `LIKE` per `FIND-019`/`FIND-040`/`FIND-043`; exact `==` strictly for constrained dropdown/boolean/ID filters), type-aware `+ New Record` modals via `MigShell.renderCreateModalFields` & inline `MigShell.dateEditor` (`FIND-034`), governed transactional `Replace All` (`/replace-preview` + `/replace-commit`, `FIND-040`), frozen left Record Selector + governed **Bulk Update Selected…** / **Bulk Delete** (`FIND-042`), right-click **Column Header Context Menu** (`Filter by Values…`, `Freeze`/`Unfreeze All`, `Hide`/`Unhide`/`Reset Columns`, `Best Fit`/`Field Width…`, `Copy Column(s)`, `Find/Replace in Column…`, and governed **Paste Values into Column…** via `/bulk-paste`, `FIND-043`), and inline/clipboard editing (no user-designed `user_saved_views` per `ASM-05`, and no duplicate `Export Excel` header buttons since exports live in the **External Data** Ribbon tab per `FIND-032`/`FIND-033`/`FIND-040`).
   - **HTMX Partial, Document Tab Bar, Ribbon, External Data & Design Inspector Hygiene (`FIND-031`–`FIND-040`, `FIND-079`):** Guard `{% block title %}` with `{% if not is_htmx_partial %}` in every custom/generated template extending `ui_shell/base.html`, pass `"external_data_menu": _router_gen._get_external_data_menu(user.role)`, `"design_inspector_caps": _router_gen._get_design_inspector_caps(user.role)`, and `"show_document_tabs": _router_gen.SHOW_DOCUMENT_TABS` in every custom HTML route context (`FIND-032`/`FIND-037`/`FIND-079`), keep `ui_shell/relationships/` and `ui_shell/design_inspector/` strictly read-only (`FIND-040`/`FIND-079`), preserve `FIND-038` `.mig-canvas-section` / `record_navigation_bar` / `MigShell.activateTab` layouts when extending forms, pre-declare `class="tabulator"` on every Tabulator container (`FIND-035`), and omit `.mig-split-pane-form` on Split Forms whose MS Access `Detail` section is hidden/collapsed (`detail_pane_hidden == true`).
   - `tests/test_ui_routes.py` using FastAPI `TestClient` covering Navigation Pane RBAC visibility, startup form/`AutoExec` behavior, `SPEC-07` style-consistency assertions (`data-theme="light"`, `factory-theme.css`, `factory-shell.js` & `tabulator.min.js` loaded before `#mig-workspace`, `tabulator_simple`, `[hidden] { display: none !important; }`, live search `type="text"`, `fitDataFill` + `minWidth` per `FIND-029`, `MigShell.mountTabulator` + `class="tabulator"` on grid containers + zero leaked title text on `HX-Request: true` partials per `FIND-031`/`FIND-035`, `data-mig-ext-menu` on generated and custom pages + zero duplicate `Export Excel` buttons on `/tables/*` and `/reports/*` per `FIND-032`/`FIND-033`, `MigShell.renderCreateModalFields` / `MigShell.dateEditor` per `FIND-034`, zero synthetic `Table Grid`/`Reset` form chrome & `NotDefault` nav visibility per `FIND-036`/`FIND-038`, Document Tab Bar `data-mig-doc-workspace`/`data-mig-doc-tabbar` per `FIND-037`, shared `data-mig-record-nav-bar` & zero `paginationSizeSelector`/`mig-page-header` on table/query views per `FIND-039`, and unified Ribbon `data-mig-ribbon` + QAT `data-mig-zoom-select` + read-only `/relationships` ERD + governed `/replace-preview`/`/replace-commit` per `FIND-040`), **partial-prefix & substring remote filter matching across every free-text filterable column (`FIND-019`)**, auth redirect (`302`/`403`), validation (`422`), stale version (`409`), successful save + audit row verification, and HTMX `HX-Trigger` headers.
3. **MANDATORY STOP FOR GOLDEN TEMPLATE REVIEW:**
   - **Do NOT generate the remaining forms yet.** Open a checkpoint PR or request human/App Platform Lead sign-off on the Navigation Pane, Startup Behavior, `FORM_CONTROL_PARITY.md`, & Golden Template (`TOOL-03`). Verify MS Access visual/control familiarity (every non-retired button present in-place on the form toolbar), URL prefixing, RBAC, CSS density, HTMX error swaps, and test quality first.

### Phase 2 — Remaining Tables, Queries, Forms, Macros & Bulk/Excel Workflows
4. After Golden Template approval, expose and implement all remaining Navigation Pane objects:
   - **Tables (`/tables/<table_slug>`):** Full-height Tabulator operational data grid + shared `record_navigation_bar` per exposed table (browse, sort, filter, type-aware `+ New Record` modal, governed `Replace All` & inline edit per `FIND-034`/`FIND-039`/`FIND-040`; Excel/CSV import & export routed through the **External Data** Ribbon tab per `FIND-032`/`FIND-033`/`FIND-040`).
   - **Queries (`/queries/<query_slug>`):** Read-only Tabulator result grid + inline parameter bar + Excel download for Select/Crosstab queries (Lanes 1–3); governed confirmation + dry-run row-count preview dialog for Action queries (Lane 4).
   - **Forms & Master-Detail Subforms (`/forms/<form_slug>`):** Lazy HTMX container (`hx-trigger="load, linesChanged from:body"`) synchronized via server `HX-Trigger` headers, cascading selects, modal lookups (`#modal-container`), and MVF multi-select widgets (`SPEC-04`).
   - **Macros (`/macros/<macro_slug>`):** Governed execution/confirmation views for user-invocable business macros (`UI_MACRO_NOTES.md`), plus linking Stage 4d reports under `/reports/<report_slug>`.
5. **Wire Governed Bulk-Edit & Excel Workflows (`SPEC-04`, `ASM-05`):**
   - Enable Tabulator inline editing & "Bulk Update Selected" toolbar submitting `(id, version)` pairs.
   - Wire controlled `openpyxl` Excel download & upload round-trip (locked `ID`/`VERSION`, diff preview, atomic commit).
6. **Structured Live Side-by-Side Parity Check Against Original MS Access (`TOOL-05` / `FIND-036B`, when `windows-mcp` is connected):**
   - **Plan First (`TOOL-05` Sec. 2.1):** Using knowledge of the Migration Factory framework and this MS Access database (`APP_IR.json`, `FORM_CONTROL_PARITY.md`, `MIGRATION_PLAN.md`, `queries.py`, `domain_service.py`), develop a concise, component-deduplicated **7-Track Live Parity Validation Plan** covering 100% of distinct functions while avoiding repeated checks on identical generated components, and align it with the user before executing write probes.
   - Ask the user to open a **disposable copy** of the original MS Access database on Windows (with `windows-mcp` + `opencv-python` served via `python -m windows_mcp serve --transport streamable-http --host 127.0.0.1 --port 9000 --no-control` over WSL2 `networkingMode=mirrored`).
   - Execute the plan side-by-side (`windows-mcp` read-only reference + live FastAPI browser), diagnose any discrepancies upstream first (`GOV-001` / `FIND-052`), re-seed Dev DB after write probes, add regression tests, and record final results in `app/domains/<domain>/<slug>/LIVE_ACCESS_PARITY.md` before exiting Stage 4c.
7. **Verify All Routes:**
   - Run `pytest tests/test_ui_routes.py`, `ruff check .`, and `mypy app/`.

## Mandatory Exit Criteria
- [ ] MS Access Navigation Pane (`nav_registry.py`), startup form/`AutoExec` behavior, `FORM_CONTROL_PARITY.md`, & Golden Template reviewed and approved prior to building remaining objects.
- [ ] 100% of legacy `.form` files and interactive buttons/controls accounted for in `FORM_CONTROL_PARITY.md`, with all non-retired controls rendered **in-place** on their corresponding forms (no silently dropped or relocated-only buttons).
- [ ] Every active Access table grid, query runner, form, subform, report entry, and invocable macro accessible from the Navigation Pane with RBAC, CSRF, `422` inline validation, `409` optimistic locking, and `AUDIT_FIELD_LOG` (and zero Design View / SQL View per `ASM-05`).
- [ ] **CI Gate #5** (`tests/test_ui_routes.py` + `ruff` + `mypy`) passes 100%.
