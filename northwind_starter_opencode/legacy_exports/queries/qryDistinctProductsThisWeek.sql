SELECT DISTINCT
  Orders.OrderID
FROM
  Orders
  LEFT JOIN OrderDetails ON Orders.OrderID = OrderDetails.OrderID
WHERE
  (
    (
      (
        Year([OrderDate])
      ) = Year(
        Date()
      )
    )
    AND (
      (
        Format([OrderDate], "ww")
      ) = Format(
        Date(),
        "ww"
      )
    )
  );
