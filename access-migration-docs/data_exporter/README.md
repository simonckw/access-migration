# Bundled MS Access Data Exporter Add-In (`AccessMigrationDataExporter.accda`)

Pre-built MS Access Add-In for exporting **local table data only** (`TableDef.Connect = ""`) into RFC-4180 UTF-8 CSVs + Multi-Valued Field CSVs + `export_summary.json` compatible with `scripts/load_access_data.py` and `scripts/parity_check.py` (zero Admin permissions, zero PowerShell).

## Quick Install (Windows)

1. Copy `AccessMigrationDataExporter.accda` to a local Windows folder (e.g., `C:\access-migration-tools\`) — do not double-click directly over `\\wsl$\`.
2. Right-click → **Properties → Unblock** (if marked from another zone), then **double-click `AccessMigrationDataExporter.accda`** and click **Yes** to install for the current user (`%APPDATA%\Microsoft\AddIns\`).
3. Open any target `.accdb` (or backend `_be.accdb` for split DBs) → click **Database Tools → Add-ins → Export Data for Migration (CSV)**.

- **Full Windows Workstation Setup Guide:** [docs/04-factory-tooling/06-windows-workstation-setup.md](../docs/04-factory-tooling/06-windows-workstation-setup.md) (`TOOL-06`)
- **VBA Source Modules:** [scripts/windows/access_data_exporter_addin/](../scripts/windows/access_data_exporter_addin/)
