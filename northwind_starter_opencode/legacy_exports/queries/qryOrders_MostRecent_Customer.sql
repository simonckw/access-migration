SELECT TOP 20
  qryOrders.*
FROM
  qryOrders
WHERE
  (
    (
      (qryOrders.CustomerID) = [forms]![frmOrderDetails]![CustomerID]
    )
  )
ORDER BY
  qryOrders.OrderDate DESC;
