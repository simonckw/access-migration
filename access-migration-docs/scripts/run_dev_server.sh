#!/usr/bin/env bash
# Standardized local dev server launcher for any per-DB MS Access Migration Factory project (ASM-04 / ASM-06).
#
# Usage (from ~/access-migration/<database_name>/):
#   ./scripts-ref/run_dev_server.sh
#   ./scripts-ref/run_dev_server.sh --port 8001
#   ./scripts-ref/run_dev_server.sh --no-setup --no-migrate
set -euo pipefail

PROJECT_ROOT="$(pwd)"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

HOST="${DEV_SERVER_HOST:-0.0.0.0}"
PORT="${DEV_SERVER_PORT:-8000}"
ORACLE_PORT="${ORACLE_PORT:-1521}"
VALKEY_PORT="${VALKEY_PORT:-6379}"
PDB_NAME="${ORACLE_PDB_NAME:-FREEPDB1}"
APP_USER_PWD="${ORACLE_APP_USER_PWD:-DevUser123}"

RUN_SETUP=true
RUN_MIGRATE=true
RELOAD=true

while [[ $# -gt 0 ]]; do
  case "$1" in
    --host)
      HOST="$2"
      shift 2
      ;;
    --port)
      PORT="$2"
      shift 2
      ;;
    --no-setup)
      RUN_SETUP=false
      shift
      ;;
    --no-migrate)
      RUN_MIGRATE=false
      shift
      ;;
    --no-reload)
      RELOAD=false
      shift
      ;;
    -h|--help)
      sed -n '2,9p' "$0"
      exit 0
      ;;
    *)
      echo "Unknown option: $1 (use --help)" >&2
      exit 1
      ;;
  esac
done

PYTHON_BIN="${PROJECT_ROOT}/.venv/bin/python"
UVICORN_BIN="${PROJECT_ROOT}/.venv/bin/uvicorn"
ALEMBIC_BIN="${PROJECT_ROOT}/.venv/bin/alembic"

if [[ ! -x "${PYTHON_BIN}" ]]; then
  PYTHON_BIN="$(command -v python3)"
fi
if [[ ! -x "${UVICORN_BIN}" ]]; then
  UVICORN_BIN="$(command -v uvicorn || true)"
fi
if [[ -z "${UVICORN_BIN}" ]]; then
  echo "Error: uvicorn not found in .venv/bin or PATH." >&2
  exit 1
fi

# 1. Auto-discover domain, slug, and schema from migration_manifest.json
MANIFEST_INFO="$("${PYTHON_BIN}" - "${PROJECT_ROOT}" <<'PY'
import json, sys
from pathlib import Path

root = Path(sys.argv[1])
manifests = [
    p for p in sorted(root.glob("app/domains/*/*/migration_manifest.json"))
]
if not manifests:
    print("general_services|app|ACCESS_APP")
    raise SystemExit(0)

m = json.loads(manifests[0].read_text(encoding="utf-8"))
app = m.get("app", {})
db = m.get("database", {})
print(f"{app.get('domain', 'general_services')}|{app.get('slug', 'app')}|{db.get('schema_name', 'ACCESS_APP')}")
PY
)"

IFS='|' read -r DOMAIN SLUG SCHEMA_NAME <<< "${MANIFEST_INFO}"

# 2. Ensure Oracle Free + Valkey + ACCESS_<DB_NAME> schema are running (idempotent)
if [[ "${RUN_SETUP}" == "true" ]]; then
  "${SCRIPT_DIR}/setup_dev_oracle.sh" --schema "${SCHEMA_NAME}"
fi

# 3. Apply Alembic migrations idempotently as schema owner (avoids ORA-41900 cross-schema identity issue)
if [[ "${RUN_MIGRATE}" == "true" && -f "${PROJECT_ROOT}/alembic.ini" && -x "${ALEMBIC_BIN}" ]]; then
  echo "Running Alembic migrations for ${SCHEMA_NAME}..."
  ALEMBIC_DATABASE_URL="oracle+oracledb://${SCHEMA_NAME}:${APP_USER_PWD}@127.0.0.1:${ORACLE_PORT}/?service_name=${PDB_NAME}" \
    "${ALEMBIC_BIN}" upgrade head
fi

# 4. Wire ASM-06 local dev env vars & print Windows/WSL2-friendly URLs
export APP_ENV="dev"
export AUTH_MODE="dev_bypass"
export DATABASE_URL="${DATABASE_URL:-oracle+oracledb://SVC_FASTAPI_RW:${APP_USER_PWD}@127.0.0.1:${ORACLE_PORT}/?service_name=${PDB_NAME}}"
export DATABASE_RO_URL="${DATABASE_RO_URL:-oracle+oracledb://SVC_FASTAPI_RO:${APP_USER_PWD}@127.0.0.1:${ORACLE_PORT}/?service_name=${PDB_NAME}}"
export VALKEY_URL="${VALKEY_URL:-redis://127.0.0.1:${VALKEY_PORT}/0}"

WSL_IP="$(hostname -I 2>/dev/null | awk '{print $1}' || true)"

echo ""
echo "========================================================================"
echo "Starting FastAPI Dev Server for ${SLUG} (${DOMAIN})"
echo "========================================================================"
echo "  Auth Mode:      APP_ENV=${APP_ENV} / AUTH_MODE=${AUTH_MODE} (ASM-06)"
echo "  Oracle Schema:  ${SCHEMA_NAME} @ 127.0.0.1:${ORACLE_PORT}/${PDB_NAME}"
echo "  Valkey:         ${VALKEY_URL}"
echo "  Local URL:      http://localhost:${PORT}/apps/${DOMAIN}/${SLUG}/"
if [[ -n "${WSL_IP}" ]]; then
  echo "  WSL2 Direct IP: http://${WSL_IP}:${PORT}/apps/${DOMAIN}/${SLUG}/"
fi
echo "========================================================================"
echo ""

UVICORN_ARGS=("app.main:app" "--host" "${HOST}" "--port" "${PORT}")
if [[ "${RELOAD}" == "true" ]]; then
  UVICORN_ARGS+=("--reload")
fi

exec "${UVICORN_BIN}" "${UVICORN_ARGS[@]}"
