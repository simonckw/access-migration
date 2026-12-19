---
doc_id: TOOL-06
tier: 3
status: Proposed
owner: QA / Tooling Lead
supersedes: []
depends_on:
  - docs/00-governance/03-oss-license-and-security-policy.md
  - docs/04-factory-tooling/01-extraction-and-secret-scrubbing.md
  - docs/04-factory-tooling/05-live-access-ui-parity-windows-mcp.md
ai_load_trigger: Windows workstation onboarding (pre-Stage 2 setup, bundled .accda add-ins, WSL2 mirrored networking, and windows-mcp AI Access verification)
ci_gate: scripts/validate_doc_frontmatter.py
---

# TOOL-06 — Complete Windows Workstation Setup Guide (Add-Ins, WSL2 Networking & AI Live Access Control)

This guide covers the **complete one-time Windows host setup** required to run the MS Access Migration Factory end to end:

1. **`msaccess_vcs_addin/Version_Control.accda`** — Exports MS Access objects (tables, queries, forms, reports, macros, VBA modules, relations, Navigation Pane groups, themes, images) into deterministic Git-diffable files (`Stage 2`).
2. **`data_exporter/AccessMigrationDataExporter.accda`** — Exports **local table data only** into RFC-4180 UTF-8 CSVs + Multi-Valued Field CSVs compatible with `scripts/load_access_data.py` (`Stage 3`).
3. **WSL2 Mirrored Networking** — Bridges `127.0.0.1` seamlessly between Windows and WSL2 (Ubuntu) so AI agents in WSL2 reach Windows MCP servers and Windows browsers reach local FastAPI dev servers.
4. **`windows-mcp` + `opencv-python` + AI MCP Client Config** — Enables AI coding agents (Antigravity, OpenCode) running in WSL2 to visually inspect and operate a live Microsoft Access instance on Windows to verify every form, subform, query, and report side-by-side (`TOOL-05`).

> **Bundled Binaries in This Repository:** Both pre-built MS Access Add-Ins are committed directly in the central repo so engineers do not need to build them from source:
> - `msaccess_vcs_addin/Version_Control.accda` *(MIT — `joyfullservice/msaccess-vcs-addin` v5.1)*
> - `data_exporter/AccessMigrationDataExporter.accda` *(built from `scripts/windows/access_data_exporter_addin/`)*

---

## Prerequisites (Windows 10 / 11 Host)

| Requirement | Purpose | Notes |
| :--- | :--- | :--- |
| **Microsoft Access** (Microsoft 365 / 2016–2024, 32-bit or 64-bit) | Runs both `.accda` add-ins and opens disposable `.accdb`/`.mdb` reference copies | Both bundled `.accda` files support 32-bit and 64-bit VBA7 (`PtrSafe`). |
| **WSL2 (Ubuntu)** + **Docker Desktop** (WSL2 backend) | Runs the Python FastAPI re-implementation, deterministic IR compiler, Oracle 23ai Free Docker (`:1521`), and Valkey (`:6379`) | Keep all migration workspaces inside the Linux filesystem (`~/access-migration/`) for fast I/O and valid symlinks. |
| **Windows Python 3.10+** (native Windows install, not WSL Python) | Hosts the `windows-mcp` server on the Windows desktop session | Verify with `python --version` in Windows PowerShell. |

---

## Step 1 — Stage Both Bundled `.accda` Add-Ins on Local Windows Disk

Do **not** double-click `.accda` files directly over a `\\wsl$\...` UNC network path, because Microsoft Access blocks VBA macros/add-ins executed from untrusted network shares. Copy both bundled files from the central repo to a local Windows folder first (e.g., `C:\access-migration-tools\`) and clear any Mark-of-the-Web zone block:

```powershell
# Run in Windows PowerShell (adjust distro name if not Ubuntu)
$ToolsDir = "C:\access-migration-tools"
New-Item -ItemType Directory -Force -Path $ToolsDir | Out-Null

# Copy from WSL central repo (replace <wsl_user> with your Linux username)
Copy-Item "\\wsl.localhost\Ubuntu\home\<wsl_user>\access-migration\access-migration-docs\msaccess_vcs_addin\Version_Control.accda" "$ToolsDir\"
Copy-Item "\\wsl.localhost\Ubuntu\home\<wsl_user>\access-migration\access-migration-docs\data_exporter\AccessMigrationDataExporter.accda" "$ToolsDir\"

# Unblock files if downloaded or copied across security zones
Unblock-File -Path "$ToolsDir\Version_Control.accda" -ErrorAction SilentlyContinue
Unblock-File -Path "$ToolsDir\AccessMigrationDataExporter.accda" -ErrorAction SilentlyContinue
```

### Recommended Microsoft Access Trust Center Setup (One-Time)
1. Open **Microsoft Access** → **File → Options → Trust Center → Trust Center Settings… → Trusted Locations**.
2. Click **Add new location…** and add both:
   - `%APPDATA%\Microsoft\AddIns\` *(where installed add-ins reside)*
   - `C:\staging\` *(or the local folder where you keep disposable `.accdb` copies for export and live verification)*
3. Under **Trust Center Settings → Macro Settings**, ensure macros are allowed in Trusted Locations (default **Disable VBA macros with notification** works seamlessly once Trusted Locations are configured).

---

## Step 2 — Install `msaccess_vcs_addin/Version_Control.accda` (Source & Schema Exporter)

`Version_Control.accda` (`msaccess-vcs-addin` v5.1) exports the complete structure of any uncompiled `.accdb`/`.mdb` into deterministic text/XML/JSON files (`tbldefs/`, `queries/`, `forms/`, `reports/`, `macros/`, `modules/`, `relations/`, `nav-pane-groups.json`, `dbs-properties.json`, `vbe-references.json`, `themes/`, `images/`).

### One-Time Installation
- **Interactive Install (Recommended for developer workstations):**
  1. Double-click `C:\access-migration-tools\Version_Control.accda`.
  2. If Microsoft Access shows a yellow **Security Warning** bar, click **Enable Content**.
  3. Click **Install** when prompted by the `msaccess-vcs-addin` installer (copies to `%APPDATA%\Microsoft\AddIns\` and adds the **Version Control** Ribbon tab to Microsoft Access).
- **Silent / Unattended Install (for automated Windows Build Runners):**
  ```powershell
  MSACCESS.EXE "C:\access-migration-tools\Version_Control.accda" /cmd INSTALL SILENT
  ```

### Exporting a Database for Stage 2
Always export from a **disposable local copy** (never open a shared production `.accdb` directly):
- **Interactive:** Open the copy in MS Access (hold **`Shift`** to bypass `AutoExec`) → **Version Control** tab → **Export Source** (use export format **5.1.0** with **Decode conditional formatting to JSON** enabled).
- **Automated Script (`TOOL-01`):**
  ```powershell
  .\scripts\windows\export_access_vcs.ps1 -SourceDb "C:\staging\MyApp.accdb" -OutputDir "C:\raw_exports\my_app" -TimeoutSeconds 300
  ```
- **Next (in WSL2):** Scrub secrets into your workspace's `legacy_exports/` before Git commit or AI inspection (`TOOL-01` Sec. 3):
  ```bash
  python3 scripts-ref/scrub_legacy_secrets.py --scrub /mnt/c/raw_exports/my_app --out legacy_exports/
  python3 scripts-ref/scrub_legacy_secrets.py --check legacy_exports/
  ```

---

## Step 3 — Install `data_exporter/AccessMigrationDataExporter.accda` (Local-Table CSV Data Exporter)

`AccessMigrationDataExporter.accda` is a zero-Admin, zero-PowerShell MS Access Add-In (source under `scripts/windows/access_data_exporter_addin/`) that exports **local tables only** (`TableDef.Connect = ""`) in RFC-4180 UTF-8 (no BOM), automatically skipping `Attachment`/`OLE` columns (`ASM-01`), extracting Multi-Valued Fields into `<Table>__<Column>.csv`, and emitting `export_summary.json` for `scripts/load_access_data.py`.

### One-Time Installation (~10 Seconds, Zero Admin Required)
1. Double-click `C:\access-migration-tools\AccessMigrationDataExporter.accda`.
2. If prompted by the yellow **Security Warning** bar, click **Enable Content**.
3. Click **Yes** in the self-installer prompt — it copies itself into `%APPDATA%\Microsoft\AddIns\AccessMigrationDataExporter.accda` and registers under `HKCU\Software\Microsoft\Office\<version>\Access\Menu Add-ins\Export Data for Migration (CSV)`.
   *(To inspect or edit the add-in later, hold **`Shift`** while double-clicking it or click **Cancel**.)*

### Exporting Table Data for Stage 3 ETL
1. Open the target `.accdb` / `.accde` in MS Access *(for split databases, open the **backend** `_be.accdb` directly; hold **`Shift`** to bypass `AutoExec`)*.
2. Click **Database Tools → Add-ins → Export Data for Migration (CSV)** *(tip: right-click **Add-ins** → **Add to Quick Access Toolbar** for 1-click access)*.
3. Pick an output folder (e.g., `C:\staging\<database_name>_csv`).
4. Copy the exported `*.csv` files into your WSL workspace's gitignored `./data_csv/` directory and load + verify parity in one command:
   ```bash
   cp /mnt/c/staging/<database_name>_csv/*.csv ~/access-migration/<database_name>/data_csv/
   cd ~/access-migration/<database_name>
   .venv/bin/python load_access_data.py --truncate --verify
   ```

---

## Step 4 — Enable WSL2 Mirrored Networking (Windows ↔ WSL2 Bridge)

Mirrored networking lets WSL2 AI agents connect directly to Windows `127.0.0.1:9000` (`windows-mcp`) and lets Windows desktop browsers open `http://localhost:8000/...` (FastAPI dev server) without firewall hacks.

1. Create or edit **`%USERPROFILE%\.wslconfig`** on Windows (e.g., `C:\Users\<windows_user>\.wslconfig`):
   ```ini
   [wsl2]
   networkingMode=mirrored
   ```
2. Restart WSL from Windows PowerShell to apply the change:
   ```powershell
   wsl --shutdown
   ```
3. Re-open your WSL2 Ubuntu terminal and verify Docker Desktop / WSL2 restarted cleanly.

---

## Step 5 — Set Up `windows-mcp` So AI Can Operate & Verify Live MS Access (`TOOL-05`)

To let your AI coding agent visually capture screenshots, inspect the UI Automation control tree, navigate forms/subforms/reports in the live original MS Access database, and compare them against the FastAPI re-implementation (`TOOL-05`):

### 5a. Install `windows-mcp` and `opencv-python` on Windows
In **Windows PowerShell** (using your native Windows Python 3.10+ environment — **not** WSL Python):

```powershell
# Optional: create a dedicated Windows virtualenv so dependencies stay isolated
python -m venv C:\access-migration-tools\winmcp-venv
C:\access-migration-tools\winmcp-venv\Scripts\Activate.ps1

# Install windows-mcp AND opencv-python (opencv-python is required for visual Screenshot / Snapshot vision)
pip install --upgrade pip windows-mcp opencv-python
```

> **Why `opencv-python` Is Required:** Without `opencv-python`, `windows-mcp` `Screenshot` fails with `No module named 'cv2'` and agents can only read the UI Automation text tree instead of comparing actual visual layouts (`FIND-050`).

### 5b. Start `windows-mcp` in an Interactive Windows Terminal Session
Run in an **interactive Windows PowerShell / Terminal window** (never as a Session 0 background service, because Windows GUI automation requires the active desktop session):

```powershell
C:\access-migration-tools\winmcp-venv\Scripts\python.exe -m windows_mcp serve `
  --transport streamable-http `
  --host 127.0.0.1 `
  --port 9000 `
  --no-control
```

> **Critical Flags & Security Guardrails:**
> - **`--host 127.0.0.1` (MANDATORY):** Always bind strictly to loopback (`127.0.0.1`, never `0.0.0.0`) so Windows GUI control is reachable **only** from the local machine and mirrored WSL2.
> - **`--no-control` (STRONGLY RECOMMENDED — `FIND-050`):** By default (`--control`), `windows-mcp` locks the user's Windows mouse/keyboard under AI control until `ControlStatus(release=True)` runs. If Antigravity pauses to ask for manual click approval on the next tool call while that lock is held, the user cannot click **Allow** without stopping `windows-mcp`. Starting with `--no-control` prevents this deadlock cleanly.
> - **Release/Disconnect Discipline (`FIND-072`):** Even when control is enabled, agents must call `ControlStatus(release=True)` and disconnect `windows-mcp` when desktop work finishes or **before prompting the user for permission/input**, and must reconnect/re-attach `windows-mcp` when resuming side-by-side validation (retrying if the user disconnected it from Windows so it becomes temporarily unresponsive). Never leave Windows input locked while waiting on the user.

### 5c. Connect Your AI Coding Agent (Antigravity / OpenCode) to `windows-mcp`

- **Antigravity (MCP Server Configuration):**
  Add a `streamable-http` MCP server named `windows-mcp` pointing to:
  ```json
  {
    "mcpServers": {
      "windows-mcp": {
        "serverUrl": "http://127.0.0.1:9000/mcp"
      }
    }
  }
  ```
- **OpenCode (optional, in `~/.config/opencode/opencode.json` or workspace `opencode.json`):**
  ```json
  {
    "mcp": {
      "windows-mcp": {
        "type": "remote",
        "url": "http://127.0.0.1:9000/mcp",
        "enabled": true
      }
    }
  }
  ```

### 5d. Verify End-to-End Connectivity (WSL2 → Windows `windows-mcp`)
1. From **WSL2 Ubuntu**, verify the mirrored loopback endpoint responds:
   ```bash
   curl -i http://127.0.0.1:9000/mcp
   ```
   *(Any HTTP response such as `405 Method Not Allowed` or `406 Not Acceptable` confirms TCP + HTTP connectivity to the Windows `windows-mcp` server; `Connection refused` means `windows-mcp` is not running or WSL2 `networkingMode=mirrored` has not taken effect yet.)*
2. Open a **disposable copy** of the original `.accdb`/`.mdb` in Microsoft Access on Windows (never a live production file).
3. Tell your AI agent in Stages 4c, 4d, or 5 that MS Access is open — the agent will follow [TOOL-05](05-live-access-ui-parity-windows-mcp.md) to switch to Access, capture screenshots, compare forms/subforms/reports against the FastAPI app, diagnose any parity gaps upstream (`FIND-052`), and switch focus back to your IDE.

---

## Workstation Readiness Checklist

| # | Component | Verification Check | Expected Result |
| :--- | :--- | :--- | :--- |
| 1 | `msaccess_vcs_addin/Version_Control.accda` | Open a disposable `.accdb` in MS Access | **Version Control** tab appears on Ribbon and **Export Source** writes `tbldefs/`, `forms/`, `reports/`, `queries/` |
| 2 | `data_exporter/AccessMigrationDataExporter.accda` | Click **Database Tools → Add-ins** | **Export Data for Migration (CSV)** appears and writes `<Table>.csv` + `export_summary.json` |
| 3 | WSL2 Mirrored Networking | Check `%USERPROFILE%\.wslconfig` + `wsl --shutdown` | `curl -i http://127.0.0.1:9000/mcp` from WSL2 reaches Windows host |
| 4 | `windows-mcp` + `opencv-python` | Start with `--host 127.0.0.1 --port 9000 --no-control` | Agent `DisplayInventory` + `Screenshot` succeed with zero `No module named 'cv2'` error and without locking user mouse/keyboard |
| 5 | Oracle 23ai Free + Valkey (WSL2 Docker) | Run `./scripts-ref/setup_dev_oracle.sh --schema ACCESS_<SLUG>` | Oracle PDB `FREEPDB1` (`127.0.0.1:1521`) and Valkey (`127.0.0.1:6379`) report `READY` |
