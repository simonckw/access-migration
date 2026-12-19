Attribute VB_Name = "modMigrationDataExport"
Option Compare Database
Option Explicit

' =============================================================================
' MS Access Migration Factory - Generic Table Data Exporter Add-In (.accda)
'
' Exports tables from the currently open MS Access database (CurrentDb) into
' RFC-4180 UTF-8 (no BOM) CSV files + export_summary.json compatible with:
'   - scripts/load_access_data.py
'   - scripts/parity_check.py
'
' Design guarantees:
'   - Uses CurrentDb (never modifies or injects code into the target database).
'   - Zero PowerShell, zero VBScript/WSH, zero Win32 API calls (32-bit & 64-bit).
'   - Read-only dbOpenSnapshot reads (never fires Table Data Macros or edits data).
'   - Culture-invariant formatting: yyyy-mm-dd hh:nn:ss dates, dot decimals,
'     -1/0 booleans, RFC-4180 quoting for commas/quotes/CR/LF memo fields.
'   - Automatically skips Attachment (101) & OLE Object (11) columns (ASM-01).
'   - Automatically extracts Multi-Valued Fields (102..109) into junction CSVs.
'   - Chunked 500-row buffering + ADODB.Stream UTF-8 no-BOM writer.
' =============================================================================

Private Const DAO_BOOLEAN As Long = 1
Private Const DAO_CURRENCY As Long = 5
Private Const DAO_SINGLE As Long = 6
Private Const DAO_DOUBLE As Long = 7
Private Const DAO_DATE As Long = 8
Private Const DAO_LONG_BINARY As Long = 11      ' OLE Object (skipped per ASM-01)
Private Const DAO_DECIMAL As Long = 20
Private Const DAO_DATE_EXTENDED As Long = 26    ' Date/Time Extended (Access 2019+/365)
Private Const DAO_ATTACHMENT As Long = 101      ' Attachment (skipped per ASM-01)
Private Const DAO_COMPLEX_MIN As Long = 102     ' Multi-Valued Fields (102..109)
Private Const DAO_COMPLEX_MAX As Long = 109

Private Const MSO_FILE_DIALOG_FILE_PICKER As Long = 3
Private Const MSO_FILE_DIALOG_FOLDER_PICKER As Long = 4
Private Const AD_TYPE_BINARY As Long = 1
Private Const AD_TYPE_TEXT As Long = 2
Private Const AD_SAVE_CREATE_OVERWRITE As Long = 2
Private Const FLUSH_BATCH_SIZE As Long = 500

' -----------------------------------------------------------------------------
' Add-In Manager Entry Point (referenced by USysRegInfo: =RunMigrationDataExport())
' -----------------------------------------------------------------------------
Public Function RunMigrationDataExport() As Boolean
    On Error GoTo ErrHandler

    Dim db As DAO.Database
    Dim outputDir As String
    Dim defaultDir As String

    Set db = CurrentDb
    If db Is Nothing Then
        MsgBox "Please open a target MS Access database before running the Migration Data Exporter.", _
               vbExclamation, "Migration Data Exporter"
        RunMigrationDataExport = False
        Exit Function
    End If

    defaultDir = GetParentFolder(db.Name) & "\" & GetFileStem(db.Name) & "_csv"
    outputDir = PickFolderDialog("Select output folder for exported CSV files", defaultDir)
    If Len(outputDir) = 0 Then
        RunMigrationDataExport = False
        Exit Function
    End If

    RunMigrationDataExport = ExportDatabaseToCsv(outputDir, "", True)
    Exit Function

ErrHandler:
    On Error Resume Next
    SysCmd acSysCmdClearStatus
    DoCmd.Hourglass False
    MsgBox "Migration Data Export failed (" & Err.Number & "): " & Err.Description, _
           vbCritical, "Migration Data Exporter"
    RunMigrationDataExport = False
End Function

' -----------------------------------------------------------------------------
' Programmatic / Reusable Entry Point (can be called from UI or Immediate Window)
' -----------------------------------------------------------------------------
Public Function ExportDatabaseToCsv( _
    ByVal outputDir As String, _
    Optional ByVal mappingJsonPath As String = "", _
    Optional ByVal showSummaryDialog As Boolean = False _
) As Boolean
    On Error GoTo ErrHandler

    Dim db As DAO.Database
    Dim tablesToExport As Collection
    Dim tblName As Variant
    Dim totalRows As Long
    Dim tableCount As Long
    Dim skippedSummary As String
    Dim summaryJson As String
    Dim tableJsonEntries As Collection
    Dim mvfJsonEntries As Collection
    Dim tEntry As String
    Dim mEntries As Collection
    Dim mItem As Variant
    Dim rowCount As Long
    Dim skippedList As String
    Dim startTime As Single

    Set db = CurrentDb
    If db Is Nothing Then
        Err.Raise vbObjectError + 1001, "ExportDatabaseToCsv", "No active MS Access database (CurrentDb is Nothing)."
    End If

    outputDir = TrimTrailingSlash(Trim$(outputDir))
    EnsureFolderExists outputDir

    If Len(Trim$(mappingJsonPath)) > 0 Then
        Set tablesToExport = ParseTableNamesFromMappingJson(mappingJsonPath)
        If tablesToExport.Count = 0 Then
            Err.Raise vbObjectError + 1002, "ExportDatabaseToCsv", _
                      "No tables found under ""tables"" in: " & mappingJsonPath
        End If
    Else
        Set tablesToExport = CollectEligibleTables(db)
    End If

    Set tableJsonEntries = New Collection
    Set mvfJsonEntries = New Collection

    DoCmd.Hourglass True
    startTime = Timer

    For Each tblName In tablesToExport
        ' Skip linked tables (export local tables only; split backends are exported directly)
        If IsLinkedTable(db, CStr(tblName)) Then
            GoTo NextExportTable
        End If
        tableCount = tableCount + 1
        SysCmd acSysCmdSetStatus, "Exporting (" & tableCount & "/" & tablesToExport.Count & "): " & CStr(tblName)
        DoEvents

        Set mEntries = New Collection
        tEntry = ExportSingleTable(db, CStr(tblName), outputDir, rowCount, skippedList, mEntries)
        tableJsonEntries.Add tEntry
        totalRows = totalRows + rowCount

        If Len(skippedList) > 0 Then
            skippedSummary = skippedSummary & vbCrLf & "  - " & CStr(tblName) & ": " & skippedList
        End If
        For Each mItem In mEntries
            mvfJsonEntries.Add CStr(mItem)
        Next mItem
NextExportTable:
    Next tblName

    summaryJson = BuildExportSummaryJson(db.Name, tableJsonEntries, mvfJsonEntries)
    WriteUtf8NoBomFile outputDir & "\export_summary.json", summaryJson

    SysCmd acSysCmdClearStatus
    DoCmd.Hourglass False

    If showSummaryDialog Then
        Dim msg As String
        msg = "Export completed cleanly!" & vbCrLf & vbCrLf & _
              "Tables exported: " & tableCount & vbCrLf & _
              "Total rows: " & totalRows & vbCrLf & _
              "Elapsed: " & Format$(Abs(Timer - startTime), "0.0") & " s" & vbCrLf & _
              "Output folder: " & outputDir
        If Len(skippedSummary) > 0 Then
            msg = msg & vbCrLf & vbCrLf & "Skipped ASM-01 binary columns:" & skippedSummary
        End If
        MsgBox msg, vbInformation, "Migration Data Exporter"
    End If

    ExportDatabaseToCsv = True
    Exit Function

ErrHandler:
    On Error Resume Next
    SysCmd acSysCmdClearStatus
    DoCmd.Hourglass False
    Err.Raise Err.Number, "ExportDatabaseToCsv", Err.Description
End Function

' -----------------------------------------------------------------------------
' Export a single table via read-only DAO Snapshot -> UTF-8 (no BOM) RFC-4180 CSV
' -----------------------------------------------------------------------------
Private Function ExportSingleTable( _
    ByVal db As DAO.Database, _
    ByVal tableName As String, _
    ByVal outputDir As String, _
    ByRef outRowCount As Long, _
    ByRef outSkippedCols As String, _
    ByRef outMvfJsonEntries As Collection _
) As String
    On Error GoTo ErrHandler

    Dim rs As DAO.Recordset
    Dim fld As DAO.Field
    Dim i As Long
    Dim fType As Long
    Dim fName As String
    Dim exportIndices() As Long
    Dim exportTypes() As Long
    Dim exportNames() As String
    Dim exportCount As Long
    Dim mvfIndices() As Long
    Dim mvfNames() As String
    Dim mvfCount As Long
    Dim skippedArr() As String
    Dim skippedCount As Long
    Dim pkColIdx As Long

    Dim textStream As Object
    Dim rowBuf() As String
    Dim bufCount As Long
    Dim lineCols() As String
    Dim c As Long
    Dim rowStart As Single
    Dim elapsedMs As Long

    ' MVF streams (one per multi-valued column, if any)
    Dim mvfStreams() As Object
    Dim mvfRows() As Long
    Dim mvfFiles() As String
    Dim childRs As DAO.Recordset
    Dim parentVal As String
    Dim childVal As String
    Dim m As Long

    rowStart = Timer
    outRowCount = 0
    outSkippedCols = ""

    Set rs = db.OpenRecordset("SELECT * FROM [" & tableName & "]", dbOpenSnapshot)

    ReDim exportIndices(0 To rs.Fields.Count - 1)
    ReDim exportTypes(0 To rs.Fields.Count - 1)
    ReDim exportNames(0 To rs.Fields.Count - 1)
    ReDim mvfIndices(0 To rs.Fields.Count - 1)
    ReDim mvfNames(0 To rs.Fields.Count - 1)
    ReDim skippedArr(0 To rs.Fields.Count - 1)

    exportCount = 0
    mvfCount = 0
    skippedCount = 0

    For i = 0 To rs.Fields.Count - 1
        Set fld = rs.Fields(i)
        fType = fld.Type
        fName = fld.Name
        If fType = DAO_ATTACHMENT Or fType = DAO_LONG_BINARY Then
            skippedArr(skippedCount) = fName & "(dao_type=" & fType & ")"
            skippedCount = skippedCount + 1
        ElseIf fType >= DAO_COMPLEX_MIN And fType <= DAO_COMPLEX_MAX Then
            mvfIndices(mvfCount) = i
            mvfNames(mvfCount) = fName
            mvfCount = mvfCount + 1
        Else
            exportIndices(exportCount) = i
            exportTypes(exportCount) = fType
            exportNames(exportCount) = fName
            exportCount = exportCount + 1
        End If
    Next i

    If exportCount = 0 Then
        Err.Raise vbObjectError + 1003, "ExportSingleTable", "Table [" & tableName & "] has no exportable scalar columns."
    End If
    pkColIdx = exportIndices(0)

    ' Open UTF-8 text stream
    Set textStream = CreateObject("ADODB.Stream")
    textStream.Type = AD_TYPE_TEXT
    textStream.Charset = "utf-8"
    textStream.Open

    ' Write CSV header
    ReDim lineCols(0 To exportCount - 1)
    For c = 0 To exportCount - 1
        lineCols(c) = FormatCsvField(exportNames(c))
    Next c
    textStream.WriteText Join(lineCols, ",") & vbCrLf

    ' Open optional MVF junction streams
    If mvfCount > 0 Then
        ReDim mvfStreams(0 To mvfCount - 1)
        ReDim mvfRows(0 To mvfCount - 1)
        ReDim mvfFiles(0 To mvfCount - 1)
        For m = 0 To mvfCount - 1
            mvfFiles(m) = tableName & "__" & mvfNames(m) & ".csv"
            Set mvfStreams(m) = CreateObject("ADODB.Stream")
            mvfStreams(m).Type = AD_TYPE_TEXT
            mvfStreams(m).Charset = "utf-8"
            mvfStreams(m).Open
            mvfStreams(m).WriteText "PARENT_ID,VALUE" & vbCrLf
            mvfRows(m) = 0
        Next m
    End If

    ' Iterate snapshot rows with chunked array buffering
    ReDim rowBuf(0 To FLUSH_BATCH_SIZE - 1)
    bufCount = 0

    Do While Not rs.EOF
        For c = 0 To exportCount - 1
            lineCols(c) = FormatCsvField(FormatDaoValue(rs.Fields(exportIndices(c)).Value, exportTypes(c)))
        Next c
        rowBuf(bufCount) = Join(lineCols, ",")
        bufCount = bufCount + 1
        outRowCount = outRowCount + 1

        If bufCount >= FLUSH_BATCH_SIZE Then
            textStream.WriteText Join(rowBuf, vbCrLf) & vbCrLf
            bufCount = 0
        End If

        ' Export any Multi-Valued Field child rows
        If mvfCount > 0 Then
            parentVal = FormatDaoValue(rs.Fields(pkColIdx).Value, exportTypes(0))
            For m = 0 To mvfCount - 1
                Set childRs = rs.Fields(mvfIndices(m)).Value
                If Not childRs Is Nothing Then
                    Do While Not childRs.EOF
                        childVal = FormatDaoValue(childRs.Fields(0).Value, 10)
                        mvfStreams(m).WriteText FormatCsvField(parentVal) & "," & FormatCsvField(childVal) & vbCrLf
                        mvfRows(m) = mvfRows(m) + 1
                        childRs.MoveNext
                    Loop
                    childRs.Close
                    Set childRs = Nothing
                End If
            Next m
        End If

        rs.MoveNext
    Loop

    If bufCount > 0 Then
        ReDim Preserve rowBuf(0 To bufCount - 1)
        textStream.WriteText Join(rowBuf, vbCrLf) & vbCrLf
    End If

    SaveTextStreamUtf8NoBom textStream, outputDir & "\" & tableName & ".csv"
    textStream.Close
    Set textStream = Nothing

    ' Save MVF junction CSVs if present
    If mvfCount > 0 Then
        For m = 0 To mvfCount - 1
            SaveTextStreamUtf8NoBom mvfStreams(m), outputDir & "\" & mvfFiles(m)
            mvfStreams(m).Close
            Set mvfStreams(m) = Nothing
            outMvfJsonEntries.Add _
                "    {" & vbCrLf & _
                "      ""legacy_table"": """ & JsonEscape(tableName) & """," & vbCrLf & _
                "      ""legacy_column"": """ & JsonEscape(mvfNames(m)) & """," & vbCrLf & _
                "      ""csv_file"": """ & JsonEscape(mvfFiles(m)) & """," & vbCrLf & _
                "      ""rows"": " & mvfRows(m) & vbCrLf & _
                "    }"
        Next m
    End If

    rs.Close
    Set rs = Nothing

    elapsedMs = CLng(Abs(Timer - rowStart) * 1000#)

    Dim skippedJson As String
    If skippedCount > 0 Then
        ReDim Preserve skippedArr(0 To skippedCount - 1)
        outSkippedCols = Join(skippedArr, ", ")
        skippedJson = "["
        For i = 0 To skippedCount - 1
            If i > 0 Then skippedJson = skippedJson & ", "
            skippedJson = skippedJson & """" & JsonEscape(skippedArr(i)) & """"
        Next i
        skippedJson = skippedJson & "]"
    Else
        skippedJson = "[]"
    End If

    ExportSingleTable = _
        "    {" & vbCrLf & _
        "      ""legacy_table"": """ & JsonEscape(tableName) & """," & vbCrLf & _
        "      ""csv_file"": """ & JsonEscape(tableName & ".csv") & """," & vbCrLf & _
        "      ""rows"": " & outRowCount & "," & vbCrLf & _
        "      ""exported_columns"": " & exportCount & "," & vbCrLf & _
        "      ""skipped_binary_columns"": " & skippedJson & "," & vbCrLf & _
        "      ""elapsed_ms"": " & elapsedMs & vbCrLf & _
        "    }"
    Exit Function

ErrHandler:
    On Error Resume Next
    If Not childRs Is Nothing Then childRs.Close
    If Not rs Is Nothing Then rs.Close
    If Not textStream Is Nothing Then textStream.Close
    Err.Raise Err.Number, "ExportSingleTable(" & tableName & ")", Err.Description
End Function

' -----------------------------------------------------------------------------
' Formatting Helpers (RFC-4180 + Culture-Invariant Numbers/Dates/Booleans)
' -----------------------------------------------------------------------------
Private Function FormatCsvField(ByVal value As String) As String
    If Len(value) = 0 Then
        FormatCsvField = ""
        Exit Function
    End If
    If InStr(1, value, ",", vbBinaryCompare) > 0 _
       Or InStr(1, value, """", vbBinaryCompare) > 0 _
       Or InStr(1, value, vbCr, vbBinaryCompare) > 0 _
       Or InStr(1, value, vbLf, vbBinaryCompare) > 0 Then
        FormatCsvField = """" & Replace(value, """", """""") & """"
    Else
        FormatCsvField = value
    End If
End Function

Private Function FormatDaoValue(ByVal rawVal As Variant, ByVal daoType As Long) As String
    If IsNull(rawVal) Or IsEmpty(rawVal) Then
        FormatDaoValue = ""
        Exit Function
    End If

    If daoType = DAO_BOOLEAN Or VarType(rawVal) = vbBoolean Then
        If CBool(rawVal) Then
            FormatDaoValue = "-1"
        Else
            FormatDaoValue = "0"
        End If
        Exit Function
    End If

    If daoType = DAO_DATE Or daoType = DAO_DATE_EXTENDED Or VarType(rawVal) = vbDate Then
        ' Escaped \- and \: guarantee ISO separators regardless of Windows locale
        FormatDaoValue = Format$(CDate(rawVal), "yyyy\-mm\-dd hh\:nn\:ss")
        Exit Function
    End If

    Select Case VarType(rawVal)
        Case vbCurrency, vbDecimal
            FormatDaoValue = NormalizeLocaleDecimal(CStr(rawVal))
        Case vbSingle, vbDouble
            Dim s As String
            s = Trim$(Str$(rawVal))
            If Left$(s, 1) = "." Then
                s = "0" & s
            ElseIf Left$(s, 2) = "-." Then
                s = "-0." & Mid$(s, 3)
            End If
            FormatDaoValue = s
        Case vbByte, vbInteger, vbLong
            FormatDaoValue = CStr(rawVal)
        Case Else
            If daoType = DAO_CURRENCY Or daoType = DAO_DECIMAL Then
                FormatDaoValue = NormalizeLocaleDecimal(CStr(rawVal))
            Else
                FormatDaoValue = CStr(rawVal)
            End If
    End Select
End Function

Private Function NormalizeLocaleDecimal(ByVal numText As String) As String
    Static locDec As String
    If Len(locDec) = 0 Then
        locDec = Mid$(CStr(1.5), 2, 1)
    End If
    If locDec <> "." Then
        NormalizeLocaleDecimal = Replace(numText, locDec, ".")
    Else
        NormalizeLocaleDecimal = numText
    End If
End Function

' -----------------------------------------------------------------------------
' UTF-8 (No BOM) Stream Writer via Late-Bound ADODB.Stream
' -----------------------------------------------------------------------------
Private Sub SaveTextStreamUtf8NoBom(ByVal textStream As Object, ByVal targetPath As String)
    Dim binStream As Object

    textStream.Position = 0
    textStream.Type = AD_TYPE_BINARY

    ' Strip the 3-byte UTF-8 BOM (EF BB BF) emitted by ADODB.Stream
    If textStream.Size >= 3 Then
        textStream.Position = 3
    End If

    Set binStream = CreateObject("ADODB.Stream")
    binStream.Type = AD_TYPE_BINARY
    binStream.Open
    If textStream.Size > textStream.Position Then
        textStream.CopyTo binStream
    End If
    binStream.SaveToFile targetPath, AD_SAVE_CREATE_OVERWRITE
    binStream.Close
    Set binStream = Nothing
End Sub

Private Sub WriteUtf8NoBomFile(ByVal targetPath As String, ByVal content As String)
    Dim textStream As Object
    Set textStream = CreateObject("ADODB.Stream")
    textStream.Type = AD_TYPE_TEXT
    textStream.Charset = "utf-8"
    textStream.Open
    textStream.WriteText content
    SaveTextStreamUtf8NoBom textStream, targetPath
    textStream.Close
    Set textStream = Nothing
End Sub

' -----------------------------------------------------------------------------
' Table Discovery & Pure-VBA SCHEMA_MAPPING.json Table Extractor
' -----------------------------------------------------------------------------
Private Function IsLinkedTable(ByVal db As DAO.Database, ByVal tableName As String) As Boolean
    On Error GoTo NotLinked
    Dim td As DAO.TableDef
    Set td = db.TableDefs(tableName)
    IsLinkedTable = (Len(Trim$(td.Connect)) > 0)
    Exit Function
NotLinked:
    IsLinkedTable = False
End Function

Private Function CollectEligibleTables(ByVal db As DAO.Database) As Collection
    Dim result As New Collection
    Dim td As DAO.TableDef
    Dim tName As String

    For Each td In db.TableDefs
        tName = td.Name
        If StrComp(Left$(tName, 4), "MSys", vbTextCompare) = 0 _
           Or StrComp(Left$(tName, 4), "~TMP", vbTextCompare) = 0 _
           Or StrComp(Left$(tName, 4), "USys", vbTextCompare) = 0 Then
            GoTo NextTable
        End If
        ' Export local tables only (Connect = ""); skip all linked tables (Access backends, ODBC, Excel, SharePoint)
        If Len(Trim$(td.Connect)) > 0 Then
            GoTo NextTable
        End If
        result.Add tName
NextTable:
    Next td

    Set CollectEligibleTables = result
End Function

Private Function ReadUtf8FileText(ByVal filePath As String) As String
    Dim st As Object
    Set st = CreateObject("ADODB.Stream")
    st.Type = AD_TYPE_TEXT
    st.Charset = "utf-8"
    st.Open
    st.LoadFromFile filePath
    ReadUtf8FileText = st.ReadText(-1)
    st.Close
    Set st = Nothing
End Function

' Extracts immediate child keys of the top-level "tables": { ... } object in SCHEMA_MAPPING.json
Private Function ParseTableNamesFromMappingJson(ByVal jsonPath As String) As Collection
    Dim result As New Collection
    Dim raw As String
    Dim pos As Long
    Dim n As Long
    Dim depth As Long
    Dim inStrFlag As Boolean
    Dim escaped As Boolean
    Dim ch As String
    Dim keyStart As Long
    Dim keyName As String
    Dim nextNonWs As String

    raw = ReadUtf8FileText(jsonPath)
    pos = InStr(1, raw, """tables""", vbBinaryCompare)
    If pos = 0 Then
        Set ParseTableNamesFromMappingJson = result
        Exit Function
    End If

    ' Advance to opening '{' of the "tables" object
    pos = InStr(pos + 8, raw, "{", vbBinaryCompare)
    If pos = 0 Then
        Set ParseTableNamesFromMappingJson = result
        Exit Function
    End If

    n = Len(raw)
    depth = 1
    pos = pos + 1
    inStrFlag = False
    escaped = False

    Do While pos <= n And depth > 0
        ch = Mid$(raw, pos, 1)
        If inStrFlag Then
            If escaped Then
                escaped = False
            ElseIf ch = "\" Then
                escaped = True
            ElseIf ch = """" Then
                inStrFlag = False
                If depth = 1 And keyStart > 0 Then
                    keyName = Mid$(raw, keyStart, pos - keyStart)
                    nextNonWs = PeekNextNonWhitespace(raw, pos + 1)
                    If nextNonWs = ":" Then
                        result.Add UnescapeJsonString(keyName)
                    End If
                    keyStart = 0
                End If
            End If
        Else
            If ch = """" Then
                inStrFlag = True
                If depth = 1 Then
                    keyStart = pos + 1
                Else
                    keyStart = 0
                End If
            ElseIf ch = "{" Then
                depth = depth + 1
            ElseIf ch = "}" Then
                depth = depth - 1
            End If
        End If
        pos = pos + 1
    Loop

    Set ParseTableNamesFromMappingJson = result
End Function

Private Function PeekNextNonWhitespace(ByVal text As String, ByVal startPos As Long) As String
    Dim i As Long
    Dim ch As String
    For i = startPos To Len(text)
        ch = Mid$(text, i, 1)
        If ch <> " " And ch <> vbTab And ch <> vbCr And ch <> vbLf Then
            PeekNextNonWhitespace = ch
            Exit Function
        End If
    Next i
    PeekNextNonWhitespace = ""
End Function

Private Function UnescapeJsonString(ByVal s As String) As String
    Dim tmp As String
    tmp = Replace(s, "\""", """")
    tmp = Replace(tmp, "\\", "\")
    UnescapeJsonString = tmp
End Function

' -----------------------------------------------------------------------------
' Summary JSON & Path / Dialog Helpers
' -----------------------------------------------------------------------------
Private Function BuildExportSummaryJson( _
    ByVal sourceDbPath As String, _
    ByVal tableEntries As Collection, _
    ByVal mvfEntries As Collection _
) As String
    Dim sb As String
    sb = "{" & vbCrLf & _
         "  ""source_db"": """ & JsonEscape(sourceDbPath) & """," & vbCrLf & _
         "  ""exported_at_local"": """ & Format$(Now(), "yyyy\-mm\-dd\Thh\:nn\:ss") & """," & vbCrLf & _
         "  ""extractor"": ""AccessMigrationDataExporter.accda""," & vbCrLf & _
         "  ""tables"": [" & vbCrLf & _
         JoinCollection(tableEntries, "," & vbCrLf) & vbCrLf & _
         "  ]," & vbCrLf & _
         "  ""mvf_tables"": [" & vbCrLf & _
         JoinCollection(mvfEntries, "," & vbCrLf) & vbCrLf & _
         "  ]" & vbCrLf & _
         "}" & vbCrLf
    BuildExportSummaryJson = sb
End Function

Private Function JoinCollection(ByVal col As Collection, ByVal sep As String) As String
    If col.Count = 0 Then
        JoinCollection = ""
        Exit Function
    End If
    Dim arr() As String
    Dim i As Long
    ReDim arr(0 To col.Count - 1)
    For i = 1 To col.Count
        arr(i - 1) = CStr(col(i))
    Next i
    JoinCollection = Join(arr, sep)
End Function

Private Function JsonEscape(ByVal s As String) As String
    Dim r As String
    r = Replace(s, "\", "\\")
    r = Replace(r, """", "\""")
    r = Replace(r, vbCr, "\r")
    r = Replace(r, vbLf, "\n")
    r = Replace(r, vbTab, "\t")
    JsonEscape = r
End Function

Private Function PickFolderDialog(ByVal title As String, ByVal initialPath As String) As String
    Dim fd As Object
    Set fd = Application.FileDialog(MSO_FILE_DIALOG_FOLDER_PICKER)
    fd.Title = title
    fd.AllowMultiSelect = False
    If Len(initialPath) > 0 Then
        fd.InitialFileName = TrimTrailingSlash(initialPath) & "\"
    End If
    If fd.Show = -1 Then
        PickFolderDialog = CStr(fd.SelectedItems(1))
    Else
        PickFolderDialog = ""
    End If
End Function

Private Function PickFileDialog( _
    ByVal title As String, _
    ByVal filterDesc As String, _
    ByVal filterExt As String, _
    ByVal initialDir As String _
) As String
    Dim fd As Object
    Set fd = Application.FileDialog(MSO_FILE_DIALOG_FILE_PICKER)
    fd.Title = title
    fd.AllowMultiSelect = False
    fd.Filters.Clear
    fd.Filters.Add filterDesc, filterExt
    If Len(initialDir) > 0 Then
        fd.InitialFileName = TrimTrailingSlash(initialDir) & "\"
    End If
    If fd.Show = -1 Then
        PickFileDialog = CStr(fd.SelectedItems(1))
    Else
        PickFileDialog = ""
    End If
End Function

Private Function TrimTrailingSlash(ByVal p As String) As String
    Do While Len(p) > 3 And Right$(p, 1) = "\"
        p = Left$(p, Len(p) - 1)
    Loop
    TrimTrailingSlash = p
End Function

Private Function GetParentFolder(ByVal fullPath As String) As String
    Dim slashPos As Long
    slashPos = InStrRev(fullPath, "\")
    If slashPos > 0 Then
        GetParentFolder = Left$(fullPath, slashPos - 1)
    Else
        GetParentFolder = ""
    End If
End Function

Private Function GetFileStem(ByVal fullPath As String) As String
    Dim slashPos As Long
    Dim dotPos As Long
    Dim fname As String
    slashPos = InStrRev(fullPath, "\")
    If slashPos > 0 Then
        fname = Mid$(fullPath, slashPos + 1)
    Else
        fname = fullPath
    End If
    dotPos = InStrRev(fname, ".")
    If dotPos > 0 Then
        GetFileStem = Left$(fname, dotPos - 1)
    Else
        GetFileStem = fname
    End If
End Function

Private Sub EnsureFolderExists(ByVal folderPath As String)
    Dim parts() As String
    Dim curr As String
    Dim i As Long
    Dim startIdx As Long

    If Len(folderPath) = 0 Then Exit Sub
    If Len(Dir$(folderPath, vbDirectory)) > 0 Then Exit Sub

    parts = Split(folderPath, "\")
    If Left$(folderPath, 2) = "\\" Then
        If UBound(parts) < 3 Then Exit Sub
        curr = "\\" & parts(2) & "\" & parts(3)
        startIdx = 4
    Else
        curr = parts(0)
        startIdx = 1
    End If

    For i = startIdx To UBound(parts)
        If Len(parts(i)) > 0 Then
            curr = curr & "\" & parts(i)
            If Len(Dir$(curr, vbDirectory)) = 0 Then
                MkDir curr
            End If
        End If
    Next i
End Sub
