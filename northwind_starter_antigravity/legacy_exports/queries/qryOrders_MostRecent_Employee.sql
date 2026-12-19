SELECT TOP 20
  qryOrders.*
FROM
  qryOrders
WHERE
  (
    (
      (qryOrders.EmployeeID) = [forms]![frmOrderDetails]![EmployeeID]
    )
  )
ORDER BY
  qryOrders.OrderDate DESC;
