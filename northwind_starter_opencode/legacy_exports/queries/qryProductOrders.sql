SELECT
  OrderDetails.OrderID,
  OrderDetails.ProductID,
  Orders.OrderDate,
  OrderDetails.Quantity,
  OrderDetails.UnitPrice,
  [OrderDetails].[Quantity] * [OrderDetails].[UnitPrice] AS ExtendedPrice
FROM
  Products
  INNER JOIN (
    Orders
    INNER JOIN OrderDetails ON Orders.OrderID = OrderDetails.OrderID
  ) ON Products.ProductID = OrderDetails.ProductID;
