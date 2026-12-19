#!/usr/bin/env python3
"""Portfolio-Wide MS Access Migration Effort Estimator (GOV-002 / TOOL-01).

Walks a directory tree of scrubbed msaccess-vcs-addin exports (e.g., <root>/<department>/<db_slug>/),
combines structural feature extraction (analyze_access_export.py) with optional batch export manifests
(compiled .accde/.mde or timeouts) and optional business triage spreadsheets (Archetype 0 inactivity &
DBMS_RLS flags), detects Archetype 1 consolidation clusters via table-name Jaccard similarity,
amortizes unique external ODBC source integrations, and emits:
  - portfolio_effort_forecast.csv
  - PORTFOLIO_EFFORT_SUMMARY.md
  - portfolio_effort_forecast.json
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

# Allow importing analyze_access_export from sibling scripts/ directory
sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze_access_export as analyzer  # noqa: E402

EXPORT_MARKERS = ("tbldefs", "queries", "forms", "reports", "modules", "macros", "vcs-index.idx")


def is_export_dir(path: Path) -> bool:
    if not path.is_dir():
        return False
    return any((path / m).exists() for m in EXPORT_MARKERS)


SKIP_TOP_DIRS = {"access-migration-docs", "deployments", "batches", "docs-ref", "scripts-ref"}


def infer_domain_from_project(project_dir: Path) -> str:
    for mf in project_dir.glob("app/domains/*/*/migration_manifest.json"):
        try:
            data = json.loads(mf.read_text(encoding="utf-8"))
            dom = data.get("app", {}).get("domain")
            if isinstance(dom, str) and dom.strip():
                return dom.strip()
        except Exception:
            pass
    return "default"


def discover_exports(root: Path) -> list[tuple[str, str, Path]]:
    """Return list of (department, db_slug, export_path) tuples.

    Supports three folder layouts automatically:
      1. Per-DB workspace layout: <root>/<database_name>/legacy_exports/ (e.g., ~/access-migration/<db>/legacy_exports/)
      2. Department-grouped batch exports: <root>/<department>/<db_slug>/
      3. Flat export folders: <root>/<db_slug>/ or a single export directory
    """
    found: list[tuple[str, str, Path]] = []
    if is_export_dir(root):
        return [("default", root.name, root)]
    if (root / "legacy_exports").is_dir() and is_export_dir(root / "legacy_exports"):
        return [(infer_domain_from_project(root), root.name, root / "legacy_exports")]

    for child in sorted(root.iterdir()):
        if not child.is_dir() or child.name.startswith(".") or child.name in SKIP_TOP_DIRS:
            continue
        per_db_legacy = child / "legacy_exports"
        if per_db_legacy.is_dir() and is_export_dir(per_db_legacy):
            found.append((infer_domain_from_project(child), child.name, per_db_legacy))
            continue
        if is_export_dir(child):
            found.append(("default", child.name, child))
            continue
        for sub in sorted(child.iterdir()):
            if sub.is_dir() and not sub.name.startswith(".") and sub.name not in SKIP_TOP_DIRS:
                if is_export_dir(sub):
                    found.append((child.name, sub.name, sub))
    return found


def load_business_triage(path: Path | None) -> dict[str, dict[str, str]]:
    if not path or not path.exists():
        return {}
    triage: dict[str, dict[str, str]] = {}
    with path.open(newline="", encoding="utf-8-sig") as fh:
        for row in csv.DictReader(fh):
            key = (row.get("db_key") or row.get("db_slug") or "").strip().lower()
            if key:
                triage[key] = {k.strip(): (v or "").strip() for k, v in row.items() if k}
    return triage


def load_export_manifest(path: Path | None) -> list[dict[str, str]]:
    if not path or not path.exists():
        return []
    with path.open(newline="", encoding="utf-8-sig") as fh:
        return [{k.strip(): (v or "").strip() for k, v in row.items() if k} for row in csv.DictReader(fh)]


def parse_bool(val: str | None, default: bool) -> bool:
    if val is None or val == "":
        return default
    return val.strip().lower() in ("1", "true", "yes", "y")


def normalize_table_set(analysis: dict[str, Any]) -> set[str]:
    tables = analysis.get("tables", {})
    names = list(tables.get("local", [])) + list(tables.get("linked_access", []))
    return {n.strip().lower() for n in names if n and not n.strip().lower().startswith("msys")}


def detect_consolidation_clusters(
    records: list[dict[str, Any]], threshold: float, min_tables: int = 3
) -> list[dict[str, Any]]:
    """Cluster active OLTP DBs with >= min_tables whose table-name Jaccard similarity >= threshold."""
    eligible = [
        r
        for r in records
        if r["export_status"] == "exported"
        and r["archetype"] != "0"
        and len(r["table_set"]) >= min_tables
    ]
    n = len(eligible)
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    pair_scores: dict[tuple[int, int], float] = {}
    for i in range(n):
        for j in range(i + 1, n):
            s1, s2 = eligible[i]["table_set"], eligible[j]["table_set"]
            inter = len(s1 & s2)
            union_sz = len(s1 | s2)
            if union_sz > 0:
                score = inter / union_sz
                if score >= threshold:
                    union(i, j)
                    pair_scores[(i, j)] = score

    groups: dict[int, list[int]] = defaultdict(list)
    for i in range(n):
        groups[find(i)].append(i)

    clusters: list[dict[str, Any]] = []
    cluster_num = 0
    for idxs in groups.values():
        if len(idxs) < 2:
            continue
        cluster_num += 1
        cid = f"CLU-{cluster_num:02d}"
        # Pick the richest DB (highest raw hours, then most tables) as the primary blueprint
        idxs_sorted = sorted(
            idxs,
            key=lambda idx: (-eligible[idx]["raw_likely_hrs"], -len(eligible[idx]["table_set"]), eligible[idx]["db_key"]),
        )
        primary_idx = idxs_sorted[0]
        members = []
        scores = [
            pair_scores[(min(a, b), max(a, b))]
            for a in idxs_sorted
            for b in idxs_sorted
            if a < b and (a, b) in pair_scores
        ]
        avg_sim = round(sum(scores) / len(scores), 3) if scores else threshold
        for rank, idx in enumerate(idxs_sorted):
            rec = eligible[idx]
            rec["consolidation_cluster"] = cid
            rec["is_cluster_primary"] = rank == 0
            if rank > 0:
                rec["archetype"] = "1"
            members.append(rec["db_key"])
        clusters.append(
            {
                "cluster_id": cid,
                "primary_db": eligible[primary_idx]["db_key"],
                "member_count": len(idxs_sorted),
                "members": members,
                "avg_jaccard_similarity": avg_sim,
            }
        )
    return clusters


def score_exported_record(
    dept: str,
    slug: str,
    analysis: dict[str, Any],
    weights: dict[str, Any],
    triage_row: dict[str, str],
) -> dict[str, Any]:
    counts = analysis["counts"]
    vba_traps = analysis["vba_traps"]
    all_vba_flags = {flag for flags in vba_traps.values() for flag in flags}
    fh = weights["feature_hours"]
    ov = weights["archetype_overrides"]
    per_db_overhead = weights["per_db_fixed_overhead_hours"]

    active_12m = parse_bool(triage_row.get("active_last_12m"), default=True)
    rls_required = parse_bool(triage_row.get("rls_required"), default=False)
    archetype = "0" if not active_12m else str(analysis["recommended_archetype"])
    asm01_ok = bool(analysis["asm01_compliant"])

    if archetype == "0":
        retire_hrs = float(ov["archetype_0_retire_archive_hours"])
        buckets = {
            "data_etl_hrs": round(retire_hrs * 0.5, 2),
            "queries_bi_hrs": 0.0,
            "ui_forms_hrs": 0.0,
            "reports_hrs": 0.0,
            "vba_com_hrs": 0.0,
            "overhead_rls_hrs": round(retire_hrs * 0.5, 2),
        }
    else:
        data_etl_hrs = (
            (counts["local_tables"] + counts["linked_access_tables"]) * fh["local_or_split_table"]
            + counts["mvf_tables"] * fh["mvf_table_surcharge"]
            + counts["data_macro_tables"] * fh["data_macro_table_surcharge"]
            + counts["linked_odbc_tables"] * fh["external_odbc_table_mapping"]
        )
        queries_bi_hrs = (
            counts["queries_lane_1"] * fh["query_lane_1"]
            + counts["queries_lane_2"] * fh["query_lane_2"]
            + counts["queries_lane_3"] * fh["query_lane_3_crosstab_report"]
            + counts["queries_lane_4"] * fh["query_lane_4_action"]
            + counts["sql_trap_instances"] * fh["sql_trap_surcharge"]
        )
        ui_forms_hrs = (
            counts["simple_forms"] * fh["simple_form"]
            + counts["complex_forms"] * fh["complex_form"]
        )
        reports_hrs = (
            counts["standard_reports"] * fh["standard_report"]
            + counts["banded_reports"] * fh["banded_typst_report"]
        )
        vba_com_hrs = (
            counts["macros"] * fh["macro"]
            + (counts["vba_loc"] / 100.0) * fh["vba_per_100_loc"]
            + len(vba_traps) * fh["vba_trap_file_surcharge"]
            + (fh["com_outlook_surcharge"] if "COM_OUTLOOK" in all_vba_flags else 0.0)
            + (fh["com_excel_surcharge"] if "COM_EXCEL" in all_vba_flags else 0.0)
            + (fh["com_fso_unc_surcharge"] if "COM_FSO_UNC" in all_vba_flags else 0.0)
            + (fh["win32_or_activex_surcharge"] if "WIN32_OR_ACTIVEX" in all_vba_flags else 0.0)
        )
        overhead_rls_hrs = (
            float(per_db_overhead.get(archetype, 14.0))
            + (fh["rls_vpd_security_surcharge"] if rls_required else 0.0)
            + (0.0 if asm01_ok else fh["asm01_blob_remediation_surcharge"])
        )
        buckets = {
            "data_etl_hrs": round(data_etl_hrs, 2),
            "queries_bi_hrs": round(queries_bi_hrs, 2),
            "ui_forms_hrs": round(ui_forms_hrs, 2),
            "reports_hrs": round(reports_hrs, 2),
            "vba_com_hrs": round(vba_com_hrs, 2),
            "overhead_rls_hrs": round(overhead_rls_hrs, 2),
        }

    raw_likely = round(sum(buckets.values()), 2)
    risk_flags: list[str] = []
    if not asm01_ok:
        risk_flags.append("ASM01_BLOB_VIOLATION")
    for flag in sorted(all_vba_flags):
        if flag in ("WIN32_OR_ACTIVEX", "COM_OUTLOOK", "COM_EXCEL", "COM_FSO_UNC"):
            risk_flags.append(flag)
    if rls_required:
        risk_flags.append("DBMS_RLS_REQUIRED")

    return {
        "department": dept,
        "db_slug": slug,
        "db_key": f"{dept}/{slug}",
        "export_status": "exported",
        "archetype": archetype,
        "consolidation_cluster": "",
        "is_cluster_primary": False,
        "asm01_compliant": asm01_ok,
        "rls_required": rls_required,
        "local_split_tables": counts["local_tables"] + counts["linked_access_tables"],
        "odbc_tables": counts["linked_odbc_tables"],
        "external_odbc_sources": analysis["tables"].get("external_odbc_sources", []),
        "queries": counts["queries"],
        "sql_traps": counts["sql_trap_instances"],
        "simple_forms": counts["simple_forms"],
        "complex_forms": counts["complex_forms"],
        "reports": counts["reports"],
        "vba_loc": counts["vba_loc"],
        "risk_flags": risk_flags,
        "table_set": normalize_table_set(analysis),
        "raw_likely_hrs": raw_likely,
        **buckets,
    }


def score_unexported_record(
    row: dict[str, str], weights: dict[str, Any], triage_row: dict[str, str]
) -> dict[str, Any]:
    dept = row.get("department") or "default"
    slug = row.get("db_slug") or Path(row.get("source_file", "unknown")).stem
    status = row.get("export_status") or "failed_or_timeout"
    active_12m = parse_bool(triage_row.get("active_last_12m"), default=True)
    ov = weights["archetype_overrides"]

    if not active_12m:
        archetype = "0"
        retire = float(ov["archetype_0_retire_archive_hours"])
        buckets = {
            "data_etl_hrs": round(retire * 0.5, 2),
            "queries_bi_hrs": 0.0,
            "ui_forms_hrs": 0.0,
            "reports_hrs": 0.0,
            "vba_com_hrs": 0.0,
            "overhead_rls_hrs": round(retire * 0.5, 2),
        }
        risk_flags = [status.upper()]
    else:
        archetype = "4"
        base = float(ov["compiled_binary_or_failed_export_base_hours"])
        buckets = {
            "data_etl_hrs": round(base * 0.15, 2),
            "queries_bi_hrs": round(base * 0.15, 2),
            "ui_forms_hrs": round(base * 0.25, 2),
            "reports_hrs": round(base * 0.10, 2),
            "vba_com_hrs": round(base * 0.20, 2),
            "overhead_rls_hrs": round(base * 0.15, 2),
        }
        risk_flags = [status.upper(), "UNEXPORTED_ARCHETYPE_4"]

    return {
        "department": dept,
        "db_slug": slug,
        "db_key": f"{dept}/{slug}",
        "export_status": status,
        "archetype": archetype,
        "consolidation_cluster": "",
        "is_cluster_primary": False,
        "asm01_compliant": True,
        "rls_required": parse_bool(triage_row.get("rls_required"), default=False),
        "local_split_tables": 0,
        "odbc_tables": 0,
        "external_odbc_sources": [],
        "queries": 0,
        "sql_traps": 0,
        "simple_forms": 0,
        "complex_forms": 0,
        "reports": 0,
        "vba_loc": 0,
        "risk_flags": risk_flags,
        "table_set": set(),
        "raw_likely_hrs": round(sum(buckets.values()), 2),
        **buckets,
    }


def apply_bands_and_consolidation(records: list[dict[str, Any]], weights: dict[str, Any]) -> float:
    """Apply Archetype 1 marginal multiplier to clustered secondaries and compute Low/Likely/High."""
    bands = weights["uncertainty_bands"]
    marginal = float(weights["archetype_overrides"]["archetype_1_marginal_multiplier"])
    day_hrs = float(weights["hours_per_person_day"])
    savings_hrs = 0.0

    for rec in records:
        if rec["consolidation_cluster"] and not rec["is_cluster_primary"]:
            saved = round(rec["raw_likely_hrs"] * (1.0 - marginal), 2)
            savings_hrs += saved
            for k in ("data_etl_hrs", "queries_bi_hrs", "ui_forms_hrs", "reports_hrs", "vba_com_hrs", "overhead_rls_hrs"):
                rec[k] = round(rec[k] * marginal, 2)
            likely = round(rec["raw_likely_hrs"] * marginal, 2)
        else:
            likely = rec["raw_likely_hrs"]

        rec["likely_hrs"] = likely
        rec["low_hrs"] = round(likely * float(bands["low_multiplier"]), 2)
        rec["high_hrs"] = round(likely * float(bands["high_multiplier"]), 2)
        rec["likely_person_days"] = round(likely / day_hrs, 2)
    return round(savings_hrs, 2)


def write_csv(records: list[dict[str, Any]], out_csv: Path) -> None:
    fields = [
        "department",
        "db_slug",
        "export_status",
        "archetype",
        "consolidation_cluster",
        "is_cluster_primary",
        "asm01_compliant",
        "rls_required",
        "local_split_tables",
        "odbc_tables",
        "queries",
        "sql_traps",
        "simple_forms",
        "complex_forms",
        "reports",
        "vba_loc",
        "data_etl_hrs",
        "queries_bi_hrs",
        "ui_forms_hrs",
        "reports_hrs",
        "vba_com_hrs",
        "overhead_rls_hrs",
        "low_hrs",
        "likely_hrs",
        "high_hrs",
        "likely_person_days",
        "risk_flags",
    ]
    with out_csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for rec in records:
            row = {k: rec[k] for k in fields if k != "risk_flags"}
            row["risk_flags"] = ";".join(rec["risk_flags"])
            writer.writerow(row)


def write_summary_md(
    records: list[dict[str, Any]],
    clusters: list[dict[str, Any]],
    unique_odbc_sources: list[str],
    odbc_amortized_hrs: float,
    consolidation_savings_hrs: float,
    weights: dict[str, Any],
    out_md: Path,
) -> dict[str, Any]:
    day_hrs = float(weights["hours_per_person_day"])
    bands = weights["uncertainty_bands"]
    fixed_map = weights["fixed_wave0_platform_hours"]
    fixed_platform_hrs = round(sum(float(v) for v in fixed_map.values()), 2)

    db_likely = round(sum(r["likely_hrs"] for r in records), 2)
    grand_likely = round(fixed_platform_hrs + odbc_amortized_hrs + db_likely, 2)
    grand_low = round(grand_likely * float(bands["low_multiplier"]), 2)
    grand_high = round(grand_likely * float(bands["high_multiplier"]), 2)

    # Department roll-up
    by_dept: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        by_dept[r["department"]].append(r)

    # Archetype roll-up
    arch_order = ["0", "1", "2", "3a", "3b", "3c", "4"]
    by_arch: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        by_arch[r["archetype"]].append(r)

    complex_3c_4 = [r for r in records if r["archetype"] in ("3c", "4")]
    complex_share_dbs = round((len(complex_3c_4) / len(records)) * 100.0, 1) if records else 0.0
    complex_share_hrs = round((sum(r["likely_hrs"] for r in complex_3c_4) / db_likely) * 100.0, 1) if db_likely else 0.0

    # Skill-lane roll-up
    skill_totals = {
        "Data / Oracle-OceanBase DDL & ETL": round(sum(r["data_etl_hrs"] for r in records) + odbc_amortized_hrs, 2),
        "Queries / SQL Transpilation & HTAP Views": round(sum(r["queries_bi_hrs"] for r in records), 2),
        "FastAPI / HTMX / Tabulator Forms & UI": round(sum(r["ui_forms_hrs"] for r in records), 2),
        "Reports (IT-Authored FastAPI / Excel / WeasyPrint / Typst)": round(sum(r["reports_hrs"] for r in records), 2),
        "VBA / Python Services & COM Remediation": round(sum(r["vba_com_hrs"] for r in records), 2),
        "Per-DB Governance, DBMS_RLS, UAT & Cutover": round(sum(r["overhead_rls_hrs"] for r in records), 2),
        "Fixed Wave 0 Platform Setup": fixed_platform_hrs,
    }

    lines = [
        "# MS Access Portfolio Migration Effort Forecast",
        "",
        f"- **Databases Assessed:** {len(records)}",
        f"- **Target Architecture:** OceanBase Enterprise Oracle Mode HTAP (Oracle Database 23ai Free Docker in Months 1–3 Dev/CI) + Unified Portal + FastAPI/HTMX/Tabulator + WeasyPrint/Typst/`openpyxl` + Corporate S3 (`ASM-05`)",
        f"- **Person-Day Basis:** {day_hrs:g} hrs/day | **Uncertainty Bands:** Low `{bands['low_multiplier']}x`, Likely `{bands['likely_multiplier']}x`, High `{bands['high_multiplier']}x`",
        "",
        "## 1. Executive Effort Roll-Up",
        "",
        "| Component | Low (hrs) | Likely (hrs) | High (hrs) | Likely (Person-Days) |",
        "| :--- | ---: | ---: | ---: | ---: |",
        f"| Fixed Wave 0 Platform Setup | {fixed_platform_hrs * bands['low_multiplier']:.1f} | {fixed_platform_hrs:.1f} | {fixed_platform_hrs * bands['high_multiplier']:.1f} | {fixed_platform_hrs / day_hrs:.1f} |",
        f"| Amortized External ODBC / ERP Integrations ({len(unique_odbc_sources)} unique source(s)) | {odbc_amortized_hrs * bands['low_multiplier']:.1f} | {odbc_amortized_hrs:.1f} | {odbc_amortized_hrs * bands['high_multiplier']:.1f} | {odbc_amortized_hrs / day_hrs:.1f} |",
        f"| Per-Database Migration Effort ({len(records)} DBs) | {db_likely * bands['low_multiplier']:.1f} | {db_likely:.1f} | {db_likely * bands['high_multiplier']:.1f} | {db_likely / day_hrs:.1f} |",
        f"| **GRAND TOTAL** | **{grand_low:.1f}** | **{grand_likely:.1f}** | **{grand_high:.1f}** | **{grand_likely / day_hrs:.1f}** |",
        "",
        f"> **Pareto Risk Concentration:** Archetypes `3c + 4` represent **{len(complex_3c_4)} of {len(records)} DBs ({complex_share_dbs}%)** and consume **{complex_share_hrs}% of per-DB migration effort**.",
        f"> **Archetype 1 Consolidation Savings:** Detected **{len(clusters)} cluster(s)** saving an estimated **{consolidation_savings_hrs:.1f} hrs ({consolidation_savings_hrs / day_hrs:.1f} person-days)**.",
        "",
        "## 2. Effort by Department Folder",
        "",
        "| Department | DB Count | Low (hrs) | Likely (hrs) | High (hrs) | Likely (Person-Days) | High-Risk DBs (`3c`/`4`) |",
        "| :--- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for dept in sorted(by_dept.keys()):
        d_recs = by_dept[dept]
        d_low = sum(r["low_hrs"] for r in d_recs)
        d_lik = sum(r["likely_hrs"] for r in d_recs)
        d_hi = sum(r["high_hrs"] for r in d_recs)
        d_risk = sum(1 for r in d_recs if r["archetype"] in ("3c", "4"))
        lines.append(
            f"| `{dept}` | {len(d_recs)} | {d_low:.1f} | {d_lik:.1f} | {d_hi:.1f} | {d_lik / day_hrs:.1f} | {d_risk} |"
        )

    lines.extend([
        "",
        "## 3. Effort by Disposition Archetype",
        "",
        "| Archetype | DB Count | Share of Estate | Likely (hrs) | Likely (Person-Days) | Avg hrs/DB |",
        "| :---: | ---: | ---: | ---: | ---: | ---: |",
    ])
    for arch in arch_order:
        a_recs = by_arch.get(arch, [])
        if not a_recs:
            continue
        a_lik = sum(r["likely_hrs"] for r in a_recs)
        share = (len(a_recs) / len(records)) * 100.0 if records else 0.0
        avg = a_lik / len(a_recs)
        lines.append(
            f"| **{arch}** | {len(a_recs)} | {share:.1f}% | {a_lik:.1f} | {a_lik / day_hrs:.1f} | {avg:.1f} |"
        )

    lines.extend([
        "",
        "## 4. Effort by Skill Lane",
        "",
        "| Skill Lane | Likely (hrs) | Likely (Person-Days) | Share of Total |",
        "| :--- | ---: | ---: | ---: |",
    ])
    for lane, hrs in skill_totals.items():
        pct = (hrs / grand_likely * 100.0) if grand_likely else 0.0
        lines.append(f"| {lane} | {hrs:.1f} | {hrs / day_hrs:.1f} | {pct:.1f}% |")

    if clusters:
        lines.extend([
            "",
            "## 5. Detected Archetype 1 Consolidation Clusters",
            "",
            "| Cluster | Primary Blueprint DB | Members | Avg Table Similarity |",
            "| :---: | :--- | :--- | ---: |",
        ])
        for c in clusters:
            lines.append(
                f"| `{c['cluster_id']}` | `{c['primary_db']}` | {', '.join(f'`{m}`' for m in c['members'])} | {c['avg_jaccard_similarity']:.2f} |"
            )

    top_dbs = sorted(records, key=lambda r: -r["likely_hrs"])[:10]
    lines.extend([
        "",
        "## 6. Top Effort & Highest-Risk Databases",
        "",
        "| DB (`dept/slug`) | Archetype | Tables | Queries | Forms (Cplx) | Reports | VBA LOC | Likely (hrs) | Risk Flags |",
        "| :--- | :---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |",
    ])
    for r in top_dbs:
        flags = ", ".join(r["risk_flags"]) if r["risk_flags"] else "None"
        lines.append(
            f"| `{r['db_key']}` | **{r['archetype']}** | {r['local_split_tables']} | {r['queries']} | "
            f"{r['simple_forms'] + r['complex_forms']} ({r['complex_forms']}) | {r['reports']} | {r['vba_loc']} | "
            f"{r['likely_hrs']:.1f} | {flags} |"
        )

    asm01_fails = [r for r in records if not r["asm01_compliant"]]
    unexported = [r for r in records if r["export_status"] != "exported"]
    if asm01_fails or unexported:
        lines.extend(["", "## 7. Actionable Exceptions Requiring Immediate Review", ""])
        for r in asm01_fails:
            lines.append(f"- **ASM-01 Violation (Attachment/OLE column):** `{r['db_key']}` — log in `OPS-03` and verify scope before Stage 3.")
        for r in unexported:
            lines.append(f"- **Unexported DB ({r['export_status']}):** `{r['db_key']}` — locate editable `.accdb`/`.mdb` source or route to `SKILL-EX4`.")

    lines.extend([
        "",
        "## 8. Post-Pilot Calibration Rule (`GOV-002`)",
        "",
        "After completing Wave 0 Pilot Apps #1–#3, replace the default weights in `scripts/effort_weights.json` with your squad's measured hours per form, query, and 100 VBA LOC, then re-run `estimate_portfolio_effort.py` to tighten the remaining portfolio projection.",
        "",
    ])

    out_md.write_text("\n".join(lines), encoding="utf-8")
    return {
        "db_count": len(records),
        "fixed_platform_hrs": fixed_platform_hrs,
        "unique_odbc_sources": unique_odbc_sources,
        "odbc_amortized_hrs": odbc_amortized_hrs,
        "db_likely_hrs": db_likely,
        "grand_low_hrs": grand_low,
        "grand_likely_hrs": grand_likely,
        "grand_high_hrs": grand_high,
        "grand_likely_person_days": round(grand_likely / day_hrs, 2),
        "consolidation_savings_hrs": consolidation_savings_hrs,
        "complex_3c_4_db_pct": complex_share_dbs,
        "complex_3c_4_effort_pct": complex_share_hrs,
        "skill_totals": skill_totals,
    }


def main() -> int:
    default_weights = Path(__file__).resolve().parent / "effort_weights.json"
    parser = argparse.ArgumentParser(description="Project portfolio-wide MS Access migration effort from exported folders.")
    parser.add_argument("exports_root", type=Path, help="Root folder containing <department>/<db_slug>/ (or <db_slug>/) scrubbed exports")
    parser.add_argument("--out-dir", type=Path, required=True, help="Output directory for CSV, Markdown summary, and JSON report")
    parser.add_argument("--weights", type=Path, default=default_weights, help="Path to effort_weights.json calibration config")
    parser.add_argument("--export-manifest", type=Path, help="Optional export_manifest.csv from batch_export_access_vcs.ps1 (includes compiled .accde/.mde & failures)")
    parser.add_argument("--business-triage", type=Path, help="Optional CSV (db_key,active_last_12m,rls_required,notes) for Archetype 0 & DBMS_RLS overrides")
    parser.add_argument("--similarity-threshold", type=float, default=0.70, help="Jaccard table-name similarity threshold for Archetype 1 clustering (default: 0.70)")
    args = parser.parse_args()

    if not args.exports_root.exists():
        print(f"Error: exports root not found: {args.exports_root}", file=sys.stderr)
        return 2

    weights = json.loads(args.weights.read_text(encoding="utf-8"))
    triage_map = load_business_triage(args.business_triage)
    manifest_rows = load_export_manifest(args.export_manifest)

    discovered = discover_exports(args.exports_root)
    records: list[dict[str, Any]] = []
    seen_keys: set[str] = set()

    for dept, slug, exp_path in discovered:
        db_key = f"{dept}/{slug}".lower()
        triage_row = triage_map.get(db_key) or triage_map.get(slug.lower()) or {}
        analysis = analyzer.analyze_export(exp_path)
        rec = score_exported_record(dept, slug, analysis, weights, triage_row)
        records.append(rec)
        seen_keys.add(db_key)

    for row in manifest_rows:
        status = (row.get("export_status") or "").strip().lower()
        if status == "exported":
            continue
        dept = row.get("department") or "default"
        slug = row.get("db_slug") or Path(row.get("source_file", "unknown")).stem
        db_key = f"{dept}/{slug}".lower()
        if db_key in seen_keys:
            continue
        triage_row = triage_map.get(db_key) or triage_map.get(slug.lower()) or {}
        records.append(score_unexported_record(row, weights, triage_row))
        seen_keys.add(db_key)

    if not records:
        print(f"Error: no msaccess-vcs-addin export folders or manifest entries found under {args.exports_root}", file=sys.stderr)
        return 1

    clusters = detect_consolidation_clusters(records, threshold=args.similarity_threshold)
    consolidation_savings_hrs = apply_bands_and_consolidation(records, weights)

    unique_odbc_sources = sorted({
        src
        for r in records
        if r["archetype"] != "0"
        for src in r.get("external_odbc_sources", [])
    })
    odbc_amortized_hrs = round(
        len(unique_odbc_sources) * float(weights["feature_hours"]["unique_external_odbc_source_integration"]), 2
    )

    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_csv = args.out_dir / "portfolio_effort_forecast.csv"
    out_md = args.out_dir / "PORTFOLIO_EFFORT_SUMMARY.md"
    out_json = args.out_dir / "portfolio_effort_forecast.json"

    write_csv(records, out_csv)
    summary = write_summary_md(
        records, clusters, unique_odbc_sources, odbc_amortized_hrs, consolidation_savings_hrs, weights, out_md
    )

    json_payload = {
        "summary": summary,
        "clusters": clusters,
        "databases": [{k: v for k, v in r.items() if k != "table_set"} for r in records],
    }
    out_json.write_text(json.dumps(json_payload, indent=2) + "\n", encoding="utf-8")

    print(f"Portfolio Effort Forecast complete ({len(records)} DBs across {len({r['department'] for r in records})} department(s)):")
    print(
        f"  Grand Total: {summary['grand_low_hrs']:.1f}h (Low) | {summary['grand_likely_hrs']:.1f}h (Likely, "
        f"{summary['grand_likely_person_days']:.1f} person-days) | {summary['grand_high_hrs']:.1f}h (High)"
    )
    print(f"  Consolidation Clusters Detected: {len(clusters)} (est. savings {consolidation_savings_hrs:.1f}h)")
    print(f"  Outputs written to: {args.out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
