Attribute VB_GlobalNameSpace = False
Attribute VB_Creatable = True
Attribute VB_PredeclaredId = True
Attribute VB_Exposed = False
Option Compare Database
Option Explicit

Private Sub Form_Close()
      'Save the value of the checkbox to the SystemSettings table.
10        SaveSystemSetting enumSystemSettings.ssShowWelcome, IIf(Me.chkShowWelcome, -1, 0)        'Ensure this works in international scenarios.
End Sub

Private Sub Form_Open(Cancel As Integer)
10        Me.chkShowWelcome = GetSystemSetting(enumSystemSettings.ssShowWelcome)
End Sub
