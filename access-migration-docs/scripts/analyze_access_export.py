#!/usr/bin/env python3
"""Stage 2 Automated Structural Analyzer & ASM-01 Validator for scrubbed msaccess-vcs-addin exports.

Inspects legacy_exports/<db_slug>/ to:
  1. Verify GOV-004 ASM-01 (flags any Attachment / OLE Object column and exits non-zero if found).
  2. Count tables (local, linked Access, external ODBC), MVFs/Data Macros, queries (Lanes 1-4),
     simple vs. complex forms, reports (analytical/banded hints), macros, and VBA LOC.
  3. Detect Oracle/OceanBase Oracle-Mode SQL semantic traps (SPEC-03) and VBA/COM traps (SPEC-06).
  4. Recommend a preliminary Archetype (2/3a/3b/3c/4) and emit machine-readable JSON for portfolio
     effort estimation (scripts/estimate_portfolio_effort.py).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ASM01_PATTERNS = [
    re.compile(r"(?i)\b(dbAttachment|Attachment|OLEOBJECT|OLE\s+Object|LONGBINARY|IMAGE)\b"),
    re.compile(r'(?i)"Type"\s*:\s*(101|11)\b'),  # DAO dbAttachment=101, dbLongBinary=11
]

SQL_TRAPS: dict[str, re.Pattern[str]] = {
    "TOP_N_TIES": re.compile(r"(?i)\bSELECT\s+(?:DISTINCT\s+)?TOP\s+\d+"),
    "DATEDIFF_BOUNDARY": re.compile(r"(?i)\bDateDiff\s*\("),
    "ACCESS_LIKE_WILDCARD": re.compile(r"(?i)\bLIKE\s+['\"][^'\"]*[\*\?\#\[][^'\"]*['\"]"),
    "FIRST_LAST_AGG": re.compile(r"(?i)\b(First|Last)\s*\("),
    "AMPERSAND_CONCAT": re.compile(r"(?<!&)&(?!&)"),
    "EMPTY_STRING_IS_NULL": re.compile(r"(?i)(=\s*['\"]{2}|<>\s*['\"]{2}|\bLen\s*\()"),
    "DELETE_DISTINCTROW": re.compile(r"(?i)\bDELETE\s+DISTINCTROW\b"),
    "CROSSTAB_PIVOT": re.compile(r"(?i)\bTRANSFORM\b[\s\S]*\bPIVOT\b"),
    "YES_NO_NEG_ONE": re.compile(r"(?i)(=\s*-1\b|SUM\s*\(\s*Abs\s*\()"),
    "NON_PORTABLE_ORACLE_PKG": re.compile(r"(?i)\b(UTL_FILE|UTL_HTTP|DBMS_AQ)\b"),
}

VBA_TRAPS: dict[str, re.Pattern[str]] = {
    "BANKERS_ROUND": re.compile(r"(?i)\bRound\s*\("),
    "EAGER_IIF_SWITCH": re.compile(r"(?i)\b(IIf|Choose|Switch)\s*\("),
    "OPTION_BASE_1": re.compile(r"(?i)\bOption\s+Base\s+1\b"),
    "ON_ERROR_RESUME_NEXT": re.compile(r"(?i)\bOn\s+Error\s+Resume\s+Next\b"),
    "DAO_CURSOR_LOOP": re.compile(r"(?i)\bDo\s+While\s+Not\s+\w+\.EOF\b"),
    "DOMAIN_AGGREGATE": re.compile(r"(?i)\b(DLookup|DCount|DSum|DMax|DMin)\s*\("),
    "COM_OUTLOOK": re.compile(r"(?i)(Outlook\.Application|DoCmd\.SendObject|CDO\.Message)"),
    "COM_EXCEL": re.compile(r"(?i)(Excel\.Application|TransferSpreadsheet)"),
    "COM_FSO_UNC": re.compile(r"(?i)(Scripting\.FileSystemObject|\\\\[A-Za-z0-9_.-]+\\)"),
    "WIN32_OR_ACTIVEX": re.compile(r"(?i)(Declare\s+(?:PtrSafe\s+)?(?:Function|Sub)|MSComCtl|ActiveX|SendKeys)"),
}

MVF_PATTERN = re.compile(r"(?i)(AllowMultipleValues\s*[:=]\s*True|dbComplex)")
DATA_MACRO_PATTERN = re.compile(r"(?i)(<DataMacros\b|BeforeChange|AfterInsert|AfterUpdate|AfterDelete)")
ODBC_DSN_PATTERN = re.compile(r"(?i)\b(?:DSN|SERVER|DBQ)\s*=\s*([^;\"'\r\n]+)")
COMPLEX_FORM_LAYOUT_PATTERN = re.compile(r"(?i)(\bBegin\s+Subform\b|\bSubform\b|\bTabCtl\b|\bRowSource\b.*\bSELECT\b)")
BANDED_REPORT_PATTERN = re.compile(r"(?i)(\bGroupLevel\b|\bBegin\s+BreakLevel\b|\bForceNewPage\b|\bBegin\s+SubReport\b)")


def extract_startup_info(export_dir: Path) -> dict[str, object]:
    """Extract StartUpForm from dbs-properties.json and OpenForm actions from macros/AutoExec.macro (FIND-023)."""
    startup_form: str | None = None
    dbs_props_path = export_dir / "dbs-properties.json"
    if dbs_props_path.is_file():
        try:
            props = json.loads(read_safe(dbs_props_path))
            items = props.get("Items", {})
            if isinstance(items, dict):
                sf = items.get("StartUpForm")
                if isinstance(sf, dict) and sf.get("Value"):
                    startup_form = str(sf["Value"]).strip()
        except json.JSONDecodeError:
            pass

    autoexec_actions: list[dict[str, str]] = []
    autoexec_path = export_dir / "macros" / "AutoExec.macro"
    if autoexec_path.is_file():
        text = read_safe(autoexec_path)
        for block in re.findall(r"Begin\s*\r?\n(.*?)\r?\nEnd", text, re.S):
            act_m = re.search(r'Action\s*=\s*"([^"]+)"', block)
            if not act_m:
                continue
            args = re.findall(r'Argument\s*=\s*"((?:\\.|[^"\\])*)"', block)
            cond_m = re.search(r'Condition\s*=\s*"((?:\\.|[^"\\])*)"', block)
            entry: dict[str, str] = {"action": act_m.group(1)}
            if args and args[0]:
                entry["target"] = args[0].replace('\\"', '"')
            if cond_m:
                entry["condition"] = cond_m.group(1).replace('\\"', '"')
            autoexec_actions.append(entry)

    return {
        "startup_form": startup_form,
        "autoexec_actions": autoexec_actions,
    }


def extract_form_inventory(form_path: Path) -> dict[str, object]:
    """Extract DefaultView, SplitFormOrientation, CommandButtons, Subforms, and Tab Pages from a .form file."""
    text = read_safe(form_path)
    meta: dict[str, object] = {"name": form_path.stem}
    for key, out_key in (
        ("RecordSource", "record_source"),
        ("DefaultView", "default_view"),
        ("SplitFormOrientation", "split_form_orientation"),
        ("Caption", "caption"),
        ("PopUp", "popup"),
        ("Modal", "modal"),
    ):
        m = re.search(rf"^\s{{4}}{key}\s*=\s*(.+)$", text, re.M)
        if m:
            meta[out_key] = m.group(1).strip().strip('"')

    buttons: list[dict[str, str]] = []
    subforms: list[dict[str, str]] = []
    tabs: list[dict[str, str]] = []
    interactive_controls: list[dict[str, str]] = []

    stack: list[dict[str, object]] = []
    for line in text.splitlines():
        m_begin = re.match(r"^(\s*)Begin\s+(\w+)", line)
        if m_begin:
            ctype = m_begin.group(2)
            node: dict[str, object] = {"type": ctype, "props": {}}
            stack.append(node)
            continue
        if re.match(r"^\s*End$", line) and stack:
            popped = stack.pop()
            ctype = str(popped["type"])
            props = popped["props"]
            assert isinstance(props, dict)
            name = str(props.get("Name", "")).strip('"')
            caption = str(props.get("Caption", "")).strip('"')
            if ctype == "CommandButton" and name:
                buttons.append({"name": name, "caption": caption})
            elif ctype == "Subform" and name:
                subforms.append(
                    {
                        "name": name,
                        "source_object": str(props.get("SourceObject", "")).strip('"'),
                    }
                )
            elif ctype == "Page" and name:
                tabs.append({"name": name, "caption": caption})
            elif ctype in ("ComboBox", "CheckBox", "OptionGroup", "ToggleButton") and name:
                if any(k in props for k in ("OnClick", "AfterUpdate", "OnDblClick")):
                    interactive_controls.append({"type": ctype, "name": name, "caption": caption})
            continue
        if stack:
            cur_props = stack[-1]["props"]
            assert isinstance(cur_props, dict)
            for k in ("Name", "Caption", "SourceObject", "OnClick", "AfterUpdate", "OnDblClick"):
                mk = re.match(rf"^\s+{k}\s*=\s*(.+)$", line)
                if mk and k not in cur_props:
                    cur_props[k] = mk.group(1).strip()

    meta["buttons"] = buttons
    meta["subforms"] = subforms
    meta["tabs"] = tabs
    meta["interactive_controls"] = interactive_controls
    return meta


def read_safe(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="ignore")


def count_code_lines(text: str) -> int:
    return sum(1 for ln in text.splitlines() if ln.strip() and not ln.strip().startswith("'"))


def extract_sanitized_odbc_source(content: str) -> str | None:
    m = ODBC_DSN_PATTERN.search(content)
    if not m:
        return None
    val = m.group(1).strip()
    if not val or "REDACTED" in val.upper():
        return "UNKNOWN_ODBC_SOURCE"
    return val.lower()


def _normalize_excluded_columns(excluded_columns: set[str] | None) -> set[str]:
    """Normalize audited ASM-01 exclusions to case-insensitive Table.Column keys."""
    normalized: set[str] = set()
    for item in excluded_columns or set():
        key = str(item).strip()
        if "." in key:
            table, column = key.split(".", 1)
            normalized.add(f"{table.strip().lower()}.{column.strip().lower()}")
    return normalized


def _strip_excluded_xml_columns(
    root: ET.Element,
    table_stem: str,
    excluded_columns: set[str],
) -> list[str]:
    """Remove audited ASM-01 excluded column elements from an XML tbldef before regex scanning."""
    xsd_ns = "{http://www.w3.org/2001/XMLSchema}"
    applied: list[str] = []
    for parent in root.iter():
        for child in list(parent):
            if child.tag != f"{xsd_ns}element":
                continue
            col_name = child.attrib.get("name", "")
            if not col_name or col_name.lower() == "dataroot":
                continue
            normalized_name = col_name.replace("_x0020_", " ").replace("_x002F_", "/")
            key = f"{table_stem.lower()}.{normalized_name.lower()}"
            if key in excluded_columns:
                parent.remove(child)
                applied.append(f"{table_stem}.{normalized_name}")
    return applied


def analyze_export(export_dir: Path, excluded_columns: set[str] | None = None) -> dict[str, object]:
    tbldefs_dir = export_dir / "tbldefs"
    queries_dir = export_dir / "queries"
    forms_dir = export_dir / "forms"
    reports_dir = export_dir / "reports"
    macros_dir = export_dir / "macros"
    modules_dir = export_dir / "modules"
    tdmacros_dirs = [export_dir / "tdmacros", export_dir / "tmacros"]
    imexspecs_dir = export_dir / "imexspecs"

    local_tables: list[str] = []
    linked_access_tables: list[str] = []
    linked_odbc_tables: list[str] = []
    external_odbc_sources: set[str] = set()
    mvf_tables: set[str] = set()
    data_macro_tables: set[str] = set()
    normalized_exclusions = _normalize_excluded_columns(excluded_columns)
    asm01_exclusions_applied: set[str] = set()
    asm01_violations: list[str] = []
    append_only_fields: list[str] = []
    validation_rules: list[str] = []
    default_value_fields: list[str] = []

    if tbldefs_dir.exists():
        seen_tables: set[str] = set()
        for f in sorted(tbldefs_dir.iterdir()):
            if not f.is_file():
                continue
            stem = f.stem
            content = read_safe(f)
            asm01_scan_content = content
            if f.suffix.lower() == ".xml" and normalized_exclusions:
                try:
                    scan_root = ET.fromstring(content)
                    applied = _strip_excluded_xml_columns(scan_root, stem, normalized_exclusions)
                    if applied:
                        asm01_exclusions_applied.update(applied)
                        asm01_scan_content = ET.tostring(scan_root, encoding="unicode")
                except ET.ParseError:
                    pass
            for pat in ASM01_PATTERNS:
                if pat.search(asm01_scan_content):
                    asm01_violations.append(f"{f.relative_to(export_dir)}: matched {pat.pattern}")
            if MVF_PATTERN.search(content):
                mvf_tables.add(stem)
            if DATA_MACRO_PATTERN.search(content):
                data_macro_tables.add(stem)
            if f.suffix.lower() == ".xml":
                try:
                    root = ET.fromstring(content)
                    od_ns = "{urn:schemas-microsoft-com:officedata}"
                    xsd_ns = "{http://www.w3.org/2001/XMLSchema}"
                    for tprop in root.findall(f".//{od_ns}tableProperty"):
                        if tprop.attrib.get("name") == "ValidationRule" and tprop.attrib.get("value"):
                            validation_rules.append(f"{stem}: {tprop.attrib['value']}")
                    for col_el in root.findall(f".//{xsd_ns}sequence/{xsd_ns}element"):
                        raw_cn = col_el.attrib.get("name", "")
                        if not raw_cn or raw_cn.lower() == "dataroot":
                            continue
                        cn = raw_cn.replace("_x0020_", " ").replace("_x002F_", "/")
                        for fp in col_el.findall(f".//{od_ns}fieldProperty"):
                            pname = fp.attrib.get("name", "")
                            pval = fp.attrib.get("value", "")
                            if pname == "AppendOnly" and pval == "1":
                                append_only_fields.append(f"{stem}.{cn}")
                            elif pname == "ValidationRule" and pval:
                                validation_rules.append(f"{stem}.{cn}: {pval}")
                            elif pname == "DefaultValue" and pval:
                                default_value_fields.append(f"{stem}.{cn}={pval}")
                except ET.ParseError:
                    pass
            if re.search(r"(?i)ODBC;", content):
                src = extract_sanitized_odbc_source(content)
                if src:
                    external_odbc_sources.add(src)
            if stem in seen_tables:
                continue
            seen_tables.add(stem)
            if re.search(r"(?i)ODBC;", content):
                linked_odbc_tables.append(stem)
            elif re.search(r"(?i);DATABASE=", content):
                linked_access_tables.append(stem)
            else:
                local_tables.append(stem)

    for tmacros_dir in tdmacros_dirs:
        if tmacros_dir.exists():
            for tm in sorted(tmacros_dir.iterdir()):
                if tm.is_file():
                    data_macro_tables.add(tm.stem)

    imex_specs: list[str] = (
        sorted({f.stem for f in imexspecs_dir.iterdir() if f.is_file()}) if imexspecs_dir.exists() else []
    )

    # Parse vbe-references.json for external COM / ActiveX library dependencies (FIND-051)
    vbe_references: list[dict[str, str]] = []
    external_com_references: list[str] = []
    core_vbe_refs = {"vba", "access", "stdole", "dao", "adodb"}
    vbe_refs_path = export_dir / "vbe-references.json"
    if vbe_refs_path.exists():
        try:
            vr_data = json.loads(read_safe(vbe_refs_path))
            for rname, rmeta in (vr_data.get("Items") or {}).items():
                if not isinstance(rmeta, dict):
                    continue
                vbe_references.append(
                    {
                        "name": str(rname),
                        "guid": str(rmeta.get("GUID") or ""),
                        "version": str(rmeta.get("Version") or ""),
                    }
                )
                if str(rname).lower() not in core_vbe_refs:
                    external_com_references.append(str(rname))
        except (ValueError, TypeError):
            pass

    # Extract extra dbs-properties.json metadata (AppTitle, ANSI Query Mode, Default Zoom Level)
    dbs_meta: dict[str, object] = {}
    dbs_props_path = export_dir / "dbs-properties.json"
    if dbs_props_path.exists():
        try:
            d_items = (json.loads(read_safe(dbs_props_path)).get("Items") or {})
            if isinstance(d_items, dict):
                for prop_k, out_k in (
                    ("AppTitle", "app_title"),
                    ("ANSI Query Mode", "ansi_query_mode"),
                    ("Default Zoom Level", "default_zoom_level"),
                    ("QueryTimeout", "query_timeout"),
                ):
                    ent = d_items.get(prop_k)
                    if isinstance(ent, dict) and ent.get("Value") not in (None, ""):
                        dbs_meta[out_k] = ent.get("Value")
        except (ValueError, TypeError):
            pass

    queries: list[dict[str, object]] = []
    lane_counts = {1: 0, 2: 0, 3: 0, 4: 0}
    total_sql_traps = 0
    if queries_dir.exists():
        for f in sorted(queries_dir.glob("*.sql")):
            sql = read_safe(f)
            traps = [name for name, pat in SQL_TRAPS.items() if pat.search(sql)]
            total_sql_traps += len(traps)
            if re.search(r"(?i)^\s*(INSERT|UPDATE|DELETE)\b|\bINTO\b", sql):
                lane = 4
            elif "CROSSTAB_PIVOT" in traps:
                lane = 3
            elif any(re.search(rf"(?i)\b{re.escape(t)}\b", sql) for t in linked_odbc_tables):
                lane = 2
            else:
                lane = 1
            q_json_path = f.with_suffix(".json")
            q_type = None
            q_hidden = False
            q_passthrough = False
            if q_json_path.exists():
                try:
                    q_items = (json.loads(read_safe(q_json_path)).get("Items") or {})
                    if isinstance(q_items, dict):
                        q_type = q_items.get("QueryType")
                        q_hidden = bool(q_items.get("Hidden", False))
                        q_passthrough = bool(q_items.get("Connect"))
                except (ValueError, TypeError):
                    pass
            if q_passthrough and lane == 1:
                lane = 2
            lane_counts[lane] += 1
            queries.append(
                {
                    "name": f.stem,
                    "recommended_lane": lane,
                    "traps": traps,
                    "query_type": q_type,
                    "hidden": q_hidden,
                    "passthrough": q_passthrough,
                }
            )

    # Inspect forms (simple vs. complex: subforms, tabs, cascading SQL RowSource, or >40 LOC code-behind)
    form_files_by_stem: dict[str, list[Path]] = {}
    if forms_dir.exists():
        for f in sorted(forms_dir.iterdir()):
            if f.is_file():
                form_files_by_stem.setdefault(f.stem, []).append(f)

    form_names = sorted(form_files_by_stem.keys())
    simple_forms: list[str] = []
    complex_forms: list[str] = []
    form_details: list[dict[str, object]] = []
    conditional_formatting_forms: list[str] = []
    for fname in form_names:
        is_complex = False
        for fp in form_files_by_stem[fname]:
            txt = read_safe(fp)
            if fp.suffix.lower() in (".form", ".txt"):
                form_details.append(extract_form_inventory(fp))
            if fp.suffix.lower() == ".json":
                try:
                    f_items = (json.loads(txt).get("Items") or {})
                    if isinstance(f_items, dict) and f_items.get("ConditionalFormatting"):
                        conditional_formatting_forms.append(fname)
                except (ValueError, TypeError):
                    pass
            if fp.suffix.lower() in (".bas", ".cls") and count_code_lines(txt) > 40:
                is_complex = True
                break
            if COMPLEX_FORM_LAYOUT_PATTERN.search(txt):
                is_complex = True
                break
        if is_complex:
            complex_forms.append(fname)
        else:
            simple_forms.append(fname)

    startup_info = extract_startup_info(export_dir)

    # Inspect reports (standard/Tableau/WeasyPrint vs. banded/Typst ledger)
    report_files_by_stem: dict[str, list[Path]] = {}
    if reports_dir.exists():
        for f in sorted(reports_dir.iterdir()):
            if f.is_file():
                report_files_by_stem.setdefault(f.stem, []).append(f)

    report_names = sorted(report_files_by_stem.keys())
    standard_reports: list[str] = []
    banded_reports: list[str] = []
    for rname in report_names:
        is_banded = False
        for fp in report_files_by_stem[rname]:
            txt = read_safe(fp)
            if fp.suffix.lower() in (".bas", ".cls") and count_code_lines(txt) > 40:
                is_banded = True
                break
            if BANDED_REPORT_PATTERN.search(txt):
                is_banded = True
                break
        if is_banded:
            banded_reports.append(rname)
        else:
            standard_reports.append(rname)

    macro_names = sorted({f.stem for f in macros_dir.iterdir() if f.is_file()}) if macros_dir.exists() else []

    vba_files: list[Path] = []
    for d in (modules_dir, forms_dir, reports_dir):
        if d.exists():
            vba_files.extend(sorted(p for p in d.iterdir() if p.suffix.lower() in (".bas", ".cls")))

    vba_loc = 0
    vba_traps: dict[str, list[str]] = {}
    for vf in vba_files:
        text = read_safe(vf)
        vba_loc += count_code_lines(text)
        found = [name for name, pat in VBA_TRAPS.items() if pat.search(text)]
        if found:
            vba_traps[vf.relative_to(export_dir).as_posix()] = found

    all_vba_flags = {flag for flags in vba_traps.values() for flag in flags}
    total_tables = len(local_tables) + len(linked_access_tables)

    if "WIN32_OR_ACTIVEX" in all_vba_flags:
        archetype = "4"
    elif not form_names and queries and (report_names or linked_odbc_tables):
        archetype = "2"
    elif total_tables > 30 or vba_loc > 2500:
        archetype = "3c"
    elif total_tables >= 15 or vba_loc >= 300 or len(form_names) > 5 or bool(report_names) or bool(complex_forms):
        archetype = "3b"
    else:
        archetype = "3a"

    return {
        "export_dir": str(export_dir),
        "asm01_compliant": len(asm01_violations) == 0,
        "asm01_violations": asm01_violations,
        "asm01_excluded_columns": sorted(asm01_exclusions_applied),
        "asm01_unused_exclusions": sorted(
            excluded for excluded in normalized_exclusions if excluded not in {a.lower() for a in asm01_exclusions_applied}
        ),
        "recommended_archetype": archetype,
        "counts": {
            "local_tables": len(local_tables),
            "linked_access_tables": len(linked_access_tables),
            "linked_odbc_tables": len(linked_odbc_tables),
            "unique_odbc_sources": len(external_odbc_sources),
            "mvf_tables": len(mvf_tables),
            "data_macro_tables": len(data_macro_tables),
            "queries": len(queries),
            "queries_lane_1": lane_counts[1],
            "queries_lane_2": lane_counts[2],
            "queries_lane_3": lane_counts[3],
            "queries_lane_4": lane_counts[4],
            "sql_trap_instances": total_sql_traps,
            "forms": len(form_names),
            "simple_forms": len(simple_forms),
            "complex_forms": len(complex_forms),
            "reports": len(report_names),
            "standard_reports": len(standard_reports),
            "banded_reports": len(banded_reports),
            "macros": len(macro_names),
            "vba_files": len(vba_files),
            "vba_loc": vba_loc,
            "vbe_references": len(vbe_references),
            "external_com_references": len(external_com_references),
            "imex_specs": len(imex_specs),
            "append_only_fields": len(append_only_fields),
            "validation_rules": len(validation_rules),
            "default_value_fields": len(default_value_fields),
            "conditional_formatting_forms": len(conditional_formatting_forms),
        },
        "tables": {
            "local": local_tables,
            "linked_access": linked_access_tables,
            "linked_odbc": linked_odbc_tables,
            "external_odbc_sources": sorted(external_odbc_sources),
            "mvf_tables": sorted(mvf_tables),
            "data_macro_tables": sorted(data_macro_tables),
            "append_only_fields": append_only_fields,
            "validation_rules": validation_rules,
            "default_value_fields": default_value_fields,
        },
        "queries": queries,
        "startup": startup_info,
        "dbs_properties": dbs_meta,
        "forms": form_names,
        "form_breakdown": {"simple": simple_forms, "complex": complex_forms},
        "conditional_formatting_forms": conditional_formatting_forms,
        "form_details": form_details,
        "reports": report_names,
        "report_breakdown": {"standard": standard_reports, "banded": banded_reports},
        "macros": macro_names,
        "imex_specs": imex_specs,
        "vbe_references": vbe_references,
        "external_com_references": external_com_references,
        "vba_traps": vba_traps,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze scrubbed msaccess-vcs-addin export directory.")
    parser.add_argument("export_dir", type=Path, help="Path to scrubbed legacy_exports/<db_slug>/")
    parser.add_argument("--json-out", type=Path, help="Optional path to write JSON analysis report")
    parser.add_argument("--allow-asm01-violation", action="store_true", help="Report ASM-01 violations without exiting 1")
    parser.add_argument(
        "--exclude-columns",
        action="append",
        default=[],
        metavar="Table.Column",
        help=(
            "Audited owner-approved ASM-01 column exclusions (repeatable or comma-separated, e.g. "
            "Employees.Attachments). Excluded columns are reported separately from violations; "
            "all remaining Attachment/OLE columns still fail ASM-01."
        ),
    )
    parser.add_argument(
        "--ir-overrides",
        type=Path,
        help="Optional path to workspace ir_overrides.json; its exclude_columns are applied as audited ASM-01 exclusions.",
    )
    args = parser.parse_args()

    if not args.export_dir.exists():
        print(f"Error: export directory not found: {args.export_dir}", file=sys.stderr)
        return 2

    excluded_columns: set[str] = set()
    for raw in args.exclude_columns:
        excluded_columns.update(part.strip() for part in str(raw).split(",") if part.strip())
    if args.ir_overrides:
        if not args.ir_overrides.is_file():
            print(f"Error: ir_overrides file not found: {args.ir_overrides}", file=sys.stderr)
            return 2
        overrides = json.loads(args.ir_overrides.read_text(encoding="utf-8-sig"))
        for item in overrides.get("exclude_columns", []) or []:
            if isinstance(item, str) and "." in item:
                excluded_columns.add(item.strip())

    report = analyze_export(args.export_dir, excluded_columns=excluded_columns)
    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    counts = report["counts"]
    print(f"Analysis summary for {args.export_dir.name}:")
    print(f"  Recommended Archetype: {report['recommended_archetype']}")
    print(
        f"  Tables: {counts['local_tables']} local, {counts['linked_access_tables']} split-Access, "
        f"{counts['linked_odbc_tables']} external-ODBC ({counts['unique_odbc_sources']} unique source(s))"
    )
    print(
        f"  Objects: {counts['queries']} queries (L1={counts['queries_lane_1']}, L2={counts['queries_lane_2']}, "
        f"L3={counts['queries_lane_3']}, L4={counts['queries_lane_4']}), "
        f"{counts['forms']} forms ({counts['simple_forms']} simple, {counts['complex_forms']} complex), "
        f"{counts['reports']} reports ({counts['standard_reports']} standard, {counts['banded_reports']} banded), "
        f"{counts['macros']} macros, {counts['vba_loc']} VBA LOC"
    )
    if report["vba_traps"]:
        print(f"  VBA/COM traps detected in {len(report['vba_traps'])} file(s).")
    startup = report.get("startup", {})
    if isinstance(startup, dict):
        sf = startup.get("startup_form")
        ae = startup.get("autoexec_actions", [])
        if sf or ae:
            print(f"  Startup: StartUpForm={sf or 'None'}, AutoExec actions={len(ae)}")

    if report.get("asm01_excluded_columns"):
        print(
            "  ASM-01 Audited Exclusions Applied: "
            + ", ".join(str(c) for c in report["asm01_excluded_columns"])
        )
    if report.get("asm01_unused_exclusions"):
        print(
            "  [WARN] ASM-01 Exclusions Not Found in tbldefs: "
            + ", ".join(str(c) for c in report["asm01_unused_exclusions"]),
            file=sys.stderr,
        )

    if not report["asm01_compliant"]:
        print("\nASM-01 VIOLATION DETECTED (GOV-004 — Attachment/OLE Object columns out of scope):", file=sys.stderr)
        for v in report["asm01_violations"]:
            print(f"  - {v}", file=sys.stderr)
        print("Halt Stage 2, log in OPS-03, and re-evaluate ASM-01 before migrating this DB.", file=sys.stderr)
        return 0 if args.allow_asm01_violation else 1

    print("  ASM-01 Check: PASSED (zero Attachment/OLE Object columns detected).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
