SELECT
  Orders.CustomerID
FROM
  Orders
WHERE
  (
    (
      (Orders.StatusID) <> 1
    )
  )
GROUP BY
  Orders.CustomerID;
