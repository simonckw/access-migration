Attribute VB_Name = "modStartup"
Option Compare Database
Option Explicit

'NOTE:
'   The VBA code uses line numbers, so the error handler can report on which line the error occurred.
'   If you want to remove them, search online for "Remove line numbers in VBA" and you can find the code to do so.
Public Function GetSystemSetting(ByVal SystemSettingID As enumSystemSettings) As Variant
10        On Error GoTo Err_Handler

          Dim v                   As Variant

20        v = DLookup("SettingValue", "SystemSettings", "SettingID = " & SystemSettingID)

          'Conversion from string, and to support regional settings.
30        Select Case SystemSettingID
              Case enumSystemSettings.ssTaxRate
40                v = CSng(v / 1000)            'Divide by 1000 to get Single value. See comment in table SystemSettings.
50            Case enumSystemSettings.ssLastResetDate
60                v = CDate(v)
70            Case enumSystemSettings.ssFirstTimeRun, enumSystemSettings.ssShowWelcome
80                v = CBool(v)
90            Case Else
100               Debug.Assert False      'Unexpected SystemSettingID passed in.
110       End Select

Exit_Handler:
120       GetSystemSetting = v
130       Exit Function

Err_Handler:
140       g_ErrorHandler.HandleError "modStartup", "GetSystemSetting"
150       Resume Exit_Handler
End Function

Public Function Get_EmployeeFNLN(EmployeeID As Long) As String
10        On Error GoTo Err_Handler

          Dim varLookup           As Variant

20        varLookup = DLookup("FullNameFNLN", "qrycboEmployees", "EmployeeID=" & EmployeeID)

30        If IsNull(varLookup) Then
              'User not found in the employee table
40            Get_EmployeeFNLN = "Error Employee Not Found"
50        Else
60            Get_EmployeeFNLN = varLookup
70        End If


Exit_Handler:
80        Exit Function

Err_Handler:
90        g_ErrorHandler.HandleError "modStartup", "Get_EmployeeFNLN"
100       Resume Exit_Handler
End Function

Public Sub SaveSystemSetting(ByVal SystemSettingID As enumSystemSettings, ByVal varValue As Variant)
10        On Error GoTo Err_Handler

          Dim sql                 As String

          'Conversion to support regional settings.
20        Select Case SystemSettingID
              Case enumSystemSettings.ssLastResetDate
30                varValue = ToAccessDate(varValue)
40        End Select

50        sql = "Update SystemSettings set SettingValue = '" & varValue & "' where SettingID = " & SystemSettingID
60        CurrentDb.Execute sql, dbFailOnError

Exit_Handler:
70        Exit Sub

Err_Handler:
80        g_ErrorHandler.HandleError "modStartup", "SaveSystemSetting"
90        Resume Exit_Handler
End Sub

Public Sub SetAppTitle(ByVal bolIncludeUserName As Boolean)
10        On Error GoTo Err_Handler


20        If bolIncludeUserName = False Then
30            CurrentDb.Properties("AppTitle") = AppName & Space(2) & APP_VERSION
40        Else
50            CurrentDb.Properties("AppTitle") = AppName & Space(2) & APP_VERSION & Space(5) & Get_EmployeeFNLN(TempVars!UserID)
60        End If

70        RefreshTitleBar

Exit_Handler:
80        Exit Sub

Err_Handler:
90        g_ErrorHandler.HandleError "modStartup", "SetAppTitle"
100       Resume Exit_Handler
End Sub

Public Function Startup()
10        On Error GoTo Err_Handler

          Dim strUserName         As String
          Dim varEmployeeID       As Variant
          Dim varShowWelcome      As Variant

20        Application.SetOption "Error Trapping", 2   'AddDataMacros calls HasField, which will fail if Error Trapping is set to "Break on all errors.". The setting is in VBA window > Tools > Options > General.

          'Initialize global variables.
30        Set modGlobal.g_ErrorHandler = New clsErrorHandler

          'Set the Application main window Title
40        modStartup.SetAppTitle False

50        OneTimeProcessing

          'Show the Welcome form
60        varShowWelcome = GetSystemSetting(ssShowWelcome)
70        If varShowWelcome = True Then
80            DoCmd.OpenForm "frmWelcome", acNormal, , , , acDialog
90        End If

          'Get the User's Windows Login
100       strUserName = Environ("UserName")
110       TempVars!WindowsUserName = strUserName

          'Is the User in the Employee table?
120       varEmployeeID = DLookup("EmployeeID", "Employees", "WindowsUserName='" & strUserName & "'")

130       If IsNull(varEmployeeID) Then
140           DoCmd.OpenForm "frmCredentials", acNormal, , , , acDialog
150           varEmployeeID = DLookup("EmployeeID", "Employees", "WindowsUserName='" & strUserName & "'")
160           TempVars!UserID = varEmployeeID
170       Else
180           TempVars!UserID = varEmployeeID
190           DoCmd.OpenForm "frmLogin", acNormal, , , , acDialog
200       End If

210       modStartup.SetAppTitle True

Exit_Handler:
220       Exit Function

Err_Handler:
230       g_ErrorHandler.HandleError "modStartup", "Startup"
240       Resume Exit_Handler
End Function
