---
doc_id: AREA-11
tier: 2
status: Proposed
owner: App Platform Lead
supersedes: []
depends_on:
  - docs/00-governance/03-oss-license-and-security-policy.md
  - docs/01-architecture/02-tech-stack-and-version-matrix.md
  - docs/02-adrs/AREA-02-nginx-and-domain-monoliths.md
ai_load_trigger: Stage 4c
ci_gate: pip-licenses + pytest tests/test_ui_routes.py + ruff check . + mypy
---

# AREA-11 — Server-Rendered UI Stack (FastAPI + Jinja2 + HTMX + Tabulator + Pico CSS)

## Y-Statement Summary

In the context of reimplementing hundreds of data-dense MS Access bound forms, master-detail subforms, continuous forms, and datasheet grids across 8 domain monoliths, facing enterprise SSO/RBAC paywalls or source-available licenses in low-code platforms, multi-runtime low-code sprawl, and frontend SPA build-chain bloat across 200+ apps, we decided for **FastAPI + Jinja2 + HTMX (0BSD) + Tabulator (MIT) + Pico CSS (MIT)** and neglected low-code tools (Appsmith, Budibase, ToolJet, Directus, NocoDB), Streamlit, and React/Next.js SPAs, to achieve zero-paywall enterprise SSO/RBAC/audit, rapid AI-verifiable server-side code generation, and dense spreadsheet-like UX without JavaScript bundler sprawl, accepting a disciplined component library for rich interactions.

## Context and Problem Statement

MS Access power users depend on dense tabular entry (Datasheet View, Continuous Forms), keyboard-driven navigation, instant filtering, master-detail subforms, and cascading dropdowns. Evaluating alternatives revealed major blockers:
- **NocoDB & Directus:** Source-available licenses (`BSL`/commercial restrictions) remain blocked by `GOV-003`.
- **ToolJet (AGPLv3) & Budibase Core (GPLv3):** Although GPL/AGPL licenses are acceptable for strictly internal software under `GOV-003`, low-code platforms introduce external runtime sprawl, proprietary JSON app definitions harder to unit-test with `pytest`/AI agents, and enterprise feature gating (SSO/audit/git-sync tiers).
- **Appsmith CE (Apache-2.0):** Paywalls enterprise OIDC SSO, granular RBAC, and audit logging behind commercial editions.
- **Streamlit:** Poor fit for multi-user transactional CRUD, optimistic locking, and dense master-detail forms.
- **React/Vue/Angular SPAs:** Doubles codebase surface (TypeScript + Python), adds Node/bundler upgrade churn across 200+ apps, and complicates AI test verification compared to server-rendered HTML tested via FastAPI `TestClient`.

## Considered Options

1. **FastAPI + Jinja2 + HTMX (0BSD) + Tabulator (MIT) + Pico CSS (MIT)**
2. **Low-code platforms (Appsmith CE, Budibase, ToolJet, Directus, NocoDB)**
3. **React / Next.js SPA + FastAPI JSON API**
4. **Streamlit / Dash**

## Decision Outcome

Chosen option: **Option 1 — FastAPI + Jinja2 + HTMX + Tabulator + Pico CSS**.

### Concrete Technical Mandates

- **Server-Driven Hypermedia:** Render bound forms, validation errors (HTTP 422 HTML partials), cascading `<select>` swaps, modal lookups (`#modal-container`), and master-detail subforms via **Jinja2 + HTMX (`hx-get`, `hx-post`, `hx-put`, `HX-Trigger`)**.
- **MS Access Navigation Pane Familiarity (Anti-Resistance Mandate):** Every migrated database renders a collapsible left-hand **MS Access-style Navigation Pane** (`nav_registry.py`, `SPEC-04` Sec. 1b) listing all authorized **Tables**, **Queries**, **Forms**, **Reports**, and **Macros** with instant object search and HTMX workspace swapping (`hx-push-url="true"`), minimizing user retraining while strictly excluding Access "Design View" / "SQL View" (`ASM-05`).
- **Datasheet & Operational Data Grid Parity:** Use **Tabulator (MIT)** for dense grids with remote server-side pagination, `headerFilter`, `bottomCalc` summaries, inline & column-scoped clipboard copy/paste on editable cells, bulk-selected `(id, version)` updates, and controlled `openpyxl` Excel download/upload (`SPEC-04`). *(User-designed `user_saved_views` are omitted per `ASM-05`.)*
- **Lightweight Styling:** Use **Pico CSS (MIT)** with a shared enterprise theme CSS file vendored in static assets—zero Node.js/Webpack/Vite build pipeline required.
- **Zero-Auth-Paywall Security:** Enforce OIDC RBAC (`Authlib`, BSD-3-Clause), CSRF protection, Pydantic v2 validation, optimistic concurrency (`version` -> HTTP `409 Conflict`), and `audit_field_log` directly in FastAPI route/service layers.
- **Golden Template Discipline:** In every application migration (Stage 4c), implement and review the **MS Access Navigation Pane shell + simplest form & table grid first** as a Golden Template before generating remaining objects.

## Consequences

- **Positive:** Zero enterprise SSO/RBAC paywalls; OSI-approved open-source stack; zero frontend build toolchain; fast `TestClient` + `pytest` verification of HTML/HTMX flows; high AI code-generation accuracy; preserves dense MS Access datasheet ergonomics via Tabulator.
- **Negative / Trade-offs:** Offline-first mobile UX or highly bespoke drag-and-drop canvas editors are out of scope (handled via Archetype 4 exception track if ever encountered).

## Automated Confirmation & CI Gate

- **Verification Command / Check:** `pip-licenses` + `pytest tests/test_ui_routes.py` + `ruff check .` + `mypy`.
- **Failure Condition:** Introduction of prohibited low-code/source-available/proprietary packages, unvalidated form POST handlers bypassing Pydantic/RBAC/optimistic locking, or missing `TestClient` route/HTMX tests.

## Review Trigger

Re-evaluate after Wave 1 UAT usability scoring (`OPS-02`) if business users report systematic friction with Tabulator datasheet workflows or HTMX form responsiveness.
