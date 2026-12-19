SELECT
  Customers.CustomerName,
  Customers.Address,
  Customers.City,
  Customers.State,
  Customers.Zip,
  Orders.*,
  Employees.FullNameFNLN AS SalesPerson,
  OrderDetails.ProductID,
  OrderDetails.Quantity,
  OrderDetails.UnitPrice,
  Products.ProductCode,
  Products.ProductName
FROM
  Products
  INNER JOIN (
    (
      Employees
      INNER JOIN (
        Customers
        INNER JOIN Orders ON Customers.CustomerID = Orders.CustomerID
      ) ON Employees.EmployeeID = Orders.EmployeeID
    )
    INNER JOIN OrderDetails ON Orders.OrderID = OrderDetails.OrderID
  ) ON Products.ProductID = OrderDetails.ProductID;
