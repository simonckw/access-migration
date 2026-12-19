Attribute VB_GlobalNameSpace = False
Attribute VB_Creatable = True
Attribute VB_PredeclaredId = True
Attribute VB_Exposed = False
Option Compare Database
Option Explicit

'PURPOSE:
'   Delete most test data.
Private Sub cmdRemoveTestData_Click()
          Const MAX_CUSTOMERID    As Long = 8
          Const MAX_PRODUCTID     As Long = 45
          Const MAX_EMPLOYEEID    As Long = 10

          Dim sql                 As String

10        If MsgBox("This will permanently delete all test data. Are you sure? You might want to first make a backup.", vbQuestion Or vbYesNo) = vbYes Then

              'Delete all orders and their order details.
20            sql = "delete * from OrderDetails where OrderID in (select EmployeeID from Orders where EmployeeID > " & MAX_EMPLOYEEID & ")"
30            CurrentDb.Execute sql, dbFailOnError
40            sql = "delete * from OrderDetails where ProductID > " & MAX_PRODUCTID
50            CurrentDb.Execute sql, dbFailOnError

60            sql = "delete * from Orders where EmployeeID > " & MAX_EMPLOYEEID
70            CurrentDb.Execute sql, dbFailOnError

80            sql = "delete * from Customers where CustomerID > " & MAX_CUSTOMERID
90            CurrentDb.Execute sql, dbFailOnError
100           sql = "delete * from Products where ProductID > " & MAX_PRODUCTID
110           CurrentDb.Execute sql, dbFailOnError

120           sql = "delete * from Employees where EmployeeID > " & MAX_EMPLOYEEID
130           CurrentDb.Execute sql, dbFailOnError

140           sql = "update SystemSettings set SettingValue = '-1' where SettingName = 'ShowWelcome'"
150           CurrentDb.Execute sql, dbFailOnError

160           MsgBox "Data Deleted. You may want to close and re-open the application.", vbInformation

170       End If
End Sub
