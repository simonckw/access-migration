Attribute VB_GlobalNameSpace = False
Attribute VB_Creatable = True
Attribute VB_PredeclaredId = True
Attribute VB_Exposed = False
Option Compare Database
Option Explicit

Private Sub txtHelpKeywords_Click()
10        On Error GoTo Err_Handler

          'If blank, don't try to open the Help
20        If Not Nz(Me.txtHelpKeywords, "") > "" Then GoTo Exit_Handler

          'Open the Access In-Application Help.
          'NOTE: This will open as an external Web page in debug mode(stepping through using Stop or a breakpoint)
30        Application.Assistance.SearchHelp Me.txtHelpKeywords

Exit_Handler:
40        Exit Sub

Err_Handler:
50        g_ErrorHandler.HandleError "Form_frmNorthwindFeatures", "txtHelpKeywords_Click"
60        Resume Exit_Handler
End Sub
