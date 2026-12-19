#!/usr/bin/env bash
# Unified runner for the 5 Blocking Factory CI Gates (TOOL-04 / AGENTS.md).
# Usage: ./scripts-ref/run_ci_gates.sh [batch-root]
set -euo pipefail

BATCH_ROOT="${1:-$(pwd)}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "=== CI Gate #1: Secret & Credential Scan ==="
python3 "${SCRIPT_DIR}/scrub_legacy_secrets.py" --check "${BATCH_ROOT}"

echo "=== CI Gate #2: Manifest, OceanBase Oracle Mode & ASM-05 Policy Gate ==="
python3 "${SCRIPT_DIR}/export_manifests.py" --root "${BATCH_ROOT}" --validate-only

echo "=== CI Gate #3: OSI-Approved OSS License & Retired-Stack Gate ==="
if command -v pip-licenses >/dev/null 2>&1; then
  pip-licenses --fail-on="SSPL;RSAL;BSL;Elastic;Proprietary;UNKNOWN"
else
  echo "  [WARN] pip-licenses not installed in active environment; skipping Python package scan."
fi

# Block archived MinIO, deprecated cx_Oracle, and retired MySQL/Trino/Superset/Tableau packages (oracledb + boto3 + openpyxl allowed per ASM-04/ASM-05)
for depfile in "${BATCH_ROOT}"/pyproject.toml "${BATCH_ROOT}"/requirements*.txt; do
  if [[ -f "${depfile}" ]]; then
    if grep -Eiq '\b(minio|trino|apache-superset|tableauserverclient|cx_oracle|pymysql)\b' "${depfile}"; then
      echo "CI GATE #3 FAILED: retired/deprecated dependency detected in ${depfile} (ASM-04/ASM-05)." >&2
      exit 1
    fi
  fi
done

echo "=== CI Gate #4 & #5: Tests, Lint & Static Typing ==="
if command -v pytest >/dev/null 2>&1 && [[ -d "${BATCH_ROOT}/tests" || -d "${BATCH_ROOT}/app" ]]; then
  pytest "${BATCH_ROOT}" || [[ $? -eq 5 ]]
else
  echo "  [INFO] pytest not installed or no tests collected yet."
fi

if command -v ruff >/dev/null 2>&1 && [[ -d "${BATCH_ROOT}/app" ]]; then
  ruff check "${BATCH_ROOT}/app"
fi

if command -v mypy >/dev/null 2>&1 && [[ -d "${BATCH_ROOT}/app" ]]; then
  mypy "${BATCH_ROOT}/app"
fi

echo "ALL APPLICABLE CI GATES PASSED for ${BATCH_ROOT}."
