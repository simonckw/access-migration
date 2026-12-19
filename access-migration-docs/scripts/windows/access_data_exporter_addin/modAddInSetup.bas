Attribute VB_Name = "modAddInSetup"
Option Compare Database
Option Explicit

' =============================================================================
' MS Access Migration Data Exporter - Double-Click Self-Installer (HKCU)
'
' Works identically to msaccess-vcs-addin (Version Control.accda):
'   - Zero Administrator permissions (writes strictly to HKCU + %APPDATA%)
'   - Zero PowerShell, zero cmd.exe, zero reg.exe, zero WScript.Shell
'   - Uses native Windows advapi32.dll + kernel32.dll (32-bit & 64-bit PtrSafe)
'   - Never triggers Access Add-In Manager's HKLM permission error
'
' One-time author build step (inside blank .accdb):
'   1. Import modMigrationDataExport.bas and modAddInSetup.bas (Alt+F11)
'   2. Immediate Window (Ctrl+G): BuildSelfInstaller   (creates AutoExec macro)
'   3. Save, close MS Access, rename to AccessMigrationDataExporter.accda
'   4. Double-click AccessMigrationDataExporter.accda -> click YES to install!
' =============================================================================

Private Const ADDIN_FILENAME As String = "AccessMigrationDataExporter.accda"
Private Const MENU_ENTRY_NAME As String = "Export Data for Migration (CSV)"
Private Const ENTRY_EXPRESSION As String = "=RunMigrationDataExport()"

Private Const HKEY_CURRENT_USER As Long = &H80000001
Private Const KEY_WRITE As Long = &H20006
Private Const REG_OPTION_NON_VOLATILE As Long = 0
Private Const REG_SZ As Long = 1
Private Const REG_DWORD As Long = 4
Private Const ERROR_SUCCESS As Long = 0

#If VBA7 Then
    Private Declare PtrSafe Function RegCreateKeyExA Lib "advapi32.dll" ( _
        ByVal hKey As LongPtr, _
        ByVal lpSubKey As String, _
        ByVal Reserved As Long, _
        ByVal lpClass As String, _
        ByVal dwOptions As Long, _
        ByVal samDesired As Long, _
        ByVal lpSecurityAttributes As LongPtr, _
        ByRef phkResult As LongPtr, _
        ByRef lpdwDisposition As Long _
    ) As Long

    Private Declare PtrSafe Function RegSetValueExString Lib "advapi32.dll" Alias "RegSetValueExA" ( _
        ByVal hKey As LongPtr, _
        ByVal lpValueName As String, _
        ByVal Reserved As Long, _
        ByVal dwType As Long, _
        ByVal lpData As String, _
        ByVal cbData As Long _
    ) As Long

    Private Declare PtrSafe Function RegSetValueExDword Lib "advapi32.dll" Alias "RegSetValueExA" ( _
        ByVal hKey As LongPtr, _
        ByVal lpValueName As String, _
        ByVal Reserved As Long, _
        ByVal dwType As Long, _
        ByRef lpData As Long, _
        ByVal cbData As Long _
    ) As Long

    Private Declare PtrSafe Function RegDeleteKeyA Lib "advapi32.dll" ( _
        ByVal hKey As LongPtr, _
        ByVal lpSubKey As String _
    ) As Long

    Private Declare PtrSafe Function RegCloseKey Lib "advapi32.dll" ( _
        ByVal hKey As LongPtr _
    ) As Long

    Private Declare PtrSafe Function CopyFileA Lib "kernel32.dll" ( _
        ByVal lpExistingFileName As String, _
        ByVal lpNewFileName As String, _
        ByVal bFailIfExists As Long _
    ) As Long
#Else
    Private Declare Function RegCreateKeyExA Lib "advapi32.dll" ( _
        ByVal hKey As Long, _
        ByVal lpSubKey As String, _
        ByVal Reserved As Long, _
        ByVal lpClass As String, _
        ByVal dwOptions As Long, _
        ByVal samDesired As Long, _
        ByVal lpSecurityAttributes As Long, _
        ByRef phkResult As Long, _
        ByRef lpdwDisposition As Long _
    ) As Long

    Private Declare Function RegSetValueExString Lib "advapi32.dll" Alias "RegSetValueExA" ( _
        ByVal hKey As Long, _
        ByVal lpValueName As String, _
        ByVal Reserved As Long, _
        ByVal dwType As Long, _
        ByVal lpData As String, _
        ByVal cbData As Long _
    ) As Long

    Private Declare Function RegSetValueExDword Lib "advapi32.dll" Alias "RegSetValueExA" ( _
        ByVal hKey As Long, _
        ByVal lpValueName As String, _
        ByVal Reserved As Long, _
        ByVal dwType As Long, _
        ByRef lpData As Long, _
        ByVal cbData As Long _
    ) As Long

    Private Declare Function RegDeleteKeyA Lib "advapi32.dll" ( _
        ByVal hKey As Long, _
        ByVal lpSubKey As String _
    ) As Long

    Private Declare Function RegCloseKey Lib "advapi32.dll" ( _
        ByVal hKey As Long _
    ) As Long

    Private Declare Function CopyFileA Lib "kernel32.dll" ( _
        ByVal lpExistingFileName As String, _
        ByVal lpNewFileName As String, _
        ByVal bFailIfExists As Long _
    ) As Long
#End If

' -----------------------------------------------------------------------------
' One-Time Build Helper (run once in Immediate Window: BuildSelfInstaller)
' Creates the AutoExec macro so double-clicking the .accda self-installs it.
' -----------------------------------------------------------------------------
Public Sub BuildSelfInstaller()
    On Error GoTo ErrHandler

    Dim tempFile As String
    Dim ff As Integer

    tempFile = Environ$("TEMP") & "\mig_addin_autoexec.txt"
    ff = FreeFile
    Open tempFile For Output As #ff
    Print #ff, "Version =196611"
    Print #ff, "ColumnsShown =0"
    Print #ff, "Begin"
    Print #ff, "    Action =""RunCode"""
    Print #ff, "    Argument =""OnAddInDirectOpen()"""
    Print #ff, "End"
    Close #ff

    Application.LoadFromText acMacro, "AutoExec", tempFile
    On Error Resume Next
    Kill tempFile
    On Error GoTo ErrHandler

    MsgBox "AutoExec self-installer macro created!" & vbCrLf & vbCrLf & _
           "You can now either:" & vbCrLf & _
           "  - Run InstallAddInPerUser right now from the Immediate Window, OR" & vbCrLf & _
           "  - Close MS Access, rename this file to " & ADDIN_FILENAME & ", and double-click it anytime to install/uninstall.", _
           vbInformation, "Self-Installer Ready"
    Exit Sub

ErrHandler:
    MsgBox "BuildSelfInstaller failed (" & Err.Number & "): " & Err.Description, vbCritical, "Add-In Setup"
End Sub

' -----------------------------------------------------------------------------
' AutoExec Entry Point: fires ONLY when user double-clicks the .accda directly
' -----------------------------------------------------------------------------
Public Function OnAddInDirectOpen() As Boolean
    On Error GoTo ErrHandler

    ' Never run when loaded as a library add-in inside another target database
    If StrComp(CurrentDb.Name, CodeDb.Name, vbTextCompare) <> 0 Then
        OnAddInDirectOpen = False
        Exit Function
    End If

    Dim resp As VbMsgBoxResult
    resp = MsgBox( _
        "MS Access Migration Data Exporter Add-In" & vbCrLf & vbCrLf & _
        "Click YES to Install / Update for your Windows account (no Admin required)." & vbCrLf & _
        "Click NO to Uninstall from MS Access." & vbCrLf & _
        "Click CANCEL to open the file for editing.", _
        vbYesNoCancel + vbQuestion, _
        "Migration Data Exporter Installer")

    If resp = vbYes Then
        OnAddInDirectOpen = InstallAddInPerUser(True)
    ElseIf resp = vbNo Then
        OnAddInDirectOpen = UninstallAddInPerUser(True)
    Else
        OnAddInDirectOpen = False
    End If
    Exit Function

ErrHandler:
    MsgBox "Add-In installer error (" & Err.Number & "): " & Err.Description, vbCritical, "Migration Data Exporter"
    OnAddInDirectOpen = False
End Function

' -----------------------------------------------------------------------------
' Per-User HKCU Install (Zero Admin, Zero PowerShell, Zero Add-In Manager)
' -----------------------------------------------------------------------------
Public Function InstallAddInPerUser(Optional ByVal showMessage As Boolean = True) As Boolean
    On Error GoTo ErrHandler

    Dim srcPath As String
    Dim addInsDir As String
    Dim destPath As String
    Dim regSubKey As String
    Dim okCopy As Long

    srcPath = CodeDb.Name
    addInsDir = Environ$("APPDATA") & "\Microsoft\AddIns"
    EnsureDirExists addInsDir
    destPath = addInsDir & "\" & ADDIN_FILENAME

    ' Copy open add-in database via kernel32 CopyFileA (avoids VBA FileCopy Error 70 on open DB)
    If StrComp(srcPath, destPath, vbTextCompare) <> 0 Then
        okCopy = CopyFileA(srcPath, destPath, 0)
        If okCopy = 0 Then
            Err.Raise vbObjectError + 2001, "InstallAddInPerUser", _
                      "Could not copy add-in to " & destPath & " (close other MS Access instances and retry)."
        End If
    End If

    regSubKey = GetMenuAddInSubKey()
    WriteHkcuMenuAddIn regSubKey, ENTRY_EXPRESSION, destPath, 1

    If showMessage Then
        MsgBox "Installed successfully for current user!" & vbCrLf & vbCrLf & _
               "Add-In file: " & destPath & vbCrLf & _
               "Registry key: HKCU\" & regSubKey & vbCrLf & vbCrLf & _
               "Restart MS Access, open any .accdb, and click:" & vbCrLf & _
               "  Database Tools -> Add-ins -> " & MENU_ENTRY_NAME, _
               vbInformation, "Migration Data Exporter Installed"
    End If

    InstallAddInPerUser = True
    Exit Function

ErrHandler:
    If showMessage Then
        MsgBox "Install failed (" & Err.Number & "): " & Err.Description, vbCritical, "Migration Data Exporter"
    End If
    InstallAddInPerUser = False
End Function

' -----------------------------------------------------------------------------
' Per-User HKCU Uninstall
' -----------------------------------------------------------------------------
Public Function UninstallAddInPerUser(Optional ByVal showMessage As Boolean = True) As Boolean
    On Error GoTo ErrHandler

    Dim regSubKey As String
    Dim rc As Long
    Dim destPath As String

    regSubKey = GetMenuAddInSubKey()
    rc = RegDeleteKeyA(HKEY_CURRENT_USER, regSubKey)

    destPath = Environ$("APPDATA") & "\Microsoft\AddIns\" & ADDIN_FILENAME
    If StrComp(CodeDb.Name, destPath, vbTextCompare) <> 0 Then
        If Len(Dir$(destPath)) > 0 Then
            On Error Resume Next
            Kill destPath
            On Error GoTo ErrHandler
        End If
    End If

    If showMessage Then
        MsgBox "Uninstalled '" & MENU_ENTRY_NAME & "' from MS Access (HKCU)." & vbCrLf & _
               "Restart MS Access for the Add-ins menu to refresh.", _
               vbInformation, "Migration Data Exporter Uninstalled"
    End If

    UninstallAddInPerUser = (rc = ERROR_SUCCESS)
    Exit Function

ErrHandler:
    If showMessage Then
        MsgBox "Uninstall failed (" & Err.Number & "): " & Err.Description, vbCritical, "Migration Data Exporter"
    End If
    UninstallAddInPerUser = False
End Function

' -----------------------------------------------------------------------------
' Native advapi32.dll HKCU Registry Writer & Folder Helper
' -----------------------------------------------------------------------------
Private Function GetMenuAddInSubKey() As String
    Dim ver As String
    ver = Trim$(Application.Version)
    If Len(ver) = 0 Then ver = "16.0"
    GetMenuAddInSubKey = "Software\Microsoft\Office\" & ver & "\Access\Menu Add-ins\" & MENU_ENTRY_NAME
End Function

Private Sub WriteHkcuMenuAddIn( _
    ByVal subKey As String, _
    ByVal exprVal As String, _
    ByVal libPath As String, _
    ByVal verDword As Long _
)
    #If VBA7 Then
        Dim hKey As LongPtr
    #Else
        Dim hKey As Long
    #End If
    Dim disp As Long
    Dim rc As Long

    rc = RegCreateKeyExA(HKEY_CURRENT_USER, subKey, 0, vbNullString, REG_OPTION_NON_VOLATILE, KEY_WRITE, 0, hKey, disp)
    If rc <> ERROR_SUCCESS Then
        Err.Raise vbObjectError + 2002, "WriteHkcuMenuAddIn", _
                  "RegCreateKeyExA failed (code " & rc & ") for HKCU\" & subKey
    End If

    rc = RegSetValueExString(hKey, "Expression", 0, REG_SZ, exprVal, Len(exprVal) + 1)
    If rc <> ERROR_SUCCESS Then
        RegCloseKey hKey
        Err.Raise vbObjectError + 2003, "WriteHkcuMenuAddIn", "Failed to write Expression value (code " & rc & ")."
    End If

    rc = RegSetValueExString(hKey, "Library", 0, REG_SZ, libPath, Len(libPath) + 1)
    If rc <> ERROR_SUCCESS Then
        RegCloseKey hKey
        Err.Raise vbObjectError + 2004, "WriteHkcuMenuAddIn", "Failed to write Library value (code " & rc & ")."
    End If

    rc = RegSetValueExDword(hKey, "Version", 0, REG_DWORD, verDword, 4)
    RegCloseKey hKey
    If rc <> ERROR_SUCCESS Then
        Err.Raise vbObjectError + 2005, "WriteHkcuMenuAddIn", "Failed to write Version value (code " & rc & ")."
    End If
End Sub

Private Sub EnsureDirExists(ByVal folderPath As String)
    Dim parts() As String
    Dim curr As String
    Dim i As Long

    If Len(folderPath) = 0 Then Exit Sub
    If Len(Dir$(folderPath, vbDirectory)) > 0 Then Exit Sub

    parts = Split(folderPath, "\")
    curr = parts(0)
    For i = 1 To UBound(parts)
        If Len(parts(i)) > 0 Then
            curr = curr & "\" & parts(i)
            If Len(Dir$(curr, vbDirectory)) = 0 Then
                MkDir curr
            End If
        End If
    Next i
End Sub
