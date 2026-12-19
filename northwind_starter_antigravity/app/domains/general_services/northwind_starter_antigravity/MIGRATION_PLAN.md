---
doc_id: MIGRATION-PLAN-NORTHWIND-STARTER-ANTIGRAVITY
tier: 4
status: Active
owner: tbd_owner
supersedes: []
depends_on:
  - docs-ref/00-governance/02-program-charter-and-triage.md
  - docs-ref/04-factory-tooling/02-manifest-and-mapping-contracts.md
  - docs-ref/05-stage-playbooks/stage-2-export-and-inventory/SKILL.md
---

# Migration Plan — Northwind Traders Starter Edition 2.5 (`northwind_starter_antigravity`)

## 1. Application Identity & Classification

| Field | Value |
| :--- | :--- |
| **App Slug / Display Name** | `northwind_starter_antigravity` / `Northwind Traders Starter Edition 2.5` |
| **Domain Monolith** | `general_services` |
| **Target URL Prefix** | `/apps/general_services/northwind_starter_antigravity/` |
| **Target OceanBase Tenant (Oracle Mode) & Schema** | `ob_tenant_01` / `ACCESS_NORTHWIND_STARTER_ANTIGRAVITY` *(Dev Months 1–3: Oracle 23ai Free Docker `FREEPDB1`)* |
| **Archetype & Criticality Tier** | `Archetype 3b` (`migration_manifest.json` integer `3`) / `tier_2_operational` |
| **Business Owner (`sAMAccountName`)** | `tbd_owner` *(deferred per `ASM-06` until Stage 5 production cutover)* |
| **Source File Path** | `legacy_exports/` *(exported from `Northwind_starter_original.accdb` via `msaccess-vcs-addin` v5.1)* |
| **Compiled / Workgroup Flags** | `.accde`/`.mde`: `No` \| `.mdw`: `No` \| Access 97: `No` |

## 2. Security, Governance & Reporting Declaration (`ASM-01`–`ASM-06`)

- **AD Security Groups:** Admin=`GRP_APP_NORTHWIND_STARTER_ANTIGRAVITY_ADMIN`, Editor=`GRP_APP_NORTHWIND_STARTER_ANTIGRAVITY_EDITOR`, Viewer=`GRP_APP_NORTHWIND_STARTER_ANTIGRAVITY_VIEWER` *(dev defaults per `ASM-06`)*
- **Row-Level Scoping (`row_level_scoping.enabled`):** `false` — Rule: `N/A` *(reviewed prior to Stage 5 prod cutover)*
- **Column Masking (`column_masking`):** `[]`
- **Reporting Source Layer (`AREA-06`):** `oceanbase_ro_view` *(strictly IT-authored in FastAPI; zero Tableau/end-user ad-hoc SQL per `ASM-05`)*
- **Corporate S3 Prefix (`ASM-04`):** `s3://corp-access-mig/general_services/northwind_starter_antigravity/`
- **`ASM-01` Confirmation (Zero BLOB / Attachment / OLE Columns):** **Audited Exclusion Applied** — `Employees.Attachments` (`dao_type=101`, `MSysComplexType_Attachment`) explicitly ignored/excluded per user approval and recorded in `ir_overrides.json` (`exclude_columns: ["Employees.Attachments"]`). `analyze_access_export.py --ir-overrides` passes cleanly.

## 3. Data & Table Inventory Summary (`SPEC-01`)

All 9 tables are local MS Access tables (`MSysObjects` Type `1`). Zero split-Access linked tables (`;DATABASE=...`), zero external ODBC tables, zero MVF columns.

| Legacy Table | `MSysObjects` Type | Target (`ACCESS_NORTHWIND_STARTER_ANTIGRAVITY.<TBL>`) | Synthetic PK? | Columnstore? | Special Flags (Data Macro / Validation / Default / `ASM-01`) |
| :--- | :---: | :--- | :---: | :---: | :--- |
| `Customers` | `1` | `ACCESS_NORTHWIND_STARTER_ANTIGRAVITY.CUSTOMERS` | `No` (`CUSTOMER_ID`) | `No` | Table Data Macro (`BeforeChange` audit fields) |
| `Employees` | `1` | `ACCESS_NORTHWIND_STARTER_ANTIGRAVITY.EMPLOYEES` | `No` (`EMPLOYEE_ID`) | `No` | Table Data Macro (`BeforeChange`); `Attachments` excluded (`ASM-01`) |
| `NorthwindFeatures` | `1` | `ACCESS_NORTHWIND_STARTER_ANTIGRAVITY.NORTHWIND_FEATURES` | `No` (`NORTHWIND_FEATURES_ID`) | `No` | Rich-text / lookup reference table |
| `OrderDetails` | `1` | `ACCESS_NORTHWIND_STARTER_ANTIGRAVITY.ORDER_DETAILS` | `No` (`ORDER_DETAIL_ID`) | `No` | Table Data Macro (`BeforeChange`); FK to `ORDERS` & `PRODUCTS` |
| `OrderStatus` | `1` | `ACCESS_NORTHWIND_STARTER_ANTIGRAVITY.ORDER_STATUS` | `No` (`STATUS_ID`) | `No` | Table Data Macro (`BeforeChange`); order lifecycle state lookup |
| `Orders` | `1` | `ACCESS_NORTHWIND_STARTER_ANTIGRAVITY.ORDERS` | `No` (`ORDER_ID`) | `No` | Table Data Macro (`BeforeChange`); ValidationRule `[ShippedDate]>=DateValue([OrderDate]) And [PaidDate]>=DateValue([OrderDate])`; Default `OrderDate=Now()` |
| `Products` | `1` | `ACCESS_NORTHWIND_STARTER_ANTIGRAVITY.PRODUCTS` | `No` (`PRODUCT_ID`) | `No` | Table Data Macro (`BeforeChange`) |
| `SystemSettings` | `1` | `ACCESS_NORTHWIND_STARTER_ANTIGRAVITY.SYSTEM_SETTINGS` | `No` (`SETTING_ID`) | `No` | Holds `TaxRate` (1), `LastResetDate` (4), `ShowWelcome` (5), `FirstTimeProcessingSuccess` (6) |
| `Welcome` | `1` | `ACCESS_NORTHWIND_STARTER_ANTIGRAVITY.WELCOME` | `No` (`ID`) | `No` | Startup welcome & about rich-text content |

## 4. Query 4-Lane Routing Plan (`SPEC-03`)

All 30 legacy queries are Lane 1 OLTP/Operational SQL queries (`queries_gen.py` + `queries.py` custom overrides for the 7 complex/trapped queries).

| Legacy Query Name | Lane | Target Artifact | Detected SQL Traps / Notes |
| :--- | :---: | :--- | :--- |
| `qryActiveCustomers` | `1` | `queries_gen.py` | Clean `SELECT` |
| `qryCustomerList` | `1` | `queries.py` (AI-TODO override) | `AMPERSAND_CONCAT` (`&` -> Oracle `\|\|` / `NULL`-safe concat) |
| `qryCustomerProductSummary` | `1` | `queries_gen.py` | Aggregate summary per customer & product |
| `qryDistinctProductsThisWeek` | `1` | `queries_gen.py` | Date filter on current week |
| `qryEmployeeDetails` | `1` | `queries_gen.py` | Employee detail projection |
| `qryEmployeeList` | `1` | `queries_gen.py` | Clean `SELECT` |
| `qryEmployeeLogin` | `1` | `queries_gen.py` | Employee login / credentials lookup |
| `qryInvoice` | `1` | `queries_gen.py` / `queries.py` | Invoice line + order + customer + employee join |
| `qryOrder` | `1` | `queries_gen.py` | Single order header projection |
| `qryOrderDetails` | `1` | `queries_gen.py` | Order line items with extended price |
| `qryOrderTotal` | `1` | `queries_gen.py` | Aggregated order subtotal/tax/total |
| `qryOrders` | `1` | `queries_gen.py` | Orders list with customer, employee, status, total |
| `qryOrders_MostRecent_Customer` | `1` | `queries.py` (AI-TODO override) | `TOP_N_TIES` (`FETCH FIRST N ROWS WITH TIES` / ordered subquery) |
| `qryOrders_MostRecent_Employee` | `1` | `queries.py` (AI-TODO override) | `TOP_N_TIES` |
| `qryOrders_MostRecent_ModifiedOn` | `1` | `queries.py` (AI-TODO override) | `TOP_N_TIES` |
| `qryOrders_MostRecent_OrderDate` | `1` | `queries.py` (AI-TODO override) | `TOP_N_TIES` |
| `qryProductDetail` | `1` | `queries_gen.py` | Product detail projection |
| `qryProductOrders` | `1` | `queries_gen.py` | Orders referencing a product |
| `qryProducts` | `1` | `queries_gen.py` | Product catalog projection |
| `qrySales_SalesRep` | `1` | `queries_gen.py` | Sales by employee aggregate |
| `qrySales_YTD` | `1` | `queries_gen.py` | YTD sales aggregate |
| `qrySystemSettings` | `1` | `queries_gen.py` | System settings projection |
| `qrycboCustomers` | `1` | `queries_gen.py` | Combo lookup (`CustomerID`, `Company`) |
| `qrycboEmployees` | `1` | `queries_gen.py` | Combo lookup (`EmployeeID`, `FullNameFNLN`) |
| `qrycboOrderStatus` | `1` | `queries_gen.py` | Combo lookup (`StatusID`, `StatusName`) |
| `qrycboProducts` | `1` | `queries_gen.py` | Combo lookup (`ProductID`, `ProductName`) |
| `qryrptEmployeeEmailList` | `1` | `queries_gen.py` | Employee email report source |
| `qryrptEmployeePhoneList` | `1` | `queries_gen.py` | Employee phone report source |
| `qryrptSalesByEmployee` | `1` | `queries.py` (AI-TODO override) | Report source with date/period grouping |
| `qryrptSalesByProduct` | `1` | `queries.py` (AI-TODO override) | Report source with monthly/quarterly product grouping |

## 5. VBA Modules, Macros & COM Replacements (`SPEC-06`)

| Legacy Object | Kind | Target Location | Detected Traps / Notes |
| :--- | :--- | :--- | :--- |
| `modStartup` | `.bas` | `services/domain_service.py` | `DOMAIN_AGGREGATE` (`DLookup`); `GetSystemSetting`, `SaveSystemSetting`, `Get_EmployeeFNLN`, `SetAppTitle`, `Startup` |
| `modOrders` | `.bas` | `services/domain_service.py` | `DOMAIN_AGGREGATE`; `CreateRandomOrders`, `SetDatesToCurrent`, `GetRandom`, `GetRandomCustomerID`, `GetRandomProductID` |
| `modGlobal` | `.bas` | `services/domain_service.py` | `OneTimeProcessing`, `GetWindowsUserName`, `ToAccessDate`, `SetCtrlCurrencyFormat`, `RequeryMainMenu` |
| `modDAO` | `.bas` | `services/domain_service.py` | `ON_ERROR_RESUME_NEXT`; DAO helpers replaced by SQLAlchemy ORM/Core (`GetRandomPkValue`, `HasField`, `HasProperty`) |
| `modTableDataMacro` | `.bas` | `services/domain_service.py` & ORM hooks | `DOMAIN_AGGREGATE`; 6 `BeforeChange` table data macros (`AddedBy/AddedOn/ModifiedBy/ModifiedOn`) enforced centrally in Python/ORM |
| `modFiles` | `.bas` | `services/domain_service.py` | External COM `Scripting.FileSystemObject` -> Python stdlib `pathlib` / in-memory export |
| `modDebug` | `.bas` | `services/domain_service.py` | `NotImplemented` helper |
| `clsErrorHandler` | `.cls` | `services/domain_service.py` | `EAGER_IIF_SWITCH`; replaced by structured Python `logging` + FastAPI exception handling |
| `AutoExec`, `macFilterOrders`, `macMainMenu_UpdateSubs`, `macOrderDetails_SetColor` | `.macro` | `UI_MACRO_NOTES.md`, `router.py`, templates | Startup routing, main menu subform switching, order status color badge & order list filtering |
| `tdmacros/*.xml` (6 tables) | Data Macro | `services/domain_service.py` / CRUD hooks | Automatic `ADDED_BY`, `ADDED_ON`, `MODIFIED_BY`, `MODIFIED_ON` stamping on create/update |

## 6. MS Access Startup Behavior, Navigation Pane, Forms & Control Parity Plan (`SPEC-04`)

- **Startup Behavior (`dbs-properties.json` & `macros/AutoExec.macro`):**
  - **Landing Form:** `frmMainMenu` (`/forms/frm_main_menu`) via `ir_overrides.json` `startup_form`.
  - **Startup Popup / Login Flow:** `AutoExec` opens hidden `frmHidden` and calls `modStartup.Startup()`, which runs `OneTimeProcessing`, shows `frmWelcome` when `SystemSettings.ShowWelcome` (`SettingID=5`) is `-1`, and authenticates the user via `frmLogin` / `frmCredentials` before landing on `frmMainMenu`. Preserved via `frm_welcome` startup preference (`STARTUP_PREFERENCE`) and `/forms/frm_login` / `/forms/frm_credentials`.
- **100% Legacy Form Disposition (`legacy_exports/forms/*.form` — 30 forms):**

| Legacy Form Name | `DefaultView` | Target Route / Placement | Disposition | Key Legacy Buttons / Controls |
| :--- | :---: | :--- | :--- | :--- |
| `_Design` | `0` | N/A | `Retired (ASM-05 — MS Access design-time UI style template, non-runtime)` | Template styling swatches only |
| `frmAbout` | `0` | `/forms/frm_about` | `Standalone` | `Close` |
| `frmAdmin` | `0` | `/forms/frm_admin` | `Standalone` | `System Settings`, `Internet Orders`, `Reset Dates`, `Delete Test Data`, `About Northwind` |
| `frmCredentials` | `0` | `/forms/frm_credentials` | `Standalone` | `Exit`, `Add Me` |
| `frmCustomerDetail` | `0` | `/forms/frm_customer_detail` | `Standalone` | `cmdEmail`, `Click to Map`, `Info`, `Email Customer List`, `Add Customer`, `Delete Customer`; subforms `sfrmCustomerDetail_OrderList`, `sfrmCustomerDetail_ProductList` |
| `frmCustomerList` | `5` (Split) | `/forms/frm_customer_list` | `Standalone` | `Info`, `Show/Hide Fields`, `Create Labels`, `Add Customer` |
| `frmEmployeeDetail` | `5` (Split) | `/forms/frm_employee_detail` | `Standalone` | `cmdEmail`, `Info`, `Add Employee`; subform `sfrmEmployeeDetail_OrderList` |
| `frmHidden` | `0` | `/forms/frm_hidden` | `Retired/Internal (hidden Access close-guard form; no user UI)` | Hidden session helper |
| `frmLogin` | `0` | `/forms/frm_login` | `Standalone` | `Login` |
| `frmMainMenu` | `0` | `/forms/frm_main_menu` | `Standalone (Startup Landing)` | `Orders`, `Add Order`, `Customers`, `Reports`, `Employees`, `Products`, `Admin`, `Northwind Features`, `Learn`, `Info`, `Exit` |
| `frmNorthwindFeatures` | `5` (Split) | `/forms/frm_northwind_features` | `Standalone` | Features reference split form |
| `frmOrderDetails` | `0` | `/forms/frm_order_details` | `Standalone` | `1: Create Invoice`, `2: Ship Order`, `3: Receive Payment`, `4: Close Order`, `Info`, `Add Order`, `Delete Order`; subforms `sfrmOrders_MostRecent`, `sfrmOrderDetails` |
| `frmProductDetail` | `0` | `/forms/frm_product_detail` | `Standalone` | `Info`, `Add Product`, `Delete Product`; subform `sfrmProductDetail_OrderList` |
| `frmStartup` | `0` | `/forms/frm_startup` | `Standalone (Untrusted Trust Center warning preserved for reference)` | Trust Center info message |
| `frmWelcome` | `0` | `/forms/frm_welcome` | `Standalone (Startup Dialog)` | `cmdWatchThisIntro`, `Continue`, `chkShowWelcome` |
| `sfrmAdmin_DeleteTestData` | `0` | Embedded in `frmAdmin` (+ `/forms/sfrm_admin_delete_test_data`) | `Embedded Subform` | `Remove Test Data` |
| `sfrmAdmin_InternetOrders` | `0` | Embedded in `frmAdmin` (+ `/forms/sfrm_admin_internet_orders`) | `Embedded Subform` | `Create` (generates random test orders) |
| `sfrmAdmin_ResetDates` | `0` | Embedded in `frmAdmin` (+ `/forms/sfrm_admin_reset_dates`) | `Embedded Subform` | `Reset Dates` (`SetDatesToCurrent`) |
| `sfrmAdmin_SystemSettings` | `0` | Embedded in `frmAdmin` (+ `/forms/sfrm_admin_system_settings`) | `Embedded Subform` | Edits `SystemSettings` |
| `sfrmCustomerDetail_OrderList` | `0` | Embedded in `frmCustomerDetail` | `Embedded Subform` | Customer orders list |
| `sfrmCustomerDetail_ProductList` | `0` | Embedded in `frmCustomerDetail` | `Embedded Subform` | Customer product summary |
| `sfrmEmployeeDetail_OrderList` | `0` | Embedded in `frmEmployeeDetail` | `Embedded Subform` | Employee orders list |
| `sfrmMainMenu_Learn` | `0` | Embedded in `frmMainMenu` | `Embedded Subform` | `Learn more about Access`, `Access Tech Community`, `Access Forum` |
| `sfrmMainMenu_OrderList` | `0` | Embedded in `frmMainMenu` | `Embedded Subform` | `Info`, order filter controls |
| `sfrmMainMenu_ProductList` | `0` | Embedded in `frmMainMenu` | `Embedded Subform` | `Add Product`, `Export to File`, `Info` |
| `sfrmMainMenu_Reports` | `0` | Embedded in `frmMainMenu` | `Embedded Subform` | Report launcher buttons + `Preview` + `Info` |
| `sfrmOrderDetails` | `0` | Embedded in `frmOrderDetails` | `Embedded Subform` | Order line items CRUD grid |
| `sfrmOrders_ByCustomer` | `0` | Embedded / `/forms/sfrm_orders_by_customer` | `Embedded Subform` | Orders by customer list |
| `sfrmOrders_MostRecent` | `0` | Embedded in `frmOrderDetails` | `Embedded Subform` | Recent orders sidebar switcher |
| `sfrmProductDetail_OrderList` | `2` (Datasheet) | Embedded in `frmProductDetail` | `Embedded Subform` | Product order history datasheet |

- **Navigation Pane Object Exposure (`nav_registry.py`):** Exposes all 9 Tables, 30 Queries, user-facing Forms, 6 operational Reports, and 4 Macros, matching `legacy_exports/nav-pane-groups.json` custom groups.
- **Golden Template Form (Stage 4c Phase 1 — Mandatory Review Stop):** Navigation Pane shell + startup behavior (`frmMainMenu` / `frmWelcome`) + `FORM_CONTROL_PARITY.md` + `frmAbout` / `frmProductDetail` + `Customers` Tabulator data grid.
- **Bulk-Edit & Excel Workflows Needed:** Tabulator Inline/Bulk Edit (`Yes`), `openpyxl` Excel Download (`Yes`), `openpyxl` Excel Upload (`Yes`).

## 7. IT-Authored Reports Plan (`SPEC-05`)

| Legacy Report Name | Avg / Max Pages | Target Track | Special Properties / Notes |
| :--- | :---: | :--- | :--- |
| `_Design` | N/A | `Retired (ASM-05 — design-time template)` | Non-runtime style template |
| `rptInvoice` | `1–2` | `WeasyPrint 70.x + FastAPI Web + Excel` | Parameterized by `OrderID`; invoice header, line items, subtotal, tax (`TaxRate`), grand total |
| `rptSalesByEmployee` | `1–10` | `WeasyPrint 70.x + FastAPI Web + Excel` | Banded grouping by Employee / Month with subtotals & grand total |
| `rptSalesByProduct` | `1–10` | `WeasyPrint 70.x + FastAPI Web + Excel` | Banded grouping by Product / Month with subtotals & grand total |
| `rptSalesByProductQuarterly` | `1–10` | `WeasyPrint 70.x + FastAPI Web + Excel` | Banded grouping by Product / Quarter with subtotals & grand total |
| `rpt_Employee_Email_List` | `1–3` | `WeasyPrint 70.x + FastAPI Web + Excel` | Standard tabular employee email directory |
| `rpt_Employee_Phone_List` | `1–3` | `WeasyPrint 70.x + FastAPI Web + Excel` | Standard tabular employee phone directory |

## 8. Structured Live Side-by-Side Parity Validation Plan (`TOOL-05`)

| Validation Track | Representative Probe(s) | Distinct Functions & Parity Assertions Verified | Deduplicated Components Covered by Probe |
| :--- | :--- | :--- | :--- |
| **1. Shell & Chrome** | Landing shell (`frmMainMenu`), Ribbon, QAT, Custom Nav Pane, `/relationships` | Shared `SPEC-07` chrome, Document Tab Bar, QAT Zoom, External Data menu, ERD | All shared layout templates |
| **2. Startup & Identity** | `frmWelcome`, `frmLogin`, `frmCredentials` | `AutoExec`/`Startup()`, `ShowWelcome` toggle persistence (`SystemSettings` ID 5), employee login selection | Startup & session hooks |
| **3. Table Datasheets** | `Customers`, `Orders` | Tabulator sort/pagination, partial filter, boolean/rich-text formatters, Excel export/upload | All 9 standard CRUD table grids |
| **4. Saved Queries** | `qryCustomerList`, `qryOrders_MostRecent_OrderDate`, `qryOrderTotal`, `qryrptSalesByEmployee`, `qryrptSalesByProduct` | `&` concat, `TOP N` tie ordering, aggregate totals, report projections vs. live Access | Remaining 25 simple SELECT queries |
| **5. Forms & Subforms (RO)** | `frmMainMenu`, `frmCustomerList` (split), `frmCustomerDetail`, `frmOrderDetails`, `frmAdmin`, `frmProductDetail` | Single, split, continuous list, master-detail subform switching, calculated fields, record nav counts | Structurally identical generated form modes |
| **6. Write Workflows & Security** | `frmOrderDetails` (Invoice -> Ship -> Pay -> Close + ValidationRule), `frmCustomerDetail` (Delete guard), `frmAdmin` (Reset Dates, Create Random Orders, Remove Test Data, System Settings) | Every state-machine transition, `422` validation (`ShippedDate`/`PaidDate >= OrderDate`), `409` concurrency, `BeforeChange` audit fields, admin workflows | *(Exhaustive — all custom business workflows)* |
| **7. Banded Reports & PDF** | `rptInvoice`, `rptSalesByEmployee`, `rptSalesByProductQuarterly`, `rpt_Employee_Email_List` | Group breaks, sort order, `Decimal` subtotals/grand totals, Print Preview, `openpyxl`, WeasyPrint PDF | `rptSalesByProduct`, `rpt_Employee_Phone_List` |

- **Explicitly Excluded / Retired From Validation:** `Employees.Attachments` (`ASM-01` audited exclusion per user instruction), `_Design` form & `_Design` report (`ASM-05` design-time templates), `frmHidden` (non-visual Access window-close helper).

## 9. Open Business Questions & Exception Sign-Offs

| # | Question / Risk | Owner | Target Resolution Date | Status |
| :---: | :--- | :--- | :--- | :--- |
| `1` | `ASM-01`: `Employees.Attachments` (`dao_type=101`) | User / Business Owner | `2026-12-19` | **Resolved** — User approved ignoring/excluding `Employees.Attachments` (`ir_overrides.json`) |
| `2` | Production AD groups, business owner `sAMAccountName`, PII/RLS review (`ASM-06`) | InfoSec / Business Owner | `Stage 5 Prod Cutover` | Deferred for Prod (`security_status: "deferred_for_prod"`) |
