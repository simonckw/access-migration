---
doc_id: DOC-PLAN-001
tier: 1
status: Proposed
owner: Lead Architect
supersedes: []
depends_on:
  - docs/00-governance/00-doc-index-and-ripple-map.md
ai_load_trigger: On-demand (documentation planning & governance)
ci_gate: scripts/validate_doc_frontmatter.py
---

# MS Access Migration Factory — Documentation Plan

This document defines the top-down documentation architecture for migrating **200+ Microsoft Access databases** to the target enterprise server-based architecture (**FastAPI + HTMX + Tabulator, OceanBase Enterprise HTAP in Oracle Mode [Oracle Database 23ai Free Docker during Months 1–3], Valkey, Celery, WeasyPrint/Typst/`openpyxl`, and Existing Corporate S3 Object Storage** under a strictly **IT-implemented requirements model** per `GOV-004` `ASM-01`–`ASM-05`—with zero Enterprise Tableau, zero end-user ad-hoc SQL, and zero end-user design tools).

It is designed for **dual consumption**:
1. **Human reviewers** (Architects, DBAs, SREs, InfoSec, Business Owners) reviewing design decisions and governance gates.
2. **AI coding agents** executing repeatable, deterministic reimplementation tasks across migration waves without context bloat or rule drift.

---

## 1. Governing Principles for Dual Human / AI Maintenance

1. **Progressive Disclosure (Load Only What the Task Needs):**
   * Keep the root `AGENTS.md` concise (~100 lines / ~350–500 words) acting strictly as a table of contents, hard-constraint list, file-path map, and test-command index.
   * Symlink tool-specific entrypoints (e.g., `CLAUDE.md -> AGENTS.md`) rather than duplicating rules.
   * Place deep component translation rules in Category `03` and step-by-step stage workflows in Category `05` so AI agents load them only when executing that specific task.
2. **Machine-Readable YAML Frontmatter on Every Doc:**
   * Every Markdown file begins with standardized metadata (`doc_id`, `tier`, `status`, `owner`, `supersedes`, `depends_on`, `ai_load_trigger`, `ci_gate`) so humans can audit governance state and AI agents can trace upstream/downstream ripple effects deterministically.
3. **Immutable Decisions, Mutable Playbooks (Anti-Drift Rule):**
   * **Accepted ADRs (Category `02`) are never silently overwritten.** New findings create a superseding ADR or dated addendum via PR so AI agents see *why* deprecated choices (e.g., Apache Superset, DuckDB, Redis 7.2) are prohibited.
   * **Field findings flow through a staging ledger** (`docs/06-operations-and-templates/03-findings-and-errata-log.md`) before a human-reviewed PR promotes them into Category `03` specs or Category `05` playbooks.
4. **Prose for Judgment, Scripts for Mechanics:**
   * Mechanically checkable rules (OSI-approved OSS license compliance gates, manifest schemas, SQL formatting, OceanBase HTAP & Unified Portal policies) are enforced by CI scripts and referenced by command in Markdown rather than relying on prose alone.

### Standard YAML Frontmatter Template

```yaml
---
doc_id: AREA-06
tier: 2
status: Proposed # Proposed | Accepted | Superseded | Deprecated
owner: Data Platform Lead
supersedes: []
depends_on:
  - 01-architecture/04-oceanbase-htap-reporting-and-isolation.md
ai_load_trigger: Stage 3, Stage 4a, Stage 4d
ci_gate: scripts/export_manifests.py --validate-only
---
```

---

## 2. Top-Down Repository Layout

```text
access-migration-factory/
├── AGENTS.md                                      # Tier 1: Lean AI entry-point & routing map
├── CLAUDE.md -> AGENTS.md                         # Symlink (single source of truth)
│
├── docs/
│   ├── 00-governance/                             # TIER 1: Program Control Plane
│   │   ├── 00-doc-index-and-ripple-map.md
│   │   ├── 01-human-ai-doc-update-protocol.md
│   │   ├── 02-program-charter-and-triage.md
│   │   ├── 03-oss-license-and-security-policy.md
│   │   ├── 04-program-assumptions-register.md
│   │   └── ms_access_migration_documentation_plan.md
│   │
│   ├── 01-architecture/                           # TIER 2: Target System Design
│   │   ├── Enterprise_MS_Access_Migration_Architecture.md
│   │   ├── 01-reference-architecture.md
│   │   ├── 02-tech-stack-and-version-matrix.md
│   │   ├── 03-hosting-topology-and-oceanbase-scale.md
│   │   ├── 04-oceanbase-htap-reporting-and-isolation.md
│   │   └── 05-security-identity-and-audit.md
│   │
│   ├── 02-adrs/                                   # TIER 2: Structured MADR Decisions
│   │   ├── 0000-adr-template-and-index.md
│   │   ├── AREA-01-identity-and-db-accounts.md
│   │   ├── AREA-02-nginx-and-domain-monoliths.md
│   │   ├── AREA-03-oceanbase-oracle-mode-and-shared-pooling.md
│   │   ├── AREA-04-oceanbase-htap-isolation-and-dblinks.md
│   │   ├── AREA-05-valkey-and-celery-workers.md
│   │   ├── AREA-06-it-authored-reporting-and-rls-policy.md
│   │   ├── AREA-07-dual-pdf-weasyprint-and-typst.md
│   │   ├── AREA-08-factory-cli-and-manifests.md
│   │   ├── AREA-10-direct-vcs-extraction-pipeline.md
│   │   └── AREA-11-ui-fastapi-htmx-tabulator.md
│   │
│   ├── 03-component-specs/                        # TIER 3: MS Access Translation Rules
│   │   ├── 01-tables-types-collations-and-etl.md
│   │   ├── 03-queries-and-sql-dialect-rules.md
│   │   ├── 04-forms-datasheets-and-bulk-edits.md
│   │   ├── 05-reports-weasyprint-typst-and-excel.md
│   │   └── 06-vba-macros-and-com-replacements.md
│   │
│   ├── 04-factory-tooling/                        # TIER 3: Automation & CI Contracts
│   │   ├── 01-extraction-and-secret-scrubbing.md
│   │   ├── 02-manifest-and-mapping-contracts.md
│   │   ├── 03-scaffolder-and-golden-template.md
│   │   └── 04-ci-cd-and-verification-gates.md
│   │
│   ├── 05-stage-playbooks/                        # TIER 4: Stage & Task AI Skills
│   │   ├── stage-2-export-and-inventory/SKILL.md
│   │   ├── stage-3-schema-etl-and-rls/SKILL.md
│   │   ├── stage-4a-queries-and-htap-routing/SKILL.md
│   │   ├── stage-4b-vba-and-python-services/SKILL.md
│   │   ├── stage-4c-forms-and-datasheets/SKILL.md
│   │   ├── stage-4d-reports-pdf-and-exports/SKILL.md
│   │   ├── stage-5-uat-cutover-and-archive/SKILL.md
│   │   └── exception-archetype-4/SKILL.md
│   │
│   └── 06-operations-and-templates/               # TIER 4: SRE, Feedback & App Scaffolds
│       ├── 01-sre-observability-and-dr-runbook.md
│       ├── 02-data-remediation-and-adoption-sop.md
│       ├── 03-findings-and-errata-log.md
│       └── templates/
│           ├── MIGRATION_PLAN.template.md
│           ├── SCHEMA_MAPPING.template.json
│           ├── UI_MACRO_NOTES.template.md
│           └── CUTOVER_CHECKLIST.template.md
```

---

## 3. Category-by-Category Top-Down Plan

### Tier 1 — Control Plane & Governance (`AGENTS.md` & `docs/00-governance/`)
*Defines invariants, ownership, portfolio triage rules, and how humans and AI collaborate on editing the documentation itself.*

| File | Primary Reader / AI Trigger | Core Scope & Contents | Downstream Impact When Adjusted |
| :--- | :--- | :--- | :--- |
| `AGENTS.md` | Always loaded by AI at session start (~100 lines) | Non-negotiable prohibitions (read-only `legacy_export/`, OSI-approved OSS licenses only for in-house use—no source-available/proprietary tools, no `.env` commits, no raw SQL writes), exact directory map, task-to-doc routing table, and required test commands. | Changes global AI behavior across every migration squad. |
| `00-doc-index-and-ripple-map.md` | Human reviewers & AI doc-maintenance tasks | Master hierarchy table, file ownership (Architect, Data Eng, App Lead, InfoSec, SRE), and dependency matrix showing which Tier 3/4 files must be synced when a Tier 2 ADR changes. | Governs cross-document consistency checks. |
| `01-human-ai-doc-update-protocol.md` | Human + AI when logging findings or proposing edits | YAML frontmatter schema, MADR immutability/superseding workflow, PR approval gates, and the staging process from `03-findings-and-errata-log.md` into official specs. | Controls how safely the documentation evolves over the 200+ DB rollout. |
| `02-program-charter-and-triage.md` | Program Lead, Business Owners, Stage 2 AI | Portfolio scope (200+ DBs), Archetypes 0–4 definitions and scoring thresholds, wave prioritization rules, and open architectural discovery questions register. | Adjusts wave sequencing and triage cutoffs in `stage-2`. |
| `03-oss-license-and-security-policy.md` | Legal/InfoSec + AI dependency checks | In-house OSS license policy (OSI-approved permissive and copyleft—`MIT`, `Apache-2.0`, `BSD`, `0BSD`, `GPL`, `LGPL`, `AGPL`, `MPL-2.0`, `EPL-2.0`—allowed for internal use; blocks source-available/proprietary/paywalled/archived tools), secret redaction rules, and `pip-licenses` enforcement. | Directly constrains `02-tech-stack`, `04-ci-cd`, and every coding skill. |
| `04-program-assumptions-register.md` | Lead Architect & all squads | Central living register (`GOV-004`) of all architectural and scope assumptions (`ASM-01` no Access BLOB/Attachments, `ASM-02` in-house copyleft, `ASM-03` direct Windows extraction, `ASM-04` OceanBase Enterprise HTAP + existing Corporate S3) and their invalidation triggers. | Governs scope boundaries across all tiers. |
| `ms_access_migration_documentation_plan.md` | Lead Architect & documentation maintainers | Master top-down documentation plan (`DOC-PLAN-001`), repo layout, tier ownership, and Pass 1–4 authoring sequence. | Governs documentation structure and additions. |

---

### Tier 2 — Target Architecture & Structured ADRs (`docs/01-architecture/` & `docs/02-adrs/`)
*Separates the **current "what" blueprint** (`01-architecture/`) from the **historical "why" decisions** (`02-adrs/`).*

#### Category 01: Target System Architecture (`docs/01-architecture/`)

| File | Primary Reader / AI Trigger | Core Scope & Contents | Downstream Impact When Adjusted |
| :--- | :--- | :--- | :--- |
| `Enterprise_MS_Access_Migration_Architecture.md` | Humans (Exec/ARB review) & Lead Architect | Master end-to-end enterprise architecture narrative (`ARCH-00`), capacity model, 2026 tech/license audit, component translation blueprint, and full works cited. | Authoritative narrative companion to `01-architecture/` and `02-adrs/`. |
| `01-reference-architecture.md` | Humans (Exec/ARB review) + AI onboarding | Unified target architecture (Unified App Portal, FastAPI Domain Monoliths, Valkey + Celery, OceanBase Enterprise HTAP Rowstore/Columnstore, Existing Corporate S3) and strict OLTP write vs. IT-authored reporting read isolation (`ASM-04`, `ASM-05`). | Top-level architectural baseline for all downstream docs. |
| `02-tech-stack-and-version-matrix.md` | Platform Eng + AI package selection | Pinned component BOM with versions and licenses (OceanBase Enterprise v4.3/v4.4 Oracle Mode + Oracle Dev DB for Months 1–3, `python-oracledb` Thin Mode, FastAPI/HTMX/Tabulator, Valkey 8.1/9.x, WeasyPrint 70.x + Typst, Corporate S3 + `boto3`, `msaccess-vcs-addin` v5.1, `sqlglot`, `tree-sitter-vba`). | Updates `pyproject.toml`, Dockerfiles, and Tier 3 component specs. |
| `03-hosting-topology-and-oceanbase-scale.md` | SRE, DBAs + Stage 3 AI | 8 Domain-Grouped Modular FastAPI Monoliths (`/apps/<domain>/<slug>/`), 3–4 OceanBase Oracle-mode tenants behind ODP (`2883`) (Oracle PDBs in Months 1–3 dev), shared SQLAlchemy `Engine`/`QueuePool` + `schema_translate_map` + PID fork guard, tenant MemStore/compaction/Resource Pool sizing, and Archetype 1 `tenant_id` consolidation rules. | Updates scaffolder templates (`04-factory-tooling`) and `stage-3`. |
| `04-oceanbase-htap-reporting-and-isolation.md` | Data Eng, App Platform + Stage 3/4a/4d AI | OceanBase HTAP Columnstore & Read-Only Replica routing via ODP (`SVC_FASTAPI_RO`), `DBMS_RESOURCE_MANAGER` (`BI_OLAP`) CPU/IOPS isolation, Materialized Views, `CREATE DATABASE LINK` / OMS sync for external DBMS, and FastAPI RBAC + `DBMS_RLS` (VPD) views for strictly IT-authored reporting (`ASM-05`). | Updates `AREA-06`, `export_manifests.py`, and Stages 3/4a/4d. |
| `05-security-identity-and-audit.md` | InfoSec + Stage 4b/4c AI | Nginx + Authlib OIDC SSO, Valkey shared-session lifecycle, 3 OceanBase tenant service accounts (`SVC_FASTAPI_RW`, `SVC_MIGRATION_DDL`, `SVC_FASTAPI_RO`), HTTP `409 Conflict` optimistic locking (`VERSION`), CSRF, OceanBase Tenant Audit, and `AUDIT_FIELD_LOG` schema. | Updates auth middleware, form templates, and service contracts. |

#### Category 02: Structured ADRs (`docs/02-adrs/`)
Every ADR uses **Structured MADR** (YAML frontmatter, 1-sentence Y-statement summary, Context, Considered Options, Decision Outcome, Consequences, Automated Confirmation/CI Gate, and Review Trigger):

| ADR File | Decision Captured |
| :--- | :--- |
| `0000-adr-template-and-index.md` | Copy-ready Structured MADR template + live status index (`Proposed` / `Accepted` / `Superseded`). |
| `AREA-01-identity-and-db-accounts.md` | 3 OceanBase tenant service accounts (`SVC_FASTAPI_RW`, `SVC_MIGRATION_DDL`, `SVC_FASTAPI_RO`), zero end-user DB accounts (`ASM-05`), mandatory TLS, and Valkey session revocation. |
| `AREA-02-nginx-and-domain-monoliths.md` | Sub-path routing `/apps/<domain>/<slug>/` to 8 domain FastAPI monoliths vs. 200 standalone containers; removal of `/superset/` iframe rules. |
| `AREA-03-oceanbase-oracle-mode-and-shared-pooling.md` | OceanBase Enterprise v4.3/v4.4 (Oracle Mode, with Oracle Database dev bridge in Months 1–3), `python-oracledb` Thin Mode, one shared SQLAlchemy `QueuePool` per PDB/tenant via ODP (`2883`), `VARCHAR2(N CHAR)` + `'' IS NULL` hygiene, and `GENERATED BY DEFAULT AS IDENTITY`. |
| `AREA-04-oceanbase-htap-isolation-and-dblinks.md` | OceanBase HTAP Oracle Mode (Columnstore + Read-Only Replicas + `DBMS_RESOURCE_MANAGER` + `DBMS_RLS` + `DBLink`/OMS) replacing Trino, Cloudera Iceberg, Apache Ranger, DuckDB, and Impala. |
| `AREA-05-valkey-and-celery-workers.md` | Valkey (BSD-3-Clause) replacing Redis 7.2/8.x for sessions, FastAPI caching, and Celery async queues (`superset_async` removed). |
| `AREA-06-it-authored-reporting-and-rls-policy.md` | Strictly IT-authored reporting inside FastAPI (`ASM-05`): eliminates Enterprise Tableau, Apache Superset, end-user SQL clients, and user view designers; routes analytical reports/crosstabs/Excel/PDFs over OceanBase `SVC_FASTAPI_RO` (`BI_OLAP`) with FastAPI RBAC + `DBMS_RLS` views. |
| `AREA-07-dual-pdf-weasyprint-and-typst.md` | Dual-track PDF generation: WeasyPrint 70.x (1–50 pg HTML/CSS) + Typst `typst-py` (100–500+ pg batch ledgers), rejecting headless Chromium runtime bloat. |
| `AREA-08-factory-cli-and-manifests.md` | Standardized CLI scaffolder (`new_migrated_app.py`), manifest schema (`reporting` & `security` policies), OceanBase SQL policy + Unified Portal catalog exporter (`export_manifests.py`), and Pilot App #1 SRE/InfoSec gate. |
| `AREA-10-direct-vcs-extraction-pipeline.md` | Isolated Windows extraction pipeline using `msaccess-vcs-addin` v5.1 headless export, automated credential scrubbing, and `.accde`/`.mdw` routing. |
| `AREA-11-ui-fastapi-htmx-tabulator.md` | IT-maintained FastAPI + Jinja2 + HTMX + Tabulator over Streamlit and OSS low-code platforms (avoiding Appsmith SSO paywalls, source-available NocoDB/Directus, and low-code runtime sprawl). |

---

### Tier 3 — Component Translation Specs & Factory Tooling (`docs/03-component-specs/` & `docs/04-factory-tooling/`)
*Detailed, canonical engineering contracts loaded on demand by AI coding agents and reviewed by subject-matter leads.*

#### Category 03: MS Access Component Reimplementation Specs (`docs/03-component-specs/`)

| File | AI Load Trigger | Core Translation Rules & Edge Cases Covered |
| :--- | :--- | :--- |
| `01-tables-types-collations-and-etl.md` | Loaded in Stages 2 & 3 | Access-to-MySQL type mappings (`AutoNumber` Increment vs. GUID, `DECIMAL(19,4)`, `Yes/No` `-1`->`1`, `Date/Time Extended` bounds, `NO PAD` `RTRIM()`), synthetic PKs, Multi-Value Field junction tables, Calculated columns, and Table Data Macros (`BeforeChange`/`AfterInsert`/`AfterUpdate`). *(Assumes no BLOB/Attachment/OLE columns per `ASM-01`.)* |
| `03-queries-and-sql-dialect-rules.md` | Loaded in Stage 4a | 4-lane query router (OLTP Rowstore SQLAlchemy, OceanBase `DBLink`/ref-view joins, OceanBase Columnstore/MV IT-authored FastAPI reports/crosstabs, Python Action Queries), `sqlglot` Oracle AST rules, and the 8 semantic traps (`TOP N` ties, `DateDiff` boundaries, `LIKE` -> `REGEXP_LIKE`, `First`/`Last`, `&` vs. `||`, `'' IS NULL`, `DELETE DISTINCTROW`, `TRANSFORM/PIVOT`, SQL-calling-VBA). |
| `04-forms-datasheets-and-bulk-edits.md` | Loaded in Stage 4c | Bound forms, Tabulator datasheets (remote paging, `headerFilter`, `bottomCalc`, Saved Filter Views), HTMX master-detail subforms, cascading selects, modals, `409 Conflict` optimistic locking, plus the 3 governed bulk-edit workflows (Tabulator Bulk Update, `openpyxl` Excel round-trip, ticketed remediation). |
| `05-reports-weasyprint-typst-and-excel.md` | Loaded in Stage 4d | Engine selection rules (FastAPI HTML/Tabulator reports & Excel `openpyxl` exports vs. WeasyPrint 1–50p PDF vs. Typst 100–500+p ledgers), compute-in-Python (`report_service.py`) mandate, CSS `@page` and Typst feature mappings (`KeepTogether`, `ForceNewPage`, `CanGrow`/`CanShrink`, `HideDuplicates`, `RunningSum`, Page X of Y), and `pypdf`/`pypdfium2` verification. |
| `06-vba-macros-and-com-replacements.md` | Loaded in Stage 4b | `tree-sitter-vba` CST chunking, UI decoupling (`UI_MACRO_NOTES.md`), banker's rounding (`ROUND_HALF_EVEN` vs. MySQL `ROUND_HALF_UP`), eager `IIf`/`Choose`/`Switch`, `ByRef`/`Option Base 1`/1-based strings, DAO/ADODB set-based refactoring, `DLookup`/`DSum` helpers, and COM replacements (Graph API/SMTP, `openpyxl`, FastAPI HTTP download/export, Win32). |

#### Category 04: Factory Tooling, Schemas & CI Gates (`docs/04-factory-tooling/`)

| File | AI Load Trigger | Core Scope & Contents |
| :--- | :--- | :--- |
| `01-extraction-and-secret-scrubbing.md` | Loaded in Stage 2 | Windows `msaccess-vcs-addin` v5.1 PowerShell runner (`HoldShift`, `ACCESS_NO_AUTOEXEC`, `Error Trapping=2`, COM cleanup/watchdog), optional `msaccess-vcs-mcp` tool usage, and mandatory `.env`/`dbAttachSavePWD` secret scrubbing. |
| `02-manifest-and-mapping-contracts.md` | Loaded in Stages 2 & 3 | Field-by-field specs for `migration_manifest.schema.json` v2.0, `SCHEMA_MAPPING.json`, `db_platform_registry`, OceanBase `DBMS_RLS` SQL export, and `portal_catalog.json`. |
| `03-scaffolder-and-golden-template.md` | Loaded in Stages 3 & 4c | Usage of `scripts/new_migrated_app.py`, standardized sub-package file layout, and the mandatory Golden Template human-approval workflow before scaling across forms/reports. |
| `04-ci-cd-and-verification-gates.md` | Loaded across Stages 2–5 | Exact commands and pass/fail thresholds for all 5 blocking CI gates: secret scan, `export_manifests.py --validate-only` (OceanBase Oracle mode + retired-stack guard), `pip-licenses` OSS compliance check, live Oracle Free Docker / OceanBase Oracle Mode `EXPLAIN PLAN` + `parity_check.py`, and `pytest`/`TestClient`/`pypdf`/`pypdfium2`/`ruff`/`mypy`. |

---

### Tier 4 — Stage Playbooks (AI Skills), Operations & Per-App Templates (`docs/05-stage-playbooks/` & `docs/06-operations-and-templates/`)
*Operationalizes the architecture into repeatable, invokable Agent Skills (`SKILL.md`) with deterministic pre-steps, human checkpoints, and exit gates.*

#### Category 05: Stage & Task Execution Playbooks (`docs/05-stage-playbooks/`)

| Playbook / Skill File | Required Upstream Docs Loaded | Deterministic Pre-Step & Exit Gate |
| :--- | :--- | :--- |
| `stage-2-export-and-inventory/SKILL.md` | `00/02-program-charter`, `04/01-extraction`, `04/02-manifests`, `03/01-tables` | Entry stage: runs Windows `msaccess-vcs-addin` v5.1 + secret scrub + `analyze_access_export.py` -> AI classifies Archetype 0–4 and generates `MIGRATION_PLAN.md` & `migration_manifest.json` -> passes Gate #2 and pauses for human sign-off. |
| `stage-3-schema-etl-and-rls/SKILL.md` | `01/03-oceanbase-scale`, `03/01-tables`, `04/03-scaffolder` | Runs `new_migrated_app.py`, generates SQLAlchemy 2.0/Alembic DDL & ETL (`python-oracledb` -> Oracle Dev / OceanBase Oracle Mode), passes `parity_check.py`, and deploys `DBMS_RLS` + masking view & Resource Group policies. |
| `stage-4a-queries-and-htap-routing/SKILL.md` | `03/03-queries`, `01/04-oceanbase-htap` | Runs `transpile_access_sql.py` -> AI routes & translates OLTP/Columnstore/analytical/action queries in OceanBase -> passes live `EXPLAIN` and `tests/test_queries.py`. |
| `stage-4b-vba-and-python-services/SKILL.md` | `03/06-vba-macros`, `01/05-security-audit` | Chunks `.bas`/`.cls` with `tree-sitter-vba` -> AI builds pure Python services, Action Queries, and `UI_MACRO_NOTES.md` -> passes `pytest` (including rounding edge cases), `ruff`, and `mypy`. |
| `stage-4c-forms-and-datasheets/SKILL.md` | `03/04-forms-datasheets`, `04/03-golden-template` | Implements the single simplest form first and **stops for Golden Template review**, then migrates remaining forms, subforms, Tabulator datasheets, and Excel round-trips -> passes `TestClient` tests. |
| `stage-4d-reports-pdf-and-exports/SKILL.md` | `03/05-reports`, `02/AREA-06`, `02/AREA-07` | Builds IT-authored FastAPI operational report views, Excel (`openpyxl`) exports, and WeasyPrint/Typst PDF reports over OceanBase `SVC_FASTAPI_RO` -> passes `pypdf`/`pypdfium2` assertions and generates sample PDFs for visual sign-off. |
| `stage-5-uat-cutover-and-archive/SKILL.md` | `04/04-ci-cd`, `06/02-remediation-adoption` | Executes shadow parity run, SRE/InfoSec promotion gate (`ADR-08-1`), read-only lock on legacy `.accdb`, and archival. |
| `exception-archetype-4/SKILL.md` | `02/AREA-10`, `03/06-vba-macros` | Playbook for Archetype 4 outliers: `.accde`/`.mde` source recovery or black-box behavioral spec, `.mdw` workgroup extraction, Access 97 upgrade hops, and desktop peripheral/COM strangler patterns. |

#### Category 06: Operations, Feedback Loop & Per-App Templates (`docs/06-operations-and-templates/`)

| File | Primary Reader / Usage | Core Scope & Contents |
| :--- | :--- | :--- |
| `01-sre-observability-and-dr-runbook.md` | SRE & DBAs | MySQL `Opened_tables` and `sys.schema_table_statistics` alerts, Read-Replica lag thresholds, Trino resource-group tuning, Iceberg compaction jobs, Valkey/Celery scaling, and backup/DR procedures. |
| `02-data-remediation-and-adoption-sop.md` | Support Eng & Business Owners | Ticketed one-off data remediation SOP (IT read-only verification -> approval -> transactional script -> `AUDIT_FIELD_LOG`), controlled Excel round-trip adoption, and user transition guides (IT-implemented requirements workflow per `ASM-05`). |
| `03-findings-and-errata-log.md` | Humans + AI (Append-Only Staging) | Chronological log of field discoveries (unexpected Access quirks, driver bugs, pushdown edge cases) with columns for `Finding ID`, `Discovered In DB`, `Proposed Doc Target`, and `PR Status`. |
| `templates/*.template.*` | Instantiated per migrated app by CLI | Clean templates for `MIGRATION_PLAN.md`, `SCHEMA_MAPPING.json`, `UI_MACRO_NOTES.md`, and `CUTOVER_CHECKLIST.md` copied into each app's directory. |

---

## 4. Recommended Top-Down Authoring & Adjustment Sequence

To minimize rework while environment details are still being finalized, author and lock the documentation strictly from the top down:

1. **Pass 1 — Lock Tier 1 & Tier 2 Drafts (`AGENTS.md`, `00-governance/`, `01-architecture/`, `02-adrs/`):**
   * Draft these first and mark unresolved infrastructure items (e.g., Cloudera CDW Trino vs. standalone Trino, MySQL 9.7 vs. 8.4 LTS cloud ceiling, Kerberos Constrained Delegation status) explicitly as `status: Proposed` in YAML frontmatter.
2. **Pass 2 — Review & Adjust High-Level Decisions:**
   * Resolve open infrastructure and policy questions with SRE, Data Platform, and InfoSec, then promote `AREA-01`–`AREA-11` to `status: Accepted`.
3. **Pass 3 — Lock Tier 3 (`03-component-specs/` & `04-factory-tooling/`):**
   * Generate detailed translation rules and tooling/CI contracts strictly aligned to the accepted Tier 2 ADRs.
4. **Pass 4 — Lock Tier 4 (`05-stage-playbooks/` & `06-operations-and-templates/`):**
   * Write the invokable stage `SKILL.md` playbooks and test them end-to-end on **Pilot App #1**, capturing any field friction in `03-findings-and-errata-log.md` to refine the playbooks before Wave 2.