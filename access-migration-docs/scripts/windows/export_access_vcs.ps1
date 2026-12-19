<#
.SYNOPSIS
    Headless Stage 2 MS Access export runner using msaccess-vcs-addin v5.1 (AREA-10 / TOOL-01).
.DESCRIPTION
    Enforces all 5 mandatory Windows runner safeguards:
      1. Copies the source .accdb/.mdb to an isolated local snapshot (never opens live production files).
      2. Sets ACCESS_NO_AUTOEXEC=1 and VBE Error Trapping = 2 (interactive user session required).
      3. Supports .mdw workgroup credentials via environment variable (never logged).
      4. Enforces a per-file watchdog timeout terminating hung MSACCESS.EXE processes.
      5. Releases COM handles via Marshal::ReleaseComObject + [GC]::Collect() and deletes .env before exit.
.EXAMPLE
    .\export_access_vcs.ps1 -SourceDb "C:\staging\Orders.accdb" -OutputDir "C:\exports\orders" -TimeoutSeconds 300
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$SourceDb,

    [Parameter(Mandatory = $true)]
    [string]$OutputDir,

    [int]$TimeoutSeconds = 300,

    [string]$WorkgroupPath = "",
    [string]$WorkgroupUser = "",
    [string]$WorkgroupPasswordEnvVar = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $SourceDb)) {
    throw "Source database not found: $SourceDb"
}

$ext = [System.IO.Path]::GetExtension($SourceDb).ToLowerInvariant()
if ($ext -in @(".accde", ".mde")) {
    throw "Compiled binary ($ext) detected. msaccess-vcs-addin cannot recover editable VBA; route to Archetype 4 (SKILL-EX4)."
}

# 1. Stage an isolated snapshot copy so live production files are never locked or modified
$tempRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("access_vcs_" + [System.Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $tempRoot -Force | Out-Null
$snapshotDb = Join-Path $tempRoot ([System.IO.Path]::GetFileName($SourceDb))
Copy-Item -LiteralPath $SourceDb -Destination $snapshotDb -Force
New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null

# 2. Prevent AutoExec macros from running on startup
$env:ACCESS_NO_AUTOEXEC = "1"

$workerScript = {
    param($DbPath, $ExportPath, $Wrkgrp, $User, $PwdEnv)
    $access = $null
    try {
        $access = New-Object -ComObject Access.Application
        $access.Visible = $false
        $access.AutomationSecurity = 3 # msoAutomationSecurityForceDisable

        if ($Wrkgrp -ne "") {
            $pwd = if ($PwdEnv -ne "") { [Environment]::GetEnvironmentVariable($PwdEnv) } else { "" }
            $access.DBEngine.SystemDB = $Wrkgrp
            $access.DBEngine.DefaultUser = $User
            $access.DBEngine.DefaultPassword = $pwd
        }

        $access.OpenCurrentDatabase($DbPath, $false)
        # VBE Error Trapping = 2 (Break in Class Module) prevents unhandled modal pauses
        try { $access.SetOption("Error Trapping", 2) } catch {}

        # Invoke msaccess-vcs-addin v5.1 ExportByType / headless export entrypoint
        $access.Run("VersionControl.ExportAll", $ExportPath)
    }
    finally {
        if ($null -ne $access) {
            try { $access.CloseCurrentDatabase() } catch {}
            try { $access.Quit() } catch {}
            [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($access)
            $access = $null
        }
        [GC]::Collect()
        [GC]::WaitForPendingFinalizers()
    }
}

Write-Host "Starting guarded msaccess-vcs-addin v5.1 export (timeout=${TimeoutSeconds}s)..."
$beforePids = @(Get-Process -Name "MSACCESS" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id)

$job = Start-Job -ScriptBlock $workerScript -ArgumentList $snapshotDb, $OutputDir, $WorkgroupPath, $WorkgroupUser, $WorkgroupPasswordEnvVar
$completed = Wait-Job -Job $job -Timeout $TimeoutSeconds

try {
    if (-not $completed) {
        Stop-Job -Job $job -Force
        # Watchdog: terminate any newly spawned hung MSACCESS.EXE process
        $afterPids = @(Get-Process -Name "MSACCESS" -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id)
        foreach ($procId in $afterPids) {
            if ($procId -notin $beforePids) {
                Stop-Process -Id $procId -Force -ErrorAction SilentlyContinue
            }
        }
        throw "Watchdog timeout (${TimeoutSeconds}s) exceeded; terminated hung MSACCESS.EXE."
    }
    Receive-Job -Job $job -ErrorAction Stop
}
finally {
    Remove-Job -Job $job -Force -ErrorAction SilentlyContinue
    # Delete any .env files immediately before leaving the Windows runner (GOV-003)
    Get-ChildItem -Path $OutputDir -Recurse -Force -Include ".env", ".env.*" -ErrorAction SilentlyContinue |
        Remove-Item -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $tempRoot -Recurse -Force -ErrorAction SilentlyContinue
}

Write-Host "Export complete (raw .env removed). Next: run scrub_legacy_secrets.py --scrub before committing to legacy_exports/<db_slug>/."
