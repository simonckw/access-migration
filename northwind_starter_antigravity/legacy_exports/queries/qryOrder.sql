SELECT
  Orders.*,
  OrderStatus.StatusName
FROM
  OrderStatus
  INNER JOIN Orders ON OrderStatus.StatusID = Orders.StatusID
ORDER BY
  Orders.OrderID;
