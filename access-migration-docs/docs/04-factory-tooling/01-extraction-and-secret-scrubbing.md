---
doc_id: TOOL-01
tier: 3
status: Proposed
owner: QA / Tooling Lead
supersedes: []
depends_on:
  - docs/00-governance/03-oss-license-and-security-policy.md
  - docs/02-adrs/AREA-10-direct-vcs-extraction-pipeline.md
ai_load_trigger: Stage 2
ci_gate: python3 scripts/scrub_legacy_secrets.py --check + pytest tests/test_extraction_pipeline.py
---

# TOOL-01 — Windows Extraction Pipeline (`msaccess-vcs-addin` v5.1) & Secret Scrubbing

This document specifies the operational tooling, flags, Windows runner safeguards, and automated secret-scrubbing rules used in **Stage 2 (Per-App Export, Triage & Inventory — Entry Stage)**.

## 1. Stage 2 — `msaccess-vcs-addin` v5.1 Headless Windows Runner

For every database entering a migration batch, first copy the `.accdb`/`.mdb` file to a local staging snapshot (never open live shared-drive production files directly) and execute export on the isolated **Windows Build Runner**:

### Installation & Execution Requirements
- **Bundled Ready-to-Install `.accda` Add-Ins (`TOOL-06`):** Both pre-built MS Access Add-Ins are committed directly in this repository — **`msaccess_vcs_addin/Version_Control.accda`** (`msaccess-vcs-addin` v5.1 source exporter) and **`data_exporter/AccessMigrationDataExporter.accda`** (zero-Admin local-table CSV exporter for Stage 3). See `docs/04-factory-tooling/06-windows-workstation-setup.md` (`TOOL-06`) for complete Windows installation, Trust Center setup, WSL2 mirrored networking, and `windows-mcp` configuration.
- **Interactive User Session Required:** The Windows runner **MUST** run inside an interactive desktop user session (never as a Session 0 Windows Service), because MS Access Shift-bypass (`ACCESS_NO_AUTOEXEC`) and COM automation fail or hang in Session 0.
- **Silent Install:** Copy `msaccess_vcs_addin/Version_Control.accda` to a local Windows folder (not `\\wsl$\`) and install via double-click or `MSACCESS.EXE "C:\access-migration-tools\Version_Control.accda" /cmd INSTALL SILENT`.
- **Headless Commands:**
  - `ExportByType`: Exports tables, queries, forms, reports, macros, and VBA modules using the deterministic fixed **60-twip** `5.1.0` format, generating `vbe-references.json`, `vcs-index.idx`, and `.env` isolation.
  - `BuildHeadless` / `RunTestsHeadless`: Available for compiling reference baselines or running Access-side VBA test harnesses during parity verification.
- **Optional Interactive MCP Tooling (`msaccess-vcs-mcp`):** Exposes 17 structured tools (including `vcs_export_database`, `vcs_list_objects`, `vcs_diff_database`, `vcs_execute_sql`, `vcs_call_vba`) for targeted Stage 2/4b inspection of live reference snapshots on the isolated runner.

### Automated Windows Runner Script (`scripts/windows/export_access_vcs.ps1`)
Run the guarded PowerShell automation wrapper on the interactive Windows runner (enforces snapshot copy, `ACCESS_NO_AUTOEXEC`, `Error Trapping = 2`, `.mdw` env-var credentials, per-file watchdog killing hung `MSACCESS.EXE`, COM teardown, and immediate `.env` deletion):
```powershell
.\scripts\windows\export_access_vcs.ps1 -SourceDb "C:\staging\Orders.accdb" -OutputDir "C:\exports\orders" -TimeoutSeconds 300
```

### Five Mandatory Windows Runner Safeguards
1. **`ACCESS_NO_AUTOEXEC`:** Always pass the startup bypass flag/environment guard so `AutoExec` macros and startup forms never fire on open.
2. **VBE `Error Trapping = 2`:** Configure VBA Error Trapping to `2` (*Break in Class Module*) to prevent unhandled dialog boxes from pausing headless runs.
3. **ODBC Pre-Warm:** Validate or mock ODBC DSNs before opening linked-table frontends so MS Access does not display blocking ODBC login prompts.
4. **Strict COM Teardown:** After every database export, release all COM references via `[System.Runtime.InteropServices.Marshal]::ReleaseComObject(...)` followed by `[GC]::Collect(); [GC]::WaitForPendingFinalizers()`.
5. **Per-File Watchdog Timer:** Wrap each export in a hard timeout (default `300s`) that kills any orphaned or modal-hung `MSACCESS.EXE` process and logs the file for manual inspection.

## 2. Compiled Binaries (`.accde`/`.mde`) & Workgroup Security (`.mdw`)

- **`.accde` / `.mde`:** `msaccess-vcs-addin` cannot recover editable VBA source from compiled binaries (though table schemas, queries, and data remain readable via DAO/`pyodbc`). If the uncompiled `.accdb`/`.mdb` master cannot be located within 5 business days, halt Stage 2 and route immediately to **Archetype 4** (`SKILL-EX4`).
- **`.mdw` Workgroup Databases:** Launch MS Access with explicit workgroup arguments supplied dynamically from the enterprise secrets vault:
  ```powershell
  MSACCESS.EXE "<snapshot.mdb>" /wrkgrp "<workgroup.mdw>" /user "<admin_user>" /pwd "<vault_secret>"
  ```
  (Or configure `DBEngine.SystemDB` in DAO scripts.) Never log or persist `/pwd` arguments in build transcripts.

## 3. Mandatory Pre-Git Secret Scrubbing & Static Analysis (`scripts/scrub_legacy_secrets.py` & `scripts/analyze_access_export.py`)

Before any exported Access directory is committed to Git or read by an AI agent:
1. Run `python3 scripts-ref/scrub_legacy_secrets.py --scrub <raw_export_dir> --out legacy_exports/` inside `~/access-migration/<database_name>/`:
   - Deletes all `.env` and `.env.*` files generated by `msaccess-vcs-addin`.
   - Redacts `PWD=...;`, `Password=...;`, `UID=...;` (where credentialed), bearer tokens, API/SMTP secrets, and private keys inside `.bas`, `.cls`, `.json`, `.sql`, and linked-table `.txt` definitions with `<REDACTED_SECRET>`.
   - Writes a redaction summary count (never printing secret values).
2. Run **CI Gate #1 (`python3 scripts-ref/scrub_legacy_secrets.py --check legacy_exports/`)** as both a local pre-commit check and a blocking CI job (`GOV-003`).
3. Run `python3 scripts-ref/analyze_access_export.py legacy_exports/ --json-out /tmp/<database_name>_analysis.json` to verify `ASM-01` (zero Attachment/OLE columns), count objects and VBA LOC, detect `SPEC-03` Oracle/OceanBase SQL traps and `SPEC-06` VBA/COM traps, and recommend an Archetype. Owner-approved `ASM-01` exclusions recorded in `ir_overrides.json` (`exclude_columns`) are passed explicitly via `--ir-overrides app/domains/<domain>/<slug>/ir_overrides.json` (or `--exclude-columns Table.Column`); audited exclusions are reported separately and any remaining Attachment/OLE column still fails `ASM-01` (`FIND-017B`, `FIND-070`).

## 4. Portfolio-Wide Batch Export & Feature-Weighted Effort Projection (`scripts/windows/batch_export_access_vcs.ps1` & `scripts/estimate_portfolio_effort.py`)

When an entire multi-department MS Access estate is available in folders (`<InputRoot>\<department>\*.accdb|*.mdb|*.accde|*.mde`), run the 3-step portfolio sizing workflow:

1. **Batch Export on Windows Runner:**
   ```powershell
   .\scripts\windows\batch_export_access_vcs.ps1 -InputRoot "D:\AccessEstate" -OutputRoot "C:\raw_exports" -TimeoutSeconds 300
   ```
   Exports every uncompiled DB into `<OutputRoot>\<department>\<db_slug>`, safely logs compiled `.accde`/`.mde` binaries and any timeouts/failures without halting the batch, and writes `export_manifest.csv`.
2. **Scrub Secrets on WSL/Linux Before Analysis:**
   Run `scrub_legacy_secrets.py --scrub` across each exported folder into either `~/access-migration/<database_name>/legacy_exports/` (per-DB workspace layout) or `<scrubbed_root>/<department>/<db_slug>/`, and pass `--check` before Git commit.
3. **Run the Feature-Weighted Effort Estimator:**
   ```bash
   # Works directly on ~/access-migration (per-DB workspaces) OR a department-grouped scrubbed folder:
   python3 scripts/estimate_portfolio_effort.py ~/access-migration \
     --out-dir /tmp/portfolio_forecast \
     --export-manifest <raw_or_copied>/export_manifest.csv \
     --business-triage <optional_owner_triage.csv> \
     --weights scripts/effort_weights.json
   ```
   - Produces **`portfolio_effort_forecast.csv`** (per-DB feature & skill-bucket breakdown), **`PORTFOLIO_EFFORT_SUMMARY.md`** (executive roll-up by department, Archetype `0`/`1`/`2`/`3a`–`3c`/`4`, skill lane, Pareto risk concentration, and top-risk exceptions), and **`portfolio_effort_forecast.json`**.
   - Automatically clusters duplicate/near-identical databases via table-name Jaccard similarity (`--similarity-threshold 0.70`) to project **Archetype 1 consolidation savings**, amortizes unique external ODBC sources once across the portfolio, and applies optional owner `active_last_12m` / `rls_required` overrides from `--business-triage`.
   - **Post-Pilot Calibration:** After Wave 0 Pilot Apps #1–#3, update `scripts/effort_weights.json` with measured squad actuals and re-run to tighten the remaining portfolio projection (`GOV-002` Section 3).

## 5. `msaccess-vcs-addin` v5.1 Export Artifact Coverage Matrix (`FIND-051`)

Every file and directory emitted by `msaccess-vcs-addin` v5.1 into `legacy_exports/` is accounted for below so neither the deterministic IR compiler (`parse_access_ir.py` / `generate_from_ir.py`) nor AI stage playbooks silently overlook legacy behavior:

| Export Path / Artifact | Consumed By | Deterministic Compiler / Stage Handling |
| :--- | :--- | :--- |
| `tbldefs/*.xml`, `tbldefs/*.sql`, `tbldefs/*.json` | `analyze_access_export.py`, `parse_access_ir.py`, `generate_from_ir.py` | Tables, columns, PKs, indexes, linked Access/ODBC metadata, MVFs, `ASM-01` attachment detection, `DefaultValue` (pre-filled on `?mode=new` forms & `+ New Record` modals), `ValidationRule`/`ValidationText` (compiled into Pydantic `@field_validator` / `@model_validator`), `AppendOnly` (flagged in `APP_IR.json` & `UI_MACRO_NOTES.md` for Stage 3/4c history log tables), `InputMask`, `Format`, `DecimalPlaces`, `LimitToList`, `Description`, `ColumnWidths`. |
| `relations/*.json` | `parse_access_ir.py`, `generate_from_ir.py` | Foreign-key constraints, `CascadeDelete` / `CascadeUpdate` attributes, and Visual Relationships ERD (`/relationships`). |
| `queries/*.sql` + **`queries/*.json`** | `analyze_access_export.py`, `parse_access_ir.py`, `generate_from_ir.py` | SQL transpilation & Lane 1–4 routing (`.sql`) plus companion `.json` metadata (`QueryType`, `Hidden`, `Description`, pass-through `Connect`). |
| `forms/*.form`, `forms/*.cls` + **`forms/*.json`** | `analyze_access_export.py`, `parse_access_ir.py`, `generate_from_ir.py` | Canvas layout, `.thmx` theme colors, tabs, subforms, `ColumnOrder`/`ColumnHidden`/`ColumnWidth`/`TotalsRow`/`AggregateType`/`txtOpen` (`FIND-050`), button `OnClickEmMacro` (`OpenForm` Add mode `FIND-049`), control `StatusBarText`/`InputMask`/non-click events, plus companion `.json` decoded `ConditionalFormatting` rules and print settings (surfaced in `APP_IR.json` & `UI_MACRO_NOTES.md` for Stage 4c). |
| `reports/*.report` + **`reports/*.json`** | `parse_access_ir.py`, `generate_from_ir.py` | `BreakLevel` grouping, subtotals/grand totals, `RunningSum`, `HideDuplicates`, `Filter`/`FilterOnLoad`, drill-down `Tag`/`OnClickEmMacro` hyperlinks (rendered as clickable Document Tab links on web reports), and authoritative `@page` `Orientation`/`PaperSize`/`Margins` from `reports/*.json` for WeasyPrint/Typst print & PDF output. |
| `macros/*.macro` | `analyze_access_export.py`, `parse_access_ir.py`, `generate_from_ir.py` | Startup (`AutoExec`), `ASM-05` filter-macro governance classification, and `UI_MACRO_NOTES.md`. |
| `modules/*.bas`, `modules/*.cls` | `analyze_access_export.py`, `parse_access_ir.py`, `generate_from_ir.py` | VBA LOC/trap scanning and Stage 4b `vba_stubs_gen.py` generation (`SPEC-06`). |
| **`vbe-references.json`** | `analyze_access_export.py`, `parse_access_ir.py`, `UI_MACRO_NOTES.md` | External COM / ActiveX library detection (beyond core `VBA`/`Access`/`stdole`/`DAO`/`ADODB`) during Stage 2 triage & Stage 4b VBA porting. |
| **`tdmacros/`** *(or `tmacros/`)* (Table Data Macros) | `analyze_access_export.py`, `parse_access_ir.py`, `UI_MACRO_NOTES.md` | Detects Access 2010+ table-level triggers (`BeforeChange`/`AfterInsert`/`AfterUpdate`/`AfterDelete`) for Stage 3/4b porting to SQLAlchemy events or service layer. |
| **`imexspecs/`** (Saved Import/Export Specs) | `analyze_access_export.py`, `parse_access_ir.py`, `UI_MACRO_NOTES.md` | Detects legacy saved CSV/fixed-width/Excel specs for Stage 4d External Data saved-spec migration (`SPEC-05`). |
| `dbs-properties.json` | `analyze_access_export.py`, `parse_access_ir.py` | `StartUpForm`, `ShowDocumentTabs`, `NavPane Category`, `AppTitle`, `ANSI Query Mode`, `Default Zoom Level`, `QueryTimeout`. |
| `nav-pane-groups.json` | `parse_access_ir.py`, `generate_from_ir.py` | Custom Navigation Pane categories & groups (`FIND-048`). |
| `themes/*.thmx`, `images/*.png` | `parse_access_ir.py`, `generate_from_ir.py` | Office theme color palette resolution (`FIND-038`) and embedded form icons/images. |
| `vcs-index.idx`, `vcs-options.json`, `logs/*.log`, `project.json`, `vbe-project.json`, `documents.json`, `images/*.json`, `queries/*.json -> DesignLayout`, `vcs-agent-docs/` | *(Intentionally ignored at runtime)* | Add-in build bookkeeping, QBE designer window coordinates, and add-in self-documentation (`vcs-agent-docs/` may be consulted manually as a format reference for `msaccess-vcs-addin` v5.1). |
