"""Safe, bounded, read-only Live Data Health profiler for migrated MS Access tables.

Computes single-pass per-column completeness/distinct/outlier metrics and actionable integrity
anomaly checks (orphan FKs, value-list drift, and deterministic ValidationRule violations) without
ever mutating data or executing user-supplied SQL.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import and_, case, func, not_, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .config import DesignInspectorConfig


def _parse_numeric(raw: str) -> Decimal | int | None:
    s = raw.strip().strip("'\"")
    try:
        return int(s) if re.match(r"^-?\d+$", s) else Decimal(s)
    except (InvalidOperation, ValueError):
        return None


def _build_rule_violation_predicate(col_expr: Any, rule: str, py_type: str) -> tuple[Any | None, str]:
    """Translate simple deterministic Access ValidationRules into a parameterized violation predicate.

    Returns (violation_where_clause, human_label). Returns (None, "") if rule is complex/non-trivial.
    """
    r = rule.strip()
    if not r:
        return None, ""

    if re.fullmatch(r"(?i)is\s+not\s+null", r):
        return col_expr.is_(None), "IS NOT NULL"

    # Numeric comparisons: >= N, > N, <= N, < N, <> N
    m_cmp = re.fullmatch(r"(>=|>|<=|<|<>|!=)\s*(-?\d+(?:\.\d+)?)", r)
    if m_cmp and py_type in ("int", "Decimal", "float"):
        op, raw_num = m_cmp.group(1), m_cmp.group(2)
        val = _parse_numeric(raw_num)
        if val is not None:
            non_null = col_expr.is_not(None)
            if op == ">=":
                return and_(non_null, col_expr < val), f">= {raw_num}"
            if op == ">":
                return and_(non_null, col_expr <= val), f"> {raw_num}"
            if op == "<=":
                return and_(non_null, col_expr > val), f"<= {raw_num}"
            if op == "<":
                return and_(non_null, col_expr >= val), f"< {raw_num}"
            if op in ("<>", "!="):
                return and_(non_null, col_expr == val), f"<> {raw_num}"

    # Between A And B
    m_btw = re.fullmatch(r"(?i)between\s+(-?\d+(?:\.\d+)?)\s+and\s+(-?\d+(?:\.\d+)?)", r)
    if m_btw and py_type in ("int", "Decimal", "float"):
        lo = _parse_numeric(m_btw.group(1))
        hi = _parse_numeric(m_btw.group(2))
        if lo is not None and hi is not None:
            return and_(col_expr.is_not(None), or_(col_expr < lo, col_expr > hi)), f"Between {lo} And {hi}"

    # In ('A', 'B', ...)
    m_in = re.fullmatch(r"(?i)in\s*\((.+)\)", r)
    if m_in:
        items = [x.strip().strip("'\"") for x in m_in.group(1).split(",") if x.strip()]
        if items:
            return and_(col_expr.is_not(None), not_(col_expr.in_(items))), f"In ({', '.join(items[:6])})"

    return None, ""


def _is_lob_column(col: dict[str, Any], sa_col: Any) -> bool:
    """Return True for Oracle/OceanBase CLOB/BLOB columns that reject COUNT(DISTINCT) and TRIM()."""
    ora_t = str(col.get("oracle_type") or "").upper()
    sa_t = str(col.get("sa_type") or "").upper()
    type_cls = type(getattr(sa_col, "type", None)).__name__.upper()
    return (
        "CLOB" in ora_t
        or "BLOB" in ora_t
        or sa_t in ("TEXT", "CLOB", "LARGEBINARY")
        or type_cls in ("TEXT", "CLOB", "NCLOB", "LARGEBINARY")
    )


def compute_table_health(
    db: Session,
    *,
    table_slug: str,
    model: Any,
    table_design: dict[str, Any],
    models_registry: dict[str, Any],
    cfg: DesignInspectorConfig,
) -> dict[str, Any]:
    """Execute bounded, read-only single-pass data health profiling on a table."""
    total_rows = int(db.execute(select(func.count()).select_from(model)).scalar_one() or 0)
    is_sampled = total_rows > cfg.max_health_scan_rows
    src = select(model).limit(cfg.max_health_scan_rows).subquery() if is_sampled else model.__table__
    scanned_rows = min(total_rows, cfg.max_health_scan_rows)

    last_updated = None
    upd_col = src.c.get("UPDATED_AT") if hasattr(src.c, "get") else None
    if upd_col is None:
        upd_col = src.c.get("updated_at") if hasattr(src.c, "get") else None
    if upd_col is not None and total_rows > 0:
        try:
            lu = db.execute(select(func.max(upd_col))).scalar_one_or_none()
            last_updated = str(lu) if lu is not None else None
        except SQLAlchemyError:
            last_updated = None

    columns = table_design.get("columns", [])
    agg_exprs: list[Any] = []
    valid_cols: list[dict[str, Any]] = []

    for col in columns:
        attr = col["attr_name"]
        target_col = str(col.get("target_col") or attr)
        sa_col = (
            src.c.get(target_col)
            if target_col in src.c
            else (
                src.c.get(target_col.upper())
                if target_col.upper() in src.c
                else src.c.get(attr)
            )
        )
        if sa_col is None:
            continue
        is_lob = _is_lob_column(col, sa_col)
        valid_cols.append({**col, "_sa_col": sa_col, "_is_lob": is_lob})
        prefix = f"c_{len(valid_cols) - 1}"
        if is_lob:
            # Oracle/OceanBase raises ORA-22849 on COUNT(CLOB) and ORA-00932 on COUNT(DISTINCT CLOB)
            agg_exprs.append(
                func.sum(case((sa_col.is_not(None), 1), else_=0)).label(f"{prefix}_nn")
            )
        else:
            agg_exprs.append(func.count(sa_col).label(f"{prefix}_nn"))
            agg_exprs.append(func.count(func.distinct(sa_col)).label(f"{prefix}_dist"))
        if col["py_type"] in ("int", "Decimal", "float", "datetime") and not cfg.is_min_max_masked(table_slug, attr):
            agg_exprs.append(func.min(sa_col).label(f"{prefix}_min"))
            agg_exprs.append(func.max(sa_col).label(f"{prefix}_max"))
        if not is_lob and col["py_type"] == "str" and not col.get("is_free_text", False):
            # Short/code string trailing-space / whitespace-only detector
            agg_exprs.append(
                func.sum(
                    case(
                        (and_(sa_col.is_not(None), func.trim(sa_col) != sa_col), 1),
                        else_=0,
                    )
                ).label(f"{prefix}_ws")
            )
        elif not is_lob and col["py_type"] == "str" and col.get("max_length") and int(col["max_length"]) <= 255:
            agg_exprs.append(
                func.sum(
                    case(
                        (and_(sa_col.is_not(None), func.trim(sa_col) != sa_col), 1),
                        else_=0,
                    )
                ).label(f"{prefix}_ws")
            )

    agg_row: dict[str, Any] = {}
    if agg_exprs and scanned_rows > 0:
        try:
            res = db.execute(select(*agg_exprs).select_from(src)).mappings().first()
            agg_row = {str(k).lower(): v for k, v in dict(res).items()} if res else {}
        except SQLAlchemyError:
            agg_row = {}
            # Safe per-column fallback so one exotic column type never zeroes out the table
            for idx, col in enumerate(valid_cols):
                sa_col = col["_sa_col"]
                prefix = f"c_{idx}"
                try:
                    nn_expr = (
                        func.sum(case((sa_col.is_not(None), 1), else_=0))
                        if col.get("_is_lob")
                        else func.count(sa_col)
                    )
                    agg_row[f"{prefix}_nn"] = int(
                        db.execute(select(nn_expr).select_from(src)).scalar_one() or 0
                    )
                except SQLAlchemyError:
                    agg_row[f"{prefix}_nn"] = 0

    col_profiles: list[dict[str, Any]] = []
    anomalies: list[dict[str, Any]] = []

    for idx, col in enumerate(valid_cols):
        attr = col["attr_name"]
        sa_col = col["_sa_col"]
        is_lob = bool(col.get("_is_lob"))
        prefix = f"c_{idx}"
        nn = int(agg_row.get(f"{prefix}_nn") or 0)
        null_cnt = max(0, scanned_rows - nn)
        null_pct = round((null_cnt / scanned_rows) * 100, 1) if scanned_rows > 0 else 0.0
        dist_disp: int | str = "— (CLOB)" if is_lob else int(agg_row.get(f"{prefix}_dist") or 0)
        ws_cnt = 0 if is_lob else int(agg_row.get(f"{prefix}_ws") or 0)

        if cfg.is_min_max_masked(table_slug, attr):
            min_disp = "[Protected]"
            max_disp = "[Protected]"
        elif col["py_type"] in ("int", "Decimal", "float", "datetime"):
            raw_min = agg_row.get(f"{prefix}_min")
            raw_max = agg_row.get(f"{prefix}_max")
            min_disp = str(raw_min)[:24] if raw_min is not None else "—"
            max_disp = str(raw_max)[:24] if raw_max is not None else "—"
        else:
            min_disp = "—"
            max_disp = "—"

        col_profiles.append(
            {
                "attr_name": attr,
                "label": col["label"],
                "py_type": col["py_type"],
                "nullable": col.get("nullable", True),
                "non_null_count": nn,
                "null_count": null_cnt,
                "null_pct": null_pct,
                "distinct_count": dist_disp,
                "whitespace_issues": ws_cnt,
                "min_val": min_disp,
                "max_val": max_disp,
            }
        )

        if ws_cnt > 0:
            anomalies.append(
                {
                    "severity": "warning",
                    "category": "Leading/Trailing Whitespace",
                    "column": col["label"],
                    "count": ws_cnt,
                    "detail": f"{ws_cnt} row(s) have leading or trailing spaces in '{col['label']}'.",
                }
            )

        # Value-List Drift Check
        vlist = col.get("value_list") or []
        if vlist and scanned_rows > 0:
            try:
                drift_cnt = int(
                    db.execute(
                        select(func.count())
                        .select_from(src)
                        .where(and_(sa_col.is_not(None), not_(sa_col.in_(vlist))))
                    ).scalar_one()
                    or 0
                )
                if drift_cnt > 0:
                    anomalies.append(
                        {
                            "severity": "warning",
                            "category": "Value-List Drift",
                            "column": col["label"],
                            "count": drift_cnt,
                            "detail": f"{drift_cnt} row(s) contain values outside the configured Value List.",
                        }
                    )
            except SQLAlchemyError:
                pass

        # Deterministic ValidationRule Check
        vrule = col.get("validation_rule")
        if vrule and scanned_rows > 0:
            pred, rule_lbl = _build_rule_violation_predicate(sa_col, str(vrule), col["py_type"])
            if pred is not None:
                try:
                    viol_cnt = int(
                        db.execute(select(func.count()).select_from(src).where(pred)).scalar_one() or 0
                    )
                    if viol_cnt > 0:
                        anomalies.append(
                            {
                                "severity": "danger",
                                "category": "ValidationRule Violation",
                                "column": col["label"],
                                "count": viol_cnt,
                                "detail": f"{viol_cnt} row(s) violate legacy rule '{rule_lbl}'.",
                            }
                        )
                except SQLAlchemyError:
                    pass

    # Orphan Foreign Key Checks
    if scanned_rows > 0:
        for fk in table_design.get("foreign_keys", []):
            parent_slug = fk.get("parent_slug")
            parent_model = models_registry.get(parent_slug or "")
            if parent_model is None or not fk.get("columns"):
                continue
            pair = fk["columns"][0]
            child_raw = str(pair.get("child_col", ""))
            parent_attr = str(pair.get("parent_col", "")).lower()
            child_sa = (
                src.c.get(child_raw)
                if child_raw in src.c
                else (
                    src.c.get(child_raw.upper())
                    if child_raw.upper() in src.c
                    else src.c.get(child_raw.lower())
                )
            )
            parent_sa = getattr(parent_model, parent_attr, None)
            if child_sa is None or parent_sa is None:
                continue
            try:
                orphan_cnt = int(
                    db.execute(
                        select(func.count())
                        .select_from(src)
                        .where(
                            and_(
                                child_sa.is_not(None),
                                not_(select(1).where(parent_sa == child_sa).exists()),
                            )
                        )
                    ).scalar_one()
                    or 0
                )
                if orphan_cnt > 0:
                    anomalies.append(
                        {
                            "severity": "danger",
                            "category": "Orphan Foreign Key",
                            "column": child_raw,
                            "count": orphan_cnt,
                            "detail": (
                                f"{orphan_cnt} row(s) reference a missing parent key in "
                                f"{fk.get('parent_legacy_table', parent_slug)}."
                            ),
                        }
                    )
            except SQLAlchemyError:
                pass

    return {
        "table_slug": table_slug,
        "computed_at_utc": datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC"),
        "total_rows": total_rows,
        "scanned_rows": scanned_rows,
        "is_sampled": is_sampled,
        "max_scan_rows": cfg.max_health_scan_rows,
        "last_updated": last_updated,
        "columns": col_profiles,
        "anomalies": anomalies,
    }
