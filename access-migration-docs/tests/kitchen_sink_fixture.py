"""Reusable synthetic 'Kitchen-Sink' MS Access export corpus for central factory CI (FIND-082).

Exercises real-world Access idioms in a 100% database-agnostic fixture:
- 4 related tables with IDENTITY PKs, FKs, CURRENCY, DATETIME, BIT, VARCHAR, and CLOB/LONGTEXT Memo
- 4-table nested parenthesized MS Access JOIN query + lookup queries
- Startup dashboard form, detail form with TextFormat=1 rich-text memo & lookup ComboBox,
  continuous subform with DefaultControl Visible=NotDefault inheritance and footer aggregates
- Banded report with FormHeader title, ModernChart Pie, BreakLevel, DecimalPlaces=0 currency rounding
- Table Data Macro (tdmacros/) and custom Navigation Pane category (nav-pane-groups.json)
"""

from __future__ import annotations

import json
from pathlib import Path


def write_kitchen_sink_access_export(exports_dir: Path) -> None:
    """Populate exports_dir with a rich synthetic msaccess-vcs-addin v5.1 export."""
    for sub in ("tbldefs", "relations", "queries", "forms", "reports", "macros", "tdmacros"):
        (exports_dir / sub).mkdir(parents=True, exist_ok=True)

    # --- 1. Tables (IDENTITY, VARCHAR, CURRENCY, DATETIME, BIT, LONGTEXT/CLOB) ---
    (exports_dir / "tbldefs" / "Departments.sql").write_text(
        "CREATE TABLE [Departments] (\n"
        "  [DepartmentID] AUTOINCREMENT CONSTRAINT [PrimaryKey] PRIMARY KEY,\n"
        "  [DepartmentName] VARCHAR (80) NOT NULL\n"
        ");\n",
        encoding="utf-8",
    )
    (exports_dir / "tbldefs" / "Statuses.sql").write_text(
        "CREATE TABLE [Statuses] (\n"
        "  [StatusID] AUTOINCREMENT CONSTRAINT [PrimaryKey] PRIMARY KEY,\n"
        "  [StatusName] VARCHAR (30) NOT NULL\n"
        ");\n",
        encoding="utf-8",
    )
    (exports_dir / "tbldefs" / "Staff.sql").write_text(
        "CREATE TABLE [Staff] (\n"
        "  [StaffID] AUTOINCREMENT CONSTRAINT [PrimaryKey] PRIMARY KEY,\n"
        "  [StaffName] VARCHAR (60) NOT NULL,\n"
        "  [IsActive] BIT,\n"
        "  [Bio] LONGTEXT\n"
        ");\n",
        encoding="utf-8",
    )
    (exports_dir / "tbldefs" / "Tickets.sql").write_text(
        "CREATE TABLE [Tickets] (\n"
        "  [TicketID] AUTOINCREMENT CONSTRAINT [PrimaryKey] PRIMARY KEY,\n"
        "  [Title] VARCHAR (120) NOT NULL,\n"
        "  [DepartmentID] LONG NOT NULL,\n"
        "  [StatusID] LONG NOT NULL,\n"
        "  [AssigneeID] LONG NOT NULL,\n"
        "  [OpenedDate] DATETIME NOT NULL,\n"
        "  [Budget] CURRENCY,\n"
        "  [Notes] LONGTEXT\n"
        ");\n",
        encoding="utf-8",
    )

    # --- 2. Foreign Key Relations ---
    relations = [
        ("rel_tickets_dept", "Departments", "Tickets", "DepartmentID", "DepartmentID"),
        ("rel_tickets_status", "Statuses", "Tickets", "StatusID", "StatusID"),
        ("rel_tickets_staff", "Staff", "Tickets", "StaffID", "AssigneeID"),
    ]
    for rname, parent_t, child_t, pcol, ccol in relations:
        (exports_dir / "relations" / f"{rname}.json").write_text(
            json.dumps(
                {
                    "Items": {
                        "Name": rname,
                        "Table": parent_t,
                        "ForeignTable": child_t,
                        "Attributes": 0,
                        "Fields": [{"Name": pcol, "ForeignName": ccol}],
                    }
                },
                indent=2,
            ),
            encoding="utf-8",
        )

    # --- 3. Queries (incl. 4-table MS Access nested parenthesized JOINs) ---
    (exports_dir / "queries" / "qrycboStatuses.sql").write_text(
        "SELECT Statuses.StatusID, Statuses.StatusName FROM Statuses ORDER BY Statuses.StatusName;\n",
        encoding="utf-8",
    )
    (exports_dir / "queries" / "qrycboStaff.sql").write_text(
        "SELECT Staff.StaffID, Staff.StaffName FROM Staff ORDER BY Staff.StaffName;\n",
        encoding="utf-8",
    )
    (exports_dir / "queries" / "qryTicketsFull.sql").write_text(
        "SELECT Tickets.TicketID, Tickets.Title, Departments.DepartmentName, "
        "Statuses.StatusName, qrycboStaff.StaffName, Tickets.OpenedDate, Tickets.Budget "
        "FROM (Statuses INNER JOIN (Departments INNER JOIN (qrycboStaff INNER JOIN Tickets "
        "ON qrycboStaff.StaffID = Tickets.AssigneeID) "
        "ON Departments.DepartmentID = Tickets.DepartmentID) "
        "ON Statuses.StatusID = Tickets.StatusID) "
        "ORDER BY Tickets.TicketID DESC;\n",
        encoding="utf-8",
    )

    # --- 4. Forms (Dashboard, Continuous Subform w/ DefaultControl & Footer Aggregates, Detail w/ RichText) ---
    (exports_dir / "forms" / "frmHome.form").write_text(
        "Version =20\n"
        "Begin Form\n"
        '    Caption ="Service Desk Home"\n'
        "    DefaultView =0\n"
        "    NavigationButtons = NotDefault\n"
        "    Width =14400\n"
        "    Begin Section\n"
        "        Height =7200\n"
        "        Begin Label\n"
        '            Name ="lblBanner"\n'
        '            Caption ="Service Desk Dashboard"\n'
        "            Left =240\n"
        "            Top =180\n"
        "            Width =4200\n"
        "            Height =480\n"
        "            FontSize =16\n"
        "            FontWeight =700\n"
        "        End\n"
        "        Begin Subform\n"
        '            Name ="subTicketList"\n'
        '            SourceObject ="Form.sfrmTicketList"\n'
        "            Left =240\n"
        "            Top =840\n"
        "            Width =13200\n"
        "            Height =5400\n"
        "        End\n"
        "    End\n"
        "End\n",
        encoding="utf-8",
    )
    (exports_dir / "forms" / "sfrmTicketList.form").write_text(
        "Version =20\n"
        "Begin Form\n"
        '    Caption ="Ticket List"\n'
        '    RecordSource ="Tickets"\n'
        "    DefaultView =1\n"
        "    Width =12600\n"
        "    Begin TextBox\n"
        "        Visible = NotDefault\n"
        "    End\n"
        "    Begin Section\n"
        "        Height =420\n"
        "        Begin TextBox\n"
        '            Name ="txtTicketID"\n'
        '            ControlSource ="TicketID"\n'
        "            Visible = NotDefault\n"
        "            Left =120\n"
        "            Top =60\n"
        "            Width =960\n"
        "            Height =300\n"
        "        End\n"
        "        Begin TextBox\n"
        '            Name ="txtTitle"\n'
        '            ControlSource ="Title"\n'
        "            Visible = NotDefault\n"
        "            Left =1200\n"
        "            Top =60\n"
        "            Width =3600\n"
        "            Height =300\n"
        "        End\n"
        "        Begin TextBox\n"
        '            Name ="txtBudget"\n'
        '            ControlSource ="Budget"\n'
        '            Format ="Currency"\n'
        "            Visible = NotDefault\n"
        "            Left =5000\n"
        "            Top =60\n"
        "            Width =1800\n"
        "            Height =300\n"
        "        End\n"
        "    End\n"
        "    Begin FormFooter\n"
        "        Height =480\n"
        "        Begin TextBox\n"
        '            Name ="txtCount"\n'
        '            ControlSource ="=Count([TicketID])"\n'
        "            Visible = NotDefault\n"
        "            Left =1200\n"
        "            Top =60\n"
        "            Width =900\n"
        "            Height =360\n"
        "        End\n"
        "        Begin TextBox\n"
        '            Name ="txtTotalBudget"\n'
        '            ControlSource ="=Sum([Budget])"\n'
        '            Format ="Currency"\n'
        "            Visible = NotDefault\n"
        "            Left =5000\n"
        "            Top =60\n"
        "            Width =1600\n"
        "            Height =360\n"
        "        End\n"
        "    End\n"
        "End\n",
        encoding="utf-8",
    )
    (exports_dir / "forms" / "frmTicketDetail.form").write_text(
        "Version =20\n"
        "Begin Form\n"
        '    Caption ="Ticket Detail"\n'
        '    RecordSource ="Tickets"\n'
        "    DefaultView =0\n"
        "    Width =11400\n"
        "    Begin Section\n"
        "        Height =4800\n"
        "        Begin TextBox\n"
        '            Name ="txtTitle"\n'
        '            ControlSource ="Title"\n'
        "            Left =1800\n"
        "            Top =240\n"
        "            Width =4200\n"
        "            Height =360\n"
        "            Begin Label\n"
        '                Name ="lblTitle"\n'
        '                Caption ="Title"\n'
        "                Left =240\n"
        "                Top =240\n"
        "                Width =1400\n"
        "                Height =360\n"
        "            End\n"
        "        End\n"
        "        Begin ComboBox\n"
        '            Name ="cboStatus"\n'
        '            ControlSource ="StatusID"\n'
        '            RowSource ="qrycboStatuses"\n'
        "            BoundColumn =1\n"
        "            ColumnCount =2\n"
        "            Left =1800\n"
        "            Top =720\n"
        "            Width =2800\n"
        "            Height =360\n"
        "            Begin Label\n"
        '                Name ="lblStatus"\n'
        '                Caption ="Status"\n'
        "                Left =240\n"
        "                Top =720\n"
        "                Width =1400\n"
        "                Height =360\n"
        "            End\n"
        "        End\n"
        "        Begin TextBox\n"
        '            Name ="txtStatusLabel"\n'
        '            ControlSource ="StatusName"\n'
        "            Left =5200\n"
        "            Top =720\n"
        "            Width =2200\n"
        "            Height =360\n"
        "        End\n"
        "        Begin TextBox\n"
        '            Name ="txtNotes"\n'
        '            ControlSource ="Notes"\n'
        "            TextFormat =1\n"
        "            Left =1800\n"
        "            Top =1320\n"
        "            Width =5600\n"
        "            Height =1600\n"
        "            Begin Label\n"
        '                Name ="lblNotes"\n'
        '                Caption ="Notes"\n'
        "                Left =240\n"
        "                Top =1320\n"
        "                Width =1400\n"
        "                Height =360\n"
        "            End\n"
        "        End\n"
        "    End\n"
        "End\n",
        encoding="utf-8",
    )

    # --- 5. Banded Report (FormHeader Title + ModernChart Pie + BreakLevel + DecimalPlaces=0) ---
    (exports_dir / "reports" / "rptTicketsByDept.report").write_text(
        "Version =20\n"
        "Begin Report\n"
        '    Caption ="Tickets by Department"\n'
        '    RecordSource ="qryTicketsFull"\n'
        "    Begin BreakLevel\n"
        '        ControlSource ="DepartmentName"\n'
        "        GroupHeader = True\n"
        "        GroupFooter = True\n"
        "    End\n"
        "    Begin FormHeader\n"
        "        Height =1400\n"
        "        Begin Label\n"
        '            Name ="lblRepTitle"\n'
        '            Caption ="Department Budget Summary"\n'
        "            FontSize =18\n"
        "        End\n"
        "        Begin ModernChart\n"
        '            Name ="ChartDept"\n'
        "            ChartType =9\n"
        '            RowSource ="SELECT DepartmentName, Budget FROM qryTicketsFull"\n'
        '            ChartAxis ="[DepartmentName]"\n'
        '            ChartValues ="[Budget]"\n'
        "            Width =4320\n"
        "            Height =2880\n"
        "        End\n"
        "    End\n"
        "    Begin BreakHeader\n"
        "        Height =360\n"
        "        Begin TextBox\n"
        '            Name ="txtDeptHdr"\n'
        '            ControlSource ="DepartmentName"\n'
        "        End\n"
        "    End\n"
        "    Begin Section\n"
        "        Height =360\n"
        "        Begin TextBox\n"
        '            Name ="txtTitle"\n'
        '            ControlSource ="Title"\n'
        "            Left =0\n"
        "        End\n"
        "        Begin TextBox\n"
        '            Name ="txtBudget"\n'
        '            ControlSource ="Budget"\n'
        '            Format ="Currency"\n'
        "            DecimalPlaces =0\n"
        "            Left =3000\n"
        "        End\n"
        "    End\n"
        "    Begin BreakFooter\n"
        "        Height =360\n"
        "        Begin Label\n"
        '            Name ="lblSub"\n'
        '            Caption ="Department Subtotal:"\n'
        "            Left =0\n"
        "        End\n"
        "        Begin TextBox\n"
        '            Name ="txtSubBudget"\n'
        '            ControlSource ="=Sum([Budget])"\n'
        '            Format ="Currency"\n'
        "            DecimalPlaces =0\n"
        "            Left =3000\n"
        "        End\n"
        "    End\n"
        "    Begin FormFooter\n"
        "        Height =420\n"
        "        Begin Label\n"
        '            Name ="lblGrand"\n'
        '            Caption ="Grand Total:"\n'
        "            Left =0\n"
        "        End\n"
        "        Begin TextBox\n"
        '            Name ="txtGrandBudget"\n'
        '            ControlSource ="=Sum([Budget])"\n'
        '            Format ="Currency"\n'
        "            DecimalPlaces =0\n"
        "            Left =3000\n"
        "        End\n"
        "    End\n"
        "End\n",
        encoding="utf-8",
    )

    # --- 6. Table Data Macro & Custom Nav Pane Category ---
    (exports_dir / "tdmacros" / "Tickets.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<DataMacros xmlns="http://schemas.microsoft.com/office/accessservices/2009/11/application">\n'
        '  <DataMacro Event="BeforeChange"><Statements/></DataMacro>\n'
        "</DataMacros>\n",
        encoding="utf-8",
    )
    (exports_dir / "nav-pane-groups.json").write_text(
        json.dumps(
            {
                "Items": {
                    "Service Desk": {
                        "Position": 0,
                        "Groups": [
                            {
                                "Name": "Operations",
                                "Position": 0,
                                "Objects": [
                                    {"Name": "frmHome", "Type": -32768, "Position": 0},
                                    {"Name": "Tickets", "Type": 1, "Position": 1},
                                    {"Name": "qryTicketsFull", "Type": 5, "Position": 2},
                                    {"Name": "rptTicketsByDept", "Type": -32764, "Position": 3},
                                ],
                            }
                        ],
                    }
                }
            },
            indent=2,
        ),
        encoding="utf-8",
    )
