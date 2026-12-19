---
doc_id: SPEC-03
tier: 3
status: Proposed
owner: Data Platform Lead
supersedes: []
depends_on:
  - docs/01-architecture/04-oceanbase-htap-reporting-and-isolation.md
  - docs/02-adrs/AREA-03-oceanbase-oracle-mode-and-shared-pooling.md
  - docs/02-adrs/AREA-04-oceanbase-htap-isolation-and-dblinks.md
  - docs/03-component-specs/01-tables-types-collations-and-etl.md
ai_load_trigger: Stage 4a
ci_gate: pytest tests/test_queries.py + EXPLAIN PLAN validation (Oracle Dev / OceanBase Oracle Mode)
---

# SPEC-03 — Queries, 4-Lane HTAP Routing & Oracle / OceanBase Oracle-Mode Dialect Rules

MS Access queries combine operational SELECTs, cross-database linked joins, analytical crosstabs, multi-step make-table chains, and mutating action queries under a single object type (`QueryDef`). This specification defines the **4-lane routing architecture**, deterministic pre-transpilation with **`scripts/transpile_access_sql.py` (`sqlglot` Oracle target)**, and the **8 mandatory semantic traps** for **Oracle Database (Months 1–3 dev) -> OceanBase Enterprise Oracle Mode (Month +3 prod)**.

## 1. Four-Lane Query Routing Matrix

| Lane | MS Access Query Type | Target Implementation | Execution Engine |
| :--- | :--- | :--- | :--- |
| **Lane 1: Operational Rowstore Reads** | Standard `SELECT` querying `ACCESS_<APP>` tables (form record sources, lookups, subforms) | Parameterized SQLAlchemy 2.0 Core/ORM queries in `queries.py` (or Alembic-managed View) | Oracle Dev -> OceanBase Rowstore (`SVC_FASTAPI_RW`, `OLTP_TP`) |
| **Lane 2: Cross-Schema / External Reference Reads** | `SELECT` joining `ACCESS_<APP>` with external Oracle `DBLink` or OMS/ETL-synced reference schemas (`REF_<SOURCE>`) | Governed Oracle/OceanBase SQL Views (`V_<SLUG>_*`) with `DBMS_RLS` (`AREA-04`) | Oracle Free Docker -> OceanBase Read-Only / Columnstore Replica (`SVC_FASTAPI_RO`, `BI_OLAP`) |
| **Lane 3: Analytical, Crosstab & Make-Table Chains** | `TRANSFORM ... PIVOT`, multi-query `SELECT INTO` temp-table chains, heavy aggregations | OceanBase **Columnstore / Materialized Views (`MV_<SLUG>_*`)** backing **IT-authored FastAPI report views, `openpyxl` Excel exports & PDFs** | OceanBase HTAP Columnstore (`SVC_FASTAPI_RO`, `BI_OLAP`) + FastAPI (`AREA-06`) |
| **Lane 4: Action Queries** | `INSERT INTO`, `UPDATE`, `DELETE`, `SELECT INTO` (Make-Table) | Transactional Python service methods (`with session.begin():`) in `services/` with RBAC + `AUDIT_FIELD_LOG`. **Never** translate to SQL Views | Oracle Dev -> OceanBase Rowstore (`SVC_FASTAPI_RW`) |

## 2. Deterministic Pre-Transpilation Pipeline (`scripts/transpile_access_sql.py`)

1. **Normalize Identifiers:** Apply `SCHEMA_MAPPING.json` to map `[Legacy Table Name]` and `[Legacy Column]` into `ACCESS_<APP>.<TARGET_IDENT>`.
2. **Pre-Transpile (`sqlglot`, target `oracle`):** Rewrite `#YYYY-MM-DD#` -> `DATE 'YYYY-MM-DD'`, `Nz(a, b)` -> `NVL(a, b)` / `COALESCE(a, b)`, `IIf(c, a, b)` -> `CASE WHEN c THEN a ELSE b END`, and `= -1`/`= True` -> `= 1`.
3. **AI Semantic Resolution:** Resolve the 8 semantic traps below, parameter bindings (`[Forms]![frmX]![txtY]` -> named `:param` binds), and Oracle `'' IS NULL` edge cases.
4. **Live Verification:** Execute `EXPLAIN PLAN` on Oracle Dev (Months 1–3) and OceanBase Enterprise Oracle Mode (Month +3), plus row-by-row parity assertions (`tests/test_queries.py`).

## 3. The 8 Mandatory MS Access -> Oracle / OceanBase Semantic Traps

### Trap 1: `SELECT TOP N` Tie-Inclusion Behavior
- **Access Behavior:** `SELECT TOP 5 * FROM sales ORDER BY amount DESC` implicitly returns ties (`WITH TIES`).
- **Oracle / OceanBase Fix:** Use ANSI/Oracle **`ORDER BY amount DESC FETCH FIRST 5 ROWS WITH TIES`** (supported natively in Oracle 12c+ and OceanBase Oracle Mode) for exact tie parity, **or** add a deterministic PK tiebreaker (`ORDER BY amount DESC, id ASC FETCH FIRST 5 ROWS ONLY`) if strict `N`-row truncation is confirmed.

### Trap 2: `DateDiff()` Boundary Crossing vs. Elapsed Periods
- **Access Behavior:** `DateDiff('yyyy', #2025-12-31#, #2026-01-01#)` returns **`1`** (counts calendar boundary crossings, not elapsed years).
- **Oracle / OceanBase Fix:** Oracle has no `DATEDIFF()` function:
  - Calendar year boundary parity: `EXTRACT(YEAR FROM d2) - EXTRACT(YEAR FROM d1)`.
  - Calendar month boundary parity: `(EXTRACT(YEAR FROM d2) * 12 + EXTRACT(MONTH FROM d2)) - (EXTRACT(YEAR FROM d1) * 12 + EXTRACT(MONTH FROM d1))`.
  - Calendar days: `TRUNC(d2) - TRUNC(d1)`.
  - True elapsed years/months (if business confirms): `FLOOR(MONTHS_BETWEEN(d2, d1) / 12)`.
  - **Week-Number (`Format(d, "ww")`) Trap (`FIND-076`):** Oracle `TO_CHAR(d, 'WW')` groups dates into Jan-1-anchored 7-day blocks (not Sunday-to-Saturday calendar weeks like MS Access `Format(d, "ww")`). For NLS-independent Sunday-start calendar-week parity on Oracle & OceanBase Oracle Mode, compare week-start Sundays via **`TRUNC(d + 1, 'IW') - 1 = TRUNC(CURRENT_DATE + 1, 'IW') - 1`**.

### Trap 3: Access `LIKE` Wildcards & Character Classes
- **Access Behavior:** Uses `*`, `?`, `#` (digit), `[A-Z]`, `[!0-9]`.
- **Oracle / OceanBase Fix:**
  - Simple `*`/`?` -> ANSI `LIKE` (`%`/`_`, escaping literal `%`/`_`).
  - `#`, `[A-Z]`, `[!0-9]` -> **`REGEXP_LIKE(col, '^[0-9].[A-Z][^0-9].*$')`** (remember Oracle string matching is case-sensitive; pass `'i'` as 3rd match-parameter if case-insensitive Access parity is required: `REGEXP_LIKE(col, '...', 'i')`).

### Trap 4: `First(col)` and `Last(col)` Aggregates
- **Oracle / OceanBase Fix:** Never substitute `MIN()`/`MAX()`. Rewrite using deterministic window functions over the authoritative business sort key:
  - `ROW_NUMBER() OVER (PARTITION BY grp ORDER BY sort_key ASC/DESC) = 1`, or
  - `LAST_VALUE(col) OVER (PARTITION BY grp ORDER BY sort_key ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING)`.

### Trap 5: String Concatenation (`&` vs. `+`) & Oracle Empty String (`'' IS NULL`)
- **Access Behavior:** `a & b` treats `NULL` as `''`; `a + b` propagates `NULL`.
- **Oracle / OceanBase Fix:**
  - In Oracle mode, `||` IS string concatenation and treats `NULL` as empty string `''`—so Access **`a & b`** translates cleanly to **`NVL(a, '') || NVL(b, '')`** (or `a || b`).
  - Access **`a + b`** (NULL-propagating string concat) MUST be written as **`CASE WHEN a IS NULL OR b IS NULL THEN NULL ELSE a || b END`**.
  - **Empty-String Trap:** Rewrite `col = ""` or `Len(col) = 0` to `col IS NULL` (`SPEC-01`).

### Trap 6: `DELETE DISTINCTROW` & Multi-Table `UPDATE` (No MySQL `JOIN` DML!)
- **Oracle / OceanBase Trap:** Oracle SQL does **NOT** support MySQL's `DELETE t1 FROM t1 JOIN t2` or `UPDATE t1 JOIN t2 SET ...` syntax!
- **Required Fix (Lane 4 Transactional Python Service):**
  - `DELETE DISTINCTROW t1.* FROM t1 JOIN t2 ...` -> **`DELETE FROM t1 WHERE EXISTS (SELECT 1 FROM t2 WHERE t2.t1_id = t1.id AND t2.flag = 1)`**.
  - Multi-table `UPDATE t1 JOIN t2 SET ...` -> **`MERGE INTO t1 USING t2 ON (t1.id = t2.t1_id) WHEN MATCHED THEN UPDATE SET t1.col = t2.val`**.

### Trap 7: Crosstab Queries (`TRANSFORM ... PIVOT`)
- **Dynamic Column Pivots:** Compute pivoted column headers in Python (`report_service.py`) over an OceanBase Columnstore/MV query (`SVC_FASTAPI_RO`) and render as an **IT-authored FastAPI HTML/Tabulator pivot view** + **`openpyxl` Excel download** (Lane 3, `ASM-05`).
- **Fixed-Column Pivots:** Use ANSI conditional aggregation (`SUM(CASE WHEN quarter = 'Q1' THEN amount ELSE 0 END)`) or Oracle native `PIVOT (...)`.

### Trap 8: SQL Invoking Custom VBA User-Defined Functions (UDFs)
- Replace with native SQL CTE / calendar-dimension table join (preferred for OceanBase HTAP reporting reuse) or Python service enrichment (`SPEC-06`).

## 4. Oracle-to-OceanBase Portability & HTAP Hygiene Guardrails

- **Portable Oracle Subset Only:** Forbid non-portable Oracle OS packages (`UTL_FILE`, `UTL_HTTP`, Oracle AQ) so Month +3 switchover from Oracle Dev to OceanBase Enterprise Oracle Mode is zero-rewrite.
- **Boolean Values:** Always rewrite Access `Yes/No` comparisons (`= -1`, `= True`, `SUM(Abs(col))`) to `= 1` / `SUM(col)`.
- **Parameterization:** All `[Forms]![...]` and prompt parameters must become bound SQLAlchemy `:param` parameters—never f-string SQL interpolation.
- **Case-Insensitive Remote Text Filters (`FIND-019`):** Because Oracle and OceanBase Oracle Mode perform case-sensitive `VARCHAR2` comparisons by default, all free-text UI search and remote grid text-filter predicates **MUST** share an `escape_like(val)` helper (`\` -> `\\`, `%` -> `\%`, `_` -> `\_`) and apply case-insensitive substring matching (`func.upper(col).like(f"%{escape_like(val).upper()}%", escape="\\")`). Reserve exact `==` strictly for constrained dropdown lists, booleans, and numeric identifiers.
