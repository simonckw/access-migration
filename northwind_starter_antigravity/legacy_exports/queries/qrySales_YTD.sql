SELECT
  Sum([Quantity] * [UnitPrice]) AS OrderTotal
FROM
  Orders
  INNER JOIN OrderDetails ON Orders.OrderID = OrderDetails.OrderID
WHERE
  (
    (
      (
        Year([OrderDate])
      ) = Year(
        Date()
      )
    )
  );
