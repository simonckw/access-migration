-- Declarative Oracle Dev / OceanBase Enterprise Oracle-Mode Security Policy for northwind_starter_antigravity
-- Target Tenant: ob_tenant_01 | Schema: ACCESS_NORTHWIND_STARTER_ANTIGRAVITY | Reporting Resource Group: BI_OLAP
-- Portable across Oracle 23ai Free Docker (Months 1-3 Dev) and OceanBase Oracle Mode (Month +3 Prod)
-- Generated from migration_manifest.json (AREA-01 / AREA-04 / AREA-06 / ASM-05)

-- 1. Bind SVC_FASTAPI_RO to capped BI_OLAP Resource Group (OceanBase DBMS_RESOURCE_MANAGER):
-- BEGIN DBMS_RESOURCE_MANAGER.SET_CONSUMER_GROUP_MAPPING('ORACLE_USER', 'SVC_FASTAPI_RO', 'BI_OLAP'); END;
-- /

-- 2. FastAPI reporting pool session hook (sets CLIENT_IDENTIFIER per checked-out connection for DBMS_RLS):
-- BEGIN DBMS_SESSION.SET_IDENTIFIER(:actor_sam); END;
-- /
-- 3. Row-Level Security (DBMS_RLS): disabled (unrestricted reporting views permitted)
-- 4. Column Masking: none
-- 5. Least-privilege view-only grant for FastAPI/Celery reporting (zero end-user DB accounts per ASM-05):
-- GRANT SELECT ON ACCESS_NORTHWIND_STARTER_ANTIGRAVITY.V_NORTHWIND_STARTER_ANTIGRAVITY_RPT_MAIN TO SVC_FASTAPI_RO;
