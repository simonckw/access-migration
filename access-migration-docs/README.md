# MS Access Migration Factory — Quick Usage Guide

Central documentation, governance, AI stage playbooks (`SKILL.md`), and reusable automation scripts for migrating Microsoft Access databases onto **FastAPI + HTMX + Tabulator + Pico CSS**, **OceanBase Enterprise HTAP (Oracle Wire-Protocol Mode)** *(developed/tested locally on Oracle AI Database Free Docker via `python-oracledb` Thin Mode)*, **Valkey + Celery**, **WeasyPrint + Typst + `openpyxl`**, and **Corporate S3**.

---

## Workspace Layout

Each MS Access database lives in its own self-contained project directory beside this central documentation repository:

```text
~/access-migration/
├── init-db-project.sh              # Per-database workspace initializer (runnable from any directory)
├── access-migration-docs/          # Single source of truth (this repo: docs, rules, skills, scripts, add-ins)
│   ├── msaccess_vcs_addin/         # Bundled Version_Control.accda (msaccess-vcs-addin v5.1 source exporter)
│   └── data_exporter/              # Bundled AccessMigrationDataExporter.accda (local-table CSV data exporter)
└── <database_name>/                # Per-database re-implementation workspace (created by init-db-project.sh)
    ├── AGENTS.md                   # Harness-agnostic workspace rules (symlinked as CLAUDE.md & GEMINI.md)
    ├── FACTORY_AGENTS.md           # Symlink -> ../access-migration-docs/AGENTS.md
    ├── opencode.json               # OpenCode instructions + read-only legacy_exports/.env guardrails
    ├── .agents/
    │   ├── plugins.json            # Antigravity plugin link
    │   └── skills/                 # Symlink -> all 8 SKILL.md playbooks (Antigravity, OpenCode, DeepSeek Harness)
    ├── docs-ref/                   # Symlink -> ../access-migration-docs/docs
    ├── scripts-ref/                # Symlink -> ../access-migration-docs/scripts
    ├── ui-shell-ref/               # Symlink -> ../access-migration-docs/ui_shell (SPEC-07 shared UI theme & templates)
    ├── legacy_exports/             # Scrubbed, read-only msaccess-vcs-addin v5.1 source export
    ├── app/domains/<domain>/<database_name>/
    └── tests/
```

---

## One-Time Windows Workstation Setup (Required Before First Migration)

Complete step-by-step instructions live in **[docs/04-factory-tooling/06-windows-workstation-setup.md](docs/04-factory-tooling/06-windows-workstation-setup.md)** (`TOOL-06`). At a glance:

1. **Install Bundled `msaccess_vcs_addin/Version_Control.accda`:** Copy to a local Windows folder (e.g., `C:\access-migration-tools\`), unblock, and double-click to install the **Version Control** Ribbon add-in (exports `.accdb`/`.mdb` objects into `legacy_exports/`).
2. **Install Bundled `data_exporter/AccessMigrationDataExporter.accda`:** Copy to `C:\access-migration-tools\`, unblock, and double-click → click **Yes** to install **Database Tools → Add-ins → Export Data for Migration (CSV)** (zero Admin / zero PowerShell; exports local tables only for `load_access_data.py`).
3. **Enable WSL2 Mirrored Networking:** Add `[wsl2]` → `networkingMode=mirrored` in `%USERPROFILE%\.wslconfig` and run `wsl --shutdown`.
4. **Enable AI Live MS Access Verification (`windows-mcp`):** In Windows Python, run `pip install windows-mcp opencv-python`, start `python -m windows_mcp serve --transport streamable-http --host 127.0.0.1 --port 9000 --no-control`, and connect Antigravity / OpenCode to `http://127.0.0.1:9000/mcp`.

---

## Single-Database Migration — End-to-End Quick Usage

> **Zero-Question Start:** Just name the folder (`~/access-migration/<database_name>/`) and place the scrubbed **`msaccess-vcs-addin` v5.1** export in `legacy_exports/` *(or note if it is compiled `.accde`/`.mde`, Access 97 `.mdb`, or `.mdw`-locked)*.
> - **Auto-inferred / Defaulted (coding agent will NOT ask):** `db_slug` is inferred from the folder name, `domain` defaults to `general_services`, and owner SAM, AD groups, PII/`column_masking`/`DBMS_RLS`, OceanBase tenant, Corporate S3 prefix, and criticality tier defer cleanly until Stage 5 cutover (`ASM-06`).
> - **Auto-detected in Stage 2 (only asked if present):** split Access backends, external ODBC linked tables, `Attachment`/`OLE` columns (`ASM-01`), unused objects, and SQL/VBA traps. At Stage 3, choose real data ETL (`load_access_data.py`) or synthetic dev seed data.

### Step 1 — Initialize the Per-Database Workspace (WSL2 / Linux)

```bash
~/access-migration/init-db-project.sh \
  <database_name> [domain] [oceanbase_tenant] [owner_sam] [archetype] [tier]

# Example (only <database_name> is required; domain defaults to general_services):
~/access-migration/init-db-project.sh invoice_tracker
```

Optional `[domain]` values (default `general_services`, assignable later when grouping deployments): `finance`, `supply_chain`, `hr`, `compliance`, `operations`, `sales`, `rnd`, `general_services`.

### Step 2 — Export MS Access Source Definitions (Windows Host)

Use the bundled **`msaccess_vcs_addin/Version_Control.accda`** (`TOOL-06` Step 2) either interactively (**Version Control → Export Source** on a disposable local copy) or headlessly via the PowerShell runner (bypasses `AutoExec` and deletes raw `.env` files):

```powershell
.\scripts\windows\export_access_vcs.ps1 `
  -SourceDb "C:\staging\<Database>.accdb" `
  -OutputDir "C:\raw_exports\<database_name>" `
  -TimeoutSeconds 300
```

### Step 3 — Scrub Secrets & Run Static Triage (WSL2 / Linux)

```bash
cd ~/access-migration/<database_name>

# Scrub credentials into legacy_exports/ and verify CI Gate #1
python3 scripts-ref/scrub_legacy_secrets.py --scrub /mnt/c/raw_exports/<database_name> --out legacy_exports/
python3 scripts-ref/scrub_legacy_secrets.py --check legacy_exports/

# Run static analysis (object counts, SQL/VBA traps, ASM-01 attachment check, archetype recommendation)
python3 scripts-ref/analyze_access_export.py legacy_exports/ --json-out /tmp/<database_name>_analysis.json
```

### Step 4 — Start Persistent Local Oracle Dev + Valkey Containers (WSL2 / Linux)

Idempotent — starts or reuses persistent `oracle-free` (`FREEPDB1`, `:1521`) and `valkey-dev` (`:6379`) and provisions `ACCESS_<SLUG>`:

```bash
./scripts-ref/setup_dev_oracle.sh --schema ACCESS_<SLUG>
```

*(Default local dev credentials: admin `DevAdmin123`, app user `DevUser` / `DevUser123`, schema owner `ACCESS_<SLUG>` / `DevUser123`.)*

### Step 5 — Run Deterministic Compiler (`regenerate_app.py`), Then AI Stages 2 → 4d

Generate `APP_IR.json` (v3.1), `SCHEMA_MAPPING.json`, `ir_overrides.json`, SQLAlchemy models, Alembic migration, Pydantic schemas, `nav_registry.py`, remote Tabulator grids (`ui_shell/` `SPEC-07` + `FIND-019`), bound forms, saved-query viewers, banded `report_service_gen.py` + `factory-print.css` templates, `UI_MACRO_NOTES.md`, typed `vba_stubs_gen.py`, CRUD/Excel endpoints, and contract tests deterministically (safe to re-run anytime without clobbering custom extensions):

```bash
cd ~/access-migration/<database_name>
python3 scripts-ref/regenerate_app.py
```

Then open `~/access-migration/<database_name>` in **Antigravity**, **OpenCode**, or **DeepSeek Harness (`dsh`)** to complete only the remaining `# AI-TODO` items:

1. **Stage 2 (`stage-2-export-and-inventory`):** Finalize `MIGRATION_PLAN.md` and `migration_manifest.json` (dev auth/PII may remain deferred via `ASM-06` until Stage 5).
2. **Stage 3 (`stage-3-schema-etl-and-rls`):** Generate `SCHEMA_MAPPING.json`, SQLAlchemy 2.0 `models.py`, Alembic migrations (`alembic upgrade head`), data ETL (Step 6 below), and `ob_policy_<slug>.sql`.
3. **Stage 4a (`stage-4a-queries-and-htap-routing`):** Pre-transpile Access SQL via `scripts-ref/transpile_access_sql.py`, resolve the 8 Oracle/OceanBase traps, and pass `pytest tests/test_queries.py`.
4. **Stage 4b (`stage-4b-vba-and-python-services`):** Port VBA/data macros to typed Python services and document UI macros in `UI_MACRO_NOTES.md`.
5. **Stage 4c (`stage-4c-forms-and-datasheets`):** Build the MS Access-style Navigation Pane + simplest bound form & Tabulator grid first (**Golden Template review stop**), then build remaining objects.
6. **Stage 4d (`stage-4d-reports-pdf-and-exports`):** Implement IT-authored web/Excel reports and WeasyPrint/Typst Celery PDF reports.

*(If Stage 2 detects compiled `.accde`/`.mde` missing source, `.mdw` security, Access 97, or local hardware/COM dependencies, invoke `exception-archetype-4` first.)*

### Step 6 — Migrate Table Data After Tables Are Created (Oracle Dev or OceanBase Prod)

**Option A — Bundled MS Access Data Exporter Add-In (`data_exporter/AccessMigrationDataExporter.accda`, Zero-PowerShell / Zero-Admin — Recommended):**
1. Open the target `.accdb` (or backend `_be.accdb` for split DBs) in MS Access → click **Database Tools → Add-ins → Export Data for Migration (CSV)** (`TOOL-06` Step 3).
2. Copy the exported `*.csv` files into `./data_csv/` inside your workspace, then load, resync `GENERATED BY DEFAULT AS IDENTITY` sequences, and run CI Gate #4 parity checks in one command:
```bash
cd ~/access-migration/<database_name>
.venv/bin/python load_access_data.py --truncate --verify
```

**Option B — Native Windows PowerShell DAO/ACE Extract (Headless Runner):**
```powershell
.\scripts\windows\export_access_data.ps1 `
  -SourceDb "C:\staging\<Database>.accdb" `
  -OutputDir "C:\staging\<database_name>_csv" `
  -MappingJson "app\domains\<domain>\<database_name>\SCHEMA_MAPPING.json"
```
Then load into `./data_csv/` or pass `--source-dir /mnt/c/staging/<database_name>_csv --dsn "oracle+oracledb://ACCESS_<SLUG>:DevUser123@127.0.0.1:1521/?service_name=FREEPDB1"`.

**Option C — Linux / WSL2 Quick Dev Path (No Windows Step, Requires `mdbtools`):**
```bash
python3 scripts-ref/load_access_data.py \
  --mapping app/domains/<domain>/<database_name>/SCHEMA_MAPPING.json \
  --accdb /mnt/c/staging/<Database>.accdb \
  --dsn "$DATABASE_URL" \
  --truncate --verify
```

Useful flags on `load_access_data.py`:
- `--dry-run`: Validate CSV types and transforms offline without connecting to a database.
- `--disable-fks`: Disable/re-validate FKs during load (auto-enabled on cyclic or self-referential FKs).
- `--emit-obloader-dir <dir>`: Emit pre-transformed target CSVs for **OceanBase `OBLOADER --direct`** (rare 1M+ row tables).

### Step 7 — Run the Local Dev Server

Auto-discovers `<domain>`/`<database_name>`/`ACCESS_<SLUG>` from `migration_manifest.json`, ensures Docker DB/Valkey + `alembic upgrade head`, enables dev-only `AUTH_MODE=dev_bypass` (`ASM-06`), and binds `uvicorn` to `0.0.0.0:8000` (WSL2-friendly):

```bash
cd ~/access-migration/<database_name>
./scripts-ref/run_dev_server.sh
```

### Step 7a — Optional: Live Side-by-Side Verification Against Original MS Access (`windows-mcp`)

To let Antigravity / OpenCode inspect and compare the **live original MS Access UI & Print Previews** directly against the FastAPI web re-implementation during Stages 4c, 4d, and 5 (`TOOL-05` & `TOOL-06` Step 5):

1. Enable **WSL2 mirrored networking** in `%USERPROFILE%\.wslconfig` on Windows (`[wsl2]` → `networkingMode=mirrored`, then run `wsl --shutdown`).
2. Install `windows-mcp` + `opencv-python` in Windows Python (`pip install windows-mcp opencv-python`) and start `windows-mcp` bound strictly to loopback with `--no-control`:
   ```powershell
   python -m windows_mcp serve --transport streamable-http --host 127.0.0.1 --port 9000 --no-control
   ```
3. Configure Antigravity / OpenCode to connect to `http://127.0.0.1:9000/mcp` and open a **disposable copy** of the original `.accdb`/`.mdb` in Microsoft Access when prompted by the agent. See [docs/04-factory-tooling/05-live-access-ui-parity-windows-mcp.md](docs/04-factory-tooling/05-live-access-ui-parity-windows-mcp.md) and [docs/04-factory-tooling/06-windows-workstation-setup.md](docs/04-factory-tooling/06-windows-workstation-setup.md).

### Step 7b — Optional: Configuring External Data Functions Per Database (`SPEC-04` Sec. 4a)

Every migrated app includes the shared **External Data** Ribbon tab (`ui_shell/external_data/`) with 13 non-design functions (Import: Excel/CSV/XML/HTML; Export: Excel/CSV/PDF/XML/Word/HTML/Email; Saved Imports & Saved Exports stored in local folders with zero DB tables). Core functions (`import_excel`, `import_csv`, `export_excel`, `export_csv`, `export_pdf`, `saved_imports`, `saved_exports`) default **ON**; specialized formats (`import_xml`, `import_html`, `export_xml`, `export_word`, `export_html`, `export_email`) default **OFF** (fail-closed `HTTP 403`).

- **Compile-time defaults:** Edit `"external_data"` in `app/domains/<domain>/<slug>/ir_overrides.json` and run `python3 scripts-ref/regenerate_app.py`.
- **Runtime toggle (no regeneration or restart required):** Create or edit `app/domains/<domain>/<slug>/external_data_config.json` (or point env var `EXTERNAL_DATA_CONFIG_PATH` to a mounted JSON file) — changes take effect on the next request:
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
      "export_excel": true,
      "export_csv": true,
      "export_pdf": true,
      "export_xml": true,
      "export_word": false,
      "saved_imports": true,
      "saved_exports": true
    },
    "import_allowed_tables": ["*"],
    "export_allowed_objects": ["*"]
  }
  ```
- **Verify active flags & env overrides:** Set `EXTERNAL_DATA_SPEC_DIR` to relocate local saved-spec folders to a persistent volume, and check `GET /apps/<domain>/<slug>/external-data/config` to inspect the live resolved configuration. Full schema and precedence rules are in [SPEC-04 Sec. 4a](docs/03-component-specs/04-forms-datasheets-and-bulk-edits.md).

### Step 7c — Optional: Configuring Read-Only Design Inspector & Live Data Health (`SPEC-04` Sec. 4c)

Every migrated app mounts the shared read-only **Design Inspector** (`ui_shell/design_inspector/`) accessible from the `Home` Ribbon **`View ▾`** switcher (`Datasheet View` ⇄ `Design View (Read-Only)` ⇄ `SQL View`) and Navigation Pane hover icons—including Table Design (2-pane Field Grid + General/Lookup/Indexes/Where-Used + on-demand **Live Data Health** enabled by default for `editor`+) and Query Design (Tables & Joins SVG diagram + horizontal QBE Grid + side-by-side Active vs. Legacy SQL).

- **Compile-time or zero-regeneration runtime toggle:** Edit `"design_inspector"` in `ir_overrides.json` or drop `app/domains/<domain>/<slug>/design_inspector_config.json` (or set `DESIGN_INSPECTOR_CONFIG_PATH`) to toggle `enabled`, `min_role`, `features.{table_design, query_design, query_active_sql, query_legacy_sql, where_used, live_data_health}`, `live_health_min_role`, `max_health_scan_rows`, `hide_tables`, `hide_queries`, or PII `hide_min_max_columns`. Inspect live settings at `GET /apps/<domain>/<slug>/design/config`.

### Step 8 — Run All 5 Factory CI Gates & Production Cutover Check (Stage 5)

```bash
cd ~/access-migration/<database_name>

# Run all 5 blocking factory CI gates (dev/test mode)
./scripts-ref/run_ci_gates.sh .

# Before Stage 5 production cutover: enforce real owner, AD groups, PII/DBMS_RLS review (ASM-06)
python3 scripts-ref/export_manifests.py --root . --validate-only --prod
```

---

## Portfolio Effort Projection (Multi-Database Estate)

When projecting total effort across a folder tree of MS Access files (`<InputRoot>\<department>\*.accdb|*.mdb`):

```powershell
# 1. Batch-export on Windows Runner
.\scripts\windows\batch_export_access_vcs.ps1 -InputRoot "D:\AccessEstate" -OutputRoot "C:\raw_exports"
```
```bash
# 2. Scrub secrets, then generate CSV / JSON / Markdown effort forecast
python3 ~/access-migration/access-migration-docs/scripts/estimate_portfolio_effort.py \
  ~/access-migration \
  --out-dir /tmp/portfolio_forecast \
  --weights ~/access-migration/access-migration-docs/scripts/effort_weights.json
```

---

## Multi-Harness Compatibility (Antigravity, OpenCode & DeepSeek Harness)

Every workspace initialized with `~/access-migration/init-db-project.sh` works across all three harnesses with zero doc duplication:

| Harness | Rules Auto-Loaded | Skills Auto-Discovered | Safety Guardrails |
| :--- | :--- | :--- | :--- |
| **Antigravity** | `.agents/plugins.json` + `AGENTS.md` | `.agents/plugins/.../skills/` & `.agents/skills/` | `AGENTS.md` + CI gates |
| **OpenCode** | `opencode.json` (`AGENTS.md` + `FACTORY_AGENTS.md`) | `.agents/skills/` (all 8 `SKILL.md` playbooks) | `opencode.json` edit deny on `legacy_exports/**` & `.env*` |
| **DeepSeek Harness (`dsh`)** | `AGENTS.md` (directs reading `FACTORY_AGENTS.md`) | `.agents/skills/` (all 8 `SKILL.md` playbooks) | `AGENTS.md` + CI gates |

---

## Key Documentation Entry Points

- **Control Plane:** [AGENTS.md](AGENTS.md)
- **Doc Index & Ripple Map:** [docs/00-governance/00-doc-index-and-ripple-map.md](docs/00-governance/00-doc-index-and-ripple-map.md)
- **Program Assumptions (`ASM-01`–`ASM-06`):** [docs/00-governance/04-program-assumptions-register.md](docs/00-governance/04-program-assumptions-register.md)
- **Tables, Types & ETL Contract (`SPEC-01`):** [docs/03-component-specs/01-tables-types-collations-and-etl.md](docs/03-component-specs/01-tables-types-collations-and-etl.md)
- **Forms, Navigation Pane & Tabulator (`SPEC-04`):** [docs/03-component-specs/04-forms-datasheets-and-bulk-edits.md](docs/03-component-specs/04-forms-datasheets-and-bulk-edits.md)
- **Enterprise UI Design System (`SPEC-07`):** [docs/03-component-specs/07-ui-design-system-and-style-contract.md](docs/03-component-specs/07-ui-design-system-and-style-contract.md) & [ui_shell/](ui_shell/)
- **Live MS Access Parity via `windows-mcp` (`TOOL-05`):** [docs/04-factory-tooling/05-live-access-ui-parity-windows-mcp.md](docs/04-factory-tooling/05-live-access-ui-parity-windows-mcp.md)
- **Complete Windows Workstation Setup (`TOOL-06`):** [docs/04-factory-tooling/06-windows-workstation-setup.md](docs/04-factory-tooling/06-windows-workstation-setup.md) *(bundled `msaccess_vcs_addin/Version_Control.accda`, `data_exporter/AccessMigrationDataExporter.accda`, WSL2 mirrored networking & `windows-mcp`)*
- **Findings & Errata Ledger (`OPS-03`):** [docs/06-operations-and-templates/03-findings-and-errata-log.md](docs/06-operations-and-templates/03-findings-and-errata-log.md)
- **Central Factory CI Suite (`FIND-080` / `FIND-082`):** `./scripts/run_factory_ci.sh [--strict]` *(validates docs frontmatter, `ruff` + `mypy` across `ui_shell/` & `scripts/compiler/`, Kitchen-Sink Access corpus E2E, live Oracle 23ai Free runtime integration, and headless Playwright DOM/CSS/HTMX/Tabulator smoke tests under `tests/`)*
