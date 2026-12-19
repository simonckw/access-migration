---
doc_id: TMPL-01
tier: 4
status: Proposed
owner: Lead Architect
supersedes: []
depends_on:
  - docs/00-governance/02-program-charter-and-triage.md
  - docs/04-factory-tooling/02-manifest-and-mapping-contracts.md
  - docs/05-stage-playbooks/stage-2-export-and-inventory/SKILL.md
ai_load_trigger: Instantiated in Stage 2 as app/domains/<domain>/<slug>/MIGRATION_PLAN.md
ci_gate: scripts/validate_doc_frontmatter.py
---

# Migration Plan Template (`MIGRATION_PLAN.md`)

> Copy this template into `app/domains/<domain>/<slug>/MIGRATION_PLAN.md` during **Stage 2 (`SKILL-02`)** and replace all `<placeholders>`.

## 1. Application Identity & Classification

| Field | Value |
| :--- | :--- |
| **App Slug / Display Name** | `<slug>` / `<Display Name>` |
| **Domain Monolith** | `<finance \| supply_chain \| hr \| compliance \| operations \| sales \| rnd \| general_services>` |
| **Target URL Prefix** | `/apps/<domain>/<slug>/` |
| **Target OceanBase Tenant (Oracle Mode) & Schema** | `<ob_tenant_01..04>` / `ACCESS_<SLUG>` *(Dev Months 1–3: Oracle 23ai Free Docker `FREEPDB1`)* |
| **Archetype & Criticality Tier** | `Archetype <1\|2\|3\|4>` / `<tier_1_sox \| tier_2_operational \| tier_3_departmental>` |
| **Business Owner (`sAMAccountName`)** | `<business_owner_sam>` |
| **Source File Path** | `<\\server\share\db.accdb>` |
| **Compiled / Workgroup Flags** | `.accde`/`.mde`: `<Yes/No>` \| `.mdw`: `<Yes/No>` \| Access 97: `<Yes/No>` |

## 2. Security, Governance & Reporting Declaration (`ASM-01`–`ASM-06`)

- **AD Security Groups:** Admin=`<GRP_ADMIN>`, Editor=`<GRP_EDITOR>`, Viewer=`<GRP_VIEWER>`
- **Row-Level Scoping (`row_level_scoping.enabled`):** `<true | false>` — Rule: `<expression or N/A>`
- **Column Masking (`column_masking`):** `<list of table.col + mask_type, or []>`
- **Reporting Source Layer (`AREA-06`):** `<oceanbase_ro_view | oceanbase_olap_mv | oltp_rowstore>` *(strictly IT-authored in FastAPI; zero Tableau/end-user ad-hoc SQL per `ASM-05`)*
- **Corporate S3 Prefix (`ASM-04`):** `<s3://corp-access-mig/<domain>/<slug>/ (PDFs & cold archive)>`
- **`ASM-01` Confirmation (Zero BLOB / Attachment / OLE Columns):** `<Confirmed — no Attachment/OLE columns present>`

## 3. Data & Table Inventory Summary (`SPEC-01`)

| Legacy Table | `MSysObjects` Type (`1`/`4`/`6`) | Target (`ACCESS_<DB_NAME>.TBL` or `REF_<SOURCE>.TBL` via OMS/ETL/DBLink) | Synthetic PK? | Columnstore? | Special Flags (MVF / Data Macro / `RTRIM` / `'' IS NULL` / Date2) |
| :--- | :---: | :--- | :---: | :---: | :--- |
| `<tblLegacy>` | `1` | `ACCESS_<SLUG>.<TARGET_TBL>` | `<Yes/No>` | `<Yes/No>` | `<None / Details>` |

## 4. Query 4-Lane Routing Plan (`SPEC-03`)

| Legacy Query Name | Lane (`1`–`4`) | Target Artifact | Detected SQL Traps (`TOP`, `DateDiff`, `LIKE`, `First/Last`, `&/+`, `DISTINCTROW`, `PIVOT`, VBA UDF) |
| :--- | :---: | :--- | :--- |
| `<qryExample>` | `1` | `queries.py::get_example` | `<None / Trap details>` |

## 5. VBA Modules, Macros & COM Replacements (`SPEC-06`)

| Legacy Object | Kind (`.bas`/`.cls`/Macro/Data Macro) | Target Location (`services/` or `UI_MACRO_NOTES.md`) | Detected Traps (`Round`, `IIf`, `ByRef`, `Option Base 1`, DAO loops, COM/Win32) |
| :--- | :--- | :--- | :--- |
| `<modCalc>` | `.bas` | `services/domain_service.py` | `<Banker's rounding on tax_calc>` |

## 6. MS Access Startup Behavior, Navigation Pane, Forms & Control Parity Plan (`SPEC-04`)

- **Startup Behavior (`dbs-properties.json -> StartUpForm` & `macros/AutoExec.macro`):**
  - **Landing Form:** `<e.g., Main List (/forms/<startup_form_slug>)>`
  - **Startup Popup / Switchboard / Dialog:** `<e.g., Startup dialog when enabled in settings, or None>` *(Default: preserve legacy startup behavior unless explicitly retired by owner)*
- **100% Legacy Form Disposition (`legacy_exports/forms/*.form`):**
  | Legacy Form Name | `DefaultView` | Target Route / Placement | Disposition (`Standalone` / `Embedded Subform` / `Retired + Rule/Owner Decision`) | Key Legacy Buttons / Controls (verified in `FORM_CONTROL_PARITY.md`) |
  | :--- | :---: | :--- | :--- | :--- |
  | `<frmExample>` | `0` | `/forms/example` | `Standalone` | `Save & New`, `Print`, `E-mail`, `Close` |
- **Navigation Pane Object Exposure (`nav_registry.py` — `SPEC-04` Sec. 1b):**
  - **Tables:** `<list of tables exposed as Tabulator data grids>`
  - **Queries:** `<list of Select/Crosstab result grids & governed Action Query runners>`
  - **Forms:** `<list of bound forms / split forms / startup dialogs>`
  - **Reports:** `<list of IT-authored HTML/Excel/PDF reports>`
  - **Macros:** `<list of user-invocable migrated business macros>`
- **Golden Template Form (Stage 4c Phase 1 — Mandatory Review Stop):** Navigation Pane shell + startup behavior + `FORM_CONTROL_PARITY.md` + `<frmSimpleEntity>` + `<Tabulator data grid>`
- **Bulk-Edit & Excel Workflows Needed:** Tabulator Inline/Bulk Edit (`<Yes/No>`), `openpyxl` Excel Download (`<Yes/No>`), `openpyxl` Excel Upload (`<Yes/No>`)

## 7. IT-Authored Reports Plan (`SPEC-05`)

| Legacy Report Name | Avg / Max Pages | Target Track (`WeasyPrint` / `Typst` / `FastAPI Web + Excel`) | Special Properties (`KeepTogether`, `ForceNewPage`, `RunningSum`, `HideDuplicates`, Landscape) |
| :--- | :---: | :--- | :--- |
| `<rptInvoice>` | `1–5` | `WeasyPrint 70.x` | `Page X of Y`, `RepeatSection` |

## 8. Structured Live Side-by-Side Parity Validation Plan (`TOOL-05`)

> Synthesize this plan from the Migration Factory framework contracts (`ui_shell/`, deterministic `*_gen.py` modes) and this database's specific business logic (`APP_IR.json`, `FORM_CONTROL_PARITY.md`, `queries.py`, `domain_service.py`) so live verification covers **100% of distinct functions** while **avoiding redundant checks across identical generated components**. Finalize and align with the user before Stage 4c/4d/5 live execution, then record outcomes in `app/domains/<domain>/<slug>/LIVE_ACCESS_PARITY.md`.

| Validation Track | Representative Probe(s) | Distinct Functions & Parity Assertions Verified | Deduplicated Components Covered by Probe |
| :--- | :--- | :--- | :--- |
| **1. Shell & Chrome** | Landing shell, Ribbon, QAT, Custom Nav Pane, `/relationships` | Shared `SPEC-07` chrome, Document Tab Bar, QAT Zoom, External Data menu, ERD | All shared layout templates |
| **2. Startup & Identity** | `<frmStartup / frmLogin>` | `AutoExec`/`StartUpForm`, preferences, login/cookie/RBAC, invalid `422` preservation | Startup & session hooks |
| **3. Table Datasheets** | `<1–2 representative tables>` | Tabulator sort/pagination, `FIND-019` partial filter, boolean/rich-text formatters, Excel export/upload | All remaining standard CRUD table grids |
| **4. Saved Queries** | `<representative Lane 1–4 queries>` | VBA-UDF-to-CTE parity, `TOP N`, date-parameterized queries, calculated columns vs. live Access | Remaining simple single-table SELECT queries |
| **5. Forms & Subforms (RO)** | `<1 per layout mode + all complex/tabbed forms>` | Single, hidden-detail split, continuous list, tabbed master-detail, calculated fields, record nav counts | Structurally identical generated form modes |
| **6. Write Workflows & Security** | `<all custom actions, lifecycles, RBAC, ValidationRules>` | Every state-machine transition, `403` vs. `200` privilege gates, `422` validation, `409` concurrency, admin tools + DB re-seed | *(Exhaustive — do not skip unique workflows)* |
| **7. Banded Reports & PDF** | `<1 per report grouping/layout archetype>` | Group breaks, sort order, `Decimal` subtotals/grand totals, Print Preview, `openpyxl`, WeasyPrint/Typst PDF | Structurally identical simple list reports |

- **Explicitly Excluded / Retired From Validation:** `<e.g., ASM-01 excluded Attachment/OLE columns, ASM-05 retired wizards/design templates, FIND-068 skipped empty-PK rows>`

## 9. Open Business Questions & Exception Sign-Offs

| # | Question / Risk | Owner | Target Resolution Date | Status |
| :---: | :--- | :--- | :--- | :--- |
| `1` | `<Confirm whether DateDiff boundary vs. elapsed age is desired on qryTenure>` | `<business_owner_sam>` | `<YYYY-MM-DD>` | `Open` |
