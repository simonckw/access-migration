SELECT
  Products.ProductID,
  Products.ProductCode,
  Products.ProductName,
  Products.ProductDescription,
  Products.UnitPrice,
  Count(OrderDetails.Quantity) AS QtySold,
  Count(
    qryDistinctProductsThisWeek.OrderID
  ) AS SoldThisWeek
FROM
  Products
  LEFT JOIN (
    OrderDetails
    LEFT JOIN qryDistinctProductsThisWeek ON OrderDetails.OrderID = qryDistinctProductsThisWeek.OrderID
  ) ON Products.ProductID = OrderDetails.ProductID
GROUP BY
  Products.ProductID,
  Products.ProductCode,
  Products.ProductName,
  Products.ProductDescription,
  Products.UnitPrice
ORDER BY
  Products.ProductCode;
