SELECT
  Orders.EmployeeID,
  Sum(qryOrderTotal.OrderTotal) AS OrderTotal,
  Employees.FullNameFNLN,
  Format([OrderDate], "mmm-yyyy") AS MonthYear,
  Format([OrderDate], "yyyy-mm") AS MonthYearSort
FROM
  Employees
  INNER JOIN (
    qryOrderTotal
    INNER JOIN Orders ON qryOrderTotal.OrderID = Orders.OrderID
  ) ON Employees.EmployeeID = Orders.EmployeeID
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
  Orders.EmployeeID,
  Employees.FullNameFNLN,
  Format([OrderDate], "mmm-yyyy"),
  Format([OrderDate], "yyyy-mm");
