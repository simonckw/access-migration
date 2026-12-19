# UI Macro Notes — `northwind_starter_antigravity` (`TMPL-03`, Auto-Generated from `APP_IR.json`)

Deterministic classification of standalone `.macro` files and embedded form button macros (`SPEC-06` / `ASM-05`).

## 1. Standalone Macros (`legacy_exports/macros/`)

| Macro Name | Classification | Detected Actions | COM / Policy Flags | Target Disposition |
| :--- | :--- | :--- | :--- | :--- |
| `AutoExec` | `startup` | `OpenForm, RunCode` | None | Map startup navigation to app landing route (`/apps/<domain>/<slug>/`). |
| `macFilterOrders` | `business_workflow` | `SetFilter, SetLocalVar` | None | Port into typed Python service under `services/domain_service.py` + governed `/macros/<slug>` panel. |
| `macMainMenu_UpdateSubs` | `business_workflow` | `OnError, RunCode, SetLocalVar, SetTempVar, SetValue` | None | Port into typed Python service under `services/domain_service.py` + governed `/macros/<slug>` panel. |
| `macOrderDetails_SetColor` | `ui_only` | `SetProperty, StopMacro` | None | Pure UI navigation/control logic — handled via HTMX / Navigation Pane (no backend endpoint). |

## 2. Embedded Form Button Macros (`legacy_exports/forms/*.form`)

| Form | Button Caption | Embedded Actions | COM Traps |
| :--- | :--- | :--- | :--- |
| `frmAbout` | Close | `Close` | None |
| `frmAdmin` | System Settings | `SetValue` | None |
| `frmAdmin` | Internet Orders | `SetValue` | None |
| `frmAdmin` | Reset Dates | `SetValue` | None |
| `frmAdmin` | Delete Test Data | `SetValue` | None |
| `frmAdmin` | About Northwind | `OpenForm` | None |
| `frmCustomerDetail` | Email Customer List | `RunCommand` | None |
| `frmEmployeeDetail` |  | `OnError, SendObject, SetTempVar` | SendObject |
| `frmEmployeeDetail` | Add Employee | `GoToControl, GoToRecord, RunCommand` | None |
| `frmMainMenu` | Orders | `SetValue` | None |
| `frmMainMenu` | Add Order | `OpenForm` | None |
| `frmMainMenu` | Customers | `OpenForm` | None |
| `frmMainMenu` | Reports | `SetValue` | None |
| `frmMainMenu` | Employees | `OpenForm, SetValue, StopMacro` | None |
| `frmMainMenu` | Products | `SetValue` | None |
| `frmMainMenu` | Admin | `OpenForm` | None |
| `frmMainMenu` | Northwind Features | `OpenForm` | None |
| `frmMainMenu` | Learn | `SetValue` | None |
| `frmMainMenu` | Exit | `
, Quit, SetTempVar` | None |
| `frmOrderDetails` | 1: Create Invoice | `MsgBox, OpenReport, RunCode, RunCommand, RunMacro, SetLocalVar, SetValue` | None |
| `frmOrderDetails` | 4: Close Order | `
, MsgBox, RunCode, RunMacro, SetValue` | None |
| `frmOrderDetails` | Add Order | `GoToRecord` | None |
| `frmProductDetail` | Add Product | `
, GoToRecord, MsgBox, OnError, SetLocalVar, SetProperty` | None |
| `frmProductDetail` | Delete Product | `Beep, ClearMacroError, GoToControl, MsgBox, OnError, Requery, RunCommand, SetLocalVar` | None |
| `frmWelcome` | Continue | `
, Close` | None |
| `sfrmMainMenu_ProductList` | Add Product | `
, GoToRecord, OpenForm` | None |
| `sfrmMainMenu_ProductList` | Export to File | `OutputTo` | OutputTo |
| `sfrmMainMenu_Reports` | Monthly Orders per Employee | `SetProperty, SetTempVar` | None |
| `sfrmMainMenu_Reports` | Monthly Orders per Product | `SetProperty, SetTempVar` | None |
| `sfrmMainMenu_Reports` | Quarterly Orders per Product | `SetProperty, SetTempVar` | None |
| `sfrmMainMenu_Reports` | Employee Email List | `SetProperty, SetTempVar` | None |
| `sfrmMainMenu_Reports` | Preview | `OpenReport` | None |
| `sfrmMainMenu_Reports` | Employee Phone List | `SetProperty, SetTempVar` | None |

## 3. Additional `msaccess-vcs-addin` v5.1 Signals (`FIND-051`)

### External COM / ActiveX VBE References (`vbe-references.json`)

- `Scripting` (GUID `{420B2830-E718-11CF-893D-00A0C9054228}`, v1.0)

### Table Data Macros (`tdmacros/` — Port to SQLAlchemy Events / Service Layer)

- `Customers` (`tdmacros/Customers.xml`) — events: BeforeChange
- `Employees` (`tdmacros/Employees.xml`) — events: BeforeChange
- `OrderDetails` (`tdmacros/OrderDetails.xml`) — events: BeforeChange
- `OrderStatus` (`tdmacros/OrderStatus.xml`) — events: BeforeChange
- `Orders` (`tdmacros/Orders.xml`) — events: BeforeChange
- `Products` (`tdmacros/Products.xml`) — events: BeforeChange
