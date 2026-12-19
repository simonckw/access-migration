---
doc_id: GOV-002
tier: 1
status: Proposed
owner: Program Lead
supersedes: []
depends_on:
  - docs/00-governance/00-doc-index-and-ripple-map.md
ai_load_trigger: Stage 2, wave planning
ci_gate: none
---

# Program Charter, Portfolio Triage & Wave Sequencing

## 1. Program Mandate & Scope

Migrating **200+ Microsoft Access databases** (`.accdb`, `.mdb`, `.accde`, `.mde`) onto a server-based enterprise platform cannot be delivered economically through 200 bespoke application rewrites. Shared network drives accumulate abandoned copies, reporting extracts, and duplicate departmental trackers. This program replaces desktop MS Access with a metadata-driven **Migration Factory** targeting:

- **Unified HTAP Data & Analytics Platform:** 3–4 domain-aligned **OceanBase Enterprise (v4.3/v4.4 Oracle Mode)** HTAP tenants (available fully licensed in ~3 months; **development & CI run on Oracle Database 23ai Free Docker (`FREEPDB1`) during Months 1–3** using the identical `oracle+oracledb://` dialect and `python-oracledb` Thin Mode driver, then switch over to OceanBase Enterprise Oracle Mode at Month +3), unifying OLTP Rowstore and OLAP Columnstore / Materialized Views with `DBMS_RESOURCE_MANAGER` isolation, `DBMS_RLS` (VPD), and ODP read/write splitting—**replacing MySQL, Trino, Cloudera Iceberg, and Apache Ranger**.
- **Unified Web Application, Reporting, Async & Object Storage Tier:** Modular **FastAPI + HTMX + Tabulator** applications (fronted by the **Unified App Portal** at `/` & `/portal/nav`), **Valkey + Celery**, **WeasyPrint 70.x + Typst + `openpyxl`** (IT-authored operational reports, crosstabs, Excel downloads/uploads, and paginated PDFs), and the company's **existing fully-licensed S3-compatible object storage (`boto3`)**. Under **`ASM-05`**, all views/reports are strictly **IT-implemented** (Enterprise Tableau, Apache Superset, end-user SQL clients, and user design tools are excluded; Tabulator operational data grids and controlled Excel download/upload are retained).

## 2. Five Portfolio Disposition Archetypes

Every database entering the migration pipeline is exported via `msaccess-vcs-addin` v5.1 (Stage 2) or reviewed with business owners and assigned one of five disposition archetypes before any web scaffolding begins:

| Archetype | Name | Triage Criteria | Target Disposition |
| :---: | :--- | :--- | :--- |
| **0** | **Retire / Archive** | Zero confirmed business activity in ≥12 months, duplicate copy, superseded copy, or read-only historical archive | Extract historical tabular data to **OceanBase Columnstore archive tables** (or Parquet on Corporate S3) and archive the frozen read-only `.accdb`/`.mdb` to **Corporate S3**; decommission active share |
| **1** | **Consolidate** | Near-identical schema/purpose across multiple business units or regional trackers | Merge into a single multi-tenant operational app using shared tables keyed by `tenant_id` (composite `(tenant_id, ...)` PKs/indexes) or SQLAlchemy `schema_translate_map` |
| **2** | **Reporting / Analytical Hub** | Read-heavy dashboards, crosstabs (`TRANSFORM/PIVOT`), Excel export hubs, linked-table aggregators, or Make-Table chains with no operational CRUD forms | Load data into **OceanBase Columnstore tables / Real-Time Materialized Views** (syncing external DBMS tables via `DBLink`/OMS/ETL), govern via FastAPI RBAC + OceanBase `DBMS_RLS`/masking views, and expose as **IT-authored read-only FastAPI report pages + Excel (`openpyxl`) / PDF (`WeasyPrint`/`Typst`) exports** (`ASM-05`) |
| **3a** | **Simple OLTP** | <15 local tables, ≤5 simple bound forms/datasheets, minimal/no VBA (<300 LOC), no external COM/Win32 | Standard Migration Factory pipeline -> domain FastAPI sub-package + `ACCESS_<SLUG>` Oracle/OceanBase schema |
| **3b** | **Moderate OLTP** | 15–30 tables, master-detail subforms, moderate VBA (300–2,500 LOC), paginated operational reports | Standard Migration Factory pipeline with Golden Template sign-off and Celery/WeasyPrint/Typst PDF reports |
| **3c** | **Complex OLTP** | >30 tables, >2,500 LOC VBA, intricate financial/inventory rules, heavy Table Data Macros, multi-hundred-page banded ledgers | Dedicated complex-app pod using `tree-sitter-vba` chunking, Typst batch ledgers, and extended shadow-parity testing |
| **4** | **Exceptions (`.accde` / `.mdw` / COM / Hardware)** | Compiled `.accde`/`.mde` missing editable source, `.mdw` workgroup-locked DBs, Access 97 forms/VBA, Outlook/Excel COM automation, Win32 API, or local barcode/printer hardware | Route to `docs/05-stage-playbooks/exception-archetype-4/SKILL.md` (source recovery, black-box spec, Graph API/openpyxl replacement, or thin edge agent) |

## 3. Illustrative Capacity Planning Model (220-DB Enterprise Baseline)

Because no independent peer-reviewed empirical benchmark exists for AI-assisted migration across 200+ Access databases, initial capacity planning maps a representative **220-database portfolio** against published manual modernization baselines (`accessevolved.com`: 40–80 hrs simple, 150–300 hrs moderate 15–30 tables + VBA, 500+ hrs complex 30+ tables) and projected **Hybrid Deterministic + AI Factory acceleration (1.6x–4.0x per archetype)**:

| Archetype | Illustrative DB Count | Share of Fleet | Manual Baseline (hrs/DB) | Projected Factory Speedup | Risk & Effort Profile |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **0 — Retire / Archive** | ~65 | 29.5% | Archival | Automated (OceanBase Archive + Corporate S3) | Rapid estate reduction; immediate risk retirement |
| **1 — Consolidate** | ~20 | 9.1% | Shared blueprint | High (3.0x–4.0x after template) | Reduces surviving schema count (`tenant_id`) |
| **2 — Analytical / Reporting Hub** | ~50 | 22.7% | Reporting rewrite | High (3.0x–4.0x via OceanBase Columnstore + IT-authored FastAPI reports/Excel/PDF) | Zero OLTP mutation footprint |
| **3a / 3b — Simple & Moderate OLTP** | ~66 | 30.0% | 40–80h / 150–300h | 2.5x–3.5x | Core factory throughput (~85 surviving OLTP schemas total incl. 1/3c/4) |
| **3c — Complex OLTP** | ~12 | 5.5% | 500+ hrs | 1.6x–2.0x | High business-logic & VBA parity risk |
| **4 — Exceptions (`.accde` / COM)** | ~7 | 3.2% | 500+ hrs | 1.6x | Missing source / desktop peripheral remediation |
| **Portfolio Risk Concentration** | **19 of 220 (3c + 4)** | **8.6% of DBs** | — | — | **Consumes 46.7% of total factory effort (5,160 of 11,040 hrs incl. core platform setup)** |

> **Recalibration Rule:** Actual counts, wave sizes, and squad allocations **must** be projected from real department exports using `scripts/windows/batch_export_access_vcs.ps1` + `scripts/estimate_portfolio_effort.py` (`TOOL-01` Section 4), and recalibrated by updating `scripts/effort_weights.json` with measured squad actuals after Pilot Apps #1–#3.

## 4. Wave Sequencing & Rollout Strategy

1. **Wave 0 (Platform Core & Pilot App #1 — Months 1–3 on Oracle Dev -> Switchover to OceanBase Enterprise Oracle Mode at Month +3):** Stand up corporate **Oracle Database (19c/23ai)** dev/staging schemas (`ACCESS_<SLUG>`) with `python-oracledb` Thin Mode + SQLAlchemy 2.0, 1 domain FastAPI monolith, Valkey/Celery, Corporate S3 integration, and CI gates; build and UAT **Pilot App #1** (Archetype 3a/3b) on Oracle, then execute the clean URL/tenant switchover to **OceanBase Enterprise Oracle Mode** at Month +3 with formal SRE & InfoSec sign-off (`AREA-08`).
2. **Wave 1 (Quick Estate Reduction & Factory Validation):** Execute **Archetype 0** bulk retirements/archivals to Corporate S3, **Archetype 2** OceanBase Columnstore + IT-authored FastAPI reporting/export wins, and low-risk **Archetype 3a** operational apps to prove throughput and shrink legacy footprint early.
3. **Waves 2–N (Domain Rollout):** Migrate surviving **Archetype 1**, **3a**, and **3b** workloads grouped by business domain (Finance, Supply Chain, HR, Compliance, Operations, Sales, R&D, General Services), locking a Domain Golden Template per domain before parallelizing.
4. **Parallel Remediation Track (Archetypes 3c & 4):** Isolate complex VBA, missing-source `.accde`/`.mde`, Access 97, and COM/hardware exceptions into a dedicated senior engineering track so they never block main factory waves.

## 5. Open Discovery Questions Register (Blocking Wave 1 Finalization)

All six items below must be resolved with stakeholders to promote Tier 2 ADRs from `Proposed` to `Accepted`:

| Q-ID | Question | Impacted Docs / ADRs | Accountable Role | Status |
| :--- | :--- | :--- | :--- | :--- |
| **DQ-01** | **Oracle Dev & OceanBase Enterprise Oracle-Mode Readiness (Month +3):** Confirm the exact Oracle Database version used during Months 1–3 development (19c vs. 23ai) and confirm the Month +3 OceanBase Enterprise Oracle-mode release (v4.3/v4.4), ODP (`:2883`) endpoints, tenant resource pools, `DBMS_RLS` / Columnstore config, and OMS/DBLink setup (`ASM-04`). | `ARCH-03`, `ARCH-04`, `AREA-03`, `AREA-04` | Data Platform & DBA Lead | Open (Target Month +3) |
| **DQ-02** | **Row-Level Scoping (`DBMS_RLS`) & Column Masking Scope:** Confirm what share of the 200+ DBs require row-level scoping or column masking (enforced in FastAPI RBAC + OceanBase `DBMS_RLS` / governed views on `SVC_FASTAPI_RO`, per `ASM-05` — Tableau integration eliminated). | `ARCH-04`, `AREA-06`, `TOOL-02` | App Platform & InfoSec Lead | Open |
| **DQ-03** | **Corporate S3 Endpoint & Bucket Governance:** Confirm endpoint URL, TLS CA bundle, IAM/bucket prefix policy, and lifecycle retention rules on the company's existing fully-licensed S3-compatible object storage (`ASM-04`). | `ARCH-02`, `OPS-01`, `SKILL-05` | SRE / Storage Lead | Open |
| **DQ-04** | **Legacy Access Fleet Composition:** What is the initial breakdown of Access 97–2003 `.mdb`, `.mdw` workgroup-secured files, compiled `.accde`/`.mde` missing editable source, and VBA reliant on Outlook/Excel COM, Win32 API, or local barcode/printer peripherals? | `AREA-10`, `SKILL-02`, `SKILL-EX4` | Program Lead | Open |
| **DQ-05** | **OSS License Policy Boundary:** Does the free open-source mandate restrict strictly permissive licenses (`MIT`/`Apache-2.0`/`BSD`), or are GPL and similar copyleft licenses acceptable for strictly internal/in-house software? | `GOV-003`, `ARCH-02`, `OPS-01` | Legal & InfoSec Lead | **Resolved** — In-house software only (no plan to sell/distribute externally): OSI-approved permissive **and** copyleft licenses (`GPL`, `LGPL`, `AGPL`, `MPL-2.0`, `EPL-2.0`) are acceptable. Source-available (`SSPL`/`RSALv2`/`BSL`/`Elastic`) and proprietary paywalled tools remain blocked/legal-gated. |
| **DQ-06** | **Delivery Team & AI Environment:** What is the size and core skill mix of the IT delivery/maintenance team (Python/SQL vs. Java/JS), and is an enterprise-approved AI coding agent environment cleared to ingest scrubbed legacy VBA/SQL repositories? | `AGENTS-001`, `TOOL-01`, `AREA-11` | Program Lead & InfoSec Lead | Open |
