Attribute VB_GlobalNameSpace = False
Attribute VB_Creatable = True
Attribute VB_PredeclaredId = True
Attribute VB_Exposed = False
Option Compare Database
Option Explicit

Private Sub txtOrderID_Click()
10        On Error GoTo Err_Handler

20        DoCmd.OpenForm "frmOrderDetails", WhereCondition:="OrderID = " & Me.txtOrderID, windowmode:=acDialog

Exit_Handler:
30        Exit Sub

Err_Handler:
40        g_ErrorHandler.HandleError "Form_sfrmEmployeeDetail_OrderList", "OrderID_Click"
50        Resume Exit_Handler
End Sub
