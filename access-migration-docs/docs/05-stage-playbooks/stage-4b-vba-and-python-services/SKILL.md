---
name: stage-4b-vba-and-python-services
description: Use during Stage 4b of the MS Access Migration Factory to parse VBA via tree-sitter-vba, port business logic and data macros into typed Python services, replace COM calls, and populate UI_MACRO_NOTES.md.
doc_id: SKILL-04B
tier: 4
status: Proposed
owner: App Platform Lead
supersedes: []
depends_on:
  - docs/01-architecture/05-security-identity-and-audit.md
  - docs/02-adrs/AREA-05-valkey-and-celery-workers.md
  - docs/03-component-specs/06-vba-macros-and-com-replacements.md
ai_load_trigger: Stage 4b execution (VBA modules, data macros, and COM replacement services)
ci_gate: pytest tests/test_services.py + ruff check . + mypy app/
---

# SKILL-04B — Stage 4b: VBA Modules, Data Macros & Python Business Services

> **Workspace Path Note:** When executing inside a per-database workspace (`~/access-migration/<database_name>/`), resolve central documentation paths under `docs/` via `docs-ref/` and shared scripts via `scripts-ref/`.

Use this playbook to port MS Access VBA business logic, Table Data Macros, and business macros into strictly typed Python services under `app/domains/<domain>/<slug>/services/` and record UI macro intent for Stage 4c.

## Prerequisites & Inputs
- Scrubbed `.bas`/`.cls` modules, macro exports, and `tree-sitter-vba` CST outlines from Stage 2.
- Completed Stage 4a `queries.py` and Stage 3 `models.py`.

## Procedure
1. **Start From Deterministic Compiler Output (`UI_MACRO_NOTES.md` & `services/vba_stubs_gen.py`):**
   - Review auto-generated `UI_MACRO_NOTES.md` (`TMPL-03`) and `services/vba_stubs_gen.py` (produced by `python3 scripts-ref/regenerate_app.py`), which already separate UI-only macros/events (`OpenForm`, `Requery`, `SetValue`, `MsgBox`, `GoToControl`) from `backend_service` procedures and flag `ASM-05`/COM traps.
   - Implement each `# AI-TODO(VBA-PORT)` backend business procedure and data macro below `# === CUSTOM_EXTENSIONS ===` in `services/domain_service.py` (never edit `services/vba_stubs_gen.py`) and enable its golden test in `tests/test_services.py`.
2. **Audit the 4 VBA-to-Python Semantic Traps (`SPEC-06`):**
   - **Banker's Rounding:** Pin explicit `decimal.Decimal.quantize(..., rounding=ROUND_HALF_EVEN)` to match VBA `Round()` (never rely on float `round()` or MySQL `ROUND()` `ROUND_HALF_UP`), unless Business Owner signs off on a change.
   - **Eager Evaluation:** Convert `IIf()`, `Choose()`, `Switch()` to Python `if/elif/else` and inspect branches for hidden side effects or divide-by-zero workarounds.
   - **`ByRef`, `Option Base 1` & 1-Based Strings:** Convert mutated `ByRef` parameters into explicit return tuples/Pydantic models; verify array bounds on `Option Base 1`; map 1-based `Mid()`/`InStr()` carefully to 0-based slices/`.find()`.
   - **Error Handling & Cursors:** Replace `On Error GoTo` with typed `DomainError` exceptions; **never** emit bare `except: pass` for `On Error Resume Next`; convert DAO/ADODB `Do While Not rs.EOF` loops into set-based SQLAlchemy bulk operations; replace `DLookup`/`DCount`/`DSum`/`DMax` with parameterized `queries.py` calls.
3. **Replace Windows COM & File I/O (`SPEC-06`):**
   - `Outlook.Application` / `DoCmd.SendObject` -> Celery `notifications` task via Microsoft Graph API or corporate SMTP (`smtplib`).
   - `Excel.Application` / `TransferSpreadsheet` -> `openpyxl` (MIT) or stdlib `csv`.
   - `Scripting.FileSystemObject` / UNC shares -> **Existing Corporate S3 (`boto3`)** with pre-signed URLs (`ASM-04`) or FastAPI HTTP streaming download/upload (`openpyxl`/CSV/PDF).
   - `Environ("USERNAME")` -> OIDC `user.samaccountname`.
   - If hardware/peripheral Win32 or ActiveX controls surface unexpectedly, STOP and escalate to `SKILL-EX4`.
4. **Wire Transactions, Optimistic Locking & `audit_field_log`:**
   - Wrap multi-step mutations in `with session.begin():`, enforce `version` checks, and call `app.platform.audit.record_field_diff(...)` inside the same transaction.
5. **Write Golden Parity Unit Tests (`tests/test_services.py`):**
   - Capture reference outputs from the legacy Access VBA (via `msaccess-vcs-addin` `RunTestsHeadless` or recorded test cases) covering rounding ties (`0.235`, `0.245`), `NULL`/`Empty` edge cases, and error paths.

## Mandatory Exit Criteria
- [ ] All business VBA modules and data macros implemented in `services/` with zero hardcoded credentials or Windows paths.
- [ ] `UI_MACRO_NOTES.md` populated for Stage 4c consumption.
- [ ] `pytest tests/test_services.py`, `ruff check .`, and `mypy app/` pass **CI Gate #5** with zero errors.
