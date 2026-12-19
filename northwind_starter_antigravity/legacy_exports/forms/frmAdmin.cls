Attribute VB_GlobalNameSpace = False
Attribute VB_Creatable = True
Attribute VB_PredeclaredId = True
Attribute VB_Exposed = False
Option Compare Database
Option Explicit

Private Sub Form_Open(Cancel As Integer)
10        On Error GoTo Err_Handler

20        UpdateSubLabels

Exit_Handler:
30        Exit Sub

Err_Handler:
40        g_ErrorHandler.HandleError "Form_frmAdmin", "Form_Open"
50        Resume Exit_Handler
End Sub

'NOTE:
'   Public so the various subforms can update these labels as well.
Public Sub UpdateSubLabels()
10        On Error GoTo Err_Handler

20        Me.lblSystemSettingsSub.Caption = "Count: " & DCount("*", "SystemSettings")
30        Me.lblInternetOrdersSub.Caption = "Last 30 days: " & DCount("*", "Orders", "EmployeeID = " & INTERNET_SALES_EMPLOYEEID & " and OrderDate > #" & ToAccessDate(DateAdd("d", -30, Date)) & "#")
40        Me.lblResetDatesSub.Caption = "Last Reset: " & GetSystemSetting(ssLastResetDate)

          'Set the ControlTipText so Screen Readers can read the label. This is required to pass Accessibility.
50        Me.lblSystemSettingsSub.ControlTipText = Me.lblSystemSettingsSub.Caption
60        Me.lblInternetOrdersSub.ControlTipText = Me.lblInternetOrdersSub.Caption
70        Me.lblResetDatesSub.ControlTipText = Me.lblResetDatesSub.Caption

Exit_Handler:
80        Exit Sub

Err_Handler:
90        g_ErrorHandler.HandleError "Form_frmAdmin", "UpdateSubLabels"
100       Resume Exit_Handler
End Sub
