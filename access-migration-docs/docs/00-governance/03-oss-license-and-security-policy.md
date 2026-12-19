---
doc_id: GOV-003
tier: 1
status: Proposed
owner: InfoSec Lead
supersedes: []
depends_on:
  - docs/00-governance/00-doc-index-and-ripple-map.md
ai_load_trigger: Dependency checks, Stage 2, CI verification
ci_gate: pip-licenses allowlist + scripts/scrub_legacy_secrets.py --check
---

# Open-Source License Compliance & Security Policy

This policy establishes mandatory licensing boundaries and credential-handling controls for all custom application code, Python/JavaScript libraries, factory tooling, and infrastructure components in the MS Access Migration Factory.

## 1. Approved Open-Source License Policy (In-House Software Only)

All applications produced by the MS Access Migration Factory are **strictly internal, in-house enterprise software with no plans for external sale, distribution, or third-party SaaS hosting** (`DQ-05` resolved). Accordingly, both **permissive** and **OSI-approved copyleft** open-source licenses are acceptable across FastAPI applications, Celery workers, ETL scripts, factory tooling, frontend static assets, and infrastructure servers:

- **Approved Permissive SPDX Licenses:** `MIT`, `Apache-2.0`, `BSD-2-Clause`, `BSD-3-Clause`, `0BSD`, `ISC`, `PSF-2.0`.
- **Approved Copyleft SPDX Licenses (In-House Use):** `GPL-2.0`, `GPL-3.0`, `LGPL-2.1`, `LGPL-3.0`, `AGPL-3.0`, `MPL-2.0`, `EPL-2.0` (including `-only` and `-or-later` variants).
- **Blocked / Legal-Gated Licenses:** Non-OSS source-available licenses (`SSPLv1`, `RSALv2`, `BSL`, `Elastic`), commercial/proprietary paywalled SDKs, and `UNKNOWN` / unlicensed packages.
- **CI Enforcement:** Every PR runs `pip-licenses --fail-on="SSPL;RSAL;BSL;Elastic;Proprietary;UNKNOWN"` (CI Gate #3). Any source-available, proprietary, or unknown license fails the build automatically.
- **Externalization Guardrail:** If any migrated application is ever slated for external customer hosting, commercial sale, or third-party distribution, Legal & InfoSec **must** audit and clear any GPL/AGPL dependencies before release.

## 2. Technology Selection & 2026 License/Lifecycle Audit Matrix

While GPL, LGPL, and AGPL are acceptable for internal software, technology choices still enforce active upstream support (blocking EOL/archived software), zero enterprise feature paywalls, and clean integration with **OceanBase Enterprise HTAP** and **Existing Corporate S3** under our strictly IT-implemented model (`ASM-04`, `ASM-05`):

| Layer / Tool | Status | License | Rationale & 2026 Audit Notes |
| :--- | :--- | :--- | :--- |
| **OceanBase Enterprise (v4.3/v4.4 Oracle Mode) & Oracle Dev DB** | **Approved (Standard — Unified HTAP)** | Corporate Enterprise Licenses | **Oracle Database** used for Months 1–3 development; switches over to fully licensed **OceanBase Enterprise Oracle Mode** at Month +3 (`ASM-04`). Replaces MySQL, Trino, Cloudera Iceberg, and Apache Ranger with one HTAP platform (Rowstore + Columnstore + ODP + `DBMS_RESOURCE_MANAGER` + `DBMS_RLS`). |
| **`python-oracledb` (Thin Mode)** | **Mandatory Driver** | Apache-2.0 / UPL-1.0 | Pure-Python official Oracle Net wire-protocol driver for both Oracle (`:1521`) and OceanBase Oracle Mode ODP (`:2883`); zero Oracle Instant Client binary dependency in Thin Mode. Replaces deprecated `cx_Oracle` and MySQL drivers. |
| **MySQL / `PyMySQL` / Trino / Cloudera (Iceberg, Ranger, Ozone) / ProxySQL** | **Retired from Stack (`ASM-04`)** | N/A | Superseded by Oracle Dev -> OceanBase Enterprise Oracle Mode HTAP (with built-in ODP) and existing Corporate S3. |
| **Valkey 8.1 / 9.x** | **Approved (Standard)** | BSD-3-Clause | Wire-compatible replacement for Redis (`redis-py`/`kombu`) with clean community governance. |
| **Redis 7.2 (RS Cluster) / 7.4+ (RSALv2/SSPLv1)** | **PROHIBITED (EOL / Source-Available)** | EOL / RSALv2 / SSPLv1 | Redis Software cluster 7.2 reached EOL Feb 2026; source-available `RSALv2`/`SSPLv1` terms remain blocked. *(Redis 8's AGPLv3 option is license-acceptable in-house, but Valkey remains standard.)* |
| **Existing Corporate S3-Compatible Object Storage + `boto3`** | **Approved (Standard)** | Corporate License / Apache-2.0 (`boto3`) | Already fully licensed in-house (`ASM-04`). Used for Celery PDF delivery/caching, frozen `.accdb`/`.mdb` cold archives, and remediation snapshots (replaces Cloudera Ozone S3 and archived MinIO CE). |
| **MinIO Community Edition / Cloudera Ozone S3** | **PROHIBITED / Retired** | AGPLv3 (archived) / N/A | MinIO CE is maintenance-only/archived; Cloudera Ozone S3 is unnecessary given existing Corporate S3. |
| **WeasyPrint 70.x + Typst (`typst-py`)** | **Approved (Standard)** | BSD-3-Clause / Apache-2.0 | Pin WeasyPrint ≥70.0 (Sept 2026+) to include CVE-2026-55073, CVE-2026-49452, CVE-2025-68616 fixes and lock down custom URL fetchers against SSRF. |
| **`pypdf` + `pypdfium2`** | **Approved (Default PDF QA)** | BSD-3-Clause / Apache-2.0 | Lightweight pure-wheel PDF text/image assertion stack for CI. |
| **`Poppler` / `Ghostscript` / `PyMuPDF`** | **Allowed (Optional Fallback)** | GPL / AGPL | License-acceptable for in-house PDF QA or specialized rendering when needed; `pypdf` + `pypdfium2` remain lightweight defaults. |
| **`msaccess-vcs-addin` v5.1** | **Approved (Primary Extraction — Windows Runner)** | Free OSS *(verify repo LICENSE before prod)* | Deterministic Access object export, inventory, and test harness on isolated Windows build runners. |
| **`mdbtools`** | **Allowed (Optional Linux CLI)** | GPL / LGPL | License-acceptable in-house for ad-hoc Linux inspection, but not primary extraction due to weaker ACE/VBA/form fidelity compared to `msaccess-vcs-addin`. |
| **Appsmith CE / Budibase / ToolJet / NocoDB / Directus** | **Not Adopted (Architectural / Paywall / Source-Available)** | GPL / AGPL / Source-Available / SSO Paywall | NocoDB & Directus use source-available licenses; Appsmith CE paywalls enterprise SSO/RBAC/audit; Budibase (GPLv3) and ToolJet (AGPLv3) are license-acceptable in-house but rejected architecturally in favor of FastAPI + HTMX + Tabulator (zero low-code runtime sprawl, 8-monolith consolidation, AI-verifiable Python code). |
| **Grafana / Loki** | **Approved (In-House Observability)** | AGPLv3 | Approved under `DQ-05` in-house copyleft relaxation for internal SRE observability dashboards and log aggregation. |

## 3. Credential Scrubbing & AI Prompt Security Policy

Legacy MS Access databases frequently embed plaintext database passwords and network credentials:
- Linked tables created with `dbAttachSavePWD` persist plaintext `UID=` and `PWD=` strings inside `tbldefs/*.json` (`Connect` property).
- `msaccess-vcs-addin` intentionally exports connection secrets to a local `.env` file in the export directory.
- VBA modules may contain hardcoded SMTP/SQL/ODBC passwords.

### Mandatory Controls

1. **Automated Pre-Commit Scrubber:** Immediately after `msaccess-vcs-addin` export on the Windows runner—and **before** pushing to Git or exposing `legacy_export/` to any AI coding agent—run `scripts/scrub_legacy_secrets.py`:
   - Delete any `.env` files inside `legacy_export/`.
   - Redact all `PWD=...`, `Password=...`, `UID=...`, and bearer/API token patterns across `tbldefs/*.json`, `modules/*.bas`, `forms/*.bas`, and `queries/*.json`, replacing values with `<REDACTED_SECRET>`.
2. **Blocking CI Gate:** Pre-commit hooks and CI reject any commit or repository history containing `.env` files or unredacted connection credentials.
3. **AI Workspace Isolation:** AI coding agents must operate only on scrubbed repositories inside the enterprise-approved AI environment (`DQ-06`). Production credentials are injected solely at runtime via enterprise secret management (Vault/KMS) and environment variables outside Git.

## 4. Application Security Baseline

- **Authentication:** Corporate OIDC SSO via **Nginx + Authlib (BSD-3-Clause)** with server-side sessions in **Valkey** supporting immediate session revocation.
- **Database Transport:** Mandatory TLS (`require_secure_transport = ON`) on all OceanBase ODP/tenant service accounts (`AREA-01`).
- **SSRF Protection on PDF Rendering:** WeasyPrint custom `url_fetcher` must restrict asset loading strictly to approved local static bundle paths (or signed internal Corporate S3 assets if explicitly whitelisted); block all arbitrary `http://`/`https://`/`file://` fetches.
- **No Ad-Hoc SQL or End-User DB Accounts (`ASM-05`):** End users never hold direct OceanBase read or write credentials (DBeaver CE / OceanBase ODC are restricted strictly to IT DBAs/SREs). All reads, Tabulator data-grid edits, Excel download/upload round-trips, and IT-authored reports flow through governed FastAPI workflows (`SPEC-04`, `SPEC-05`) or ticketed Ops remediation (`OPS-02`).
