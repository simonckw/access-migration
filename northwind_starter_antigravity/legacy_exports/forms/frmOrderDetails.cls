Attribute VB_GlobalNameSpace = False
Attribute VB_Creatable = True
Attribute VB_PredeclaredId = True
Attribute VB_Exposed = False
Option Compare Database
Option Explicit

Private Sub cmdDeleteOrder_Click()
10        On Error GoTo Err_Handler

20        If Me.StatusID = enumOrderStatus.osNew Or Me.StatusID = enumOrderStatus.osInvoiced Then
30            If MsgBox("Are you sure you want to permanently delete this record?", vbYesNo Or vbQuestion) = vbYes Then
40                RunCommand acCmdDeleteRecord

                  'Requery orders list, so this record will no longer show.
50                RequeryOrdersList
60            End If
70        Else
80            MsgBox "An order can only be deleted before it is Shipped or Closed.", vbExclamation
90        End If

Exit_Handler:
100       Exit Sub

Err_Handler:
110       g_ErrorHandler.HandleError "Form_frmOrderDetails", "cmdDeleteOrder_Click"
120       Resume Exit_Handler
End Sub

Private Sub cmdReceivePayment_Click()
10        On Error GoTo Err_Handler

20        If MsgBox("Was the order paid today?", vbYesNo Or vbQuestion) = vbYes Then
30            Me.PaidDate = Date
40            Me.StatusID = enumOrderStatus.osPaid
50            RunCommand acCmdSaveRecord      'Save record, so Requery below will pick up the new value.

              'Requery subform, so new status will show.
60            RequeryOrdersList

              'Change the color of the action label.
70            DoCmd.RunMacro "macOrderDetails_SetColor"
80        End If


Exit_Handler:
90        Exit Sub

Err_Handler:
100       g_ErrorHandler.HandleError "Form_frmOrderDetails", "cmdReceivePayment_Click"
110       Resume Exit_Handler
End Sub

Private Sub cmdShipOrder_Click()
10        On Error GoTo Err_Handler

20        If MsgBox("Was the order shipped today?", vbYesNo Or vbQuestion) = vbYes Then
30            Me.ShippedDate = Date
40            Me.StatusID = enumOrderStatus.osShipped
50            RunCommand acCmdSaveRecord      'Save record, so Requery below will pick up the new value.

              'Requery subform, so new status will show.
60            RequeryOrdersList

              'Change the color of the action label.
70            DoCmd.RunMacro "macOrderDetails_SetColor"
80        End If


Exit_Handler:
90        Exit Sub

Err_Handler:
100       g_ErrorHandler.HandleError "Form_frmOrderDetails", "cmdShipOrder_Click"
110       Resume Exit_Handler
End Sub

Public Function RequeryOrdersList()
10        On Error GoTo Err_Handler

20        If Forms!frmMainMenu!sfrmMainMenu.SourceObject = "sfrmOrders" Then
30            Forms!frmMainMenu!sfrmMainMenu.Requery
40        End If

Exit_Handler:
50        Exit Function

Err_Handler:
60        g_ErrorHandler.HandleError "Form_frmOrderDetails", "RequeryOrdersList"
70        Resume Exit_Handler
End Function
