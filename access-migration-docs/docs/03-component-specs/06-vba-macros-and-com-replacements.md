---
doc_id: SPEC-06
tier: 3
status: Proposed
owner: App Platform Lead
supersedes: []
depends_on:
  - docs/01-architecture/05-security-identity-and-audit.md
  - docs/02-adrs/AREA-05-valkey-and-celery-workers.md
  - docs/03-component-specs/01-tables-types-collations-and-etl.md
ai_load_trigger: Stage 4b, Archetype 4
ci_gate: pytest tests/test_services.py + ruff check . + mypy
---

# SPEC-06 — VBA, Access Macros & Windows COM/Win32 Replacements

This specification governs the structural parsing and faithful reimplementation of MS Access VBA modules (`.bas`, `.cls`, form/report code-behind), Access Macros, and Windows COM/Win32 integrations into modular, strictly typed Python services under `app/domains/<domain>/<slug>/services/`.

## 1. Structural Parsing & Triage (`tree-sitter-vba`)

Before translating any VBA code in Stage 4b:
1. Parse every exported `.bas` and `.cls` file with **`tree-sitter-vba` (MIT)** to generate procedure-level CST chunks, call graphs, symbol outlines, `Option Base` declarations, and automated flags for `CreateObject`, `GetObject`, `Declare PtrSafe`, ActiveX controls, and `SendKeys`.
2. Split Access Macros into two buckets:
   - **UI Navigation / Control Macros** (`OpenForm`, `Close`, `Requery`, `SetValue`, `GoToControl`, `MsgBox`): Do **NOT** port into backend services. Document their UI intent concisely in **`UI_MACRO_NOTES.md`** (`TMPL-03`) for consumption in Stage 4c (HTMX/Tabulator).
   - **Business / Data Macros** (`RunSQL`, `RunCode`, `TransferSpreadsheet`, `SendObject`, `SetTempVar`, Table Data Macros): Translate into pure Python domain services in `app/domains/<domain>/<slug>/services/`.

## 2. The 4 Mandatory VBA-to-Python Semantic Traps

### Trap 1: Banker's Rounding (`ROUND_HALF_EVEN`) vs. Oracle / OceanBase `ROUND()`
- **VBA Behavior:** VBA `Round()` uses **Banker's Rounding** (`ROUND_HALF_EVEN`):
  - `Round(0.235, 2) = 0.24`
  - `Round(0.245, 2) = 0.24`
- **Database Trap:** Oracle and OceanBase `ROUND()` on `NUMBER` columns use **round half away from zero** (`ROUND_HALF_UP`: `ROUND(0.245, 2) = 0.25`).
- **Required Fix:** Perform all financial/tax/allocation rounding in Python using `decimal.Decimal.quantize(Decimal("0.01"), rounding=ROUND_HALF_EVEN)` (matching Python's `ROUND_HALF_EVEN` explicitly rather than relying on binary `float` `round()`), and pin golden test vectors (`0.235`, `0.245`, `-0.245`, `2.5`, `3.5`) in `tests/test_services.py`. Only switch to `ROUND_HALF_UP` if the Business Owner signs off on changing legacy rounding behavior.

### Trap 2: Eager Evaluation of `IIf()`, `Choose()`, and `Switch()`
- **VBA Behavior:** Unlike Python ternary expressions, VBA `IIf(cond, true_expr, false_expr)`, `Choose()`, and `Switch()` are functions that **eagerly evaluate ALL arguments** before selecting the result (e.g., `IIf(denom = 0, 0, num / denom)` throws division-by-zero in VBA unless wrapped in workarounds, or triggers side effects in helper functions).
- **Required Fix:** Rewrite as idiomatic Python `if / elif / else` statements, and audit both branches for hidden side effects or legacy divide-by-zero workarounds (`denom + 0.0000001`).

### Trap 3: `ByRef` Defaults, `Option Base 1` & 1-Based String Indexing
- **`ByRef` Mutation:** VBA parameters default to **`ByRef`** unless explicitly declared `ByVal`. Inspect every callee for parameter reassignment and convert mutated outputs into explicit Python return tuples or Pydantic result models.
- **`Option Base 1` & Array Bounds:** Check the top of every module for `Option Base 1` and `Dim arr(1 To N)` declarations; adjust loop bounds carefully when porting to 0-based Python `list`.
- **1-Based String Functions:**
  - `Mid(s, 1, 3)` -> `s[0:3]` (1-based start index!).
  - `Left(s, n)` / `Right(s, n)` -> `s[:n]` / `s[-n:] if n > 0 else ""`.
  - `InStr(1, s, sub)` returns `0` when not found (1-based index when found) vs. Python `s.find(sub)` returning `-1` when not found. Always preserve the not-found branch semantics.

### Trap 4: Error Handling, DAO/ADODB Cursors & Domain Aggregates
- **Error Handling:**
  - Translate `On Error GoTo ErrHandler` into structured `try / except` raising typed `DomainError` exceptions (mapped cleanly to HTTP `400`/`422`/`409` in FastAPI).
  - **NEVER** translate `On Error Resume Next` into a bare `except Exception: pass`. Inspect the exact expected failure (e.g., key-not-found or optional value) and handle only that specific exception with structured logging.
- **DAO / ADODB Recordset Loops:** Replace row-by-row `Do While Not rs.EOF ... rs.Edit ... rs.Update ... rs.MoveNext Loop` cursors with **set-based SQLAlchemy 2.0 bulk `UPDATE`/`INSERT` queries** inside `with session.begin():` (avoiding N+1 query storms).
- **Domain Aggregates:** Replace `DLookup`, `DCount`, `DSum`, `DMax`, `DMin` (and string-concatenated criteria) with **parameterized SQLAlchemy repository methods** (`queries.py`). Never interpolate user input into filter strings.

## 3. Windows COM, Office Automation & Win32 API Replacement Matrix

| Legacy VBA / COM Pattern | Target Open-Source Replacement | Execution Layer |
| :--- | :--- | :--- |
| `Outlook.Application` / `DoCmd.SendObject` / `CDO.Message` | **Microsoft Graph API** (OAuth2 client credentials / delegated) or corporate **SMTP (`smtplib`)** | Async **Celery `notifications` queue** (`AREA-05`) |
| `Excel.Application` / `DoCmd.TransferSpreadsheet` | **`openpyxl`** (MIT) for `.xlsx` read/write/styling; Python stdlib `csv` for CSV | FastAPI streaming or Celery `excel_etl` queue |
| `Word.Application` mail-merge / letter generation | **WeasyPrint 70.x** (HTML/CSS PDF) or **`python-docx`** (MIT) if editable `.docx` is strictly required | Celery `pdf_weasyprint` / worker queue |
| `Scripting.FileSystemObject` / `Dir()` / `Open ... For Output` / UNC network shares | **Existing Corporate S3 (`boto3`)** with pre-signed URLs (`ASM-04`) or FastAPI HTTP streaming download/upload (`openpyxl`/CSV/PDF) | FastAPI / Celery service |
| `Environ("USERNAME")` / `WScript.Network` / `GetUserNameA` | Authenticated OIDC session `user.samaccountname` (`Authlib`) | FastAPI dependency injection (`AREA-01`) |
| `CreateObject("MSXML2.XMLHTTP")` / `WinHttpRequest` | **`httpx`** (BSD-3-Clause) with explicit timeout, TLS verification, and allowlisted destinations | FastAPI / Celery service |
| `Declare PtrSafe` Win32 utility APIs (GUIDs, Sleep, TempPath, Clipboard) | Python stdlib (`uuid`, `time`, `tempfile`) or browser Clipboard API / Tabulator | Python / Browser |
| Hardware / Local Peripherals (Zebra COM printers, barcode scanners, scales, ActiveX OCX) | Browser **WebSerial / WebHID** APIs, network-attached IPP/ZPL print server, or **Thin Edge Agent** | **Route to Archetype 4** (`SKILL-EX4`) |

## 4. Mandatory Service Verification (`tests/test_services.py`)

Every migrated VBA business module must achieve:
- **Golden Parity Tests:** Compare Python service outputs against recorded Access VBA outputs across boundary cases (Banker's rounding ties, `NULL`/`Empty`/`vbNullString` inputs, `Yes/No` flags, date boundary crossings, zero-row recordsets).
- **Static Quality:** Pass `ruff check .` and strict `mypy` type checking with zero `# type: ignore` suppressions on core financial calculations.
- **Zero Residual Secrets or Hardcoded Paths:** No `C:\`, `\\fileserver\`, or hardcoded credentials (`CI Gate #1`).
