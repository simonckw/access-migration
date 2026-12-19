---
name: exception-archetype-4
description: Use for Archetype 4 exception databases in the MS Access Migration Factory: compiled .accde/.mde binaries missing source, .mdw workgroup security, Access 97 .mdb format upgrades, or local hardware/COM/ActiveX dependencies.
doc_id: SKILL-EX4
tier: 4
status: Proposed
owner: Lead Architect
supersedes: []
depends_on:
  - docs/00-governance/02-program-charter-and-triage.md
  - docs/02-adrs/AREA-10-direct-vcs-extraction-pipeline.md
  - docs/03-component-specs/06-vba-macros-and-com-replacements.md
  - docs/04-factory-tooling/01-extraction-and-secret-scrubbing.md
ai_load_trigger: Archetype 4 exception track (compiled .accde/.mde, .mdw workgroups, Access 97, hardware COM)
ci_gate: Lead Architect & InfoSec Exception Sign-Off + All 5 Factory CI Gates upon re-entry
---

# SKILL-EX4 — Archetype 4 Exception Remediation Playbook

> **Workspace Path Note:** When executing inside a per-database workspace (`~/access-migration/<database_name>/`), resolve central documentation paths under `docs/` via `docs-ref/` and shared scripts via `scripts-ref/`.

Use this playbook whenever Stage 2 intake routes a database into **Archetype 4** due to compiled binaries missing source, legacy workgroup security, Access 97 format limits, or local Windows hardware/ActiveX dependencies. **Do not force Archetype 4 databases through standard Stages 2–4b without completing the applicable remediation track below.**

## Track A — Compiled `.accde` / `.mde` Binaries Missing Source

Because `msaccess-vcs-addin` cannot recover editable VBA source from compiled `.accde` or `.mde` files (`AREA-10`):
1. **5-Day Source Recovery Search:** Search backups, SharePoint version history, IT file archives, and developer workstations for the matching uncompiled `.accdb`/`.mdb` master (verify schema/table match via DAO metadata comparison). If recovered, re-classify as Archetype 1–3 and resume Stage 2.
2. **Behavioral Reverse-Engineering (If Source Is Permanently Lost):**
   - Extract intact **table schemas, relationships, queries, and data** using Windows **DAO / `pyodbc`** (these remain readable in `.accde`/`.mde`).
   - Run structured **black-box behavioral capture** with the Business Owner on an isolated Windows VM: record every form workflow, validation rule, calculation input/output golden table, and sample PDF output.
   - Author a clean-room Functional Specification (`MIGRATION_PLAN.md`) signed by the Business Owner, then re-enter the factory at Stage 3 (schema/ETL) and Stage 4b/4c/4d (clean-room Python services + UI + reports).
   - Never use unauthorized/unlicensed third-party decompilers or reverse-engineering tools prohibited by `GOV-003`.

## Track B — Legacy `.mdw` Workgroup Security Databases

1. **Locate `.mdw` & Admin Credentials:** Retrieve the matching `.mdw` workgroup file and administrative credentials into the enterprise secrets vault.
2. **Controlled Extraction (`TOOL-01`):** Launch the isolated Windows runner using `/wrkgrp <path.mdw> /user <admin> /pwd <secret>` (or `DBEngine.SystemDB`) to export source via `msaccess-vcs-addin` and migrate data to Oracle Dev / OceanBase Oracle Mode `ACCESS_<SLUG>`.
3. **Modernize Identity:** Map legacy `.mdw` user/group permissions into corporate **AD Security Groups** + OIDC (`Authlib`) + OceanBase `DBMS_RLS` (`AREA-01`). Retire `.mdw` completely at cutover.
4. **Lost Admin Credentials:** Escalate to InfoSec + Business Owner for authorized data-recovery approval or archival disposition.

## Track C — Access 97 Format Databases

Because legacy Access 97 `.mdb` databases cannot be exported directly by modern `msaccess-vcs-addin` v5.1 without an intermediate format upgrade (`TOOL-01`):
1. Upgrade a **read-only snapshot copy** of the Access 97 `.mdb` to `.accdb` inside the isolated Windows build runner (retaining the original Access 97 binary for archival).
2. Verify all tables, queries, and VBA compile cleanly on the upgraded copy, then run Stage B (`msaccess-vcs-addin` v5.1) and standard secret scrubbing.
3. Re-enter standard Stage 2/3 pipeline.

## Track D — Local Hardware, Peripherals, Win32 APIs & ActiveX OCX Controls

When `tree-sitter-vba` or Stage 2 export analysis flags local COM/hardware dependencies (Zebra label printers, RS-232 scales, barcode scanners, proprietary ActiveX OCX grids/scanners, Outlook desktop macros requiring local PSTs):
1. **Classify & Decouple:**
   - **Barcode Scanners:** Standard HID keyboard-wedge scanners work natively in browser inputs / Tabulator without custom drivers.
   - **Label / Thermal Printers (Zebra ZPL, etc.):** Replace local LPT/COM calls with server-generated ZPL/PDF sent to a **network-attached IPP/ZPL print server** via Celery, or browser-triggered print templates.
   - **Serial Scales / Lab Instruments:** Evaluate browser **WebSerial / WebHID APIs** (Chromium-based corporate browser) or deploy a small, signed, OIDC-authenticated **Thin Edge Agent** posting signed readings to the FastAPI endpoint.
   - **Proprietary ActiveX Controls:** Replace with native HTML5/Tabulator/HTMX components or OSI-approved open-source equivalents (`GOV-003`).
2. **Architecture Sign-Off:** Document the decoupling design as an addendum in `MIGRATION_PLAN.md`, obtain Lead Architect + InfoSec approval, and re-enter Stage 4b/4c.

## Mandatory Exit Criteria
- [ ] Remediation track documented in `MIGRATION_PLAN.md` and signed off by Lead Architect (and InfoSec for Tracks B/D).
- [ ] Reusable lessons appended to `docs/06-operations-and-templates/03-findings-and-errata-log.md`.
- [ ] Re-entry into standard Stage 3–5 workflow passing all **5 Factory CI Gates**.
