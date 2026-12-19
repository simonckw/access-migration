CREATE TABLE [OrderStatus] (
  [StatusID] AUTOINCREMENT CONSTRAINT [PrimaryKey] PRIMARY KEY UNIQUE NOT NULL,
  [StatusCode] VARCHAR (5) CONSTRAINT [StatusCode] UNIQUE,
  [StatusName] VARCHAR (50) CONSTRAINT [StatusName] UNIQUE,
  [SortOrder] BYTE CONSTRAINT [SortOrder] UNIQUE,
  [AddedBy] VARCHAR (255),
  [AddedOn] DATETIME,
  [ModifiedBy] VARCHAR (255),
  [ModifiedOn] DATETIME
)
