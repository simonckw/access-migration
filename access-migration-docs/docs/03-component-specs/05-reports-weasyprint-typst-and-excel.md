---
doc_id: SPEC-05
tier: 3
status: Proposed
owner: App Platform Lead
supersedes: []
depends_on:
  - docs/01-architecture/04-oceanbase-htap-reporting-and-isolation.md
  - docs/02-adrs/AREA-05-valkey-and-celery-workers.md
  - docs/02-adrs/AREA-06-it-authored-reporting-and-rls-policy.md
  - docs/02-adrs/AREA-07-dual-pdf-weasyprint-and-typst.md
ai_load_trigger: Stage 4d
ci_gate: pip-licenses + pytest tests/test_pdf_reports.py + python scripts/export_manifests.py --validate-only
---

# SPEC-05 — Reports: Dual-Track PDF (WeasyPrint 70.x / Typst), IT-Authored Web Reports & Excel Exports

MS Access Reports serve two fundamentally different purposes: (1) **pixel-exact paginated print documents** and (2) **tabular management summaries, crosstabs, and Excel exports**. Under **`ASM-05`**, all reporting is **strictly IT-implemented inside FastAPI** over OceanBase HTAP (`SVC_FASTAPI_RO`, `BI_OLAP`)—eliminating Enterprise Tableau and self-service BI tools. This specification defines the routing threshold, logic-layout separation, exact Access-to-WeasyPrint/Typst property mappings, Excel export standards, and automated PDF QA rules.

## 1. Report Routing Decision Matrix

| MS Access Report Characteristic | Target Track | Engine & Queue | Why |
| :--- | :--- | :--- | :--- |
| Transactional print documents, **1–50 pages** (invoices, POs, certificates, compliance letters, cover sheets) | **PDF Track 1** | **WeasyPrint `>=70.0`** (BSD-3-Clause) via Jinja2 HTML/CSS `@page` on Celery `pdf_weasyprint` (`--pool=prefork`) | Fast authoring in HTML/CSS; exact print typography |
| High-volume banded ledgers, **100–500+ pages**, or month-end bulk PDF batches | **PDF Track 2** | **Typst (`typst-py`)** (Apache-2.0) on Celery `pdf_typst` (`--pool=prefork`) | 55x faster (500 pages in 157 ms vs. WeasyPrint 8.7 s, Feb 2026 Speedata benchmark); zero OS deps; byte-deterministic caching |
| Operational summaries, crosstab pivots, management listings, downloadable spreadsheets | **Web & Excel Track** | **IT-authored FastAPI HTML/Tabulator report views + `openpyxl` Excel downloads** over OceanBase HTAP `SVC_FASTAPI_RO` (`BI_OLAP`, `AREA-06`) | Single unified web UI & RBAC security plane; zero Tableau/BI middleware; preserves Excel export workflows users rely on (`ASM-05`) |

*(For documents between 51 and 99 pages, default to **Typst** if multi-page banded tables dominate or batch volume is high; otherwise WeasyPrint is acceptable if p95 render latency stays `< 2s`.)*

## 2. Mandatory Logic-Layout Separation (`report_service.py`)

Never compute financial totals, running sums, or duplicate-suppression flags inside Jinja2 or Typst templates. Every paginated report **MUST** prepare a pre-computed `ReportContext` dataclass / Pydantic model inside `app/domains/<domain>/<slug>/services/report_service.py`:
- **Grouping & Subtotals:** Pre-group rows hierarchically (`GroupBand(key, rows, subtotal_decimal)`) and compute grand totals using Python `decimal.Decimal` with explicit rounding rules (`SPEC-06`).
- **`RunningSum` (`Over Group` / `Over All`):** Pre-compute cumulative totals per row in Python (`row.running_group_total`, `row.running_grand_total`).
- **`HideDuplicates = Yes`:** Compute boolean `row.show_group_label = (row.key != prev_row.key)` in Python; templates simply branch on the boolean.
- **Standardized Print Design System (`SPEC-07` Sec. 5):** All WeasyPrint reports **MUST** link the shared `ui_shell/static/factory-print.css` stylesheet (running header/footer with `Page X of Y`, `#1d4ed8` header accent, `.report-table`, `.report-group-header`, `.report-subtotal`, `.report-grand-total`, and `.mig-num` right-aligned tabular numbers), and Typst reports must mirror the same color, font-size, and alignment tokens.
- **Currency & Date Formatting:** Format display strings consistently in Python (locale/currency symbol) while retaining raw numeric values for automated tests.

## 3. MS Access Report Property Translation Table

| MS Access Report Property | WeasyPrint 70.x (HTML / CSS `@page`) | Typst (`typst-py` `.typ`) |
| :--- | :--- | :--- |
| **Page Size & Orientation** (Landscape) | `@page { size: A4 landscape; margin: 15mm; }` | `#set page(paper: "a4", flipped: true, margin: 15mm)` |
| **Page X of Y** (`="Page " & [Page] & " of " & [Pages]`) | `@page { @bottom-right { content: "Page " counter(page) " of " counter(pages); } }` | `#context [Page #counter(page).display("1 of 1", both: true)]` |
| **Repeating Group / Table Headers** (`RepeatSection = Yes`) | `thead { display: table-header-group; }` | `table.header(repeat: true, [...])` |
| **`KeepTogether = Yes`** (Band / Detail) | `.group-block { break-inside: avoid; }` | `#block(breakable: false)[...]` or `table.cell(breakable: false)[...]` |
| **`ForceNewPage`** (`Before Section` / `After Section`) | `.group-footer { break-after: page; }` | `#pagebreak()` (or `#pagebreak(weak: true)`) |
| **`CanGrow = Yes`** | Omit fixed CSS `height`; allow natural flow | Default Typst block/table cell sizing (no fixed height) |
| **`CanShrink = Yes`** | Conditionally omit empty DOM tags in Jinja2 | Conditionally omit empty content blocks in Typst |
| **Report Header / Footer** | First/last flow blocks outside repeating `<thead>`/`<tfoot>` | Top-level preamble block / post-table summary block |
| **Subreports** | Included Jinja2 partial fed by pre-fetched nested list | Modular Typst function `#render_subreport(items)` |

## 4. Security, Performance & Determinism Mandates

1. **WeasyPrint Version Pin & SSRF Lock-Down (`AREA-07`):**
   - Pin `weasyprint>=70.0` (fixes CVE-2026-55073, CVE-2026-49452, CVE-2025-68616) running on Python ≥3.11 with OS Pango ≥1.44 and HarfBuzz.
   - Pass a mandatory custom `url_fetcher` to `HTML(..., url_fetcher=safe_static_url_fetcher)` that **permits only** approved local static asset paths (logos, vendored fonts, CSS) and raises `SecurityError` on all `http://`, `https://`, `ftp://`, or path-traversal `file://` URIs.
2. **Celery Prefork Execution:**
   - Never invoke `weasyprint.HTML(...).write_pdf()` or `typst.compile(...)` synchronously inside a FastAPI request handler.
   - Enqueue a Celery task (`pdf_weasyprint` or `pdf_typst`), stream status to the UI via HTMX polling (`hx-get` every 1–2s), write the generated PDF to the company's **existing Corporate S3 (`boto3`)** (`ASM-04`), and deliver via an authenticated short-lived pre-signed URL or FastAPI streaming download (`Content-Disposition: attachment`).
   - Run Celery workers with `--pool=prefork` (never threads) so Pango/Cairo/Typst remain memory-isolated.
3. **Typst Deterministic Caching:**
   - Key cached outputs by report slug, period, and template version in **Corporate S3** so repeated requests for immutable closed-period ledgers are served directly without re-rendering.

## 5. IT-Authored Web Reports, Crosstabs & `openpyxl` Excel Exports (`AREA-06`, `ASM-05`)

For every tabular summary, crosstab (`TRANSFORM/PIVOT`), or Archetype 2 reporting hub migrated into FastAPI:
1. **Isolated Read-Only Execution (`SVC_FASTAPI_RO`):** Run heavy report and aggregation queries over the read-only OceanBase pool (`SVC_FASTAPI_RO`, `BI_OLAP` Resource Group) against governed views (`ACCESS_<SLUG>.V_<SLUG>_RPT_*`) or Materialized Views (`MV_<SLUG>_*`) so large reports never degrade OLTP writes.
2. **Unified RBAC & `DBMS_RLS`:** Enforce AD-group role checks in FastAPI (`Depends(require_role(...))`) and bind `DBMS_SESSION.SET_IDENTIFIER(:actor_sam)` on checked-out `SVC_FASTAPI_RO` connections when `row_level_scoping.enabled == true`.
3. **Interactive Operational Table + One-Click Excel Download:** Render summary tables and pivoted crosstabs using Tabulator/Jinja2 with IT-defined filter controls (e.g., Date Range, Department, Status) and an `openpyxl` **Export to Excel (.xlsx)** action (offloaded to Celery -> Corporate S3 for large exports >10,000 rows).
4. **Register Reporting Capabilities:** Declare `reporting` metadata (`html_report_views`, `excel_roundtrip_enabled`, `pdf_engines`, `source_layer`) in `migration_manifest.json` (`TOOL-02`).

## 6. Automated PDF Verification (Lightweight Default Stack)

Every migrated PDF report must have automated tests in `tests/test_pdf_reports.py`:
- **Structural & Text Assertions (`pypdf`, BSD-3-Clause):** Assert expected page count, presence of golden subtotal/grand-total strings, header repetition across pages, and zero `NaN`/`None` leaks.
- **Visual Regression (`pypdfium2`, Apache-2.0/BSD-3):** Render test PDFs to PNGs and compare against approved golden baselines within configured pixel tolerance.
- **SSRF Regression Test:** Assert that passing an external `<img src="http://169.254.169.254/...">` payload into the WeasyPrint renderer raises `SecurityError`.
- **Optional In-House Fallbacks:** Under `GOV-003`'s in-house copyleft allowance, **Poppler** (GPL), **Ghostscript** (AGPL), and **PyMuPDF / `fitz`** (AGPL) are permitted when advanced PDF inspection or rasterization is needed, though `pypdf` + `pypdfium2` remain lightweight factory defaults.

## 5. Deterministic Programmatic `.report` Conversion Contract (`FIND-045`)

`scripts/parse_access_ir.py` (`parse_reports_ir()`) and `scripts/generate_from_ir.py` (`generate_report_service()`, `generate_report_template()`, `generate_report_print_template()`) deterministically convert every `legacy_exports/reports/*.report` file without hand-authored per-report templates:
- **Query-Backed `RecordSource` & Report Filters:** Executes bound saved queries (`resolved_query_slug` via `queries.execute_saved_query_ext` or `queries_gen.execute_saved_query`) and evaluates `Filter` when `FilterOnLoad` is active.
- **Visual Fidelity & Lookups:** Excludes hidden controls (`Visible = NotDefault`), preserves left-to-right column order and `PageHeader` captions, resolves `ComboBox` `RowSource` lookups in detail cells and `BreakHeader` groups, binds `=ColumnHistory(...)` memo columns, and applies `currency`/`date`/`percent` formatting.
- **Grouping, Aggregates & Layouts:** Supports `BreakLevel` `GroupOn=1` A–Z prefix headers, exact `BreakFooter`/`ReportFooter` aggregates (`Sum`, `Nz(Sum(...),0)`, `Count(*)`, `Avg`/`Min`/`Max`), automatic `card` vs `tabular` layout detection, automatic `@page landscape` vs `portrait` sizing from twip `Width`, and built-in SSRF/LFI-safe WeasyPrint 70.x `/reports/{slug}/pdf` delivery.
