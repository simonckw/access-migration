# Form & Control Parity Audit (`FORM_CONTROL_PARITY.md` — `SPEC-04` Sec. 1c / `FIND-023`)

Application: **Northwind Traders Starter Edition 2.5** (`northwind_starter_antigravity`)
Source Inventory: **30 legacy `.form` files** under `legacy_exports/forms/` + `dbs-properties.json` + `macros/AutoExec.macro`.

## 1. Startup Behavior Parity (`dbs-properties.json` & `AutoExec.macro`)

| Legacy Startup Mechanism | Original MS Access Behavior | Web Re-Implementation | Status |
| :--- | :--- | :--- | :---: |
| `dbs-properties.json -> StartUpForm` | `None` (delegates to `AutoExec`) | Landing redirect configured via `ir_overrides.json` (`startup_form: "frm_main_menu"`) | `Adapted In-Place` |
| `AutoExec.macro` Action 1 | `OpenForm frmHidden` (hidden close-guard) | No hidden desktop window needed in browser | `Explicitly Retired (Web Runtime)` |
| `AutoExec.macro` Action 2 | `OpenForm frmStartup` when `Not CurrentProject.IsTrusted` | Preserved standalone at `/forms/frm_startup` for reference | `In-Place` |
| `AutoExec.macro` Action 3 | `RunCode Startup()` -> `OneTimeProcessing()`, optional `frmWelcome` (`SystemSettings.ShowWelcome = -1`), `frmLogin` / `frmCredentials` -> `frmMainMenu` | `/` redirects to `/forms/frm_main_menu`; `frm_welcome` wired with `STARTUP_PREFERENCE` (`SystemSettings` ID `5`); `frm_login` & `frm_credentials` preserved | `Adapted In-Place` |

## 2. 100% Legacy Form & Interactive Control Disposition (30 / 30 Forms)

| # | Legacy Form (`slug`) | View | Record Source | Control / Button / Subform | Parity Disposition | Target / Implementation Notes |
| :-: | :--- | :---: | :--- | :--- | :---: | :--- |
| 1 | `_Design` (`design`) | Single | Unbound | `cmdCreateInvoice`, `Command198`, `cmdAddOrder`, `CustomerID`, `chkDiscontinued` | `Explicitly Retired (ASM-05)` | MS Access design-time UI swatch/style template; non-runtime |
| 2 | `frmAbout` (`frm_about`) | Single | `Welcome` | `cmdClose` ("Close") | `In-Place` | Golden Template form; closes active Document Tab |
| 3 | `frmAdmin` (`frm_admin`) | Single | Unbound | `cmdSystemSettings`, `cmdInternetOrders`, `cmdResetDates`, `cmdDeleteTestData`, `cmdAbout`; subform `sfrmAdmin` (`sfrmAdmin_SystemSettings`) + live KPI labels (`UpdateSubLabels`) | `In-Place` | Phase 2: HTMX subform switcher swapping `#subform-host-frm_admin` + live counts from `domain_service.get_admin_summary` |
| 4 | `frmCredentials` (`frm_credentials`) | Single | `qryEmployeeLogin` | `cmdAddMe` ("Add Me"), `cmdExit` ("Exit") | `Adapted In-Place` | Adds new employee record bound to `EMPLOYEES`; `Exit` returns to main menu |
| 5 | `frmCustomerDetail` (`frm_customer_detail`) | Single | `qryCustomerList` | `cmdEmail`, `cmdClickToMap`, `cmdInfo`, `cmdEmailList`, `cmdAddCustomer`, `cmdDeleteCustomer`; subforms `sfrmCustomerDetail_OrderList`, `sfrmCustomerDetail_ProductList` | `In-Place` | Phase 2: `cmdDeleteCustomer` calls `domain_service.delete_customer` (blocks if customer has orders); `mailto:` + map link + subforms |
| 6 | `frmCustomerList` (`frm_customer_list`) | Split (`5`) | `qryCustomerList` | `cmdInfo`, `cmdShowHideFields`, `cmdLabelWizard` ("Create Labels"), `cmdAddNew` ("Add Customer"), `txtCustomerID` click | `Adapted In-Place` | Split form with Tabulator grid + detail; `cmdAddNew` opens `frm_customer_detail`; column visibility via Tabulator header menu (`FIND-043`); `Create Labels` adapted to printable address sheet (`ASM-05` no Access wizard) |
| 7 | `frmEmployeeDetail` (`frm_employee_detail`) | Split (`5`) | `qryEmployeeDetails` | `cmdEmail`, `cmdInfo`, `cmdAddEmployee`, `cboTitle`; subform `sfrmEmployeeOrders` (`sfrmEmployeeDetail_OrderList`) | `In-Place` | Split form + employee orders subform + `mailto:` + `Add Employee` |
| 8 | `frmHidden` (`frm_hidden`) | Single | Unbound | *(no user controls)* | `Explicitly Retired (Web Runtime)` | Hidden Access shutdown-guard window |
| 9 | `frmLogin` (`frm_login`) | Single | Unbound | `cboEmployee` ComboBox, `cmdLogin` ("Login") | `Adapted In-Place` | Dev/demo employee switcher cookie + redirect to `frm_main_menu`; prod uses OIDC AD groups (`ASM-06`) |
| 10 | `frmMainMenu` (`frm_main_menu`) | Single | Unbound | `cmdOrders`, `cmdAddOrder`, `cmdCustomers`, `cmdReports`, `cmdEmployees`, `cmdProducts`, `cmdAdmin`, `cmdFeatureMatrix`, `cmdLearn`, `cmdInfo`, `cmdExit`; subform `sfrmMainMenu` (`sfrmMainMenu_OrderList`) + KPI labels (`macMainMenu_UpdateSubs`) | `In-Place` | Golden Template landing form; Phase 2 wires `Orders`/`Reports`/`Products`/`Learn` HTMX subform swaps + live KPI badges |
| 11 | `frmNorthwindFeatures` (`frm_northwind_features`) | Split (`5`) | `NorthwindFeatures` | `txtHelpKeywords` click | `In-Place` | Split form displaying Northwind feature matrix |
| 12 | `frmOrderDetails` (`frm_order_details`) | Single | `qryOrder` | `cmdCreateInvoice` ("1: Create Invoice"), `cmdShipOrder` ("2: Ship Order"), `cmdReceivePayment` ("3: Receive Payment"), `cmdCloseOrder` ("4: Close Order"), `cmdInfo`, `cmdAddOrder`, `cmdDeleteOrder`, `cboCustomerID`, `cboEmployeeID`; subforms `sfrmOrder` (`sfrmOrders_MostRecent`), `sfrmOrderDetails` | `In-Place` | Phase 2: All 4 lifecycle buttons + Delete guard wired to `domain_service` (`invoice_order`, `ship_order`, `receive_payment`, `close_order`, `delete_order`) with `422` validation & `rptInvoice` jump |
| 13 | `frmProductDetail` (`frm_product_detail`) | Single | `qryProductDetail` | `cmdInfo`, `cmdAddProduct`, `cmdDeleteProduct`; subform `ctlProductOrders` (`sfrmProductDetail_OrderList`) | `In-Place` | Phase 2: `cmdDeleteProduct` wired to `domain_service.delete_product` guard + order history datasheet |
| 14 | `frmStartup` (`frm_startup`) | Single | Unbound | *(informational Trust Center text only)* | `In-Place` | Preserved standalone informational page |
| 15 | `frmWelcome` (`frm_welcome`) | Single | `Welcome` | `chkShowWelcome` CheckBox, `cmdWatchThisIntro`, `cmdGetStarted` ("Continue") | `In-Place` | Golden Template dialog; `chkShowWelcome` persists `SystemSettings` ID `5` via `STARTUP_PREFERENCE`; `Continue` navigates to `frm_main_menu` |
| 16 | `sfrmAdmin_DeleteTestData` (`sfrm_admin_delete_test_data`) | Single | Unbound | `cmdRemoveTestData` ("Remove Test Data") | `In-Place` | Phase 2: Wired with confirmation to `domain_service.remove_test_data` (admin role) |
| 17 | `sfrmAdmin_InternetOrders` (`sfrm_admin_internet_orders`) | Single | `qrySystemSettings` | `txtCount` (1–5 validation), `cmdCreate` ("Create") | `In-Place` | Phase 2: Wired to `domain_service.create_random_orders` (1–5 bounds enforced -> `422`) |
| 18 | `sfrmAdmin_ResetDates` (`sfrm_admin_reset_dates`) | Single | Unbound | `cmdResetDates` ("Reset Dates") | `In-Place` | Phase 2: Wired to `domain_service.set_dates_to_current` |
| 19 | `sfrmAdmin_SystemSettings` (`sfrm_admin_system_settings`) | Single | `qrySystemSettings` | Bound `SystemSettings` fields | `In-Place` | Embedded in `frmAdmin` for editing `TaxRate`, `ShowWelcome`, etc. |
| 20 | `sfrmCustomerDetail_OrderList` (`sfrm_customer_detail_order_list`) | Continuous | `qryOrders` | Linked by `CustomerID` -> click opens `frm_order_details` | `In-Place` | Embedded master-detail subform |
| 21 | `sfrmCustomerDetail_ProductList` (`sfrm_customer_detail_product_list`) | Continuous | `qryCustomerProductSummary` | Linked by `CustomerID` | `In-Place` | Embedded master-detail product summary subform |
| 22 | `sfrmEmployeeDetail_OrderList` (`sfrm_employee_detail_order_list`) | Continuous | `qryOrders` | `txtOrderID_Click` -> opens `frm_order_details` | `In-Place` | Embedded master-detail subform |
| 23 | `sfrmMainMenu_Learn` (`sfrm_main_menu_learn`) | Single | Unbound | `cmdLearnMoreAboutAccess`, `cmdFeedback`, `cmdAccessForum` | `In-Place` | External documentation links embedded in `frmMainMenu` |
| 24 | `sfrmMainMenu_OrderList` (`sfrm_main_menu_order_list`) | Continuous | `qryOrders` | `cmdInfo`, order status filter (`macFilterOrders`) | `In-Place` | Default embedded subform on `frmMainMenu` |
| 25 | `sfrmMainMenu_ProductList` (`sfrm_main_menu_product_list`) | Continuous | `qryProducts` | `cmdAddProduct`, `cmdExport` ("Export to File" -> `openpyxl` Excel export), `cmdInfo` | `Adapted In-Place` | `OutputTo` COM call replaced with governed `openpyxl` Excel download (`SPEC-05`) |
| 26 | `sfrmMainMenu_Reports` (`sfrm_main_menu_reports`) | Single | Unbound | `txtStartDate`, `txtEndDate`, `cmdSalesByemployeeReport`, `cmdSalesByProductReportMonthly`, `cmdSalesByProductReportQuarterly`, `cmdEmployeeEmailList`, `cmdEmployeePhoneList`, `cmdPreviewReport`, `cmdInfo` | `In-Place` | Phase 2 / Stage 4d: Report selector passing `start_date`/`end_date` to `/reports/<slug>` |
| 27 | `sfrmOrderDetails` (`sfrm_order_details`) | Continuous | `qryOrderDetails` | `cboProductID` ComboBox + quantity/price line CRUD linked by `OrderID` | `In-Place` | Embedded order line items subform |
| 28 | `sfrmOrders_ByCustomer` (`sfrm_orders_by_customer`) | Continuous | `qryOrders` | `txtOrderID_Click` -> opens `frm_order_details` | `In-Place` | Embedded / standalone filtered orders list |
| 29 | `sfrmOrders_MostRecent` (`sfrm_orders_most_recent`) | Continuous | `qryOrders_MostRecent_OrderDate` | `txtOrderID_Click` -> switches active order on `frm_order_details` | `In-Place` | Embedded recent-orders sidebar in `frmOrderDetails` |
| 30 | `sfrmProductDetail_OrderList` (`sfrm_product_detail_order_list`) | Datasheet (`2`) | `qryProductOrders` | Linked by `ProductID` | `In-Place` | Embedded product order history datasheet |

## 3. Golden Template Review Scope (Phase 1 Sign-Off)

- **Navigation Pane & Shared Shell (`SPEC-07`):** Light theme (`data-theme="light"`), Unified Ribbon (`Home`, `External Data`, `Database Tools`), Document Tab Bar, Custom Northwind Navigation Pane (`cat_northwind_traders_2_5` + Object Type switcher), Read-Only `/relationships` ERD.
- **Startup & Simple Forms:** Landing `/` -> `frm_main_menu`, `frm_welcome` (`ShowWelcome` toggle), `frm_about`.
- **Companion Tabulator Grid:** `/tables/customers` + `/api/tables/customers` (`fitDataFill`, `minWidth`, remote `FIND-019` partial-substring filter, `record_navigation_bar`, External Data Excel download/upload, `422` validation, `409` optimistic locking, CSRF).
