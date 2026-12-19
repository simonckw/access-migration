# MS Access Migration Factory

An AI-assisted, deterministic compiler and governance factory for re-implementing legacy **Microsoft Access** databases as modern web applications on **FastAPI + HTMX + Tabulator + Pico CSS**, **OceanBase Enterprise HTAP (Oracle Wire-Protocol Mode)** *(developed/tested locally against Oracle AI Database Free Docker via `python-oracledb` Thin Mode)*, **Valkey + Celery**, **WeasyPrint + `openpyxl`**, and **Corporate S3**.

This repository combines the **central factory toolkit & playbooks** with **two complete end-to-end reference migrations** of Microsoft's *Northwind Traders Starter Edition 2.5* (one built with **Antigravity** and one with **OpenCode**) so teams and contributors can inspect, compare, run, and extend the entire pipeline out of the box.

---

## Repository Structure

```text
access-migration/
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
