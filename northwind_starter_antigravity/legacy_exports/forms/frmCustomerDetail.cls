Attribute VB_GlobalNameSpace = False
Attribute VB_Creatable = True
Attribute VB_PredeclaredId = True
Attribute VB_Exposed = False
Option Compare Database
Option Explicit

Private Sub cmdAddCustomer_Click()
10        On Error GoTo Err_Handler

20        Me.txtCustomerName.SetFocus
30        DoCmd.RunCommand acCmdSaveRecord
40        DoCmd.GoToRecord acDataForm, Me.Name, acNewRec

Exit_Handler:
50        Exit Sub

Err_Handler:
60        g_ErrorHandler.HandleError "Form_frmCustomerDetail", "cmdAddCustomer_Click"
70        Resume Exit_Handler
End Sub

Private Sub cmdClickToMap_Click()
10        On Error GoTo Err_Handler

20        Application.FollowHyperlink "http://maps.live.com/default.aspx?where1=" & Me.BusinessAddress

Exit_Handler:
30        Exit Sub

Err_Handler:
40        g_ErrorHandler.HandleError "Form_frmCustomerDetail", "cmdClickToMap_Click"
50        Resume Exit_Handler
End Sub

Private Sub cmdDeleteCustomer_Click()
10        On Error GoTo Err_Handler

20        If DCount("*", "Orders", "CustomerID = " & Me.txtCustomerID) = 0 Then
30            RunCommand acCmdDeleteRecord
40        Else
50            MsgBox "A Customer can only be deleted if they do not have any orders.", vbExclamation
60        End If

Exit_Handler:
70        Exit Sub

Err_Handler:
80        g_ErrorHandler.HandleError "Form_frmCustomerDetail", "cmdDeleteCustomer_Click"
90        Resume Exit_Handler
End Sub

Private Sub cmdEmail_Click()
10        Application.FollowHyperlink "mailto:" & Me.PrimaryContactEmailAddress & "?subject=Hello from Northwind"
End Sub

Private Sub Form_AfterDelConfirm(Status As Integer)
10        On Error GoTo Err_Handler

20        Select Case Status
              Case acDeleteOK
30                If CurrentProject.AllForms("frmCustomerList").IsLoaded = True Then
40                    Forms("frmCustomerList").Requery
50                End If
60            Case acDeleteCancel
                  'MsgBox "Programmer canceled the deletion."
70            Case acDeleteUserCancel
                  'MsgBox "User canceled the deletion."
80        End Select

Exit_Handler:
90        Exit Sub

Err_Handler:
100       g_ErrorHandler.HandleError "Form_frmCustomerDetail", "Form_AfterDelConfirm"
110       Resume Exit_Handler
End Sub


Private Sub Form_AfterInsert()
10        On Error GoTo Err_Handler

20        If CurrentProject.AllForms("frmCustomerList").IsLoaded = True Then
30            Forms("frmCustomerList").Requery
40        End If


Exit_Handler:
50        Exit Sub

Err_Handler:
60        g_ErrorHandler.HandleError "Form_frmCustomerDetail", "Form_Close"
70        Resume Exit_Handler
End Sub

Private Sub Form_BeforeDelConfirm(Cancel As Integer, Response As Integer)
10        On Error GoTo Err_Handler

          'https://docs.microsoft.com/en-us/previous-versions/office/developer/office-2003/aa211249(v=office.11)
          'The link above is for Access 2003 but how this event works has not changed and this document gives a
          'good explanation

          'Access will ask the User to confirm the Delete action
          'In Form_Delete we displayed our own message box - not the default one
          'We dont want a message here so we set the response to acDataErrContinue

20        Response = acDataErrContinue

Exit_Handler:
30        Exit Sub

Err_Handler:
40        g_ErrorHandler.HandleError "Form_frmCustomerDetail", "Form_BeforeDelConfirm"
50        Resume Exit_Handler
End Sub

Private Sub Form_Close()
10        On Error GoTo Err_Handler

20        If CurrentProject.AllForms("frmMainMenu").IsLoaded = True Then
30            DoCmd.RunMacro "macMainMenu_UpdateSubs"
40        End If

50        If CurrentProject.AllForms("frmCustomerList").IsLoaded = True Then
60            Forms("frmCustomerList").Requery
70        End If

Exit_Handler:
80        Exit Sub

Err_Handler:
90        g_ErrorHandler.HandleError "Form_frmCustomerDetail", "Form_Close"
100       Resume Exit_Handler
End Sub

Private Sub Form_Current()
10        On Error GoTo Err_Handler

20        Me.cmdAddCustomer.Visible = Not Me.NewRecord
30        Me.cmdDeleteCustomer.Visible = Not Me.NewRecord
40        Me.cmdEmailList.Visible = Not Me.NewRecord

Exit_Handler:
50        Exit Sub

Err_Handler:
60        g_ErrorHandler.HandleError "Form_frmCustomerDetail", "Form_Current"
70        Resume Exit_Handler
End Sub

Private Sub Form_Delete(Cancel As Integer)
10        On Error GoTo Err_Handler

20        If DCount("*", "Orders", "CustomerID = " & Me.txtCustomerID) = 0 Then
              'Confirm the Users intention to delete
30            If MsgBox("Are you sure you want to permanently delete this record?", vbYesNo Or vbQuestion) = vbNo Then
40                Cancel = True
50            End If
60        Else
70            MsgBox "A Customer can only be deleted if they do not have any orders.", vbExclamation
80            Cancel = True
90        End If

Exit_Handler:
100       Exit Sub

Err_Handler:
110       g_ErrorHandler.HandleError "Form_frmCustomerDetail", "Form_BeforeDelConfirm"
120       Resume Exit_Handler
End Sub

Private Sub Form_Load()
10        On Error GoTo Err_Handler

          Dim lngCustomerID       As Long

          'If this form was opened from frmOrderDetails by typing a new customer name in the dropdown, Access will pass that name in OpenArgs.
          'It will look like: [frmOrderDetails]![CustomerID]=Test Customer
          'We use that value starting at position 32 to populate the txtCustomerName textbox.
          'The Nz function prevents errors if OpenArgs is null. It converts it to an empty string "".
20        If Left$(Nz(Me.OpenArgs, ""), 31) = "[frmOrderDetails]![CustomerID]=" Then
30            DoCmd.GoToRecord acDataForm, Me.Name, acNewRec
40            Me.txtCustomerName = Mid$(Me.OpenArgs, 32)
50        Else
              'OpenArgs is either null, or a number representing a CustomerID, or -1 to signal "New Record".
60            lngCustomerID = Nz(Me.OpenArgs, 0)

70            If lngCustomerID > 0 Then
                  'CustomerID passed in as an OpenArgs
                  'Go To that customer
80                DoCmd.SearchForRecord acDataForm, Me.Name, acFirst, "CustomerID = " & lngCustomerID
90            ElseIf lngCustomerID = -1 Then
                  'We want to add a new customer
100               DoCmd.GoToRecord acDataForm, Me.Name, acNewRec
110           End If
120       End If

Exit_Handler:
130       Exit Sub

Err_Handler:
140       g_ErrorHandler.HandleError "Form_frmCustomerDetail", "Form_Load"
150       Resume Exit_Handler
End Sub

Private Sub txtWebsite_DblClick(Cancel As Integer)
10        On Error GoTo Err_Handler

20        Application.FollowHyperlink Me.txtWebsite

Exit_Handler:
30        Exit Sub

Err_Handler:
40        g_ErrorHandler.HandleError "Form_frmCustomerDetail", "txtWebsite_DblClick"
50        Resume Exit_Handler
End Sub
