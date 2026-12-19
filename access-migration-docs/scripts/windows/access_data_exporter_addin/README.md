# MS Access Migration Data Exporter Add-In (`AccessMigrationDataExporter.accda`)

A generic, reusable **MS Access Add-In (`.accda`)** installed once per user into Microsoft Access (identically to `msaccess-vcs-addin`) so teams can export local table data from **any** MS Access database without PowerShell, VBScript/WSH, local Admin permissions, or modifying the target `.accdb`.

## Capabilities

- **Zero target DB modification & local tables only:** Runs against `CurrentDb` via read-only `dbOpenSnapshot` (works even on compiled `.accde` files). Always exports **local tables only** (`TableDef.Connect = ""`) — skips `MSys*`, `USys*`, `~TMP*`, and all linked tables (split Access backends, ODBC, Excel, SharePoint) so each backend `.accdb` is exported directly once into its own `ACCESS_<NORMALIZED_DB_NAME>` schema (`SPEC-01` Sec. 0).
- **100% parity with `scripts/load_access_data.py` & `scripts/parity_check.py`:**
  - RFC-4180 UTF-8 (no BOM) via late-bound `ADODB.Stream` with 500-row chunked buffering.
  - Culture-invariant formatting (`yyyy-mm-dd hh:nn:ss` dates, dot decimals regardless of Windows locale, `-1`/`0` booleans).
  - Automatically skips `Attachment` (DAO type `101`) and `OLE Object` (DAO type `11`) columns per `ASM-01`.
  - Automatically extracts Multi-Valued Fields (`102..109`) into `<Table>__<Column>.csv`.
  - Writes `export_summary.json` alongside the `<LegacyTable>.csv` files.
- **Double-click HKCU self-installer (`modAddInSetup.bas`):** Copies itself into `%APPDATA%\Microsoft\AddIns\AccessMigrationDataExporter.accda` via `kernel32.dll` (`CopyFileA`) and registers under `HKCU\Software\Microsoft\Office\<version>\Access\Menu Add-ins\Export Data for Migration (CSV)` via `advapi32.dll` — **zero Admin permissions, zero PowerShell, zero `cmd.exe`, zero Add-In Manager**.
- **32-bit & 64-bit Access compatible:** `PtrSafe` VBA7 declarations and zero extra VBA library references beyond default `VBA`, `Access`, and `DAO`.

---

## One-Time Build & Double-Click Install (~60 Seconds Inside MS Access)

1. Open Microsoft Access → create a **Blank desktop database** saved as `C:\staging\AccessMigrationDataExporter.accdb` (close empty `Table1` without saving).
2. Press **`Alt+F11`** → **File → Import File…** → import `modMigrationDataExport.bas` and `modAddInSetup.bas` → click **Debug → Compile**.
3. Press **`Ctrl+G`** (Immediate Window), type `BuildSelfInstaller`, and press **Enter** (creates the `AutoExec` macro). Keep `modAddInSetup` inside the file.
4. Save (`Ctrl+S`), close MS Access, and rename `AccessMigrationDataExporter.accdb` → **`AccessMigrationDataExporter.accda`**.
5. **Double-click `AccessMigrationDataExporter.accda`** → click **Yes** to install for the current user (hold **`Shift`** or click **Cancel** to open for editing later).

---

## Using the Add-In on Any Database

1. Open the target MS Access database (for split databases, open the backend `_be.accdb` directly; hold **`Shift`** to bypass `AutoExec`).
2. Click **Database Tools → Add-ins → Export Data for Migration (CSV)** *(tip: right-click **Add-ins** on the Ribbon → **Add to Quick Access Toolbar** for 1-click access)*.
3. Pick an output folder — all local tables export immediately.
4. Copy the exported `*.csv` files into your workspace's `./data_csv/` folder and run from the workspace root:
   ```bash
   .venv/bin/python load_access_data.py --truncate --verify
   ```
