Attribute VB_Name = "modOrders"
Option Compare Database
Option Explicit

'PURPOSE:
'   Simulate internet orders, or just for more testing.
Public Sub CreateRandomOrders(ByVal intOrderCount As Integer)
10        On Error GoTo Err_Handler

          Const INTERNET_SALES_EMPLOYEEID As Long = 10
          Dim rsOrders            As DAO.Recordset
          Dim rsOrderDetails      As DAO.Recordset
          Dim intOrder            As Integer
          Dim intDetail           As Integer
          Dim intDetails          As Integer
          Dim lngOrderID          As Long
          Dim strMsg              As String

20        Set rsOrders = CurrentDb.OpenRecordset("Orders", dbOpenDynaset)
30        Set rsOrderDetails = CurrentDb.OpenRecordset("OrderDetails", dbOpenDynaset)

40        For intOrder = 1 To intOrderCount
50            With rsOrders
60                .AddNew
70                !EmployeeID = INTERNET_SALES_EMPLOYEEID
80                !CustomerID = GetRandomCustomerID()
90                !OrderDate = Now                            'Now is better than Date: we want to report how long ago the last order was placed. Also for analysis purposes such as when are the busy hours.
100               !StatusID = enumOrderStatus.osNew
110               !Notes = "Internet Order"
120               .Update
                  'Get the autonumber value just created.
130               .Move 0, .LastModified
140               lngOrderID = !OrderID
150           End With

              'Create 2-5 random line items for this order.
160           intDetails = GetRandom(2, 5)
170           For intDetail = 2 To intDetails
180               With rsOrderDetails
190                   .AddNew
TryAgain:
200                   !OrderID = lngOrderID
210                   !ProductID = GetRandomProductID()
220                   !Quantity = GetRandom(5, 50)
230                   !UnitPrice = DLookup("UnitPrice", "Products", "ProductID=" & !ProductID)
240                   .Update
250               End With
260           Next intDetail
270       Next intOrder

280       rsOrderDetails.Close
290       rsOrders.Close

300       DoCmd.RunMacro "macMainMenu_UpdateSubs"
310       strMsg = "Orders created. Refresh the Order List form to see them." & vbCrLf & "The new OrderIDs are from " & lngOrderID - intOrderCount + 1 & " to " & lngOrderID & "."
320       MsgBox strMsg, vbInformation

Exit_Handler:
330       Exit Sub

Err_Handler:
340       If Err.Number = 3022 Then   '3022 = The changes you requested to the table were not successful because they would create duplicate values in the index, primary key, or relationship. Change the data in the field or fields that contain duplicate data, remove the index, or redefine the index to permit duplicate entries and try again.
              'This is normal: when choosing random numbers, occasionally the same number comes up. Just try again.
350           Resume TryAgain
360       Else
370           g_ErrorHandler.HandleError "modOrders", "CreateRandomOrders"
380           Resume Exit_Handler
390       End If
End Sub

'REFERENCE:
'   https://docs.microsoft.com/en-us/office/vba/language/reference/user-interface-help/rnd-function
Public Function GetRandom(ByVal lngLowerBound As Long, ByVal lngUpperBound As Long) As Long
10        On Error GoTo Err_Handler

20        GetRandom = ((lngUpperBound - lngLowerBound + 1) * Rnd + lngLowerBound)

Exit_Handler:
30        Exit Function

Err_Handler:
40        g_ErrorHandler.HandleError "modOrders", "GetRandom"
50        Resume Exit_Handler
End Function

Private Function GetRandomCustomerID() As Long
10        On Error GoTo Err_Handler

20        GetRandomCustomerID = GetRandomPkValue("Customers", "CustomerID")

Exit_Handler:
30        Exit Function

Err_Handler:
40        g_ErrorHandler.HandleError "modOrders", "GetRandomCustomerID"
50        Resume Exit_Handler
End Function

Private Function GetRandomProductID() As Long
10        On Error GoTo Err_Handler

20        GetRandomProductID = GetRandomPkValue("Products", "ProductID")

Exit_Handler:
30        Exit Function

Err_Handler:
40        g_ErrorHandler.HandleError "modOrders", "GetRandomProductID"
50        Resume Exit_Handler
End Function

'PURPOSE:
'   Set all dates in the database relative to today, so they remain close to today's date.
'   This is unlike previous version of Northwind where the dates were always in 2006.
'NOTE:
'   This is a super simple algorithm. For example it does not work well if all order dates are in 2024, and one is in 2026, and then you click this button. Improve as-needed, and share your code if you can.
Public Sub SetDatesToCurrent()
10        On Error GoTo Err_Handler

          Dim dtMax               As Date
          Dim intDelta            As Integer
          Dim intField            As Integer
          Dim td                  As DAO.TableDef
          Dim fld                 As DAO.Field
          Dim db                  As DAO.Database
          Dim sql                 As String

20        dtMax = Nz(DMax("OrderDate", "Orders"), Date)       'Nz in case there are no orders, and DMax returns Null.
30        intDelta = DateDiff("d", dtMax, Date)
40        If intDelta < 0 Then GoTo Exit_Handler              'Prevent error 3316: Shipped Date and Paid Date must be on or after the Order Date

          'ALGORITHM: Loop over all tables (except system tables), within each table over each field.
          '   If it's a Date/Time field, update the date values relative to today.
50        Set db = CurrentDb
60        For Each td In db.TableDefs
70            If td.Attributes And DAO.TableDefAttributeEnum.dbSystemObject Then
                  'System table. Do nothing.
80            Else
                  'Loop from last field to first, because sometimes Validation Rules may prevent resetting say the OrderDate to a value past the ShipDate.
90                For intField = td.Fields.Count - 1 To 0 Step -1
100                   Set fld = td.Fields(intField)
110                   If fld.Type = DAO.DataTypeEnum.dbDate Then
120                       Debug.Print td.Name, fld.Name
                          'Example: update [Orders] set [OrderDate] = dateadd('d', 123, OrderDate)
                          'Note that the square brackets are only needed if the object names have spaces or other funny characters. NW2 avoids those, but Access may create tables like [Name AutoCorrect Log] which violate that rule.
130                       sql = "update [" & td.Name & "] set [" & fld.Name & "] = dateadd('d', " & intDelta & ", " & fld.Name & ")"
140                       CurrentDb.Execute sql, dbFailOnError
150                   End If
160               Next intField
170           End If
180       Next td

          'Save the date we did this, so it can be displayed on the Admin menu.
190       SaveSystemSetting ssLastResetDate, Date

Exit_Handler:
200       Exit Sub

Err_Handler:
210       g_ErrorHandler.HandleError "modOrders", "SetDatesToCurrent"
220       Resume Exit_Handler
230       Resume
End Sub
