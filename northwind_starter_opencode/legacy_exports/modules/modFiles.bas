Attribute VB_Name = "modFiles"
Option Compare Database
Option Explicit

Public Sub StringToFile(ByVal strPath As String, ByVal theString As Variant)
10        On Error GoTo Err_Handler

          Dim intFile             As Integer

20        intFile = FreeFile

30        Open strPath For Output As #intFile
40        Print #intFile, theString
50        Close #intFile

Exit_Handler:
60        Exit Sub

Err_Handler:
70        g_ErrorHandler.HandleError "modFiles", "StringToFile"
80        Resume Exit_Handler
End Sub
