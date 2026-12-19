---
doc_id: OPS-02
tier: 4
status: Proposed
owner: Support Lead
supersedes: []
depends_on:
  - docs/01-architecture/05-security-identity-and-audit.md
  - docs/02-adrs/AREA-06-it-authored-reporting-and-rls-policy.md
  - docs/03-component-specs/04-forms-datasheets-and-bulk-edits.md
ai_load_trigger: Production support, ticketed data remediation, and power-user adoption
ci_gate: Audit trail verification in AUDIT_FIELD_LOG for all remediation tickets
---

# OPS-02 — Governed Data Remediation & Power-User Adoption SOP

Migrating off desktop MS Access removes unmanaged `.accdb` file edits, end-user Design View changes, and ad-hoc SQL writes (`ASM-05`). This SOP defines (1) the governed exception procedure for one-off mass data remediations and (2) the adoption playbook that keeps MS Access power users productive using Tabulator data grids, Excel download/upload, and the IT requirements intake process.

## 1. Tiered Governed Edits vs. Ticketed Data Remediation

Always direct users to the lowest-risk governed mechanism first (`SPEC-04`):
1. **Standard Single/Multi-Row & Grid Edits:** Bound HTMX forms, **Tabulator operational data grids** (inline/clipboard editing), or Tabulator **"Bulk Update Selected"** toolbar (optimistic `VERSION` lock + automatic `AUDIT_FIELD_LOG`).
2. **Spreadsheet Bulk Adjustments:** **Controlled Excel Download & Upload Round-Trip (`openpyxl`)** with locked `ID`/`VERSION` columns, live HTML diff preview, and atomic audited commit (`ASM-05`).
3. **One-Off Emergency / Mass Data Remediation (Ticketed SOP — Workflow C):** Used strictly for exceptional corrections (e.g., upstream ERP interface mis-posting affecting thousands of rows, post-audit historical reclassification).

### Mandatory 5-Step Ticketed Remediation Workflow
1. **IT Read-Only Scoping & Verification:** IT support engineer / DBA queries affected primary keys and before/after values via **read-only OceanBase Developer Center (ODC)** under privileged IT operations accounts (never grant DBeaver/ODC credentials to business users per `ASM-05`).
2. **Change Ticket & Approval:** Open an ITSM change ticket attaching the exact PK list, row count, before/after summary, and rollback plan.
   - **Tier-1 / SOX Apps:** Requires formal written approval from **Business Owner** AND **InfoSec/Compliance**.
   - **Tier-2 / Tier-3 Apps:** Requires **Business Owner** approval.
3. **Peer-Reviewed Transactional Script:** Author an idempotent Python/SQL remediation script (never hand-typed `UPDATE` in a live prompt) that:
   - Captures a pre-change snapshot of affected rows into **Corporate S3** (`ASM-04`) or a timestamped OceanBase backup table.
   - Runs inside a single explicit transaction (`with session.begin():`) asserting expected `rowcount == ticket_expected_count` (rolling back immediately on any mismatch).
   - Writes structured `AUDIT_FIELD_LOG` rows attributing `actor_username`, `ticket_ref`, and before/after JSON deltas.
4. **Dry-Run & Execution:** Execute dry-run against staging/backup snapshot first, then run in production via controlled bastion/CI runner using a time-bound break-glass credential.
5. **Closure Evidence:** Attach post-change row counts, Corporate S3 snapshot URI, and `AUDIT_FIELD_LOG` query confirmation to the ITSM ticket.

## 2. Power-User Adoption & IT Requirements Intake Playbook (`ASM-05`)

Under **`ASM-05`**, users do not perform MS Access "Design View" changes or write ad-hoc SQL, while retaining fast operational data grids and Excel workflows. Counter transition friction proactively during Stage 5 UAT (`SKILL-05`):

| Former MS Access Power-User Habit | Governed Modern Equivalent | Enablement Action (UAT) |
| :--- | :--- | :--- |
| Navigating Tables, Queries, Forms, Reports & Macros from the MS Access left Navigation Pane | **MS Access-Style Left Navigation Pane (`nav_registry.py`, `SPEC-04` Sec. 1b)** with object search & 5 collapsible groups (Tables, Queries, Forms, Reports, Macros — zero Design View per `ASM-05`) | Walk users through their exact familiar object list in the web sidebar so zero retraining is needed |
| Opening raw table in Datasheet View to browse, filter, sort, or edit cells | **Tabulator Operational Data Grid** + runtime `headerFilter` + `bottomCalc` totals + inline/column-scoped clipboard editing (`SPEC-04`) | Verify every heavily used legacy datasheet/table grid is exposed with full keyboard & filter parity |
| Editing 50–500 rows in Excel and loading back | **Controlled `openpyxl` Excel Download & Upload** with diff preview & atomic commit (`ASM-05`) | Demo download -> edit -> upload diff preview -> commit workflow during UAT |
| Creating a new query, column, custom view, or report layout in Access Design View | **IT Requirements Intake (`User Raises Requirement -> IT Implements`)** (`ASM-05`) | Provide a fast-track ITSM enhancement form so IT adds new views/reports cleanly via modular FastAPI PRs |
| Launching multiple `.accdb` files from a shared drive folder | **Unified App Portal (`/`) & Global Switcher (`/portal/nav`)** (`AREA-02`) | Confirm all authorized DBs for each role appear cleanly in the user's SSO portal home page |
| Keeping a "backup copy" of `.accdb` on Desktop | Strict Day-0 read-only lock + Day-14 **Corporate S3** archival (`SKILL-05`) | Publish redirect link on former network share pointing to `https://apps.corp.internal/` |

## 3. Adoption Telemetry & Hypercare (First 30 Days)

Track weekly during the 30-day hypercare window:
- Active unique `sAMAccountName` users vs. baseline MS Access user count.
- Volume of Tabulator bulk updates, Excel download/upload commits, and PDF/report runs.
- Number of HTTP `409 Conflict` / `422 Validation` spikes (indicates UX friction needing quick polish).
- Any recurring user requirement or migration friction is appended to `docs/06-operations-and-templates/03-findings-and-errata-log.md` (`OPS-03`) for factory-wide improvement.
