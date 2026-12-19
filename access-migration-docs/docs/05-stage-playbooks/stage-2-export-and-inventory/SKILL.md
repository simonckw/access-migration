---
name: stage-2-export-and-inventory
description: Entry stage of the MS Access Migration Factory: initialize ~/access-migration/<database_name>/, run headless msaccess-vcs-addin v5.1 exports into legacy_exports/, scrub secrets, classify Archetype 0–4, and generate migration_manifest.json and MIGRATION_PLAN.md.
doc_id: SKILL-02
tier: 4
status: Proposed
owner: QA / Tooling Lead
supersedes: []
depends_on:
  - docs/00-governance/03-oss-license-and-security-policy.md
  - docs/02-adrs/AREA-06-it-authored-reporting-and-rls-policy.md
  - docs/02-adrs/AREA-08-factory-cli-and-manifests.md
  - docs/02-adrs/AREA-10-direct-vcs-extraction-pipeline.md
  - docs/04-factory-tooling/01-extraction-and-secret-scrubbing.md
  - docs/04-factory-tooling/02-manifest-and-mapping-contracts.md
ai_load_trigger: Stage 2 execution (per-app source export, scrubbing, and planning)
ci_gate: python3 scripts-ref/scrub_legacy_secrets.py --check legacy_exports/ + python3 scripts-ref/export_manifests.py --root . --validate-only
---

# SKILL-02 — Stage 2: Per-App Source Export, Secret Scrubbing & Migration Planning

> **Workspace Path Note:** When executing inside a per-database workspace (`~/access-migration/<database_name>/`), resolve central documentation paths under `docs/` via `docs-ref/` and shared scripts via `scripts-ref/`.

Use this playbook to extract deterministic Git-diffable source code from a single triaged MS Access database, scrub all secrets, and instantiate its `migration_manifest.json` and `MIGRATION_PLAN.md`.

## Prerequisites & Inputs
- **Zero-Question Start (No Upfront Prompting Needed):** Once the scrubbed **`msaccess-vcs-addin` v5.1** export is placed in `legacy_exports/` inside `~/access-migration/<database_name>/`, **do NOT stop to ask the user for `db_slug`, `domain`, `oceanbase_tenant`, `owner`, AD groups, or PII/RLS settings**:
  - **`db_slug` & Schema Name (`SPEC-01` Sec. 0):** Infer `db_slug` automatically from the workspace folder name (`basename "$PWD"`, lowercase snake_case, matching the normalized MS Access database filename stem); target Oracle/OceanBase schema is strictly **`ACCESS_<NORMALIZED_MS_ACCESS_DATABASE_NAME>`** so all migrated Access schemas are easily identifiable and avoid name collisions while enabling deterministic cross-schema linking for split backends.
  - **`domain`:** Default automatically to `general_services` (re-assignable later when grouping deployments).
  - **Security & Infra Metadata:** Retain `ASM-06` dev defaults (`ob_tenant_01`, `tbd_owner`, `security_status: "deferred_for_prod"`, `pii_rls_reviewed: false`) until Stage 5 cutover.
  - **Linked Tables:** Split Access backend links (`;DATABASE=...`) and external ODBC tables (`ODBC;...`) are exported in `tbldefs/` and detected automatically by `analyze_access_export.py` and `parse_access_ir.py` (resolving split Access backends deterministically to `ACCESS_<NORMALIZED_BACKEND_DB_NAME>`, with `linked_backend_schemas` override in `ir_overrides.json` for duplicate filenames); ask the user for separate backend exports or ODBC mocking preferences **only if detected**.
- If the database is a compiled `.accde`/`.mde` lacking its `.accdb`/`.mdb` source, an Access 97 `.mdb`, or `.mdw`-locked without credentials, STOP and execute `SKILL-EX4` (`docs/05-stage-playbooks/exception-archetype-4/SKILL.md`).
- Isolated **Windows Build Runner** running an interactive user session (NOT a Windows Service) when running the Windows export step.

## Procedure
1. **Execute Stage 2 Export on Windows (`scripts/windows/export_access_vcs.ps1`):**
   - Run `.\scripts\windows\export_access_vcs.ps1 -SourceDb "<path>" -OutputDir "<out>" -TimeoutSeconds 300` on the interactive Windows runner (automatically stages an isolated snapshot, enforces `ACCESS_NO_AUTOEXEC`, sets VBE `Error Trapping = 2`, runs watchdog + COM teardown, and deletes `.env` immediately).
   - For `.mdw` workgroup DBs, pass `-WorkgroupPath`, `-WorkgroupUser`, and `-WorkgroupPasswordEnvVar` without echoing secrets to logs.
2. **Initialize Workspace & Scrub Secrets Before Git Commit or AI Context Load (MANDATORY):**
   - Initialize every new per-database workspace via `~/access-migration/init-db-project.sh <database_name> [domain] [oceanbase_tenant] [owner]` *(only `<database_name>` is required; `domain` defaults to `general_services`)*—this wires all central symlinks, runs `new_migrated_app.py`, and initializes Git safely without committing unscrubbed secrets.
   - From `~/access-migration/<database_name>/`, run `python3 scripts-ref/scrub_legacy_secrets.py --scrub <raw_export_dir> --out legacy_exports/` to delete any `.env` files and redact `PWD=`, `Password=`, API keys, and tokens across all exported files.
   - Run **CI Gate #1 (`python3 scripts-ref/scrub_legacy_secrets.py --check legacy_exports/`)** locally. **DO NOT** load any exported file into an LLM prompt or commit to Git until Gate #1 returns exit code `0`.
3. **Run Automated Structural Analysis & `ASM-01` Verification:**
   - Run `python3 scripts-ref/analyze_access_export.py legacy_exports/ --json-out /tmp/<database_name>_analysis.json` to automatically verify `ASM-01` (exits `1` if any `Attachment` or `OLE Object` column is detected). For owner-approved `ASM-01` exclusions recorded in `ir_overrides.json` (`exclude_columns`, e.g. `Employees.Attachments`), pass `--ir-overrides app/domains/<domain>/<slug>/ir_overrides.json` or `--exclude-columns Table.Column` so audited exclusions are reported separately and remaining Attachment/OLE columns still fail; also inspect local tables, **split Access backend links (`;DATABASE=...`), and external ODBC links (`ODBC;...`)** from `tbldefs/`, detect **`AppendOnly` history fields, `ValidationRule`s, `DefaultValue`s, `vbe-references.json` external COM libraries, `tdmacros/` Table Data Macros, `imexspecs/` saved import/export specs, `forms/*.json` `ConditionalFormatting` rules, and `queries/*.json` pass-through/hidden metadata (`TOOL-01` Sec. 5)**, extract **startup behavior (`dbs-properties.json -> StartUpForm` and `macros/AutoExec.macro`)**, count queries/forms/reports/macros/VBA LOC, extract per-form **`DefaultView`, `SplitFormOrientation`, `CommandButton`s, `Subform`s, `TabCtl` pages, and interactive events**, detect `SPEC-03` SQL traps and `SPEC-06` VBA/COM traps, and recommend an Archetype (`0`–`4`).
   - Only ask the user follow-up scope questions for items actually detected (e.g., separate export/data for a detected split backend, mocking vs. syncing detected ODBC tables, excluding detected `Attachment`/`OLE` columns, or confirming whether any legacy forms/buttons should be retired—**default to preserving startup forms and all non-prohibited forms/buttons for maximum fidelity per `SPEC-04` Sec. 1c**).
   - Optionally parse complex `.bas`/`.cls` modules with `tree-sitter-vba` for deep CST procedure chunking (`SPEC-06`).
4. **Verify Scaffolded `migration_manifest.json` + Populate `MIGRATION_PLAN.md`:**
   - `init-db-project.sh` already scaffolds `app/domains/<domain>/<database_name>/` via `new_migrated_app.py` (`TOOL-03`).
   - Populate `migration_manifest.json` v2.0 (`TOOL-02`), declaring `wire_protocol_mode: "oracle"`, `bi_resource_group: "BI_OLAP"`, and `reporting` (`source_layer`, `excel_download_enabled`, `excel_upload_enabled`, `pdf_engines` per `AREA-06` & `ASM-05`). During dev/test, retain `ASM-06` defaults (`security_status: "deferred_for_prod"`, `pii_rls_reviewed: false`, placeholder owner/AD groups, default `domain: "general_services"`) until Stage 5 cutover.
   - Fill out `MIGRATION_PLAN.md` (`TMPL-01`) using the JSON analysis report and capturing all detected traps and open business questions.
5. **Run Validation Gates:**
   - Execute `python3 scripts-ref/scrub_legacy_secrets.py --check .` (Gate #1) and `python3 scripts-ref/export_manifests.py --root . --validate-only` (Gate #2).

## Mandatory Exit Criteria
- [ ] Scrubbed Access source committed under `~/access-migration/<database_name>/legacy_exports/` with **CI Gate #1 green**.
- [ ] `migration_manifest.json` passes **CI Gate #2 (`ASM-04`/`ASM-05`)** with zero warnings.
- [ ] `MIGRATION_PLAN.md` lists every table, query lane, VBA module, **startup form/`AutoExec` behavior, 100% of legacy `.form` dispositions**, report track, and trap, reviewed by Delivery Squad Lead.
- [ ] Any unexpected edge cases appended to `docs/06-operations-and-templates/03-findings-and-errata-log.md`.
