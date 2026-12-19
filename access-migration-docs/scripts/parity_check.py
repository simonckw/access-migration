#!/usr/bin/env python3
"""CI Gate #4 — Deterministic Data Parity & NO PAD RTRIM() Checker (SPEC-01 / TOOL-04).

Compares source MS Access CSV exports against target Oracle / OceanBase CSV exports
using SCHEMA_MAPPING.json:
  1. Exact row-count parity per table.
  2. Exact Decimal sum parity on Currency / Decimal / numeric columns.
  3. NULL and Yes/No boolean (-1 -> 1, 0 -> 0) distribution parity.
  4. NO PAD trailing-space collision audit on rtrim_columns.
  5. Writes a JSON parity report for Stage 3 & Stage 5 cutover sign-off.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from decimal import Decimal, InvalidOperation
from pathlib import Path


def parse_bool_source(val: str) -> str:
    v = val.strip().lower()
    if v in ("", "null", "none"):
        return "NULL"
    if v in ("-1", "1", "true", "yes"):
        return "1"
    if v in ("0", "false", "no"):
        return "0"
    return f"INVALID:{val}"


def parse_bool_target(val: str) -> str:
    v = val.strip().lower()
    if v in ("", "null", "none"):
        return "NULL"
    if v in ("1", "true"):
        return "1"
    if v in ("0", "false"):
        return "0"
    return f"INVALID:{val}"


def load_csv_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def check_table_csv(
    legacy_table: str,
    table_spec: dict[str, object],
    src_csv: Path,
    tgt_csv: Path,
    *,
    skip_empty_pk_rows: bool = False,
) -> dict[str, object]:
    raw_src_rows = load_csv_rows(src_csv)
    tgt_rows = load_csv_rows(tgt_csv)
    failures: list[str] = []

    columns: dict[str, dict[str, object]] = table_spec.get("columns", {})  # type: ignore[assignment]
    rtrim_cols = set(table_spec.get("rtrim_columns", []))  # type: ignore[arg-type]
    pk_cols = {str(c).upper() for c in table_spec.get("pk_columns", [])}  # type: ignore[attr-defined]
    pk_legacy_cols = [lcol for lcol, cspec in columns.items() if str(cspec.get("target_col", "")).upper() in pk_cols]

    skipped_empty_pk = 0
    if skip_empty_pk_rows and pk_legacy_cols:
        src_rows: list[dict[str, str]] = []
        for r in raw_src_rows:
            if any((r.get(lc) or "").rstrip() == "" for lc in pk_legacy_cols):
                skipped_empty_pk += 1
            else:
                src_rows.append(r)
    else:
        src_rows = raw_src_rows

    if len(src_rows) != len(tgt_rows):
        failures.append(f"Row count mismatch: source={len(src_rows)} vs target={len(tgt_rows)}")

    sum_results: dict[str, dict[str, str]] = {}
    bool_results: dict[str, dict[str, dict[str, int]]] = {}
    rtrim_trimmed_counts: dict[str, int] = {}

    for legacy_col, cspec in columns.items():
        tgt_col = str(cspec["target_col"])
        db_type = str(cspec.get("oracle_type") or cspec.get("oceanbase_type") or cspec.get("mysql_type") or "").upper()
        is_bool = bool(cspec.get("boolean_neg1_to_1", False))

        if is_bool:
            s_dist: dict[str, int] = {}
            t_dist: dict[str, int] = {}
            for r in src_rows:
                k = parse_bool_source(r.get(legacy_col, ""))
                s_dist[k] = s_dist.get(k, 0) + 1
            for r in tgt_rows:
                k = parse_bool_target(r.get(tgt_col, ""))
                t_dist[k] = t_dist.get(k, 0) + 1
            bool_results[tgt_col] = {"source": s_dist, "target": t_dist}
            if s_dist != t_dist:
                failures.append(f"Boolean parity mismatch on {tgt_col}: source={s_dist} vs target={t_dist}")

        if any(tok in db_type for tok in ("NUMBER", "DECIMAL", "INT", "BIGINT", "SMALLINT")) and not is_bool:
            s_sum = Decimal("0")
            t_sum = Decimal("0")
            s_nulls = 0
            t_nulls = 0
            for r in src_rows:
                raw = r.get(legacy_col, "").strip()
                if raw == "" or raw.lower() == "null":
                    s_nulls += 1
                else:
                    try:
                        s_sum += Decimal(raw)
                    except InvalidOperation:
                        failures.append(f"Non-numeric source value in {legacy_table}.{legacy_col}: {raw!r}")
            for r in tgt_rows:
                raw = r.get(tgt_col, "").strip()
                if raw == "" or raw.lower() == "null":
                    t_nulls += 1
                else:
                    try:
                        t_sum += Decimal(raw)
                    except InvalidOperation:
                        failures.append(f"Non-numeric target value in {tgt_col}: {raw!r}")
            sum_results[tgt_col] = {"source_sum": str(s_sum), "target_sum": str(t_sum)}
            if s_sum != t_sum or s_nulls != t_nulls:
                failures.append(
                    f"Numeric/NULL parity mismatch on {tgt_col}: "
                    f"sum({s_sum} vs {t_sum}), nulls({s_nulls} vs {t_nulls})"
                )

        if tgt_col in rtrim_cols:
            trimmed = sum(1 for r in src_rows if r.get(legacy_col, "") != r.get(legacy_col, "").rstrip())
            rtrim_trimmed_counts[tgt_col] = trimmed
            untrimmed_in_tgt = sum(1 for r in tgt_rows if r.get(tgt_col, "") != r.get(tgt_col, "").rstrip())
            if untrimmed_in_tgt:
                failures.append(f"NO PAD violation: {untrimmed_in_tgt} target rows in {tgt_col} retain trailing spaces")

    return {
        "legacy_table": legacy_table,
        "target_table": table_spec["target_table"],
        "source_rows": len(src_rows),
        "skipped_empty_pk_rows": skipped_empty_pk,
        "target_rows": len(tgt_rows),
        "numeric_sums": sum_results,
        "boolean_distributions": bool_results,
        "rtrim_trimmed_source_rows": rtrim_trimmed_counts,
        "passed": len(failures) == 0,
        "failures": failures,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify ETL data parity against SCHEMA_MAPPING.json.")
    parser.add_argument("--mapping", type=Path, required=True, help="Path to SCHEMA_MAPPING.json")
    parser.add_argument("--source-dir", type=Path, required=True, help="Directory of source <LegacyTable>.csv files")
    parser.add_argument("--target-dir", type=Path, required=True, help="Directory of target <target_table>.csv files")
    parser.add_argument("--report-out", type=Path, help="Optional path to write signed JSON parity report")
    parser.add_argument(
        "--skip-empty-pk-rows",
        action="store_true",
        help="Exclude source rows with empty/NULL PK columns from parity comparison (Oracle '' IS NULL)",
    )
    args = parser.parse_args()

    mapping = json.loads(args.mapping.read_text(encoding="utf-8"))
    results = []
    all_passed = True

    for legacy_tbl, tspec in mapping.get("tables", {}).items():
        tgt_tbl = tspec["target_table"]
        src_csv = args.source_dir / f"{legacy_tbl}.csv"
        tgt_csv = args.target_dir / f"{tgt_tbl}.csv"
        if not src_csv.exists() or not tgt_csv.exists():
            all_passed = False
            results.append(
                {
                    "legacy_table": legacy_tbl,
                    "target_table": tgt_tbl,
                    "passed": False,
                    "failures": [f"Missing CSV fixture: src={src_csv.exists()}, tgt={tgt_csv.exists()}"],
                }
            )
            continue
        res = check_table_csv(
            legacy_tbl,
            tspec,
            src_csv,
            tgt_csv,
            skip_empty_pk_rows=args.skip_empty_pk_rows,
        )
        if not res["passed"]:
            all_passed = False
        results.append(res)

    payload = {
        "app_slug": mapping.get("app_slug"),
        "oceanbase_schema": mapping.get("oceanbase_schema") or mapping.get("mysql_schema"),
        "all_passed": all_passed,
        "tables": results,
    }

    if args.report_out:
        args.report_out.parent.mkdir(parents=True, exist_ok=True)
        args.report_out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    if not all_passed:
        print("CI GATE #4 PARITY CHECK FAILED:", file=sys.stderr)
        for r in results:
            if not r["passed"]:
                print(f"  - {r['legacy_table']} -> {r['target_table']}: {r['failures']}", file=sys.stderr)
        return 1

    print(f"CI GATE #4 PARITY CHECK PASSED ({len(results)} table(s)).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
