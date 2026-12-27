# MS Access Migration Factory

An AI-assisted, deterministic compiler and governance factory for re-implementing legacy **Microsoft Access** databases as modern web applications on **FastAPI + HTMX + Tabulator + Pico CSS**, **OceanBase Enterprise HTAP (Oracle Wire-Protocol Mode)** *(developed/tested locally against Oracle AI Database Free Docker via `python-oracledb` Thin Mode)*, **Valkey + Celery**, **WeasyPrint + `openpyxl`**, and **Corporate S3**.

This repository combines the **central factory toolkit & playbooks** with **two complete end-to-end reference migrations** of Microsoft's *Northwind Traders Starter Edition 2.5* (one built with **Antigravity** and one with **OpenCode**) so teams and contributors can inspect, compare, run, and extend the entire pipeline out of the box.

---

## Before vs. After Showcase (Northwind Traders Starter Edition 2.5)

Every screenshot below was captured live side-by-side from **Microsoft Access (Windows)** and the **migrated FastAPI + HTMX + Tabulator web application** (`northwind_starter_antigravity/`) backed by live **Oracle 23ai Free** (`9` tables / `234` rows, 100% data parity). *(Click any image to view full resolution.)*

### 1. Main Menu Dashboard, Custom Navigation Pane & Embedded Subform (`frmMainMenu`)

Preserves the custom `Northwind Traders 2.5` Navigation Pane, Access-style Ribbon & Document Tabs, live Oracle KPI tiles (`Open: 36`, `All: 8, with Open Orders: 6`, `Count: 11`, `Count: 43, Sold this week: 8`), and interactive `sfrmMainMenu_OrderList` continuous grid (`Open Orders` / `Recent Orders` / `My Orders` filter, `Count: 36`, `Sum: $45,200.31`).

| Before — Legacy MS Access Desktop | After — Migrated FastAPI + HTMX + Tabulator |
| :---: | :---: |
| ![MS Access Main Menu](assets/screenshots/01-main-menu-before.png) | ![FastAPI Main Menu](assets/screenshots/01-main-menu-after.png) |

### 2. Master-Detail Bound Form, Workflow Actions & Calculated Line Items (`frmOrderDetails`)

Preserves the multi-step Order Lifecycle workflow (`Create Invoice` → `Ship Order` → `Receive Payment` → `Close Order` with RBAC/CSRF & delete guards), dual embedded subforms (`Order Line Items` with product lookups, live calculated `Price = Quantity * Unit Price`, and `Total Price: $858.65`, alongside the 4-mode `Recent Orders` switcher), and `BeforeChange` audit footer.

| Before — Legacy MS Access Desktop | After — Migrated FastAPI + HTMX + Tabulator |
| :---: | :---: |
| ![MS Access Order Details](assets/screenshots/02-order-details-before.png) | ![FastAPI Order Details](assets/screenshots/02-order-details-after.png) |

### 3. Rich-Text Memo Formatting & Related-Orders Subform (`frmProductDetail`)

Preserves MS Access HTML rich-text memo styling (`Adds zingy new taste...`) inside an editable WYSIWYG control alongside the filtered `Orders for Cajun Seasoning` continuous subform (`6` matching orders) and record navigation bar.

| Before — Legacy MS Access Desktop | After — Migrated FastAPI + HTMX + Tabulator |
| :---: | :---: |
| ![MS Access Product Details](assets/screenshots/03-product-detail-before.png) | ![FastAPI Product Details](assets/screenshots/03-product-detail-after.png) |

### 4. Banded Group Report, Embedded Chart, Subtotals & PDF / Excel Export (`rptSalesByEmployee`)

Preserves the steel-blue report header banner & logo, title & dynamic date criteria (`Order Dates between 2026-09-18 and 2026-12-18`), the MS Access `ModernChart` pie chart (`Total Sales in Report`, rendered as a zero-dependency print-safe inline SVG), grouped monthly bands (`Nov-2026` / `Dec-2026`), whole-dollar `DecimalPlaces = 0` currency formatting, `Sum` subtotals (`$6,996` and `$39,237`), and `Grand Total` (`$46,233`), with one-click **WeasyPrint PDF**, **Print View**, and **`openpyxl` Excel** export.

| Before — Legacy MS Access Print Preview | After — Migrated FastAPI Banded Report & PDF |
| :---: | :---: |
| ![MS Access Monthly Sales By Employee](assets/screenshots/04-report-sales-before.png) | ![FastAPI Monthly Sales By Employee](assets/screenshots/04-report-sales-after.png) |

---

## Why This Approach Works: Maximizing AI Effectiveness on Legacy Migrations

Purely manual rewrites are too slow for portfolios of 200+ MS Access databases, while unconstrained "vibe-coding" with AI drifts on schema fidelity, drops subtle Access SQL/VBA edge cases, and repeats the same mistakes on every database. This factory combines **four mutually reinforcing principles** to use AI where it creates the highest leverage while keeping everything else deterministic, testable, and compounding:

```mermaid
flowchart LR
    A["1. Scrubbed Access Export (msaccess-vcs-addin v5.1)"] --> B["2. Deterministic Compiler (parse_access_ir + generate_from_ir)"]
    B --> C["3. Focused AI Porting (SQL traps, VBA, ir_overrides.json)"]
    C --> D["4. Live Side-by-Side Parity (windows-mcp vs. FastAPI Browser)"]
    D -->|"Parity Gap / Bug Found"| E["5. Fix Harness Upstream (access-migration-docs + OPS-03)"]
    E -->|"Re-run regenerate_app.py"| B
    D -->|"All 7 Tracks + CI Gates Pass"| F["Production-Ready Web App"]
```

### 1. Deterministic Compiler First — AI Only Where Judgment Matters
- **Zero wasted tokens on boilerplate:** `scripts-ref/regenerate_app.py` deterministically parses scrubbed `msaccess-vcs-addin` text exports into `APP_IR.json` + `SCHEMA_MAPPING.json` and generates **100% of repetitive scaffolding** (in Northwind: **107 files** — Oracle/OceanBase SQLAlchemy models, Pydantic schemas, Alembic DDL, CRUD services, Navigation Pane registry, Access-canvas HTML/Tabulator forms, WeasyPrint/Excel report renderers, and baseline tests).
- **Strict generated vs. custom boundary:** AI agents are prohibited from hand-editing `*_gen.py` files (`AGENTS.md` Rule #8). All AI-authored code lives strictly below `# === CUSTOM_EXTENSIONS ===` in facade/service files (`queries.py`, `services/domain_service.py`, `services/report_service.py`, `router.py`) or declaratively in `ir_overrides.json`.
- **High-leverage AI surface:** Instead of rewriting thousands of lines of CRUD and layout HTML, the AI focuses exclusively on the hard semantic translation work compilers cannot safely guess: Access SQL dialect traps (e.g., `IIf`, `Nz`, `TOP N WITH TIES`, Oracle CLOB `GROUP BY`, Sunday-start `Format(d, "ww")`), VBA & table data-macro business rules (`BeforeChange` audit hooks, order-lifecycle guards), parameterized reports, and domain tests.

### 2. Automated Live Side-by-Side Validation (`TOOL-05`)
- **Ground-truth verification against real MS Access:** Passing unit tests is not enough—legacy Access apps hide behavior in macros, control expressions, default filters, and formatting quirks. Using [`windows-mcp`](access-migration-docs/docs/04-factory-tooling/05-live-access-ui-parity-windows-mcp.md) on Windows alongside a live browser session against the FastAPI + Oracle/OceanBase app, the agent executes a **component-deduplicated 7-Track Live Parity Validation Plan** (`Shell & Chrome`, `Startup & Identity`, `Table Datasheets`, `Saved Queries`, `Forms & Subforms`, `Write Workflows & Security`, `Banded Reports & PDF`) and records evidence in `LIVE_ACCESS_PARITY.md`.
- **Real discrepancies caught only by live comparison:** On Northwind, side-by-side comparison immediately caught Oracle `'WW'` vs. MS Access Sunday-start calendar weeks (`Sold this week: 21 → 8`), `sfrmMainMenu_OrderList` default `Open Orders` filtering (`38 → 36`), blank `Order Status` on `frmOrderDetails`, and blank employee names caused by table-qualified report `ControlSource` (`Employees.FullNameFNLN`).

### 3. Self-Improving Harness: "Fix the Factory, Not Just the App" (`GOV-001`)
- **Upstream Root-Cause Rule (`AGENTS.md` Rule #10):** Whenever live parity validation or a user reports a missing feature or defect, the AI agent is explicitly instructed **not** to bury a one-off local patch inside the current app. Instead, it must:
  1. Check `legacy_exports/` for unused `msaccess-vcs-addin` metadata already available in the export.
  2. Diagnose whether the deterministic compiler (`parse_access_ir.py` / `generate_from_ir.py`), shared `ui_shell/`, or stage `SKILL.md` playbooks have a reusable gap.
  3. Ask permission to fix the root cause **upstream in `access-migration-docs/`**, log the finding in the central errata ledger ([`docs/06-operations-and-templates/03-findings-and-errata-log.md`](access-migration-docs/docs/06-operations-and-templates/03-findings-and-errata-log.md)), and re-run `regenerate_app.py` to prove the fix works deterministically.
- **Compounding returns across migrations:** **79 field-discovered findings (`FIND-001`–`FIND-079`)** have already been promoted into the central compiler, UI shell, and specs—including `ModernChart` inline SVG report charts, report header banners & `DecimalPlaces` rounding, table-qualified report fields, continuous-grid calculated columns (`Price = [txtQuantity]*[txtUnitPrice]`), editable WYSIWYG rich-text memo rendering, automatic `query_params` forwarding on generated reports, configurable External Data Import/Export/Saved Tasks (`ui_shell/external_data/`), and the Read-Only MS Access Table/Query Design Inspector + Live Data Health card (`ui_shell/design_inspector/`). Every database migrated permanently upgrades the harness for every database that follows.

### 4. Harness-Agnostic Multi-Agent Design & Blocking CI Gates
- **Works across AI coding agents:** Governance rules (`AGENTS.md`, symlinked as `CLAUDE.md` and `GEMINI.md`), stage `SKILL.md` playbooks (`.agents/skills/`), and workspace configs (`.agents/plugins.json`, `opencode.json`) are shared across harnesses—demonstrated side-by-side by [`northwind_starter_antigravity/`](northwind_starter_antigravity/) and [`northwind_starter_opencode/`](northwind_starter_opencode/).
- **5 blocking CI gates (`scripts-ref/run_ci_gates.sh`):** Every stage is verified by automated secret scrubbing, manifest/policy validation, OSS license checks, live Oracle `EXPLAIN PLAN` & data parity checks, `pytest`, `ruff`, and strict `mypy`.

---

## Repository Structure

```text
access-migration/
├── assets/screenshots/                # Before/after live parity showcase screenshots
├── init-db-project.sh                 # Scaffolds a new per-database migration workspace
├── access-migration-docs/             # Central factory: architecture, ADRs, specs, SKILL.md playbooks,
│   │                                  # deterministic IR compiler & codegen, shared UI shell, CI gates,
│   │                                  # and bundled MS Access export add-ins (.accda)
│   ├── AGENTS.md                      # Central harness-agnostic governance rules
│   ├── README.md                      # Detailed end-to-end factory usage guide
│   ├── docs/                          # Governance, Architecture/ADRs, Component Specs, Tooling, Operations
│   ├── scripts/                       # parse_access_ir.py, generate_from_ir.py, regenerate_app.py,
│   │                                  # scrub_legacy_secrets.py, load_access_data.py, run_ci_gates.sh
│   ├── ui_shell/                      # Shared MS Access-style UI shell (Navigation Pane, Ribbon, Tabs)
│   ├── msaccess_vcs_addin/            # Bundled Version_Control.accda (msaccess-vcs-addin v5.1)
│   └── data_exporter/                 # Bundled AccessMigrationDataExporter.accda (local-table CSV export)
├── northwind_starter_antigravity/     # Complete reference example (Stages 2–5 + 7-track live parity)
└── northwind_starter_opencode/        # Complete reference example (Stages 2–5 + 7-track live parity)
```

> **Relative Symlinks:** Each database project links directly to `../access-migration-docs/` (`docs-ref`, `scripts-ref`, `ui-shell-ref`, `FACTORY_AGENTS.md`, and `.agents/skills`), so keeping database workspaces as top-level siblings of `access-migration-docs/` preserves zero-duplication references across clones.

---

## Reference Examples

Both examples re-implement **Northwind Traders Starter Edition 2.5** (`9` tables / `234` rows, `30` saved queries, `30` forms & subforms, `7` reports, `4` macros, `69` VBA procedures, `6` table data macros) with 100% data parity, live Oracle `EXPLAIN PLAN` query verification, WeasyPrint PDF + `openpyxl` Excel exports, and 7-track live MS Access side-by-side validation:

| Example Directory | Agent Harness | Highlights |
| :--- | :--- | :--- |
| [`northwind_starter_antigravity/`](northwind_starter_antigravity/) | Antigravity | Full Stages 2–5 re-implementation, [`LIVE_ACCESS_PARITY.md`](northwind_starter_antigravity/app/domains/general_services/northwind_starter_antigravity/LIVE_ACCESS_PARITY.md), `174` passing tests, CI Gates #1–#5 green |
| [`northwind_starter_opencode/`](northwind_starter_opencode/) | OpenCode | Full Stages 2–5 re-implementation, [`LIVE_ACCESS_PARITY.md`](northwind_starter_opencode/app/domains/general_services/northwind_starter_opencode/LIVE_ACCESS_PARITY.md), CI Gates #1–#5 green |

---

## Quick Start

### 1. Run an Example Locally (Offline Tests & CI Gates)

```bash
cd northwind_starter_antigravity
uv venv --python 3.12
uv pip install -e ".[dev]"
PATH="$PWD/.venv/bin:$PATH" ./scripts-ref/run_ci_gates.sh .
```

To run with a local Oracle 23ai Free + Valkey Docker stack and start the live web UI:

```bash
./scripts-ref/setup_dev_oracle.sh --schema ACCESS_NORTHWIND_STARTER_ANTIGRAVITY
.venv/bin/alembic upgrade head
./scripts-ref/run_dev_server.sh
```

### 2. Start a New MS Access Database Migration

```bash
./init-db-project.sh <database_name> [domain] [oceanbase_tenant] [owner_sam] [archetype] [tier]
```

Then follow the full walkthrough in [`access-migration-docs/README.md`](access-migration-docs/README.md) to export your Access database, scrub secrets, run the deterministic compiler (`scripts-ref/regenerate_app.py`), implement complex SQL/VBA business logic, and execute live side-by-side parity validation.

---

## Contributing & Collaboration

Contributions to the deterministic IR parser, code generator, shared UI shell, SQL dialect rules, and additional reference migrations are welcome:

1. **Upstream-First Rule (`GOV-001`):** Fix reusable compiler, template, or documentation gaps in `access-migration-docs/` rather than patching generated `*_gen.py` files inside individual apps.
2. **Validate Before PR:**
   - Central docs & app-agnostic guard:
     ```bash
     python3 access-migration-docs/scripts/validate_doc_frontmatter.py --root access-migration-docs
     ```
   - Example app CI gates:
     ```bash
     cd northwind_starter_antigravity && PATH="$PWD/.venv/bin:$PATH" ./scripts-ref/run_ci_gates.sh .
     ```
3. **Never Commit Secrets or Raw Business Data:** `.env*`, `*.accdb`/`*.mdb`, `data_csv/*.csv`, and local export logs (`legacy_exports/logs/*.log`) are blocked by `.gitignore` and CI Gate #1.
