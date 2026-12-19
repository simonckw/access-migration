#!/usr/bin/env bash
# Stable, persistent, idempotent local Oracle AI Database Free (FREEPDB1) + Valkey dev environment
# for all MS Access Migration Factory projects (ASM-04 / ARCH-03 / AREA-01).
#
# Usage:
#   # Start (or reuse existing) persistent oracle-free + valkey-dev containers:
#   ./scripts/setup_dev_oracle.sh
#
#   # Also provision one or more app schemas (idempotent):
#   ./scripts/setup_dev_oracle.sh --schema ACCESS_ASSET_TRACKING --schema ACCESS_INVOICE_TRACKER
#
#   # Destroy and recreate oracle-free container + persistent volume from scratch:
#   ./scripts/setup_dev_oracle.sh --reset --schema ACCESS_ASSET_TRACKING
#
#   # Skip Valkey container:
#   ./scripts/setup_dev_oracle.sh --no-valkey
set -euo pipefail

CONTAINER_NAME="${ORACLE_CONTAINER_NAME:-oracle-free}"
VOLUME_NAME="${ORACLE_VOLUME_NAME:-oracle-free-data}"
ORACLE_IMAGE="${ORACLE_IMAGE:-gvenzl/oracle-free:slim-faststart}"
ORACLE_PORT="${ORACLE_PORT:-1521}"
ORACLE_ADMIN_PWD="${ORACLE_ADMIN_PWD:-DevAdmin123}"
APP_USER="${ORACLE_APP_USER:-DevUser}"
APP_USER_PWD="${ORACLE_APP_USER_PWD:-DevUser123}"
PDB_NAME="${ORACLE_PDB_NAME:-FREEPDB1}"
WAIT_TIMEOUT="${ORACLE_WAIT_TIMEOUT:-180}"

VALKEY_CONTAINER="${VALKEY_CONTAINER_NAME:-valkey-dev}"
VALKEY_IMAGE="${VALKEY_IMAGE:-valkey/valkey:8-alpine}"
VALKEY_PORT="${VALKEY_PORT:-6379}"

RESET=false
START_VALKEY=true
SCHEMAS=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --reset)
      RESET=true
      shift
      ;;
    --no-valkey)
      START_VALKEY=false
      shift
      ;;
    --schema)
      [[ $# -ge 2 ]] || { echo "Error: --schema requires a schema name (e.g. ACCESS_ASSET_TRACKING)" >&2; exit 1; }
      SCHEMAS+=("$(echo "$2" | tr '[:lower:]' '[:upper:]')")
      shift 2
      ;;
    -h|--help)
      sed -n '2,18p' "$0"
      exit 0
      ;;
    *)
      echo "Unknown option: $1 (use --help)" >&2
      exit 1
      ;;
  esac
done

if ! command -v docker >/dev/null 2>&1; then
  echo "Error: docker CLI not found in PATH." >&2
  exit 1
fi
if ! docker info >/dev/null 2>&1; then
  echo "Error: Docker daemon is not reachable. Start Docker Desktop / dockerd first." >&2
  exit 1
fi

APP_USER_UPPER="$(echo "${APP_USER}" | tr '[:lower:]' '[:upper:]')"

# 1. Optional Valkey container for sessions & Celery
if [[ "${START_VALKEY}" == "true" ]]; then
  if docker ps -a --format '{{.Names}}' | grep -qx "${VALKEY_CONTAINER}"; then
    if ! docker ps --format '{{.Names}}' | grep -qx "${VALKEY_CONTAINER}"; then
      echo "Starting existing Valkey container (${VALKEY_CONTAINER})..."
      docker start "${VALKEY_CONTAINER}" >/dev/null
    else
      echo "Valkey container (${VALKEY_CONTAINER}) already running on 127.0.0.1:${VALKEY_PORT}."
    fi
  else
    echo "Creating Valkey container (${VALKEY_CONTAINER}) on 127.0.0.1:${VALKEY_PORT}..."
    docker run -d \
      --name "${VALKEY_CONTAINER}" \
      --restart unless-stopped \
      -p "${VALKEY_PORT}:6379" \
      "${VALKEY_IMAGE}" >/dev/null
  fi
fi

# 2. Persistent Oracle Free container
if [[ "${RESET}" == "true" ]]; then
  echo "Reset requested: removing ${CONTAINER_NAME} and persistent volume ${VOLUME_NAME}..."
  docker rm -f "${CONTAINER_NAME}" >/dev/null 2>&1 || true
  docker volume rm -f "${VOLUME_NAME}" >/dev/null 2>&1 || true
fi

if ! docker volume ls --format '{{.Name}}' | grep -qx "${VOLUME_NAME}"; then
  echo "Creating persistent Docker volume: ${VOLUME_NAME}"
  docker volume create "${VOLUME_NAME}" >/dev/null
fi

if docker ps -a --format '{{.Names}}' | grep -qx "${CONTAINER_NAME}"; then
  if ! docker ps --format '{{.Names}}' | grep -qx "${CONTAINER_NAME}"; then
    echo "Starting existing Oracle container (${CONTAINER_NAME})..."
    docker start "${CONTAINER_NAME}" >/dev/null
  else
    echo "Oracle container (${CONTAINER_NAME}) already running on 127.0.0.1:${ORACLE_PORT}."
  fi
else
  echo "Creating stable Oracle container (${CONTAINER_NAME}) using ${ORACLE_IMAGE}..."
  docker run -d \
    --name "${CONTAINER_NAME}" \
    --restart unless-stopped \
    -p "${ORACLE_PORT}:1521" \
    -v "${VOLUME_NAME}:/opt/oracle/oradata" \
    -e "ORACLE_PASSWORD=${ORACLE_ADMIN_PWD}" \
    -e "APP_USER=${APP_USER}" \
    -e "APP_USER_PASSWORD=${APP_USER_PWD}" \
    "${ORACLE_IMAGE}" >/dev/null
fi

# 3. Wait until FREEPDB1 accepts SQL*Plus SYSDBA connections (match explicit marker, never digits in ORA- errors)
echo "Waiting for Oracle PDB ${PDB_NAME} on ${CONTAINER_NAME} to accept connections (timeout ${WAIT_TIMEOUT}s)..."
deadline=$((SECONDS + WAIT_TIMEOUT))
until docker exec "${CONTAINER_NAME}" bash -lc \
  "printf 'SET HEADING OFF FEEDBACK OFF\nSELECT '\''ORACLE_PDB_READY'\'' FROM DUAL;\nEXIT;\n' | sqlplus -s -L 'SYS/${ORACLE_ADMIN_PWD}@//localhost:1521/${PDB_NAME} AS SYSDBA' | grep -q 'ORACLE_PDB_READY'" \
  >/dev/null 2>&1; do
  if (( SECONDS >= deadline )); then
    echo "Error: Timed out waiting for ${PDB_NAME}. Last container logs:" >&2
    docker logs --tail 30 "${CONTAINER_NAME}" >&2
    exit 1
  fi
  sleep 2
done
echo "Oracle PDB ${PDB_NAME} is READY."

# 4. Idempotently ensure DevUser, AREA-01 dev service accounts, and any requested ACCESS_<SLUG> schemas have full dev grants
SQL_BOOTSTRAP="WHENEVER SQLERROR EXIT SQL.SQLCODE;
SET SERVEROUTPUT ON;
DECLARE
  PROCEDURE ensure_user(p_user VARCHAR2, p_pwd VARCHAR2) IS
  BEGIN
    EXECUTE IMMEDIATE 'CREATE USER ' || p_user || ' IDENTIFIED BY \"' || p_pwd || '\" DEFAULT TABLESPACE USERS TEMPORARY TABLESPACE TEMP QUOTA UNLIMITED ON USERS';
  EXCEPTION
    WHEN OTHERS THEN
      IF SQLCODE = -1920 THEN
        EXECUTE IMMEDIATE 'ALTER USER ' || p_user || ' IDENTIFIED BY \"' || p_pwd || '\" ACCOUNT UNLOCK QUOTA UNLIMITED ON USERS';
      ELSE
        RAISE;
      END IF;
  END;
BEGIN
  ensure_user('${APP_USER_UPPER}', '${APP_USER_PWD}');
  ensure_user('SVC_MIGRATION_DDL', '${APP_USER_PWD}');
  ensure_user('SVC_FASTAPI_RW', '${APP_USER_PWD}');
  ensure_user('SVC_FASTAPI_RO', '${APP_USER_PWD}');
"

for schema in "${SCHEMAS[@]}"; do
  if [[ ! "${schema}" =~ ^[A-Z][A-Z0-9_]{1,60}$ ]]; then
    echo "Error: invalid Oracle schema identifier '${schema}'" >&2
    exit 1
  fi
  SQL_BOOTSTRAP+="  ensure_user('${schema}', '${APP_USER_PWD}');
"
done

SQL_BOOTSTRAP+="END;
/
GRANT CREATE SESSION, CREATE TABLE, CREATE VIEW, CREATE SEQUENCE, CREATE PROCEDURE, CREATE TRIGGER,
      CREATE ANY TABLE, ALTER ANY TABLE, DROP ANY TABLE, CREATE ANY INDEX, DROP ANY INDEX,
      CREATE ANY VIEW, DROP ANY VIEW, CREATE ANY SEQUENCE, DROP ANY SEQUENCE,
      CREATE ANY PROCEDURE, CREATE ANY TRIGGER,
      SELECT ANY TABLE, INSERT ANY TABLE, UPDATE ANY TABLE, DELETE ANY TABLE, UNLIMITED TABLESPACE
  TO ${APP_USER_UPPER};
GRANT EXECUTE ON SYS.DBMS_RLS TO ${APP_USER_UPPER};

GRANT CREATE SESSION, CREATE TABLE, CREATE VIEW, CREATE SEQUENCE, CREATE PROCEDURE,
      CREATE ANY TABLE, ALTER ANY TABLE, DROP ANY TABLE, CREATE ANY INDEX, DROP ANY INDEX,
      CREATE ANY VIEW, DROP ANY VIEW, CREATE ANY SEQUENCE, DROP ANY SEQUENCE,
      SELECT ANY TABLE, INSERT ANY TABLE, UPDATE ANY TABLE, DELETE ANY TABLE, UNLIMITED TABLESPACE
  TO SVC_MIGRATION_DDL;
GRANT EXECUTE ON SYS.DBMS_RLS TO SVC_MIGRATION_DDL;

GRANT CREATE SESSION, SELECT ANY TABLE, INSERT ANY TABLE, UPDATE ANY TABLE, DELETE ANY TABLE TO SVC_FASTAPI_RW;
GRANT CREATE SESSION, SELECT ANY TABLE TO SVC_FASTAPI_RO;
"

for schema in "${SCHEMAS[@]}"; do
  SQL_BOOTSTRAP+="GRANT CREATE SESSION, CREATE TABLE, CREATE VIEW, CREATE SEQUENCE, CREATE PROCEDURE, UNLIMITED TABLESPACE TO ${schema};
GRANT EXECUTE ON SYS.DBMS_RLS TO ${schema};
"
done

SQL_BOOTSTRAP+="EXIT;
"

echo "Applying idempotent user/schema grants inside ${PDB_NAME}..."
printf '%s' "${SQL_BOOTSTRAP}" | docker exec -i "${CONTAINER_NAME}" \
  sqlplus -s -L "SYS/${ORACLE_ADMIN_PWD}@//localhost:1521/${PDB_NAME} AS SYSDBA"

echo ""
echo "========================================================================"
echo "Stable Local Oracle Dev Environment Ready!"
echo "========================================================================"
echo "  Container / Volume: ${CONTAINER_NAME} (volume: ${VOLUME_NAME}, restart=unless-stopped)"
echo "  Oracle Endpoint:    127.0.0.1:${ORACLE_PORT}/${PDB_NAME}"
echo "  Admin (SYS/SYSTEM): ${ORACLE_ADMIN_PWD}"
echo "  App User:           ${APP_USER} / ${APP_USER_PWD}"
echo "  AREA-01 Accounts:   SVC_MIGRATION_DDL, SVC_FASTAPI_RW, SVC_FASTAPI_RO (pwd: ${APP_USER_PWD})"
if (( ${#SCHEMAS[@]} > 0 )); then
  echo "  App Schemas Ready:  ${SCHEMAS[*]}"
fi
echo ""
echo "  SQLAlchemy Dev URL (python-oracledb Thin Mode):"
echo "    oracle+oracledb://${APP_USER}:${APP_USER_PWD}@127.0.0.1:${ORACLE_PORT}/?service_name=${PDB_NAME}"
if [[ "${START_VALKEY}" == "true" ]]; then
  echo "  Valkey Dev URL:"
  echo "    redis://127.0.0.1:${VALKEY_PORT}/0"
fi
echo ""
echo "  Provision another DB schema anytime:"
echo "    $0 --schema ACCESS_<NORMALIZED_DB_NAME>"
echo "========================================================================"
