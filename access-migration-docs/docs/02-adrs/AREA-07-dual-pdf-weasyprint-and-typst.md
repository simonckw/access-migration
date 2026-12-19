---
doc_id: AREA-07
tier: 2
status: Proposed
owner: App Platform Lead
supersedes: []
depends_on:
  - docs/00-governance/03-oss-license-and-security-policy.md
  - docs/01-architecture/02-tech-stack-and-version-matrix.md
  - docs/02-adrs/AREA-05-valkey-and-celery-workers.md
ai_load_trigger: Stage 4d
ci_gate: pip-licenses + pytest tests/test_pdf_reports.py
---

# AREA-07 — Dual-Track Paginated PDF Architecture (WeasyPrint 70.x + Typst `typst-py`)

## Y-Statement Summary

In the context of migrating pixel-exact MS Access paginated reports (invoices, certificates, compliance letters, and 500-page month-end banded ledgers), facing WeasyPrint's multi-second latency on massive tables and Chromium's heavy runtime footprint, we decided for a **dual-track PDF architecture** pairing **WeasyPrint 70.x** (BSD-3-Clause, 1–50 pages) with **Typst via `typst-py`** (Apache-2.0, 100–500+ pages), both executed asynchronously in Celery prefork workers with logic pre-computed in Python, and neglected headless Chromium/Playwright, to achieve fast batch rendering (55x speedup on 500-page ledgers), zero browser container bloat, and byte-deterministic output, accepting maintenance of two layout template dialects.

## Context and Problem Statement

MS Access reports cover two structurally distinct paginated workloads: (1) transactional business documents (1–50 pages: invoices, purchase orders, certificates, audit sheets) that match HTML/CSS `@page` authoring, and (2) large banded operational/financial ledgers (100–500+ pages, month-end batches). Recent 2026 benchmarks (Speedata Feb 2026; pdf4.dev 2026) show WeasyPrint rendering 500-page tabular documents in ~8.7 seconds versus **Typst in 157 ms** (~0.3 ms/page — a **55x speedup** with zero OS font/Pango dependency drift and byte-deterministic outputs). Meanwhile, running headless Chromium/Playwright in production adds ~500 MB–1 GB RAM per worker and broad browser CVE exposure.

## Considered Options

1. **Dual-Track: WeasyPrint 70.x (`>=70.0`, BSD-3-Clause) for 1–50 pages + Typst `typst-py` (Apache-2.0) for 100–500+ pages, in Celery prefork workers**
2. **WeasyPrint only for all reports**
3. **Headless Chromium / Playwright (`page.pdf()`)**
4. **ReportLab / JasperReports / PyMuPDF**

## Decision Outcome

Chosen option: **Option 1 — Dual-Track WeasyPrint 70.x + Typst (`typst-py`)**.

### Concrete Technical Mandates

- **Track 1 — Standard Paginated Documents (1–50 pages):** **WeasyPrint `>=70.0`** (Sept 2026 release, BSD-3-Clause, Python ≥3.11, pure-Python `pydyf`, OS Pango ≥1.44 & HarfBuzz).
  - Pin `weasyprint>=70.0` to remediate **CVE-2026-55073**, **CVE-2026-49452**, and **CVE-2025-68616**.
  - Enforce a locked-down custom `url_fetcher` blocking arbitrary `http://`, `https://`, and unapproved `file://` URIs to eliminate SSRF and local file inclusion.
- **Track 2 — High-Volume Banded Ledgers (100–500+ pages & Batch Jobs):** **Typst (`typst-py`, Apache-2.0)** single wheel with zero OS library dependencies and deterministic cacheable outputs.
- **Logic-Layout Separation:** Compute all grouping bands, subtotals, grand totals, `RunningSum`, `HideDuplicates` booleans, and `Decimal` currency formatting inside `report_service.py` **before** passing structured data to Jinja2 or Typst templates.
- **Asynchronous Execution:** Always render PDFs inside Celery `--pool=prefork` workers (`pdf_weasyprint` / `pdf_typst` queues), never synchronously in FastAPI request handlers and never via Python threads.
- **Lightweight PDF Verification Stack:** Default to **`pypdf`** (BSD-3-Clause) for page-count/text assertions and **`pypdfium2`** (Apache-2.0/BSD-3) for golden raster diffs. Under `GOV-003`'s in-house copyleft policy, **Poppler** (GPL), **Ghostscript** (AGPL), and **PyMuPDF / `fitz`** (AGPL) are acceptable optional fallbacks when advanced PDF inspection/rasterization is needed.

## Consequences

- **Positive:** Sub-second 500-page batch rendering; zero headless-browser container bloat; OSI-approved open-source licensing end-to-end; SSRF/CVE hardened WeasyPrint; deterministic caching on Typst outputs.
- **Negative / Trade-offs:** Teams must maintain HTML/CSS `@page` templates alongside Typst `.typ` templates (mitigated by strict golden template scaffolding in `SPEC-05` and `TOOL-03`).

## Automated Confirmation & CI Gate

- **Verification Command / Check:** `pip-licenses` + `pytest tests/test_pdf_reports.py` (verifying `weasyprint>=70.0`, custom `url_fetcher` SSRF test, `pypdf` text/page-count checks, and `pypdfium2` visual regression thresholds).
- **Failure Condition:** `weasyprint<70.0`, missing SSRF `url_fetcher` guard, source-available/proprietary PDF dependency, or synchronous PDF generation in a FastAPI endpoint.

## Review Trigger

Re-evaluate if Typst adds native HTML/CSS ingestion rendering WeasyPrint redundant, or if a WeasyPrint security advisory requires a newer minimum pin.
