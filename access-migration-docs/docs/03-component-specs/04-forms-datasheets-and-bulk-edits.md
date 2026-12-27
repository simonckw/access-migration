---
doc_id: SPEC-04
tier: 3
status: Proposed
owner: App Platform Lead
supersedes: []
depends_on:
  - docs/01-architecture/05-security-identity-and-audit.md
  - docs/02-adrs/AREA-02-nginx-and-domain-monoliths.md
  - docs/02-adrs/AREA-11-ui-fastapi-htmx-tabulator.md
ai_load_trigger: Stage 4c
ci_gate: pytest tests/test_ui_routes.py + ruff check . + mypy
---

# SPEC-04 — Forms, Datasheets, Subforms & Bulk-Edit Workflows

This specification defines the canonical UI translation patterns for converting MS Access Forms, Continuous Forms, Datasheet Views, Master-Detail Subforms, and bulk data maintenance into **FastAPI + Jinja2 + HTMX (0BSD) + Tabulator (MIT) + Pico CSS (MIT)**.

## 1. MS Access Form-to-Web Component Mapping

| MS Access Form Pattern | Target Web Pattern | Key Technical Requirements |
| :--- | :--- | :--- |
| **Single Bound Form** | Jinja2 form + HTMX `hx-post` / `hx-put` | Pydantic v2 validation returning HTTP `200` updated partial or HTTP `422` inline field errors; optimistic locking via hidden `version` returning HTTP `409 Conflict`; field-level `audit_field_log` write |
| **Continuous Form / Datasheet / Table Data Grid** | **Tabulator (MIT)** dense operational data grid | Retained per `ASM-05` (data grid != design): remote server-side pagination, sorting, runtime `headerFilter`, `bottomCalc` column totals, column-scoped inline/clipboard copy-paste on editable cells, and keyboard cell navigation *(no user-designed `user_saved_views`)* |
| **Master-Detail Subform** | Lazy HTMX partial container | `<div hx-get="/apps/{domain}/{slug}/orders/{id}/lines" hx-trigger="load, linesChanged from:body">` coordinated via server `HX-Trigger: linesChanged` response headers |
| **Cascading Combo Boxes** | HTMX dependent `<select>` swap | Parent `<select hx-get=".../options" hx-target="#child-select" hx-include="this">` returns clean `<option>` Jinja2 fragment |
| **Popup / Modal Lookup Form** | Shared `#modal-container` dialog | HTMX loads search modal into `#modal-container`, dispatches custom event on selection to populate parent input |
| **Tab Control (`TabCtl`)** | Accessible Pico CSS tab strip + lazy HTMX panels | Fetch inactive tab content lazily on first click (`hx-trigger="click once"`) to keep initial page load fast |
| **Navigation Pane / Switchboard** | Unified App Portal (`/`) + `/portal/nav` switcher + **MS Access-style Left Navigation Pane** | Collapsible sidebar listing all exposed `Tables`, `Queries`, `Forms`, `Reports`, and `Macros` from `nav_registry.py` (RBAC-filtered, live object search, HTMX workspace loading) |

## 1a. Unified Portal Shell (`migration-ui-shell`, `/portal/nav` & Valkey Shared-Session SSO)

To guarantee a single cohesive enterprise UI regardless of whether apps run inside 1 monolith, domain-grouped monoliths, or popped-out standalone containers (`AREA-02`):

1. **Shared Base Template & Design System (`ui_shell/` / `migration-ui-shell`, `SPEC-07`):** Every migrated app extends `{% extends "ui_shell/base.html" %}` and mounts `ui_shell/static/` (`factory-theme.css`, `factory-shell.js`) via `ui-shell-ref/` (or Nginx `/static/ui-shell/`), inheriting pinned light-mode tokens, compact enterprise Pico CSS v2 density, `tabulator_simple` styling, the collapsible 5-group Navigation Pane, `#modal-container`, `#toast-region`, and reusable `ui_shell/macros.html` components. Do **not** author per-app base layouts, custom color palettes, or duplicate Navigation Pane CSS/JS.
2. **Live Global Navigation (`/portal/nav`):** `ui_shell/base.html` mounts the global header and RBAC-filtered database/app switcher via `<nav hx-get="/portal/nav" hx-trigger="load" hx-swap="innerHTML"></nav>`. Because `/portal/nav` renders from `portal_catalog.json` in one place, newly migrated apps and reporting modules appear automatically across all running deployments without redeploying other containers.
3. **Unified Home Launcher (`/`):** The Unified App Portal displays all authorized OLTP web apps and Archetype 2 IT-authored reporting apps (`/apps/<domain>/<slug>/`) filtered strictly by the signed-in user's AD groups from the **Valkey shared-session SSO** cookie (`Authlib` OIDC), enabling seamless one-click switching with zero re-login prompts.
4. **No End-User Design Tools (`ASM-05`):** Operational data grids, the MS Access-style Navigation Pane, and Excel download/upload are first-class user features, **not** "design". Do **not** build ad-hoc SQL builders, Design View / SQL View editors, or user-editable saved layout/view tables (`user_saved_views`); new columns, filters, queries, or views are raised as requirements and implemented by IT.

## 1b. MS Access-Style Navigation Pane UI (Anti-Resistance User Adoption Standard)

Because **user resistance** is the #1 adoption hurdle when moving off desktop MS Access, every migrated web application **MUST** replicate the familiar **MS Access Navigation Pane** inside `migration-ui-shell` so users can immediately find and open every object they recognize:

- **Layout:** Collapsible left-hand **Navigation Pane** with a live client-side **"Search objects..."** filter input at the top and **5 collapsible object groups** driven declaratively by `app/domains/<domain>/<slug>/nav_registry.py`:

| Navigation Pane Group | Canonical Route Prefix | Clicking an Item Opens... | Minimum Role |
| :--- | :--- | :--- | :--- |
| **Tables** | `/apps/<domain>/<slug>/tables/<table_slug>` | Governed **Tabulator Operational Data Grid** (browse, sort, `headerFilter`, `bottomCalc`, inline/clipboard edit, Bulk Update Selected, Excel Download/Upload) | `viewer` (RO) / `editor` (RW) |
| **Queries** | `/apps/<domain>/<slug>/queries/<query_slug>` | **Select / Crosstab (Lanes 1–3):** Read-only Tabulator result grid with inline parameter bar (for Access `[Enter Param:]` prompts) + Excel Download.<br>**Action Query (Lane 4):** Governed confirmation panel with parameter inputs, dry-run row-count preview, explicit **"Run Action"** button, and `AUDIT_FIELD_LOG` summary. | `viewer` (Lanes 1–3) / `editor` (Lane 4) |
| **Forms** | `/apps/<domain>/<slug>/forms/<form_slug>` | Migrated HTMX Bound Form / Split Form / Master-Detail Subform preserving familiar record navigation, inline record search, and tabs | `viewer` (RO) / `editor` (RW) |
| **Reports** | `/apps/<domain>/<slug>/reports/<report_slug>` | IT-authored Report Viewer with filter bar, HTML/Tabulator preview, **Download PDF** (WeasyPrint/Typst via Celery), and **Download Excel (`.xlsx`)** | `viewer` |
| **Macros** | `/apps/<domain>/<slug>/macros/<macro_slug>` | User-invocable migrated business macros/workflows (batch export, status roll-up, email batch) rendered as a governed run/confirm action panel with progress feedback & `AUDIT_FIELD_LOG` *(startup-only macros like `AutoExec` map to the default landing view)* | `editor` / `admin` (or `viewer` if read-only) |

- **Smooth Workspace Swapping:** Clicking any item in the Navigation Pane swaps the main workspace container via HTMX (`hx-get` + `hx-target` + `hx-push-url="true"`) so the sidebar never flickers, while every object retains a direct bookmarkable URL.
- **Custom Navigation Pane Categories & Switcher (`FIND-048`):** When `legacy_exports/nav-pane-groups.json` defines custom MS Access categories and groups, `scripts/parse_access_ir.py` extracts them into `APP_IR.json` (`nav_pane`), reading `dbs-properties.json` (`NavPane Category` / `NavPane Category Name`) to select the default active category. `ui_shell/base.html` renders a compact MS Access-style **Category Switcher** dropdown (`select[data-mig-nav-category-select]`) at the top of the Navigation Pane so users can switch cleanly between each custom category (displaying compact color-coded `T`/`Q`/`F`/`R`/`M` object-kind badges beside mixed-type items) and the built-in **`Object Type`** view (`Tables`, `Queries`, `Forms`, `Reports`, `Macros`), persisting the active selection per app in `sessionStorage` (`mig_nav_cat::<mount_prefix>`) and scoping live search filtering strictly to the active category panel. VBA/class modules and excluded objects are automatically omitted per `ASM-05`, RBAC filtering applies uniformly to every custom group, and databases without custom categories fall back cleanly to `Object Type`.
- **RBAC-Filtered Visibility:** Objects are filtered by the signed-in user's role (`viewer` sees read-only views/reports/select queries; `editor`/`admin` also see action queries and mutating macros).
- **Strict `ASM-05` Boundary:** Users can **open and run** any IT-published object from the Navigation Pane, but **never** switch to "Design View", "SQL View", or create/modify database objects.
- **MS Access-Style Document Tab Bar / Multi-Tab Workspace (Default — `FIND-037`):**
  - Mirror MS Access's **Tabbed Documents** workspace (`UseMDIMode = 0`, `ShowDocumentTabs = true`) by default across all migrated applications (controllable via `dbs-properties.json` `ShowDocumentTabs` or `ir_overrides.json` `"document_tabs": false`).
  - Clicking any object in the Navigation Pane (`Tables`, `Queries`, `Forms`, `Reports`, `Macros`), the **External Data** Ribbon tab, the **Database Tools** Relationships button, a cross-form button (`New Asset`, `Contact List`), or a List Form row (`Asset List` → `Asset Details`) **MUST** open the target object in its own Document Tab (`.mig-doc-tabbar` / `.mig-doc-panes`)—or focus its existing tab if already open—**without closing** previously opened forms, tables, or queries.
  - Inactive tabs remain mounted in the DOM (`hidden`), preserving Tabulator filter/sort/scroll state and any unsaved form edits; switching back to a tab moves `#mig-workspace` to the active pane and redraws its Tabulator grids cleanly (`MigShell.mountTabulator` scopes to `#mig-workspace` to prevent cross-tab ID collisions).
  - Each tab supports closing via its `×` button, middle-click, `Close Others`, or an in-form `Action="Close"` button (which closes the active tab and activates the companion parent tab if open, or opens the fallback landing form). Dirty bound forms show an unsaved indicator dot and prompt before closing; open tab metadata persists across page refreshes in per-app `sessionStorage` (`mig_doc_tabs:<mount_prefix>`) with lazy loading for background tabs.
  - Within-tab controls (`Prev`, `Next`, `+ New`, `Go to record...`, `Save`, `Save and New`) update only the active tab in place (`MigShell.navigateActiveDocTab` / `hx-target="#mig-workspace"`), while `Ctrl+click` / middle-click on Navigation Pane links continues to open standard browser tabs.
- **CSS Framework & Live Search Input Guardrails (`FIND-018`):**
  1. **Preserve HTML `[hidden]` Precedence:** Author CSS rules in Pico CSS v2 (such as `aside li { display: block; }`) override the browser default `[hidden] { display: none; }` rule and can silently break client-side filtering that toggles `.hidden`. The shared base layout (`ui_shell/base.html`) **MUST** declare `[hidden] { display: none !important; }` globally.
  2. **Prevent Search-Input Icon Collisions:** Pico CSS v2 injects a magnifying-glass circle SVG (`background-image: var(--pico-icon-search)`) and pill styling onto `input[type="search"]`, colliding with compact sidebar and toolbar search inputs. Render compact search inputs as `<input type="text" autocomplete="off">`, **and** neutralize Pico's background-icon override on `input[type="search"]` in `ui_shell/base.html` (`input[type="search"] { background-image: none; padding-inline-start: var(--pico-form-element-spacing-horizontal); }`).
  3. **Complete Client-Side Filter Behavior:** Live Navigation Pane search inputs **MUST** filter reactively on input events, reliably hide non-matching items (syncing visibility state so framework display rules cannot override it), hide object groups with zero matches, update per-group visible counts live, and support clearing via `Escape` and an explicit clear (`×`) control.

## 1c. Fidelity-First Startup & Form Control Parity Contract (`FIND-023`)

To ensure every migrated application looks, opens, and operates **as close to the original MS Access database as possible** (within `ASM-01`/`ASM-05`/`ASM-06` security boundaries), Stage 2 and Stage 4c **MUST** preserve startup behavior, form inventory completeness, and control-for-control parity:

1. **Startup Form & `AutoExec.macro` Fidelity (Default = Preserve):**
   - Inspect both `legacy_exports/dbs-properties.json` (`StartUpForm`) and `legacy_exports/macros/AutoExec.macro` (`OpenForm` / conditional popup actions).
   - The app root (`/apps/<domain>/<slug>/`) **MUST** open the exact legacy startup form (e.g., Switchboard, Main Menu, or List form) and replicate any conditional startup modal/popup (e.g., a `Welcome` dialog with a user-dismissible *"Show on startup"* preference persisted in browser storage or user settings).
   - **Never** silently retire a startup form or popup—only omit one if the Business Owner explicitly approves retiring it in `MIGRATION_PLAN.md`.
2. **100% Legacy Form Accounting:**
   - Every `.form` file in `legacy_exports/forms/` **MUST** be accounted for in `MIGRATION_PLAN.md` and `FORM_CONTROL_PARITY.md` as one of:
     - **Standalone Form in Navigation Pane (`Forms` group)** — default for all user-facing forms (including startup/welcome forms unless explicitly retired).
     - **Embedded Subform** — embedded via lazy HTMX inside its parent form (and optionally linked if visible in legacy Navigation Pane groups).
     - **Explicitly Retired** — requires citing the exact governing rule (`ASM-01` / `ASM-05`) or signed-off owner decision.
3. **Control-for-Control Button & Action Parity (`FORM_CONTROL_PARITY.md`):**
   - Before writing Stage 4c HTML templates, inspect every `CommandButton`, `ComboBox`, `CheckBox`, `OptionGroup`, `ToggleButton`, `Subform`, `TabCtl`/`Page`, and `OnClick`/`AfterUpdate`/`OnDblClick` event in `legacy_exports/forms/*.form` (automated via `scripts/analyze_access_export.py`).
   - Record every interactive control in `app/domains/<domain>/<slug>/FORM_CONTROL_PARITY.md` with its exact disposition:
     - **In-Place (Default):** Render the button/control directly on the same form header/toolbar where MS Access users expect it (e.g., `Print` → direct WeasyPrint PDF link for the active record, `Show/Hide Fields` → runtime Tabulator column visibility popover, `Go To <Record>` → HTMX record-jump `<select>`, `Close` → close detail panel / return to list, `Save & New`, cross-form navigation buttons, and `E-mail List`).
     - **Adapted In-Place:** Replace forbidden desktop COM/MAPI calls in-place on the same form toolbar (e.g., `SendObject` → `mailto:` + Excel export, `Add From Outlook` → inline Excel `.xlsx` import, `Save As Outlook Contact` → `.vcf` vCard download). **Do NOT** move form toolbar buttons exclusively into the sidebar or a separate `Macros` section and leave them missing from the form itself.
     - **Explicitly Retired:** Only for controls prohibited by `ASM-01` (Attachments/OLE), `ASM-05` (raw SQL `Save Filter`/`Manage Filters`/Design View), or an explicit owner decision.
4. **High-Fidelity Original MS Access Form Rendering (`FIND-030` / `FIND-038`):**
   - **Original MS Access Canvas Contract (Default = `layout_mode: "canvas"`; Opt-In = `"grid"`):**
     - **High-Fidelity Original Canvas (`layout_mode: "canvas"`, DEFAULT per `FIND-038`):** Migrated MS Access forms **MUST** follow the original MS Access form design rather than imposing generic web headers, synthetic `Reset`/`Save` footers, or generic toolbars. Extract `Form.Width`, `FormHeader`/`Detail`/`FormFooter` section heights and backgrounds, Office Theme colors from `legacy_exports/themes/*.thmx` (`theme1.xml` + `BackTint`/`BackShade` & Access BGR resolution), `Rectangle` & `Line` shapes (bars, boxes, divider rules), embedded `Image` controls (`ImageData`/`PictureData` PNG/BMP data URIs), `Label` typography/colors/alignment (`Auto_Title0`), `HorizontalAnchor` (`0=Left`, `1=Right`, `2=Stretch`), `HyperlinkAddress` buttons, unbound `FormHeader` controls (`txtSearchBox`, `chkShowRetired`, `cboGoTo*`), and exact `TabCtl` page interior coordinates (`15 twips = 1 CSS px`).
     - **No Synthetic Form Chrome:** Omit generic `page_header(...)` whenever the form defines its own `FormHeader`; omit synthetic `Reset` / `Save` footers and implement genuine MS Access save semantics (`Save & Close` on `Close`/`Get Started` via `MigShell.saveAndCloseDocTab`, `Ctrl+S` keyboard save, and compact **bottom** Access-style `.mig-acc-nav-bar` honoring `NavigationCaption` strictly when `NavigationButtons = True`). Render `422` validation errors via red input outlines + tooltips + a non-overlapping top alert banner.
     - **Spatial 12-Column Grid (`layout_mode: "grid"`, per-form opt-in via `ir_overrides.json` `form_layouts`):** Available for apps explicitly opting into responsive 12-column reflow on narrow viewports while still enforcing `ui_shell/` styling, CSRF, and optimistic locking.
   - **`DefaultView` & Structural Parity:** Honor `DefaultView` (`0` Single Form with `FormHeader` button toolbar + Record Navigator `Prev / Record X of Y / Next / Go To / + New`, `1` Continuous / `2` Datasheet Tabulator `fitDataFill` grid, `5` Split Form `.mig-split-form` honoring `SplitFormOrientation` `0=top`, `1=bottom`, `2=left`, `3=right` with row-click record loading).
   - **Hidden/Collapsed Split-Form Detail Detection (`FIND-031`):** Many MS Access list templates use `DefaultView = 5` (Split Form) strictly to host a `FormHeader` button toolbar above a datasheet, hiding the Detail pane via `Detail.Visible = NotDefault` (`False`) or locking `SplitFormSplitterBar = 0` with `SplitFormSize <= FormHeader.Height`. Parsers and templates **MUST** detect `detail_pane_hidden` and render **only** the `FormHeader` toolbar + full-height `fitDataFill` Tabulator datasheet (with row clicks opening the linked detail form when present), omitting the Detail form pane unless explicitly opted back in via `ir_overrides.json` (`show_detail_pane: true`).
   - **Real Working Tabs, Embedded Subforms & Accurate Widgets:** Render `Tab`/`TabCtl` `Page` controls as interactive switchable panels (`data-mig-tab-group`, `data-mig-tab-panel`, `MigShell.activateTab`) containing only each tab's controls; embed `Subform` controls inline inside their parent section/tab via HTMX (`?embedded=1&filter_field=...&filter_value=...` mapped from `LinkMasterFields`/`LinkChildFields`); and map widgets faithfully (`CheckBox` → checkbox, `OptionGroup` → radio group, `ComboBox` → value-list or live table-lookup `<select>`, `Date` → date input, `Memo`/tall `TextBox` → proportional `<textarea>`).
   - **No Synthetic `Table Grid` Header Links, `NotDefault` Boolean Inversion & Smart `Close` Routing (`FIND-036`):**
     - **Zero Synthetic `Table Grid` Buttons on Forms:** Never inject an artificial `Table Grid` link into `page_header` on generated forms (all raw tables are already accessible under **Tables** in the left Navigation Pane). Only render buttons and links that originate in the legacy `.form` definition (plus standard record navigation / Save when enabled on the form).
     - **Invert MS Access `NotDefault` Form Booleans:** In `msaccess-vcs-addin` `.form` exports, `NotDefault` means the **inverse** of the Access default (`NavigationButtons`, `AllowEdits`, `AllowAdditions`, `AllowDeletions` default to `True`, so `NotDefault` = `False`; `PopUp`, `Modal` default to `False`, so `NotDefault` = `True`). Forms with `NavigationButtons = False` (e.g., `Welcome` startup dialogs) **MUST** omit the `.mig-record-nav` bar (`Prev / Record X of Y / Next / Go To / + New`), and forms with `AllowAdditions = False` **MUST** omit `+ New`.
     - **Smart `Action="Close"` Navigation:** Route `Close` buttons (e.g., `Close` on `Asset Details` / `Contact Details`, or `Get Started` on `Welcome`) to their companion parent List/Split Form (`asset_list`, `contact_list`) or the primary `AutoExec`/`StartUpForm` landing form rather than dumping the user into a raw `/tables/<record_source>` datasheet (falling back to the app root only if no parent or startup form exists).

## 2. Bound Form Lifecycle, Validation & Concurrency

Every mutating FastAPI endpoint (`POST`, `PUT`, `PATCH`, `DELETE`) under `/apps/<domain>/<slug>/` **MUST** obey this exact contract:
1. **Auth & CSRF:** Validate OIDC session (`Authlib`), check required AD group / RBAC permission, enforce row-level scope if `row_level_scoping.enabled == true`, and validate CSRF token.
2. **Pydantic v2 Validation:** Parse form/JSON payload through a typed Pydantic schema (with `RTRIM` / whitespace normalization for key columns per `SPEC-01`). On validation failure, return HTTP **`422 Unprocessable Entity`** rendering the Jinja2 form partial with inline field errors (never lose user-entered values).
3. **Optimistic Locking (`version`):**
   - Execute `UPDATE <tbl> SET ..., version = version + 1 WHERE id = :id AND version = :expected_version`.
   - If `rowcount == 0`, abort transaction and return HTTP **`409 Conflict`** with an HTMX conflict banner offering "Reload Latest" vs. side-by-side comparison.
4. **Audit Logging:** Within the **same DB transaction**, write before/after field diffs to `audit_field_log` capturing `actor_samaccountname`, `app_slug`, `entity_type`, `entity_id`, `changed_fields_json`, and `request_id`.
5. **HTMX Coordination:** Return HTTP `200` partial HTML plus `HX-Trigger` headers (e.g., `HX-Trigger: {"toast": "Saved", "linesChanged": true}`) so parent summaries and subforms refresh atomically.

## 3. Tabulator Operational Data Grids (Browsing & Spreadsheet-Style Editing Retained per `ASM-05`)

To preserve MS Access power-user productivity while enforcing full server-side validation, RBAC, optimistic locking, and audit logging:
- **Raw Table / Operational Grid Access:** Where users rely on browsing or editing tabular records directly (e.g., Access Table/Datasheet View), IT exposes a governed **Tabulator (MIT)** data grid bound to FastAPI endpoints.
- **Server-Side Remote Pagination & Shared Record Navigation Bar (`FIND-039`):** All operational grids and form datasheets use Tabulator `paginationMode: "remote"`, `paginationSize: 100`, `filterMode: "remote"`, and `sortMode: "remote"` backed by parameterized SQLAlchemy queries—**without** rendering Tabulator's native pager buttons or a Page Size drop-down (`.mig-grid-access-nav` hides `.tabulator-paginator` while preserving `.tabulator-calcs-holder` totals). Instead, bound forms, raw tables, and datasheets all reuse the single shared `record_navigation_bar` macro (`ui_shell/macros.html`) + `MigShell.attachGridRecordNav` / `jumpFormRecord` / `searchFormRecords` (`factory-shell.js`), providing all 9 authentic MS Access bottom-bar controls (`NavigationCaption`, `|◀` First, `◀` Prev, editable `[ pos ] of N` jump box, `▶` Next, `▶|` Last, `▶*` New, `⏚ Filtered / No Filter` toggle, and quick `Search`) and scaling to large Oracle/OceanBase datasets via indexed $O(\log N)$ SQL queries.
- **High-Fidelity Column Widths, Ordering & Horizontal Scroll (`FIND-029`):**
  - **Forbid `layout: "fitColumns"` on Operational Data Grids:** Never squeeze multi-column tables into 100% viewport width with equal narrow columns that truncate header labels. Operational grids **MUST** use `layout: "fitDataFill"` (enabling smooth horizontal scrolling on wide tables while cleanly filling the viewport on narrow tables), `resizableColumns: true`, and `headerTooltip: true`.
  - **Preserve MS Access Column Geometry:** Extract `<od:fieldProperty>` metadata from `legacy_exports/tbldefs/*.xml`: convert explicit `ColumnWidth` values from twips to CSS pixels (`15 twips = 1 CSS px` at 96 DPI, clamped to reasonable bounds), assign type-aware default widths when `ColumnWidth` is `-1` (auto) or absent (narrower for IDs/booleans, wider for long text/memo/hyperlink columns), honor `ColumnOrder` (`1..N`) for column sequence, and set `visible: false` when `ColumnHidden == "1"`.
  - **Header-Label Readability Floor (`minWidth`):** Every column **MUST** declare a `minWidth` floor derived from its header title length (accounting for header padding and sort indicator) so column titles are never clipped on initial render, and headers **MUST** enable `headerTooltip: true` for long labels after manual user resizing.
- **Inline Totals & Runtime Filtering (`FIND-019`):** Enable `headerFilter` on searchable columns and `bottomCalc` (or server-returned summary row for multi-page datasets) for numeric/financial totals.
  - **Free-Text `headerFilter` Contract:** Every column rendered with a free-text `headerFilter` (`"input"`)—including categorical, lookup-label, and descriptive text columns—**MUST** use escaped case-insensitive substring matching (`UPPER(col) LIKE '%<escaped>%' ESCAPE '\'`), never exact equality (`==`), so partial prefix or substring typing matches immediately just like MS Access.
  - **Exact Equality Scope:** Use exact `==` matching **only** when the UI renders a constrained discrete selector (`<select>` / Tabulator `"list"` dropdown), boolean toggle, or numeric PK/FK filter.
- **Spreadsheet-Style Editing & Column-Scoped Clipboard:** Support inline cell editing and column-scoped clipboard copy/paste on editable columns (blocking paste into read-only PK/audit/`VERSION` columns), committing every change through FastAPI Pydantic validation, `VERSION` conflict checks (`HTTP 409`), and `AUDIT_FIELD_LOG`.
- **HTMX / Tabulator Safe Lifecycle (`FIND-031`):** Always mount Tabulator grids via `MigShell.mountTabulator(selector, options)` (which destroys any stale instance for that selector before constructing a new one) and rely on `factory-shell.js`'s `htmx:beforeSwap` teardown so repeated clicks on the currently open Navigation Pane object never leave orphaned Tabulator instances or ResizeObservers racing against the swapped DOM.
- **IT-Defined Preset Views Only (No `user_saved_views`):** Do **not** provide end-user view/layout design builders (`ASM-05`). Recurring filter presets or column groupings are raised as requirements and implemented by IT as named tabs/routes.

## 4. Three Governed Bulk-Edit Workflows

Direct unguarded datasheet table edits across hundreds of rows in MS Access are replaced by **three tiered, auditable bulk-edit mechanisms**:

### Workflow A — In-Grid Record Selection, Bulk Update Selected & Multi-Record Delete (`FIND-042`)
- Every Tabulator table, query, and datasheet grid mounted via `MigShell.mountTabulator` automatically includes a frozen left-hand **MS Access-style Record Selector column** (`__mig_sel`, `formatter: "rowSelection"` with top-left Select-All header, `Shift+Click` range select, `Ctrl+Click` multi-select, and live `N selected` pill + clear button in `record_navigation_bar`, without interfering with inline data-cell editing or list-form row navigation).
- **Bulk Update Selected (`Home → Records → Bulk Update`):** Opens a type-aware modal submitting `(id, version)` pairs plus the target field patch to `POST /api/tables/{slug}/bulk-update`, processing atomically with HTTP `409 Conflict` on stale versions and per-row `AUDIT_FIELD_LOG` (`BULK_UPDATE`).
- **Multi-Record Delete (`Home → Records → Delete`):** When 1 or more rows are selected on an editable table, confirms count and submits `(id, version)` pairs to `POST /api/tables/{slug}/bulk-delete` (atomic, HTTP `409` on stale versions, per-row `AUDIT_FIELD_LOG` `BULK_DELETE`).
- **Copy Selected Rows (`Ctrl+C`):** Copies selected rows across visible columns as Excel-ready tab-separated values (TSV) to the clipboard.
- **MS Access-Style Column Selection, Header Context Menu, Distinct-Value Filter Checklist & Governed Column Paste (`FIND-043`):**
  - Every Tabulator grid mounted via `MigShell.mountTabulator` supports click / `Shift+Click` / `Ctrl+Click` column selection (`.mig-col-selected`), session-only drag column reordering (`movableColumns: true`, keeping the frozen left record selector pinned), double-click border **Best Fit**, and a right-click **Column Header Context Menu** (`.mig-col-context-menu`) offering: `Sort A→Z` / `Z→A` / `Clear Sort`, **Filter by Values…** (distinct-value checklist backed by `GET /api/tables/{slug}/distinct/{field}` + `in_list` SQL predicate with `(Blanks)` support on remote tables, or local distinct extraction on queries), `Clear Filter from [Column]`, `Freeze Column(s)` / `Unfreeze All`, `Hide Column(s)` / `Unhide Fields…` / `Reset Columns`, `Best Fit Width` / `Field Width…`, `Copy Column(s)` (`Ctrl+C`), `Find / Replace in [Column]…`, and (on editable tables) `Bulk Update Selected Rows…` and **Paste Values into [Column]…** (live before/after preview diff modal committing atomically via `POST /api/tables/{slug}/bulk-paste` with Pydantic v2 validation, `VERSION` HTTP `409` checks, and `AUDIT_FIELD_LOG` `BULK_PASTE`). Schema-mutating column operations (`Rename Field`, `Insert Field`, `Delete Field`, type/format changes, DB-persisted layouts) remain strictly prohibited under `ASM-05`.

### Workflow B — Controlled Excel Download & Upload Round-Trip (`openpyxl`, MIT — Core Retained Capability per `ASM-05`)
- **Export:** Users export filtered records to `.xlsx` via `openpyxl` with worksheet protection locking `id` and `version` columns (plus a hidden metadata sheet recording `app_slug`, `export_timestamp`, and schema hash).
- **Upload & Diff Preview:** Users upload the edited `.xlsx` to a staging endpoint; Celery/FastAPI validates every row via Pydantic v2, checks `version` staleness, and renders an interactive **HTML diff preview** (added/modified/unchanged/error rows).
- **Atomic Commit:** Only after explicit user confirmation does FastAPI commit all valid rows atomically in a single transaction with full `audit_field_log` attribution.

### Workflow C — Ticketed One-Off Data Remediation (Ops / Tier-1 Exceptions)
- For rare emergency mass corrections outside normal UI workflows (e.g., bulk fiscal-year reclassifications):
  1. IT support engineer / DBA verifies affected PKs and before/after values via **read-only** OceanBase ODC (restricted strictly to IT operations accounts — never business users per `ASM-05`).
  2. Raise a formal change ticket with **Business Owner approval** (mandatory for Tier-1 / SOX databases).
  3. Execute a **peer-reviewed transactional Python/SQL script** that captures a pre-change snapshot (Corporate S3 via `boto3` or timestamped OceanBase backup table) and writes `audit_field_log` records (`OPS-02`).

## 4a. Pre-Implemented MS Access External Data Menu (`ui_shell/external_data/`, `FIND-032`)

To preserve familiar, non-design MS Access **External Data** ribbon workflows without duplicating import/export code across 200+ databases—while strictly enforcing `ASM-05` (no creating new tables, no end-user ODBC/Linked Table Manager)—every migrated app mounts the shared `ui_shell/external_data/` module onto its deployment-neutral `APIRouter` (`/apps/<domain>/<slug>/external-data/...`):

1. **Pre-Implemented Non-Design Function Catalog:**
   - **Import (into existing writable tables only; `editor`/`admin` RBAC + CSRF):** `import_excel` (`.xlsx`), `import_csv` (`.csv`/`.tsv`/`.txt`), `import_xml` (`.xml`, XXE/DTD-blocked), `import_html` (`.html` table). Every import enforces a **two-step staging preview & atomic commit** supporting both **Append** and **Upsert by PK**, validating every row via Pydantic v2, honoring `VERSION` optimistic locking, and recording full `AUDIT_FIELD_LOG` diffs.
   - **Export (`viewer`+ RBAC):** `export_excel` (`.xlsx`), `export_csv` (`.csv`/`.tsv`), `export_pdf` (WeasyPrint + `factory-print.css`, SSRF-locked local fetcher), `export_xml` (Access `<dataroot>` XML), `export_word` (`.docx` table + Mail-Merge CSV), `export_html` (standalone HTML snapshot), `export_email` (safe `mailto:` + attachment download or optional corporate SMTP relay).
   - **Saved Imports & Saved Exports (Local Folder Storage — Zero DB Tables):** `saved_imports` (`editor`+) and `saved_exports` (`viewer`+) store portable `.import.json` / `.export.json` task specs **exclusively in local folders** (never in OceanBase/Oracle tables) using a **hybrid** model (`spec_storage_mode: "hybrid"` default; also supports `"server_folder"` or `"client_folder"`):
     - **Host Local Folder:** Jailed filesystem store (`Path.resolve()` + strict slug regex) under configurable `server_spec_dir` / `EXTERNAL_DATA_SPEC_DIR`.
     - **Client PC Local Folder:** Browser File System Access API (`showDirectoryPicker()` / `showSaveFilePicker()` on Edge/Chrome) with automatic `.json` upload/download fallback.
2. **Per-Database Fail-Closed Enable/Disable Configuration:**
   - **5-Layer Resolution Precedence (lowest → highest, re-evaluated dynamically on every request via `ui_shell.external_data.load_external_data_config`):**
     1. Factory defaults (`DEFAULT_EXTERNAL_DATA_CONFIG` in `ui_shell/external_data/config.py`).
     2. Compiled `ir_overrides.json` → `"external_data"` block (baked into `router_gen.py` `EXTERNAL_DATA_CONFIG` when running `scripts-ref/regenerate_app.py`).
     3. Runtime `<app_dir>/external_data_config.json` (live hot-reload per request — **no code regeneration or server restart required**).
     4. Runtime JSON file pointed to by env var `EXTERNAL_DATA_CONFIG_PATH` (highest JSON priority — ideal for Docker/Kubernetes ConfigMap mounts).
     5. Env var `EXTERNAL_DATA_SPEC_DIR` (overrides `server_spec_dir` directly).
   - **Accepted Runtime JSON Shapes:** `<app_dir>/external_data_config.json` and `EXTERNAL_DATA_CONFIG_PATH` accept **either** a top-level object (`{"enabled": true, "functions": {...}}`) **or** a wrapped object (`{"external_data": {...}}`). Any omitted key inherits from the previous layer.
   - **Canonical Configuration JSON Schema (with Factory Defaults):**
     ```json
     {
       "enabled": true,
       "spec_storage_mode": "hybrid",
       "server_spec_dir": "./local_specs",
       "max_import_rows": 10000,
       "max_export_rows": 50000,
       "functions": {
         "import_excel": true,
         "import_csv": true,
         "import_xml": false,
         "import_html": false,
         "export_excel": true,
         "export_csv": true,
         "export_pdf": true,
         "export_xml": false,
         "export_word": false,
         "export_html": false,
         "export_email": false,
         "saved_imports": true,
         "saved_exports": true
       },
       "import_allowed_tables": ["*"],
       "export_allowed_objects": ["*"]
     }
     ```
   - **Configuration Keys & Environment Variables Reference:**

     | Key / Env Var | Type / Values | Default | Behavior |
     | :--- | :--- | :--- | :--- |
     | `enabled` | `bool` | `true` | Master kill switch. When `false`, hides the **External Data** Ribbon group and returns `HTTP 403` on all `/external-data/*` routes. |
     | `spec_storage_mode` | `"hybrid"` \| `"server_folder"` \| `"client_folder"` | `"hybrid"` | Controls where Saved Imports/Exports specs live (`hybrid` = host local folder + browser PC folder/JSON sync; `server_folder` = host local folder only; `client_folder` = browser PC folder/JSON download only). |
     | `server_spec_dir` | `string` (path) | `"./local_specs"` | Base host directory (relative to `<app_dir>` or absolute) for jailed `<dir>/<app_slug>/saved_{imports,exports}/` files. Overridden by `EXTERNAL_DATA_SPEC_DIR`. |
     | `max_import_rows` | `int` (>= 1) | `10000` | Maximum parsed data rows accepted per upload staging preview. |
     | `max_export_rows` | `int` (>= 1) | `50000` | Maximum rows exported per synchronous export request. |
     | `functions.<key>` | `bool` | Core ON, specialized OFF | Granular toggle for each of the 13 functions (`import_excel`, `import_csv`, `import_xml`, `import_html`, `export_excel`, `export_csv`, `export_pdf`, `export_xml`, `export_word`, `export_html`, `export_email`, `saved_imports`, `saved_exports`). Unknown keys are ignored. |
     | `import_allowed_tables` | `string[]` | `["*"]` | Wildcard `["*"]` or explicit list of writable table slugs (e.g., `["orders", "order_lines"]`) permitted for import. Read-only tables are always blocked. |
     | `export_allowed_objects` | `string[]` | `["*"]` | Wildcard `["*"]` or explicit list of table/query/report slugs permitted for export. |
     | `EXTERNAL_DATA_CONFIG_PATH` | Env var (file path) | *(unset)* | Optional external JSON config file overriding `<app_dir>/external_data_config.json` at runtime. |
     | `EXTERNAL_DATA_SPEC_DIR` | Env var (dir path) | *(unset)* | Overrides `server_spec_dir` at runtime (e.g., persistent container volume path). |
     | `SMTP_HOST`, `SMTP_PORT`, `SMTP_FROM` | Env vars | *(unset)* / `25` | Optional corporate SMTP relay settings used only when `export_email` is enabled and user submits with SMTP dispatch checked; otherwise uses safe `mailto:` + file download. |

   - **Dual Enforcement & Runtime Diagnostics:** Disabled functions are hidden from the **External Data** Ribbon tab and wizards, **and** direct HTTP calls to disabled functions or unauthorized objects fail closed with **`HTTP 403 Forbidden`**. Authorized users/operators can inspect the live resolved configuration and role-filtered menu at **`GET /apps/<domain>/<slug>/external-data/config`**.
   - **Saved Task Local-Folder JSON Schema (`<spec_slug>.import.json` / `<spec_slug>.export.json`, max 64 KB):**
     ```json
     {
       "spec_version": "1.0",
       "kind": "export",
       "slug": "monthly_summary_csv",
       "name": "Monthly Summary CSV",
       "description": "Optional note",
       "app_slug": "<app_slug>",
       "object_type": "table",
       "object_slug": "<object_slug>",
       "format": "csv",
       "options": {
         "delimiter": ",",
         "encoding": "utf-8-sig",
         "include_headers": true
       },
       "updated_at_utc": "2026-12-27T06:00:00Z",
       "updated_by": "<username>"
     }
     ```
3. **Single Export Entry Point (No Duplicate View Buttons — `FIND-033`):**
   - Table data grids (`/tables/{slug}`) and report web views (`/reports/{slug}`) **MUST NOT** render duplicate `Export Excel` buttons in their page headers or toolbars because Excel/CSV/PDF exports are consolidated under the **External Data** Ribbon tab (`generate_from_ir.py` omits these buttons; backend `/export.xlsx` endpoints remain available for programmatic/API parity).

## 4b. Unified MS Access Ribbon, Quick Access Toolbar & Read-Only Relationships (`FIND-040`)

To provide a unified, zero-duplication MS Access desktop command surface across all migrated applications without violating `ASM-05` (no Design View, no SQL View, no end-user DDL):

1. **Slim Title Bar + Quick Access Toolbar (`38px`) & Collapsible 3-Tab Ribbon (`Ctrl+F1`):**
   - **Quick Access Toolbar (always visible):** `Save` (`Ctrl+S`), `Refresh` (`F5`), and `Zoom % ▾` (`75%`–`150%`, persisted in `localStorage`; scales CSS `zoom` on `.mig-acc-form-frame` forms and `--mig-grid-font-size` / `--mig-grid-row-height` CSS tokens on Tabulator grids with immediate redraw). (Relationships lives under `Database Tools`.)
   - **`Home` Ribbon Tab:**
     - **Views (`FIND-079`):** Far-left `View ▾` dropdown switching active Table/Query tabs between `Datasheet View`, `Design View (Read-Only)`, and `SQL View (Queries)` via `ui_shell/design_inspector/` (hidden automatically when disabled or unauthorized).
     - **Sort & Filter:** `A↓` Ascending, `Z↑` Descending, `Clear Sort`, `Selection ▾` (`=`, `!=`, `like`, `not_like`, `starts`, `ends`, `>`, `<`, `is_null`, `not_null` backed by parameterized SQLAlchemy predicates on both Tabulator grids and bound forms), `Toggle Filter`, and `Clear Filters`.
     - **Records:** `Refresh`, `New`, `Save`, `Delete` (optimistic-locked with `VERSION` + confirmation; atomic bulk delete when multiple rows selected), `Bulk Update`, `Hide / Unhide` (column chooser popover), and `Freeze` (freeze/unfreeze column directly on the ribbon; no hidden `More ▾` dropdown).
     - **Find:** Floating non-blocking **Find & Replace** dialog (`Ctrl+F` / `Ctrl+H`) with `Find Next`, single-cell `Replace`, and governed transactional **`Replace All`** (`POST /api/tables/{slug}/replace-preview` dry-run count + sample diff, then atomic `POST /api/tables/{slug}/replace-commit` enforcing `EditorUser`, `CsrfGuard`, `version += 1`, and per-row `AUDIT_FIELD_LOG` with `action="BULK_REPLACE"`), plus `Go To ▾` (`First`, `Previous`, `Next`, `Last`, `New`) and `Select All`. (`Shift+F2` opens the field Zoom Box modal on any focused input/cell.)
   - **`External Data` Ribbon Tab (`data-mig-ext-menu`):** Directly embeds the `Import`, `Export`, and `Saved Tasks` command groups from `ui_shell/external_data/`, replacing the standalone topbar dropdown while honoring all per-DB/RBAC toggles.
   - **`Database Tools` Ribbon Tab:** Houses the **Relationships** button opening `/apps/<domain>/<slug>/relationships` in a Document Tab.
2. **Read-Only Visual Relationships Diagram (`ui_shell/relationships/`, `ASM-05` Compliant):**
   - Auto-mounted by `generate_from_ir.py` from `APP_IR.json` `tables[*].foreign_keys` (sourced from `legacy_exports/relations/*.json`).
   - Renders draggable table cards showing PK (`🔑`) and FK (`🔗`) indicators, SVG `1`–`∞` / `1`–`1` connector paths with referential-integrity badges (`CASCADE` / `RESTRICT`), double-click-to-open-table in a Document Tab, and `Reset Layout`. Strictly read-only (no `CREATE`/`ALTER`/`DROP` constraints).

## 4c. Read-Only MS Access Design Inspector & Live Data Health (`ui_shell/design_inspector/`, `FIND-079`)

To let business users verify schema/query correctness, understand validation failures, and spot data-quality anomalies **without** violating `ASM-05` (zero DDL, zero design edits, zero ad-hoc SQL execution), every migrated app mounts the shared read-only `ui_shell/design_inspector/` module onto its deployment-neutral `APIRouter` (`/apps/<domain>/<slug>/design/...`):

1. **Table Design View (`GET /design/tables/{table_slug}`):**
   - Mirrors MS Access's 2-pane **Table Design View** (top clickable Field Definitions Grid with PK/FK indicators, Access + Oracle/OceanBase types, Required/Validation badges, and Description; bottom Field Properties sheet with `General`, `Lookup`, `Table Rules & Indexes`, `Where Used`, and on-demand `Live Data Health` tabs).
2. **Query Design View (`GET /design/queries/{query_slug}`, optional `?view=sql`):**
   - Mirrors MS Access's 2-pane **Query Design View** (top Source Tables & Joins SVG diagram with directional `INNER` / `LEFT →` / `RIGHT ←` join arrows; bottom horizontal QBE `Design Grid`, side-by-side read-only `SQL View` comparing Active Oracle/OceanBase SQL vs. Original Legacy Access SQL + translation trap badges, and `Where Used` lineage).
3. **On-Demand Live Data Health Card (`GET /design/tables/{table_slug}/health`):**
   - Enabled by default (`features.live_data_health: true`, `live_health_min_role: "editor"`). Runs only when explicitly triggered by the user via HTMX; executes a bounded single-pass parameterized aggregate query (`max_health_scan_rows` cap, read-only session with `DBMS_RLS` active) reporting total/sampled rows, per-column NULL %, distinct counts, Min/Max outliers (masking columns listed in `hide_min_max_columns` as `[Protected]`), trailing-whitespace counts, Value-List drift, Orphan Foreign Keys, and deterministic `ValidationRule` violations.
4. **Per-Database Fail-Closed Configuration (Live Hot-Reload):**
   - Follows the exact same precedence model as `external_data`: factory defaults → compiled `ir_overrides.json` (`"design_inspector"`) → runtime `<app_dir>/design_inspector_config.json` → env var `DESIGN_INSPECTOR_CONFIG_PATH`. Accepts top-level or wrapped `{"design_inspector": {...}}` JSON.
   - **Canonical Schema & Defaults:**
     ```json
     {
       "enabled": true,
       "min_role": "viewer",
       "features": {
         "table_design": true,
         "query_design": true,
         "query_active_sql": true,
         "query_legacy_sql": true,
         "where_used": true,
         "live_data_health": true
       },
       "live_health_min_role": "editor",
       "max_health_scan_rows": 100000,
       "health_timeout_seconds": 5,
       "hide_tables": [],
       "hide_queries": [],
       "hide_min_max_columns": []
     }
     ```
   - **Dual Enforcement & Diagnostics:** Disabled features or unauthorized roles hide the `View ▾` / Navigation Pane design controls and return **`HTTP 403 Forbidden`** on `/design/*`. Inspect active resolved settings at `GET /apps/<domain>/<slug>/design/config`.

## 5. Golden Template Review Gate (Stage 4c)

In every application migration (`SKILL-04C`):
1. Implement the **MS Access-style Left Navigation Pane (`nav_registry.py`)** + **one simplest bound form + one Tabulator table data grid** first.
2. **STOP** and obtain human/App Platform review of the Golden Template (Navigation Pane 5-group explorer, startup form/`AutoExec` behavior, `FORM_CONTROL_PARITY.md` button/control parity against `legacy_exports/forms/*.form`, URL prefixing under `/apps/<domain>/<slug>/`, OIDC/RBAC dependency wiring, CSRF, `422`/`409` handling, `AUDIT_FIELD_LOG`, Pico CSS layout, and `TestClient` tests).
3. Only after approval, replicate the verified pattern across remaining tables, queries, forms, reports, and macros in the application.
