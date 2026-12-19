Attribute VB_GlobalNameSpace = False
Attribute VB_Creatable = True
Attribute VB_PredeclaredId = True
Attribute VB_Exposed = False
Option Compare Database
Option Explicit
'To Do: Add error handling

Private Sub Form_AfterDelConfirm(Status As Integer)
10        On Error GoTo Err_Handler

20        DoCmd.RunMacro "macMainMenu_UpdateSubs"

Exit_Handler:
30        Exit Sub

Err_Handler:
40        g_ErrorHandler.HandleError "Form_frmEmployeeDetail", "Form_AfterDelConfirm"
50        Resume Exit_Handler
End Sub

Private Sub Form_AfterInsert()
10        On Error GoTo Err_Handler

20        Forms!frmMainMenu.sfrmMainMenu.Requery
30        DoCmd.RunMacro "macMainMenu_UpdateSubs"

Exit_Handler:
40        Exit Sub

Err_Handler:
50        g_ErrorHandler.HandleError "Form_frmEmployeeDetail", "Form_AfterInsert"
60        Resume Exit_Handler
End Sub

Private Sub Form_Close()
10        On Error GoTo Err_Handler

20        Forms!frmMainMenu.sfrmMainMenu.Requery
30        DoCmd.RunMacro "macMainMenu_UpdateSubs"

Exit_Handler:
40        Exit Sub

Err_Handler:
50        g_ErrorHandler.HandleError "Form_frmEmployeeDetail", "Form_Close"
60        Resume Exit_Handler
End Sub

Private Sub Form_Current()
10        On Error GoTo Err_Handler

20        Me.cmdAddEmployee.Visible = Not Me.NewRecord

Exit_Handler:
30        Exit Sub

Err_Handler:
40        g_ErrorHandler.HandleError "Form_frmEmployeeDetail", "Form_Current"
50        Resume Exit_Handler
End Sub
