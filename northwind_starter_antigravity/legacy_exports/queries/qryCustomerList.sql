SELECT
  Customers.CustomerID,
  Customers.CustomerName,
  Customers.Address,
  Customers.City,
  Customers.State,
  Customers.Zip,
  Customers.BusinessPhone,
  Customers.PrimaryContactLastName,
  Customers.PrimaryContactFirstName,
  Customers.PrimaryContactJobTitle,
  Customers.PrimaryContactEmailAddress,
  Trim$(
    [Customers]![PrimaryContactFirstName] & " " & [Customers]![PrimaryContactLastName]
  ) AS PrimaryContact,
  [Address] & Space(2)& [City] & ", " & [State] & Space(2)& [Zip] AS BusinessAddress,
  Customers.Notes,
  Customers.Website,
  Customers.AddedBy,
  Customers.AddedOn,
  Customers.ModifiedBy,
  Customers.ModifiedOn,
  PlainText([Notes]) AS PlainTextNotes
FROM
  Customers
ORDER BY
  Customers.CustomerName;
