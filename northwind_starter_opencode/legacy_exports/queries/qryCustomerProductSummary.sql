SELECT
  Orders.CustomerID,
  Products.ProductID,
  Products.ProductName,
  Sum(OrderDetails.Quantity) AS Quantity,
  Count(Orders.OrderID) AS OrderCount,
  Min(
    DateValue([OrderDate])
  ) AS FirstOrdered,
  Max(
    DateValue([OrderDate])
  ) AS LastOrdered
FROM
  Products
  INNER JOIN (
    Orders
    INNER JOIN OrderDetails ON Orders.OrderID = OrderDetails.OrderID
  ) ON Products.ProductID = OrderDetails.ProductID
GROUP BY
  Orders.CustomerID,
  Products.ProductID,
  Products.ProductName;
