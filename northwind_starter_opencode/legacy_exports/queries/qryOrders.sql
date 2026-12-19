SELECT
  Orders.*,
  qrycboEmployees.FullNameFNLN,
  Customers.CustomerName,
  OrderStatus.StatusName,
  qryOrderTotal.OrderTotal,
  PlainText([Orders].[Notes]) AS PlainTextNotes
FROM
  OrderStatus
  INNER JOIN (
    Customers
    INNER JOIN (
      qrycboEmployees
      INNER JOIN (
        Orders
        LEFT JOIN qryOrderTotal ON Orders.OrderID = qryOrderTotal.OrderID
      ) ON qrycboEmployees.EmployeeID = Orders.EmployeeID
    ) ON Customers.CustomerID = Orders.CustomerID
  ) ON OrderStatus.StatusID = Orders.StatusID
ORDER BY
  Orders.OrderID DESC;
