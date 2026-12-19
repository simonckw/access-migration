Attribute VB_GlobalNameSpace = False
Attribute VB_Creatable = True
Attribute VB_PredeclaredId = True
Attribute VB_Exposed = False
Option Compare Database
Option Explicit

Private Sub cmdAddMe_Click()
10        On Error GoTo Err_Handler

20        RunCommand acCmdSaveRecord

30        TempVars!UserID = Me.EmployeeID.Value

          'You can log in to the application as any Employee
          'Let the user know who they have logged in as
40        modStartup.SetAppTitle True

50        DoCmd.OpenForm "frmMainMenu"
60        DoCmd.Close acForm, Me.Name

Exit_Handler:
70        Exit Sub

Err_Handler:
80        If Err.Number = 3022 Then   ' 3022 = The changes you requested to the table were not successful because they would create duplicate values in the index, primary key, or relationship. Change the data in the field or fields that contain duplicate data, remove the index, or redefine the index to permit duplicate entries and try again.
90            Err.Description = "This FirstName + LastName combination already exists. Please enter a different name."
100       ElseIf Err.Number = 2046 Then   ' 2046 = The command or action 'SaveRecord' isn't available now.
110           Err.Description = "This record cannot be saved as-is. Does this FirstName + LastName combination already exist?"
120       End If
130       g_ErrorHandler.HandleError "frmLogin_AddNew", "cmdAddMe_Click"
140       Resume Exit_Handler
End Sub

Private Sub cmdExit_Click()
10        On Error GoTo Err_Handler

20        If Me.Dirty Then
30            Me.Undo
40        End If

50        DoCmd.Close acForm, Me.Name

60        DoCmd.Quit acQuitSaveAll

Exit_Handler:
70        Exit Sub

Err_Handler:
80        g_ErrorHandler.HandleError "Form_frmLogin_AddNew", "cmdExit_Click"
90        Resume Exit_Handler
End Sub

Private Sub Form_Load()
10        On Error GoTo Err_Handler

          Dim strUserName         As String

          'Get the current user's UserName (set in Startup procedure)
20        strUserName = TempVars!WindowsUserName

30        Me.WindowsUserName = strUserName


Exit_Handler:
40        Exit Sub

Err_Handler:
50        g_ErrorHandler.HandleError "Form_frmLogin_AddNew", "Form_Load"
60        Resume Exit_Handler
End Sub
