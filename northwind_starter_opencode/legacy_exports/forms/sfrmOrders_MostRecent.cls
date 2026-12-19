Attribute VB_GlobalNameSpace = False
Attribute VB_Creatable = True
Attribute VB_PredeclaredId = True
Attribute VB_Exposed = False
Option Compare Database
Option Explicit

Private Sub txtOrderID_Click()
10        On Error GoTo Err_Handler

20        Me.Parent.Filter = "OrderID=" & Me.txtOrderID
30        Me.Parent.FilterOn = True       'Apply the new filter.

Exit_Handler:
40        Exit Sub

Err_Handler:
50        g_ErrorHandler.HandleError "Form_sfrmOrders_MostRecent", "OrderID_Click"
60        Resume Exit_Handler
End Sub
