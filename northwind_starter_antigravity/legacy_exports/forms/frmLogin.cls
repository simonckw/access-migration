Attribute VB_GlobalNameSpace = False
Attribute VB_Creatable = True
Attribute VB_PredeclaredId = True
Attribute VB_Exposed = False
Option Compare Database
Option Explicit

Private m_bolLoginClicked   As Boolean

Private Sub cmdLogin_Click()
10        On Error GoTo Err_Handler


20        If IsNull(Me.cboEmployee.Value) Then
30            MsgBox "You must select a user to login as.  Please select someone now.", vbOKOnly Or vbExclamation, "Select a Login"
40            Me.cboEmployee.SetFocus
50            Me.cboEmployee.Dropdown
60            m_bolLoginClicked = False
70            Exit Sub
80        End If

          'This lets us know the user clicked on the Login button
          'If you look at the forms Unload event below you will see why we need to know this
90        m_bolLoginClicked = True

100       TempVars!UserID = Me.cboEmployee.Value

          'You can log in to the application as any Employee
          'Let the user know who they have logged in as
110       modStartup.SetAppTitle True

120       DoCmd.OpenForm "frmMainMenu"

130       DoCmd.Close acForm, Me.Name

Exit_Handler:
140       Exit Sub

Err_Handler:
150       g_ErrorHandler.HandleError "Form_frmLogin", "cmdLogin_Click"
160       Resume Exit_Handler
End Sub

Private Sub Form_Load()
10        On Error GoTo Err_Handler


20        If IsNull(TempVars!UserID) Then
30            TempVars!UserID = DEFAULT_LOGIN_ID
40        End If

50        m_bolLoginClicked = False

Exit_Handler:
60        Exit Sub

Err_Handler:
70        g_ErrorHandler.HandleError "Form_frmLogin", "Form_Load"
80        Resume Exit_Handler
End Sub

Private Sub Form_Unload(Cancel As Integer)
10        On Error GoTo Err_Handler


20        If m_bolLoginClicked = False Then
30            If MsgBox("Do you want to close " & AppName & "?", vbYesNo Or vbExclamation, "Select a Login") = vbNo Then
40                Me.cboEmployee.SetFocus
50                Cancel = True
60            Else
70                Me.Application.Quit acQuitSaveNone
80            End If
90        End If


Exit_Handler:
100       Exit Sub

Err_Handler:
110       g_ErrorHandler.HandleError "Form_frmLogin", "Form_Unload"
120       Resume Exit_Handler
End Sub
