SELECT
  Products.ProductName,
  Products.ProductID,
  Sum(
    [OrderDetails]![Quantity] * [OrderDetails]![UnitPrice]
  ) AS OrderTotal,
  Format([OrderDate], "mmm-yyyy") AS MonthYear,
  Format([OrderDate], "yyyy-mm") AS MonthYearSort,
  Format([OrderDate], "q-yyyy") AS QuarterYear
FROM
  Products
  INNER JOIN (
    Orders
    INNER JOIN OrderDetails ON Orders.OrderID = OrderDetails.OrderID
  ) ON Products.ProductID = OrderDetails.ProductID
WHERE
  (
    (
      (Orders.OrderDate) Between [Forms]![frmMainMenu]![sfrmMainMenu].[Form].[txtStartDate]
      And DateAdd(
        "d", 1, [Forms]![frmMainMenu]![sfrmMainMenu].[Form]![txtEndDate]
      )
    )
  )
GROUP BY
  Products.ProductName,
  Products.ProductID,
  Format([OrderDate], "mmm-yyyy"),
  Format([OrderDate], "yyyy-mm"),
  Format([OrderDate], "q-yyyy");
