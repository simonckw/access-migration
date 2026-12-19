<#
.SYNOPSIS
    Deterministic MS Access table data extractor to UTF-8 CSVs using native Windows DAO/ACE (SPEC-01 / SKILL-03).
.DESCRIPTION
    Safely extracts local and split-backend MS Access tables from a snapshot copy of an .accdb/.mdb/.accde/.mde
    file into RFC-4180 UTF-8 CSV files ready for scripts/load_access_data.py and scripts/parity_check.py:
      1. Copies the source database to an isolated temp snapshot (never opens or locks live production files).
      2. Uses DAO.DBEngine.120 (ACE) directly — no MSACCESS.EXE UI or AutoExec macros ever run.
      3. Supports optional -MappingJson (SCHEMA_MAPPING.json) to export only mapped tables + MVF junction tables.
      4. Automatically skips Attachment (type 101) and OLE Object (type 11) columns per GOV-004 ASM-01.
      5. Emits culture-invariant numbers/decimals, -1/0 booleans, ISO-8601 millisecond timestamps,
         and normalized Multi-Valued Field (MVF) junction CSVs.
      6. Supports .mdw workgroup credentials and database passwords via environment variables (never logged).
      7. Releases all COM handles deterministically and deletes the temp snapshot on exit.
.EXAMPLE
    .\export_access_data.ps1 -SourceDb "C:\staging\App.accdb" -OutputDir "C:\staging\csv" -MappingJson ".\SCHEMA_MAPPING.json"
.EXAMPLE
    .\export_access_data.ps1 -SourceDb "C:\staging\App.accdb" -OutputDir "C:\staging\csv"
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$SourceDb,

    [Parameter(Mandatory = $true)]
    [string]$OutputDir,

    [string]$MappingJson = "",

    [string]$WorkgroupPath = "",
    [string]$WorkgroupUser = "",
    [string]$WorkgroupPasswordEnvVar = "",
    [string]$DatabasePasswordEnvVar = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $SourceDb)) {
    throw "Source MS Access database not found: $SourceDb"
}

$invariant = [System.Globalization.CultureInfo]::InvariantCulture
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)

# DAO Field Type constants
$DAO_BOOLEAN = 1
$DAO_DATE = 8
$DAO_LONG_BINARY = 11          # OLE Object (skipped per ASM-01)
$DAO_ATTACHMENT = 101          # Attachment (skipped per ASM-01)
$DAO_COMPLEX_MIN = 102         # Multi-Valued Fields (102..109)
$DAO_COMPLEX_MAX = 109
$DAO_DATE_EXTENDED = 26        # Date/Time Extended (Access 2019+/365)

function Format-CsvField {
    param([AllowNull()][string]$Value)
    if ($null -eq $Value) { return "" }
    if ($Value.IndexOfAny([char[]]@(',', '"', "`r", "`n")) -ge 0) {
        return '"' + $Value.Replace('"', '""') + '"'
    }
    return $Value
}

function Format-DaoValue {
    param(
        [AllowNull()]$RawValue,
        [int]$DaoType
    )
    if ($null -eq $RawValue -or $RawValue -is [System.DBNull]) {
        return ""
    }
    if ($DaoType -eq $DAO_BOOLEAN -or $RawValue -is [bool]) {
        if ([bool]$RawValue) { return "-1" } else { return "0" }
    }
    if ($DaoType -eq $DAO_DATE -or $DaoType -eq $DAO_DATE_EXTENDED -or $RawValue -is [datetime]) {
        $dt = [datetime]$RawValue
        if ($dt.Millisecond -ne 0) {
            return $dt.ToString("yyyy-MM-dd HH:mm:ss.fff", $invariant)
        }
        return $dt.ToString("yyyy-MM-dd HH:mm:ss", $invariant)
    }
    if ($RawValue -is [decimal] -or $RawValue -is [double] -or $RawValue -is [single] -or
        $RawValue -is [int64] -or $RawValue -is [int32] -or $RawValue -is [int16] -or $RawValue -is [byte]) {
        return [Convert]::ToString($RawValue, $invariant)
    }
    return [string]$RawValue
}

# Optional SCHEMA_MAPPING.json filter + MVF config
$mappedTables = $null
$mvfConfig = @()
if ($MappingJson -ne "") {
    if (-not (Test-Path -LiteralPath $MappingJson)) {
        throw "SCHEMA_MAPPING.json not found: $MappingJson"
    }
    $mappingObj = Get-Content -LiteralPath $MappingJson -Raw -Encoding UTF8 | ConvertFrom-Json
    $mappedTables = @()
    if ($null -ne $mappingObj.tables) {
        foreach ($prop in $mappingObj.tables.PSObject.Properties) {
            $mappedTables += $prop.Name
        }
    }
    if ($null -ne $mappingObj.multi_value_fields) {
        $mvfConfig = @($mappingObj.multi_value_fields)
    }
}

# 1. Copy source DB to an isolated temp snapshot
$tempRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("access_data_export_" + [System.Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $tempRoot -Force | Out-Null
$snapshotDb = Join-Path $tempRoot ([System.IO.Path]::GetFileName($SourceDb))
Copy-Item -LiteralPath $SourceDb -Destination $snapshotDb -Force
New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null

$dbEngine = $null
$workspace = $null
$db = $null
$summary = [ordered]@{
    source_db = $SourceDb
    exported_at_utc = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ", $invariant)
    tables = @()
    mvf_tables = @()
}

try {
    try {
        $dbEngine = New-Object -ComObject DAO.DBEngine.120
    }
    catch {
        $dbEngine = New-Object -ComObject DAO.DBEngine.36
    }

    if ($WorkgroupPath -ne "") {
        $dbEngine.SystemDB = $WorkgroupPath
    }
    $wkUser = if ($WorkgroupUser -ne "") { $WorkgroupUser } else { "Admin" }
    $wkPwd = if ($WorkgroupPasswordEnvVar -ne "") { [Environment]::GetEnvironmentVariable($WorkgroupPasswordEnvVar) } else { "" }
    $workspace = $dbEngine.CreateWorkspace("MigrationExportWs", $wkUser, $wkPwd)

    $connectStr = ""
    if ($DatabasePasswordEnvVar -ne "") {
        $dbPwd = [Environment]::GetEnvironmentVariable($DatabasePasswordEnvVar)
        if (-not [string]::IsNullOrEmpty($dbPwd)) {
            $connectStr = ";PWD=$dbPwd"
        }
    }

    # Open snapshot strictly read-only (Exclusive=$false, ReadOnly=$true)
    $db = $workspace.OpenDatabase($snapshotDb, $false, $true, $connectStr)

    # Determine target table list
    $tablesToExport = @()
    if ($null -ne $mappedTables) {
        $tablesToExport = $mappedTables
    }
    else {
        foreach ($td in $db.TableDefs) {
            $tname = [string]$td.Name
            if ($tname.StartsWith("MSys", [System.StringComparison]::OrdinalIgnoreCase) -or
                $tname.StartsWith("~TMP", [System.StringComparison]::OrdinalIgnoreCase) -or
                $tname.StartsWith("USys", [System.StringComparison]::OrdinalIgnoreCase)) {
                continue
            }
            # Skip external ODBC linked tables (Connect starts with ODBC;); local (Connect="") and Access backend links are included
            $conn = [string]$td.Connect
            if ($conn.StartsWith("ODBC;", [System.StringComparison]::OrdinalIgnoreCase)) {
                continue
            }
            $tablesToExport += $tname
        }
    }

    foreach ($tableName in $tablesToExport) {
        $sw = [System.Diagnostics.Stopwatch]::StartNew()
        $rs = $null
        $writer = $null
        try {
            $rs = $db.OpenRecordset("SELECT * FROM [$tableName]", 4) # dbOpenSnapshot = 4

            $exportCols = @()
            $skippedCols = @()
            $mvfCols = @()
            for ($i = 0; $i -lt $rs.Fields.Count; $i++) {
                $f = $rs.Fields.Item($i)
                $ftype = [int]$f.Type
                $fname = [string]$f.Name
                if ($ftype -eq $DAO_ATTACHMENT -or $ftype -eq $DAO_LONG_BINARY) {
                    $skippedCols += "${fname}(dao_type=${ftype})"
                }
                elseif ($ftype -ge $DAO_COMPLEX_MIN -and $ftype -le $DAO_COMPLEX_MAX) {
                    $mvfCols += @{ Index = $i; Name = $fname; Type = $ftype }
                }
                else {
                    $exportCols += @{ Index = $i; Name = $fname; Type = $ftype }
                }
            }

            $outCsv = Join-Path $OutputDir "${tableName}.csv"
            $writer = New-Object System.IO.StreamWriter($outCsv, $false, $utf8NoBom)

            $headerLine = ($exportCols | ForEach-Object { Format-CsvField $_.Name }) -join ","
            $writer.WriteLine($headerLine)

            # Prepare optional MVF writers for this table
            $mvfWriters = @{}
            foreach ($mc in $mvfCols) {
                $matchedCfg = $mvfConfig | Where-Object {
                    $_.legacy_table -eq $tableName -and $_.legacy_column -eq $mc.Name
                } | Select-Object -First 1

                $mvfOutName = if ($null -ne $matchedCfg -and $matchedCfg.junction_table) {
                    "$($matchedCfg.junction_table).csv"
                } else {
                    "${tableName}__$($mc.Name).csv"
                }
                $parentFkHeader = if ($null -ne $matchedCfg -and $matchedCfg.parent_fk) { $matchedCfg.parent_fk } else { "PARENT_ID" }
                $valueFkHeader = if ($null -ne $matchedCfg -and $matchedCfg.value_fk) { $matchedCfg.value_fk } else { "VALUE" }
                $parentPkCol = $exportCols[0].Name
                $mvfPath = Join-Path $OutputDir $mvfOutName
                $mw = New-Object System.IO.StreamWriter($mvfPath, $false, $utf8NoBom)
                $mw.WriteLine("$(Format-CsvField $parentFkHeader),$(Format-CsvField $valueFkHeader)")
                $mvfWriters[$mc.Name] = @{
                    Writer = $mw
                    Path = $mvfPath
                    ParentCol = $parentPkCol
                    Rows = 0
                }
            }

            $rowCount = 0
            while (-not $rs.EOF) {
                $vals = New-Object System.Collections.Generic.List[string]
                foreach ($col in $exportCols) {
                    $raw = $rs.Fields.Item($col.Index).Value
                    $vals.Add((Format-CsvField (Format-DaoValue -RawValue $raw -DaoType $col.Type)))
                }
                $writer.WriteLine(($vals -join ","))
                $rowCount++

                # Emit MVF child rows if any
                foreach ($mc in $mvfCols) {
                    $childRs = $null
                    try {
                        $childRs = $rs.Fields.Item($mc.Index).Value
                        if ($null -ne $childRs) {
                            $mwInfo = $mvfWriters[$mc.Name]
                            $parentVal = Format-DaoValue -RawValue $rs.Fields.Item($mwInfo.ParentCol).Value -DaoType 4
                            while (-not $childRs.EOF) {
                                $childVal = Format-DaoValue -RawValue $childRs.Fields.Item(0).Value -DaoType 10
                                $mwInfo.Writer.WriteLine("$(Format-CsvField $parentVal),$(Format-CsvField $childVal)")
                                $mwInfo.Rows++
                                $childRs.MoveNext()
                            }
                        }
                    }
                    finally {
                        if ($null -ne $childRs) {
                            try { $childRs.Close() } catch {}
                            [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($childRs)
                        }
                    }
                }

                $rs.MoveNext()
            }

            foreach ($k in $mvfWriters.Keys) {
                $info = $mvfWriters[$k]
                $info.Writer.Dispose()
                $summary.mvf_tables += [ordered]@{
                    legacy_table = $tableName
                    legacy_column = $k
                    csv_file = [System.IO.Path]::GetFileName($info.Path)
                    rows = $info.Rows
                }
            }

            $sw.Stop()
            $summary.tables += [ordered]@{
                legacy_table = $tableName
                csv_file = "${tableName}.csv"
                rows = $rowCount
                exported_columns = $exportCols.Count
                skipped_binary_columns = $skippedCols
                elapsed_ms = $sw.ElapsedMilliseconds
            }
            Write-Host ("Exported {0,-32} -> {1,8} rows ({2} ms){3}" -f $tableName, $rowCount, $sw.ElapsedMilliseconds, $(if ($skippedCols.Count -gt 0) { " [skipped ASM-01: $($skippedCols -join ', ')]" } else { "" }))
        }
        finally {
            if ($null -ne $writer) { $writer.Dispose() }
            if ($null -ne $rs) {
                try { $rs.Close() } catch {}
                [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($rs)
            }
        }
    }

    $summaryPath = Join-Path $OutputDir "export_summary.json"
    [System.IO.File]::WriteAllText($summaryPath, ($summary | ConvertTo-Json -Depth 6), $utf8NoBom)
    Write-Host "Data export complete: $OutputDir ($($summary.tables.Count) table(s)). Summary: $summaryPath"
}
finally {
    if ($null -ne $db) {
        try { $db.Close() } catch {}
        [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($db)
    }
    if ($null -ne $workspace) {
        try { $workspace.Close() } catch {}
        [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($workspace)
    }
    if ($null -ne $dbEngine) {
        [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($dbEngine)
    }
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
    if (Test-Path -LiteralPath $tempRoot) {
        Remove-Item -LiteralPath $tempRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
}
