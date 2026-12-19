Attribute VB_GlobalNameSpace = False
Attribute VB_Creatable = True
Attribute VB_PredeclaredId = True
Attribute VB_Exposed = False
Option Compare Database
Option Explicit

'To Learn About Split Forms
'https://support.microsoft.com/en-us/office/create-a-split-form-e8eb0efb-2fa6-4315-9d4b-86e79a1fbe1e

'frmCustomerDetail uses the Search For Record method to position to the selected record
'This means we need to pass the CustomerID to the form as an OpenArg

'To learn more about OpenArgs or Search For Record follow the link below
'https://docs.microsoft.com/en-us/office/vba/api/Access.Form.OpenArgs
'https://docs.microsoft.com/en-us/office/vba/api/access.docmd.searchforrecord

Private Sub cmdAddNew_Click()
10        On Error GoTo Err_Handler

20        If CurrentProject.AllForms("frmCustomerDetail").IsLoaded = True Then
30            MsgBox "The Customer Detail form is already open. Please go to that form and click on Add Customer.", vbOK Or vbInformation
40            Exit Sub
50        End If

          'Pass -1 in the OpenArgs to the form so it knows you want to add  a new record
60        DoCmd.OpenForm "frmCustomerDetail", acNormal, , , , acWindowNormal, -1

Exit_Handler:
70        Exit Sub

Err_Handler:
80        g_ErrorHandler.HandleError "Form_frmCustomerList", "cmdAddNew_Click"
90        Resume Exit_Handler
End Sub

Private Sub cmdLabelWizard_Click()
10        On Error Resume Next

20        DoCmd.RunCommand acCmdNewObjectLabelsReport

End Sub

Private Sub cmdShowHideFields_Click()
10        On Error GoTo Err_Handler

20        DoCmd.RunCommand acCmdUnhideColumns

Exit_Handler:
30        Exit Sub

Err_Handler:
40        g_ErrorHandler.HandleError "Form_frmCustomerList", "cmdShowHideFields_Click"
50        Resume Exit_Handler
End Sub

Private Sub txtCustomerID_Click()
10        On Error GoTo Err_Handler

20        If CurrentProject.AllForms("frmCustomerDetail").IsLoaded = True Then
30            MsgBox "The Customer Detail form is already open. Please close it before opening a new Customer.", vbOK Or vbInformation
40            Exit Sub
50        End If


60        DoCmd.OpenForm "frmCustomerDetail", acNormal, , , acFormEdit, acWindowNormal, Me.txtCustomerID.Value

Exit_Handler:
70        Exit Sub

Err_Handler:
80        g_ErrorHandler.HandleError "Form_frmCustomerList", "txtCustomerID_Click"
90        Resume Exit_Handler
End Sub
