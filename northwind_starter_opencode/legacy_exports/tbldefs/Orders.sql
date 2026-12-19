CREATE TABLE [Orders] (
  [OrderID] AUTOINCREMENT CONSTRAINT [PrimaryKey] PRIMARY KEY UNIQUE NOT NULL,
  [EmployeeID] LONG CONSTRAINT [New_New_EmployeesOrders] REFERENCES [Employees] ([EmployeeID]),
  [CustomerID] LONG CONSTRAINT [New_New_CustomersOrders] REFERENCES [Customers] ([CustomerID]),
  [OrderDate] DATETIME,
  [ShippedDate] DATETIME,
  [PaidDate] DATETIME,
  [Notes] LONGTEXT,
  [StatusID] LONG CONSTRAINT [New_New_OrderStatusOrders] REFERENCES [OrderStatus] ([StatusID]),
  [AddedBy] VARCHAR (255),
  [AddedOn] DATETIME,
  [ModifiedBy] VARCHAR (255),
  [ModifiedOn] DATETIME
)
