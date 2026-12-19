---
doc_id: GOV-000
tier: 1
status: Proposed
owner: Lead Architect
supersedes: []
depends_on:
  - AGENTS.md
ai_load_trigger: On-demand (documentation maintenance & governance audits)
ci_gate: scripts/validate_doc_frontmatter.py
---

# Master Documentation Index & Ripple-Effect Map

This document is the authoritative registry of all documentation assets in the **MS Access Migration Factory**. It defines document hierarchy, ownership, AI progressive-disclosure triggers, and the cross-document ripple-effect matrix used during PR reviews.

## 1. Document Tiers & Ownership Roles

| Tier | Purpose | Mutability Policy | Primary Approvers |
| :--- | :--- | :--- | :--- |
| **Tier 1** (`AGENTS.md`, `00-governance/`) | Program control plane, global AI constraints, triage & OSS/security policies | PR-gated; requires Lead Architect + InfoSec/Program Lead sign-off | Lead Architect, Program Lead, InfoSec Lead |
| **Tier 2** (`01-architecture/`, `02-adrs/`) | Target system blueprint ("what") and immutable MADR decisions ("why") | `01-architecture` updated via PR; `Accepted` ADRs in `02-adrs` are **immutable** (supersede only) | Lead Architect, Data Platform Lead, App Platform Lead, SRE/DBA Lead |
| **Tier 3** (`03-component-specs/`, `04-factory-tooling/`) | Canonical MS Access translation contracts, schemas, and CI gate specs | Updated via PR promoted from `03-findings-and-errata-log.md` or ADR changes | App Platform Lead, Data Platform Lead, QA/Tooling Lead |
| **Tier 4** (`05-stage-playbooks/`, `06-operations-and-templates/`) | Invokable AI stage `SKILL.md` playbooks, SRE runbooks, errata log, and app templates | Playbooks/runbooks updated via PR; `03-findings-and-errata-log.md` is append-only | Delivery Squad Leads, SRE/DBA Lead, Support Lead |

## 2. Master Document Registry

| Doc ID | Path | Tier | Status | Owner | AI Load Trigger |
| :--- | :--- | :---: | :--- | :--- | :--- |
| `AGENTS-001` | `AGENTS.md` (symlinked as `CLAUDE.md`) | 1 | Proposed | Lead Architect | Always (session start) |
| `GOV-000` | `docs/00-governance/00-doc-index-and-ripple-map.md` | 1 | Proposed | Lead Architect | Doc maintenance & audits |
| `GOV-001` | `docs/00-governance/01-human-ai-doc-update-protocol.md` | 1 | Proposed | Lead Architect | Logging errata / proposing doc PRs |
| `GOV-002` | `docs/00-governance/02-program-charter-and-triage.md` | 1 | Proposed | Program Lead | Stage 2, wave planning |
| `GOV-003` | `docs/00-governance/03-oss-license-and-security-policy.md` | 1 | Proposed | InfoSec Lead | Dependency checks, Stage 2, CI |
| `GOV-004` | `docs/00-governance/04-program-assumptions-register.md` | 1 | Proposed | Lead Architect | Always (program assumptions & invalidation triggers) |
| `DOC-PLAN-001` | `docs/00-governance/ms_access_migration_documentation_plan.md` | 1 | Proposed | Lead Architect | Documentation planning & governance |
| `ARCH-00` | `docs/01-architecture/Enterprise_MS_Access_Migration_Architecture.md` | 2 | Proposed | Lead Architect | Master architecture narrative & ARB review |
| `ARCH-01` | `docs/01-architecture/01-reference-architecture.md` | 2 | Proposed | Lead Architect | Onboarding, ARB review |
| `ARCH-02` | `docs/01-architecture/02-tech-stack-and-version-matrix.md` | 2 | Proposed | Lead Architect | Package selection, Docker/CI |
| `ARCH-03` | `docs/01-architecture/03-hosting-topology-and-oceanbase-scale.md` | 2 | Proposed | SRE / DBA Lead | Stage 3, infra provisioning |
| `ARCH-04` | `docs/01-architecture/04-oceanbase-htap-reporting-and-isolation.md` | 2 | Proposed | Data Platform Lead | Stage 3, Stage 4a, Stage 4d |
| `ARCH-05` | `docs/01-architecture/05-security-identity-and-audit.md` | 2 | Proposed | InfoSec Lead | Stage 4b, Stage 4c, Stage 5 |
| `ADR-0000` | `docs/02-adrs/0000-adr-template-and-index.md` | 2 | Proposed | Lead Architect | Authoring / reviewing ADRs |
| `AREA-01` | `docs/02-adrs/AREA-01-identity-and-db-accounts.md` | 2 | Proposed | InfoSec Lead | Stage 3, Stage 4b, Stage 5 |
| `AREA-02` | `docs/02-adrs/AREA-02-nginx-and-domain-monoliths.md` | 2 | Proposed | App Platform Lead | Stage 3, Stage 4c, Nginx config |
| `AREA-03` | `docs/02-adrs/AREA-03-oceanbase-oracle-mode-and-shared-pooling.md` | 2 | Proposed | SRE / DBA Lead | Stage 3, Stage 4a |
| `AREA-04` | `docs/02-adrs/AREA-04-oceanbase-htap-isolation-and-dblinks.md` | 2 | Proposed | Data Platform Lead | Stage 3, Stage 4a |
| `AREA-05` | `docs/02-adrs/AREA-05-valkey-and-celery-workers.md` | 2 | Proposed | App Platform Lead | Stage 4b, Stage 4d, SRE |
| `AREA-06` | `docs/02-adrs/AREA-06-it-authored-reporting-and-rls-policy.md` | 2 | Proposed | App Platform Lead | Stage 2, Stage 3, Stage 4d |
| `AREA-07` | `docs/02-adrs/AREA-07-dual-pdf-weasyprint-and-typst.md` | 2 | Proposed | App Platform Lead | Stage 4d |
| `AREA-08` | `docs/02-adrs/AREA-08-factory-cli-and-manifests.md` | 2 | Proposed | Lead Architect | Stage 2, Stage 3, Stage 5 |
| `AREA-10` | `docs/02-adrs/AREA-10-direct-vcs-extraction-pipeline.md` | 2 | Proposed | QA / Tooling Lead | Stage 2, Archetype 4 |
| `AREA-11` | `docs/02-adrs/AREA-11-ui-fastapi-htmx-tabulator.md` | 2 | Proposed | App Platform Lead | Stage 4c |
| `SPEC-01` | `docs/03-component-specs/01-tables-types-collations-and-etl.md` | 3 | Proposed | SRE / DBA Lead | Stage 2, Stage 3 |
| `SPEC-03` | `docs/03-component-specs/03-queries-and-sql-dialect-rules.md` | 3 | Proposed | Data Platform Lead | Stage 4a |
| `SPEC-04` | `docs/03-component-specs/04-forms-datasheets-and-bulk-edits.md` | 3 | Proposed | App Platform Lead | Stage 4c |
| `SPEC-05` | `docs/03-component-specs/05-reports-weasyprint-typst-and-excel.md` | 3 | Proposed | App Platform Lead | Stage 4d |
| `SPEC-06` | `docs/03-component-specs/06-vba-macros-and-com-replacements.md` | 3 | Proposed | App Platform Lead | Stage 4b, Archetype 4 |
| `SPEC-07` | `docs/03-component-specs/07-ui-design-system-and-style-contract.md` | 3 | Proposed | App Platform Lead | Stage 4c, Stage 4d |
| `TOOL-01` | `docs/04-factory-tooling/01-extraction-and-secret-scrubbing.md` | 3 | Proposed | QA / Tooling Lead | Stage 2 |
| `TOOL-02` | `docs/04-factory-tooling/02-manifest-and-mapping-contracts.md` | 3 | Proposed | Lead Architect | Stage 2, Stage 3 |
| `TOOL-03` | `docs/04-factory-tooling/03-scaffolder-and-golden-template.md` | 3 | Proposed | App Platform Lead | Stage 3, Stage 4c |
| `TOOL-04` | `docs/04-factory-tooling/04-ci-cd-and-verification-gates.md` | 3 | Proposed | QA / Tooling Lead | Stages 2–5 |
| `TOOL-05` | `docs/04-factory-tooling/05-live-access-ui-parity-windows-mcp.md` | 3 | Proposed | QA / Tooling Lead | Stages 4c, 4d & 5 (live MS Access parity via `windows-mcp`) |
| `TOOL-06` | `docs/04-factory-tooling/06-windows-workstation-setup.md` | 3 | Proposed | QA / Tooling Lead | Windows workstation onboarding (bundled `.accda` add-ins, WSL2 mirrored networking & `windows-mcp`) |
| `SKILL-02` | `docs/05-stage-playbooks/stage-2-export-and-inventory/SKILL.md` | 4 | Proposed | QA / Tooling Lead | Stage 2 execution (entry stage) |
| `SKILL-03` | `docs/05-stage-playbooks/stage-3-schema-etl-and-rls/SKILL.md` | 4 | Proposed | SRE / DBA Lead | Stage 3 execution |
| `SKILL-04A` | `docs/05-stage-playbooks/stage-4a-queries-and-htap-routing/SKILL.md` | 4 | Proposed | Data Platform Lead | Stage 4a execution |
| `SKILL-04B` | `docs/05-stage-playbooks/stage-4b-vba-and-python-services/SKILL.md` | 4 | Proposed | App Platform Lead | Stage 4b execution |
| `SKILL-04C` | `docs/05-stage-playbooks/stage-4c-forms-and-datasheets/SKILL.md` | 4 | Proposed | App Platform Lead | Stage 4c execution |
| `SKILL-04D` | `docs/05-stage-playbooks/stage-4d-reports-pdf-and-exports/SKILL.md` | 4 | Proposed | App Platform Lead | Stage 4d execution |
| `SKILL-05` | `docs/05-stage-playbooks/stage-5-uat-cutover-and-archive/SKILL.md` | 4 | Proposed | Program Lead | Stage 5 execution |
| `SKILL-EX4` | `docs/05-stage-playbooks/exception-archetype-4/SKILL.md` | 4 | Proposed | Lead Architect | Archetype 4 remediation |
| `OPS-01` | `docs/06-operations-and-templates/01-sre-observability-and-dr-runbook.md` | 4 | Proposed | SRE / DBA Lead | Production ops & incident response |
| `OPS-02` | `docs/06-operations-and-templates/02-data-remediation-and-adoption-sop.md` | 4 | Proposed | Support Lead | Data remediation & user adoption |
| `OPS-03` | `docs/06-operations-and-templates/03-findings-and-errata-log.md` | 4 | Proposed | Lead Architect | Append-only field discovery log |
| `TMPL-01` | `docs/06-operations-and-templates/templates/MIGRATION_PLAN.template.md` | 4 | Proposed | Lead Architect | Instantiated in Stage 2 |
| `TMPL-02` | `docs/06-operations-and-templates/templates/SCHEMA_MAPPING.template.json` | 4 | Proposed | SRE / DBA Lead | Instantiated in Stage 3 |
| `TMPL-03` | `docs/06-operations-and-templates/templates/UI_MACRO_NOTES.template.md` | 4 | Proposed | App Platform Lead | Instantiated in Stage 4b/4c |
| `TMPL-04` | `docs/06-operations-and-templates/templates/CUTOVER_CHECKLIST.template.md` | 4 | Proposed | Program Lead | Instantiated in Stage 5 |

## 3. Cross-Document Ripple-Effect Matrix

Whenever a Tier 1 or Tier 2 document changes, the PR author (human or AI) **must audit and update** all downstream documents listed below in the same PR (or linked follow-up PRs before release):

| Upstream Change | Mandatory Downstream Sync Targets |
| :--- | :--- |
| `GOV-002` (Triage thresholds / wave rules) | `SKILL-02`, `TMPL-01`, `TMPL-04` |
| `GOV-003` (OSS license policy / secret rules) | `AGENTS-001`, `DOC-PLAN-001`, `ARCH-00`, `ARCH-02`, `TOOL-01`, `TOOL-04`, all `SKILL-*` |
| `GOV-004` (Program assumptions register) | `AGENTS-001`, `GOV-000`, `DOC-PLAN-001`, `ARCH-00`–`ARCH-04`, affected `AREA-*`, `SPEC-*`, `TOOL-*`, `SKILL-*` |
| `AREA-01` / `ARCH-05` (Identity, DB accounts, audit) | `SPEC-04`, `SPEC-06`, `TOOL-02`, `SKILL-03`, `SKILL-04B`, `SKILL-04C`, `OPS-02` |
| `AREA-02` (Nginx sub-path & 8 domain monoliths) | `ARCH-03`, `TOOL-03`, `SKILL-03`, `SKILL-04C`, `OPS-01` |
| `AREA-03` (OceanBase Oracle mode, Oracle Dev bridge, `python-oracledb`, ODP pooling) | `ARCH-02`, `SPEC-01`, `TOOL-03`, `TOOL-04`, `SKILL-03`, `OPS-01` |
| `AREA-04` / `ARCH-04` (OceanBase HTAP columnstore, `DBMS_RESOURCE_MANAGER`, `DBMS_RLS`, IT reporting) | `SPEC-03`, `TOOL-02`, `TOOL-04`, `SKILL-03`, `SKILL-04A`, `OPS-01` |
| `AREA-05` (Valkey / Celery queues) | `ARCH-02`, `ARCH-05`, `SPEC-05`, `SPEC-06`, `OPS-01` |
| `AREA-06` (IT-authored FastAPI reporting, RLS & zero end-user ad-hoc/design policy `ASM-05`) | `AGENTS-001`, `ARCH-04`, `SPEC-04`, `SPEC-05`, `TOOL-02`, `TOOL-04`, `SKILL-02`, `SKILL-04D`, `OPS-02` |
| `AREA-07` (WeasyPrint vs. Typst PDF split) | `ARCH-02`, `SPEC-05`, `TOOL-04`, `TOOL-05`, `SKILL-04D` |
| `AREA-08` (Scaffolder CLI & manifest schema) | `TOOL-02`, `TOOL-03`, `TOOL-04`, `SKILL-02`, `SKILL-03`, `SKILL-05`, `TMPL-01`, `TMPL-02` |
| `AREA-10` (`msaccess-vcs-addin` v5.1 extraction & scrubbing) | `TOOL-01`, `TOOL-06`, `SKILL-02`, `SKILL-EX4` |
| `AREA-11` (FastAPI + HTMX + Tabulator UI) | `ARCH-02`, `SPEC-04`, `SPEC-07`, `TOOL-03`, `TOOL-05`, `TOOL-06`, `SKILL-04C`, `TMPL-03` |
