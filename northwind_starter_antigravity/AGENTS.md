# Database Migration Project: northwind_starter_antigravity

This repository is the self-contained re-implementation workspace for the **`northwind_starter_antigravity`** MS Access database in the **MS Access Migration Factory**.
All normative governance, architecture, ADRs, component specs, and stage `SKILL.md` playbooks live in the central documentation project:

- **Central Rules Symlink:** `FACTORY_AGENTS.md` → `../access-migration-docs/AGENTS.md` *(auto-injected in Antigravity via `.agents/plugins.json` and OpenCode via `opencode.json`; in DeepSeek Harness `dsh` or other harnesses, read `FACTORY_AGENTS.md` at session start before executing any stage)*
- **In-Workspace Docs, Scripts & UI Shell Symlinks:** `docs-ref/` (maps to central `docs/`), `scripts-ref/` (maps to central `scripts/`), and `ui-shell-ref/` (shared `ui_shell/base.html`, `macros.html`, `factory-theme.css`, `factory-print.css`, `factory-shell.js` per `SPEC-07`)
- **Auto-Discovered Stage Skills:** `.agents/skills/` (Antigravity, OpenCode, DeepSeek Harness) & `.agents/plugins.json` (Antigravity)

## Database Scope

| Field | Value |
| :--- | :--- |
| **Database Slug** | `northwind_starter_antigravity` |
| **Domain & Mount Path** | `general_services` (`/apps/general_services/northwind_starter_antigravity/`) |
| **Target OceanBase Tenant** | `ob_tenant_01` (Oracle Mode via ODP `:2883`; Oracle 23ai Free Docker `FREEPDB1` in Months 1–3) |
| **Target Schema** | `ACCESS_NORTHWIND_STARTER_ANTIGRAVITY` |
| **Legacy Export Directory** | `legacy_exports/` (scrubbed `msaccess-vcs-addin` v5.1 output for `northwind_starter_antigravity`) |

## Non-Negotiable Working Rules

1. **Read-Only `legacy_exports/` & Zero Secrets:** Scrub raw exports with `python3 scripts-ref/scrub_legacy_secrets.py --scrub` before placing files in `legacy_exports/`. Never edit committed exports or commit `.env` / plaintext credentials.
2. **OSI-Approved OSS & Strictly IT-Implemented Model (`ASM-01`–`ASM-06`):** No proprietary/source-available packages, no raw SQL writes or end-user ad-hoc query/design tools (`user_saved_views`), no Tableau/Superset/Trino/Cloudera/MySQL/MinIO. Retain Tabulator grids, MS Access-style Navigation Pane, and controlled `openpyxl` Excel download/upload.
3. **Deployment-Neutral Module Contract (`TOOL-03` Sec. 2a):** Keep all application code inside `app/domains/general_services/northwind_starter_antigravity/` exporting an `APIRouter` only, so this DB can run standalone or merge cleanly into a domain/tier container later.
4. **Never Duplicate Central Docs:** Read specs/ADRs via `docs-ref/` (translating `docs/...` references to `docs-ref/...`). Skip historical baseline docs (`Enterprise_MS_Access_Migration_Architecture.md`, `ms_access_migration_documentation_plan.md`) during Stages 2–5.
5. **Deterministic Compiler First & Never Edit `*_gen.py`:** After Stage 2 scrubbing, run `python3 scripts-ref/regenerate_app.py` first to generate `APP_IR.json`, `SCHEMA_MAPPING.json`, `*_gen.py`, `ui_shell/` templates, `UI_MACRO_NOTES.md`, `app/main.py`, and `alembic.ini`. Never hand-edit `*_gen.py`—place all custom/AI logic below `# === CUSTOM_EXTENSIONS ===` in facade/service files and put exclusions/renames in `ir_overrides.json`.
6. **Golden Template First & CI Gates:** In Stage 4c, stop after reviewing the Navigation Pane + simplest form & table grid. Run `./scripts-ref/run_ci_gates.sh .` before completing any stage.
7. **Continuous Pipeline Improvement & Upstream Root-Cause Rule (`GOV-001` / `FIND-052`):** Whenever a user reports missing MS Access behavior or you find any defect/parity gap, **diagnose upstream before patching locally**: check (a) whether `legacy_exports/` already has unused `msaccess-vcs-addin` data (`TOOL-01` Sec. 5) and (b) whether `scripts-ref/`, `ui-shell-ref/`, or central docs have a bug or gap. If reusable across future migrations, **ask the user for permission to fix it in `../access-migration-docs`**, regenerate via `regenerate_app.py`, and log the finding in `../access-migration-docs/docs/06-operations-and-templates/03-findings-and-errata-log.md` (`OPS-03`).
