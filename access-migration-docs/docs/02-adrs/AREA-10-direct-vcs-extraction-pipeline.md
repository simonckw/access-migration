---
doc_id: AREA-10
tier: 2
status: Proposed
owner: QA / Tooling Lead
supersedes: []
depends_on:
  - docs/00-governance/02-program-charter-and-triage.md
  - docs/00-governance/03-oss-license-and-security-policy.md
ai_load_trigger: Stage 2, Archetype 4
ci_gate: python3 scripts/scrub_legacy_secrets.py --check + pytest tests/test_extraction_pipeline.py
---

# AREA-10 — Windows Extraction Pipeline (`msaccess-vcs-addin` v5.1 & Secret Scrubbing)

## Y-Statement Summary

In the context of extracting source code and metadata from heterogeneous MS Access databases (`.accdb`, `.mdb`, `.accde`, `.mde`, `.mdw`) without triggering malicious macros or locking production files, facing the overhead of building separate discovery scanners before running full source exports, we decided for a **single-stage Windows extraction pipeline** using **`msaccess-vcs-addin` v5.1 headless export and mandatory pre-Git secret scrubbing** against snapshot copies on an isolated interactive Windows build runner, and neglected separate pre-export triage scanners, `mdbtools`-only parsing, and manual Documenter exports, to achieve highest-fidelity deterministic text exports of forms, reports, print settings, macros, and VBA with one unified toolchain, accepting operation of an isolated Windows build runner with strict COM/watchdog safeguards.

## Context and Problem Statement

MS Access databases require faithful, Git-diffable export of tables, queries, fixed-grid forms, reports (including print settings), macros, and VBA modules. Third-party Linux parsers either lack Access 97/print/VBA/form fidelity (`mdbtools`) or duplicate functionality already covered by `msaccess-vcs-addin` v5.1 once a Windows build runner is required anyway. At the same time, unattended Windows MS Access COM automation can hang on modal dialogs, execute `AutoExec` macros, or lock shared production files unless strictly isolated against read-only snapshots. Furthermore, exported linked-table connection strings and VBA constants frequently embed plaintext database passwords that must never reach Git or LLM contexts.

## Considered Options

1. **Single-Stage Windows Extraction Pipeline: `msaccess-vcs-addin` v5.1 (isolated interactive Windows runner against snapshot copies) + Mandatory Secret Scrubber**
2. **Two-stage pre-export scanner + `msaccess-vcs-addin` v5.1** *(unnecessary extra pipeline step when `msaccess-vcs-addin` already exports every active database)*
3. **Linux `mdbtools` (GPL/LGPL) only**
4. **Manual "Database Documenter" PDF/RTF exports**

## Decision Outcome

Chosen option: **Option 1 — Single-Stage Windows Extraction Pipeline (`msaccess-vcs-addin` v5.1 + Secret Scrubber)**.

### Concrete Technical Mandates

- **Direct Per-App Source Export (`joyfullservice/msaccess-vcs-addin` v5.1):**
  - Always operate on a **snapshot copy** of the target `.accdb`/`.mdb` (never open live shared-drive production files directly; zero `.ldb`/`.laccdb` lock risk on production).
  - Execute on an isolated **Windows build runner** under an **interactive user session** (NOT a Windows Service, so Shift-bypass works reliably).
  - Install via silent CLI (`/cmd INSTALL SILENT`); drive `BuildHeadless`, `RunTestsHeadless`, and `ExportByType` producing deterministic fixed 60-twip `5.1.0` exports, `vbe-references.json`, `vcs-index.idx`, and `.env` isolation.
  - Optional interactive inspection via **`msaccess-vcs-mcp`** (17 tools including `vcs_export_database`, `vcs_list_objects`, `vcs_diff_database`, `vcs_execute_sql`, `vcs_call_vba`).
  - **Mandatory Windows Safeguards:** Enforce `ACCESS_NO_AUTOEXEC`, set VBE `Error Trapping = 2` (Break in Class Module), pre-warm ODBC connections, release COM handles via `Marshal::ReleaseComObject` + `[GC]::Collect()`, and wrap every file in a watchdog timer that terminates hung `MSACCESS.EXE` processes.
- **Compiled Binaries & Workgroup Security:** `msaccess-vcs-addin` cannot recover editable VBA from compiled **`.accde`/`.mde`** files; extract readable table schemas/queries/data via DAO/`pyodbc` and route any binary missing its `.accdb`/`.mdb` source directly to **Archetype 4** (`SKILL-EX4`). Legacy **`.mdw`** workgroup databases require explicit `/wrkgrp <path.mdw> /user <admin> /pwd <secret>` or `DBEngine.SystemDB` credentials supplied from the vault.
- **Mandatory Pre-Git Secret Scrubbing:** Strip all `PWD=`, `Password=`, API tokens, and `.env` files before Git commit or AI context ingestion (`GOV-003`, CI Gate #1).

## Consequences

- **Positive:** Single unified extraction toolchain (zero Rust/dual-parser overhead); highest fidelity across forms, reports, print settings, macros, and VBA; zero lock risk on live shares via read-only snapshots; deterministic watchdog/COM safeguards prevent modal hangs and credential leaks.
- **Negative / Trade-offs:** Fleet-wide triage runs sequentially or across parallel jobs on the isolated interactive Windows build runner rather than Linux.

## Automated Confirmation & CI Gate

- **Verification Command / Check:** `python3 scripts/scrub_legacy_secrets.py --check` (CI Gate #1) + `python3 scripts/analyze_access_export.py` (`ASM-01` & trap scan).
- **Failure Condition:** Unscrubbed `.env` or `PWD=`/`Password=` string in exported files, or unflagged `.accde`/`.mde` routed to standard Archetype 1–3 tracks.

## Review Trigger

Re-evaluate upon provisioning of the isolated Windows build runner or upon major releases of `msaccess-vcs-addin`.
