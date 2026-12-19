#!/usr/bin/env bash
set -euo pipefail

if [[ $# -lt 1 ]]; then
  echo "Usage: $0 <database_name> [domain] [oceanbase-tenant] [owner] [archetype] [tier]"
  echo "Example: $0 invoice_tracker finance ob_tenant_01 jsmith 3 tier_2_operational"
  exit 1
fi

RAW_DB_NAME="$1"
# Normalize database slug to lowercase snake_case matching SLUG_RE
DB_SLUG="$(echo "${RAW_DB_NAME}" | tr '[:upper:]' '[:lower:]' | sed -E 's/[^a-z0-9]+/_/g; s/^_+//; s/_+$//')"
DOMAIN="${2:-general_services}"
OCEANBASE_TENANT="${3:-ob_tenant_01}"
OWNER="${4:-tbd_owner}"
ARCHETYPE="${5:-3}"
TIER="${6:-tier_2_operational}"

if [[ -z "${DB_SLUG}" ]]; then
  echo "Error: Invalid database_name '${RAW_DB_NAME}'" >&2
  exit 1
fi

SOURCE_PATH="${BASH_SOURCE[0]}"
while [[ -L "${SOURCE_PATH}" ]]; do
  LINK_DIR="$(cd "$(dirname "${SOURCE_PATH}")" && pwd)"
  SOURCE_PATH="$(readlink "${SOURCE_PATH}")"
  [[ "${SOURCE_PATH}" != /* ]] && SOURCE_PATH="${LINK_DIR}/${SOURCE_PATH}"
done
BASE_ROOT="$(cd "$(dirname "${SOURCE_PATH}")" && pwd)"
DOCS_ROOT="${BASE_ROOT}/access-migration-docs"
SCRIPT_DIR="${DOCS_ROOT}/scripts"
DB_DIR="${BASE_ROOT}/${DB_SLUG}"

if [[ ! -f "${SCRIPT_DIR}/new_migrated_app.py" ]]; then
  echo "Error: Central documentation repo scripts not found at: ${SCRIPT_DIR}" >&2
  exit 1
fi

if [[ -e "${DB_DIR}" ]]; then
  echo "Error: Database project directory already exists: ${DB_DIR}" >&2
  exit 1
fi

echo "Initializing per-database project: ${DB_DIR}"
mkdir -p "${DB_DIR}/.agents" "${DB_DIR}/legacy_exports" "${DB_DIR}/data_csv" "${DB_DIR}/app" "${DB_DIR}/tests"

# 1. Antigravity plugin reference + universal cross-agent skills symlink (.agents/skills for Antigravity, OpenCode & DeepSeek Harness)
DOCS_BASENAME="$(basename "${DOCS_ROOT}")"
cat > "${DB_DIR}/.agents/plugins.json" <<EOF
{
  "entries": [
    {
      "path": "../${DOCS_BASENAME}/.agents/plugins"
    }
  ]
}
EOF
ln -s "../../${DOCS_BASENAME}/.agents/plugins/access-migration-factory/skills" "${DB_DIR}/.agents/skills"

# 2. Symlinks to central docs/, scripts/, ui_shell/, and FACTORY_AGENTS.md (1 level up: ../access-migration-docs/...)
ln -s "../${DOCS_BASENAME}/docs" "${DB_DIR}/docs-ref"
ln -s "../${DOCS_BASENAME}/scripts" "${DB_DIR}/scripts-ref"
ln -s "../${DOCS_BASENAME}/ui_shell" "${DB_DIR}/ui-shell-ref"
ln -s "../${DOCS_BASENAME}/AGENTS.md" "${DB_DIR}/FACTORY_AGENTS.md"
ln -s "scripts-ref/load_access_data.py" "${DB_DIR}/load_access_data.py"

# 2b. OpenCode project configuration (loads central AGENTS.md + protects legacy_exports/ and .env)
cat > "${DB_DIR}/opencode.json" <<EOF
{
  "\$schema": "https://opencode.ai/config.json",
  "instructions": [
    "AGENTS.md",
    "FACTORY_AGENTS.md"
  ],
  "permission": {
    "edit": {
      "*": "allow",
      "legacy_exports/**": "deny",
      ".env": "deny",
      ".env.*": "deny",
      "**/.env": "deny",
      "**/.env.*": "deny"
    }
  }
}
EOF

# 3. Per-DB .gitignore blocking secrets, .env files, and raw Access binaries
cat > "${DB_DIR}/.gitignore" <<'EOF'
# Mandatory secret & credential protection (CI Gate #1 / GOV-003)
.env
.env.*
**/.env
**/.env.*

# Never commit raw MS Access binaries; store scrubbed msaccess-vcs-addin text exports under legacy_exports/
*.accdb
*.mdb
*.accde
*.mde
*.mdw
*.ldb
*.laccdb

# Staging CSV data exports (never commit raw business table data to Git)
data_csv/*.csv
data_csv/*.json

# Local msaccess-vcs-addin export logs (contain workstation-specific file paths)
legacy_exports/logs/*.log

# Python / OS / IDE artifacts
__pycache__/
*.pyc
.pytest_cache/
.mypy_cache/
.ruff_cache/
.venv/
venv/
dist/
build/
*.egg-info/
.DS_Store
EOF

# 4. Thin installable pyproject.toml so this DB module can run standalone OR merge into a domain/tier deployment (TOOL-03 Sec. 2a)
cat > "${DB_DIR}/pyproject.toml" <<EOF
[build-system]
requires = ["setuptools>=68.0"]
build-backend = "setuptools.build_meta"

[project]
name = "access-mig-${DB_SLUG}"
version = "0.1.0"
description = "Reimplemented MS Access database module: ${DB_SLUG} (${DOMAIN})"
requires-python = ">=3.11"
dependencies = [
  "fastapi",
  "pydantic>=2.0",
  "sqlalchemy>=2.0",
  "oracledb",
  "jinja2",
  "openpyxl",
  "boto3",
]

[tool.setuptools.packages.find]
where = ["."]
include = ["app*"]

[[tool.mypy.overrides]]
module = ["weasyprint", "weasyprint.*", "openpyxl", "openpyxl.*"]
ignore_missing_imports = true
EOF

# 5. Per-DB AGENTS.md (harness-agnostic: works identically in Antigravity, OpenCode & DeepSeek Harness)
cat > "${DB_DIR}/AGENTS.md" <<EOF
# Database Migration Project: ${DB_SLUG}

This repository is the self-contained re-implementation workspace for the **\`${DB_SLUG}\`** MS Access database in the **MS Access Migration Factory**.
All normative governance, architecture, ADRs, component specs, and stage \`SKILL.md\` playbooks live in the central documentation project:

- **Central Rules Symlink:** \`FACTORY_AGENTS.md\` → \`../${DOCS_BASENAME}/AGENTS.md\` *(auto-injected in Antigravity via \`.agents/plugins.json\` and OpenCode via \`opencode.json\`; in DeepSeek Harness \`dsh\` or other harnesses, read \`FACTORY_AGENTS.md\` at session start before executing any stage)*
- **In-Workspace Docs, Scripts & UI Shell Symlinks:** \`docs-ref/\` (maps to central \`docs/\`), \`scripts-ref/\` (maps to central \`scripts/\`), and \`ui-shell-ref/\` (shared \`ui_shell/base.html\`, \`macros.html\`, \`factory-theme.css\`, \`factory-print.css\`, \`factory-shell.js\` per \`SPEC-07\`)
- **Auto-Discovered Stage Skills:** \`.agents/skills/\` (Antigravity, OpenCode, DeepSeek Harness) & \`.agents/plugins.json\` (Antigravity)

## Database Scope

| Field | Value |
| :--- | :--- |
| **Database Slug** | \`${DB_SLUG}\` |
| **Domain & Mount Path** | \`${DOMAIN}\` (\`/apps/${DOMAIN}/${DB_SLUG}/\`) |
| **Target OceanBase Tenant** | \`${OCEANBASE_TENANT}\` (Oracle Mode via ODP \`:2883\`; Oracle 23ai Free Docker \`FREEPDB1\` in Months 1–3) |
| **Target Schema** | \`ACCESS_$(echo "${DB_SLUG}" | tr '[:lower:]' '[:upper:]')\` |
| **Legacy Export Directory** | \`legacy_exports/\` (scrubbed \`msaccess-vcs-addin\` v5.1 output for \`${DB_SLUG}\`) |

## Non-Negotiable Working Rules

1. **Read-Only \`legacy_exports/\` & Zero Secrets:** Scrub raw exports with \`python3 scripts-ref/scrub_legacy_secrets.py --scrub\` before placing files in \`legacy_exports/\`. Never edit committed exports or commit \`.env\` / plaintext credentials.
2. **OSI-Approved OSS & Strictly IT-Implemented Model (\`ASM-01\`–\`ASM-06\`):** No proprietary/source-available packages, no raw SQL writes or end-user ad-hoc query/design tools (\`user_saved_views\`), no Tableau/Superset/Trino/Cloudera/MySQL/MinIO. Retain Tabulator grids, MS Access-style Navigation Pane, and controlled \`openpyxl\` Excel download/upload.
3. **Deployment-Neutral Module Contract (\`TOOL-03\` Sec. 2a):** Keep all application code inside \`app/domains/${DOMAIN}/${DB_SLUG}/\` exporting an \`APIRouter\` only, so this DB can run standalone or merge cleanly into a domain/tier container later.
4. **Never Duplicate Central Docs:** Read specs/ADRs via \`docs-ref/\` (translating \`docs/...\` references to \`docs-ref/...\`). Skip historical baseline docs (\`Enterprise_MS_Access_Migration_Architecture.md\`, \`ms_access_migration_documentation_plan.md\`) during Stages 2–5.
5. **Deterministic Compiler First & Never Edit \`*_gen.py\`:** After Stage 2 scrubbing, run \`python3 scripts-ref/regenerate_app.py\` first to generate \`APP_IR.json\`, \`SCHEMA_MAPPING.json\`, \`*_gen.py\`, \`ui_shell/\` templates, \`UI_MACRO_NOTES.md\`, \`app/main.py\`, and \`alembic.ini\`. Never hand-edit \`*_gen.py\`—place all custom/AI logic below \`# === CUSTOM_EXTENSIONS ===\` in facade/service files and put exclusions/renames in \`ir_overrides.json\`.
6. **Golden Template First & CI Gates:** In Stage 4c, stop after reviewing the Navigation Pane + simplest form & table grid. Run \`./scripts-ref/run_ci_gates.sh .\` before completing any stage.
7. **Continuous Pipeline Improvement & Upstream Root-Cause Rule (\`GOV-001\` / \`FIND-052\`):** Whenever a user reports missing MS Access behavior or you find any defect/parity gap, **diagnose upstream before patching locally**: check (a) whether \`legacy_exports/\` already has unused \`msaccess-vcs-addin\` data (\`TOOL-01\` Sec. 5) and (b) whether \`scripts-ref/\`, \`ui-shell-ref/\`, or central docs have a bug or gap. If reusable across future migrations, **ask the user for permission to fix it in \`../${DOCS_BASENAME}\`**, regenerate via \`regenerate_app.py\`, and log the finding in \`../${DOCS_BASENAME}/docs/06-operations-and-templates/03-findings-and-errata-log.md\` (\`OPS-03\`).
EOF

ln -sf "AGENTS.md" "${DB_DIR}/CLAUDE.md"
ln -sf "AGENTS.md" "${DB_DIR}/GEMINI.md"

# 6. Legacy exports README explaining the per-DB msaccess-vcs-addin structure
cat > "${DB_DIR}/legacy_exports/README.md" <<EOF
# Legacy MS Access Export for \`${DB_SLUG}\` (\`msaccess-vcs-addin\` v5.1)

Place the scrubbed \`msaccess-vcs-addin\` v5.1 output for **\`${DB_SLUG}\`** directly in this directory:

\`\`\`text
legacy_exports/
├── vcs-index.idx
├── vbe-references.json
├── tbldefs/
├── queries/
├── forms/
├── reports/
├── macros/
└── modules/
\`\`\`

## Mandatory Rules (\`GOV-003\` & \`SKILL-02\`)

1. **Scrub Secrets First:** Run \`python3 scripts-ref/scrub_legacy_secrets.py --scrub <raw_export_dir> --out legacy_exports/\` before committing or letting AI agents read files here.
2. **Read-Only Reference:** Once scrubbed and committed, treat all files in \`legacy_exports/\` as strictly read-only source evidence.
3. **No Raw Binaries:** Never commit \`.accdb\`, \`.mdb\`, \`.accde\`, \`.mde\`, or \`.mdw\` binaries to Git (enforced by \`.gitignore\`).
EOF

# 7. Automatically scaffold app/domains/<domain>/<db_slug>/ sub-package
python3 "${SCRIPT_DIR}/new_migrated_app.py" \
  --project-root "${DB_DIR}" \
  --domain "${DOMAIN}" \
  --slug "${DB_SLUG}" \
  --tenant "${OCEANBASE_TENANT}" \
  --archetype "${ARCHETYPE}" \
  --tier "${TIER}" \
  --owner "${OWNER}"

touch "${DB_DIR}/tests/.gitkeep"
cat > "${DB_DIR}/data_csv/README.md" <<EOF
# Legacy Table CSV Staging Directory (\`data_csv/\`)

Place exported MS Access local table \`<LegacyTable>.csv\` files here (from \`AccessMigrationDataExporter.accda\` or \`scripts-ref/windows/export_access_data.ps1\`), then run from the project root:

\`\`\`bash
.venv/bin/python load_access_data.py --truncate --verify
\`\`\`

\`load_access_data.py\` automatically reads \`./data_csv/\` and \`./app/domains/${DOMAIN}/${DB_SLUG}/SCHEMA_MAPPING.json\`.
All \`*.csv\` and \`*.json\` files in this directory are gitignored so raw business data is never committed.
EOF

# 8. Initialize standalone Git repository for this database
git -C "${DB_DIR}" init -q -b main
git -C "${DB_DIR}" add .
git -C "${DB_DIR}" commit -q -m "Initialize per-DB migration project ${DB_SLUG} linked to access-migration-docs"

echo "Per-database project initialized successfully at: ${DB_DIR}"
echo "  - Antigravity plugin: ${DB_DIR}/.agents/plugins.json"
echo "  - Cross-agent skills: ${DB_DIR}/.agents/skills -> ../${DOCS_BASENAME}/.agents/plugins/access-migration-factory/skills"
echo "  - OpenCode config:    ${DB_DIR}/opencode.json"
echo "  - Central rules link: ${DB_DIR}/FACTORY_AGENTS.md -> ../${DOCS_BASENAME}/AGENTS.md"
echo "  - Central docs link:  ${DB_DIR}/docs-ref -> ../${DOCS_BASENAME}/docs"
echo "  - Central scripts:    ${DB_DIR}/scripts-ref -> ../${DOCS_BASENAME}/scripts"
echo "  - Shared UI shell:    ${DB_DIR}/ui-shell-ref -> ../${DOCS_BASENAME}/ui_shell"
echo "  - Legacy export dir:  ${DB_DIR}/legacy_exports/"
echo "  - Re-implementation:  ${DB_DIR}/app/domains/${DOMAIN}/${DB_SLUG}/"
