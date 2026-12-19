---
doc_id: ADR-0000
tier: 2
status: Proposed
owner: Lead Architect
supersedes: []
depends_on:
  - docs/00-governance/01-human-ai-doc-update-protocol.md
ai_load_trigger: On-demand (authoring or reviewing ADRs)
ci_gate: scripts/validate_doc_frontmatter.py
---

# Architecture Decision Records — Index & Structured MADR Template

All architectural decisions for the MS Access Migration Factory follow **Structured MADR** format. Once promoted to `status: Accepted`, ADRs are **immutable**—subsequent changes must either append a dated addendum or create a superseding ADR (`GOV-001`).

## 1. Live ADR Status Index

| ADR ID | Title | Status | Owner | Key CI Gate / Confirmation |
| :--- | :--- | :--- | :--- | :--- |
| `AREA-01` | [Identity, Valkey Sessions & Three Oracle / OceanBase Service Accounts](AREA-01-identity-and-db-accounts.md) | Proposed | InfoSec Lead | `pytest tests/test_auth_and_audit.py` |
| `AREA-02` | [Nginx Sub-Path Routing, Unified App Portal Shell & Domain Monoliths](AREA-02-nginx-and-domain-monoliths.md) | Proposed | App Platform Lead | Nginx config lint + routing tests |
| `AREA-03` | [OceanBase Enterprise (Oracle Mode), Oracle Dev Bridge & `python-oracledb` Pooling](AREA-03-oceanbase-oracle-mode-and-shared-pooling.md) | Proposed | SRE / DBA Lead | `pip-licenses` + `tests/test_db_pooling.py` |
| `AREA-04` | [OceanBase HTAP Oracle Mode Columnstore, `DBMS_RLS` & Resource Isolation](AREA-04-oceanbase-htap-isolation-and-dblinks.md) | Proposed | Data Platform Lead | OceanBase Resource Group & `EXPLAIN` check |
| `AREA-05` | [Valkey 8.1/9.x & Celery 5.x Workers (Replacing Redis 7.2/8.x)](AREA-05-valkey-and-celery-workers.md) | Proposed | App Platform Lead | Celery smoke test + license gate |
| `AREA-06` | [Strictly IT-Authored FastAPI Reporting, Zero End-User Ad-Hoc/Design & `DBMS_RLS` (`ASM-05`)](AREA-06-it-authored-reporting-and-rls-policy.md) | Proposed | App Platform Lead | `scripts/export_manifests.py --validate-only` |
| `AREA-07` | [Dual-Track Paginated PDF Rendering (WeasyPrint 70.x + Typst)](AREA-07-dual-pdf-weasyprint-and-typst.md) | Proposed | App Platform Lead | `pytest tests/test_reports_pdf.py` (`pypdf`/`pypdfium2`) |
| `AREA-08` | [Factory Scaffolder CLI, Manifests & Pilot Gate (`ADR-08-1`)](AREA-08-factory-cli-and-manifests.md) | Proposed | Lead Architect | `scripts/new_migrated_app.py` + `export_manifests.py` |
| `AREA-10` | [Access Extraction Pipeline (`msaccess-vcs-addin` v5.1) & Scrubbing](AREA-10-direct-vcs-extraction-pipeline.md) | Proposed | QA / Tooling Lead | `scripts/scrub_legacy_secrets.py --check` |
| `AREA-11` | [IT-Maintained FastAPI + Jinja2 + HTMX + Tabulator Web UI](AREA-11-ui-fastapi-htmx-tabulator.md) | Proposed | App Platform Lead | `pip-licenses` + `pytest tests/test_forms.py` |

---

## 2. Copy-Ready Structured MADR Template

```markdown
---
doc_id: AREA-XX
tier: 2
status: Proposed # Proposed | Accepted | Superseded | Deprecated
owner: <Role>
supersedes: []
depends_on:
  - docs/01-architecture/...
ai_load_trigger: <Stage X, Stage Y>
ci_gate: <exact command or "none">
---

# AREA-XX — <Decision Title>

## Y-Statement Summary

In the context of <system problem>, facing <key constraints/forces>, we decided for <chosen option> and neglected <rejected options>, to achieve <benefits>, accepting <trade-offs/downsides>.

## Context and Problem Statement

<Concise technical & business background.>

## Considered Options

1. **<Chosen Option>**
2. **<Alternative A>**
3. **<Alternative B>**

## Decision Outcome

Chosen option: **<Chosen Option>**, because <clear comparative rationale>.

### Concrete Technical Mandates

- <Specific configuration, naming convention, or engineering constraint.>

## Consequences

- **Positive:** <Measurable benefits>
- **Negative / Trade-offs:** <Risks and mitigations>

## Automated Confirmation & CI Gate

- **Verification Command / Check:** `<command>`
- **Failure Condition:** <What blocks merge or promotion>

## Review Trigger

Re-evaluate this ADR if <specific technology lifecycle, license, or scale threshold changes>.
```
