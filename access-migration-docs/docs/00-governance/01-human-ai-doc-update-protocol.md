---
doc_id: GOV-001
tier: 1
status: Proposed
owner: Lead Architect
supersedes: []
depends_on:
  - docs/00-governance/00-doc-index-and-ripple-map.md
ai_load_trigger: On-demand (when logging field findings or proposing documentation updates)
ci_gate: scripts/validate_doc_frontmatter.py
---

# Human + AI Documentation Update Protocol

This protocol governs how human engineers and AI coding agents maintain, version, and promote documentation across the 200+ MS Access database rollout without introducing architectural drift or context bloat.

## 1. Core Governance Principles

1. **Progressive Disclosure:** Keep root `AGENTS.md` strictly ≤120 lines. Deep rules live in Category `03` (`docs/03-component-specs/`) and execution steps in Category `05` (`docs/05-stage-playbooks/`). Tool-specific entrypoints (`CLAUDE.md`) must be symlinks to `AGENTS.md`, never copies.
2. **Prose for Judgment, Scripts for Mechanics:** Every mechanically verifiable rule (license allowlist, secret scrubbing, `ADR-06-4` Tableau policy, SQL `EXPLAIN`, PDF checks) must have a backing CI command referenced in YAML frontmatter `ci_gate` and `docs/04-factory-tooling/04-ci-cd-and-verification-gates.md`.
3. **Immutable Accepted ADRs:** Once an ADR in `docs/02-adrs/` is marked `status: Accepted`, **never overwrite its historical rationale**. Instead:
   - For minor clarifications that do not alter the decision: append a dated `## Addendum (YYYY-MM-DD)` section.
   - For reversals or replacements (e.g., replacing Redis with Valkey or MySQL+Trino+Cloudera with OceanBase HTAP): author a new ADR setting `supersedes: [OLD-ADR-ID]`, update the old ADR frontmatter to `status: Superseded`, and add a link banner at the top of the old ADR pointing to the new one.
4. **User-Approved Upstream Fixes & Continuous Pipeline Improvement (`FIND-052`):** Whenever a user reports missing original MS Access functionality or an agent discovers a defect/fidelity gap during Stages 2–5, the agent **must diagnose upstream first**: check (a) whether `legacy_exports/` already contains unused `msaccess-vcs-addin` metadata/files (`TOOL-01` Sec. 5), and (b) whether the deterministic scripts (`scripts/*.py`), shared `ui_shell/`, or central docs/playbooks contain a bug or missing capability. AI agents **must not silently mutate** central scripts or Tier 1–3 docs without explicit user approval; instead, explain the root cause, **ask the user for permission to fix it in the central repo** (then regenerate the workspace and log the finding in `docs/06-operations-and-templates/03-findings-and-errata-log.md`), or—if declined or strictly app-specific—keep the fix local and append an `Open` entry to `OPS-03`.
5. **Implementation-Agnostic Normative Docs:** All Tier 1–3 specifications, ADRs, tooling docs, and Tier 4 stage playbooks (`SKILL.md`) **must contain only generic, reusable instructions** that apply cleanly across different database implementations. Never embed app-specific table/column names, form control names, function names, or hardcoded DOM element IDs in normative rules; record concrete per-database incidents strictly in `docs/06-operations-and-templates/03-findings-and-errata-log.md` (`OPS-03`) and promote only the generalized contract.

## 2. Standard YAML Frontmatter Contract

Every Markdown file in this repository **must** start with valid YAML frontmatter conforming to the following schema:

```yaml
---
doc_id: AREA-06                      # Unique immutable ID (see GOV-000 registry)
tier: 2                              # 1 | 2 | 3 | 4
status: Proposed                     # Proposed | Accepted | Superseded | Deprecated
owner: Data Platform Lead            # Single accountable role
supersedes: []                       # List of superseded doc_ids (empty if none)
depends_on:                          # Relative repo paths of upstream dependencies
  - docs/01-architecture/04-oceanbase-htap-reporting-and-isolation.md
ai_load_trigger: Stage 3, Stage 4a   # When AI agents should load this file
ci_gate: scripts/export_manifests.py --validate-only  # Command or "none"
---
```

### Status Lifecycle Rules

- **`Proposed`**: Drafted and open for stakeholder review or awaiting resolution of open discovery questions in `GOV-002`.
- **`Accepted`**: Approved by the document `owner` and required Tier approvers via Git PR; authoritative for production waves.
- **`Superseded`**: Replaced by a newer document referenced in `supersedes`; retained permanently so AI agents understand why deprecated technologies (e.g., Superset, DuckDB, Redis 7.4+, Trino/Cloudera) are forbidden.
- **`Deprecated`**: Retired without direct replacement (e.g., retired migration track).

## 3. Continuous Pipeline Improvement & Field Findings -> Spec Promotion Workflow

```text
User reports missing Access feature OR AI Agent / Engineer discovers defect in Wave N
        │
        ▼
Root-Cause Triage (MANDATORY before patching locally)
  1. Check legacy_exports/: Is useful msaccess-vcs-addin data unused? (TOOL-01 Sec. 5)
  2. Check deterministic pipeline: Bug/gap in scripts/*.py, ui_shell/, or docs?
        │
        ├── Strictly app-specific quirk ──► Implement locally below `# === CUSTOM_EXTENSIONS ===`
        │                                   (record in app's MIGRATION_PLAN.md / FORM_CONTROL_PARITY.md)
        │
        └── Reusable pipeline / factory gap
                │
                ▼
        Ask User for Permission to Fix in Central Repo (`access-migration-docs`)
                │
                ├── User approves ──► Fix scripts/*.py / ui_shell/ / Tier 1–4 docs in central repo
                │                     + Regenerate app via `regenerate_app.py` & add regression tests
                │                     + Log entry in OPS-03 as `Promoted`
                │
                └── Deferred / PR-only ──► Append entry to OPS-03 (`Status: Open`) for Weekly Factory Triage
                                           + Temporary local workaround if needed
```

## 4. PR Approval Gates by Tier

| Tier Modified | Mandatory Reviewers | Automated Pre-Merge Checks |
| :--- | :--- | :--- |
| **Tier 1** (`AGENTS.md`, `00-governance/`) | Lead Architect + (InfoSec Lead or Program Lead) | Frontmatter lint, `AGENTS.md` line count ≤120, symlink check (`CLAUDE.md -> AGENTS.md`), ripple-map audit |
| **Tier 2** (`01-architecture/`, `02-adrs/`) | Document `owner` + Lead Architect + affected domain lead | Frontmatter lint, ADR immutability check (no silent edits to `Accepted` ADRs), ripple-map audit |
| **Tier 3** (`03-component-specs/`, `04-factory-tooling/`) | Document `owner` + QA/Tooling Lead | Frontmatter lint, linked CI gate scripts pass against test fixtures |
| **Tier 4** (`05-stage-playbooks/`, `06-operations-and-templates/`) | Delivery Squad Lead or SRE/Support Lead | Frontmatter lint, skill referenced paths exist |

## 5. Top-Down Rollout & Adjustment Sequence

1. **Pass 1 — Lock Tier 1 & Tier 2 Drafts:** Author `AGENTS.md`, `00-governance/`, `01-architecture/`, and `02-adrs/` with unresolved infrastructure assumptions explicitly flagged as `status: Proposed`.
2. **Pass 2 — Stakeholder Review & ADR Acceptance:** Resolve the six open discovery questions in `docs/00-governance/02-program-charter-and-triage.md` with SRE, Data Platform, InfoSec, and Legal, then promote `AREA-01`–`AREA-11` to `status: Accepted`.
3. **Pass 3 — Lock Tier 3 Contracts:** Validate all Tier 3 component specs and tooling/CI gate scripts against the accepted ADRs.
4. **Pass 4 — Pilot App #1 Validation of Tier 4 Playbooks:** Execute `stage-2` through `stage-5` playbooks end-to-end on Pilot App #1, log every friction point in `03-findings-and-errata-log.md`, and refine Tier 3/4 docs before Wave 2 ramp-up.
