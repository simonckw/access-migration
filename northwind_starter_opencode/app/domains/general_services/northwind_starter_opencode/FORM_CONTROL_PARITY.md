---
doc_id: TMPL-04-FORM-PARITY
tier: 4
status: Proposed
owner: Delivery Squad Lead
supersedes: []
depends_on:
  - docs/03-component-specs/04-forms-datasheets-and-bulk-edits.md
  - docs/04-factory-tooling/03-scaffolder-and-golden-template.md
ai_load_trigger: Instantiated in Stage 4c Phase 1 as FORM_CONTROL_PARITY.md
ci_gate: pytest tests/test_ui_routes.py
---

# Form & Control Parity Audit — `northwind_starter_opencode` (`SPEC-04` / `FIND-023`)

Generated from `legacy_exports/forms/*.form` (30 forms), `dbs-properties.json`, `macros/AutoExec.macro`, `APP_IR.json` and `analyze_access_export.py`. Every legacy `.form` file and every interactive control/event is accounted for below.

## 1. Startup Behavior Audit (`StartUpForm` property + `AutoExec.macro`)

| Source | Legacy Value / Action | Migrated Target | Disposition |
| :--- | :--- | :--- | :--- |
| `dbs-properties.json -> StartUpForm` | Not set (`None`) | Root `/apps/general_services/northwind_starter_opencode/` | `Adapted In-Place` — land on startup dialog `frmWelcome` (`ir_overrides.json` `startup_form`) |
| `AutoExec.macro` step 1 | `OpenForm frmHidden` (Hidden) | `/forms/frm_hidden` | `In-Place` — route preserved; no visible UI |
| `AutoExec.macro` step 2 | `Not IsTrusted -> OpenForm frmStartup` | `/forms/frm_startup` | `In-Place` — route preserved for untrusted-branch informational form; web host is trusted so `Startup()` flow is used |
| `AutoExec.macro` step 3 | `IsTrusted -> RunCode Startup()` | `/` -> `/forms/frm_welcome` -> `/forms/frm_login` -> `/forms/frm_main_menu` | `Adapted In-Place` — startup dialog shown when `SystemSettings.ShowWelcome` is true; OIDC actor replaces `Environ("UserName")` employee lookup; `frm_credentials` remains available for adding an employee |
| `frmWelcome.chkShowWelcome` / `Form_Close` | Save `ShowWelcome` (-1/0) to `SystemSettings` | POST `/forms/frm_welcome` | `In-Place` — checkbox rendered; `_save_startup_welcome_pref` persists `SystemSettings(5)` |
| `frmWelcome.cmdGetStarted` | `Close` modal welcome | Link to `/forms/frm_login` | `In-Place` — Continue closes startup dialog and navigates to login |
| `frmLogin.cmdLogin` | Save login selection + `OpenForm frmMainMenu` | Link to `/forms/frm_main_menu` | `Adapted In-Place` — OIDC identity replaces `TempVars!UserID`; button routes to Main Menu |
| `frmCredentials.cmdAddMe` / `cmdExit` | Save new employee / quit | Form buttons rendered in-place | `Adapted In-Place` (Phase 2: wire Add-Me employee save + Exit behavior) |
| `frmHidden.Form_Unload` | Set `TempVars!Exit` | `/forms/frm_hidden` | `Retired (FIND-036 / Startup rewrite)` — Access temp-var exit flag is obsolete |

## 2. Navigation Pane Object Exposure (`nav_registry.py` / `SPEC-04` Sec. 1b)

- **Default custom category:** `Northwind Traders 2.5` (`cat_northwind_traders_2_5`), with Object Type fallback.
- **Groups exposed:** Admin, Customers, Employees, Main Menu, Orders, Products, Programming, Queries, Reports, Startup, Tables.
- **Counts:** 9 Tables, 30 Queries, 30 Forms (including 15 subforms and startup/dialog forms), 7 Reports, 3 invocable Macros (`mac_filter_orders`, `mac_main_menu_update_subs`, `mac_order_details_set_color`; `AutoExec` is startup-only and intentionally omitted from nav).
- **RBAC:** all nav items min_role `viewer`; mutations require `editor`; destructive admin actions require Phase 2 admin confirmation. Navigation filters via `nav_registry.filter_nav_for_role` and `filter_nav_categories_for_role`.

| Group | Tables | Queries | Forms | Reports | Macros |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Admin | 2: NorthwindFeatures, SystemSettings | 2 | 7 | 0 | 0 |
| Customers | 1: Customers | 3 | 4 | 0 | 0 |
| Employees | 1: Employees | 3 | 2 | 0 | 0 |
| Main Menu | 0: — | 1 | 3 | 0 | 1 |
| Orders | 3: OrderDetails, Orders, OrderStatus | 12 | 9 | 0 | 1 |
| Products | 1: Products | 5 | 4 | 0 | 0 |
| Programming | 0: — | 0 | 1 | 1 | 3 |
| Queries | 0: — | 24 | 0 | 0 | 0 |
| Reports | 0: — | 4 | 1 | 6 | 0 |
| Startup | 1: Welcome | 1 | 6 | 0 | 1 |
| Tables | 9: OrderDetails, OrderStatus, Products, Orders, Employees, Customers, SystemSettings, Welcome, NorthwindFeatures | 0 | 0 | 0 | 0 |

## 3. 100% Legacy Form Disposition Audit (`legacy_exports/forms/*.form`)

| Legacy Form | `.form` File | DefaultView | RecordSource / Resolved Table | Target Route | Disposition |
| :--- | :---: | :---: | :--- | :--- | :--- |
| `_Design` | `forms/_Design.form` | `0` | — | `/forms/design` (yes) | Standalone (design-template artifact; preserved provisionally) |
| `frmAbout` | `forms/frmAbout.form` | `0` | Welcome (table: welcome) | `/forms/frm_about` (yes) | Standalone |
| `frmAdmin` | `forms/frmAdmin.form` | `0` | — | `/forms/frm_admin` (yes) | Standalone |
| `frmCredentials` | `forms/frmCredentials.form` | `0` | qryEmployeeLogin (table: employees) | `/forms/frm_credentials` (yes) | Startup Dialog / Standalone (OIDC fallback add-employee) |
| `frmCustomerDetail` | `forms/frmCustomerDetail.form` | `0` | qryCustomerList (table: customers) | `/forms/frm_customer_detail` (yes) | Standalone |
| `frmCustomerList` | `forms/frmCustomerList.form` | `5` | qryCustomerList (table: customers) | `/forms/frm_customer_list` (yes) | Standalone |
| `frmEmployeeDetail` | `forms/frmEmployeeDetail.form` | `5` | qryEmployeeDetails (table: employees) | `/forms/frm_employee_detail` (yes) | Standalone |
| `frmHidden` | `forms/frmHidden.form` | `0` | — | `/forms/frm_hidden` (yes) | Standalone (hidden helper; no visible UI) |
| `frmLogin` | `forms/frmLogin.form` | `0` | — | `/forms/frm_login` (yes) | Startup Dialog / Standalone (post-welcome login) |
| `frmMainMenu` | `forms/frmMainMenu.form` | `0` | — | `/forms/frm_main_menu` (yes) | Standalone |
| `frmNorthwindFeatures` | `forms/frmNorthwindFeatures.form` | `5` | NorthwindFeatures (table: northwind_features) | `/forms/frm_northwind_features` (yes) | Standalone |
| `frmOrderDetails` | `forms/frmOrderDetails.form` | `0` | qryOrder | `/forms/frm_order_details` (yes) | Standalone |
| `frmProductDetail` | `forms/frmProductDetail.form` | `0` | qryProductDetail (table: products) | `/forms/frm_product_detail` (yes) | Standalone |
| `frmStartup` | `forms/frmStartup.form` | `0` | — | `/forms/frm_startup` (yes) | Startup / Standalone (untrusted-branch informational form; preserved) |
| `frmWelcome` | `forms/frmWelcome.form` | `0` | Welcome (table: welcome) | `/forms/frm_welcome` (yes) | Startup Dialog / Standalone (popup; startup landing form) |
| `sfrmAdmin_DeleteTestData` | `forms/sfrmAdmin_DeleteTestData.form` | `0` | — | `/forms/sfrm_admin_delete_test_data` (yes) | Embedded Subform (host: frmAdmin) |
| `sfrmAdmin_InternetOrders` | `forms/sfrmAdmin_InternetOrders.form` | `0` | qrySystemSettings (table: system_settings) | `/forms/sfrm_admin_internet_orders` (yes) | Embedded Subform (host: frmAdmin) |
| `sfrmAdmin_ResetDates` | `forms/sfrmAdmin_ResetDates.form` | `0` | — | `/forms/sfrm_admin_reset_dates` (yes) | Embedded Subform (host: frmAdmin) |
| `sfrmAdmin_SystemSettings` | `forms/sfrmAdmin_SystemSettings.form` | `0` | qrySystemSettings (table: system_settings) | `/forms/sfrm_admin_system_settings` (yes) | Embedded Subform (host: frmAdmin) |
| `sfrmCustomerDetail_OrderList` | `forms/sfrmCustomerDetail_OrderList.form` | `0` | qryOrders (table: order_status) | `/forms/sfrm_customer_detail_order_list` (yes) | Embedded Subform (host: frmCustomerDetail) |
| `sfrmCustomerDetail_ProductList` | `forms/sfrmCustomerDetail_ProductList.form` | `0` | qryCustomerProductSummary | `/forms/sfrm_customer_detail_product_list` (yes) | Embedded Subform (host: frmCustomerDetail) |
| `sfrmEmployeeDetail_OrderList` | `forms/sfrmEmployeeDetail_OrderList.form` | `0` | qryOrders (table: order_status) | `/forms/sfrm_employee_detail_order_list` (yes) | Embedded Subform (host: frmEmployeeDetail) |
| `sfrmMainMenu_Learn` | `forms/sfrmMainMenu_Learn.form` | `0` | — | `/forms/sfrm_main_menu_learn` (yes) | Embedded Subform (host: frmMainMenu) |
| `sfrmMainMenu_OrderList` | `forms/sfrmMainMenu_OrderList.form` | `0` | qryOrders (table: order_status) | `/forms/sfrm_main_menu_order_list` (yes) | Embedded Subform (host: frmMainMenu) |
| `sfrmMainMenu_ProductList` | `forms/sfrmMainMenu_ProductList.form` | `0` | qryProducts (table: products) | `/forms/sfrm_main_menu_product_list` (yes) | Embedded Subform (host: frmMainMenu) |
| `sfrmMainMenu_Reports` | `forms/sfrmMainMenu_Reports.form` | `0` | — | `/forms/sfrm_main_menu_reports` (yes) | Embedded Subform (host: frmMainMenu) |
| `sfrmOrderDetails` | `forms/sfrmOrderDetails.form` | `0` | qryOrderDetails (table: order_details) | `/forms/sfrm_order_details` (yes) | Embedded Subform (host: frmOrderDetails) |
| `sfrmOrders_ByCustomer` | `forms/sfrmOrders_ByCustomer.form` | `0` | qryOrders (table: order_status) | `/forms/sfrm_orders_by_customer` (yes) | Standalone |
| `sfrmOrders_MostRecent` | `forms/sfrmOrders_MostRecent.form` | `0` | qryOrders_MostRecent_OrderDate | `/forms/sfrm_orders_most_recent` (yes) | Embedded Subform (host: frmOrderDetails) |
| `sfrmProductDetail_OrderList` | `forms/sfrmProductDetail_OrderList.form` | `2` | qryProductOrders | `/forms/sfrm_product_detail_order_list` (yes) | Embedded Subform (host: frmProductDetail) |

## 4. Interactive Control, Button, Subform & Tab Parity Inventory

Every `CommandButton`, `ComboBox`, `CheckBox`, `Subform`, `TabCtl` page and calculated control detected in the 30 `.form` files is listed with its migrated disposition. `In-Place` = rendered in original form/header position with working behavior; `Adapted In-Place` = rendered in-place with web/typed-service equivalent; `Explicitly Retired` = not migrated with rule/decision reference.

| Form | Control / Event | Type | Legacy Behavior / Event | Target Implementation | Disposition |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `_Design` | `cmdCreateInvoice` | CommandButton (Workflow Button) | OnClick: Workflow Button | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `_Design` | `Command198` | CommandButton (Header Button) | OnClick: Header Button | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `_Design` | `cmdAddOrder` | CommandButton (Header Button) | OnClick: Header Button | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `_Design` | `CustomerID` | ComboBox | ComboBox ControlSource=(unbound) | Select control `customer_id` (lookup `customers`) | In-Place |
| `_Design` | `chkDiscontinued` | CheckBox | CheckBox ControlSource=Discontinued | Checkbox `discontinued` rendered | Adapted In-Place (design template field; Phase 2) |
| `_Design` | `txtModified` | Calculated TextBox | =RecordModifiedString([AddedBy],[AddedOn],[ModifiedBy],[ModifiedOn]) | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `_Design` | Page `Product Vendors` | TabCtl Page | Multi-page TabCtl | Tab panel rendered via `MigShell.activateTab` / `data-mig-tab-panel` | In-Place (design-template preserved; Phase 2 dynamic tab behavior) |
| `_Design` | Page `Customer Orders` | TabCtl Page | Multi-page TabCtl | Tab panel rendered via `MigShell.activateTab` / `data-mig-tab-panel` | In-Place (design-template preserved; Phase 2 dynamic tab behavior) |
| `_Design` | Page `Purchase Orders` | TabCtl Page | Multi-page TabCtl | Tab panel rendered via `MigShell.activateTab` / `data-mig-tab-panel` | In-Place (design-template preserved; Phase 2 dynamic tab behavior) |
| `_Design` | Page `Stock Takes` | TabCtl Page | Multi-page TabCtl | Tab panel rendered via `MigShell.activateTab` / `data-mig-tab-panel` | In-Place (design-template preserved; Phase 2 dynamic tab behavior) |
| `frmAbout` | `cmdClose` | CommandButton (Close) | OnClick: Close [Close] | Close tab / navigate -> `/forms/frm_hidden` | In-Place |
| `frmAdmin` | `cmdSystemSettings` | CommandButton (System Settings) | OnClick: System Settings [SetValue] | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmAdmin` | `cmdInternetOrders` | CommandButton (Internet Orders) | OnClick: Internet Orders [SetValue] | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmAdmin` | `cmdResetDates` | CommandButton (Reset Dates) | OnClick: Reset Dates [SetValue] | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmAdmin` | `cmdDeleteTestData` | CommandButton (Delete Test Data) | OnClick: Delete Test Data [SetValue] | Form POST -> delete endpoint + confirm | In-Place — domain_service guard + confirmation |
| `frmAdmin` | `cmdAbout` | CommandButton (About Northwind) | OnClick: About Northwind [OpenForm] | HTMX form link -> `/forms/frm_about` | In-Place |
| `frmAdmin` | `sfrmAdmin` | Subform | `sfrmAdmin_SystemSettings` master=— child=— | HTMX embedded subform -> `/forms/sfrm_admin_system_settings?embedded=1` | In-Place |
| `frmCredentials` | `cmdExit` | CommandButton (Exit) | OnClick: Exit | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmCredentials` | `cmdAddMe` | CommandButton (Add Me) | OnClick: Add Me | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmCustomerDetail` | `cmdEmail` | CommandButton () | OnClick:  | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmCustomerDetail` | `cmdClickToMap` | CommandButton (Click to Map) | OnClick: Click to Map | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmCustomerDetail` | `cmdInfo` | CommandButton (Info) | OnClick: Info | Anchor -> https://support.microsoft.com/office/northwind-2-0-starter-edition-customers-2cf0c7b1-fe43-4abe-95ad-d8b142378cae | In-Place |
| `frmCustomerDetail` | `cmdEmailList` | CommandButton (Email Customer List) | OnClick: Email Customer List [RunCommand] | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmCustomerDetail` | `cmdAddCustomer` | CommandButton (Add Customer) | OnClick: Add Customer | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmCustomerDetail` | `cmdDeleteCustomer` | CommandButton (Delete Customer) | OnClick: Delete Customer | Form POST -> delete endpoint + confirm | In-Place — domain_service guard + confirmation |
| `frmCustomerDetail` | `lblDetailHeaderCustomerOrders` | Calculated TextBox | ="Orders for " & [CustomerName] | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `frmCustomerDetail` | `lblDetailHeaderCustomerProducts` | Calculated TextBox | ="Products for " & [CustomerName] | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `frmCustomerDetail` | `txtModified` | Calculated TextBox | =IIf(Nz([AddedBy],")>","Added by " & [AddedBy],") & IIf(Nz([AddedOn],0)>0," on " & [AddedOn] & ";",") & IIf(Nz([ModifiedBy],")>"," Last changed by " & [ModifiedBy],") & IIf(Nz([ModifiedOn],0)>0," on " & [ModifiedOn],") | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `frmCustomerDetail` | `sfrmCustomerDetail_OrderList` | Subform | `sfrmCustomerDetail_OrderList` master=CustomerID child=CustomerID | HTMX embedded subform -> `/forms/sfrm_customer_detail_order_list?embedded=1` | In-Place |
| `frmCustomerDetail` | `sfrmCustomerDetail_ProductList` | Subform | `sfrmCustomerDetail_ProductList` master=CustomerID child=CustomerID | HTMX embedded subform -> `/forms/sfrm_customer_detail_product_list?embedded=1` | In-Place |
| `frmCustomerList` | `cmdInfo` | CommandButton (Info) | OnClick: Info | Anchor -> https://support.microsoft.com/office/northwind-2-0-starter-edition-customers-2cf0c7b1-fe43-4abe-95ad-d8b142378cae | In-Place |
| `frmCustomerList` | `cmdShowHideFields` | CommandButton (Show/Hide Fields) | OnClick: Show/Hide Fields | MigShell.toggleColumnChooser | In-Place |
| `frmCustomerList` | `cmdLabelWizard` | CommandButton (Create Labels) | OnClick: Create Labels | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmCustomerList` | `cmdAddNew` | CommandButton (Add Customer) | OnClick: Add Customer | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmEmployeeDetail` | `cmdEmail` | CommandButton () | OnClick:  [OnError, SendObject, SetTempVar] | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmEmployeeDetail` | `cmdInfo` | CommandButton (Info) | OnClick: Info | Anchor -> https://support.microsoft.com/office/northwind-2-0-starter-edition-employees-44cad006-c6ed-4561-bc5c-a42b535b2b8c | In-Place |
| `frmEmployeeDetail` | `cmdAddEmployee` | CommandButton (Add Employee) | OnClick: Add Employee [GoToControl, GoToRecord, RunCommand] | Link -> `/forms/frm_employee_detail?mode=new` | In-Place |
| `frmEmployeeDetail` | `lblRecentOrders` | Calculated TextBox | ="Recent Orders for " & [FullNameFNLN] | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `frmEmployeeDetail` | `cboTitle` | ComboBox | ComboBox ControlSource=Title | Select control `title` | In-Place |
| `frmEmployeeDetail` | `Text194` | Calculated TextBox | =IIf(Nz([AddedBy],")>","Added by " & [AddedBy],") & IIf(Nz([AddedOn],0)>0," on " & [AddedOn] & ";",") & IIf(Nz([ModifiedBy],")>"," Last changed by " & [ModifiedBy],") & IIf(Nz([ModifiedOn],0)>0," on " & [ModifiedOn],") | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `frmEmployeeDetail` | `sfrmEmployeeOrders` | Subform | `sfrmEmployeeDetail_OrderList` master=EmployeeID child=EmployeeID | HTMX embedded subform -> `/forms/sfrm_employee_detail_order_list?embedded=1` | In-Place |
| `frmLogin` | `cmdLogin` | CommandButton (Login) | OnClick: Login | HTMX form link -> `/forms/frm_main_menu` | In-Place |
| `frmLogin` | `cboEmployee` | ComboBox | ComboBox ControlSource=(unbound) | Select control `cbo_employee` (lookup `employees`) | Adapted In-Place — POST login sets HttpOnly `mig_employee_id` cookie |
| `frmMainMenu` | `cmdOrders` | CommandButton (Orders) | OnClick: Orders [SetValue] | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmMainMenu` | `cmdAddOrder` | CommandButton (Add Order) | OnClick: Add Order [OpenForm] | HTMX form link -> `/forms/frm_order_details` | In-Place |
| `frmMainMenu` | `cmdCustomers` | CommandButton (Customers) | OnClick: Customers [OpenForm] | HTMX form link -> `/forms/frm_customer_list` | In-Place |
| `frmMainMenu` | `cmdReports` | CommandButton (Reports) | OnClick: Reports [SetValue] | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmMainMenu` | `cmdEmployees` | CommandButton (Employees) | OnClick: Employees [OpenForm, SetValue, StopMacro] | HTMX form link -> `/forms/frm_employee_detail` | In-Place |
| `frmMainMenu` | `cmdProducts` | CommandButton (Products) | OnClick: Products [SetValue] | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmMainMenu` | `cmdAdmin` | CommandButton (Admin) | OnClick: Admin [OpenForm] | HTMX form link -> `/forms/frm_admin` | In-Place |
| `frmMainMenu` | `cmdFeatureMatrix` | CommandButton (Northwind Features) | OnClick: Northwind Features [OpenForm] | HTMX form link -> `/forms/frm_northwind_features` | In-Place |
| `frmMainMenu` | `cmdLearn` | CommandButton (Learn) | OnClick: Learn [SetValue] | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmMainMenu` | `cmdInfo` | CommandButton (Info) | OnClick: Info | Anchor -> https://support.microsoft.com/office/northwind-2-0-starter-edition-680fb3f0-48c5-4fa7-a789-a2f9b941015f | In-Place |
| `frmMainMenu` | `cmdExit` | CommandButton (Exit) | OnClick: Exit [ , Quit, SetTempVar] | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmMainMenu` | `sfrmMainMenu` | Subform | `sfrmMainMenu_OrderList` master=— child=— | HTMX embedded subform -> `/forms/sfrm_main_menu_order_list?embedded=1` | In-Place |
| `frmOrderDetails` | `cmdCreateInvoice` | CommandButton (1: Create Invoice) | OnClick: 1: Create Invoice [MsgBox, OpenReport, RunCode, RunCommand, RunMacro, SetLocalVar, SetValue] | Report link -> `/reports/rpt_invoice/print` | In-Place |
| `frmOrderDetails` | `cmdShipOrder` | CommandButton (2: Ship Order) | OnClick: 2: Ship Order | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmOrderDetails` | `cmdReceivePayment` | CommandButton (3: Receive Payment) | OnClick: 3: Receive Payment | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `frmOrderDetails` | `cmdCloseOrder` | CommandButton (4: Close Order) | OnClick: 4: Close Order [ , MsgBox, RunCode, RunMacro, SetValue] | Close tab / navigate -> `/forms/frm_hidden` | In-Place |
| `frmOrderDetails` | `cmdInfo` | CommandButton (Info) | OnClick: Info | Anchor -> https://support.microsoft.com/office/northwind-2-0-starter-edition-orders-fc9fb4fc-e2b6-47f8-b934-0d2e04f6116e | In-Place |
| `frmOrderDetails` | `cmdAddOrder` | CommandButton (Add Order) | OnClick: Add Order [GoToRecord] | Link -> `/forms/frm_order_details?mode=new` | In-Place |
| `frmOrderDetails` | `cmdDeleteOrder` | CommandButton (Delete Order) | OnClick: Delete Order | Form POST -> delete endpoint + confirm | In-Place — domain_service guard + confirmation |
| `frmOrderDetails` | `cboCustomerID` | ComboBox | ComboBox ControlSource=CustomerID | Select control `customer_id` (lookup `customers`) | In-Place |
| `frmOrderDetails` | `cboEmployeeID` | ComboBox | ComboBox ControlSource=EmployeeID | Select control `employee_id` (lookup `employees`) | In-Place |
| `frmOrderDetails` | `txtModified` | Calculated TextBox | =IIf(Nz([AddedBy],")>","Added by " & [AddedBy],") & IIf(Nz([AddedOn],0)>0," on " & [AddedOn] & ";",") & IIf(Nz([ModifiedBy],")>"," Last changed by " & [ModifiedBy],") & IIf(Nz([ModifiedOn],0)>0," on " & [ModifiedOn],") | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `frmOrderDetails` | `sfrmOrder` | Subform | `sfrmOrders_MostRecent` master=— child=— | HTMX embedded subform -> `/forms/sfrm_orders_most_recent?embedded=1` | In-Place |
| `frmOrderDetails` | `sfrmOrderDetails` | Subform | `sfrmOrderDetails` master=OrderID child=OrderID | HTMX embedded subform -> `/forms/sfrm_order_details?embedded=1` | In-Place |
| `frmProductDetail` | `cmdInfo` | CommandButton (Info) | OnClick: Info | Anchor -> https://support.microsoft.com/office/northwind-2-0-starter-edition-products-e439ac0c-5f0f-4d3c-a485-87f842f29daf | In-Place |
| `frmProductDetail` | `cmdAddProduct` | CommandButton (Add Product) | OnClick: Add Product [ , GoToRecord, MsgBox, OnError, SetLocalVar, SetProperty] | Link -> `/forms/frm_product_detail?mode=new` | In-Place |
| `frmProductDetail` | `cmdDeleteProduct` | CommandButton (Delete Product) | OnClick: Delete Product [Beep, ClearMacroError, GoToControl, MsgBox, OnError, Requery, RunCommand, SetLocalVar] | Form POST -> delete endpoint + confirm | In-Place — domain_service guard + confirmation |
| `frmProductDetail` | `txtOrderLabel` | Calculated TextBox | ="Orders for " & Nz([ProductName],"this product") | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `frmProductDetail` | `txtModified` | Calculated TextBox | =IIf(Nz([AddedBy],")>","Added by " & [AddedBy],") & IIf(Nz([AddedOn],0)>0," on " & [AddedOn] & ";",") & IIf(Nz([ModifiedBy],")>"," Last changed by " & [ModifiedBy],") & IIf(Nz([ModifiedOn],0)>0," on " & [ModifiedOn],") | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `frmProductDetail` | `ctlProductOrders` | Subform | `sfrmProductDetail_OrderList` master=ProductID child=ProductID | HTMX embedded subform -> `/forms/sfrm_product_detail_order_list?embedded=1` | In-Place |
| `frmWelcome` | `cmdWatchThisIntro` | CommandButton () | OnClick:  | Anchor -> https://support.microsoft.com/office/northwind-2-0-starter-edition-680fb3f0-48c5-4fa7-a789-a2f9b941015f | In-Place |
| `frmWelcome` | `cmdGetStarted` | CommandButton (Continue) | OnClick: Continue [ , Close] | Close tab / navigate -> `/forms/frm_login` | In-Place |
| `frmWelcome` | `chkShowWelcome` | CheckBox | CheckBox ControlSource=ShowWelcome | Checkbox `show_welcome` persisted | In-Place |
| `sfrmAdmin_DeleteTestData` | `cmdRemoveTestData` | CommandButton (Remove Test Data) | OnClick: Remove Test Data | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `sfrmAdmin_InternetOrders` | `cmdCreate` | CommandButton (Create) | OnClick: Create | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `sfrmAdmin_ResetDates` | `cmdResetDates` | CommandButton (Reset Dates) | OnClick: Reset Dates | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `sfrmCustomerDetail_OrderList` | `txtOrderCount` | Calculated TextBox | =Count(*) | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `sfrmCustomerDetail_ProductList` | `txtProductCount` | Calculated TextBox | =Count(*) | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `sfrmMainMenu_Learn` | `cmdLearnMoreAboutAccess` | CommandButton (Learn more about Access) | OnClick: Learn more about Access | Anchor -> https://support.microsoft.com/en-us/office/access-video-training-a5ffb1ef-4cc4-4d79-a862-e2dda6ef38e6 | In-Place |
| `sfrmMainMenu_Learn` | `cmdFeedback` | CommandButton (Access  Tech Community) | OnClick: Access  Tech Community | Anchor -> https://techcommunity.microsoft.com/t5/access/ct-p/Access_Cat | In-Place |
| `sfrmMainMenu_Learn` | `cmdAccessForum` | CommandButton (Access  Forum) | OnClick: Access  Forum | Anchor -> https://answers.microsoft.com/en-us/msoffice/forum/msoffice_access | In-Place |
| `sfrmMainMenu_OrderList` | `cmdInfo` | CommandButton (Info) | OnClick: Info | Anchor -> https://support.microsoft.com/office/northwind-2-0-starter-edition-orders-fc9fb4fc-e2b6-47f8-b934-0d2e04f6116e | In-Place |
| `sfrmMainMenu_OrderList` | `txtCountOfOrders` | Calculated TextBox | =Count([OrderID]) | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `sfrmMainMenu_OrderList` | `txtSumOfOrders` | Calculated TextBox | =Sum([OrderTotal]) | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `sfrmMainMenu_ProductList` | `cmdAddProduct` | CommandButton (Add Product) | OnClick: Add Product [ , GoToRecord, OpenForm] | HTMX form link -> `/forms/frm_product_detail` | In-Place |
| `sfrmMainMenu_ProductList` | `cmdExport` | CommandButton (Export to File) | OnClick: Export to File [OutputTo] | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `sfrmMainMenu_ProductList` | `cmdInfo` | CommandButton (Info) | OnClick: Info | Anchor -> https://support.microsoft.com/office/northwind-2-0-starter-edition-products-e439ac0c-5f0f-4d3c-a485-87f842f29daf | In-Place |
| `sfrmMainMenu_ProductList` | `txtSumSold` | Calculated TextBox | =Sum([QtySold]) | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `sfrmMainMenu_ProductList` | `txtSumSoldWeek` | Calculated TextBox | =Sum([SoldThisWeek]) | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `sfrmMainMenu_ProductList` | `txtTotalCount` | Calculated TextBox | =Count([ProductID]) | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `sfrmMainMenu_Reports` | `cmdInfo` | CommandButton (Info) | OnClick: Info | Anchor -> https://support.microsoft.com/office/northwind-2-0-starter-edition-680fb3f0-48c5-4fa7-a789-a2f9b941015f | In-Place |
| `sfrmMainMenu_Reports` | `cmdSalesByemployeeReport` | CommandButton (Monthly Orders per Employee) | OnClick: Monthly Orders per Employee [SetProperty, SetTempVar] | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `sfrmMainMenu_Reports` | `cmdSalesByProductReportMonthly` | CommandButton (Monthly Orders per Product) | OnClick: Monthly Orders per Product [SetProperty, SetTempVar] | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `sfrmMainMenu_Reports` | `cmdSalesByProductReportQuarterly` | CommandButton (Quarterly Orders per Product) | OnClick: Quarterly Orders per Product [SetProperty, SetTempVar] | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `sfrmMainMenu_Reports` | `cmdEmployeeEmailList` | CommandButton (Employee Email List) | OnClick: Employee Email List [SetProperty, SetTempVar] | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `sfrmMainMenu_Reports` | `cmdPreviewReport` | CommandButton (Preview) | OnClick: Preview [OpenReport] | Report link -> `/reports/temp_vars_report_name/print` | Adapted In-Place — report links wired in form |
| `sfrmMainMenu_Reports` | `cmdEmployeePhoneList` | CommandButton (Employee Phone List) | OnClick: Employee Phone List [SetProperty, SetTempVar] | Rendered button (UI_MACRO_NOTES target; see Phase 2 disposition) | Adapted In-Place (Phase 2 wired) |
| `sfrmOrderDetails` | `cboProductID` | ComboBox | ComboBox ControlSource=ProductID | Select control `product_id` (lookup `products`) | In-Place |
| `sfrmOrderDetails` | `txtPrice` | Calculated TextBox | =[txtQuantity]*[txtUnitPrice] | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |
| `sfrmOrderDetails` | `txtTotalPrice` | Calculated TextBox | =Sum([Quantity]*[UnitPrice]) | Read-only placeholder (`&mdash;`; Phase 2 computed expression evaluator) | Adapted In-Place (Phase 2 expression evaluation) |

## 5. Form Code-Behind Event Audit (`forms/*.cls` / `modules/*` procedures)

| Module | Procedure | Classification | Traps | Migrated Target | Disposition |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `frmAdmin` | `Form_Open` | backend_service | None | `services/domain_service.py` (`frm_admin_form_open`) | Adapted In-Place (typed Python service port + golden tests) |
| `frmAdmin` | `UpdateSubLabels` | backend_service | None | `services/domain_service.py` (`frm_admin_update_sub_labels`) | Adapted In-Place (typed Python service port + golden tests) |
| `frmCredentials` | `cmdAddMe_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmCredentials` | `cmdExit_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmCredentials` | `Form_Load` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmCustomerDetail` | `cmdAddCustomer_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmCustomerDetail` | `cmdClickToMap_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmCustomerDetail` | `cmdDeleteCustomer_Click` | backend_service | None | `services/domain_service.py` (`frm_customer_detail_cmd_delete_customer`) | Adapted In-Place (typed Python service port + golden tests) |
| `frmCustomerDetail` | `cmdEmail_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmCustomerDetail` | `Form_AfterDelConfirm` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmCustomerDetail` | `Form_AfterInsert` | backend_service | None | `services/domain_service.py` (`frm_customer_detail_form_after_insert`) | Adapted In-Place (typed Python service port + golden tests) |
| `frmCustomerDetail` | `Form_BeforeDelConfirm` | backend_service | None | `services/domain_service.py` (`frm_customer_detail_form_before_del_conf`) | Adapted In-Place (typed Python service port + golden tests) |
| `frmCustomerDetail` | `Form_Close` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmCustomerDetail` | `Form_Current` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmCustomerDetail` | `Form_Delete` | backend_service | None | `services/domain_service.py` (`frm_customer_detail_form_delete`) | Adapted In-Place (typed Python service port + golden tests) |
| `frmCustomerDetail` | `Form_Load` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmCustomerDetail` | `txtWebsite_DblClick` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmCustomerList` | `cmdAddNew_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmCustomerList` | `cmdLabelWizard_Click` | ui_event | ON_ERROR_RESUME_NEXT | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmCustomerList` | `cmdShowHideFields_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmCustomerList` | `txtCustomerID_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmEmployeeDetail` | `Form_AfterDelConfirm` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmEmployeeDetail` | `Form_AfterInsert` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmEmployeeDetail` | `Form_Close` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmEmployeeDetail` | `Form_Current` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmLogin` | `cmdLogin_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmLogin` | `Form_Load` | backend_service | None | `services/domain_service.py` (`frm_login_form_load`) | Adapted In-Place (typed Python service port + golden tests) |
| `frmLogin` | `Form_Unload` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmNorthwindFeatures` | `txtHelpKeywords_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmOrderDetails` | `cmdDeleteOrder_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmOrderDetails` | `cmdReceivePayment_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmOrderDetails` | `cmdShipOrder_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmOrderDetails` | `RequeryOrdersList` | backend_service | None | `services/domain_service.py` (`frm_order_details_requery_orders_list`) | Adapted In-Place (typed Python service port + golden tests) |
| `frmWelcome` | `Form_Close` | ui_event | IIF_EAGER_EVAL | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `frmWelcome` | `Form_Open` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `sfrmAdmin_DeleteTestData` | `cmdRemoveTestData_Click` | backend_service | DAO_RECORDSET_LOOP | `services/domain_service.py` (`sfrm_admin_delete_test_data_cmd_remove_t`) | Adapted In-Place (typed Python service port + golden tests) |
| `sfrmAdmin_InternetOrders` | `cmdCreate_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `sfrmAdmin_InternetOrders` | `txtCount_BeforeUpdate` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `sfrmAdmin_ResetDates` | `cmdResetDates_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `sfrmEmployeeDetail_OrderList` | `txtOrderID_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `sfrmOrders_ByCustomer` | `txtOrderID_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |
| `sfrmOrders_MostRecent` | `txtOrderID_Click` | ui_event | None | `UI_MACRO_NOTES.md` / HTMX UI event (Stage 4c) | Adapted In-Place (UI event; Phase 2 wiring) |

## 6. Golden Template Selection & Phase 1 Review Scope

- **Golden Template Form:** `frmNorthwindFeatures` (`/forms/frm_northwind_features`) — simplest bound split form; 5 legacy fields (`ItemName`, `Description`, `Navigation`, `LearnMore`, `HelpKeywords`), no CommandButtons; rendered as original canvas header/body + Tabulator datasheet pane bound to `/api/tables/northwind_features`.
- **Companion Tabulator Data Grid:** `NorthwindFeatures` (`/tables/northwind_features`) — Tabulator remote grid with `record_navigation_bar`, inline editing, filters, and Tabulator simple theme.
- **Startup Dialog:** `frmWelcome` (`/forms/frm_welcome`) — startup landing route, legacy Welcome canvas, `Show Welcome` checkbox persisted to `SystemSettings`, Continue routes to `frmLogin`.
- **Navigation Pane:** full `Northwind Traders 2.5` custom category plus Object Type fallback via `nav_registry.py` and `ui_shell/base.html`.
- **Phase 2 (after App Platform Lead sign-off):** wire remaining custom buttons/macros (`frmMainMenu` subform switchers, admin actions, `frmCredentials.AddMe`, `frmOrderDetails` ship/payment/close actions, `frmCustomerList` label wizard), expression/computed readonly controls, and remaining master-detail subform interactions; full list captured in Sections 4–5 above.
