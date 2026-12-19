CREATE TABLE [Customers] (
  [CustomerID] AUTOINCREMENT CONSTRAINT [PrimaryKey] PRIMARY KEY UNIQUE NOT NULL,
  [CustomerName] VARCHAR (50),
  [PrimaryContactLastName] VARCHAR (30),
  [PrimaryContactFirstName] VARCHAR (20),
  [PrimaryContactJobTitle] VARCHAR (50),
  [PrimaryContactEmailAddress] VARCHAR (255),
  [BusinessPhone] VARCHAR (20),
  [Address] VARCHAR (255),
  [City] VARCHAR (255),
  [State] VARCHAR (2),
  [Zip] VARCHAR (10),
  [Website] LONGTEXT,
  [Notes] LONGTEXT,
  [AddedBy] VARCHAR (255),
  [AddedOn] DATETIME,
  [ModifiedBy] VARCHAR (255),
  [ModifiedOn] DATETIME
)
