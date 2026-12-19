Attribute VB_Name = "modDebug"
Option Compare Database
Option Explicit

Public Sub NotImplemented(Optional ByVal strMsg As String)
10        On Error GoTo Err_Handler

20        strMsg = "This feature is not yet implemented." & vbCrLf & strMsg
30        MsgBox strMsg, vbExclamation

Exit_Handler:
40        Exit Sub

Err_Handler:
50        g_ErrorHandler.HandleError "modDebug", "NotImplemented"
60        Resume Exit_Handler
End Sub
