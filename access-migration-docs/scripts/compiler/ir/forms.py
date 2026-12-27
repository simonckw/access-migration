"""Parser for msaccess-vcs-addin forms/*.form, Nav Pane categories, canvas & spatial grid layouts."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .access_tree import (
    _access_bool,
    _clean_access_caption,
    _collect_nodes_by_type,
    _extract_image_data_uri,
    _find_child_label,
    _find_option_buttons,
    _is_access_visible,
    _load_office_theme_palette,
    _parse_access_placeholder,
    _resolve_access_color,
    _twips_int,
    _twips_to_px,
    parse_access_tree,
)
from .naming import _field_attr, parse_value_list, to_slug
from .vba_macros import COM_MACRO_ACTIONS


def _resolve_combobox_lookup(
    row_source: str | None,
    row_source_type: str | None,
    tbl_by_legacy: dict[str, dict[str, Any]],
    qry_to_tbl: dict[str, str] | None = None,
    qry_by_legacy: dict[str, dict[str, Any]] | None = None,
) -> dict[str, str] | None:
    if not row_source:
        return None
    if row_source_type and row_source_type.lower() == "value list":
        return None
    rs = row_source.strip()
    qry_map = qry_to_tbl or {}
    q_by_leg = qry_by_legacy or {}

    def _lookup_tbl(name_key: str) -> dict[str, Any] | None:
        if name_key in tbl_by_legacy:
            return tbl_by_legacy[name_key]
        mapped = qry_map.get(name_key)
        if mapped and mapped.lower() in tbl_by_legacy:
            return tbl_by_legacy[mapped.lower()]
        return None

    def _extract_select_attrs(sql_text: str) -> list[str]:
        m_s = re.search(r"SELECT\s+(?:DISTINCT\s+)?(.+?)\s+FROM\b", sql_text, re.IGNORECASE | re.DOTALL)
        if not m_s:
            return []
        out_attrs: list[str] = []
        for expr in m_s.group(1).split(","):
            tok = expr.strip()
            if not tok or tok == "*" or tok.endswith(".*"):
                continue
            alias_m = re.search(r"\bAS\s+(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))\s*$", tok, re.IGNORECASE)
            if alias_m:
                raw_col = (alias_m.group(1) or alias_m.group(2) or "").strip()
            else:
                if "." in tok:
                    tok = tok.rsplit(".", 1)[-1].strip()
                raw_col = tok.strip("[]").strip()
            if raw_col:
                out_attrs.append(to_slug(raw_col))
        return out_attrs

    # Direct saved-query reference (FIND-069: support query-backed ComboBoxes like qrycboEmployees)
    direct_key = rs.strip("[]").lower()
    if direct_key in q_by_leg:
        q_obj = q_by_leg[direct_key]
        q_attrs = _extract_select_attrs(str(q_obj.get("raw_sql") or ""))
        tbl = _lookup_tbl(direct_key)
        val_attr = q_attrs[0] if q_attrs else (tbl["pk_columns"][0].lower() if tbl else "id")
        lbl_attr = q_attrs[1] if len(q_attrs) >= 2 else val_attr
        res: dict[str, str] = {
            "query_slug": q_obj["slug"],
            "value_attr": val_attr,
            "label_attr": lbl_attr,
        }
        if tbl is not None:
            res["table_slug"] = tbl["slug"]
        return res

    # Direct table reference
    tbl = _lookup_tbl(direct_key)
    if tbl is not None:
        pk_attr = tbl["pk_columns"][0].lower()
        lbl_col = next((c["attr_name"] for c in tbl["columns"] if c["py_type"] == "str"), pk_attr)
        return {"table_slug": tbl["slug"], "value_attr": pk_attr, "label_attr": lbl_col}

    # SQL SELECT ... FROM [TableOrQuery]
    m_from = re.search(r"\bFROM\s+(?:\[([^\]]+)\]|([A-Za-z_][A-Za-z0-9_]*))", rs, re.IGNORECASE)
    if not m_from:
        return None
    tbl_name = (m_from.group(1) or m_from.group(2) or "").strip().lower()
    tbl = _lookup_tbl(tbl_name)
    if not tbl:
        if tbl_name in q_by_leg:
            q_obj = q_by_leg[tbl_name]
            q_attrs = _extract_select_attrs(rs) or _extract_select_attrs(str(q_obj.get("raw_sql") or ""))
            if q_attrs:
                return {
                    "query_slug": q_obj["slug"],
                    "value_attr": q_attrs[0],
                    "label_attr": q_attrs[1] if len(q_attrs) >= 2 else q_attrs[0],
                }
        return None
    col_by_legacy = {c["legacy_name"].lower(): c["attr_name"] for c in tbl["columns"]}
    col_by_target = {c["target_col"].lower(): c["attr_name"] for c in tbl["columns"]}
    pk_attr = tbl["pk_columns"][0].lower()

    m_sel = re.search(r"SELECT\s+(?:DISTINCT\s+)?(.+?)\s+FROM\b", rs, re.IGNORECASE | re.DOTALL)
    selected_attrs: list[str] = []
    if m_sel:
        for expr in m_sel.group(1).split(","):
            tok = expr.strip()
            # Strip alias or table prefix: [Tbl].[Col] -> Col
            tok = re.sub(r"\s+AS\s+.+$", "", tok, flags=re.IGNORECASE).strip()
            if "." in tok:
                tok = tok.rsplit(".", 1)[-1].strip()
            tok = tok.strip("[]").lower()
            if tok in col_by_legacy:
                selected_attrs.append(col_by_legacy[tok])
            elif tok in col_by_target:
                selected_attrs.append(col_by_target[tok])
    val_attr = selected_attrs[0] if selected_attrs else pk_attr
    lbl_attr = selected_attrs[1] if len(selected_attrs) >= 2 else (
        selected_attrs[0] if selected_attrs else next((c["attr_name"] for c in tbl["columns"] if c["py_type"] == "str"), pk_attr)
    )
    return {"table_slug": tbl["slug"], "value_attr": val_attr, "label_attr": lbl_attr}


def _infer_button_action(
    btn_name: str,
    caption: str,
    em_text: str,
    actions: list[str],
    form_slug_lookup: dict[str, str],
    report_slug_lookup: dict[str, str],
    hyperlink_address: str | None = None,
) -> dict[str, Any]:
    low_actions = [a.lower() for a in actions]
    low_name = btn_name.lower()
    low_cap = caption.lower()

    if hyperlink_address and hyperlink_address.strip():
        return {"kind": "hyperlink", "href": hyperlink_address.strip()}

    if "searchgo" in low_name:
        return {"kind": "search_go"}
    if "searchclear" in low_name:
        return {"kind": "search_clear"}
    if "showhide" in low_name or "show/hide" in low_cap:
        return {"kind": "show_hide_columns"}

    # Look for OpenForm argument in embedded macro
    if "openform" in low_actions:
        m_arg = re.search(r'Action\s*=\s*"OpenForm".*?Argument\s*=\s*"([^"]+)"', em_text, re.IGNORECASE | re.DOTALL)
        if not m_arg:
            m_arg = re.search(r'Action Name="OpenForm".*?Argument Name="FormName">([^<]+)<', em_text, re.IGNORECASE | re.DOTALL)
        if m_arg:
            target_raw = m_arg.group(1).strip()
            tslug = form_slug_lookup.get(target_raw.lower()) or to_slug(target_raw)
            is_add_mode = bool(
                re.search(r'Argument Name="DataMode">\s*Add\s*<', em_text, re.IGNORECASE)
                or low_cap.startswith("new ")
                or "cmdnew" in low_name
            )
            res: dict[str, Any] = {"kind": "open_form", "target_slug": tslug, "target_name": target_raw}
            if is_add_mode:
                res["data_mode"] = "add"
            return res

    if "openreport" in low_actions:
        m_arg = re.search(r'Action\s*=\s*"OpenReport".*?Argument\s*=\s*"([^"]+)"', em_text, re.IGNORECASE | re.DOTALL)
        if not m_arg:
            m_arg = re.search(r'Action Name="OpenReport".*?Argument Name="ReportName">([^<]+)<', em_text, re.IGNORECASE | re.DOTALL)
        if m_arg:
            target_raw = m_arg.group(1).strip()
            rslug = report_slug_lookup.get(target_raw.lower()) or to_slug(target_raw)
            return {"kind": "open_report", "target_slug": rslug, "target_name": target_raw}

    if "saveandnew" in low_name or ("save" in low_cap and "new" in low_cap):
        return {"kind": "save_and_new"}
    if "gotorecord" in low_actions and re.search(r'Argument\s*=\s*"5"|New', em_text, re.IGNORECASE):
        return {"kind": "new_record"}
    if "new" in low_cap and ("cmdnew" in low_name or low_cap.startswith("new ")):
        return {"kind": "new_record"}
    if "printout" in low_actions or low_cap == "print" or "cmdprint" in low_name:
        return {"kind": "print"}
    if "deleterecord" in low_actions or low_cap == "delete" or "cmddelete" in low_name:
        return {"kind": "delete_record"}
    if "close" in low_actions or "closewindow" in low_actions or low_cap == "close" or "cmdclose" in low_name:
        return {"kind": "close"}
    return {"kind": "custom"}


def _assign_spatial_grid_layout(
    items: list[dict[str, Any]],
    *,
    container_left: int,
    container_width: int,
) -> None:
    """Assign responsive 12-column x N-row CSS Grid coordinates from MS Access twips geometry.

    Preserves side-by-side multi-column groups, full-width spans, and tall multi-row panels
    (such as Notes or Description beside stacked single-line inputs) without pixel overlap.
    """
    if not items:
        return

    # Sort deterministically top-to-bottom, left-to-right
    ordered = sorted(
        items,
        key=lambda it: (
            it["top_twips"],
            it["box_left_twips"],
            it.get("tab_index", 999),
        ),
    )

    # Determine effective horizontal origin & span
    min_left = min(it["box_left_twips"] for it in ordered)
    max_right = max(it["box_right_twips"] for it in ordered)
    origin_x = min(container_left, min_left) if container_left > 0 else min_left
    span_w = max(container_width - max(0, origin_x - container_left), max_right - origin_x, 3600)

    # Build vertical row bands (cluster tops within 240 twips ~= 16px)
    row_tol = 240
    row_bands: list[int] = []
    for it in ordered:
        t = it["top_twips"]
        if not row_bands or (t - row_bands[-1]) > row_tol:
            row_bands.append(t)

    # Track occupied (row, col) cells to prevent any grid cell overlap
    occupied: set[tuple[int, int]] = set()

    for it in ordered:
        t = it["top_twips"]
        b = t + max(it["height_twips"], 280)

        # Find row_start (1-based)
        r_start = 1
        for idx, band_t in enumerate(row_bands):
            if abs(t - band_t) <= row_tol or t >= band_t:
                r_start = idx + 1

        # Find row_end (1-based exclusive) spanning any bands clearly covered by a tall control
        r_end = r_start + 1
        for idx in range(r_start, len(row_bands)):
            if row_bands[idx] + 120 < b:
                r_end = idx + 2
            else:
                break
        # Cap excessive row spans on decorative/oversized boxes
        r_end = min(r_end, r_start + 8)

        rel_l = max(0.0, (it["box_left_twips"] - origin_x) / span_w)
        rel_r = min(1.0, max(rel_l + 0.08, (it["box_right_twips"] - origin_x) / span_w))

        col_start = max(1, min(12, round(rel_l * 12) + 1))
        col_end = max(col_start + 1, min(13, round(rel_r * 12) + 1))

        # Stretch near-full-width controls cleanly across all 12 columns
        if (rel_r - rel_l) >= 0.72:
            col_start = 1
            col_end = 13
        elif (col_end - col_start) < 3 and col_start <= 10:
            col_end = min(13, col_start + 3)

        # Resolve any overlap with already-placed controls in overlapping rows
        def _collides(rs: int, re_: int, cs: int, ce: int) -> bool:
            return any((r, c) in occupied for r in range(rs, re_) for c in range(cs, ce))

        if _collides(r_start, r_end, col_start, col_end):
            # First try shifting right on the same row
            span = col_end - col_start
            shifted = False
            for cand_cs in range(col_start + 1, 13 - span + 2):
                cand_ce = min(13, cand_cs + span)
                if not _collides(r_start, r_end, cand_cs, cand_ce):
                    col_start, col_end = cand_cs, cand_ce
                    shifted = True
                    break
            if not shifted:
                # Try shrinking span slightly to fit remaining space on same row
                for cand_cs in range(1, 12):
                    if not _collides(r_start, r_end, cand_cs, min(13, cand_cs + 3)):
                        col_start = cand_cs
                        col_end = min(13, cand_cs + 3)
                        while col_end < 13 and not _collides(r_start, r_end, col_start, col_end + 1) and (col_end - col_start) < span:
                            col_end += 1
                        shifted = True
                        break
            if not shifted:
                # Drop to next free row below
                max_row = max((r for r, _ in occupied), default=r_start)
                r_span = r_end - r_start
                r_start = max_row + 1
                r_end = r_start + r_span

        for r in range(r_start, r_end):
            for c in range(col_start, col_end):
                occupied.add((r, c))

        it["grid_col_start"] = col_start
        it["grid_col_end"] = col_end
        it["grid_row_start"] = r_start
        it["grid_row_end"] = r_end


def _extract_document_tabs_enabled(exports_dir: Path, overrides: dict[str, Any]) -> bool:
    """Resolve MS Access Document Tabs workspace mode (FIND-037).

    Defaults to True (MS Access Tabbed Documents mode) unless explicitly disabled
    in ir_overrides.json (`document_tabs: false`) or `dbs-properties.json`
    (`ShowDocumentTabs.Value == false`).
    """
    if "document_tabs" in overrides:
        return bool(overrides["document_tabs"])
    dbs_props_path = exports_dir / "dbs-properties.json"
    if dbs_props_path.is_file():
        try:
            props = json.loads(dbs_props_path.read_text(encoding="utf-8-sig", errors="replace"))
            items = props.get("Items", {})
            if isinstance(items, dict):
                sdt = items.get("ShowDocumentTabs")
                if isinstance(sdt, dict) and sdt.get("Value") is False:
                    return False
        except json.JSONDecodeError:
            pass
    return True


_NAV_TYPE_TO_GROUP: dict[int, str] = {
    1: "tables",
    6: "tables",
    5: "queries",
    -32768: "forms",
    -32764: "reports",
    -32766: "macros",
}


def _parse_nav_pane_categories(
    exports_dir: Path,
    local_tables: list[dict[str, Any]],
    catalog: dict[str, Any],
    overrides: dict[str, Any],
) -> dict[str, Any]:
    """Parse MS Access custom Navigation Pane categories/groups from nav-pane-groups.json (FIND-048)."""
    # Build lookup: (group_key, legacy_name_lower) -> canonical object slug
    item_lookup: dict[tuple[str, str], dict[str, str]] = {}
    all_keys_ordered: list[tuple[str, str]] = []
    for tbl in local_tables:
        key = ("tables", str(tbl["legacy_name"]).lower())
        item_lookup[key] = {"group_key": "tables", "slug": str(tbl["slug"]), "legacy_name": str(tbl["legacy_name"])}
        all_keys_ordered.append(key)
    for gkey in ("queries", "forms", "reports", "macros"):
        for obj in catalog.get(gkey, []):
            key = (gkey, str(obj["legacy_name"]).lower())
            item_lookup[key] = {"group_key": gkey, "slug": str(obj["slug"]), "legacy_name": str(obj["legacy_name"])}
            all_keys_ordered.append(key)

    nav_path = exports_dir / "nav-pane-groups.json"
    custom_categories: list[dict[str, Any]] = []
    if nav_path.is_file():
        try:
            raw = json.loads(nav_path.read_text(encoding="utf-8-sig", errors="replace"))
            cats_raw = raw.get("Items", {}).get("Categories", [])
            if isinstance(cats_raw, list):
                for cat in sorted(cats_raw, key=lambda c: int(c.get("Position", 0))):
                    cat_name = str(cat.get("Name") or "").strip()
                    if not cat_name:
                        continue
                    cat_id = f"cat_{to_slug(cat_name)}"
                    assigned_keys: set[tuple[str, str]] = set()
                    parsed_groups: list[dict[str, Any]] = []
                    unassigned_grp_meta: dict[str, Any] | None = None

                    for grp in sorted(cat.get("Groups", []), key=lambda g: int(g.get("Position", 0))):
                        gname = str(grp.get("Name") or "").strip()
                        if not gname:
                            continue
                        gslug = to_slug(gname)
                        if gname.lower() == "unassigned objects":
                            unassigned_grp_meta = {"key": gslug, "label": gname}
                            continue
                        resolved_items: list[dict[str, str]] = []
                        seen_in_group: set[tuple[str, str]] = set()
                        for o in sorted(grp.get("Objects", []), key=lambda x: int(x.get("Position", 0))):
                            try:
                                mtype = int(o.get("Type", 0))
                            except (TypeError, ValueError):
                                continue
                            gkey_opt = _NAV_TYPE_TO_GROUP.get(mtype)
                            oname = str(o.get("Name") or "").strip()
                            if not gkey_opt or not oname:
                                continue
                            lk = (gkey_opt, oname.lower())
                            if lk in item_lookup and lk not in seen_in_group:
                                seen_in_group.add(lk)
                                assigned_keys.add(lk)
                                resolved_items.append(item_lookup[lk])
                        if resolved_items:
                            parsed_groups.append({"key": gslug, "label": gname, "items": resolved_items})

                    # Populate Unassigned Objects with any catalog items not placed in a custom group
                    unassigned_items = [item_lookup[k] for k in all_keys_ordered if k not in assigned_keys]
                    if unassigned_items:
                        u_key = unassigned_grp_meta["key"] if unassigned_grp_meta else "unassigned_objects"
                        u_lbl = unassigned_grp_meta["label"] if unassigned_grp_meta else "Unassigned Objects"
                        parsed_groups.append({"key": u_key, "label": u_lbl, "items": unassigned_items})

                    if parsed_groups:
                        custom_categories.append({"id": cat_id, "label": cat_name, "groups": parsed_groups})
        except json.JSONDecodeError:
            pass

    # Determine default active category from dbs-properties.json (NavPane Category == 4 -> Custom)
    default_cat = "object_type"
    if custom_categories:
        dbs_props_path = exports_dir / "dbs-properties.json"
        if dbs_props_path.is_file():
            try:
                props = json.loads(dbs_props_path.read_text(encoding="utf-8-sig", errors="replace"))
                items = props.get("Items", {})
                if isinstance(items, dict):
                    nav_cat_num = (items.get("NavPane Category") or {}).get("Value")
                    nav_cat_name = str((items.get("NavPane Category Name") or {}).get("Value") or "").strip()
                    if nav_cat_num == 4:
                        matched = next(
                            (c["id"] for c in custom_categories if c["label"].lower() == nav_cat_name.lower()),
                            custom_categories[0]["id"],
                        )
                        default_cat = matched
            except json.JSONDecodeError:
                pass

    if overrides.get("nav_pane_default_category"):
        default_cat = str(overrides["nav_pane_default_category"])

    return {
        "default_category": default_cat,
        "categories": custom_categories,
    }


def _extract_startup_main_form_slug(exports_dir: Path) -> str | None:
    """Return the primary landing form slug from StartUpForm or AutoExec.macro first OpenForm."""
    dbs_props_path = exports_dir / "dbs-properties.json"
    if dbs_props_path.is_file():
        try:
            props = json.loads(dbs_props_path.read_text(encoding="utf-8-sig", errors="replace"))
            items = props.get("Items", {})
            if isinstance(items, dict):
                sf = items.get("StartUpForm")
                if isinstance(sf, dict) and sf.get("Value"):
                    return to_slug(str(sf["Value"]).strip())
        except json.JSONDecodeError:
            pass

    autoexec_path = exports_dir / "macros" / "AutoExec.macro"
    if autoexec_path.is_file():
        text = autoexec_path.read_text(encoding="utf-8-sig", errors="replace")
        for block in re.findall(r"Begin\s*\r?\n(.*?)\r?\nEnd", text, re.DOTALL):
            if re.search(r'Condition\s*=', block):
                continue
            act_m = re.search(r'Action\s*=\s*"([^"]+)"', block)
            if act_m and act_m.group(1).strip().lower() == "openform":
                arg_m = re.search(r'Argument\s*=\s*"([^"]+)"', block)
                if arg_m and arg_m.group(1).strip():
                    return to_slug(arg_m.group(1).strip())
    return None


def _parse_single_form(
    ff: Path,
    exports_dir: Path,
    fdir: Path,
    local_tables: list[dict[str, Any]],
    tbl_by_legacy: dict[str, dict[str, Any]],
    qry_to_tbl: dict[str, str],
    qry_by_legacy: dict[str, dict[str, Any]],
    form_layouts_ov: dict[str, str],
    forms_ov: dict[str, dict[str, Any]],
    theme_palette: dict[int, str],
    form_slug_lookup: dict[str, str],
    report_slug_lookup: dict[str, str],
    overrides: dict[str, Any],
) -> dict[str, Any]:
    text = ff.read_text(encoding="utf-8-sig", errors="replace")
    tree = parse_access_tree(text)
    form_nodes: list[dict[str, Any]] = []
    _collect_nodes_by_type(tree, {"Form"}, form_nodes)
    fnode = form_nodes[0] if form_nodes else tree
    props = fnode["props"]

    record_source = props.get("RecordSource") or None
    _f_ov_early = forms_ov.get(ff.stem.lower()) or forms_ov.get(to_slug(ff.stem)) or {}
    _tbl_ov_key = str(_f_ov_early.get("table") or _f_ov_early.get("resolved_table") or "").strip().lower()
    tbl_by_slug = {t["slug"].lower(): t for t in local_tables}
    resolved_tbl = None
    if _tbl_ov_key:
        resolved_tbl = tbl_by_legacy.get(_tbl_ov_key) or tbl_by_slug.get(_tbl_ov_key)
    if resolved_tbl is None and record_source:
        rs_key = record_source.strip().strip("[]").lower()
        if rs_key in tbl_by_legacy:
            resolved_tbl = tbl_by_legacy[rs_key]
        elif rs_key in qry_to_tbl and qry_to_tbl[rs_key].lower() in tbl_by_legacy:
            resolved_tbl = tbl_by_legacy[qry_to_tbl[rs_key].lower()]
    elif record_source:
        rs_key = record_source.strip().strip("[]").lower()

    col_lookup = (
        {c["legacy_name"].lower(): c for c in resolved_tbl["columns"]} if resolved_tbl else {}
    )

    form_width_twips = _twips_int(props.get("Width"), 10800)
    if form_width_twips <= 0:
        form_width_twips = 10800
    form_width_px = max(480, min(1400, _twips_to_px(form_width_twips)))

    # Extract form-level DefaultControl property templates (before Section / FormHeader / FormFooter)
    # so `NotDefault` on control instances inverts accurately against the form's DefaultControl baseline (FIND-065).
    default_ctrl_props: dict[str, dict[str, Any]] = {}
    for _fch in fnode.get("children", []):
        _cands = _fch.get("children", []) if _fch.get("type") == "Block" else [_fch]
        for _dc in _cands:
            _dct = _dc.get("type") or ""
            if _dct and _dct not in ("Section", "FormHeader", "FormFooter", "Block"):
                default_ctrl_props[_dct] = _dc.get("props") or {}

    def _ctrl_bool(nprops: dict[str, Any], ntype: str, key: str, builtin_default: bool) -> bool:
        dc_props = default_ctrl_props.get(ntype) or {}
        base_default = _access_bool(dc_props, key, default=builtin_default)
        return _access_bool(nprops, key, default=base_default)

    # Parse controls strictly inside actual Section / FormHeader / FormFooter (skipping default style templates)
    sections_nodes: list[dict[str, Any]] = []
    _collect_nodes_by_type(fnode, {"Section", "FormHeader", "FormFooter"}, sections_nodes)

    section_meta: dict[str, dict[str, Any]] = {}
    controls: list[dict[str, Any]] = []
    header_controls: list[dict[str, Any]] = []
    standalone_labels: list[dict[str, Any]] = []
    shapes: list[dict[str, Any]] = []
    images: list[dict[str, Any]] = []
    subforms: list[dict[str, Any]] = []
    tabs: list[str] = []
    tab_pages_meta: dict[str, dict[str, int]] = {}
    tab_ctl_meta: dict[str, Any] | None = None
    buttons: list[dict[str, Any]] = []
    seen_controls: set[str] = set()

    def _walk_section(
        node: dict[str, Any],
        section_name: str,
        current_tab: str | None = None,
        inside_data_ctrl: bool = False,
    ) -> None:
        nonlocal tab_ctl_meta
        ntype = node["type"]
        nprops = node["props"]

        if ntype in ("Tab", "TabCtl"):
            tab_ctl_meta = {
                "name": str(nprops.get("Name") or "TabCtl"),
                "section": section_name,
                "left_twips": _twips_int(nprops.get("Left"), 0),
                "top_twips": _twips_int(nprops.get("Top"), 0),
                "width_twips": _twips_int(nprops.get("Width"), form_width_twips),
                "height_twips": _twips_int(nprops.get("Height"), 4800),
                "left_px": _twips_to_px(_twips_int(nprops.get("Left"), 0)),
                "top_px": _twips_to_px(_twips_int(nprops.get("Top"), 0)),
                "width_px": _twips_to_px(_twips_int(nprops.get("Width"), form_width_twips)),
                "height_px": _twips_to_px(_twips_int(nprops.get("Height"), 4800)),
            }
            for ch in node["children"]:
                _walk_section(ch, section_name, current_tab, False)
            return

        if ntype == "Page":
            tab_label = _clean_access_caption(nprops.get("Caption") or nprops.get("Name") or "Tab") or "Tab"
            if tab_label not in tabs:
                tabs.append(tab_label)
            tab_pages_meta[tab_label] = {
                "left_twips": _twips_int(nprops.get("Left"), 0),
                "top_twips": _twips_int(nprops.get("Top"), 0),
                "width_twips": _twips_int(nprops.get("Width"), form_width_twips),
                "height_twips": _twips_int(nprops.get("Height"), 4200),
            }
            for ch in node["children"]:
                _walk_section(ch, section_name, tab_label, False)
            return

        if ntype in ("Rectangle", "Line"):
            vis = _ctrl_bool(nprops, ntype, "Visible", True)
            left_t = _twips_int(nprops.get("Left"), 0)
            top_t = _twips_int(nprops.get("Top"), 0)
            width_t = _twips_int(nprops.get("Width"), 0)
            height_t = _twips_int(nprops.get("Height"), 0)
            back_style = _twips_int(nprops.get("BackStyle"), 0)
            back_col = _resolve_access_color(
                nprops,
                color_key="BackColor",
                theme_key="BackThemeColorIndex",
                tint_key="BackTint",
                shade_key="BackShade",
                palette=theme_palette,
            )
            if back_style == 1 and not back_col:
                back_col = "#ffffff"
            border_col = _resolve_access_color(
                nprops,
                color_key="BorderColor",
                theme_key="BorderThemeColorIndex",
                tint_key="BorderTint",
                shade_key="BorderShade",
                palette=theme_palette,
            )
            shapes.append(
                {
                    "shape_type": ntype,
                    "name": str(nprops.get("Name") or f"{ntype}_{len(shapes)}"),
                    "section": section_name,
                    "tab_name": current_tab,
                    "visible": vis,
                    "left_twips": left_t,
                    "top_twips": top_t,
                    "width_twips": width_t,
                    "height_twips": height_t,
                    "left_px": _twips_to_px(left_t),
                    "top_px": _twips_to_px(top_t),
                    "width_px": _twips_to_px(width_t),
                    "height_px": _twips_to_px(height_t),
                    "horizontal_anchor": _twips_int(nprops.get("HorizontalAnchor"), 0),
                    "back_style": back_style,
                    "back_color": back_col if back_style == 1 else None,
                    "border_color": border_col,
                    "border_width": max(1, _twips_int(nprops.get("BorderWidth"), 1))
                    if (border_col or ntype == "Line" or width_t == 0 or height_t == 0)
                    else 0,
                }
            )
            return

        if ntype == "Image":
            vis = _ctrl_bool(nprops, ntype, "Visible", True)
            left_t = _twips_int(nprops.get("Left"), 0)
            top_t = _twips_int(nprops.get("Top"), 0)
            width_t = _twips_int(nprops.get("Width"), 480)
            height_t = _twips_int(nprops.get("Height"), 480)
            data_uri = _extract_image_data_uri(nprops, exports_dir)
            if data_uri:
                images.append(
                    {
                        "name": str(nprops.get("Name") or f"img_{len(images)}"),
                        "section": section_name,
                        "tab_name": current_tab,
                        "visible": vis,
                        "picture": str(nprops.get("Picture") or ""),
                        "data_uri": data_uri,
                        "left_twips": left_t,
                        "top_twips": top_t,
                        "width_twips": width_t,
                        "height_twips": height_t,
                        "left_px": _twips_to_px(left_t),
                        "top_px": _twips_to_px(top_t),
                        "width_px": max(16, _twips_to_px(width_t)),
                        "height_px": max(16, _twips_to_px(height_t)),
                        "horizontal_anchor": _twips_int(nprops.get("HorizontalAnchor"), 0),
                        "size_mode": _twips_int(nprops.get("SizeMode"), 3),
                    }
                )
            return

        if ntype in ("TextBox", "ComboBox", "ListBox", "CheckBox", "OptionGroup"):
            cs = nprops.get("ControlSource")
            cname = str(nprops.get("Name") or cs or f"{ntype}_{len(controls)}")
            visible = _ctrl_bool(nprops, ntype, "Visible", True)
            ctrl_locked = _ctrl_bool(nprops, ntype, "Locked", False)
            ctrl_enabled = _ctrl_bool(nprops, ntype, "Enabled", True)
            left_t = _twips_int(nprops.get("Left"), 0)
            top_t = _twips_int(nprops.get("Top"), 0)
            width_t = _twips_int(nprops.get("Width"), 2400 if ntype != "CheckBox" else 260)
            height_t = _twips_int(nprops.get("Height"), 315 if ntype != "CheckBox" else 260)
            lbl_info = _find_child_label(node, theme_palette)
            h_anchor = _twips_int(nprops.get("HorizontalAnchor"), 0)
            ctrl_fore = _resolve_access_color(
                nprops,
                color_key="ForeColor",
                theme_key="ForeThemeColorIndex",
                tint_key="ForeTint",
                shade_key="ForeShade",
                palette=theme_palette,
            )
            ctrl_back = _resolve_access_color(
                nprops,
                color_key="BackColor",
                theme_key="BackThemeColorIndex",
                tint_key="BackTint",
                shade_key="BackShade",
                palette=theme_palette,
            )
            ctrl_back_style = _twips_int(nprops.get("BackStyle"), 1)

            if not cs and section_name == "FormHeader" and visible:
                low_cn = cname.lower()
                role = (
                    "search_box"
                    if "search" in low_cn
                    else (
                        "show_retired"
                        if "retired" in low_cn
                        else ("go_to_record" if "goto" in low_cn else "unbound")
                    )
                )
                header_controls.append(
                    {
                        "control_type": ntype,
                        "name": cname,
                        "role": role,
                        "option_buttons": _find_option_buttons(node) if ntype == "OptionGroup" else [],
                        "caption": lbl_info["caption"] if lbl_info else _clean_access_caption(cname),
                        "placeholder": _parse_access_placeholder(nprops.get("Format"))
                        or ("Search" if role == "search_box" else ""),
                        "tooltip": str(nprops.get("ControlTipText") or ""),
                        "section": section_name,
                        "visible": visible,
                        "left_twips": left_t,
                        "top_twips": top_t,
                        "width_twips": width_t,
                        "height_twips": height_t,
                        "left_px": _twips_to_px(left_t),
                        "top_px": _twips_to_px(top_t),
                        "width_px": max(20 if ntype == "CheckBox" else 60, _twips_to_px(width_t)),
                        "height_px": max(18 if ntype == "CheckBox" else 22, _twips_to_px(height_t)),
                        "horizontal_anchor": h_anchor,
                        "fore_color": ctrl_fore,
                        "back_color": ctrl_back,
                        "back_style": ctrl_back_style,
                        "font_name": str(nprops.get("FontName") or ""),
                        "font_size": _twips_int(nprops.get("FontSize"), 10),
                        "label_geom": (
                            {
                                "left_px": _twips_to_px(lbl_info["left_twips"]),
                                "top_px": _twips_to_px(lbl_info["top_twips"]),
                                "width_px": max(40, _twips_to_px(lbl_info["width_twips"])),
                                "height_px": max(20, _twips_to_px(lbl_info["height_twips"])),
                                "font_name": lbl_info.get("font_name") or "",
                                "font_size": lbl_info.get("font_size") or 10,
                                "font_weight": lbl_info.get("font_weight") or 400,
                                "text_align": lbl_info.get("text_align") or 1,
                                "fore_color": lbl_info.get("fore_color"),
                            }
                            if lbl_info and lbl_info["left_twips"] >= 0
                            else None
                        ),
                    }
                )
                return

            if (
                cs
                or ntype in ("CheckBox", "ComboBox", "ListBox")
                or (ntype == "TextBox" and cname.lower().startswith("txt"))
            ) and cname.lower() not in seen_controls:
                seen_controls.add(cname.lower())
                cs_clean = str(cs).strip() if cs else ("ShowWelcome" if cname.lower() == "chkshowwelcome" else "")
                is_calc = cs_clean.startswith("=")
                matched_col = col_lookup.get(cs_clean.strip("[]").lower()) if (not is_calc and cs_clean) else None
                if matched_col is None and not is_calc:
                    derived_attr = _field_attr(cs_clean or cname) or None
                else:
                    derived_attr = None
                rs_type = str(nprops.get("RowSourceType") or "")
                row_src = nprops.get("RowSource") or None
                vlist = (
                    parse_value_list(str(row_src or ""))
                    if rs_type.lower() == "value list"
                    else (matched_col["value_list"] if matched_col else [])
                )
                lookup_info = (
                    _resolve_combobox_lookup(
                        str(row_src) if row_src else None,
                        rs_type,
                        tbl_by_legacy,
                        qry_to_tbl=qry_to_tbl,
                        qry_by_legacy=qry_by_legacy,
                    )
                    if ntype in ("ComboBox", "ListBox") and not vlist
                    else None
                )
                caption = (lbl_info["caption"] if lbl_info else None) or (
                    matched_col["label"] if matched_col else cs_clean
                )
                py_type = matched_col["py_type"] if matched_col else "str"
                jet_type = matched_col["jet_type"] if matched_col else ""
                bool_flag = matched_col["boolean_neg1_to_1"] if matched_col else False
                opt_buttons = _find_option_buttons(node) if ntype == "OptionGroup" else []

                if is_calc:
                    widget_type = "readonly"
                elif ntype == "CheckBox" or bool_flag:
                    widget_type = "checkbox"
                elif ntype == "OptionGroup" and opt_buttons:
                    widget_type = "radio"
                elif ntype in ("ComboBox", "ListBox") and (vlist or lookup_info):
                    widget_type = "select"
                elif py_type == "datetime":
                    widget_type = "date"
                elif py_type in ("int", "Decimal", "float"):
                    widget_type = "number"
                elif height_t >= 560 or jet_type.lower() in ("memo", "longtext", "ntext"):
                    widget_type = "textarea"
                else:
                    widget_type = "text"

                textarea_rows = max(3, min(10, round(height_t / 280))) if widget_type == "textarea" else 1

                # Bounding box includes attached child label when positioned on same horizontal band
                box_left = left_t
                box_right = left_t + max(width_t, 360)
                if lbl_info and lbl_info["left_twips"] >= 0 and abs(lbl_info["top_twips"] - top_t) <= 450:
                    box_left = min(box_left, lbl_info["left_twips"])
                    box_right = max(box_right, lbl_info["left_twips"] + lbl_info["width_twips"])

                raw_col_ord = str(nprops.get("ColumnOrder", "")).strip()
                col_order = int(raw_col_ord) if raw_col_ord.isdigit() else None
                col_hidden = _access_bool(nprops, "ColumnHidden", default=False)
                col_w_twips = _twips_int(nprops.get("ColumnWidth"), 0)
                col_w_px = max(64, _twips_to_px(col_w_twips)) if col_w_twips > 0 else None
                agg_type = {
                    "0": "sum",
                    "1": "avg",
                    "2": "count",
                    "3": "min",
                    "4": "max",
                }.get(str(nprops.get("AggregateType", "")).strip())
                is_open_link = bool(
                    is_calc
                    and ("open" in cname.lower() or '"open"' in cs_clean.lower())
                )

                ctrl_events = [
                    ev
                    for ev in (
                        "BeforeUpdate",
                        "AfterUpdate",
                        "OnChange",
                        "OnDblClick",
                        "OnClick",
                        "OnGotFocus",
                        "OnLostFocus",
                    )
                    if nprops.get(ev) or nprops.get(f"{ev}EmMacro")
                ]

                controls.append(
                    {
                        "control_type": ntype,
                        "widget_type": widget_type,
                        "textarea_rows": textarea_rows,
                        "rich_text": str(nprops.get("TextFormat") or "").strip() == "1",
                        "name": cname,
                        "control_source": cs_clean,
                        "attr_name": (matched_col["attr_name"] if matched_col else derived_attr),
                        "caption": caption,
                        "section": section_name,
                        "tab_name": current_tab,
                        "visible": visible,
                        "locked": ctrl_locked,
                        "enabled": ctrl_enabled,
                        "tab_index": int(nprops["TabIndex"]) if str(nprops.get("TabIndex", "")).isdigit() else 999,
                        "is_calculated": is_calc,
                        "is_open_link": is_open_link,
                        "column_order": col_order,
                        "column_hidden": col_hidden,
                        "column_width_twips": col_w_twips if col_w_twips > 0 else None,
                        "column_width_px": col_w_px,
                        "aggregate_type": agg_type,
                        "status_bar_text": str(nprops.get("StatusBarText") or "").strip() or None,
                        "control_tip_text": str(nprops.get("ControlTipText") or "").strip() or None,
                        "input_mask": str(nprops.get("InputMask") or "").strip() or (matched_col.get("input_mask") if matched_col else None),
                        "format": str(nprops.get("Format") or "").strip() or (matched_col.get("format") if matched_col else None),
                        "events": ctrl_events,
                        "py_type": py_type,
                        "nullable": matched_col["nullable"] if matched_col else True,
                        "boolean_neg1_to_1": bool_flag,
                        "value_list": vlist,
                        "lookup_source": lookup_info,
                        "option_buttons": opt_buttons,
                        "row_source_type": rs_type or None,
                        "row_source": row_src,
                        "left_twips": left_t,
                        "top_twips": top_t,
                        "width_twips": width_t,
                        "height_twips": height_t,
                        "left_px": _twips_to_px(left_t),
                        "top_px": _twips_to_px(top_t),
                        "width_px": max(22 if ntype == "CheckBox" else 48, _twips_to_px(width_t)),
                        "height_px": max(20 if ntype == "CheckBox" else 22, _twips_to_px(height_t)),
                        "horizontal_anchor": h_anchor,
                        "fore_color": ctrl_fore,
                        "back_color": ctrl_back,
                        "back_style": ctrl_back_style,
                        "font_name": str(nprops.get("FontName") or ""),
                        "font_size": _twips_int(nprops.get("FontSize"), 10),
                        "label_geom": (
                            {
                                "left_px": _twips_to_px(lbl_info["left_twips"]),
                                "top_px": _twips_to_px(lbl_info["top_twips"]),
                                "width_px": max(40, _twips_to_px(lbl_info["width_twips"])),
                                "height_px": max(20, _twips_to_px(lbl_info["height_twips"])),
                                "font_name": lbl_info.get("font_name") or "",
                                "font_size": lbl_info.get("font_size") or 9,
                                "font_weight": lbl_info.get("font_weight") or 400,
                                "text_align": lbl_info.get("text_align") or 1,
                                "fore_color": lbl_info.get("fore_color"),
                            }
                            if lbl_info and lbl_info["left_twips"] >= 0
                            else None
                        ),
                        "box_left_twips": box_left,
                        "box_right_twips": box_right,
                    }
                )
            # Do not treat attached child Label inside a data control as standalone
            return

        if ntype == "Subform":
            so = str(nprops.get("SourceObject") or "").replace("Form.", "").strip()
            sf_name = str(nprops.get("Name") or so)
            if not so:
                # Support ir_overrides.json forms.<slug>.subform_sources for VBA late-bound tabs (FIND-069)
                _f_ov_early = forms_ov.get(ff.stem.lower()) or forms_ov.get(to_slug(ff.stem)) or {}
                _sf_ov = {
                    str(k).lower(): str(v).replace("Form.", "").strip()
                    for k, v in (_f_ov_early.get("subform_sources") or {}).items()
                    if v
                }
                so = _sf_ov.get(sf_name.lower(), "")
            if so:
                left_t = _twips_int(nprops.get("Left"), 0)
                top_t = _twips_int(nprops.get("Top"), 0)
                width_t = _twips_int(nprops.get("Width"), form_width_twips)
                height_t = _twips_int(nprops.get("Height"), 3600)
                subforms.append(
                    {
                        "name": sf_name or so,
                        "source_object": so,
                        "source_slug": to_slug(so),
                        "section": section_name,
                        "tab_name": current_tab,
                        "visible": _ctrl_bool(nprops, ntype, "Visible", True),
                        "link_master_fields": nprops.get("LinkMasterFields") or None,
                        "link_child_fields": nprops.get("LinkChildFields") or None,
                        "left_twips": left_t,
                        "top_twips": top_t,
                        "width_twips": width_t,
                        "height_twips": height_t,
                        "left_px": _twips_to_px(left_t),
                        "top_px": _twips_to_px(top_t),
                        "width_px": max(240, _twips_to_px(width_t)),
                        "height_px": max(160, _twips_to_px(height_t)),
                        "box_left_twips": left_t,
                        "box_right_twips": left_t + width_t,
                    }
                )
            return

        if ntype == "CommandButton":
            cap = _clean_access_caption(nprops.get("Caption") or "")
            bname = str(nprops.get("Name") or cap or f"btn_{len(buttons)}")
            em = str(nprops.get("OnClickEmMacro") or "")
            on_click = str(nprops.get("OnClick") or "")
            hyperlink_addr = str(nprops.get("HyperlinkAddress") or "").strip()
            actions = re.findall(r'Action\s*=\s*"([^"]+)"', em) + re.findall(r'Action Name="([^"]+)"', em)
            com_flags = [a for a in actions if a.lower() in COM_MACRO_ACTIONS]
            if "583" in em or "584" in em:
                com_flags.append("OutlookRunCommand")
            if cap or hyperlink_addr or actions or on_click:
                left_t = _twips_int(nprops.get("Left"), 0)
                top_t = _twips_int(nprops.get("Top"), 0)
                width_t = _twips_int(nprops.get("Width"), 1440)
                height_t = _twips_int(nprops.get("Height"), 360)
                b_back_style = _twips_int(nprops.get("BackStyle"), 1)
                b_back_col = _resolve_access_color(
                    nprops,
                    color_key="BackColor",
                    theme_key="BackThemeColorIndex",
                    tint_key="BackTint",
                    shade_key="BackShade",
                    palette=theme_palette,
                )
                b_fore_col = _resolve_access_color(
                    nprops,
                    color_key="ForeColor",
                    theme_key="ForeThemeColorIndex",
                    tint_key="ForeTint",
                    shade_key="ForeShade",
                    palette=theme_palette,
                )
                b_hover_col = _resolve_access_color(
                    nprops,
                    color_key="HoverColor",
                    theme_key="HoverThemeColorIndex",
                    tint_key="HoverTint",
                    shade_key="HoverShade",
                    palette=theme_palette,
                )
                buttons.append(
                    {
                        "name": bname,
                        "caption": cap,
                        "tooltip": str(nprops.get("ControlTipText") or ""),
                        "hyperlink_address": hyperlink_addr or None,
                        "section": section_name,
                        "tab_name": current_tab,
                        "visible": _ctrl_bool(nprops, ntype, "Visible", True),
                        "macro_actions": sorted(set(actions)),
                        "com_traps": sorted(set(com_flags)),
                        "access_dirty_save": bool(re.search(r'Argument\s*=\s*"97"|SaveRecord', em, re.IGNORECASE)),
                        "ui_action": _infer_button_action(
                            bname,
                            cap,
                            em,
                            actions,
                            form_slug_lookup,
                            report_slug_lookup,
                            hyperlink_address=hyperlink_addr or None,
                        ),
                        "left_twips": left_t,
                        "top_twips": top_t,
                        "width_twips": width_t,
                        "height_twips": height_t,
                        "left_px": _twips_to_px(left_t),
                        "top_px": _twips_to_px(top_t),
                        "width_px": max(24 if not cap else 64, _twips_to_px(width_t)),
                        "height_px": max(24, _twips_to_px(height_t)),
                        "horizontal_anchor": _twips_int(nprops.get("HorizontalAnchor"), 0),
                        "back_style": b_back_style,
                        "back_color": b_back_col if b_back_style != 0 else None,
                        "fore_color": b_fore_col,
                        "hover_color": b_hover_col,
                        "font_name": str(nprops.get("FontName") or ""),
                        "font_size": _twips_int(nprops.get("FontSize"), 10),
                        "font_weight": _twips_int(nprops.get("FontWeight"), 400),
                        "font_underline": _access_bool(nprops, "FontUnderline", default=False),
                        "alignment": _twips_int(nprops.get("Alignment"), 0),
                        "box_left_twips": left_t,
                        "box_right_twips": left_t + width_t,
                    }
                )
            return

        if ntype == "Label" and not inside_data_ctrl:
            cap = _clean_access_caption(nprops.get("Caption") or "")
            lname = str(nprops.get("Name") or "")
            # Skip empty, symbol-font glyphs (Wingdings/Webdings), or lone punctuation other than #, $, %
            font_lower = str(nprops.get("FontName") or "").strip().lower()
            is_symbol_font = any(s in font_lower for s in ("wingdings", "webdings", "symbol", "marlett"))
            if cap and not is_symbol_font and (len(cap) > 1 or cap.isalnum() or cap in ("#", "$", "%")):
                left_t = _twips_int(nprops.get("Left"), 0)
                top_t = _twips_int(nprops.get("Top"), 0)
                width_t = _twips_int(nprops.get("Width"), 2400)
                height_t = _twips_int(nprops.get("Height"), 360)
                l_back_style = _twips_int(nprops.get("BackStyle"), 0)
                standalone_labels.append(
                    {
                        "name": lname,
                        "caption": cap,
                        "section": section_name,
                        "tab_name": current_tab,
                        "visible": _ctrl_bool(nprops, ntype, "Visible", True),
                        "is_title": lname.lower() == "auto_title0",
                        "font_name": str(nprops.get("FontName") or ""),
                        "font_size": _twips_int(nprops.get("FontSize"), 10),
                        "font_weight": _twips_int(nprops.get("FontWeight"), 400),
                        "font_underline": _access_bool(nprops, "FontUnderline", default=False),
                        "text_align": _twips_int(nprops.get("TextAlign"), 1),
                        "fore_color": _resolve_access_color(
                            nprops,
                            color_key="ForeColor",
                            theme_key="ForeThemeColorIndex",
                            tint_key="ForeTint",
                            shade_key="ForeShade",
                            palette=theme_palette,
                        ),
                        "back_color": (
                            _resolve_access_color(
                                nprops,
                                color_key="BackColor",
                                theme_key="BackThemeColorIndex",
                                tint_key="BackTint",
                                shade_key="BackShade",
                                palette=theme_palette,
                            )
                            if l_back_style == 1
                            else None
                        ),
                        "left_twips": left_t,
                        "top_twips": top_t,
                        "width_twips": width_t,
                        "height_twips": height_t,
                        "left_px": _twips_to_px(left_t),
                        "top_px": _twips_to_px(top_t),
                        "width_px": max(48, _twips_to_px(width_t)),
                        "height_px": max(20, _twips_to_px(height_t)),
                        "horizontal_anchor": _twips_int(nprops.get("HorizontalAnchor"), 0),
                        "box_left_twips": left_t,
                        "box_right_twips": left_t + width_t,
                    }
                )
            return

        for ch in node["children"]:
            _walk_section(ch, section_name, current_tab, inside_data_ctrl)

    for sec in sections_nodes:
        sec_raw_name = str(sec["props"].get("Name") or sec["type"])
        if sec["type"] == "FormHeader" or sec_raw_name.lower() == "formheader":
            sec_key = "FormHeader"
        elif sec["type"] == "FormFooter" or sec_raw_name.lower() == "formfooter":
            sec_key = "FormFooter"
        else:
            sec_key = "Detail"
        h_twips = _twips_int(sec["props"].get("Height"), 0)
        sec_bg = _resolve_access_color(
            sec["props"],
            color_key="BackColor",
            theme_key="BackThemeColorIndex",
            tint_key="BackTint",
            shade_key="BackShade",
            palette=theme_palette,
        )
        section_meta[sec_key] = {
            "height_twips": h_twips,
            "height_px": _twips_to_px(h_twips),
            "visible": _is_access_visible(sec["props"]),
            "back_color": sec_bg,
        }
        _walk_section(sec, sec_key)

    # Compute spatial 12-column CSS Grid placement per (section, tab_name) container
    tab_top_twips = tab_ctl_meta["top_twips"] if tab_ctl_meta else None
    containers: dict[tuple[str, str | None, str], list[dict[str, Any]]] = {}
    for ctrl in controls:
        if not ctrl["visible"]:
            continue
        band = "body"
        if ctrl["section"] == "Detail" and ctrl["tab_name"] is None and tab_top_twips is not None:
            band = "pre_tab" if ctrl["top_twips"] < tab_top_twips else "post_tab"
        ctrl["detail_band"] = band
        containers.setdefault((ctrl["section"], ctrl["tab_name"], band), []).append(ctrl)
    for lbl in standalone_labels:
        if not lbl["visible"] or lbl["is_title"] or lbl["section"] == "FormHeader":
            continue
        band = "body"
        if lbl["section"] == "Detail" and lbl["tab_name"] is None and tab_top_twips is not None:
            band = "pre_tab" if lbl["top_twips"] < tab_top_twips else "post_tab"
        lbl["detail_band"] = band
        containers.setdefault((lbl["section"], lbl["tab_name"], band), []).append(lbl)
    for sf in subforms:
        if not sf["visible"]:
            continue
        band = "body"
        if sf["section"] == "Detail" and sf["tab_name"] is None and tab_top_twips is not None:
            band = "pre_tab" if sf["top_twips"] < tab_top_twips else "post_tab"
        sf["detail_band"] = band
        containers.setdefault((sf["section"], sf["tab_name"], band), []).append(sf)

    for (sec_key, tab_key, _band), grp in containers.items():
        pm = tab_pages_meta.get(tab_key or "")
        c_left = pm["left_twips"] if pm and pm["left_twips"] > 0 else 0
        c_width = pm["width_twips"] if pm and pm["width_twips"] > 1200 else form_width_twips
        _assign_spatial_grid_layout(grp, container_left=c_left, container_width=c_width)

    # Sort controls & buttons deterministically for clean rendering
    controls.sort(
        key=lambda c: (
            0 if c["section"] == "FormHeader" else (1 if c["section"] == "Detail" else 2),
            tabs.index(c["tab_name"]) if c["tab_name"] in tabs else -1,
            c.get("grid_row_start", 999),
            c.get("grid_col_start", 999),
            c["tab_index"],
        )
    )
    buttons.sort(key=lambda b: (b["section"], b["top_twips"], b["left_twips"]))

    # Apply per-form overrides (FIND-038: High-Fidelity Original Canvas is the default; "grid" opt-in)
    fslug = to_slug(ff.stem)
    f_ov = forms_ov.get(ff.stem.lower()) or forms_ov.get(fslug) or {}
    layout_mode = str(
        f_ov.get("layout_mode")
        or form_layouts_ov.get(ff.stem.lower())
        or form_layouts_ov.get(fslug)
        or "canvas"
    ).lower()
    if layout_mode not in ("grid", "canvas"):
        layout_mode = "canvas"

    default_view = int(
        f_ov["default_view"]
        if "default_view" in f_ov
        else (int(props["DefaultView"]) if str(props.get("DefaultView", "")).isdigit() else 0)
    )
    split_orient = int(
        f_ov["split_form_orientation"]
        if "split_form_orientation" in f_ov
        else (
            int(props["SplitFormOrientation"])
            if str(props.get("SplitFormOrientation", "")).isdigit()
            else 1
        )
    )

    split_size_twips = _twips_int(props.get("SplitFormSize"), 0)
    split_splitter_bar = str(props.get("SplitFormSplitterBar", "1")).strip().lower() not in (
        "0",
        "false",
        "notdefault",
    )
    detail_sec_visible = bool((section_meta.get("Detail") or {}).get("visible", True))
    header_h_twips = int((section_meta.get("FormHeader") or {}).get("height_twips") or 0)
    inferred_detail_hidden = default_view == 5 and (
        (not detail_sec_visible)
        or (
            not split_splitter_bar
            and split_size_twips > 0
            and header_h_twips > 0
            and split_size_twips <= header_h_twips + 120
        )
    )
    detail_pane_hidden = (
        not bool(f_ov["show_detail_pane"])
        if "show_detail_pane" in f_ov
        else inferred_detail_hidden
    )

    button_actions_ov = {
        str(k).lower(): v
        for k, v in (overrides.get("button_actions") or {}).items()
        if isinstance(v, dict)
    }
    for btn in buttons:
        _bname = str(btn.get("name") or "").lower()
        _bov = button_actions_ov.get(f"{ff.stem}.{_bname}".lower()) or button_actions_ov.get(f"{fslug}.{_bname}")
        if _bov:
            btn["ui_action"] = {**(btn.get("ui_action") or {}), **_bov}
    # Runtime-visible buttons (e.g. Access Form_Current toggles Visible for
    # controls stored as Valid=NotDefault) can be explicitly kept visible
    # through generic ir_overrides.json forms.<slug>.force_visible_buttons (FIND-071).
    _force_visible_buttons = {
        str(_fv).strip().lower()
        for _fv in (f_ov.get("force_visible_buttons") or [])
        if str(_fv).strip()
    }
    if _force_visible_buttons:
        for btn in buttons:
            if str(btn.get("name") or "").lower() in _force_visible_buttons:
                btn["visible"] = True
    # Read companion forms/<Name>.json for decoded ConditionalFormatting and print settings (FIND-051)
    form_cond_fmt: Any = None
    form_page_setup: dict[str, Any] | None = None
    f_json_path = ff.with_suffix(".json")
    if f_json_path.is_file():
        try:
            fj_items = (json.loads(f_json_path.read_text(encoding="utf-8-sig", errors="replace")).get("Items") or {})
            if isinstance(fj_items, dict):
                if fj_items.get("ConditionalFormatting"):
                    form_cond_fmt = fj_items["ConditionalFormatting"]
                pr_raw = fj_items.get("Printer")
                mg_raw = fj_items.get("Margins")
                pr: dict[str, Any] = pr_raw if isinstance(pr_raw, dict) else {}
                mg: dict[str, Any] = mg_raw if isinstance(mg_raw, dict) else {}
                if pr or mg:
                    form_page_setup = {
                        "orientation": str(pr.get("Orientation") or "").strip().lower() or None,
                        "paper_size": str(pr.get("PaperSize") or "Letter").strip(),
                        "left_in": mg.get("LeftMargin"),
                        "top_in": mg.get("TopMargin"),
                        "right_in": mg.get("RightMargin"),
                        "bottom_in": mg.get("BotMargin"),
                    }
        except (ValueError, TypeError):
            pass

    form_events = [
        ev
        for ev in ("OnOpen", "OnLoad", "OnCurrent", "BeforeUpdate", "AfterUpdate", "OnClose")
        if props.get(ev) or props.get(f"{ev}EmMacro")
    ]

    return (
        {
            "legacy_name": ff.stem,
            "slug": fslug,
            "label": str(f_ov.get("label") or "").strip() or _clean_access_caption(props.get("Caption") or ff.stem) or ff.stem,
            "record_source": record_source,
            "resolved_query_slug": (
                qry_by_legacy.get(rs_key, {}).get("slug") if record_source and "rs_key" in locals() else None
            ),
            "resolved_table_slug": resolved_tbl["slug"] if resolved_tbl else None,
            "layout_mode": layout_mode,
            "form_width_twips": form_width_twips,
            "form_width_px": form_width_px,
            "default_view": default_view,
            "split_form_orientation": split_orient,
            "split_form_size_twips": split_size_twips,
            "split_form_splitter_bar": split_splitter_bar,
            "detail_pane_hidden": detail_pane_hidden,
            "is_continuous": bool(
                record_source
                and (
                    detail_pane_hidden
                    or (default_view in (1, 2) and resolved_tbl is None)
                    or (
                        not f_ov.get("layout_mode")
                        and default_view == 0
                        and int((section_meta.get("Detail") or {}).get("height_twips") or 0) <= 600
                    )
                )
            ),
            "detail_form_slug": (
                str(f_ov.get("detail_form_slug") or f_ov.get("detail_form") or "").strip() or None
            ),
            "detail_pk_attr": str(f_ov.get("detail_pk_attr") or "").strip() or None,
            "close_target_form_slug": (
                str(f_ov.get("close_target_form_slug") or f_ov.get("close_target_form") or "").strip() or None
            ),
            "sections": section_meta,
            "popup": _access_bool(props, "PopUp", default=False),
            "modal": _access_bool(props, "Modal", default=False),
            "navigation_buttons": (
                bool(f_ov["navigation_buttons"])
                if "navigation_buttons" in f_ov
                else _access_bool(props, "NavigationButtons", default=True)
            ),
            "navigation_caption": _clean_access_caption(props.get("NavigationCaption") or ""),
            "allow_edits": _access_bool(props, "AllowEdits", default=True),
            "allow_additions": _access_bool(props, "AllowAdditions", default=True),
            "allow_deletions": _access_bool(props, "AllowDeletions", default=True),
            "allow_filters": _access_bool(props, "AllowFilters", default=True),
            "data_entry": _access_bool(props, "DataEntry", default=False),
            "form_filter": str(props.get("Filter") or "").strip() or None,
            "filter_on_load": _access_bool(props, "FilterOnLoad", default=False),
            "order_by": str(props.get("OrderBy") or "").strip() or None,
            "order_by_on_load": _access_bool(props, "OrderByOnLoad", default=False),
            "totals_row": _access_bool(props, "TotalsRow", default=False),
            "form_events": form_events,
            "conditional_formatting": form_cond_fmt,
            "page_setup": form_page_setup,
            "dynamic_labels": dict(f_ov.get("dynamic_labels") or {}),
            "control_styles": dict(f_ov.get("control_styles") or {}),
            "column_titles": dict(f_ov.get("column_titles") or {}),
            "grid_height": str(f_ov.get("grid_height") or "").strip() or None,
            "show_grid_header": f_ov.get("show_grid_header") if "show_grid_header" in f_ov else None,
            "option_group_modes": (
                f_ov.get("option_group_modes")
                if isinstance(f_ov.get("option_group_modes"), dict)
                else None
            ),
            "has_code_behind": (fdir / f"{ff.stem}.cls").exists(),
            "tab_ctl": tab_ctl_meta,
            "tabs": tabs,
            "controls": controls,
            "header_controls": header_controls,
            "labels": standalone_labels,
            "shapes": shapes,
            "images": images,
            "subforms": subforms,
            "buttons": buttons,
            "min_role": "viewer",
            "source_file": ff.relative_to(exports_dir).as_posix(),
        }
    )



def parse_forms_ir(
    exports_dir: Path,
    local_tables: list[dict[str, Any]],
    queries_ir: list[dict[str, Any]],
    overrides: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    fdir = exports_dir / "forms"
    if not fdir.is_dir():
        return []

    overrides = overrides or {}
    form_layouts_ov: dict[str, str] = {
        str(k).lower(): str(v).lower() for k, v in (overrides.get("form_layouts") or {}).items()
    }
    forms_ov: dict[str, dict[str, Any]] = {
        str(k).lower(): v for k, v in (overrides.get("forms") or {}).items() if isinstance(v, dict)
    }

    tbl_by_legacy = {t["legacy_name"].lower(): t for t in local_tables}
    qry_to_tbl: dict[str, str] = {}
    qry_by_legacy: dict[str, dict[str, Any]] = {}
    for q in queries_ir:
        qry_by_legacy[q["legacy_name"].lower()] = q
        if len(q.get("referenced_tables", [])) == 1:
            qry_to_tbl[q["legacy_name"].lower()] = q["referenced_tables"][0]
    # Transitive resolution for single-source queries referencing another saved query (FIND-069)
    for _ in range(4):
        changed = False
        for q_key, target in list(qry_to_tbl.items()):
            t_low = target.lower()
            if t_low not in tbl_by_legacy and t_low in qry_to_tbl and qry_to_tbl[t_low] != target:
                qry_to_tbl[q_key] = qry_to_tbl[t_low]
                changed = True
        if not changed:
            break

    theme_palette = _load_office_theme_palette(exports_dir)
    all_form_files = sorted(fdir.glob("*.form"))
    form_slug_lookup = {ff.stem.lower(): to_slug(ff.stem) for ff in all_form_files}
    rdir = exports_dir / "reports"
    report_slug_lookup = (
        {rf.stem.lower(): to_slug(rf.stem) for rf in sorted(rdir.glob("*.report"))}
        if rdir.is_dir()
        else {}
    )

    forms_out: list[dict[str, Any]] = []
    for ff in all_form_files:
        forms_out.append(
            _parse_single_form(
                ff,
                exports_dir,
                fdir,
                local_tables,
                tbl_by_legacy,
                qry_to_tbl,
                qry_by_legacy,
                form_layouts_ov,
                forms_ov,
                theme_palette,
                form_slug_lookup,
                report_slug_lookup,
                overrides,
            )
        )

    # Resolve subform child table / FK attributes AND linked detail/close-target forms (FIND-031 / FIND-036)
    startup_main_slug = _extract_startup_main_form_slug(exports_dir)
    form_by_slug = {f["slug"]: f for f in forms_out}
    for f in forms_out:
        if f.get("detail_pane_hidden"):
            for btn in f.get("buttons", []):
                ua = btn.get("ui_action") or {}
                if ua.get("kind") == "open_form" and ua.get("target_slug"):
                    tgt = form_by_slug.get(ua["target_slug"])
                    if (
                        tgt
                        and tgt["slug"] != f["slug"]
                        and tgt.get("resolved_table_slug") == f.get("resolved_table_slug")
                        and int(tgt.get("default_view", 0)) == 0
                    ):
                        f["detail_form_slug"] = tgt["slug"]
                        tgt["close_target_form_slug"] = f["slug"]
                        break
        elif int(f.get("default_view", 0)) in (1, 2) and f.get("resolved_table_slug"):
            # Datasheet / continuous subforms on a table (e.g. Contact Assets Datasheet Subform)
            # open the companion single-record detail form on row double-click (FIND-050).
            companion_detail = next(
                (
                    other["slug"]
                    for other in forms_out
                    if other["slug"] != f["slug"]
                    and other.get("resolved_table_slug") == f.get("resolved_table_slug")
                    and int(other.get("default_view", 0)) == 0
                ),
                None,
            )
            if companion_detail:
                f["detail_form_slug"] = companion_detail
        parent_tbl = next((t for t in local_tables if t["slug"] == f.get("resolved_table_slug")), None)
        parent_col_map = {c["legacy_name"].lower(): c["attr_name"] for c in parent_tbl["columns"]} if parent_tbl else {}
        for sf in f["subforms"]:
            child_form = form_by_slug.get(sf["source_slug"])
            child_tslug = child_form.get("resolved_table_slug") if child_form else None
            sf["child_table_slug"] = child_tslug
            child_tbl = next((t for t in local_tables if t["slug"] == child_tslug), None)
            child_col_map = {c["legacy_name"].lower(): c["attr_name"] for c in child_tbl["columns"]} if child_tbl else {}
            raw_lm = str(sf.get("link_master_fields") or "").strip().strip("[]")
            raw_lc = str(sf.get("link_child_fields") or "").strip().strip("[]")
            lm = raw_lm.lower()
            lc = raw_lc.lower()
            sf["master_attr"] = (
                parent_col_map.get(lm)
                or (_field_attr(raw_lm) if raw_lm else "")
                or (parent_tbl["pk_columns"][0].lower() if parent_tbl else "id")
            )
            sf["child_fk_attr"] = child_col_map.get(lc) or (_field_attr(raw_lc) if raw_lc else None)

    # Fallback Close target: companion list/split form on same table, or primary AutoExec landing form for dialogs
    for f in forms_out:
        if f.get("close_target_form_slug"):
            continue
        f_tslug = f.get("resolved_table_slug")
        if f_tslug and int(f.get("default_view", 0)) == 0:
            companion = next(
                (
                    other["slug"]
                    for other in forms_out
                    if other["slug"] != f["slug"]
                    and other.get("resolved_table_slug") == f_tslug
                    and int(other.get("default_view", 0)) in (1, 2, 5)
                ),
                None,
            )
            if companion:
                f["close_target_form_slug"] = companion
                continue
        if (
            startup_main_slug
            and startup_main_slug in form_by_slug
            and startup_main_slug != f["slug"]
            and (f.get("popup") or not f.get("navigation_buttons", True))
        ):
            f["close_target_form_slug"] = startup_main_slug

    return forms_out

