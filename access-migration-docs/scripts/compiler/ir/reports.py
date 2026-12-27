"""Parser for msaccess-vcs-addin reports/*.report (bands, ModernChart, DecimalPlaces, footers, page setup)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .access_tree import (
    _collect_nodes_by_type,
    _extract_image_data_uri,
    _find_child_label_caption,
    parse_access_tree,
)
from .naming import BANDED_REPORT_RE, to_slug


def _report_ctrl_visible(props: dict[str, Any]) -> bool:
    """Return False when Access VCS export marks a control hidden (Visible = NotDefault / 0)."""
    return str(props.get("Visible", "-1")).strip().lower() not in ("notdefault", "0", "false")


def _parse_twip(val: Any, default: int = 0) -> int:
    try:
        return int(str(val).strip())
    except (TypeError, ValueError):
        return default


def _classify_report_format(raw_fmt: str | None, py_type: str) -> str | None:
    fmt = (raw_fmt or "").strip()
    fl = fmt.lower()
    if fmt:
        if "$" in fmt or "currency" in fl:
            return "currency"
        if "%" in fmt or "percent" in fl:
            return "percent"
        if "date" in fl or "yyyy" in fl or "mm/dd" in fl:
            return "date"
    if py_type == "datetime":
        return "date"
    return None


def _parse_combobox_lookup(
    row_source: str | None,
    qry_by_legacy: dict[str, dict[str, Any]],
    tbl_by_legacy: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    """Parse MS Access ComboBox SQL RowSource (`SELECT src.ID, src.[Display] FROM src ...`) into lookup metadata."""
    rs = (row_source or "").strip()
    if not rs:
        return None
    m = re.search(r"(?is)\bSELECT\s+(?:DISTINCT\s+)?(.+?)\s+FROM\s+(\[[^\]]+\]|[A-Za-z_][A-Za-z0-9_]*)", rs)
    if not m:
        return None
    proj_raw = m.group(1)
    src_raw = m.group(2).strip("[]").strip()
    src_key = src_raw.lower()
    src_q = qry_by_legacy.get(src_key)
    src_t = tbl_by_legacy.get(src_key)
    if not src_q and not src_t:
        return None

    parts = [p.strip() for p in proj_raw.split(",") if p.strip()]
    if not parts:
        return None

    def _extract_col_attr(expr: str) -> str:
        # Handle optional `AS [Alias]` or `src.[Col Name]` or `[Col Name]`
        alias_m = re.search(r"(?i)\bAS\s+(\[[^\]]+\]|[A-Za-z_][A-Za-z0-9_]*)\s*$", expr)
        if alias_m:
            return to_slug(alias_m.group(1).strip("[]"))
        dot_m = re.search(r"\.\s*(\[[^\]]+\]|[A-Za-z_][A-Za-z0-9_]*)\s*$", expr)
        if dot_m:
            return to_slug(dot_m.group(1).strip("[]"))
        return to_slug(expr.strip("[]"))

    key_attr = _extract_col_attr(parts[0])
    display_attr = _extract_col_attr(parts[1]) if len(parts) >= 2 else key_attr
    return {
        "source_query_slug": src_q["slug"] if src_q else None,
        "source_table_slug": src_t["slug"] if src_t else None,
        "key_attr": key_attr,
        "display_attr": display_attr,
    }


def _extract_query_output_cols(q_obj: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    """Extract computed AS aliases from a saved Access query SQL so reports can bind to them."""
    if not q_obj:
        return {}
    raw_sql = str(q_obj.get("raw_sql") or "")
    out: dict[str, dict[str, Any]] = {}
    for alias in re.findall(r"(?i)\bAS\s+\[([^\]]+)\]", raw_sql):
        clean = alias.strip()
        if clean:
            out[clean.lower()] = {
                "legacy_name": clean,
                "attr_name": to_slug(clean),
                "label": clean,
                "py_type": "str",
            }
    for alias in re.findall(r"(?i)\bAS\s+([A-Za-z_][A-Za-z0-9_]*)\b", raw_sql):
        clean = alias.strip()
        if clean and clean.lower() not in out:
            out[clean.lower()] = {
                "legacy_name": clean,
                "attr_name": to_slug(clean),
                "label": clean.replace("_", " ").title(),
                "py_type": "str",
            }
    return out


def _parse_report_filter_spec(
    raw_filter: str | None,
    filter_on_load: bool,
    col_lookup: dict[str, dict[str, Any]],
) -> dict[str, Any] | None:
    """Parse common MS Access report Filter clauses when FilterOnLoad is active."""
    if not filter_on_load or not raw_filter:
        return None
    f = " ".join(raw_filter.strip().split())
    m = re.match(
        r"(?i)^\[?([^\]=<>]+?)\]?\s+Is\s+Null\s+Or\s+\[?([^\]=<>]+?)\]?\s*(>=|>)\s*Date\s*\(\s*\)$",
        f,
    )
    if m and m.group(1).strip().lower() == m.group(2).strip().lower():
        mc = col_lookup.get(m.group(1).strip().lower())
        if mc:
            return {"kind": "null_or_after_today", "attr": mc["attr_name"], "inclusive": m.group(3) == ">="}
    m = re.match(r"(?i)^\[?([^\]=<>]+?)\]?\s*(<=|<)\s*Date\s*\(\s*\)$", f)
    if m:
        mc = col_lookup.get(m.group(1).strip().lower())
        if mc:
            return {"kind": "on_or_before_today", "attr": mc["attr_name"], "inclusive": m.group(2) == "<="}
    m = re.match(r"(?i)^\[?([^\]=<>]+?)\]?\s+Is\s+Null$", f)
    if m:
        mc = col_lookup.get(m.group(1).strip().lower())
        if mc:
            return {"kind": "is_null", "attr": mc["attr_name"]}
    m = re.match(r"(?i)^\[?([^\]=<>]+?)\]?\s+Is\s+Not\s+Null$", f)
    if m:
        mc = col_lookup.get(m.group(1).strip().lower())
        if mc:
            return {"kind": "is_not_null", "attr": mc["attr_name"]}
    return None


def _parse_decimal_places(raw: Any) -> int | None:
    """Parse MS Access DecimalPlaces property (0..15 explicit; 255 or unset = Auto -> None)."""
    if raw is None:
        return None
    s = str(raw).strip()
    if not s or not s.isdigit():
        return None
    val = int(s)
    if 0 <= val <= 15:
        return val
    return None


def _parse_report_aggregate_expr(
    cs: str,
    col_lookup: dict[str, dict[str, Any]],
    detail_cols: list[dict[str, Any]],
    left_twip: int,
    label_text: str | None,
    raw_fmt: str | None,
    decimal_places: int | None = None,
) -> dict[str, Any] | None:
    """Parse BreakFooter / ReportFooter aggregate expressions (=Sum, =Nz(Sum(...),0), =Count(*), =Avg/Min/Max)."""
    if not cs.startswith("="):
        return None

    kind: str | None = None
    source_attr: str | None = None
    m_cnt = re.search(r"(?i)\bCount\s*\(\s*(\*|\[[^\]]+\]|[A-Za-z_][A-Za-z0-9_]*)\s*\)", cs)
    if m_cnt:
        kind = "count"
        arg = m_cnt.group(1).strip()
        if arg != "*":
            mc = col_lookup.get(arg.strip("[]").lower())
            source_attr = mc["attr_name"] if mc else to_slug(arg.strip("[]"))
    else:
        for fn_name in ("Sum", "Avg", "Min", "Max"):
            m_fn = re.search(rf"(?i)\b{fn_name}\s*\(\s*(\[[^\]]+\]|[A-Za-z_][A-Za-z0-9_]*)\s*\)", cs)
            if m_fn:
                kind = fn_name.lower()
                arg = m_fn.group(1).strip("[]").strip()
                mc = col_lookup.get(arg.lower())
                source_attr = mc["attr_name"] if mc else to_slug(arg)
                break
    if not kind:
        return None

    # Choose alignment column in tabular display
    detail_attrs = [c["attr_name"] for c in detail_cols]
    align_attr: str | None = None
    if source_attr and source_attr in detail_attrs:
        align_attr = source_attr
    elif detail_cols:
        closest = min(detail_cols, key=lambda c: abs(int(c.get("left_twip", 0)) - left_twip))
        align_attr = closest["attr_name"]

    fmt = _classify_report_format(raw_fmt, "int" if kind == "count" else "Decimal")
    return {
        "kind": kind,
        "source_attr": source_attr,
        "align_attr": align_attr,
        "label": (label_text or ("Total" if kind == "count" else "Subtotal")).strip(),
        "format": fmt,
        "decimal_places": decimal_places,
    }


def _parse_single_report(
    rf: Path,
    exports_dir: Path,
    tbl_by_legacy: dict[str, dict[str, Any]],
    qry_by_legacy: dict[str, dict[str, Any]],
    qry_to_tbl: dict[str, str],
) -> dict[str, Any]:
    text = rf.read_text(encoding="utf-8-sig", errors="replace")
    tree = parse_access_tree(text)
    rep_nodes: list[dict[str, Any]] = []
    _collect_nodes_by_type(tree, {"Report"}, rep_nodes)
    rnode = rep_nodes[0] if rep_nodes else tree
    props = rnode["props"]

    record_source = props.get("RecordSource") or None
    resolved_tbl = None
    resolved_qry = None
    if record_source:
        rs_key = record_source.strip().strip("[]").lower()
        if rs_key in qry_by_legacy:
            resolved_qry = qry_by_legacy[rs_key]
        if rs_key in tbl_by_legacy:
            resolved_tbl = tbl_by_legacy[rs_key]
        elif rs_key in qry_to_tbl and qry_to_tbl[rs_key].lower() in tbl_by_legacy:
            resolved_tbl = tbl_by_legacy[qry_to_tbl[rs_key].lower()]

    col_lookup: dict[str, dict[str, Any]] = (
        {c["legacy_name"].lower(): c for c in resolved_tbl["columns"]} if resolved_tbl else {}
    )
    # Merge saved-query computed output aliases (e.g., [File As], [Contact Name])
    for k_alias, meta_alias in _extract_query_output_cols(resolved_qry).items():
        if k_alias not in col_lookup:
            col_lookup[k_alias] = meta_alias

    report_width_twip = _parse_twip(props.get("Width"), 10800)
    page_orientation = "landscape" if report_width_twip > 11520 else "portrait"
    # Read authoritative page setup from companion reports/<Name>.json (FIND-051)
    page_setup: dict[str, Any] = {
        "orientation": page_orientation,
        "paper_size": "Letter",
        "left_in": 0.5,
        "top_in": 0.5,
        "right_in": 0.5,
        "bottom_in": 0.5,
        "columns": 1,
        "column_spacing_in": 0.25,
        "item_layout": None,
    }
    r_json_path = rf.with_suffix(".json")
    if r_json_path.is_file():
        try:
            rj_items = (json.loads(r_json_path.read_text(encoding="utf-8-sig", errors="replace")).get("Items") or {})
            if isinstance(rj_items, dict):
                pr_raw = rj_items.get("Printer")
                mg_raw = rj_items.get("Margins")
                pr: dict[str, Any] = pr_raw if isinstance(pr_raw, dict) else {}
                mg: dict[str, Any] = mg_raw if isinstance(mg_raw, dict) else {}
                ori_raw = str(pr.get("Orientation") or "").strip().lower()
                if ori_raw in ("landscape", "portrait"):
                    page_orientation = ori_raw
                    page_setup["orientation"] = ori_raw
                if pr.get("PaperSize"):
                    page_setup["paper_size"] = str(pr["PaperSize"]).strip()
                for mk, pk in (
                    ("LeftMargin", "left_in"),
                    ("TopMargin", "top_in"),
                    ("RightMargin", "right_in"),
                    ("BotMargin", "bottom_in"),
                    ("Columns", "columns"),
                    ("ColumnSpacing", "column_spacing_in"),
                    ("ItemLayout", "item_layout"),
                ):
                    if mg.get(mk) is not None:
                        page_setup[pk] = mg[mk]
        except (ValueError, TypeError):
            pass
    raw_filter = str(props.get("Filter") or "").strip() or None
    filter_on_load = str(props.get("FilterOnLoad") or "0").strip().lower() in ("255", "-1", "true", "notdefault")
    filter_spec = _parse_report_filter_spec(raw_filter, filter_on_load, col_lookup)

    # Collect PageHeader labels for accurate column header captions
    page_headers: list[dict[str, Any]] = []
    _collect_nodes_by_type(rnode, {"PageHeader"}, page_headers)
    page_header_height = max((_parse_twip(ph["props"].get("Height"), 0) for ph in page_headers), default=0)
    ph_labels: list[dict[str, Any]] = []
    for ph in page_headers:
        lbs: list[dict[str, Any]] = []
        _collect_nodes_by_type(ph, {"Label"}, lbs)
        for lb in lbs:
            lp = lb["props"]
            if not _report_ctrl_visible(lp):
                continue
            cap = str(lp.get("Caption") or "").strip()
            if cap:
                ph_labels.append(
                    {
                        "name": str(lp.get("Name") or "").strip(),
                        "caption": cap,
                        "left": _parse_twip(lp.get("Left"), 0),
                    }
                )

    def _match_page_header_label(ctrl_name: str, ctrl_cs: str, left_twip: int) -> str | None:
        cand_names = {f"{ctrl_name}_label".lower(), f"{ctrl_cs}_label".lower()}
        for pl in ph_labels:
            if pl["name"].lower() in cand_names:
                return pl["caption"]
        best = None
        best_dist = 260
        for pl in ph_labels:
            dist = abs(pl["left"] - left_twip)
            if dist < best_dist:
                best_dist = dist
                best = pl["caption"]
        return best

    # Extract ReportHeader (FormHeader) branding, criteria label, and embedded ModernChart metadata (FIND-077)
    form_headers: list[dict[str, Any]] = []
    _collect_nodes_by_type(rnode, {"FormHeader"}, form_headers)
    header_logo_uri: str | None = None
    header_title: str | None = None
    header_subtitle: str | None = None
    report_charts: list[dict[str, Any]] = []
    _CHART_TYPE_MAP = {9: "pie", 10: "doughnut", 1: "line", 2: "bar", 6: "bar"}
    for fh in form_headers:
        if _parse_twip(fh["props"].get("Height"), 0) == 0:
            continue
        if not header_logo_uri:
            fh_imgs: list[dict[str, Any]] = []
            _collect_nodes_by_type(fh, {"Image"}, fh_imgs)
            for im in fh_imgs:
                if not _report_ctrl_visible(im["props"]):
                    continue
                uri = _extract_image_data_uri(im["props"], exports_dir)
                if uri:
                    header_logo_uri = uri
                    break
        fh_lbls: list[dict[str, Any]] = []
        _collect_nodes_by_type(fh, {"Label"}, fh_lbls)
        cand_hdr_labels: list[tuple[int, int, str, str]] = []
        for lb in fh_lbls:
            lp = lb["props"]
            if not _report_ctrl_visible(lp):
                continue
            cap = str(lp.get("Caption") or "").replace("\\015\\012", " ").strip()
            if not cap or "modern chart is only available" in cap.lower():
                continue
            fsize = _parse_twip(lp.get("FontSize"), 11)
            top_tw = _parse_twip(lp.get("Top"), 0)
            lname = str(lp.get("Name") or "").strip().lower()
            cand_hdr_labels.append((fsize, top_tw, lname, cap))
        if cand_hdr_labels and not header_title:
            title_cands = [x for x in cand_hdr_labels if x[0] >= 14]
            if title_cands:
                best_title = min(title_cands, key=lambda x: (-x[0], x[1]))
                header_title = best_title[3]
        if cand_hdr_labels and not header_subtitle:
            for _fs, _tw, lname, cap in sorted(cand_hdr_labels, key=lambda x: x[1]):
                if cap == header_title:
                    continue
                if any(k in lname for k in ("criteria", "subtitle", "date", "filter")):
                    header_subtitle = cap
                    break
        fh_charts: list[dict[str, Any]] = []
        _collect_nodes_by_type(fh, {"ModernChart"}, fh_charts)
        for ch in fh_charts:
            chp = ch["props"]
            if not _report_ctrl_visible(chp):
                continue
            c_axis_raw = str(chp.get("ChartAxis") or "").strip()
            c_vals_raw = str(chp.get("ChartValues") or "").strip()
            if not c_axis_raw or not c_vals_raw:
                continue
            ax_bare = c_axis_raw.strip("[]").split(".")[-1].strip("[]")
            vl_bare = c_vals_raw.strip("[]").split(".")[-1].strip("[]")
            mc_ax = col_lookup.get(ax_bare.lower())
            mc_vl = col_lookup.get(vl_bare.lower())
            ctype_id = _parse_twip(chp.get("ChartType"), 0)
            report_charts.append(
                {
                    "name": str(chp.get("Name") or "chart").strip(),
                    "chart_type": _CHART_TYPE_MAP.get(ctype_id, "column"),
                    "title": str(chp.get("ChartTitle") or "").strip(),
                    "axis_attr": mc_ax["attr_name"] if mc_ax else to_slug(ax_bare),
                    "value_attr": mc_vl["attr_name"] if mc_vl else to_slug(vl_bare),
                    "format": _classify_report_format(chp.get("PrimaryValuesAxisFormat"), "Decimal"),
                }
            )

    # Extract BreakHeader metadata (lookup ComboBoxes, prefix expressions, label captions, visibility)
    break_headers: list[dict[str, Any]] = []
    _collect_nodes_by_type(rnode, {"BreakHeader"}, break_headers)
    bh_lookups: dict[str, dict[str, Any]] = {}
    bh_labels: dict[str, str] = {}
    bh_prefix_upper: set[str] = set()
    has_visible_break_header = False
    for bh in break_headers:
        bh_height = _parse_twip(bh["props"].get("Height"), 0)
        bh_ctrls: list[dict[str, Any]] = []
        _collect_nodes_by_type(bh, {"TextBox", "ComboBox", "CheckBox"}, bh_ctrls)
        bh_standalone_labels: list[str] = []
        bh_lbl_nodes: list[dict[str, Any]] = []
        _collect_nodes_by_type(bh, {"Label"}, bh_lbl_nodes)
        for lbn in bh_lbl_nodes:
            if _report_ctrl_visible(lbn["props"]):
                lcap = str(lbn["props"].get("Caption") or "").strip().rstrip(":")
                if lcap:
                    bh_standalone_labels.append(lcap)
        if bh_height > 0 and (
            any(_report_ctrl_visible(bc["props"]) for bc in bh_ctrls) or bool(bh_standalone_labels)
        ):
            has_visible_break_header = True
        for bc in bh_ctrls:
            bcp = bc["props"]
            bcs = str(bcp.get("ControlSource") or "").strip()
            if not bcs:
                continue
            if bcs.startswith("="):
                m_pref = re.search(r"(?i)Left\s*\(\s*(?:Nz\s*\(\s*)?\[([^\]]+)\]", bcs)
                if m_pref:
                    bh_prefix_upper.add(m_pref.group(1).strip().lower())
                continue
            bkey = bcs.strip("[]").lower()
            if bc["type"] == "ComboBox":
                lkp = _parse_combobox_lookup(bcp.get("RowSource"), qry_by_legacy, tbl_by_legacy)
                if lkp:
                    bh_lookups[bkey] = lkp
            child_cap = (_find_child_label_caption(bc) or "").strip().rstrip(":")
            if child_cap:
                bh_labels[bkey] = child_cap
            elif len(bh_standalone_labels) == 1:
                bh_labels[bkey] = bh_standalone_labels[0]

    # Extract BreakLevels (grouping & sort hierarchy)
    bl_nodes: list[dict[str, Any]] = []
    _collect_nodes_by_type(rnode, {"BreakLevel"}, bl_nodes)
    break_levels: list[dict[str, Any]] = []
    for bl in bl_nodes:
        bp = bl["props"]
        cs = str(bp.get("ControlSource") or "").strip()
        if not cs:
            continue
        # Skip Access dummy constant BreakLevels (=1, =2, ="...") used for cover pages / page breaks (FIND-069)
        if re.fullmatch(r'=\s*(?:\d+|"[^"]*"|\'[^\']*\')', cs):
            continue
        cs_bare = cs.split(".")[-1].strip("[]") if "." in cs else cs.strip("[]")
        cs_key = cs_bare.lower()
        mc = col_lookup.get(cs_key) or col_lookup.get(cs.strip("[]").lower())
        group_on = _parse_twip(bp.get("GroupOn"), 0)
        group_interval = max(1, _parse_twip(bp.get("GroupInterval"), 1))
        break_levels.append(
            {
                "control_source": cs,
                "attr_name": mc["attr_name"] if mc else to_slug(cs_bare),
                "label": bh_labels.get(cs_key) or (mc["label"] if mc else cs_bare),
                "group_header": "GroupHeader" in bp,
                "group_footer": "GroupFooter" in bp,
                "sort_desc": "SortOrder" in bp,
                "group_on": group_on,
                "group_interval": group_interval,
                "prefix_upper": group_on == 1 or ("GroupHeader" in bp and cs_key in bh_prefix_upper),
                "lookup": bh_lookups.get(cs_key),
            }
        )

    # Extract visible bound detail columns from Section (Detail) nodes, preserving visual order & geometry
    sections: list[dict[str, Any]] = []
    _collect_nodes_by_type(rnode, {"Section"}, sections)
    detail_height = max((_parse_twip(sec["props"].get("Height"), 0) for sec in sections), default=450)
    raw_detail_cols: list[dict[str, Any]] = []
    seen_attrs: set[str] = set()
    for sec in sections:
        ctrls: list[dict[str, Any]] = []
        _collect_nodes_by_type(sec, {"TextBox", "ComboBox", "CheckBox"}, ctrls)
        for ctrl in ctrls:
            cp = ctrl["props"]
            if not _report_ctrl_visible(cp):
                continue
            cs = str(cp.get("ControlSource") or "").strip()
            if not cs:
                continue
            is_multiline = False
            if cs.startswith("="):
                # Recognize Access =ColumnHistory([RecordSource],"Comments",...) -> bind to migrated column
                m_ch = re.search(r'(?i)ColumnHistory\s*\([^,]+,\s*"([^"]+)"', cs)
                if m_ch:
                    cs = m_ch.group(1).strip()
                    is_multiline = True
                else:
                    continue
            cs_bare = cs.split(".")[-1].strip("[]") if "." in cs else cs.strip("[]")
            mc = col_lookup.get(cs_bare.lower()) or col_lookup.get(cs.strip("[]").lower())
            if not mc:
                # Allow query output column even if not declared via explicit AS alias (strip table qualifier, FIND-076)
                if resolved_qry:
                    mc = {
                        "legacy_name": cs_bare,
                        "attr_name": to_slug(cs_bare),
                        "label": cs_bare,
                        "py_type": "str",
                    }
                else:
                    continue
            if mc["attr_name"] in seen_attrs:
                continue
            seen_attrs.add(mc["attr_name"])
            left_twip = _parse_twip(cp.get("Left"), 0)
            top_twip = _parse_twip(cp.get("Top"), 0)
            width_twip = _parse_twip(cp.get("Width"), 1440)
            height_twip = _parse_twip(cp.get("Height"), 270)
            ctrl_name = str(cp.get("Name") or cs).strip()
            lbl = (
                _find_child_label_caption(ctrl)
                or _match_page_header_label(ctrl_name, cs.strip("[]"), left_twip)
                or mc["label"]
            )
            rsum_raw = str(cp.get("RunningSum") or "0")
            lkp = (
                _parse_combobox_lookup(cp.get("RowSource"), qry_by_legacy, tbl_by_legacy)
                if ctrl["type"] == "ComboBox"
                else None
            )
            # Detect report drill-down hyperlinks from Tag (FIND-051)
            drilldown: dict[str, str] | None = None
            tag_str = str(cp.get("Tag") or "")
            m_tag_form = re.search(r"FormName=([^~]+)", tag_str)
            if m_tag_form:
                dd_form_slug = to_slug(m_tag_form.group(1).strip())
                m_src_id = re.search(r"SourceID=([^~]+)", tag_str)
                if m_src_id:
                    src_col = col_lookup.get(m_src_id.group(1).strip().lower())
                    dd_id_attr = src_col["attr_name"] if src_col else to_slug(m_src_id.group(1).strip())
                else:
                    dd_id_attr = mc["attr_name"]
                drilldown = {"form_slug": dd_form_slug, "id_attr": dd_id_attr}
            raw_detail_cols.append(
                {
                    "control_source": cs,
                    "attr_name": mc["attr_name"],
                    "label": lbl,
                    "py_type": mc["py_type"],
                    "format": _classify_report_format(cp.get("Format"), mc["py_type"]),
                    "decimal_places": _parse_decimal_places(cp.get("DecimalPlaces")),
                    "text_align": (
                        "right"
                        if str(cp.get("TextAlign") or "").strip() == "3"
                        else ("center" if str(cp.get("TextAlign") or "").strip() == "2" else "left")
                    ),
                    "lookup": lkp,
                    "drilldown": drilldown,
                    "running_sum": "over_group" if rsum_raw == "1" else ("over_all" if rsum_raw == "2" else None),
                    "hide_duplicates": "HideDuplicates" in cp,
                    "left_twip": left_twip,
                    "top_twip": top_twip,
                    "width_twip": width_twip,
                    "height_twip": height_twip,
                    "is_wide": width_twip >= int(report_width_twip * 0.55),
                    "is_multiline": is_multiline or height_twip >= 420,
                }
            )

    # Determine card vs tabular layout from PageHeader height & Detail vertical row count
    distinct_top_bands = len({c["top_twip"] // 250 for c in raw_detail_cols})
    layout_mode = "card" if (page_header_height == 0 and detail_height >= 1200 and distinct_top_bands >= 3) else "tabular"
    if layout_mode == "card":
        detail_cols = sorted(raw_detail_cols, key=lambda c: (c["top_twip"] // 250, c["left_twip"]))
    else:
        detail_cols = sorted(raw_detail_cols, key=lambda c: (c["left_twip"], c["top_twip"]))

    # Fallback: if report bound controls were expressions/queries, show first 8 table columns
    if not detail_cols and resolved_tbl:
        for idx, c in enumerate(resolved_tbl["columns"][:8]):
            detail_cols.append(
                {
                    "control_source": c["legacy_name"],
                    "attr_name": c["attr_name"],
                    "label": c["label"],
                    "py_type": c["py_type"],
                    "format": _classify_report_format(None, c["py_type"]),
                    "lookup": None,
                    "running_sum": None,
                    "hide_duplicates": False,
                    "left_twip": idx * 1440,
                    "top_twip": 90,
                    "width_twip": 1440,
                    "height_twip": 270,
                    "is_wide": False,
                    "is_multiline": False,
                }
            )

    # Extract BreakFooter & FormFooter (ReportFooter) aggregate expressions (incl. standalone labels, FIND-077)
    def _extract_footer_aggregates(node_type: str) -> list[dict[str, Any]]:
        aggs: list[dict[str, Any]] = []
        f_secs: list[dict[str, Any]] = []
        _collect_nodes_by_type(rnode, {node_type}, f_secs)
        default_lbl = "Grand Total" if node_type == "FormFooter" else "Subtotal"
        for fsec in f_secs:
            if _parse_twip(fsec["props"].get("Height"), 0) == 0:
                continue
            flbls: list[dict[str, Any]] = []
            _collect_nodes_by_type(fsec, {"Label"}, flbls)
            standalone_lbls = [
                (_parse_twip(lb["props"].get("Left"), 0), str(lb["props"].get("Caption") or "").strip().rstrip(":"))
                for lb in flbls
                if _report_ctrl_visible(lb["props"]) and str(lb["props"].get("Caption") or "").strip()
            ]
            standalone_lbls.sort(key=lambda x: x[0])
            fallback_sec_lbl = standalone_lbls[0][1] if standalone_lbls else default_lbl
            fctrls: list[dict[str, Any]] = []
            _collect_nodes_by_type(fsec, {"TextBox"}, fctrls)
            for fc in fctrls:
                fcp = fc["props"]
                if not _report_ctrl_visible(fcp):
                    continue
                fcs = str(fcp.get("ControlSource") or "").strip()
                agg = _parse_report_aggregate_expr(
                    fcs,
                    col_lookup,
                    detail_cols,
                    _parse_twip(fcp.get("Left"), 0),
                    _find_child_label_caption(fc) or fallback_sec_lbl,
                    fcp.get("Format"),
                    _parse_decimal_places(fcp.get("DecimalPlaces")),
                )
                if agg:
                    aggs.append(agg)
        return aggs

    group_aggregates = _extract_footer_aggregates("BreakFooter")
    report_aggregates = _extract_footer_aggregates("FormFooter")

    is_banded = bool(break_levels) or bool(BANDED_REPORT_RE.search(text))
    show_group_header = has_visible_break_header if break_headers else True
    return (
        {
            "legacy_name": rf.stem,
            "slug": to_slug(rf.stem),
            "label": str(props.get("Caption") or rf.stem).strip() or rf.stem,
            "header_logo_uri": header_logo_uri,
            "header_title": header_title,
            "header_subtitle": header_subtitle,
            "charts": report_charts,
            "record_source": record_source,
            "resolved_query_slug": resolved_qry["slug"] if resolved_qry else None,
            "resolved_table_slug": resolved_tbl["slug"] if resolved_tbl else None,
            "report_filter": raw_filter,
            "filter_on_load": filter_on_load,
            "filter_spec": filter_spec,
            "layout_mode": layout_mode,
            "page_orientation": page_orientation,
            "page_setup": page_setup,
            "is_banded": is_banded,
            "show_group_header": show_group_header,
            "pdf_track": "weasyprint",
            "break_levels": break_levels,
            "columns": detail_cols,
            "group_aggregates": group_aggregates,
            "report_aggregates": report_aggregates,
            "min_role": "viewer",
            "source_file": rf.relative_to(exports_dir).as_posix(),
        }
    )


def parse_reports_ir(
    exports_dir: Path,
    local_tables: list[dict[str, Any]],
    queries_ir: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    rdir = exports_dir / "reports"
    if not rdir.is_dir():
        return []

    tbl_by_legacy = {t["legacy_name"].lower(): t for t in local_tables}
    qry_by_legacy = {q["legacy_name"].lower(): q for q in queries_ir}
    qry_to_tbl: dict[str, str] = {}
    for q in queries_ir:
        if len(q.get("referenced_tables", [])) == 1:
            qry_to_tbl[q["legacy_name"].lower()] = q["referenced_tables"][0]

    reports_out: list[dict[str, Any]] = []
    for rf in sorted(rdir.glob("*.report")):
        reports_out.append(
            _parse_single_report(rf, exports_dir, tbl_by_legacy, qry_by_legacy, qry_to_tbl)
        )
    return reports_out

