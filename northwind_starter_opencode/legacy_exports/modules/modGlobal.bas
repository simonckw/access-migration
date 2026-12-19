Attribute VB_Name = "modGlobal"
Option Compare Database
Option Explicit

'Declaring all global variables here.

'Version history
'Version    ReleaseDate     Notes
'2.0        2023-04-24      Initial release.
'2.1        2023-04-27      Support for international dates and quantities.
'2.2        Aug-2023        Round of bug fixing and improvements based on community feedback.
'                           Consolidate one-time code in OneTimeProcessing.
'                           Better support for regional settings. For example dates and currencies should be displayed in your local settings.
'2.3        Nov-2023        Updated GetSystemSetting to support regional settings.
'2.4        Sep-2024        Fix several accessibility issues.
'2.5        Sep-2025        No changes. Keep version number in sync with Dev Edition, which was changed.

Public Const APP_VERSION    As String = "2.5"
Public Const INTERNET_SALES_EMPLOYEEID As Long = 10
Public Const DEFAULT_LOGIN_ID As Long = 2
Public Const AppName        As String = "Northwind Traders Starter Edition"
Public Const g_DoubleQuote  As String = """"
Public Const g_SingleQuote  As String = "'"
Public Const g_WildCard     As String = "*"

Public g_ErrorHandler       As clsErrorHandler

Public Enum enumOrderStatus     'Keep this in sync with table OrderStatus
    osClosed = 1                'NOTE: the "os" = "Order Status" prefix ensures there are no Reserved words in the Enum names.
    osInvoiced = 2
    osNew = 3
    osShipped = 4
    osPaid = 5
End Enum

Public Enum enumSystemSettings  'Keep this in sync with table SystemSettings
    ssTaxRate = 1
    ssLastResetDate = 4
    ssShowWelcome = 5
    ssFirstTimeRun = 6
End Enum

'Keep this in sync with table NorthwindFeatures
'NOTE: the "nf" = "Company Type" prefix ensures there are no Reserved words in the Enum names.
Public Enum enumNorthwindFeaturesOpenMethod
    nfInPageHelp = 1
    nfFollowHyperlink = 2
End Enum

Public Function GetWindowsUserName() As String
10        On Error GoTo Err_Handler

20        GetWindowsUserName = Left(Environ("UserName"), 255)

Exit_Handler:
30        Exit Function

Err_Handler:
40        g_ErrorHandler.HandleError "modGlobal", "GetWindowsUserName"
50        Resume Exit_Handler
End Function

Public Sub OneTimeProcessing()

10        On Error GoTo Err_Handler

20        If Not GetSystemSetting(ssFirstTimeRun) Then

30            SysCmd acSysCmdSetStatus, "One-Time Processing. Please stand by."
40            DoCmd.Hourglass True

50            SetDatesToCurrent     'So new instance is working with current data.

60            SetCtrlCurrencyFormat

70            AddDataMacros

80            SaveSystemSetting ssFirstTimeRun, -1      '-1 is better than True in international scenarios.

90            SysCmd acSysCmdClearStatus
100       End If

Exit_Handler:
110       DoCmd.Hourglass False
120       Exit Sub

Err_Handler:
130       g_ErrorHandler.HandleError "modGlobal", "OneTimeProcessing"
140       Resume Exit_Handler
150       Resume
End Sub

'NOTE:
'   Doing this in VBA because there may not be a way to do it using macros from another form.
Public Function RequeryMainMenu()
10        On Error GoTo Err_Handler

20        Forms!frmMainMenu.sfrmMainMenu.Requery

30        If CurrentProject.AllForms("frmCustomerList").IsLoaded Then
40            Forms!frmCustomerList.Requery
50        End If

Exit_Handler:
60        Exit Function

Err_Handler:
70        g_ErrorHandler.HandleError "modGlobal", "RequeryMainMenu"
80        Resume Exit_Handler
End Function

'PURPOSE:
'   The template is created in the United States. Other regions will want to display currency values in their format.
'   As of Aug-2023 Access will preserve the US format by changing the Format property to $#.##0,00;($#.##0,00).
'   The code in this procedure will set them back to "Currency".
'NOTE:
'   This procedure was added with Northwind 2.2.
Private Sub SetCtrlCurrencyFormat()
10        On Error GoTo Err_Handler

          Dim i                   As Integer
          Dim aryForms()          As Variant
          Dim aryControls()       As Variant
          Dim aryReports()        As Variant

20        aryForms = Array("frmProductDetail", "sfrmCustomerDetail_OrderList", "sfrmEmployeeDetail_OrderList", "sfrmMainMenu_OrderList", "sfrmMainMenu_OrderList", "sfrmMainMenu_ProductList", _
                           "sfrmOrderDetails", "sfrmOrderDetails", "sfrmOrderDetails", "sfrmOrders_ByCustomer", "sfrmOrders_MostRecent", "sfrmProductDetail_OrderList", "sfrmProductDetail_OrderList")
30        aryControls = Array("txtUnitPrice", "txtOrderTotal", "txtOrderTotal", "txtOrderTotal", "txtSumOfOrders", "txtUnitPrice", "txtUnitPrice", "txtPrice", "txtTotalPrice", _
                              "txtOrderTotal", "txtOrderTotal", "txtUnitPrice", "txtExtendedPrice")
40        Debug.Assert UBound(aryForms) = UBound(aryControls)

50        For i = 0 To UBound(aryForms)
60            DoCmd.OpenForm aryForms(i), acDesign, windowmode:=acHidden
70            Forms(aryForms(i)).Controls(aryControls(i)).Format = "Currency"
80            DoCmd.Close acForm, aryForms(i), acSaveYes
90        Next i

100       Erase aryForms
110       Erase aryControls

120       DoCmd.OpenForm "frmMainMenu", , , , , acHidden  'Criteria in modern charts' recordsources referenced on some Reports.
130       Forms!frmMainMenu.sfrmMainMenu.SourceObject = "sfrmMainMenu_Reports"

          'NOTE: aryReports(0) corresponds to aryControls(0) etc. There are several reports to be fixed. Each happens to have 3 controls with Currency.
140       aryReports = Array("rptInvoice", "rptInvoice", "rptInvoice", _
                             "rptSalesByEmployee", "rptSalesByEmployee", "rptSalesByEmployee", _
                             "rptSalesByProduct", "rptSalesByProduct", "rptSalesByProduct", _
                             "rptSalesByProductQuarterly", "rptSalesByProductQuarterly", "rptSalesByProductQuarterly")
150       aryControls = Array("txtUnitPrice", "txtExtendedPrice", "txtTotal", _
                              "OrderTotal", "SumOfOrderTotal", "GrandTotalSum", _
                              "OrderTotal", "SumOfOrderTotal", "GrandTotalSum", _
                              "OrderTotal", "SumOfOrderTotal", "GrandTotalSum")
160       For i = 0 To UBound(aryReports)
170           DoCmd.OpenReport aryReports(i), acDesign, windowmode:=acHidden
180           Reports(aryReports(i)).Controls(aryControls(i)).Format = "Currency"
190           DoCmd.Close acReport, aryReports(i), acSaveYes
200       Next i
210       Erase aryReports
220       Erase aryControls

          'Modern chart properties.
230       aryReports = Array("rptSalesByEmployee", "rptSalesByProduct", "rptSalesByProductQuarterly")
240       aryControls = Array("chrtEmplyeeSalesByMonth", "chrtSalesByProduct", "chrtSalesByProduct")
250       For i = 0 To UBound(aryReports)
260           DoCmd.OpenReport aryReports(i), acDesign, windowmode:=acHidden
270           Reports(aryReports(i)).Controls(aryControls(i)).PrimaryValuesAxisFormat = "Currency"
280           DoCmd.Close acReport, aryReports(i), acSaveYes
290       Next i

300       TempVars!Exit = True                            'We don't want the prompt if user wants to close frmMainMenu.
310       DoCmd.Close acForm, "frmMainMenu", acSaveNo
320       TempVars!Exit = False       'Back to normal processing.

330       Erase aryReports
340       Erase aryControls

Exit_Handler:
350       Exit Sub

Err_Handler:
360       g_ErrorHandler.HandleError "modGlobal", "SetCtrlCurrencyFormat"
370       Resume Exit_Handler
380       Resume
End Sub

'PURPOSE:
'   Convert the date to US date format as expected by Access. Needed when building a SQL string with literal
Public Function ToAccessDate(ByVal dt As Date) As String
10        ToAccessDate = Format(dt, "yyyy-mm-dd hh:nn:ss")
End Function
