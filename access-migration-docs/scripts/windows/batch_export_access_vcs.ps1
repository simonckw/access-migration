<#
.SYNOPSIS
    Batch Stage 2 Windows runner wrapper for portfolio-wide MS Access export and effort assessment (TOOL-01 / GOV-002).
.DESCRIPTION
    Recursively walks a folder tree organized by department (e.g., D:\AccessEstate\<department>\*.accdb|*.mdb|*.accde|*.mde),
    invokes export_access_vcs.ps1 on each uncompiled DB with watchdog protection, logs compiled binaries (.accde/.mde) and
    any timeouts/failures without halting the batch, and writes export_manifest.csv for scripts/estimate_portfolio_effort.py.
.EXAMPLE
    .\batch_export_access_vcs.ps1 -InputRoot "D:\AccessEstate" -OutputRoot "C:\raw_exports" -TimeoutSeconds 300
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$InputRoot,

    [Parameter(Mandatory = $true)]
    [string]$OutputRoot,

    [int]$TimeoutSeconds = 300
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$singleExporter = Join-Path $PSScriptRoot "export_access_vcs.ps1"
if (-not (Test-Path -LiteralPath $singleExporter)) {
    throw "Missing single-DB exporter script: $singleExporter"
}
if (-not (Test-Path -LiteralPath $InputRoot)) {
    throw "InputRoot not found: $InputRoot"
}

$resolvedInput = (Resolve-Path -LiteralPath $InputRoot).Path.TrimEnd('\', '/')
New-Item -ItemType Directory -Path $OutputRoot -Force | Out-Null

$extensions = @(".accdb", ".mdb", ".accde", ".mde")
$files = Get-ChildItem -Path $resolvedInput -Recurse -File | Where-Object {
    $extensions -contains $_.Extension.ToLowerInvariant()
} | Sort-Object FullName

$manifest = New-Object System.Collections.Generic.List[object]

foreach ($f in $files) {
    $relPath = $f.FullName.Substring($resolvedInput.Length).TrimStart('\', '/')
    $parts = $relPath -split '[\\/]'
    $deptRaw = if ($parts.Length -gt 1) { $parts[0] } else { "default" }
    $dept = ($deptRaw.ToLowerInvariant() -replace '[^a-z0-9_]+', '_').Trim('_')
    if (-not $dept) { $dept = "default" }

    $slug = ($f.BaseName.ToLowerInvariant() -replace '[^a-z0-9_]+', '_').Trim('_')
    if (-not $slug) { $slug = "unnamed_db" }

    $ext = $f.Extension.ToLowerInvariant()
    $targetDir = Join-Path (Join-Path $OutputRoot $dept) $slug
    $status = "exported"
    $notes = ""

    if ($ext -in @(".accde", ".mde")) {
        $status = "compiled_binary_archetype4"
        $notes = "Compiled binary ($ext); locate .accdb/.mdb source or route to SKILL-EX4"
        Write-Warning "Skipping compiled binary: $relPath -> flagged as Archetype 4"
    }
    else {
        Write-Host "Exporting [$dept/$slug] from $relPath ..."
        try {
            & $singleExporter -SourceDb $f.FullName -OutputDir $targetDir -TimeoutSeconds $TimeoutSeconds
        }
        catch {
            $status = "failed_or_timeout"
            $notes = $_.Exception.Message -replace '[\r\n]+', ' '
            Write-Warning "Export failed for [$dept/$slug]: $notes"
        }
    }

    $manifest.Add([PSCustomObject]@{
        department    = $dept
        db_slug       = $slug
        source_file   = $relPath
        extension     = $ext
        size_mb       = [Math]::Round($f.Length / 1MB, 2)
        last_modified = $f.LastWriteTimeUtc.ToString("yyyy-MM-ddTHH:mm:ssZ")
        export_status = $status
        notes         = $notes
    })
}

$manifestCsv = Join-Path $OutputRoot "export_manifest.csv"
$manifest | Export-Csv -Path $manifestCsv -NoTypeInformation -Encoding UTF8
Write-Host "Batch export complete ($($manifest.Count) file(s)). Manifest written to: $manifestCsv"
Write-Host "Next on WSL/Linux: scrub secrets across $OutputRoot with scrub_legacy_secrets.py, then run estimate_portfolio_effort.py."
