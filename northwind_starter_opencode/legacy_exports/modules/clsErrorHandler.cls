VERSION 1.0 CLASS
BEGIN
  MultiUse = -1  'True
END
Attribute VB_Name = "clsErrorHandler"
Attribute VB_GlobalNameSpace = False
Attribute VB_Creatable = False
Attribute VB_PredeclaredId = False
Attribute VB_Exposed = False
Option Compare Database
Option Explicit

Private Const LOGFILENAME   As String = "Northwind-Starter.log"
Private m_strLogFilePath    As String

Public Sub ErrorHandlerExample()
10        On Error GoTo Err_Handler

          'Code goes here.

Exit_Handler:
20        Exit Sub

Err_Handler:
30        g_ErrorHandler.HandleError "g_ErrorHandler", "ErrorHandlerExample"
40        Resume Exit_Handler
End Sub

Private Sub Class_Initialize()
      'NOTE: better not use error handler in this procedure, which sets up the error handler.

      'Create full path to error log file in same folder as current database, by concatenating the folder, a backslash, and a filename.
10        m_strLogFilePath = CurrentProject.Path & "\" & LOGFILENAME

End Sub

Public Sub HandleError(ByVal strModuleName As String, ByVal strProcedureName As String)
          Dim lngError            As Long
          Dim lngErrorLine        As Long
          Dim strError            As String
          Dim strMsg              As String

          'Get the current error information
10        strError = Err.Description
20        lngError = Err.Number
30        lngErrorLine = Erl                  'If no line number, this will be 0.

40        If lngError = 2501 Then Exit Sub    '2501 = The OpenForm action was canceled. Not really an error.

          'Log the error, even before we show it to the user.
50        LogErrorToFile strError, lngError, lngErrorLine, strModuleName, strProcedureName

          'Compose the error message by concatenating substrings.
60        strMsg = "The following error has occurred: " & vbCrLf
70        strMsg = strMsg & strError & vbCrLf
80        If lngErrorLine <> 0 Then strMsg = strMsg & "On line " & lngErrorLine & vbCrLf
90        strMsg = strMsg & "Error number: " & lngError

          'Show the message to the user. A developer running ACCDB can hit Ctrl+Break and Step in the debugger to get to the calling procedure.
100       MsgBox strMsg, vbCritical
End Sub

Private Sub LogErrorToFile(ByVal strError As String, ByVal lngError As Long, ByVal lngErrorLine As Long, ByVal strModuleName As String, ByVal strProcedureName As String)
10        On Error GoTo Err_Handler

          Dim intFile             As Integer

20        intFile = FreeFile
30        Open m_strLogFilePath For Append As intFile

40        Print #intFile, "Current Time   : " & Now
50        Print #intFile, "Module         : " & strModuleName
60        Print #intFile, "Procedure      : " & strProcedureName
70        Print #intFile, "Error String   : " & strError
80        Print #intFile, "Error Number   : " & lngError
90        Print #intFile, "Error Line     : " & IIf(lngErrorLine = 0, "<none>", lngErrorLine)
100       Print #intFile, "User           : " & Environ$("USERNAME")
110       Print #intFile, "Machine        : " & Environ$("COMPUTERNAME")
120       Print #intFile, "---------------"

130       Close #intFile

Exit_Handler:
140       Exit Sub

Err_Handler:
          'Do not call the error handler, or you may get recursive errors. Better to ignore it.  g_ErrorHandler.HandleError "g_ErrorHandler", "LogErrorToFile"
150       Debug.Print "Unable to LogErrorToFile. Error number: " & Err.Number & ", Description: " & Err.Description
160       Resume Exit_Handler
End Sub
