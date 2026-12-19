# Bundled `msaccess-vcs-addin` (`Version_Control.accda`)

Pre-built **MS Access Version Control Add-In** (`joyfullservice/msaccess-vcs-addin` v5.1, MIT) for exporting uncompiled `.accdb`/`.mdb` databases into deterministic, Git-diffable source files (`tbldefs/`, `queries/`, `forms/`, `reports/`, `macros/`, `modules/`, `relations/`, `nav-pane-groups.json`, `dbs-properties.json`, `vbe-references.json`, `themes/`, `images/`).

## Quick Install (Windows)

1. Copy `Version_Control.accda` to a local Windows folder (e.g., `C:\access-migration-tools\`) — do not run directly over `\\wsl$\`.
2. Right-click → **Properties → Unblock** (if marked from another zone), then **double-click `Version_Control.accda`** → click **Enable Content** → click **Install** (or run silently via `MSACCESS.EXE "C:\access-migration-tools\Version_Control.accda" /cmd INSTALL SILENT`).
3. Open a **disposable copy** of the target `.accdb` (hold **`Shift`** to bypass `AutoExec`) → **Version Control** Ribbon tab → **Export Source**, then scrub secrets into `legacy_exports/` via `python3 scripts-ref/scrub_legacy_secrets.py --scrub ...`.

- **Full Windows Workstation Setup Guide:** [docs/04-factory-tooling/06-windows-workstation-setup.md](../docs/04-factory-tooling/06-windows-workstation-setup.md) (`TOOL-06`)
- **Extraction & Scrubbing Spec:** [docs/04-factory-tooling/01-extraction-and-secret-scrubbing.md](../docs/04-factory-tooling/01-extraction-and-secret-scrubbing.md) (`TOOL-01`)
