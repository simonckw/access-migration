CREATE TABLE [Products] (
  [ProductID] AUTOINCREMENT CONSTRAINT [PrimaryKey] PRIMARY KEY UNIQUE NOT NULL,
  [ProductCode] VARCHAR (20) CONSTRAINT [ProductCode] UNIQUE,
  [ProductName] VARCHAR (50) CONSTRAINT [ProductName] UNIQUE,
  [ProductDescription] LONGTEXT,
  [UnitPrice] CURRENCY,
  [AddedBy] VARCHAR (255),
  [AddedOn] DATETIME,
  [ModifiedBy] VARCHAR (255),
  [ModifiedOn] DATETIME
)
