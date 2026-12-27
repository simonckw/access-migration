---
doc_id: TOOL-05
tier: 3
status: Proposed
owner: QA / Tooling Lead
supersedes: []
depends_on:
  - docs/00-governance/03-oss-license-and-security-policy.md
  - docs/03-component-specs/04-forms-datasheets-and-bulk-edits.md
  - docs/03-component-specs/05-reports-weasyprint-typst-and-excel.md
  - docs/03-component-specs/07-ui-design-system-and-style-contract.md
  - docs/04-factory-tooling/04-ci-cd-and-verification-gates.md
ai_load_trigger: Stages 4c, 4d & 5 (live side-by-side UI/report parity verification against original MS Access via windows-mcp)
ci_gate: Visual & behavioral parity audit against live MS Access instance (when windows-mcp is configured)
---

# TOOL-05 — Live MS Access UI & Report Parity Verification via `windows-mcp`

Static `msaccess-vcs-addin` text exports capture form/report structure accurately, but subtle runtime behaviors are far easier to verify—and defects far faster to catch—when the AI agent can inspect the **live original MS Access database** side-by-side with the **FastAPI + HTMX + Tabulator** re-implementation. Examples of defects caught immediately by live inspection include:
- Hidden or collapsed Split Form `Detail` sections (`FIND-031`),
- Unexpected modal vs. inline navigation flows or toolbar button actions,
- Missing date pickers, combo-box dropdown values, or conditional formatting (`FIND-034`),
- Tab order, default startup screens (`AutoExec` / `StartUpForm`), subform master-detail filtering, and
- Report grouping headers, sort order, totals, and print pagination.

This guide defines the standard **Windows Host (`windows-mcp`) + WSL2 Mirrored Networking + Antigravity MCP** setup and the mandatory agent verification protocol during re-implementation.

---

## 1. Workstation Prerequisites & Setup

> **Complete Windows Onboarding Guide:** For full end-to-end Windows setup—including installing the bundled MS Access Add-Ins (`msaccess_vcs_addin/Version_Control.accda` and `data_exporter/AccessMigrationDataExporter.accda`), Trust Center settings, WSL2 mirrored networking, and both Antigravity & OpenCode MCP configs—see [docs/04-factory-tooling/06-windows-workstation-setup.md](06-windows-workstation-setup.md) (`TOOL-06`).

### Step 1 — Enable WSL2 Mirrored Networking (Windows Host)

To let Antigravity (running inside WSL2) connect directly to `127.0.0.1:9000` on the Windows host—and let Windows desktop browsers reach the FastAPI dev server on `127.0.0.1:<port>`—enable **WSL2 mirrored networking** in `%USERPROFILE%\.wslconfig` on Windows:

```ini
[wsl2]
networkingMode=mirrored
```

Apply the setting by restarting WSL from Windows PowerShell:

```powershell
wsl --shutdown
```

### Step 2 — Run `windows-mcp` on the Windows Host

First ensure `opencv-python` is installed in the Windows Python environment hosting `windows-mcp` (required by `Screenshot` / `Snapshot(use_vision=True)`):

```powershell
pip install opencv-python
```

Then, in an **interactive Windows PowerShell / Terminal session** (where Microsoft Access desktop UI is visible), start `windows-mcp` bound strictly to loopback (`127.0.0.1`) over `streamable-http` with **`--no-control`** recommended when using interactive Antigravity approval prompts:

```powershell
python -m windows_mcp serve --transport streamable-http --host 127.0.0.1 --port 9000 --no-control
```

> **Why `--no-control` Matters (`FIND-050`):** By default (`--control`), `windows-mcp` locks Windows mouse/keyboard input under AI control until `ControlStatus(release=True)` is called. If Antigravity pauses for manual user approval on the next tool call while that lock is held, the user cannot click **Allow** in Antigravity without stopping `windows-mcp`. Starting with `--no-control` prevents this deadlock; when `--control` is left enabled, the agent **must** always call `ControlStatus(release=True)` before waiting on the user or ending a turn.

> **Security Guardrail:** Always bind to `127.0.0.1` (never `0.0.0.0`) so Windows UI automation is reachable **only** from the local workstation / mirrored WSL2 environment.

### Step 3 — Connect Antigravity to `windows-mcp`

Configure Antigravity's MCP settings to connect to the local `windows-mcp` `streamable-http` server (`http://127.0.0.1:9000/mcp`). Once connected, the agent has access to `windows-mcp` UI inspection and interaction tools (`App`, `DisplayInventory`, `Snapshot`, `Screenshot`, `Click`, `Type`, `Scroll`, `Shortcut`, `Wait`, etc.) directly inside any per-database migration workspace.

---

## 2. Agent Verification Protocol During Re-Implementation

### 0. Central Factory Pre-Flight Gate (`FIND-082` — Mandatory Before Live Side-by-Side)
Live side-by-side validation is for verifying **business-domain and MS Access visual parity**, **not** for discovering first-time Oracle dialect, HTMX, Tabulator, or CSS defects in shared factory code. Whenever any central `ui_shell/` or `scripts/compiler/` module is added or modified, it **must** pass `./scripts/run_factory_ci.sh --strict` first, verifying:
- **Kitchen-Sink Access Corpus E2E (`tests/test_fresh_scaffold_e2e.py`):** 4 related tables (`CLOB`, `TIMESTAMP`, `CURRENCY`, `BIT`), 4-table nested parenthesized `JOIN`s, `DefaultControl` `NotDefault`, rich-text memos, `ModernChart` + `DecimalPlaces = 0`, `tdmacros/`, and `nav-pane-groups.json`.
- **Live Oracle 23ai Free Runtime Integration (`tests/test_oracle_runtime_integration.py`):** `CrudEngine`, optimistic locking, `AUDIT_FIELD_LOG`, and `design_inspector` Live Data Health (including `CLOB`, trailing whitespace, and orphan FKs) against `ACCESS_FACTORY_CI_TEST`.
- **Headless Playwright DOM/CSS/HTMX/Tabulator Smoke Gate (`tests/test_browser_smoke.py`):** Zero `pageerror`/`console.error`/unexpected `HTTP >= 400`, zero `.mig-acc-readonly` overflow/scrollbars, HTMX re-click `.tabulator` retention (`FIND-035`), `422` inline error swap (`FIND-053`), `defaults` hook population, inline SVG charts, and live Design Inspector & Health clicks.

Whenever `windows-mcp` tools are available in a migration session (especially **Stage 4c — Forms & Datasheets**, **Stage 4d — Reports & PDFs**, and **Stage 5 — UAT**):

### 1. Develop a Structured, Component-Deduplicated Live Parity Validation Plan
Before launching ad-hoc browser or `windows-mcp` clicks, **author an explicit, structured Live Parity Validation Plan** (seeded in `MIGRATION_PLAN.md` Sec. 8 and finalized prior to live execution) covering **100% of distinct application functions** while **avoiding redundant checks across identical framework-generated components**:

- **Synthesize Framework + Database Knowledge:** Combine knowledge of the Migration Factory runtime (`ui_shell/` chrome, Ribbon, QAT, shared Tabulator grids, `record_navigation_bar`, deterministic `*_gen.py` form/report modes, HTMX partial swaps, CSRF/RBAC/optimistic locking) with database-specific artifacts (`APP_IR.json`, `FORM_CONTROL_PARITY.md`, `MIGRATION_PLAN.md`, `queries.py`, `domain_service.py`, `ir_overrides.json`, and `legacy_exports/`).
- **Deduplication Principle (Test Shared Mechanics Once; Test Unique Logic Exhaustively):**
  - Validate shared framework components **once** on representative objects (e.g., 1–2 representative table grids for `FIND-019` partial filtering, sorting, pagination, inline edit, and External Data Excel round-trip; 1 representative form per layout mode — single-record, hidden-detail split, continuous query-backed, tabbed master-detail — rather than repeating identical CRUD clicks across every generated table).
  - Enumerate and test **every distinct business workflow, custom action route, calculated query/UDF port, RBAC/privilege boundary, validation rule, Table Data Macro, and distinct banded report archetype** so zero functional behavior is skipped.
- **Recommended 8-Track Plan Structure:**
  1. **Track 1 — Shell, Chrome, Ribbon, QAT, Custom Navigation Pane & ERD:** Verify shared `SPEC-07` chrome, Document Tab Bar, QAT Zoom, External Data menu, and `/relationships` ERD once.
  2. **Track 2 — Startup Flow, Identity/Login & Persisted Preferences:** Verify `AutoExec` / `StartUpForm`, startup dialogs, login/role identity, invalid-submission `422` form preservation, and persisted settings.
  3. **Track 3 — Operational Table Datasheets:** Select 1–2 representative tables exercising rich-text memos, boolean checkboxes, lookups, `FIND-019` substring filtering, Excel download/upload, and schema edge cases (e.g., `FIND-068` empty-PK skips).
  4. **Track 4 — Saved Queries & Calculated Logic:** Probe representative Lane 1–4 queries — especially VBA-UDF-to-CTE ports, `TOP N` (`FETCH FIRST ... WITH TIES`), date-parameterized queries, and string concatenations — comparing exact computed values against live MS Access.
  5. **Track 5 — Distinct Form & Subform Archetypes (Read-Only):** Cover each distinct view mode plus every complex master-detail, tabbed (including VBA late-bound subforms), calculated-field, and unbound form; confirm zero blank columns, accurate record navigation counts, and row-to-detail navigation.
  6. **Track 6 — End-to-End Write Workflows, Validation, RBAC & Concurrency:** Execute every domain state-machine lifecycle (e.g., Create → Approve → Post → Close), privilege-gated action (`403` denied vs. `200` allowed), required-field/`ValidationRule` `422`, optimistic-locking `409 Conflict`, and admin/batch utilities — followed by clean Dev DB re-seeding (`load_access_data.py --truncate --disable-fks --verify`).
  7. **Track 7 — Banded Reports, Print Preview, Excel & PDF:** Probe every distinct report archetype (e.g., invoice/master-detail, alphabetical group, multi-level category catalog, date-ranged subtotals, `ModernChart` inline SVG, and `DecimalPlaces` rounding) across Web, Print Preview, `openpyxl`, and WeasyPrint/Typst PDF against live Access outputs.
  8. **Track 8 — External Data, Column Operations & Read-Only Design Inspector / Live Data Health (`FIND-032`/`043`/`079`):** Verify `Home` Ribbon `View ▾` switching, Table Design View + on-demand **Live Data Health** on a table containing `CLOB`/FK columns (confirming real non-null/distinct/Min/Max counts), Query Design View on a multi-table nested-`JOIN` query (confirming accurate join arrows/pills matching MS Access Design View), and External Data export/import gates.
- **Plan Review & Deliverable:** Present the concise plan (explicitly documenting **in-scope probes**, **deduplicated checks with rationale**, and **approved exclusions**) for user alignment before running write probes, and record final side-by-side results, remediated defects, and approved deviations in `app/domains/<domain>/<slug>/LIVE_ACCESS_PARITY.md`.

### 2. Ask the User to Open the Original MS Access Database
Before executing the live validation plan in Stage 4c, 4d, or 5, **explicitly prompt the user**:
> *"I have `windows-mcp` connected. Please open a **disposable copy** of the original MS Access database (`.accdb`/`.mdb`) in Microsoft Access on Windows so I can inspect the live original UI and execute our structured side-by-side parity plan against the FastAPI re-implementation."*

### 3. Follow Non-Destructive Safety Rules
- **Prefer a Disposable Copy:** Never test destructive edits or writes against a live/production `.accdb`/`.mdb` file. Treat the open Access window as **read-only reference** unless the user explicitly approves interactive write testing on a disposable copy.
- **Inspect Before Clicking & Always Release/Disconnect Control (`FIND-072`):** Call `DisplayInventory` / `Snapshot` (or `Screenshot`) first to confirm the Microsoft Access window is active and locate exact control coordinates before sending `Click`, `Type`, or `Shortcut` commands. Do not interact with unrelated Windows applications. When desktop control is enabled (`ControlStatus.enabled == true`), **always call `ControlStatus(release=True)`** immediately when desktop work for a task is finished and **before prompting the user for permission/input or ending a turn**, then switch focus back to the IDE/terminal. Disconnect/release `windows-mcp` after each side-by-side validation session; when resuming validation, **reconnect `windows-mcp`** first. If the user has disconnected `windows-mcp` from Windows (or tool calls become unresponsive/time out because the server is restarting), attempt to **reconnect/retry `windows-mcp`** before continuing; do not assume the desktop state is still active or leave control locked while waiting.
- **Zero Credential / PII Leakage (`GOV-003`):** Never type production passwords or commit raw screenshots containing sensitive production PII into Git repositories.

### 4. Execute Side-by-Side Parity Probes (Live MS Access vs. Live FastAPI Web App)

Run the FastAPI dev server (`./scripts-ref/run_dev_server.sh`) and execute the approved 7-track plan comparing both applications against the checklist below:

| Area | Verify in Original MS Access (`windows-mcp`) | Verify in FastAPI Re-Implementation (Browser) |
| :--- | :--- | :--- |
| **Startup & Navigation** | Which form/dialog opens on launch (`AutoExec` / `StartUpForm`); Navigation Pane groups and object list | `GET /apps/<domain>/<slug>/` redirect/startup view; Left Navigation Pane sections and RBAC visibility |
| **Forms & Split Forms** | Default view (Single Form, visible-detail Split Form, hidden-detail Split Form `FIND-031`, Datasheet), tab pages, field grouping (`FIND-030`), required fields, dropdown options, date pickers (`FIND-034`) | Matching layout, tab switching (`MigShell.activateTab`), type-aware inputs, zero broken HTMX re-click swaps (`FIND-035`) |
| **Subforms & Master-Detail** | Master-detail linked subform columns, filtering on parent PK, inline row display | Embedded HTMX subform (`?embedded=1&filter_field=...&filter_value=...`) showing identical linked rows |
| **Buttons, Macros & Actions** | Click/double-click navigation (e.g., list row → detail form), `Save and New`, `Close`, `Print`, `E-mail`, map/vCard actions, and retired items (`ASM-01`/`ASM-05`) | Every non-retired button wired in-place per `FORM_CONTROL_PARITY.md`; zero dead placeholder toasts; non-destructive action banners (`FIND-069`) |
| **Queries & Filtering** | Displayed columns, calculated values (`File As`, `Contact Name`, VBA UDF outputs, etc.), active vs. retired row filtering, sort order | `/queries/<slug>` and Tabulator `headerFilter` substring search (`FIND-019`) produce exact matching columns and computed values |
| **Write Lifecycles & Security** | Required fields, `ValidationRule` checks, privilege gates, and multi-step business workflows | Full state-machine transitions, `403` RBAC denials, `422` inline validation preserving inputs, `409` optimistic locking, followed by clean DB re-seed |
| **Reports & Print Preview** | Open each representative Access report in Report View / Print Preview; check group break headers, sort order, subtotals/grand totals, and landscape/portrait fit | `/reports/<slug>`, `/print`, `/pdf` (WeasyPrint/Typst), and **External Data** exports (`FIND-032`/`FIND-033`) match grouping, totals, and layout with zero `None`/`NaN`/`(Unspecified)` |

### 5. Diagnose Upstream Root Cause, Ask Permission & Feed Reusable Fixes Upstream (`GOV-001` / `FIND-052`)
1. For every visual, behavioral, or layout discrepancy discovered during side-by-side verification (or reported by users), **check upstream first before applying a one-off local patch**:
   - Inspect `legacy_exports/` (`TOOL-01` Sec. 5) to verify whether `msaccess-vcs-addin` already exported relevant metadata/files that are not being consumed yet.
   - Inspect `scripts/analyze_access_export.py`, `scripts/parse_access_ir.py`, `scripts/generate_from_ir.py`, `ui_shell/`, and central playbooks/specs for deterministic bugs or missing capabilities.
2. When the root cause is reusable across future databases, explain the diagnosis and **ask the user for permission to fix it in the central repo (`access-migration-docs`)**, then regenerate the app via `python3 scripts-ref/regenerate_app.py`. Only keep fixes local under `# === CUSTOM_EXTENSIONS ===` when the gap is strictly app-specific or the user declines an upstream change.
3. Add automated regression assertions to `tests/test_ui_routes.py`, `tests/test_queries.py`, or `tests/test_pdf_reports.py`, record outcomes in `app/domains/<domain>/<slug>/LIVE_ACCESS_PARITY.md`, and re-run `./scripts-ref/run_ci_gates.sh .`.
4. Log every reusable factory-level discovery in `docs/06-operations-and-templates/03-findings-and-errata-log.md` (`OPS-03`).

---

## 3. Graceful Fallback When `windows-mcp` Is Not Connected

If `windows-mcp` is unavailable (e.g., headless Linux CI runner, non-Windows developer workstation, or user opts out):
- Continue verification using static `legacy_exports/` + `FORM_CONTROL_PARITY.md` + automated browser testing against the FastAPI dev server.
- Note in the Stage 4c/4d checkpoint summary that live MS Access side-by-side comparison via `windows-mcp` was not run so the reviewer can perform manual visual spot-checks during Golden Template review or Stage 5 UAT.
