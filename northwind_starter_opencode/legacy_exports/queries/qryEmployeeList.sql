SELECT
  Employees.EmployeeID,
  Employees.LastName,
  Employees.FirstName,
  Employees.FullNameFNLN,
  Employees.EmailAddress,
  Employees.JobTitle,
  Employees.PrimaryPhone,
  Employees.Title
FROM
  Employees
ORDER BY
  Employees.FullNameFNLN;
