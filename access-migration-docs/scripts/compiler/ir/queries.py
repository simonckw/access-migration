"""Parsers for queries/*.sql, Access->Oracle pre-transpilation, QBE design view, and where-used lineage."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .naming import to_slug

QUERY_TRAPS: list[tuple[str, re.Pattern[str]]] = [
    ("TOP_N_TIES", re.compile(r"(?i)\bSELECT\s+(?:DISTINCT\s+)?TOP\s+\d+")),
    ("DATEDIFF_BOUNDARY", re.compile(r"(?i)\bDateDiff\s*\(")),
    ("ACCESS_LIKE_WILDCARD", re.compile(r"(?i)\bLIKE\s+['\"][^'\"]*[\*\?\#\[][^'\"]*['\"]")),
    ("FIRST_LAST_AGG", re.compile(r"(?i)\b(?:First|Last)\s*\(")),
    ("IIF_EXPR", re.compile(r"(?i)\bIIf\s*\(")),
    ("AMPERSAND_CONCAT", re.compile(r"(?<!&)&(?!&)")),
    ("DELETE_DISTINCTROW", re.compile(r"(?i)\bDELETE\s+DISTINCTROW\b")),
    ("CROSSTAB_PIVOT", re.compile(r"(?i)\bTRANSFORM\b[\s\S]*\bPIVOT\b")),
    ("FORM_PARAM_REF", re.compile(r"(?i)\[Forms\]!")),
]


def _split_top_level_commas(text: str) -> list[str]:
    parts: list[str] = []
    buf: list[str] = []
    depth = 0
    in_sq = False
    in_dq = False
    in_br = False
    for ch in text:
        if ch == "'" and not in_dq and not in_br:
            in_sq = not in_sq
        elif ch == '"' and not in_sq and not in_br:
            in_dq = not in_dq
        elif ch == "[" and not in_sq and not in_dq:
            in_br = True
        elif ch == "]" and in_br:
            in_br = False
        elif not in_sq and not in_dq and not in_br:
            if ch == "(":
                depth += 1
            elif ch == ")" and depth > 0:
                depth -= 1
            elif ch == "," and depth == 0:
                item = "".join(buf).strip()
                if item:
                    parts.append(item)
                buf = []
                continue
        buf.append(ch)
    tail = "".join(buf).strip()
    if tail:
        parts.append(tail)
    return parts


def _parse_query_design_ir(
    raw_sql: str,
    local_tables: list[dict[str, Any]],
    saved_query_names: list[str],
    *,
    is_action: bool,
    is_crosstab: bool,
) -> dict[str, Any]:
    """Deterministically parse MS Access SQL into a read-only QBE Design Grid IR (tables, joins, columns, sort, criteria)."""
    sql = raw_sql.strip().rstrip(";").strip()
    tbl_slug_by_low = {t["legacy_name"].lower(): (t["legacy_name"], t["slug"]) for t in local_tables}
    qry_slug_by_low = {q.lower(): (q, to_slug(q)) for q in saved_query_names}

    # 1. PARAMETERS [...] Type;
    parameters: list[dict[str, str]] = []
    m_param = re.match(r"(?is)^\s*PARAMETERS\s+(.+?);\s*(.*)$", sql)
    if m_param:
        for pitem in _split_top_level_commas(m_param.group(1)):
            mp = re.match(r"^\s*\[?([^\]\s][^\]]*?)\]?\s+([A-Za-z0-9_ ()]+)$", pitem.strip())
            if mp:
                parameters.append({"name": mp.group(1).strip(), "type": mp.group(2).strip()})
            elif pitem.strip():
                parameters.append({"name": pitem.strip("[] "), "type": "Text"})
        sql = m_param.group(2).strip()

    is_union = bool(re.search(r"(?i)\bUNION\b", sql))
    qbe_fallback = is_action or is_crosstab or is_union

    # 2. Extract top-level SELECT / FROM / WHERE / GROUP BY / HAVING / ORDER BY sections
    is_distinct = bool(re.match(r"(?is)^\s*SELECT\s+DISTINCT(?:ROW)?\b", sql))
    m_top = re.match(r"(?is)^\s*SELECT\s+(?:DISTINCT(?:ROW)?\s+)?TOP\s+(\d+(?:\s+PERCENT)?)\b", sql)
    top_clause = m_top.group(1).strip() if m_top else None

    def _find_top_level_kw(s: str, kw_pat: str, start: int = 0) -> re.Match[str] | None:
        depth = 0
        in_sq = False
        in_dq = False
        in_br = False
        i = start
        n = len(s)
        cre = re.compile(kw_pat, re.IGNORECASE)
        while i < n:
            ch = s[i]
            if ch == "'" and not in_dq and not in_br:
                in_sq = not in_sq
            elif ch == '"' and not in_sq and not in_br:
                in_dq = not in_dq
            elif ch == "[" and not in_sq and not in_dq:
                in_br = True
            elif ch == "]" and in_br:
                in_br = False
            elif not in_sq and not in_dq and not in_br:
                if ch == "(":
                    depth += 1
                elif ch == ")" and depth > 0:
                    depth -= 1
                elif depth == 0:
                    m = cre.match(s, i)
                    if m:
                        return m
            i += 1
        return None

    select_str = ""
    from_str = ""
    where_str = ""
    group_str = ""
    having_str = ""
    order_str = ""

    if not qbe_fallback and re.match(r"(?is)^\s*SELECT\b", sql):
        m_from = _find_top_level_kw(sql, r"\bFROM\b")
        if m_from:
            sel_head = sql[: m_from.start()].strip()
            sel_head = re.sub(r"(?is)^\s*SELECT\s+", "", sel_head)
            sel_head = re.sub(r"(?is)^DISTINCT(?:ROW)?\s+", "", sel_head)
            sel_head = re.sub(r"(?is)^TOP\s+\d+(?:\s+PERCENT)?\s+", "", sel_head)
            select_str = sel_head.strip()

            rest = sql[m_from.end() :]
            clause_matches: list[tuple[int, int, str]] = []
            for cname, pat in (
                ("WHERE", r"\bWHERE\b"),
                ("GROUP", r"\bGROUP\s+BY\b"),
                ("HAVING", r"\bHAVING\b"),
                ("ORDER", r"\bORDER\s+BY\b"),
            ):
                cm = _find_top_level_kw(rest, pat)
                if cm:
                    clause_matches.append((cm.start(), cm.end(), cname))
            clause_matches.sort(key=lambda x: x[0])

            from_str = rest[: clause_matches[0][0]].strip() if clause_matches else rest.strip()
            for idx, (_st, en, cname) in enumerate(clause_matches):
                nxt = clause_matches[idx + 1][0] if idx + 1 < len(clause_matches) else len(rest)
                body = rest[en:nxt].strip()
                if cname == "WHERE":
                    where_str = body
                elif cname == "GROUP":
                    group_str = body
                elif cname == "HAVING":
                    having_str = body
                elif cname == "ORDER":
                    order_str = body
        else:
            qbe_fallback = True

    # 3. Parse FROM / JOIN sources and join edges
    sources: list[dict[str, Any]] = []
    seen_sources: set[str] = set()
    alias_to_name: dict[str, str] = {}

    def _register_source(raw_name: str, alias: str | None = None) -> str:
        clean = raw_name.strip().strip("[]").strip()
        low = clean.lower()
        if low in tbl_slug_by_low:
            disp, slug = tbl_slug_by_low[low]
            kind = "table"
        elif low in qry_slug_by_low:
            disp, slug = qry_slug_by_low[low]
            kind = "query"
        else:
            disp = clean
            slug = to_slug(clean)
            kind = "table"
        if alias:
            alias_to_name[alias.strip().strip("[]").lower()] = disp
        alias_to_name[disp.lower()] = disp
        if disp.lower() not in seen_sources:
            seen_sources.add(disp.lower())
            sources.append(
                {
                    "name": disp,
                    "alias": alias.strip().strip("[]") if alias else disp,
                    "kind": kind,
                    "slug": slug,
                }
            )
        return disp

    joins: list[dict[str, str]] = []
    if from_str:
        join_split_re = re.compile(
            r"\b(INNER\s+JOIN|LEFT\s+(?:OUTER\s+)?JOIN|RIGHT\s+(?:OUTER\s+)?JOIN|FULL\s+(?:OUTER\s+)?JOIN|CROSS\s+JOIN)\b",
            re.IGNORECASE,
        )
        src_tok_re = re.compile(
            r"^\s*(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))(?:\s+(?:AS\s+)?(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*)))?\s*$",
            re.IGNORECASE,
        )
        on_tbl_ref_re = re.compile(r"(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))\s*\.")
        group_placeholder_re = re.compile(r"^__JOIN_GRP_\d+__$")

        def _parse_src_token(raw_tok: str) -> str | None:
            tok = raw_tok.strip()
            if not tok or group_placeholder_re.match(tok):
                return None
            m_s = src_tok_re.match(tok)
            if not m_s:
                return None
            return _register_source(m_s.group(1) or m_s.group(2), m_s.group(3) or m_s.group(4))

        def _resolve_on_endpoints(
            lhs_name: str | None,
            rhs_name: str | None,
            on_expr: str,
            fallback_left: str,
        ) -> tuple[str, str]:
            refs: list[str] = []
            for m_ref in on_tbl_ref_re.finditer(on_expr):
                cand = (m_ref.group(1) or m_ref.group(2) or "").strip().lower()
                if cand in alias_to_name:
                    disp = alias_to_name[cand]
                    if disp not in refs:
                        refs.append(disp)
            if lhs_name and rhs_name:
                return lhs_name, rhs_name
            if lhs_name and not rhs_name:
                other = next((r for r in refs if r != lhs_name), None)
                return lhs_name, (other or fallback_left or lhs_name)
            if rhs_name and not lhs_name:
                other = next((r for r in refs if r != rhs_name), None)
                return (other or fallback_left or rhs_name), rhs_name
            if len(refs) >= 2:
                return refs[0], refs[1]
            return fallback_left, (refs[0] if refs else fallback_left)

        def _parse_flat_join_segment(segment: str) -> str:
            seg = re.sub(r"\s+", " ", segment).strip()
            tokens = join_split_re.split(seg)
            if len(tokens) == 1:
                last_src = ""
                for src_tok in _split_top_level_commas(tokens[0]):
                    parsed_s = _parse_src_token(src_tok)
                    if parsed_s:
                        last_src = parsed_s
                return last_src

            prev_lhs = _parse_src_token(tokens[0])
            fallback_src = prev_lhs or (sources[-1]["name"] if sources else "")
            idx = 1
            while idx + 1 < len(tokens):
                jkw = tokens[idx].upper()
                jbody = tokens[idx + 1].strip()
                jtype = (
                    "LEFT"
                    if "LEFT" in jkw
                    else (
                        "RIGHT"
                        if "RIGHT" in jkw
                        else ("FULL" if "FULL" in jkw else ("CROSS" if "CROSS" in jkw else "INNER"))
                    )
                )
                m_on = re.split(r"\bON\b", jbody, maxsplit=1, flags=re.IGNORECASE)
                rhs_part = m_on[0].strip()
                on_expr = m_on[1].strip() if len(m_on) > 1 else ""
                rhs_name = _parse_src_token(rhs_part)
                left_src, right_src = _resolve_on_endpoints(prev_lhs, rhs_name, on_expr, fallback_src)
                if left_src and right_src:
                    joins.append(
                        {
                            "left_source": left_src,
                            "right_source": right_src,
                            "join_type": jtype,
                            "on_expr": on_expr,
                        }
                    )
                fallback_src = rhs_name or right_src or fallback_src
                prev_lhs = None
                idx += 2
            return fallback_src

        # Pre-register all table/query names in left-to-right textual order before reducing nested Access parentheses
        _scan_clean = re.sub(r"[()]", " ", from_str)
        for _seg in join_split_re.split(_scan_clean)[0::2]:
            _head = re.split(r"\bON\b", _seg, maxsplit=1, flags=re.IGNORECASE)[0].strip()
            for _cand in _split_top_level_commas(_head):
                _parse_src_token(_cand)

        # Iteratively reduce innermost parenthesized JOIN groups (MS Access nested JOIN syntax, FIND-081)
        work_from = re.sub(r"\s+", " ", from_str).strip()
        grp_seq = 0
        inner_paren_re = re.compile(r"\(([^()]+)\)")
        while True:
            found_join_paren = False
            for m_p in inner_paren_re.finditer(work_from):
                inner_txt = m_p.group(1)
                if join_split_re.search(inner_txt):
                    _parse_flat_join_segment(inner_txt)
                    placeholder = f"__JOIN_GRP_{grp_seq}__"
                    grp_seq += 1
                    work_from = work_from[: m_p.start()] + placeholder + work_from[m_p.end() :]
                    found_join_paren = True
                    break
            if not found_join_paren:
                break
        # Strip any leftover non-join grouping parentheses (e.g. around ON expressions) before final pass
        _parse_flat_join_segment(work_from)

    # 4. Parse ORDER BY and GROUP BY
    order_by: list[dict[str, str]] = []
    order_lookup: dict[str, tuple[str, int]] = {}
    if order_str:
        for oidx, oitem in enumerate(_split_top_level_commas(order_str), start=1):
            m_o = re.match(r"^(.*?)\s+(ASC|DESC)\s*$", oitem.strip(), re.IGNORECASE)
            o_expr = m_o.group(1).strip() if m_o else oitem.strip()
            o_dir = m_o.group(2).upper() if m_o else "ASC"
            order_by.append({"expr": o_expr, "dir": o_dir})
            norm_k = re.sub(r"[\[\]\s]+", "", o_expr).lower()
            order_lookup[norm_k] = (o_dir, oidx)
            if "." in o_expr:
                order_lookup[re.sub(r"[\[\]\s]+", "", o_expr.rsplit(".", 1)[-1]).lower()] = (o_dir, oidx)

    group_by = [g.strip() for g in _split_top_level_commas(group_str)] if group_str else []
    group_norm_set = {re.sub(r"[\[\]\s]+", "", g).lower() for g in group_by}

    # 5. Parse SELECT projection columns for QBE grid
    agg_re = re.compile(r"^\s*(SUM|COUNT|AVG|MIN|MAX|FIRST|LAST)\s*\((.*)\)\s*$", re.IGNORECASE | re.DOTALL)
    qbe_cols: list[dict[str, Any]] = []
    if select_str:
        for col_item in _split_top_level_commas(select_str):
            m_as = re.match(r"^(.*)\s+AS\s+(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))\s*$", col_item, re.IGNORECASE | re.DOTALL)
            if m_as:
                expr = m_as.group(1).strip()
                alias = (m_as.group(2) or m_as.group(3) or "").strip()
            else:
                expr = col_item.strip()
                alias = ""

            src_tbl = ""
            m_qual = re.match(r"^(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))\.(\*|\[[^\]]+\]|[A-Za-z_][A-Za-z0-9_]*)$", expr)
            if m_qual:
                raw_t = (m_qual.group(1) or m_qual.group(2) or "").strip()
                src_tbl = alias_to_name.get(raw_t.lower(), raw_t)
                field_part = m_qual.group(3).strip("[]")
                if not alias:
                    alias = field_part
            else:
                if not alias:
                    alias = expr.strip("[]") if re.match(r"^\[[^\]]+\]$", expr) else expr[:48]
                if len(sources) == 1 and re.match(r"^(\*|\[[^\]]+\]|[A-Za-z_][A-Za-z0-9_]*)$", expr):
                    src_tbl = sources[0]["name"]

            total_fn: str | None = None
            m_agg = agg_re.match(expr)
            if m_agg:
                total_fn = m_agg.group(1).capitalize()
            elif group_by:
                expr_norm = re.sub(r"[\[\]\s]+", "", expr).lower()
                if expr_norm in group_norm_set:
                    total_fn = "Group By"
                else:
                    total_fn = "Expression"

            sort_dir: str | None = None
            sort_ord: int | None = None
            for cand_k in (
                re.sub(r"[\[\]\s]+", "", expr).lower(),
                re.sub(r"[\[\]\s]+", "", alias).lower(),
            ):
                if cand_k in order_lookup:
                    sort_dir, sort_ord = order_lookup[cand_k]
                    break

            qbe_cols.append(
                {
                    "field": alias or expr,
                    "expr": expr,
                    "source_table": src_tbl or ("(Calculated)" if not m_qual else ""),
                    "total": total_fn,
                    "sort": sort_dir,
                    "sort_order": sort_ord,
                    "show": True,
                    "criteria": None,
                }
            )

    # Attach simple WHERE criteria onto matching QBE column (or add hidden criteria column)
    if where_str and not qbe_fallback:
        where_clauses = re.split(r"\bAND\b", where_str, flags=re.IGNORECASE)
        for wc in where_clauses:
            wc_clean = wc.strip().strip("()")
            m_wc = re.match(
                r"^(?:(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))\.)?(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))\s*(.+)$",
                wc_clean,
                re.DOTALL,
            )
            if not m_wc:
                continue
            w_tbl_raw = (m_wc.group(1) or m_wc.group(2) or "").strip()
            w_col = (m_wc.group(3) or m_wc.group(4) or "").strip()
            w_pred = m_wc.group(5).strip()
            matched = next(
                (c for c in qbe_cols if c["field"].lower() == w_col.lower() or c["expr"].strip("[]").lower().endswith(f".{w_col.lower()}")),
                None,
            )
            if matched:
                matched["criteria"] = f"{matched['criteria']} AND {w_pred}" if matched["criteria"] else w_pred
            elif w_col.lower() not in ("not", "exists", "true", "false"):
                qbe_cols.append(
                    {
                        "field": w_col,
                        "expr": f"{w_tbl_raw}.{w_col}" if w_tbl_raw else w_col,
                        "source_table": alias_to_name.get(w_tbl_raw.lower(), w_tbl_raw) if w_tbl_raw else (sources[0]["name"] if len(sources) == 1 else ""),
                        "total": "Where" if group_by else None,
                        "sort": None,
                        "sort_order": None,
                        "show": False,
                        "criteria": w_pred,
                    }
                )

    return {
        "qbe_parse_fallback": qbe_fallback,
        "is_distinct": is_distinct,
        "top_clause": top_clause,
        "parameters": parameters,
        "sources": sources,
        "joins": joins,
        "columns": qbe_cols,
        "where_clause": where_str or None,
        "group_by": group_by,
        "having_clause": having_str or None,
        "order_by": order_by,
    }


def _build_where_used_map(
    local_tables: list[dict[str, Any]],
    catalog: dict[str, list[dict[str, Any]]],
) -> dict[str, dict[str, list[dict[str, str]]]]:
    """Compute reverse dependency ('Where Used') map for every table and saved query."""
    tbl_by_low = {t["legacy_name"].lower(): t["slug"] for t in local_tables}
    tbl_by_slug = {t["slug"]: t["slug"] for t in local_tables}
    qry_by_low = {q["legacy_name"].lower(): q["slug"] for q in catalog.get("queries", [])}

    table_usage: dict[str, list[dict[str, str]]] = {t["slug"]: [] for t in local_tables}
    query_usage: dict[str, list[dict[str, str]]] = {q["slug"]: [] for q in catalog.get("queries", [])}

    def _add(bucket: dict[str, list[dict[str, str]]], key: str, item: dict[str, str]) -> None:
        if key not in bucket:
            return
        if not any(x["kind"] == item["kind"] and x["slug"] == item["slug"] for x in bucket[key]):
            bucket[key].append(item)

    # Queries referencing tables or other queries
    for q in catalog.get("queries", []):
        q_item = {"kind": "query", "slug": q["slug"], "label": q["label"]}
        for rt in q.get("referenced_tables", []):
            tslug = tbl_by_low.get(rt.lower())
            if tslug:
                _add(table_usage, tslug, q_item)
        raw_sql = str(q.get("raw_sql") or "")
        for other_low, other_slug in qry_by_low.items():
            if other_slug == q["slug"]:
                continue
            if re.search(rf"(?i)\b(?:FROM|JOIN)\s+(?:\[)?{re.escape(other_low)}(?:\])?\b", raw_sql):
                _add(query_usage, other_slug, q_item)

    # Forms referencing tables or queries
    for f in catalog.get("forms", []):
        f_item = {"kind": "form", "slug": f["slug"], "label": f["label"]}
        rs = str(f.get("record_source") or "").strip().strip("[]").lower()
        if rs in tbl_by_low:
            _add(table_usage, tbl_by_low[rs], f_item)
        elif rs in qry_by_low:
            _add(query_usage, qry_by_low[rs], f_item)
        elif f.get("resolved_table_slug") in tbl_by_slug:
            _add(table_usage, f["resolved_table_slug"], f_item)

    # Reports referencing tables or queries
    for r in catalog.get("reports", []):
        r_item = {"kind": "report", "slug": r["slug"], "label": r["label"]}
        rs = str(r.get("record_source") or "").strip().strip("[]").lower()
        if rs in tbl_by_low:
            _add(table_usage, tbl_by_low[rs], r_item)
        elif rs in qry_by_low:
            _add(query_usage, qry_by_low[rs], r_item)
        elif r.get("resolved_table_slug") in tbl_by_slug:
            _add(table_usage, r["resolved_table_slug"], r_item)

    return {"tables": table_usage, "queries": query_usage}


def parse_queries_ir(exports_dir: Path, local_tables: list[dict[str, Any]]) -> list[dict[str, Any]]:
    qdir = exports_dir / "queries"
    if not qdir.is_dir():
        return []

    tbl_map = {t["legacy_name"]: t["target_table"] for t in local_tables}
    tbl_col_map: dict[str, dict[str, str]] = {}
    col_map: dict[str, str] = {}
    for t in local_tables:
        tcols: dict[str, str] = {}
        for c in t["columns"]:
            col_map[c["legacy_name"]] = c["target_col"]
            tcols[c["legacy_name"]] = c["target_col"]
        tbl_col_map[t["target_table"]] = tcols

    sql_files = sorted(qdir.glob("*.sql"))
    saved_query_names = [qf.stem for qf in sql_files]

    queries_out: list[dict[str, Any]] = []
    for qf in sql_files:
        raw_sql = qf.read_text(encoding="utf-8-sig", errors="replace").strip()
        is_action = bool(re.search(r"(?i)^\s*(INSERT|UPDATE|DELETE)\b|\bINTO\b", raw_sql))
        is_crosstab = bool(re.search(r"(?i)\bTRANSFORM\b[\s\S]*\bPIVOT\b", raw_sql))
        lane = 4 if is_action else (3 if is_crosstab else 1)

        detected_traps = [name for name, pat in QUERY_TRAPS if pat.search(raw_sql)]
        # Flag Access-only scalar functions that require Stage 4a Oracle dialect tuning (FIND-075)
        if (
            re.search(r"(?i)\b(?:Format|PlainText|DateValue|DateAdd|Year|Month|Day)\s*\(", raw_sql)
            and "ACCESS_SCALAR_FUNC" not in detected_traps
        ):
            detected_traps.append("ACCESS_SCALAR_FUNC")
        # Flag saved queries referencing other saved queries as FROM/JOIN sources (FIND-075)
        for other_q in saved_query_names:
            if other_q.lower() == qf.stem.lower():
                continue
            if re.search(
                rf"(?i)\b(?:FROM|JOIN)\s+(?:\[)?{re.escape(other_q)}(?:\])?\b",
                raw_sql,
            ):
                if "SAVED_QUERY_DEP" not in detected_traps:
                    detected_traps.append("SAVED_QUERY_DEP")
                break

        # Deterministic Access -> portable SQL rewrite
        sql = raw_sql.rstrip(";").strip()
        for legacy_t, target_t in sorted(tbl_map.items(), key=lambda kv: -len(kv[0])):
            sql = re.sub(rf"\[{re.escape(legacy_t)}\]", target_t, sql, flags=re.IGNORECASE)
            sql = re.sub(rf"\b{re.escape(legacy_t)}\b", target_t, sql, flags=re.IGNORECASE)
        for legacy_c, target_c in sorted(col_map.items(), key=lambda kv: -len(kv[0])):
            sql = re.sub(rf"\[{re.escape(legacy_c)}\]", target_c, sql, flags=re.IGNORECASE)
        # Rewrite unbracketed qualified CamelCase column references (e.g. ORDERS.CustomerID -> ORDERS.CUSTOMER_ID, FIND-075)
        for target_t, tcols in tbl_col_map.items():
            for legacy_c, target_c in sorted(tcols.items(), key=lambda kv: -len(kv[0])):
                if legacy_c.upper() != target_c.upper():
                    sql = re.sub(
                        rf"\b{re.escape(target_t)}\.{re.escape(legacy_c)}\b",
                        f"{target_t}.{target_c}",
                        sql,
                        flags=re.IGNORECASE,
                    )
        for legacy_c, target_c in sorted(col_map.items(), key=lambda kv: -len(kv[0])):
            if legacy_c.upper() != target_c.upper():
                sql = re.sub(
                    rf"\.{re.escape(legacy_c)}\b",
                    f".{target_c}",
                    sql,
                    flags=re.IGNORECASE,
                )
        sql = re.sub(r"(?i)\bDate\s*\(\s*\)", "CURRENT_DATE", sql)
        sql = re.sub(r"(?i)\bNow\s*\(\s*\)", "CURRENT_TIMESTAMP", sql)
        sql = re.sub(r"(?i)\bNz\s*\(", "COALESCE(", sql)
        sql = re.sub(r"(?i)\bIsNull\s*\(\s*([^)]+)\)", r"(\1 IS NULL)", sql)
        sql = re.sub(r"#(\d{4}-\d{2}-\d{2})#", r"DATE '\1'", sql)
        sql = re.sub(r"(?i)(=\s*)-1\b", r"\g<1>1", sql)
        sql = re.sub(r"(?i)(=\s*)True\b", r"\g<1>1", sql)
        sql = re.sub(r"(?i)(=\s*)False\b", r"\g<1>0", sql)

        ref_tables = [
            t["legacy_name"]
            for t in local_tables
            if re.search(rf"(?i)\bFROM\s+(?:\[)?{re.escape(t['legacy_name'])}(?:\])?\b|\bJOIN\s+(?:\[)?{re.escape(t['legacy_name'])}(?:\])?\b", raw_sql)
        ]

        q_meta_type: int | None = None
        q_hidden = False
        q_desc: str | None = None
        q_passthrough_connect: str | None = None
        q_json_path = qf.with_suffix(".json")
        if q_json_path.is_file():
            try:
                qj_items = (json.loads(q_json_path.read_text(encoding="utf-8-sig", errors="replace")).get("Items") or {})
                if isinstance(qj_items, dict):
                    if isinstance(qj_items.get("QueryType"), int):
                        q_meta_type = qj_items["QueryType"]
                    q_hidden = bool(qj_items.get("Hidden", False))
                    q_desc = str(qj_items.get("Description") or "").strip() or None
                    if qj_items.get("Connect"):
                        q_passthrough_connect = str(qj_items["Connect"])
            except (ValueError, TypeError):
                pass
        if q_passthrough_connect and lane == 1:
            lane = 2

        needs_ai = is_action or is_crosstab or bool(detected_traps) or bool(q_passthrough_connect)
        design_ir = _parse_query_design_ir(
            raw_sql,
            local_tables,
            saved_query_names,
            is_action=is_action,
            is_crosstab=is_crosstab,
        )
        queries_out.append(
            {
                "legacy_name": qf.stem,
                "slug": to_slug(qf.stem),
                "label": qf.stem,
                "lane": lane,
                "kind": "action_query" if is_action else "select_query",
                "query_type_code": q_meta_type,
                "hidden": q_hidden,
                "description": q_desc,
                "is_passthrough": bool(q_passthrough_connect),
                "referenced_tables": ref_tables,
                "detected_traps": detected_traps,
                "needs_ai_review": needs_ai,
                "raw_sql": raw_sql,
                "transpiled_sql": sql,
                "design": design_ir,
                "min_role": "editor" if is_action else "viewer",
                "source_file": qf.relative_to(exports_dir).as_posix(),
            }
        )
    return queries_out

