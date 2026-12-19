SELECT
  Employees.EmployeeID,
  Employees.FullNameFNLN,
  Employees.WindowsUserName
FROM
  Employees
ORDER BY
  Employees.FirstName,
  Employees.LastName;
