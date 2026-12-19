---
name: stage-4a-queries-and-htap-routing
description: Use during Stage 4a of the MS Access Migration Factory to pre-transpile Access SQL via transpile_access_sql.py (Oracle dialect), resolve the 8 semantic traps, route queries across Lanes 1–4, and verify live EXPLAIN PLAN on Oracle Dev / OceanBase Oracle Mode.
doc_id: SKILL-04A
tier: 4
status: Proposed
owner: Data Platform Lead
supersedes: []
depends_on:
  - docs/02-adrs/AREA-03-oceanbase-oracle-mode-and-shared-pooling.md
  - docs/02-adrs/AREA-04-oceanbase-htap-isolation-and-dblinks.md
  - docs/03-component-specs/03-queries-and-sql-dialect-rules.md
ai_load_trigger: Stage 4a execution (query translation, sqlglot transpilation, OceanBase HTAP routing)
ci_gate: pytest tests/test_queries.py (EXPLAIN PLAN + row parity on Oracle Dev / OceanBase Oracle Mode)
---

# SKILL-04A — Stage 4a: Queries, `sqlglot` Pre-Transpilation & OceanBase HTAP Routing

> **Workspace Path Note:** When executing inside a per-database workspace (`~/access-migration/<database_name>/`), resolve central documentation paths under `docs/` via `docs-ref/` and shared scripts via `scripts-ref/`.

Use this playbook to convert all exported MS Access queries (`QueryDef`) into verified SQLAlchemy 2.0 queries, OceanBase Columnstore/MV reporting views for IT-authored FastAPI reports/Excel exports (`ASM-05`), or transactional Python action services.

## Prerequisites & Inputs
- Completed Stage 3 (`ACCESS_<SLUG>` loaded in Oracle Dev / Oracle Free Docker in Months 1–3 or OceanBase Oracle Mode staging at Month +3, `SCHEMA_MAPPING.json` finalized).
- Query lane classification from `MIGRATION_PLAN.md` (`SPEC-03`).

## Procedure
1. **Start From Deterministic Compiler Output (`queries_gen.py`) & Pre-Transpile Remaining Traps:**
   - Ensure `python3 scripts-ref/regenerate_app.py` has been run so `queries_gen.py` (`TABLE_QUERY_CONFIG` + `SAVED_QUERY_META`) already handles remote Tabulator `FIND-019` filters and clean Lane 1 queries. Implement only queries flagged `needs_ai_review: true` (or Action Queries) below `# === CUSTOM_EXTENSIONS ===` in `queries.py` (never edit `queries_gen.py`).
   - Optionally execute `python3 scripts-ref/transpile_access_sql.py --queries-dir legacy_exports/queries --mapping app/domains/<domain>/<slug>/SCHEMA_MAPPING.json --out /tmp/<slug>_sql` for detailed per-query trap annotations.
2. **Audit Every Query Against the 8 Mandatory Oracle / OceanBase Semantic Traps (`SPEC-03`):**
   - `SELECT TOP N` ties -> `FETCH FIRST N ROWS WITH TIES` (or PK tiebreaker + `ONLY`).
   - `DateDiff()` -> `EXTRACT(YEAR FROM d2) - EXTRACT(YEAR FROM d1)`, `MONTHS_BETWEEN`, or `TRUNC(d2) - TRUNC(d1)`.
   - `LIKE` `#`, `?`, `[A-Z]`, `[!0-9]` -> `REGEXP_LIKE(col, '^...$', 'i')`.
   - `First()` / `Last()` -> deterministic `ROW_NUMBER()` / `LAST_VALUE()` (never `MIN`/`MAX`).
   - `&` (`NVL(a,'') || NVL(b,'')`) vs. NULL-propagating `+` (`CASE WHEN a IS NULL OR b IS NULL THEN NULL ELSE a || b END`) + Oracle **`'' IS NULL`** check (`= ''` -> `IS NULL`).
   - `DELETE DISTINCTROW` / multi-table `UPDATE` -> Lane 4 `DELETE FROM t1 WHERE EXISTS (...)` and `MERGE INTO t1 USING t2 ...` (no MySQL `DELETE JOIN`!).
   - `TRANSFORM ... PIVOT` -> IT-authored FastAPI Tabulator/Excel pivot report over OceanBase Columnstore (dynamic, `ASM-05`) or Oracle `PIVOT` / `SUM(CASE WHEN ...)` (fixed).
   - Embedded VBA UDF calls -> SQL calendar CTE/join or Python service enrichment (`SPEC-06`).
3. **Implement by Oracle / OceanBase HTAP Routing Lane:**
   - **Lane 1 (Operational Rowstore Reads):** Parameterized SQLAlchemy 2.0 functions in `queries.py` (`SVC_FASTAPI_RW`, `OLTP_TP`).
   - **Lane 2 (Cross-Schema / External Reference Reads):** Governed SQL Views (`V_<SLUG>_RPT_*`) joining `ACCESS_<SLUG>` with external Oracle `DBLink` or OMS/ETL-synced `REF_<SOURCE>` schemas under `SVC_FASTAPI_RO` (`BI_OLAP`).
   - **Lane 3 (Analytical / Crosstab / Make-Table Chains):** Materialize heavy multi-step temp-table chains as **Columnstore tables or Materialized Views (`MV_<SLUG>_*`)** backing IT-authored FastAPI web reports & `openpyxl` Excel / PDF exports (`SKILL-04D`).
   - **Lane 4 (Action Queries):** Transactional methods in `services/domain_service.py` (`with session.begin():`) writing `AUDIT_FIELD_LOG`.
4. **Verify Live Execution Plans & Row-by-Row Parity:**
   - Run `EXPLAIN PLAN` for every Lane 1–3 query on **Oracle Dev** (Months 1–3) and re-verify on **OceanBase Enterprise Oracle Mode** at Month +3 (confirm zero non-portable Oracle OS packages).
   - Assert exact row-by-row parity against golden CSV snapshots exported from the reference MS Access database in `tests/test_queries.py`.

## Mandatory Exit Criteria
- [ ] 100% of active Access queries mapped to Lanes 1–4 with zero unparameterized dynamic SQL.
- [ ] All 8 SQL semantic traps audited and documented in `tests/test_queries.py` (including any approved parity deviations).
- [ ] `pytest tests/test_queries.py` passes **CI Gate #4** on Oracle Dev / Oracle Free Docker (Months 1–3) or OceanBase Oracle Mode staging (Month +3) with green `EXPLAIN PLAN` checks.
