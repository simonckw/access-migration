# Migration Plan — Northwind Traders Starter Edition 2.5 (`northwind_starter_opencode`)

## 1. Application Identity & Scope

| Field | Value |
| :--- | :--- |
| **Database Slug / Display Name** | `northwind_starter_opencode` / `Northwind Traders Starter Edition 2.5` |
| **Domain** | `general_services` |
| **Target URL Prefix** | `/apps/general_services/northwind_starter_opencode/` |
| **Target OceanBase Tenant (Oracle Mode) & Schema** | `ob_tenant_01` / `ACCESS_NORTHWIND_STARTER_OPENCODE` *(Dev Months 1–3: Oracle 23ai Free Docker `FREEPDB1`)* |
| **Archetype & Criticality Tier** | `Archetype 3b` / `tier_2_operational` |
| **Business Owner (`sAMAccountName`)** | `tbd_owner` *(deferred per `ASM-06`)* |
| **Legacy Export Path** | `legacy_exports/` (`msaccess-vcs-addin` v5.1, scrubbed, 252 files) |
| **CSV Data Staging** | `./data_csv/` — 9 local tables (234 rows total) exported via `AccessMigrationDataExporter.accda` |
| **Compiled / Workgroup Flags** | `.accde`/`.mde`: No \| `.mdw`: No \| Access 97: No |

## 2. Security, Governance & Reporting Declaration (`ASM-01`–`ASM-06`)

- **Security Status:** `deferred_for_prod` (`AUTH_MODE=dev_bypass` in dev/test; production RBAC/PII/RLS review deferred to Stage 5 per `ASM-06`).
- **AD Security Groups (dev defaults):** Admin=`GRP_APP_NORTHWIND_STARTER_OPENCODE_ADMIN`, Editor=`GRP_APP_NORTHWIND_STARTER_OPENCODE_EDITOR`, Viewer=`GRP_APP_NORTHWIND_STARTER_OPENCODE_VIEWER`.
- **Row-Level Scoping:** `false` (no legacy RLS rule detected) — **Column Masking:** `[]`.
- **Reporting Source Layer (`AREA-06`):** `oltp_rowstore` with WeasyPrint 70.x PDF delivery and `openpyxl` Excel export/import (strictly IT-authored in FastAPI; zero end-user ad-hoc SQL per `ASM-05`).
- **Corporate S3 Prefix (`ASM-04`):** `s3://corp-access-mig/general_services/northwind_starter_opencode/` (PDFs & cold archive).
- **`ASM-01` Confirmation:** `Employees.Attachments` (`MSysComplexType_Attachment`, skipped by CSV exporter) is excluded via `ir_overrides.json` `exclude_columns` per owner-confirmed precedent (`FIND-046`). `analyze_access_export.py --ir-overrides app/domains/general_services/northwind_starter_opencode/ir_overrides.json` reports the audited exclusion separately and passes `ASM-01` (`FIND-070`); the column is dropped from `APP_IR.json` / `SCHEMA_MAPPING.json` / `models_gen.py`.
- **External COM Reference:** `Scripting` (`{420B2830-...}`, `vbe-references.json`) — replaced with documented Python/stdlib equivalents (no Windows COM at runtime).

## 3. Data & Table Inventory (`SPEC-01`)

All 9 local tables (`0` split-Access, `0` external-ODBC, `0` MVF, `0` AppendOnly) plus `AUDIT_FIELD_LOG` migrate into `ACCESS_NORTHWIND_STARTER_OPENCODE` via Alembic (`migrations/`) and `load_access_data.py` with identity sequence sync:

| Legacy Table | Rows | Target Table | Synthetic PK | Columnstore | Special Flags |
| :--- | ---: | :--- | :---: | :---: | :--- |
| `Customers` | 8 | `CUSTOMERS` | No | No | Data macro `BeforeChange` |
| `Employees` | 11 | `EMPLOYEES` | No | No | `Attachments` excluded (`ASM-01`); `BeforeChange` audit macro |
| `NorthwindFeatures` | 34 | `NORTHWIND_FEATURES` | No | No | None |
| `OrderDetails` | 90 | `ORDER_DETAILS` | No | No | Data macro `BeforeChange` |
| `OrderStatus` | 5 | `ORDER_STATUS` | No | No | Data macro `BeforeChange` |
| `Orders` | 38 | `ORDERS` | No | No | Data macro `BeforeChange` |
| `Products` | 43 | `PRODUCTS` | No | No | Data macro `BeforeChange` |
| `SystemSettings` | 4 | `SYSTEM_SETTINGS` | No | No | Startup preference row (`SettingID=5` in legacy usage) |
| `Welcome` | 1 | `WELCOME` | No | No | Rich-text welcome copy |

## 4. Query 4-Lane Routing Plan (`SPEC-03`)

All 30 legacy queries route to **Lane 1** (operational/reporting SQL); 7 require AI/manual Oracle rewrite (`qryCustomerList` `&` concat; `qryOrders_MostRecent_*` `TOP N WITH TIES`/form params; `qryrptSalesByEmployee`/`qryrptSalesByProduct` form params). All others transpile deterministically; custom `PlainText()` UDF becomes Python HTML-strip.

| Legacy Query | Lane | Detected Traps / Needs Rewrite |
| :--- | :---: | :--- |
| `qryActiveCustomers`, `qryCustomerProductSummary`, `qryDistinctProductsThisWeek`, `qryEmployeeDetails`, `qryEmployeeList`, `qryEmployeeLogin`, `qryInvoice`, `qryOrder`, `qryOrderDetails`, `qryOrderTotal`, `qryOrders`, `qryProductDetail`, `qryProductOrders`, `qryProducts`, `qrySales_SalesRep`, `qrySales_YTD`, `qrySystemSettings`, `qrycboCustomers`, `qrycboEmployees`, `qrycboOrderStatus`, `qrycboProducts`, `qryrptEmployeeEmailList`, `qryrptEmployeePhoneList` | 1 | None (deterministic Oracle transpile) |
| `qryCustomerList` | 1 | `AMPERSAND_CONCAT` (AI rewrite) |
| `qryOrders_MostRecent_Customer` | 1 | `TOP_N_TIES`, `FORM_PARAM_REF` (AI rewrite) |
| `qryOrders_MostRecent_Employee` | 1 | `TOP_N_TIES`, `FORM_PARAM_REF` (AI rewrite) |
| `qryOrders_MostRecent_ModifiedOn` | 1 | `TOP_N_TIES` (AI rewrite) |
| `qryOrders_MostRecent_OrderDate` | 1 | `TOP_N_TIES` (AI rewrite) |
| `qryrptSalesByEmployee` | 1 | `FORM_PARAM_REF` (AI rewrite) |
| `qryrptSalesByProduct` | 1 | `FORM_PARAM_REF` (AI rewrite) |

## 5. VBA Modules, Macros & COM Replacements (`SPEC-06`)

- **Modules (`1,151 LOC`, 8 files, 69 procedures):** `modDAO`, `modDebug`, `modFiles`, `modGlobal`, `modOrders`, `modStartup`, `modTableDataMacro`, `clsErrorHandler` (36 backend procedures to port in Stage 4b into `services/domain_service.py`). Traps: `EAGER_IIF_SWITCH` (`clsErrorHandler`, `frmWelcome`), `ON_ERROR_RESUME_NEXT` (`modDAO`, `frmCustomerList`), `DOMAIN_AGGREGATE` (`modOrders`, `modStartup`, `modTableDataMacro`, `frmAdmin`, `frmCustomerDetail`), COM `Scripting` reference, DAO loops/`SetDatesToCurrent`/`CreateRandomOrders`.
- **Macros (4):** `AutoExec` (startup: `OpenForm frmHidden`, `OpenForm frmStartup` when untrusted, `RunCode Startup()` when trusted), `macFilterOrders` (business workflow), `macMainMenu_UpdateSubs` (business workflow), `macOrderDetails_SetColor` (UI-only → `UI_MACRO_NOTES.md`).
- **Table Data Macros (6, `tdmacros/*.xml`):** `BeforeChange` audit rules on `Customers`, `Employees`, `OrderDetails`, `OrderStatus`, `Orders`, `Products` → `apply_table_data_macro_audit`.

## 6. Startup, Navigation Pane, Forms (30/30) & Control Parity (`SPEC-04`)

- **Startup Behavior:** `dbs-properties.json` has no `StartUpForm`; `AutoExec` opens `frmHidden` + `frmStartup` and calls `Startup()` which selects the landing form (`frmWelcome` startup dialog with persisted `Show Welcome` preference on `SystemSettings`, then `frmLogin`, then `frmMainMenu`).
- **Navigation Pane:** Preserves custom `Northwind Traders 2.5` category/groups from `nav-pane-groups.json` (`Admin`, `Orders`, `Customers`, `Employees`, `Products`, `Reports`, etc.) in `nav_registry.py`.
- **Form Dispositions (30/30 `.form`):**
  - **Standalone / Dialogs (15):** `frmWelcome`, `frmLogin`, `frmStartup`, `frmHidden`, `frmMainMenu`, `frmAbout`, `frmAdmin`, `frmCredentials`, `frmCustomerList`, `frmCustomerDetail`, `frmEmployeeDetail`, `frmNorthwindFeatures`, `frmOrderDetails`, `frmProductDetail`, `_Design` (design template — **Retired per `ASM-05`**).
  - **Embedded Subforms (15):** `sfrmAdmin_DeleteTestData`, `sfrmAdmin_InternetOrders`, `sfrmAdmin_ResetDates`, `sfrmAdmin_SystemSettings`, `sfrmCustomerDetail_OrderList`, `sfrmCustomerDetail_ProductList`, `sfrmEmployeeDetail_OrderList`, `sfrmMainMenu_Learn`, `sfrmMainMenu_OrderList`, `sfrmMainMenu_ProductList`, `sfrmMainMenu_Reports`, `sfrmOrderDetails`, `sfrmOrders_ByCustomer`, `sfrmOrders_MostRecent`, `sfrmProductDetail_OrderList`.
  - Full control/button/event inventory is generated into `FORM_CONTROL_PARITY.md` during Stage 4c.
- **Golden Template Stop (Stage 4c Phase 1):** Navigation Pane shell + startup/login flow + `FORM_CONTROL_PARITY.md` + representative split form (`frmOrderDetails`) + Tabulator data grid.
- **Bulk/Excel Workflows:** Tabulator inline/bulk edit (`Yes`), `openpyxl` Excel download (`Yes`), `openpyxl` Excel upload (`Yes`).

## 7. IT-Authored Reports Plan (`SPEC-05`)

| Legacy Report | Layout | Source Query | Track |
| :--- | :--- | :--- | :--- |
| `rptInvoice` | Standard | `qryInvoice` | WeasyPrint 70.x + Excel |
| `rptSalesByEmployee` | Banded | `qryrptSalesByEmployee` | WeasyPrint 70.x + Excel |
| `rptSalesByProduct` | Banded | `qryrptSalesByProduct` | WeasyPrint 70.x + Excel |
| `rptSalesByProductQuarterly` | Banded | `qryrptSalesByProduct` | WeasyPrint 70.x + Excel |
| `rpt_Employee_Email_List` | Banded | `qryrptEmployeeEmailList` | WeasyPrint 70.x + Excel |
| `rpt_Employee_Phone_List` | Banded | `qryrptEmployeePhoneList` | WeasyPrint 70.x + Excel |
| `_Design` | Template | — | Retired per `ASM-05` |

## 8. Structured Live Side-by-Side Parity Validation Plan (`TOOL-05`)

| Validation Track | Representative Probes | Distinct Functions / Assertions | Deduplicated Coverage |
| :--- | :--- | :--- | :--- |
| **1. Shell & Chrome** | Landing shell, Nav Pane custom groups, `/relationships` | `SPEC-07` chrome, document tabs, QAT zoom, ERD | All shared layout templates |
| **2. Startup & Identity** | `frmWelcome` → `frmLogin` → `frmMainMenu` | `AutoExec`/`Startup()`, `Show Welcome` preference persistence, employee login cookie, RBAC | Startup/session hooks |
| **3. Table Datasheets** | `Customers`, `Orders` | Tabulator sort/filter/pagination, boolean/rich-text, Excel download/upload, `AUDIT_FIELD_LOG` | All 9 standard CRUD grids |
| **4. Saved Queries** | `qryOrders_MostRecent_*`, `qryCustomerList`, `qryrptSalesByProduct` | `TOP N WITH TIES`, `&` concat, form-param binding, custom UDF replacement | All Lane-1 queries |
| **5. Forms & Subforms** | `frmMainMenu`, `frmOrderDetails`, `frmCustomerDetail`, `frmProductDetail`, `frmEmployeeDetail` | Split/continuous layouts, subform master-detail FKs, calculated fields, rich text/images | All structurally identical generated modes |
| **6. Write Workflows & Security** | Order Ship/Payment/Close, Admin reset/cleanup, delete cascades | State transitions, `403`/`200` gates, `422` validation, `409` optimistic locking, `BeforeChange` audit macros | Exhaustive unique workflows |
| **7. Reports & PDF** | `rptInvoice`, `rptSalesByEmployee`, `rptSalesByProduct`, phone/email lists | Group breaks, totals, Print Preview, `openpyxl`, WeasyPrint PDF | All 7 reports |

- **Explicitly Excluded / Retired:** `Employees.Attachments` (`ASM-01`), `_Design` form/report templates and Label Wizard actions (`ASM-05`), Windows COM `Scripting` (`vbe-references.json`).

## 9. Open Business Questions & Exception Sign-Offs

| # | Question / Risk | Owner | Target Resolution Date | Status |
| :---: | :--- | :--- | :--- | :--- |
| 1 | Confirm `Employees.Attachments` exclusion (empty/unused in source; CSV exporter skipped it) | `tbd_owner` | Stage 5 cutover | `Deferred (FIND-046 precedent)` |
| 2 | Confirm production AD groups, RLS/masking settings (`ASM-06` dev defaults active) | `tbd_owner` | Stage 5 cutover | `Open (deferred)` |
| 3 | Upstream `analyze_access_export.py` ASM-01 exclusion allowlist gap (`FIND-017B`) | Factory maintainers | Resolved | `Promoted (FIND-070)` |
| 4 | Upstream `generate_from_ir.py` ruff `I001` on long-slug generated test import lines | Factory maintainers | Resolved | `Promoted (FIND-070)` |
