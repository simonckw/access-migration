Attribute VB_GlobalNameSpace = False
Attribute VB_Creatable = True
Attribute VB_PredeclaredId = True
Attribute VB_Exposed = False
Option Compare Database
Option Explicit

Private Const MinCount      As Integer = 1
Private Const MaxCount      As Integer = 5

Private Sub cmdCreate_Click()
10        On Error GoTo Err_Handler

          'Validation.
20        If IsNull(Me.txtCount) Then
30            MsgBox "Please enter a number between " & MinCount & " and " & MaxCount & ".", vbExclamation
40        Else
50            CreateRandomOrders Me.txtCount
60        End If

Exit_Handler:
70        Exit Sub

Err_Handler:
80        g_ErrorHandler.HandleError "Form_sfrmAdmin_InternetOrders", "cmdCreate_Click"
90        Resume Exit_Handler
End Sub

Private Sub txtCount_BeforeUpdate(Cancel As Integer)
10        On Error GoTo Err_Handler

          'Validation
20        If IsNull(Me.txtCount) Or Me.txtCount < MinCount Or Me.txtCount > MaxCount Then
30            MsgBox "Please enter a number between " & MinCount & " and " & MaxCount & ".", vbExclamation
40            Cancel = True       'Prevents the user from exiting the textbox with this bad value.
50        End If

Exit_Handler:
60        Exit Sub

Err_Handler:
70        g_ErrorHandler.HandleError "Form_sfrmAdmin_InternetOrders", "txtCount_BeforeUpdate"
80        Resume Exit_Handler
End Sub
