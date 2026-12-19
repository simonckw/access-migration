#!/usr/bin/env python3
"""Stage 4a Deterministic MS Access SQL Pre-Transpiler & Trap Scanner for Oracle / OceanBase Oracle Mode (SPEC-03)."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

try:
    import sqlglot  # type: ignore
except ImportError:
    sqlglot = None

TRAPS: list[tuple[str, re.Pattern[str], str]] = [
    ("TOP_N_TIES", re.compile(r"(?i)\bSELECT\s+(?:DISTINCT\s+)?TOP\s+\d+"), "Use Oracle/OceanBase 'FETCH FIRST N ROWS WITH TIES' (or PK tiebreaker + 'ONLY')."),
    ("DATEDIFF_BOUNDARY", re.compile(r"(?i)\bDateDiff\s*\("), "Oracle has no DATEDIFF; use EXTRACT(YEAR FROM d2)-EXTRACT(YEAR FROM d1), MONTHS_BETWEEN, or TRUNC(d2)-TRUNC(d1)."),
    ("ACCESS_LIKE_WILDCARD", re.compile(r"(?i)\bLIKE\s+['\"][^'\"]*[\*\?\#\[][^'\"]*['\"]"), "Convert #, [A-Z], [!0-9] to REGEXP_LIKE(col, '^...$', 'i' if case-insensitive)."),
    ("FIRST_LAST_AGG", re.compile(r"(?i)\b(First|Last)\s*\("), "Replace with ROW_NUMBER() / LAST_VALUE() over explicit sort key (never MIN/MAX)."),
    ("AMPERSAND_CONCAT", re.compile(r"(?<!&)&(?!&)"), "In Oracle mode, || treats NULL as ''; rewrite a & b -> NVL(a,'') || NVL(b,''), and NULL-propagating a + b via CASE WHEN."),
    ("EMPTY_STRING_IS_NULL", re.compile(r"(?i)(=\s*['\"]{2}|<>\s*['\"]{2}|\bLen\s*\()"), "Oracle/OceanBase Oracle Mode treats '' as NULL; rewrite = '' to IS NULL."),
    ("DELETE_DISTINCTROW", re.compile(r"(?i)\bDELETE\s+DISTINCTROW\b"), "Oracle forbids DELETE JOIN; rewrite as Lane 4 'DELETE FROM t1 WHERE EXISTS (SELECT 1 FROM t2 ...)'."),
    ("CROSSTAB_PIVOT", re.compile(r"(?i)\bTRANSFORM\b[\s\S]*\bPIVOT\b"), "Implement as IT-authored FastAPI Tabulator/Excel pivot report (Lane 3) or fixed Oracle PIVOT / SUM(CASE WHEN...)."),
    ("NON_PORTABLE_ORACLE_PKG", re.compile(r"(?i)\b(UTL_FILE|UTL_HTTP|DBMS_AQ)\b"), "Avoid non-portable Oracle-only OS packages so Month +3 OceanBase switchover is zero-rewrite."),
]


def deterministic_rewrite(sql: str, table_map: dict[str, str], col_map: dict[str, str]) -> str:
    out = sql.strip()
    for legacy, target in sorted(table_map.items(), key=lambda kv: -len(kv[0])):
        out = re.sub(rf"\[{re.escape(legacy)}\]", target, out, flags=re.IGNORECASE)
    for legacy, target in sorted(col_map.items(), key=lambda kv: -len(kv[0])):
        out = re.sub(rf"\[{re.escape(legacy)}\]", target, out, flags=re.IGNORECASE)

    # Access #YYYY-MM-DD# and #M/D/YYYY# -> ANSI/Oracle DATE 'YYYY-MM-DD'
    out = re.sub(r"#(\d{4}-\d{2}-\d{2})#", r"DATE '\1'", out)
    out = re.sub(
        r"#(\d{1,2})/(\d{1,2})/(\d{4})#",
        lambda m: f"DATE '{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}'",
        out,
    )
    out = re.sub(r"#(\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})#", r"TIMESTAMP '\1'", out)
    # Nz(a, b) -> NVL(a, b)
    out = re.sub(r"(?i)\bNz\s*\(", "NVL(", out)
    # Yes/No comparisons: = -1 / = True -> = 1; = False -> = 0
    out = re.sub(r"(?i)(=\s*)-1\b", r"\g<1>1", out)
    out = re.sub(r"(?i)(=\s*)True\b", r"\g<1>1", out)
    out = re.sub(r"(?i)(=\s*)False\b", r"\g<1>0", out)
    # Convert remaining Access [Ident] brackets to unquoted or Oracle double-quoted identifiers
    out = re.sub(r"\[([^\[\]]+)\]", r'"\1"', out)

    if sqlglot is not None:
        try:
            transpiled = sqlglot.transpile(out, read="tsql", write="oracle", pretty=True)
            if transpiled:
                out = transpiled[0]
        except Exception:
            pass
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description="Pre-transpile MS Access SQL to portable Oracle / OceanBase Oracle Mode.")
    parser.add_argument("--queries-dir", type=Path, required=True, help="Path to legacy_exports/<db_slug>/queries")
    parser.add_argument("--mapping", type=Path, required=True, help="Path to SCHEMA_MAPPING.json")
    parser.add_argument("--out", type=Path, required=True, help="Output directory for pre-transpiled .sql + summary.json")
    args = parser.parse_args()

    mapping = json.loads(args.mapping.read_text(encoding="utf-8"))
    table_map: dict[str, str] = {}
    col_map: dict[str, str] = {}
    odbc_tables: set[str] = set()

    for legacy_tbl, info in mapping.get("tables", {}).items():
        table_map[legacy_tbl] = info["target_table"]
        for legacy_col, cinfo in info.get("columns", {}).items():
            col_map[legacy_col] = cinfo["target_col"]
    for link in mapping.get("external_odbc_links", []):
        odbc_tables.add(link["legacy_table"].lower())

    args.out.mkdir(parents=True, exist_ok=True)
    summary: list[dict[str, object]] = []

    for sql_file in sorted(args.queries_dir.glob("*.sql")):
        raw_sql = sql_file.read_text(encoding="utf-8", errors="ignore")
        detected = [(name, advice) for name, pat, advice in TRAPS if pat.search(raw_sql)]
        if re.search(r"(?i)^\s*(INSERT|UPDATE|DELETE)\b|\bINTO\b", raw_sql):
            lane = 4
        elif any(name == "CROSSTAB_PIVOT" for name, _ in detected):
            lane = 3
        elif any(t in raw_sql.lower() for t in odbc_tables):
            lane = 2
        else:
            lane = 1

        rewritten = deterministic_rewrite(raw_sql, table_map, col_map)
        header = [
            f"-- Source Query: {sql_file.name}",
            f"-- Target Dialect: Oracle 19c/23ai (Months 1-3 Dev) -> OceanBase Enterprise Oracle Mode (Month +3 Prod)",
            f"-- Recommended Lane: {lane} (1=OLTP Rowstore, 2=DBLink/Ref Join View, 3=Columnstore MV/FastAPI Report, 4=Python Action Service)",
            f"-- Engine: {'sqlglot (oracle) + access rules' if sqlglot else 'deterministic oracle/access rules (install sqlglot for AST pass)'}",
        ]
        if detected:
            header.append("-- MANUAL SEMANTIC REVIEW REQUIRED (SPEC-03):")
            for name, advice in detected:
                header.append(f"--   [{name}] {advice}")
        else:
            header.append("-- Detected SPEC-03 traps: none")

        out_sql = args.out / sql_file.name
        out_sql.write_text("\n".join(header) + "\n\n" + rewritten + "\n", encoding="utf-8")
        summary.append({"query": sql_file.stem, "lane": lane, "traps": [n for n, _ in detected]})

    (args.out / "transpile_summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Pre-transpiled {len(summary)} query file(s) -> {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
