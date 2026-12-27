"""High-fidelity MS Access form canvas, spatial-grid, and continuous-subform HTML generator."""

from __future__ import annotations

import html as html_lib
import json
import re
from typing import Any

from .views_html import _build_tabulator_columns


def _safe_dom_id(val: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(val or "").lower()).strip("_") or "item"


def _contrast_text_color(bg_hex: str | None, preferred_fg: str | None) -> str:
    """Guarantee readable text contrast on solid MS Access themed buttons."""
    if not bg_hex:
        return preferred_fg or "#1f2937"
    h = bg_hex.lstrip("#")
    if len(h) != 6:
        return preferred_fg or "#ffffff"
    br, bg, bb = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    bg_lum = (0.299 * br + 0.587 * bg + 0.114 * bb) / 255.0
    if preferred_fg:
        fh = preferred_fg.lstrip("#")
        if len(fh) == 6:
            fr, fg, fb = int(fh[0:2], 16), int(fh[2:4], 16), int(fh[4:6], 16)
            fg_lum = (0.299 * fr + 0.587 * fg + 0.114 * fb) / 255.0
            if abs(bg_lum - fg_lum) >= 0.35:
                return preferred_fg
    return "#ffffff" if bg_lum < 0.5 else "#0f172a"


def _access_pt_to_px(pt: Any, default_pt: int = 10) -> int:
    try:
        v = int(float(str(pt)))
    except (TypeError, ValueError):
        v = default_pt
    if v <= 0:
        v = default_pt
    return max(10, min(42, round(v * 1.333)))


def _access_font_css(font_name: str | None) -> str:
    if not font_name:
        return ""
    clean = str(font_name).replace('"', "").replace("'", "").strip()
    if not clean:
        return ""
    return f"font-family:'{clean}',var(--mig-font-sans);"


def _pos_style(
    item: dict[str, Any],
    fw_px: int,
    *,
    offset_x: int = 0,
    offset_y: int = 0,
    stretch_container: bool = False,
    min_h: int | None = None,
) -> str:
    l = max(0, int(item.get("left_px", 0)) - offset_x)
    t = max(0, int(item.get("top_px", 0)) - offset_y)
    w = int(item.get("width_px", 0))
    h = int(item.get("height_px", 0))
    if min_h is not None:
        h = max(min_h, h)
    anchor = int(item.get("horizontal_anchor", 0)) if stretch_container else 0
    if anchor == 1:
        r_gap = max(0, fw_px - (int(item.get("left_px", 0)) + w))
        return f"right:{r_gap}px;top:{t}px;width:{w}px;height:{h}px;"
    if anchor == 2:
        r_gap = max(0, fw_px - (int(item.get("left_px", 0)) + w))
        return f"left:{l}px;right:{r_gap}px;top:{t}px;height:{h}px;"
    return f"left:{l}px;top:{t}px;width:{w}px;height:{h}px;"


def _render_form_button(
    btn: dict[str, Any],
    *,
    prefix: str,
    fslug: str,
    tslug: str | None,
    close_target_form_slug: str | None = None,
    extra_cls: str = "",
    style_attr: str = "",
    canvas_mode: bool = False,
    grid_selector: str | None = None,
    api_url: str | None = None,
    overlap_icon_px: int = 0,
    save_close_form_id: str | None = None,
) -> str:
    cap = html_lib.escape(str(btn.get("caption") or ""))
    tip_raw = str(btn.get("tooltip") or "").strip()
    act = btn.get("ui_action") or {"kind": "custom"}
    kind = act.get("kind", "custom")

    # Compute button visual class & inline Access style in Canvas mode
    if canvas_mode:
        b_back_style = int(btn.get("back_style", 1))
        b_bg = btn.get("back_color")
        b_fg = btn.get("fore_color")
        b_font = _access_font_css(btn.get("font_name"))
        b_fsize = _access_pt_to_px(btn.get("font_size"), 10)
        b_fw = int(btn.get("font_weight") or 400)
        b_under = "text-decoration:underline;" if btn.get("font_underline") else ""
        pad_left = f"padding-left:{min(overlap_icon_px, 28) + 4}px !important;justify-content:flex-start;" if overlap_icon_px > 0 and cap else ""

        if not cap:
            base_cls = "mig-acc-btn mig-acc-btn-overlay"
            color_css = ""
        elif kind == "hyperlink":
            base_cls = "mig-acc-btn mig-acc-btn-link"
            fg_eff = b_fg or "#0563c1"
            color_css = f"color:{fg_eff};{b_font}font-size:{b_fsize}px;font-weight:{b_fw};{b_under}"
        elif b_back_style == 0 or not b_bg:
            base_cls = "mig-acc-btn mig-acc-btn-transparent"
            fg_eff = b_fg or "#1f2937"
            style_attr = re.sub(r"\bwidth:(\d+)px;", r"min-width:\1px;width:auto;", style_attr)
            color_css = f"color:{fg_eff};{b_font}font-size:{b_fsize}px;font-weight:{b_fw};{b_under}{pad_left}"
        else:
            base_cls = "mig-acc-btn mig-acc-btn-solid"
            fg_eff = _contrast_text_color(b_bg, b_fg)
            color_css = f"background-color:{b_bg};color:{fg_eff};{b_font}font-size:{b_fsize}px;font-weight:{b_fw};{b_under}{pad_left}"
        st_val = f"{style_attr}{color_css}"
        cls_primary = f"{base_cls}{(' ' + extra_cls) if extra_cls else ''}"
        cls_secondary = cls_primary
        cls_danger = cls_primary
        cls_ghost = cls_primary
    else:
        cls_extra = f" {extra_cls}" if extra_cls else ""
        cls_primary = f"mig-btn mig-btn-primary{cls_extra}"
        cls_secondary = f"mig-btn mig-btn-secondary{cls_extra}"
        cls_danger = f"mig-btn mig-btn-danger{cls_extra}"
        cls_ghost = f"mig-btn mig-btn-ghost{cls_extra}"
        st_val = style_attr

    st = f' style="{st_val}"' if st_val else ""
    aria = f' aria-label="{html_lib.escape(tip_raw or str(btn.get("name") or "Action"))}"' if not cap else ""
    title_attr = f' title="{html_lib.escape(tip_raw)}"' if tip_raw else ""

    if kind == "hyperlink" and act.get("href"):
        href = html_lib.escape(str(act["href"]))
        return (
            f'<a class="{cls_secondary}"{st}{aria}{title_attr} '
            f'href="{href}" target="_blank" rel="noopener noreferrer">{cap}</a>'
        )
    if kind == "search_go" and grid_selector and api_url:
        return (
            f'<button type="button" class="{cls_ghost}"{st}{aria}{title_attr} '
            f"onclick='window.MigShell && window.MigShell.applyListHeaderControls({json.dumps(grid_selector)}, {json.dumps(api_url)})'>{cap}</button>"
        )
    if kind == "search_clear" and grid_selector and api_url:
        return (
            f'<button type="button" class="{cls_ghost}"{st}{aria}{title_attr} '
            f"onclick='var ws=document.getElementById(\"mig-workspace\");var s=ws&&ws.querySelector(\"[data-acc-header-role=search_box]\");if(s)s.value=\"\";window.MigShell&&window.MigShell.applyListHeaderControls({json.dumps(grid_selector)}, {json.dumps(api_url)})'>{cap}</button>"
        )
    if kind == "switch_subform" and act.get("target_slug"):
        tgt = html_lib.escape(str(act["target_slug"]))
        return (
            f'<button type="button" class="{cls_secondary}"{st}{aria}{title_attr} '
            f'data-mig-subform-switch data-target-form="{tgt}" '
            f'hx-get="{prefix}/forms/{tgt}?embedded=1" '
            f'hx-target="#subform-host-{fslug}" hx-swap="innerHTML">{cap}</button>'
        )
    if kind == "retired":
        reason = str(act.get("reason") or "Retired per ASM-05 (Access design wizard)")
        return (
            f'<button type="button" class="{cls_ghost}"{st}{aria} '
            f'title="{html_lib.escape(reason)}" disabled>{cap}</button>'
        )
    if kind == "form_action":
        action_name = html_lib.escape(str(act.get("action") or act.get("target_slug") or "action"))
        confirm = str(act.get("confirm") or "")
        confirm_attr = f' hx-confirm="{html_lib.escape(confirm)}"' if confirm else ""
        include_attr = ' hx-include="closest form"'
        banner_target = f"#mig-form-action-banner-{fslug}"
        if act.get("with_pk"):
            return (
                f'{{% if rec_pk %}}<button type="button" class="{cls_primary}"{st}{aria}{title_attr} '
                f'hx-post="{prefix}/forms/{fslug}/{{{{ rec_pk }}}}/actions/{action_name}" '
                f'hx-target="{banner_target}" hx-swap="innerHTML"'
                f'{confirm_attr} hx-push-url="false">{cap}</button>{{% endif %}}'
            )
        return (
            f'<button type="button" class="{cls_primary}"{st}{aria}{title_attr} '
            f'hx-post="{prefix}/forms/{fslug}/actions/{action_name}" '
            f'hx-target="{banner_target}" hx-swap="innerHTML"'
            f'{include_attr}{confirm_attr} hx-push-url="false">{cap}</button>'
        )
    if kind == "show_hide_columns" and grid_selector:
        bid = f"btn-col-chooser-{fslug}-{_safe_dom_id(str(btn.get('name') or 'cols'))}"
        return (
            f'<button type="button" id="{bid}" data-mig-col-chooser-trigger class="{cls_secondary}"{st}{aria}{title_attr} '
            f"onclick='window.MigShell && window.MigShell.toggleColumnChooser(this, {json.dumps(grid_selector)})'>{cap}</button>"
        )
    if kind == "open_form" and act.get("target_slug"):
        tgt = act["target_slug"]
        qs = "?mode=new" if act.get("data_mode") == "add" else ""
        force_attr = ' data-tab-force-reload="true"' if act.get("data_mode") == "add" else ""
        return (
            f'<a class="{cls_secondary}"{st}{aria}{title_attr} '
            f'data-mig-doc-tab-trigger data-tab-key="forms:{tgt}" data-tab-kind="forms"{force_attr} '
            f'href="{prefix}/forms/{tgt}{qs}" hx-get="{prefix}/forms/{tgt}{qs}" '
            f'hx-target="#mig-workspace" hx-push-url="true">{cap}</a>'
        )
    if kind == "open_report" and act.get("target_slug"):
        tgt = act["target_slug"]
        return (
            f'<a class="{cls_secondary}"{st}{aria}{title_attr} '
            f'href="{prefix}/reports/{tgt}/print" target="_blank">{cap}</a>'
        )
    if kind == "print":
        return f'<button type="button" class="{cls_secondary}"{st}{aria}{title_attr} onclick="window.print()">{cap}</button>'
    if kind == "save_and_new":
        return (
            f'{{% if can_edit %}}<button type="submit" form="bound-form-{fslug}" name="_action" '
            f'value="save_and_new" class="{cls_primary}"{st}{aria}{title_attr}>{cap}</button>{{% endif %}}'
        )
    if kind == "new_record":
        return (
            f'<a class="{cls_primary}"{st}{aria}{title_attr} '
            f'href="{prefix}/forms/{fslug}?mode=new" hx-get="{prefix}/forms/{fslug}?mode=new" '
            f'hx-target="#mig-workspace">{cap}</a>'
        )
    if kind == "delete_record":
        return (
            f'{{% if can_edit and rec_pk %}}'
            f'<button type="submit" form="bound-form-{fslug}" '
            f'formaction="{prefix}/forms/{fslug}/{{{{ rec_pk }}}}/delete" '
            f'class="{cls_danger}"{st}{aria}{title_attr} '
            f'onclick="return window.confirm(\'Delete this record?\')">{cap}</button>{{% endif %}}'
        )
    if kind == "close":
        if close_target_form_slug:
            close_href = f"{prefix}/forms/{close_target_form_slug}"
            close_key_attr = f' data-close-target-key="forms:{close_target_form_slug}" data-close-target-kind="forms"'
        elif tslug:
            close_href = f"{prefix}/tables/{tslug}"
            close_key_attr = f' data-close-target-key="tables:{tslug}" data-close-target-kind="tables"'
        else:
            close_href = f"{prefix}/"
            close_key_attr = ""
        save_attr = f' data-mig-save-close-form="{save_close_form_id}"' if save_close_form_id else ""
        return (
            f'<a class="{cls_secondary}"{st}{aria}{title_attr} '
            f'data-mig-doc-close-tab="true"{close_key_attr}{save_attr} '
            f'href="{close_href}" hx-get="{close_href}" '
            f'hx-target="#mig-workspace" hx-push-url="true">{cap}</a>'
        )
    traps = ", ".join(btn.get("com_traps") or [])
    tip = f"Legacy macro action ({traps}) — see UI_MACRO_NOTES.md" if traps else (tip_raw or "See UI_MACRO_NOTES.md for custom macro wiring")
    toast_msg = json.dumps(f"{btn.get('caption') or btn.get('name')}: {tip}")
    return (
        f'<button type="button" class="{cls_ghost}"{st}{aria} '
        f'title="{html_lib.escape(tip)}" '
        f"onclick='if(window.MigShell) window.MigShell.showToast({{message: {toast_msg}, level: \"info\"}});'>{cap}</button>"
    )


def _render_grid_control(ctrl: dict[str, Any]) -> str:
    attr = ctrl.get("attr_name")
    label = html_lib.escape(str(ctrl["caption"]))
    req = not ctrl.get("nullable", True)
    req_html = '<span class="mig-required">*</span>' if req else ""
    wtype = ctrl.get("widget_type", "text")
    cs = ctrl.get("grid_col_start", 1)
    ce = ctrl.get("grid_col_end", 7)
    rs = ctrl.get("grid_row_start", 1)
    re_ = ctrl.get("grid_row_end", rs + 1)
    grid_style = f"grid-column: {cs} / {ce}; grid-row: {rs} / {re_};"

    if wtype == "readonly" or not attr:
        expr_hint = html_lib.escape(str(ctrl.get("control_source") or ""))
        val_expr = f'{{{{ record.get("{attr}", "") }}}}' if attr else "&mdash;"
        return (
            f'<div class="mig-field" style="{grid_style}">'
            f"<label>{label}</label>"
            f'<div class="mig-readonly-box" title="{expr_hint}">{val_expr}</div></div>'
        )

    err_html = f'{{% if errors.get("{attr}") %}}<span class="mig-field-error">{{{{ errors.get("{attr}") }}}}</span>{{% endif %}}'

    if wtype == "checkbox":
        return (
            f'<div class="mig-field mig-field-checkbox" style="{grid_style}">'
            f'<input type="hidden" name="{attr}" value="0">'
            f'<input id="field-{attr}" type="checkbox" name="{attr}" value="1" '
            f'{{% if record.get("{attr}") in (1, True, "1", "true", "True") %}}checked{{% endif %}}>'
            f'<label for="field-{attr}">{label}{req_html}</label>{err_html}</div>'
        )

    if wtype == "radio" and ctrl.get("option_buttons"):
        radios = "".join(
            f'<label class="mig-field-radio-item">'
            f'<input type="radio" name="{attr}" value="{html_lib.escape(str(ob["value"]))}" '
            f'{{% if record.get("{attr}")|string == "{html_lib.escape(str(ob["value"]))}" %}}checked{{% endif %}}>'
            f'{html_lib.escape(str(ob["label"]))}</label>'
            for ob in ctrl["option_buttons"]
        )
        return (
            f'<div class="mig-field" style="{grid_style}">'
            f"<label>{label}{req_html}</label>"
            f'<div class="mig-field-radio-group">{radios}</div>{err_html}</div>'
        )

    if wtype == "select":
        if ctrl.get("value_list"):
            opts = "".join(
                f'<option value="{html_lib.escape(str(v))}" '
                f'{{% if record.get("{attr}")|string == "{html_lib.escape(str(v))}" %}}selected{{% endif %}}>'
                f"{html_lib.escape(str(v))}</option>"
                for v in ctrl["value_list"]
            )
            return (
                f'<div class="mig-field" style="{grid_style}">'
                f'<label for="field-{attr}">{label}{req_html}</label>'
                f'<select id="field-{attr}" name="{attr}"><option value="">-- Select --</option>{opts}</select>'
                f"{err_html}</div>"
            )
        return (
            f'<div class="mig-field" style="{grid_style}">'
            f'<label for="field-{attr}">{label}{req_html}</label>'
            f'<select id="field-{attr}" name="{attr}"><option value="">-- Select --</option>'
            f'{{% for lv, ll in lookup_options.get("{attr}", []) %}}'
            f'<option value="{{{{ lv }}}}" {{% if record.get("{attr}")|string == lv|string %}}selected{{% endif %}}>{{{{ ll }}}}</option>'
            f"{{% endfor %}}</select>{err_html}</div>"
        )

    if wtype == "textarea":
        rows = int(ctrl.get("textarea_rows") or 4)
        req_attr = " required" if req else ""
        return (
            f'<div class="mig-field" style="{grid_style}">'
            f'<label for="field-{attr}">{label}{req_html}</label>'
            f'<textarea id="field-{attr}" name="{attr}" rows="{rows}"{req_attr}>'
            f'{{{{ record.get("{attr}", "") if record.get("{attr}") is not none else "" }}}}'
            f"</textarea>{err_html}</div>"
        )

    if wtype == "date":
        req_attr = " required" if req else ""
        return (
            f'<div class="mig-field" style="{grid_style}">'
            f'<label for="field-{attr}">{label}{req_html}</label>'
            f'<input id="field-{attr}" type="date" name="{attr}" '
            f'value="{{{{ (record.get("{attr}")|string)[:10] if record.get("{attr}") else "" }}}}"{req_attr}>'
            f"{err_html}</div>"
        )

    itype = "number" if wtype == "number" else "text"
    step_attr = ' step="any"' if itype == "number" else ""
    req_attr = " required" if req else ""
    return (
        f'<div class="mig-field" style="{grid_style}">'
        f'<label for="field-{attr}">{label}{req_html}</label>'
        f'<input id="field-{attr}" type="{itype}" name="{attr}"{step_attr}{req_attr} '
        f'value="{{{{ record.get("{attr}", "") if record.get("{attr}") is not none else "" }}}}">'
        f"{err_html}</div>"
    )


def _render_grid_items(
    *,
    controls: list[dict[str, Any]],
    labels: list[dict[str, Any]],
    subforms: list[dict[str, Any]],
    prefix: str,
) -> str:
    blocks: list[str] = []
    for ctrl in controls:
        blocks.append(_render_grid_control(ctrl))
    for lbl in labels:
        cs = lbl.get("grid_col_start", 1)
        ce = lbl.get("grid_col_end", 13)
        rs = lbl.get("grid_row_start", 1)
        re_ = lbl.get("grid_row_end", rs + 1)
        cls = "mig-static-label is-heading" if (lbl.get("font_weight", 400) >= 600 or lbl.get("font_size", 10) >= 12) else "mig-static-label"
        blocks.append(
            f'<div class="{cls}" style="grid-column: {cs} / {ce}; grid-row: {rs} / {re_};">'
            f"{html_lib.escape(str(lbl['caption']))}</div>"
        )
    for sf in subforms:
        cs = sf.get("grid_col_start", 1)
        ce = sf.get("grid_col_end", 13)
        rs = sf.get("grid_row_start", 1)
        re_ = sf.get("grid_row_end", rs + 1)
        sf_slug = sf["source_slug"]
        sf_title = html_lib.escape(str(sf["source_object"]))
        master_attr = sf.get("master_attr") or "id"
        child_fk = sf.get("child_fk_attr") or ""
        if child_fk:
            hx_url = f'{prefix}/forms/{sf_slug}?embedded=1&filter_field={child_fk}&filter_value={{{{ record.get("{master_attr}", "") }}}}'
            blocks.append(
                f'<div class="mig-subform-frame" style="grid-column: {cs} / {ce}; grid-row: {rs} / {re_};">'
                f'<div class="mig-subform-title"><span>{sf_title}</span>'
                f'<a class="mig-btn mig-btn-ghost" href="{prefix}/forms/{sf_slug}">Open Full</a></div>'
                f'{{% if record.get("{master_attr}") is not none %}}'
                f'<div hx-get="{hx_url}" hx-target="this" hx-trigger="load" hx-swap="innerHTML">'
                f'<p class="mig-page-subtitle">Loading related {sf_title}...</p></div>'
                f"{{% else %}}"
                f'<p class="mig-page-subtitle">Save or select a parent record to view linked {sf_title} rows.</p>'
                f"{{% endif %}}</div>"
            )
        else:
            blocks.append(
                f'<div class="mig-subform-frame" style="grid-column: {cs} / {ce}; grid-row: {rs} / {re_};">'
                f'<div class="mig-subform-title"><span>{sf_title}</span>'
                f'<a class="mig-btn mig-btn-ghost" href="{prefix}/forms/{sf_slug}">Open Full</a></div>'
                f'<div hx-get="{prefix}/forms/{sf_slug}?embedded=1" hx-target="this" hx-trigger="load" hx-swap="innerHTML">'
                f'<p class="mig-page-subtitle">Loading {sf_title}...</p></div></div>'
            )
    if not blocks:
        return ""
    return '<div class="mig-spatial-grid">\n    ' + "\n    ".join(blocks) + "\n  </div>"


def _calc_attr_name(name: str) -> str:
    base = str(name or "").strip().strip("[]")
    snake = re.sub(r"(?<=[a-z0-9])(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", "_", base).lower()
    return re.sub(r"[^a-z0-9_]+", "_", snake).strip("_")


def _render_calculated_display(expr: str) -> str:
    """Render common Access calculated-control expressions as safe Jinja read-only output."""
    raw = str(expr or "").strip()
    e = raw[1:].strip() if raw.startswith("=") else raw
    if "[AddedBy]" in e:
        return (
            "{% set _ab = record.get('added_by') or '' %}"
            "{% set _ao = record.get('added_on') or '' %}"
            "{% set _mb = record.get('modified_by') or '' %}"
            "{% set _mo = record.get('modified_on') or '' %}"
            "{% if _ab %}Added by {{ _ab }}{% endif %}"
            "{% if _ao %} on {{ _ao }}{% endif %}"
            "{% if _mb %}; Last changed by {{ _mb }}{% endif %}"
            "{% if _mo %} on {{ _mo }}{% endif %}"
        )
    m = re.match(r'^"([^"]*)"\s*&\s*(?:Nz\(\s*)?\[([A-Za-z0-9_]+)\]', e)
    if m:
        prefix = html_lib.escape(m.group(1))
        attr = _calc_attr_name(m.group(2))
        m_def = re.search(r'Nz\(\s*\[[^\]]+\]\s*,\s*"([^"]*)"\s*\)', e)
        default = m_def.group(1) if m_def else ""
        if default:
            return f"{prefix}{{{{ record.get('{attr}') or '{html_lib.escape(default)}' }}}}"
        return f"{prefix}{{{{ record.get('{attr}') or '' }}}}"
    m_mul = re.match(r'^\[([A-Za-z0-9_]+)\]\s*\*\s*\[([A-Za-z0-9_]+)\]$', e)
    if m_mul:
        a1, a2 = _calc_attr_name(m_mul.group(1)), _calc_attr_name(m_mul.group(2))
        return f"{{{{ (record.get('{a1}') or 0) * (record.get('{a2}') or 0) }}}}"
    if re.match(r'^Count\s*\(', e, re.IGNORECASE):
        return '<span data-mig-aggregate="count">&mdash;</span>'
    if re.match(r'^Sum\s*\(', e, re.IGNORECASE):
        m_mul_sum = re.search(r'\[([A-Za-z0-9_]+)\]\s*\*\s*\[([A-Za-z0-9_]+)\]', e)
        if m_mul_sum:
            a1, a2 = _calc_attr_name(m_mul_sum.group(1)), _calc_attr_name(m_mul_sum.group(2))
            return (
                f'<span data-mig-aggregate="sum" data-mig-sum-expr="{a1}*{a2}">&mdash;</span>'
            )
        m_sum = re.search(r'\[([A-Za-z0-9_]+)\]|([A-Za-z_][A-Za-z0-9_]*)\s*\)', e)
        if m_sum:
            fld = _calc_attr_name(m_sum.group(1) or m_sum.group(2) or "")
            if fld:
                return f'<span data-mig-aggregate="sum" data-mig-sum-field="{fld}">&mdash;</span>'
        return '<span data-mig-aggregate="sum">&mdash;</span>'
    return "&mdash;"


def _render_canvas_control(
    ctrl: dict[str, Any],
    *,
    fw_px: int = 800,
    offset_x: int = 0,
    offset_y: int = 0,
    stretch_container: bool = False,
) -> str:
    attr = ctrl.get("attr_name")
    label = html_lib.escape(str(ctrl["caption"]))
    wtype = ctrl.get("widget_type", "text")
    req = not ctrl.get("nullable", True)
    req_attr = " required" if req else ""
    parts: list[str] = []

    lg = ctrl.get("label_geom")
    if lg:
        lg_eff = dict(lg)
        ctrl_h = int(ctrl.get("height_px") or 22)
        lg_h = int(lg_eff.get("height_px") or 20)
        # FIND-041: Guard against corrupted MS Access GroupTable label heights (e.g. Owner_Label 236px on 22px ComboBox)
        if ctrl_h <= 36 and lg_h > max(48, int(ctrl_h * 2.5)):
            lg_eff["top_px"] = int(ctrl.get("top_px") or lg_eff.get("top_px") or 0)
            lg_eff["height_px"] = ctrl_h
        for_attr = f' for="field-{attr}"' if attr else ""
        lg_pos = _pos_style(lg_eff, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=18)
        lg_font = _access_font_css(lg_eff.get("font_name"))
        lg_size = _access_pt_to_px(lg_eff.get("font_size"), 9)
        lg_fw = int(lg_eff.get("font_weight") or 400)
        lg_fg = f"color:{lg_eff['fore_color']};" if lg_eff.get("fore_color") else ""
        lg_align = {1: "flex-start", 2: "center", 3: "flex-end"}.get(int(lg_eff.get("text_align") or 1), "flex-start")
        parts.append(
            f'<label class="mig-acc-field-label"{for_attr} '
            f'style="{lg_pos}{lg_font}font-size:{lg_size}px;font-weight:{lg_fw};{lg_fg}justify-content:{lg_align};">'
            f"{label}</label>"
        )

    pos = _pos_style(ctrl, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=20)
    c_font = _access_font_css(ctrl.get("font_name"))
    c_size = _access_pt_to_px(ctrl.get("font_size"), 10)
    c_fg = f"color:{ctrl['fore_color']} !important;" if ctrl.get("fore_color") else ""
    c_style = f"{pos}{c_font}font-size:{c_size}px !important;{c_fg}"
    err_cls = f'{{% if errors.get("{attr}") %}} mig-acc-input-invalid{{% endif %}}' if attr else ""
    err_tip = f' title="{{{{ errors.get("{attr}", "") }}}}"' if attr else ""

    if wtype == "readonly" or not attr:
        if attr:
            val_expr = f'{{{{ record.get("{attr}", "") }}}}'
        elif ctrl.get("is_calculated"):
            val_expr = _render_calculated_display(str(ctrl.get("control_source") or ""))
            if val_expr == "&mdash;":
                _cname_key = _calc_attr_name(str(ctrl.get("name") or ""))
                if _cname_key:
                    val_expr = f'{{{{ form_extra.get("{_cname_key}") or "&mdash;" | safe }}}}'
        else:
            val_expr = "&mdash;"
        parts.append(f'<div class="mig-acc-readonly" style="{pos}" title="{html_lib.escape(str(ctrl.get("control_source") or ""))}">{val_expr}</div>')
    elif wtype == "checkbox":
        cb_l = max(0, int(ctrl.get("left_px", 0)) - offset_x)
        cb_t = max(0, int(ctrl.get("top_px", 0)) - offset_y)
        if lg:
            parts.append(
                f'<input type="hidden" name="{attr}" value="0">'
                f'<input id="field-{attr}" type="checkbox" name="{attr}" value="1" class="mig-acc-checkbox" '
                f'style="left:{cb_l}px;top:{cb_t}px;" '
                f'{{% if record.get("{attr}") in (1, True, "1", "true", "True") %}}checked{{% endif %}}>'
            )
        else:
            parts.append(
                f'<label class="mig-canvas-item mig-field-checkbox" style="left:{cb_l}px;top:{cb_t}px;padding-top:0;z-index:4;">'
                f'<input type="hidden" name="{attr}" value="0">'
                f'<input id="field-{attr}" type="checkbox" name="{attr}" value="1" '
                f'{{% if record.get("{attr}") in (1, True, "1", "true", "True") %}}checked{{% endif %}}>'
                f"<span>{label}</span></label>"
            )
    elif wtype == "select":
        if ctrl.get("value_list"):
            opts = "".join(
                f'<option value="{html_lib.escape(str(v))}" '
                f'{{% if record.get("{attr}")|string == "{html_lib.escape(str(v))}" %}}selected{{% endif %}}>'
                f"{html_lib.escape(str(v))}</option>"
                for v in ctrl["value_list"]
            )
            parts.append(
                f'<select id="field-{attr}" name="{attr}"{req_attr} class="mig-canvas-item mig-canvas-input{err_cls}" style="{c_style}"{err_tip}>'
                f'<option value="">--</option>{opts}</select>'
            )
        else:
            parts.append(
                f'<select id="field-{attr}" name="{attr}"{req_attr} class="mig-canvas-item mig-canvas-input{err_cls}" style="{c_style}"{err_tip}>'
                f'<option value="">--</option>'
                f'{{% for lv, ll in lookup_options.get("{attr}", []) %}}'
                f'<option value="{{{{ lv }}}}" {{% if record.get("{attr}")|string == lv|string %}}selected{{% endif %}}>{{{{ ll }}}}</option>'
                f"{{% endfor %}}</select>"
            )
    elif wtype == "textarea" and ctrl.get("rich_text"):
        is_readonly_rt = bool(ctrl.get("locked") or not ctrl.get("enabled", True))
        if is_readonly_rt:
            parts.append(
                f'<textarea id="field-{attr}" name="{attr}" style="display:none;">'
                f'{{{{ record.get("{attr}", "") if record.get("{attr}") is not none else "" }}}}</textarea>'
                f'<div class="mig-canvas-item mig-acc-richtext" style="{c_style}resize:none;overflow:auto;background:#ffffff;border:none;">'
                f'{{{{ record.get("{attr}", "") | safe }}}}</div>'
            )
        else:
            parts.append(
                f'{{% if can_edit %}}'
                f'<textarea id="field-{attr}" name="{attr}"{req_attr} style="display:none;">'
                f'{{{{ record.get("{attr}", "") if record.get("{attr}") is not none else "" }}}}</textarea>'
                f'<div class="mig-canvas-item mig-canvas-input mig-acc-richtext{err_cls}" contenteditable="true" '
                f'data-mig-richtext-for="field-{attr}" '
                f'oninput="var t=document.getElementById(\'field-{attr}\');if(t)t.value=this.innerHTML;" '
                f'style="{c_style}resize:none;overflow:auto;background:#ffffff;"{err_tip}>'
                f'{{{{ record.get("{attr}", "") | safe }}}}</div>'
                f'{{% else %}}'
                f'<textarea id="field-{attr}" name="{attr}" style="display:none;">'
                f'{{{{ record.get("{attr}", "") if record.get("{attr}") is not none else "" }}}}</textarea>'
                f'<div class="mig-canvas-item mig-acc-richtext" style="{c_style}resize:none;overflow:auto;background:#ffffff;border:none;">'
                f'{{{{ record.get("{attr}", "") | safe }}}}</div>'
                f'{{% endif %}}'
            )
    elif wtype == "textarea":
        parts.append(
            f'<textarea id="field-{attr}" name="{attr}"{req_attr} class="mig-canvas-item mig-canvas-input{err_cls}" style="{c_style}resize:none;"{err_tip}>'
            f'{{{{ record.get("{attr}", "") if record.get("{attr}") is not none else "" }}}}</textarea>'
        )
    elif wtype == "date":
        parts.append(
            f'<input id="field-{attr}" type="date" name="{attr}"{req_attr} class="mig-canvas-item mig-canvas-input{err_cls}" style="{c_style}"{err_tip} '
            f'value="{{{{ (record.get("{attr}")|string)[:10] if record.get("{attr}") else "" }}}}">'
        )
    else:
        itype = "number" if wtype == "number" else "text"
        step_attr = ' step="any"' if itype == "number" else ""
        parts.append(
            f'<input id="field-{attr}" type="{itype}" name="{attr}"{step_attr}{req_attr} class="mig-canvas-item mig-canvas-input{err_cls}" style="{c_style}"{err_tip} '
            f'value="{{{{ record.get("{attr}", "") if record.get("{attr}") is not none else "" }}}}">'
        )
    return "\n    ".join(parts)


def _build_form_datasheet_columns(
    tbl: dict[str, Any],
    form_obj: dict[str, Any] | None,
    *,
    has_open_target: bool = False,
) -> list[dict[str, Any]]:
    """Build Tabulator columns honoring Access form ColumnOrder, ColumnHidden, ColumnWidth, Open link, and TotalsRow (FIND-050)."""
    base_cols = _build_tabulator_columns(tbl, editable=False)
    if not form_obj:
        return base_cols
    detail_ctrls = [c for c in (form_obj.get("controls") or []) if c.get("section") == "Detail"]
    has_ds_meta = any(
        c.get("column_order") is not None
        or c.get("column_hidden")
        or c.get("is_open_link")
        or c.get("aggregate_type")
        for c in detail_ctrls
    )
    if not detail_ctrls or not has_ds_meta:
        return base_cols

    col_by_field = {c["field"]: dict(c) for c in base_cols}
    ordered_ctrls = sorted(
        enumerate(detail_ctrls),
        key=lambda item: (
            0 if item[1].get("column_order") is not None else 1,
            int(item[1]["column_order"]) if item[1].get("column_order") is not None else 9999,
            item[0],
        ),
    )
    totals_row = bool(form_obj.get("totals_row", False))
    out: list[dict[str, Any]] = []
    seen_fields: set[str] = set()
    for _idx, ctrl in ordered_ctrls:
        if ctrl.get("is_open_link") and has_open_target:
            out.append(
                {
                    "title": "Open",
                    "field": "__mig_open",
                    "width": 66,
                    "minWidth": 60,
                    "hozAlign": "center",
                    "headerSort": False,
                    "headerFilter": False,
                    "formatter": "migOpenLink",
                    "cssClass": "mig-open-link-col",
                }
            )
            continue
        attr = ctrl.get("attr_name")
        if not attr or attr not in col_by_field or attr in seen_fields:
            continue
        seen_fields.add(attr)
        cdef = dict(col_by_field[attr])
        if ctrl.get("column_hidden"):
            cdef["visible"] = False
        else:
            cdef.pop("visible", None)
        if ctrl.get("column_width_px"):
            cdef["width"] = max(int(cdef.get("minWidth") or 85), int(ctrl["column_width_px"]))
            if cdef.get("formatter") == "money":
                cdef["width"] = max(cdef["width"], 138)
        if totals_row and ctrl.get("aggregate_type"):
            cdef["bottomCalc"] = ctrl["aggregate_type"]
            if cdef.get("formatter") == "money" and ctrl["aggregate_type"] in ("sum", "avg", "min", "max"):
                cdef["bottomCalcFormatter"] = "money"
                cdef["bottomCalcFormatterParams"] = dict(cdef.get("formatterParams") or {})
        out.append(cdef)

    # Keep remaining table columns hidden so Show/Hide Fields can still reveal them and filters keep access to rowData
    for c in base_cols:
        if c["field"] not in seen_fields:
            extra = dict(c)
            extra["visible"] = False
            out.append(extra)
    return out


def _generate_datasheet_section(
    *,
    prefix: str,
    fslug: str,
    tslug: str,
    tbl: dict[str, Any],
    height_expr: str,
    form_obj: dict[str, Any] | None = None,
    click_opens_form: bool = False,
    dblclick_opens_form: bool = False,
    click_target_form_slug: str | None = None,
    show_nav_bar: bool = False,
    nav_caption: str = "Record",
    can_add_url: str = "",
    has_show_retired: bool = False,
) -> str:
    cols_json = json.dumps(
        _build_form_datasheet_columns(
            tbl,
            form_obj,
            has_open_target=bool(click_opens_form and (click_target_form_slug or fslug)),
        ),
        indent=2,
    )
    pk_attr = tbl["pk_columns"][0].lower()
    grid_id = f"grid-form-{fslug}"
    nav_id = f"nav-form-{fslug}"
    api_url = f"{prefix}/api/tables/{tslug}"
    row_click_js = ""
    if click_opens_form or dblclick_opens_form:
        target_slug = click_target_form_slug or fslug
        ev_name = "rowClick" if click_opens_form else "rowDblClick"
        row_click_js = f"""
  grid.on({json.dumps(ev_name)}, function (e, row) {{
    if (e && e.target && e.target.closest && e.target.closest(".mig-row-sel-col, .tabulator-row-selection-checkbox")) {{
      return;
    }}
    const pk = row.getData()[{json.dumps(pk_attr)}];
    if (pk !== undefined && pk !== null) {{
      const url = {json.dumps(f"{prefix}/forms/{target_slug}/")} + encodeURIComponent(pk);
      if (window.MigShell && window.MigShell.openDocTab) {{
        window.MigShell.openDocTab({{url: url, key: {json.dumps(f"forms:{target_slug}")}, kind: "forms", forceReload: true}});
      }} else if (window.htmx) {{
        window.htmx.ajax("GET", url, {{target: "#mig-workspace", swap: "innerHTML"}});
        window.history.pushState({{}}, "", url);
      }} else {{
        window.location.href = url;
      }}
    }}
  }});"""

    retired_filter_js = ""
    if has_show_retired:
        retired_filter_js = """
      const hostEl = document.getElementById(gridId);
      const scopeEl = (hostEl && hostEl.closest && hostEl.closest(".mig-doc-pane")) || document.getElementById("mig-workspace") || document;
      const retiredCb = scopeEl.querySelector('[data-acc-header-role="show_retired"]');
      if (retiredCb && !retiredCb.checked && resp && Array.isArray(resp.data)) {
        const now = new Date();
        const beforeLen = resp.data.length;
        resp.data = resp.data.filter(function (row) {
          const rd = row && row.retired_date;
          if (!rd) return true;
          const d = new Date(rd);
          return isNaN(d.getTime()) || d > now;
        });
        if (resp.data.length !== beforeLen && typeof resp.total === "number") {
          resp.total = Math.max(resp.data.length, resp.total - (beforeLen - resp.data.length));
        }
      }"""

    nav_bar_html = ""
    nav_attach_js = ""
    if show_nav_bar:
        nav_bar_html = f"""
  {{{{ record_navigation_bar(
    mode="grid",
    caption={json.dumps(nav_caption)},
    nav_id={json.dumps(nav_id)},
    can_add=can_edit,
    new_url={json.dumps(can_add_url)},
    grid_selector={json.dumps(f"#{grid_id}")},
    api_url={json.dumps(api_url)},
  ) }}}}"""
        nav_attach_js = f"""
  if (window.MigShell && window.MigShell.attachGridRecordNav) {{
    window.MigShell.attachGridRecordNav(grid, {json.dumps(f"#{nav_id}")}, {{apiUrl: apiUrl, pageSize: 100}});
  }}"""

    return f"""<div class="mig-grid-access-nav">
  <div id="{grid_id}" class="tabulator"></div>{nav_bar_html}
</div>
<script>
(function () {{
  const gridId = {json.dumps(grid_id)};
  const apiUrl = {json.dumps(api_url)};
  const columns = {cols_json};
  const lookupOpts = {{{{ lookup_options | default({{}}) | tojson }}}};
  Object.keys(lookupOpts || {{}}).forEach(function (attr) {{
    const map = {{}};
    (lookupOpts[attr] || []).forEach(function (pair) {{
      if (Array.isArray(pair) && pair.length >= 2) map[String(pair[0])] = String(pair[1]);
    }});
    columns.forEach(function (c) {{
      if (c && c.field === attr && Object.keys(map).length > 0) {{
        delete c.hozAlign;
        delete c.cssClass;
        c.formatter = function (cell) {{
          const v = cell.getValue();
          if (v === null || v === undefined || v === "") return "";
          return map[String(v)] || String(v);
        }};
      }}
    }});
  }});
  const filterField = {{{{ filter_field | default('') | tojson }}}};
  const filterValue = {{{{ filter_value | default('') | tojson }}}};
  const initFilters = (filterField && filterValue !== "") ? [{{field: filterField, type: "=", value: filterValue}}] : [];

  let grid = null;
  const gridOpts = {{
    ajaxURL: apiUrl,
    ajaxResponse: function (_url, _params, resp) {{{retired_filter_js}
      if (grid && grid._migRecordNavUpdateMeta) grid._migRecordNavUpdateMeta(resp);
      return resp;
    }},
    layout: "fitDataFill",
    resizableColumns: true,
    headerTooltip: true,
    height: {json.dumps(height_expr)},
    pagination: true,
    paginationMode: "remote",
    paginationSize: 100,
    filterMode: "remote",
    sortMode: "remote",
    initialFilter: initFilters,
    headerFilterLiveFilterDelay: 250,
    columns: columns,
  }};
  grid = (window.MigShell && window.MigShell.mountTabulator)
    ? window.MigShell.mountTabulator("#{grid_id}", gridOpts)
    : new Tabulator("#{grid_id}", gridOpts);{nav_attach_js}{row_click_js}
}})();
</script>"""


def generate_form_template(ir: dict[str, Any], form_obj: dict[str, Any]) -> str:
    prefix = ir["app"]["mount_prefix"]
    fslug = form_obj["slug"]
    tslug = form_obj.get("resolved_table_slug")
    tbl = next((t for t in ir["tables"] if t["slug"] == tslug), None) if tslug else None
    layout_mode = form_obj.get("layout_mode", "grid")
    default_view = int(form_obj.get("default_view", 0))
    split_orient = int(form_obj.get("split_form_orientation", 1))
    tabs: list[str] = form_obj.get("tabs", [])

    vis_controls = [c for c in form_obj.get("controls", []) if c.get("visible", True)]
    vis_header_controls = [c for c in form_obj.get("header_controls", []) if c.get("visible", True)]
    vis_labels = [lb for lb in form_obj.get("labels", []) if lb.get("visible", True)]
    vis_shapes = [sh for sh in form_obj.get("shapes", []) if sh.get("visible", True)]
    vis_images = [im for im in form_obj.get("images", []) if im.get("visible", True)]
    vis_subforms = [sf for sf in form_obj.get("subforms", []) if sf.get("visible", True)]
    vis_buttons = [b for b in form_obj.get("buttons", []) if b.get("visible", True)]

    if not vis_controls and not vis_labels and not vis_subforms and tbl:
        for idx, c in enumerate(col for col in tbl["columns"] if not col["is_identity"]):
            col_slot = idx % 2
            row_slot = (idx // 2) + 1
            vis_controls.append(
                {
                    "control_type": "ComboBox" if c["value_list"] else "TextBox",
                    "widget_type": "checkbox"
                    if c["boolean_neg1_to_1"]
                    else ("select" if c["value_list"] else ("date" if c["py_type"] == "datetime" else ("number" if c["py_type"] in ("int", "Decimal", "float") else "text"))),
                    "textarea_rows": 1,
                    "attr_name": c["attr_name"],
                    "caption": c["label"],
                    "section": "Detail",
                    "tab_name": None,
                    "detail_band": "body",
                    "visible": True,
                    "py_type": c["py_type"],
                    "nullable": c["nullable"],
                    "boolean_neg1_to_1": c["boolean_neg1_to_1"],
                    "value_list": c["value_list"],
                    "lookup_source": None,
                    "option_buttons": [],
                    "left_px": 20 + col_slot * 340,
                    "top_px": 20 + (row_slot - 1) * 44,
                    "width_px": 280,
                    "height_px": 28,
                    "label_geom": None,
                    "grid_col_start": 1 + col_slot * 6,
                    "grid_col_end": 7 + col_slot * 6,
                    "grid_row_start": row_slot,
                    "grid_row_end": row_slot + 1,
                }
            )

    # FIND-036 / FIND-038: Never inject synthetic "Table Grid" links or synthetic form headers/footers.
    back_link = ""
    close_target_form_slug: str | None = form_obj.get("close_target_form_slug")
    show_record_nav = bool(form_obj.get("navigation_buttons", True))
    allow_additions = bool(form_obj.get("allow_additions", True))
    detail_pane_hidden = bool(form_obj.get("detail_pane_hidden", False))
    detail_form_slug = form_obj.get("detail_form_slug")
    fw_px = int(form_obj.get("form_width_px") or 800)
    secs = form_obj.get("sections") or {}
    view_badge = {0: "Single Form", 1: "Continuous Form", 2: "Datasheet Form", 5: "Split Form"}.get(default_view, "Bound Form")

    def _render_canvas_items_in_box(
        *,
        s_shapes: list[dict[str, Any]],
        s_images: list[dict[str, Any]],
        s_labels: list[dict[str, Any]],
        s_hdr_ctrls: list[dict[str, Any]],
        s_ctrls: list[dict[str, Any]],
        s_btns: list[dict[str, Any]],
        s_sfs: list[dict[str, Any]],
        offset_x: int = 0,
        offset_y: int = 0,
        stretch_container: bool = False,
        grid_selector: str | None = None,
        api_url: str | None = None,
        save_close_form_id: str | None = None,
    ) -> list[str]:
        out: list[str] = []
        # 1. Shapes (Rectangles & Lines)
        for sh in s_shapes:
            sh_w = int(sh.get("width_px", 0))
            sh_h = int(sh.get("height_px", 0))
            bw = int(sh.get("border_width", 0))
            bcol = sh.get("border_color") or "#d4d4d8"
            bg = sh.get("back_color")
            if sh_h == 0 or (sh.get("shape_type") == "Line" and sh_h <= 2):
                pos = _pos_style(sh, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=max(1, bw))
                out.append(f'<div class="mig-acc-shape" style="{pos}border-top:{max(1, bw)}px solid {bcol};"></div>')
            elif sh_w == 0 or (sh.get("shape_type") == "Line" and sh_w <= 2):
                pos = _pos_style(
                    {**sh, "width_px": max(1, bw)},
                    fw_px,
                    offset_x=offset_x,
                    offset_y=offset_y,
                    stretch_container=stretch_container,
                    min_h=1,
                )
                out.append(f'<div class="mig-acc-shape" style="{pos}border-left:{max(1, bw)}px solid {bcol};"></div>')
            else:
                pos = _pos_style(sh, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=1)
                bg_css = f"background-color:{bg};" if bg else ""
                bd_css = f"border:{bw}px solid {bcol};" if bw > 0 and sh.get("border_color") else ""
                if bg_css or bd_css:
                    out.append(f'<div class="mig-acc-shape" style="{pos}{bg_css}{bd_css}"></div>')

        # 2. Embedded Images (decoded PNG/BMP data URIs)
        for im in s_images:
            pos = _pos_style(im, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container)
            fit = "fill" if int(im.get("size_mode", 3)) == 1 else "contain"
            out.append(
                f'<img class="mig-acc-image" src="{im["data_uri"]}" alt="" '
                f'style="{pos}object-fit:{fit};">'
            )

        # 3. Standalone Labels (including Auto_Title0)
        for lb in s_labels:
            pos = _pos_style(lb, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=18)
            fsize = _access_pt_to_px(lb.get("font_size"), 10)
            fw = int(lb.get("font_weight") or 400)
            ff_css = _access_font_css(lb.get("font_name"))
            fg_css = f"color:{lb['fore_color']};" if lb.get("fore_color") else ""
            bg_css = f"background-color:{lb['back_color']};" if lb.get("back_color") else ""
            ta = {1: "left", 2: "center", 3: "right"}.get(int(lb.get("text_align") or 1), "left")
            under = "text-decoration:underline;" if lb.get("font_underline") else ""
            lb_name = str(lb.get("name") or "")
            lb_caption_html = html_lib.escape(str(lb["caption"]))
            _dyn_labels = form_obj.get("dynamic_labels") or {}
            if lb_name in _dyn_labels:
                lb_caption_html = str(_dyn_labels[lb_name])
            _ctrl_styles = form_obj.get("control_styles") or {}
            _extra_lbl_css = str(_ctrl_styles.get(lb_name) or "")
            out.append(
                f'<div class="mig-canvas-item mig-canvas-label" '
                f'style="{pos}{ff_css}font-size:{fsize}px;font-weight:{fw};{fg_css}{bg_css}text-align:{ta};{under}{_extra_lbl_css}">'
                f'{lb_caption_html}</div>'
            )

        # 4. Unbound FormHeader Controls (Search Box, Show Retired, Go To Contact)
        for hc in s_hdr_ctrls:
            role = hc.get("role", "unbound")
            lg = hc.get("label_geom")
            hc_id = f"hdr-{fslug}-{_safe_dom_id(str(hc.get('name') or role))}"
            if hc.get("control_type") == "OptionGroup" and hc.get("option_buttons"):
                gpos = _pos_style(hc, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=24)
                gbg = hc.get("back_color") or "#454142"
                gfg = hc.get("fore_color") or "#ffffff"
                opts_html = []
                for idx_o, opt in enumerate(hc.get("option_buttons") or []):
                    oval = html_lib.escape(str(opt.get("value") or idx_o + 1))
                    olbl = html_lib.escape(str(opt.get("label") or oval))
                    checked = " checked" if idx_o == 0 else ""
                    opts_html.append(
                        f'<label class="mig-filter-opt" style="color:{gfg} !important;font-size:13px;display:inline-flex;align-items:center;gap:4px;">'
                        f'<input type="radio" name="filter_grp_{fslug}" value="{oval}"{checked}> {olbl}</label>'
                    )
                out.append(
                    f'<div class="mig-filter-group mig-canvas-item" data-mig-filter-group="{fslug}" '
                    f'style="{gpos}display:flex;align-items:center;gap:14px;background:{gbg};color:{gfg};padding:0 8px;font-size:12px;">'
                    f'<span class="mig-filter-label">{html_lib.escape(str(hc.get("caption") or "Filter by:"))}</span>'
                    + "".join(opts_html)
                    + "</div>"
                )
                continue
            if lg:
                lg_pos = _pos_style(lg, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=18)
                lg_font = _access_font_css(lg.get("font_name"))
                lg_size = _access_pt_to_px(lg.get("font_size"), 10)
                lg_fg = f"color:{lg['fore_color']};" if lg.get("fore_color") else ""
                out.append(
                    f'<label for="{hc_id}" class="mig-acc-field-label" '
                    f'style="{lg_pos}{lg_font}font-size:{lg_size}px;{lg_fg}">'
                    f'{html_lib.escape(str(hc.get("caption") or ""))}</label>'
                )
            if role == "search_box" and grid_selector and api_url:
                pos = _pos_style(hc, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=20)
                ph = html_lib.escape(str(hc.get("placeholder") or "Search"))
                tip = html_lib.escape(str(hc.get("tooltip") or "Search the list"))
                fg = f"color:{hc['fore_color']} !important;" if hc.get("fore_color") else ""
                tr_cls = " is-transparent" if int(hc.get("back_style", 1)) == 0 else ""
                out.append(
                    f'<input id="{hc_id}" type="text" autocomplete="off" data-acc-header-role="search_box" '
                    f'class="mig-canvas-item mig-canvas-input{tr_cls}" style="{pos}{fg}" '
                    f'placeholder="{ph}" title="{tip}" '
                    f"oninput='clearTimeout(this._t);var el=this;this._t=setTimeout(function(){{window.MigShell&&window.MigShell.applyListHeaderControls({json.dumps(grid_selector)},{json.dumps(api_url)});}},250);' "
                    f"onkeydown='if(event.key===\"Enter\"){{event.preventDefault();window.MigShell&&window.MigShell.applyListHeaderControls({json.dumps(grid_selector)},{json.dumps(api_url)});}}'>"
                )
            elif role == "show_retired" and grid_selector and api_url:
                cb_l = max(0, int(hc.get("left_px", 0)) - offset_x)
                cb_t = max(0, int(hc.get("top_px", 0)) - offset_y)
                tip = html_lib.escape(str(hc.get("tooltip") or "Show or hide retired records"))
                out.append(
                    f'<input id="{hc_id}" type="checkbox" data-acc-header-role="show_retired" '
                    f'class="mig-acc-checkbox" style="left:{cb_l}px;top:{cb_t}px;" title="{tip}" '
                    f"onchange='window.MigShell&&window.MigShell.applyListHeaderControls({json.dumps(grid_selector)},{json.dumps(api_url)})'>"
                )
            elif role == "go_to_record":
                pos = _pos_style(hc, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=22)
                out.append(
                    f'<select id="{hc_id}" aria-label="Go to record" class="mig-canvas-item mig-canvas-input" style="{pos}" '
                    f"onchange=\"if(this.value){{var u='{prefix}/forms/{fslug}/'+encodeURIComponent(this.value);if(window.MigShell&&window.MigShell.navigateActiveDocTab){{window.MigShell.navigateActiveDocTab(u);}}else{{window.location.href=u;}}}}\">"
                    f'<option value="">Go to...</option>'
                    f'{{% for pk_v, lbl_v in record_nav.options %}}'
                    f'<option value="{{{{ pk_v }}}}" {{% if rec_pk|string == pk_v|string %}}selected{{% endif %}}>{{{{ lbl_v }}}}</option>'
                    f'{{% endfor %}}</select>'
                )

        # 5. Bound Controls
        for c in s_ctrls:
            out.append(
                _render_canvas_control(
                    c,
                    fw_px=fw_px,
                    offset_x=offset_x,
                    offset_y=offset_y,
                    stretch_container=stretch_container,
                )
            )

        # 6. Embedded Subforms
        for sf in s_sfs:
            spos = _pos_style(sf, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container)
            sf_slug = sf["source_slug"]
            master_attr = sf.get("master_attr") or "id"
            child_fk = sf.get("child_fk_attr") or ""
            if child_fk:
                hx_url = f'{prefix}/forms/{sf_slug}?embedded=1&filter_field={child_fk}&filter_value={{{{ record.get("{master_attr}", "") }}}}'
                out.append(
                    f'<div class="mig-acc-subform" style="{spos}">'
                    f'{{% if record.get("{master_attr}") is not none %}}'
                    f'<div hx-get="{hx_url}" hx-target="this" hx-trigger="load" hx-swap="innerHTML"></div>'
                    f'{{% else %}}<div class="mig-doc-loading">Save or select a record to view {html_lib.escape(str(sf["source_object"]))}.</div>{{% endif %}}</div>'
                )
            else:
                out.append(
                    f'<div id="subform-host-{fslug}" class="mig-acc-subform" style="{spos}" '
                    f'hx-get="{prefix}/forms/{sf_slug}?embedded=1" hx-target="this" hx-trigger="load" hx-swap="innerHTML"></div>'
                )

        # 7. CommandButtons (detecting icon overlap on left edge for transparent Access buttons)
        for b in s_btns:
            bpos = _pos_style(b, fw_px, offset_x=offset_x, offset_y=offset_y, stretch_container=stretch_container, min_h=24)
            overlap_px = 0
            if b.get("caption") and int(b.get("back_style", 1)) == 0:
                bl, bt, bw_px = int(b.get("left_px", 0)), int(b.get("top_px", 0)), int(b.get("width_px", 0))
                for im in s_images:
                    il, it_, iw = int(im.get("left_px", 0)), int(im.get("top_px", 0)), int(im.get("width_px", 0))
                    if abs(it_ - bt) <= 10 and (bl - 6) <= il <= (bl + 12) and iw < (bw_px - 10):
                        overlap_px = max(overlap_px, (il - bl) + iw)
            out.append(
                _render_form_button(
                    b,
                    prefix=prefix,
                    fslug=fslug,
                    tslug=tslug,
                    close_target_form_slug=close_target_form_slug,
                    extra_cls="mig-canvas-item",
                    style_attr=bpos,
                    canvas_mode=True,
                    grid_selector=grid_selector,
                    api_url=api_url,
                    overlap_icon_px=overlap_px,
                    save_close_form_id=save_close_form_id,
                )
            )
        return out

    def _canvas_sec_html(
        sec_key: str,
        *,
        stretch_container: bool = False,
        grid_selector: str | None = None,
        api_url: str | None = None,
        save_close_form_id: str | None = None,
    ) -> str:
        smeta = secs.get(sec_key) or {}
        if not smeta.get("visible", True):
            return ""
        sec_h = int(smeta.get("height_px") or 0)
        s_shapes = [sh for sh in vis_shapes if sh["section"] == sec_key and sh.get("tab_name") is None]
        s_images = [im for im in vis_images if im["section"] == sec_key and im.get("tab_name") is None]
        s_labels = [lb for lb in vis_labels if lb["section"] == sec_key and lb.get("tab_name") is None]
        s_hdr_ctrls = [hc for hc in vis_header_controls if hc["section"] == sec_key]
        s_ctrls = [c for c in vis_controls if c["section"] == sec_key and c.get("tab_name") is None]
        s_btns = [b for b in vis_buttons if b["section"] == sec_key and b.get("tab_name") is None]
        s_sfs = [sf for sf in vis_subforms if sf["section"] == sec_key and sf.get("tab_name") is None]
        has_tabs = sec_key == "Detail" and bool(tabs)
        if not (s_shapes or s_images or s_labels or s_hdr_ctrls or s_ctrls or s_btns or s_sfs or has_tabs):
            return ""
        sec_h = max(sec_h, 24)
        items_out = _render_canvas_items_in_box(
            s_shapes=s_shapes,
            s_images=s_images,
            s_labels=s_labels,
            s_hdr_ctrls=s_hdr_ctrls,
            s_ctrls=s_ctrls,
            s_btns=s_btns,
            s_sfs=s_sfs,
            stretch_container=stretch_container,
            grid_selector=grid_selector,
            api_url=api_url,
            save_close_form_id=save_close_form_id,
        )
        if has_tabs:
            tctl = form_obj.get("tab_ctl") or {
                "left_px": 16,
                "top_px": 48,
                "width_px": fw_px - 32,
                "height_px": max(320, sec_h - 60),
            }
            tx, ty = int(tctl.get("left_px", 0)), int(tctl.get("top_px", 0))
            tw, th = int(tctl.get("width_px", fw_px - 32)), int(tctl.get("height_px", 360))
            tab_btns = "".join(
                f'<button type="button" class="mig-acc-tab-btn{" is-active" if i == 0 else ""}" '
                f'role="tab" aria-selected="{"true" if i == 0 else "false"}" '
                f'data-mig-tab-target="tab-{fslug}-{i}" onclick="window.MigShell && window.MigShell.activateTab(this)">'
                f"{html_lib.escape(t)}</button>"
                for i, t in enumerate(tabs)
            )
            tab_panels: list[str] = []
            for i, tname in enumerate(tabs):
                p_items = _render_canvas_items_in_box(
                    s_shapes=[sh for sh in vis_shapes if sh.get("tab_name") == tname],
                    s_images=[im for im in vis_images if im.get("tab_name") == tname],
                    s_labels=[lb for lb in vis_labels if lb.get("tab_name") == tname],
                    s_hdr_ctrls=[],
                    s_ctrls=[c for c in vis_controls if c.get("tab_name") == tname],
                    s_btns=[b for b in vis_buttons if b.get("tab_name") == tname],
                    s_sfs=[sf for sf in vis_subforms if sf.get("tab_name") == tname],
                    offset_x=tx,
                    offset_y=ty + 30,
                    stretch_container=False,
                    grid_selector=grid_selector,
                    api_url=api_url,
                    save_close_form_id=save_close_form_id,
                )
                hidden_attr = "" if i == 0 else ' hidden style="display:none;"'
                tab_panels.append(
                    f'<div class="mig-acc-tab-body" role="tabpanel" data-mig-tab-panel="tab-{fslug}-{i}"{hidden_attr}>'
                    + "\n      ".join(p_items)
                    + "</div>"
                )
            tpos = f"left:{tx}px;top:{ty}px;width:{tw}px;height:{th}px;"
            items_out.append(
                f'<div class="mig-acc-tabctl" data-mig-tab-group style="{tpos}">'
                f'<div class="mig-acc-tabstrip" role="tablist">{tab_btns}</div>'
                f'{"".join(tab_panels)}</div>'
            )

        bg_css = f"background-color:{smeta['back_color']};" if smeta.get("back_color") else ""
        w_css = f"width:100%;min-width:{fw_px}px;" if stretch_container else f"width:{fw_px}px;"
        hdr_cls = " mig-canvas-section-header" if sec_key == "FormHeader" else ""
        return (
            f'<div class="mig-canvas-section{hdr_cls}" style="{w_css}height:{sec_h}px;{bg_css}">\n    '
            + "\n    ".join(items_out)
            + "\n  </div>"
        )

    # ---- Mode 1a: True MS Access Continuous Subform (short Detail band; keep Mode 2 for table-backed hidden-detail Split Forms) ----
    _ARITH_CALC_RE = re.compile(
        r"^=\s*\[?([A-Za-z_][A-Za-z0-9_ ]*)\]?\s*([*+\-/])\s*\[?([A-Za-z_][A-Za-z0-9_ ]*)\]?\s*$"
    )
    detail_ctrls_c = [
        c
        for c in vis_controls
        if c.get("section") == "Detail"
        and (
            c.get("attr_name")
            or (
                c.get("is_calculated")
                and _ARITH_CALC_RE.match(str(c.get("control_source") or "").strip())
            )
        )
    ]
    if (
        form_obj.get("is_continuous")
        and not (
            default_view == 5
            and detail_pane_hidden
            and tbl is not None
            and not form_obj.get("resolved_query_slug")
        )
        and detail_ctrls_c
        and (form_obj.get("resolved_query_slug") or tbl is not None)
    ):
        grid_id_c = f"grid-form-{fslug}"
        hdr_labels_c = [lb for lb in vis_labels if lb.get("section") == "FormHeader" and not lb.get("is_title")]
        col_defs_c: list[dict[str, Any]] = []
        title_overrides = form_obj.get("column_titles") or {}
        _col_by_attr_c = {c["attr_name"]: c for c in tbl["columns"]} if tbl else {}
        _ctrl_name_to_attr_c: dict[str, str] = {}
        for _c in detail_ctrls_c:
            if _c.get("attr_name") and _c.get("name"):
                _raw_cn = str(_c["name"]).strip()
                _snake_cn = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", _raw_cn).lower().replace(" ", "_")
                _ctrl_name_to_attr_c[_raw_cn.lower()] = str(_c["attr_name"])
                _ctrl_name_to_attr_c[_snake_cn] = str(_c["attr_name"])
        _ctrls_ordered = (
            detail_ctrls_c
            if form_obj.get("detail_pane_hidden")
            else sorted(detail_ctrls_c, key=lambda c: int(c.get("left_px") or 0))
        )
        for ctrl in _ctrls_ordered:
            _calc_match = (
                _ARITH_CALC_RE.match(str(ctrl.get("control_source") or "").strip())
                if (not ctrl.get("attr_name") and ctrl.get("is_calculated"))
                else None
            )
            if _calc_match:
                _cname_base = _calc_attr_name(str(ctrl.get("name") or "")) or "calc_col"
                attr = f"__calc_{_cname_base}"
            else:
                attr = str(ctrl["attr_name"])
            if ctrl.get("column_hidden") and form_obj.get("detail_pane_hidden"):
                is_hidden_col = True
            else:
                is_hidden_col = False
            title = title_overrides.get(attr) if not form_obj.get("detail_pane_hidden") else None
            if not title and form_obj.get("detail_pane_hidden"):
                title = str(ctrl.get("caption") or attr)
            if not title:
                best_lb = None
                best_dx = 9999
                for lb in hdr_labels_c:
                    dx = abs(int(lb.get("left_px") or 0) - int(ctrl.get("left_px") or 0))
                    if dx < best_dx:
                        best_dx = dx
                        best_lb = lb
                if best_lb is not None and best_dx <= 120:
                    title = str(best_lb.get("caption") or attr)
                else:
                    title = str(ctrl.get("caption") or attr)
            w_px = int(ctrl.get("column_width_px") or ctrl.get("width_px") or 100)
            w_px = max(64, w_px)
            _cmeta = _col_by_attr_c.get(attr)
            _cfmt = str(ctrl.get("format") or "").lower()
            is_money = (
                (_cmeta is not None and _cmeta.get("access_type") == "Currency")
                or ("currency" in _cfmt)
                or ("$" in _cfmt)
                or (
                    _calc_match is not None
                    and any(k in title.lower() or k in attr.lower() for k in ("price", "total", "amount", "cost"))
                )
            )
            is_date = (
                (_cmeta is not None and _cmeta.get("py_type") in ("date", "datetime"))
                or ("date" in _cfmt)
                or attr.endswith(("_date", "_on"))
            )
            is_bool = bool(
                (_cmeta is not None and _cmeta.get("boolean_neg1_to_1"))
                or ctrl.get("boolean_neg1_to_1")
                or ctrl.get("control_type") == "CheckBox"
            )
            is_rich = bool(ctrl.get("rich_text") or (_cmeta is not None and _cmeta.get("is_free_text")))
            cdef: dict[str, Any] = {
                "title": title,
                "field": attr,
                "width": w_px,
                "minWidth": max(48, min(w_px, 120)),
                "headerTooltip": True,
                "migFormat": "bool" if is_bool else ("money" if is_money else ("date" if is_date else ("richtext" if is_rich else ""))),
            }
            if _calc_match:
                _lhs_raw = _calc_match.group(1).strip()
                _rhs_raw = _calc_match.group(3).strip()
                _lhs_snake = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", _lhs_raw).lower().replace(" ", "_")
                _rhs_snake = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", _rhs_raw).lower().replace(" ", "_")
                _lhs_attr = _ctrl_name_to_attr_c.get(_lhs_raw.lower()) or _ctrl_name_to_attr_c.get(_lhs_snake) or _lhs_snake
                _rhs_attr = _ctrl_name_to_attr_c.get(_rhs_raw.lower()) or _ctrl_name_to_attr_c.get(_rhs_snake) or _rhs_snake
                cdef["migCalc"] = {"left": _lhs_attr, "op": _calc_match.group(2), "right": _rhs_attr}
                cdef["hozAlign"] = "right"
            else:
                cdef["editor"] = "input"
            if is_bool:
                cdef["hozAlign"] = "center"
                cdef["headerHozAlign"] = "center"
            if is_hidden_col:
                cdef["visible"] = False
            col_defs_c.append(cdef)
        _grid_sel_c = f"#grid-form-{fslug}"
        _api_u_c = f"{prefix}/api/tables/{tslug}" if tslug else ""
        hdr_canvas_c = _canvas_sec_html(
            "FormHeader", stretch_container=True, grid_selector=_grid_sel_c, api_url=_api_u_c
        )
        footer_canvas_c = _canvas_sec_html("FormFooter", stretch_container=True)
        cols_json_c = json.dumps(col_defs_c, indent=2)
        is_split_ds = bool(form_obj.get("detail_pane_hidden"))
        grid_height_c = (
            str(form_obj.get("grid_height"))
            if form_obj.get("grid_height")
            else ("calc(100vh - 310px)" if is_split_ds else "340px")
        )
        if form_obj.get("show_grid_header") is not None:
            _tabulator_header_visible = bool(form_obj["show_grid_header"])
        elif is_split_ds:
            _tabulator_header_visible = True
        else:
            _aligned_hdr_labels = sum(
                1
                for lb in hdr_labels_c
                if any(
                    abs(int(lb.get("left_px") or 0) - int(c.get("left_px") or 0)) <= 60
                    for c in _ctrls_ordered
                )
            )
            _tabulator_header_visible = _aligned_hdr_labels < 2
        _detail_form_c = str(form_obj.get("detail_form_slug") or "")
        _detail_pk_c = (
            str(form_obj.get("detail_pk_attr") or "")
            or (tbl["pk_columns"][0].lower() if tbl else "")
            or next((str(c["attr_name"]) for c in _ctrls_ordered if str(c["attr_name"]).endswith("_id") or str(c["attr_name"]) == "id"), "")
        )
        _ogm_json_c = json.dumps(form_obj.get("option_group_modes"))
        _totals_row_html = (
            '<div class="mig-acc-totals-row" style="padding:4px 10px;font-weight:700;font-size:13px;background:#f3f4f6;border-top:1px solid #d1d5db;">'
            'Total <span data-mig-totals-count>&mdash;</span></div>'
            if bool(form_obj.get("totals_row"))
            else ""
        )
        _record_nav_html = ""
        if show_record_nav:
            _record_nav_html = f"""
  {{{{ record_navigation_bar(
    mode="grid",
    caption={json.dumps(str(form_obj.get('navigation_caption') or 'Record').rstrip(':'))},
    nav_id={json.dumps('nav-form-' + fslug)},
    grid_selector={json.dumps('#' + grid_id_c)},
    can_add=False,
  ) }}}}"""
        return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import alert_banner, record_navigation_bar %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ form_meta.label }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
{{% if not embedded %}}<span class="mig-page-title" hidden>{{{{ form_meta.label }}}}</span>{{% endif %}}
<div id="mig-form-action-banner-{fslug}" class="mig-action-banner"></div>
{{% if banner %}}{{{{ alert_banner(banner[0], banner[1], banner[2]) }}}}{{% endif %}}
<div class="mig-canvas-scroll">
  <div class="mig-acc-form-frame is-full-width" style="min-width:{fw_px}px;">
    {hdr_canvas_c}
    <div class="mig-continuous-grid" style="background:#ffffff;">
      <div id="{grid_id_c}" class="tabulator"></div>
    </div>
    {_totals_row_html}
    {footer_canvas_c}
    {_record_nav_html}
  </div>
</div>
<script>
(function () {{
  const gridId = {json.dumps(grid_id_c)};
  const navId = {json.dumps('nav-form-' + fslug)};
  const isEmbeddedView = {{{{ 'true' if embedded else 'false' }}}};
  const baseGridHeight = {json.dumps(grid_height_c)};
  function resolveGridHeight() {{
    if (!isEmbeddedView) return baseGridHeight;
    const host = document.getElementById(gridId);
    const sub = host ? host.closest(".mig-acc-subform") : null;
    if (!sub) return baseGridHeight;
    const frame = sub.querySelector(".mig-acc-form-frame") || sub;
    const header = frame.querySelector(".mig-canvas-section-header");
    const sections = frame.querySelectorAll(".mig-canvas-section");
    const footer = sections.length > 1 ? sections[sections.length - 1] : null;
    const nav = sub.querySelector("[data-mig-record-nav-bar]");
    const used = (header ? header.offsetHeight : 0) + (footer ? footer.offsetHeight : 0) + (nav ? nav.offsetHeight : 0);
    return Math.max(72, Math.max(0, sub.clientHeight - used - 4));
  }}
  const allRows = {{{{ form_grid_rows | default([]) | tojson }}}};
  const altRows = {{{{ form_grid_rows_alt | default({{}}) | tojson }}}};
  const columns = {cols_json_c};
  const filterField = {{{{ filter_field | default('') | tojson }}}};
  const filterValue = {{{{ filter_value | default('') | tojson }}}};
  const formExtra = {{{{ form_extra | default({{}}) | tojson }}}};
  const optionGroupModes = {_ogm_json_c};
  const detailFormSlug = {json.dumps(_detail_form_c)};
  const detailPkAttr = {json.dumps(_detail_pk_c)};
  const fmtMoney = function (v) {{
    if (v === null || v === undefined || v === "") return "";
    const n = Number(v);
    if (isNaN(n)) return String(v);
    return new Intl.NumberFormat("en-US", {{style: "currency", currency: "USD"}}).format(n);
  }};
  const fmtDate = function (v) {{
    if (!v) return "";
    const s = String(v).slice(0, 10);
    const parts = s.split("-");
    if (parts.length === 3) return parts[2] + "/" + parts[1] + "/" + parts[0];
    return String(v);
  }};
  columns.forEach(function (c) {{
    const mf = c.migFormat;
    delete c.migFormat;
    const mc = c.migCalc;
    delete c.migCalc;
    if (mc && mc.left && mc.right) {{
      c.mutator = function (_val, data) {{
        if (!data) return null;
        const lv = data[mc.left];
        const rv = data[mc.right];
        if ((lv === null || lv === undefined || lv === "") && (rv === null || rv === undefined || rv === "")) return null;
        const a = Number(lv || 0);
        const b = Number(rv || 0);
        if (isNaN(a) || isNaN(b)) return null;
        if (mc.op === "*") return a * b;
        if (mc.op === "+") return a + b;
        if (mc.op === "-") return a - b;
        if (mc.op === "/") return b !== 0 ? a / b : null;
        return null;
      }};
    }}
    if (mf === "bool") c.formatter = "tickCross";
    else if (mf === "money") c.formatter = function (cell) {{ return fmtMoney(cell.getValue()); }};
    else if (mf === "date") c.formatter = function (cell) {{ return fmtDate(cell.getValue()); }};
    else if (mf === "richtext") c.formatter = "migRichText";
  }});
  const lookupOpts = {{{{ lookup_options | default({{}}) | tojson }}}};
  Object.keys(lookupOpts || {{}}).forEach(function (attr) {{
    const map = {{}};
    (lookupOpts[attr] || []).forEach(function (pair) {{
      if (Array.isArray(pair) && pair.length >= 2) map[String(pair[0])] = String(pair[1]);
    }});
    columns.forEach(function (c) {{
      if (c && c.field === attr && Object.keys(map).length > 0) {{
        delete c.hozAlign;
        delete c.cssClass;
        c.formatter = function (cell) {{
          const v = cell.getValue();
          if (v === null || v === undefined || v === "") return "";
          return map[String(v)] || String(v);
        }};
        c.sorter = function (a, b) {{
          const la = map[String(a)] || String(a);
          const lb = map[String(b)] || String(b);
          return la.localeCompare(lb);
        }};
        c.editor = "list";
        c.editorParams = {{ values: map, autocomplete: true, listOnEmpty: true }};
      }}
    }});
  }});
  const baseColumns = columns.map(function (c) {{ return Object.assign({{}}, c); }});
  function selectedGroupValue() {{
    const grp = document.querySelector('[data-mig-filter-group="{fslug}"]');
    const sel = grp ? grp.querySelector('input[type=radio]:checked') : null;
    return sel ? sel.value : "1";
  }}
  function applyOptionFilterRule(rows, rule) {{
    if (!rule || !rule.field) return rows;
    const fld = rule.field;
    const op = String(rule.op || "==");
    const target = rule.extra_key !== undefined ? formExtra[rule.extra_key] : rule.value;
    if (op === "last_n_days") {{
      const days = Number(rule.days || 30);
      const cutoff = Date.now() - days * 24 * 60 * 60 * 1000;
      return rows.filter(function (r) {{
        const t = new Date(r[fld]).getTime();
        return !isNaN(t) && t >= cutoff;
      }});
    }}
    if (rule.extra_key !== undefined && (target === null || target === undefined || target === "")) {{
      return [];
    }}
    return rows.filter(function (r) {{
      const rv = r[fld];
      if (op === "==") return String(rv) === String(target);
      if (op === "!=") return String(rv) !== String(target);
      if (op === ">") return Number(rv) > Number(target);
      if (op === ">=") return Number(rv) >= Number(target);
      if (op === "<") return Number(rv) < Number(target);
      if (op === "<=") return Number(rv) <= Number(target);
      if (op === "in" && Array.isArray(target)) return target.map(String).indexOf(String(rv)) >= 0;
      return true;
    }});
  }}
  function filteredRows() {{
    const fv = selectedGroupValue();
    if (optionGroupModes && optionGroupModes.mode === "query") {{
      if (Array.isArray(altRows[fv])) return altRows[fv].slice();
      return allRows.slice();
    }}
    let rows = allRows.slice();
    if (filterField && filterValue !== "") {{
      rows = rows.filter(function (r) {{ return String(r[filterField]) === String(filterValue); }});
    }}
    if (optionGroupModes && optionGroupModes.mode === "filter" && optionGroupModes.options) {{
      const rule = optionGroupModes.options[fv];
      if (rule) rows = applyOptionFilterRule(rows, rule);
    }}
    return rows;
  }}
  let grid = null;
  function updateAggregates(rows) {{
    const scope = document.getElementById(gridId) ? (document.getElementById(gridId).closest(".mig-acc-form-frame") || document) : document;
    const tcEl = scope.querySelector("[data-mig-totals-count]");
    if (tcEl) tcEl.textContent = String(rows.length);
    scope.querySelectorAll("[data-mig-aggregate]").forEach(function (el) {{
      const kind = el.getAttribute("data-mig-aggregate");
      if (kind === "count") {{
        el.textContent = String(rows.length);
        return;
      }}
      if (kind === "sum") {{
        const expr = el.getAttribute("data-mig-sum-expr");
        const fld = el.getAttribute("data-mig-sum-field");
        let sum = 0;
        rows.forEach(function (r) {{
          let val = 0;
          if (expr) {{
            const fs = expr.split("*");
            val = Number(r[fs[0]] || 0) * Number(r[fs[1]] || 0);
          }} else if (fld) {{
            val = Number(r[fld] || 0);
          }}
          if (!isNaN(val)) sum += val;
        }});
        const money = expr || (fld && (fld.indexOf("total") >= 0 || fld.indexOf("price") >= 0));
        el.textContent = money ? fmtMoney(sum) : String(Math.round(sum * 100) / 100);
      }}
    }});
  }}
  function mountContinuous() {{
    const fv = selectedGroupValue();
    const rowsData = filteredRows();
    updateAggregates(rowsData);
    const activeColumns = baseColumns.map(function (c) {{ return Object.assign({{}}, c); }});
    const optCfg = optionGroupModes && optionGroupModes.options ? optionGroupModes.options[fv] : null;
    if (optCfg && optCfg.column_swaps) {{
      activeColumns.forEach(function (c) {{
        const swap = optCfg.column_swaps[c.field];
        if (swap) {{
          if (swap.field) c.field = swap.field;
          if (swap.title) c.title = swap.title;
        }}
      }});
    }}
    const opts = {{
      data: rowsData,
      layout: "fitDataFill",
      resizableColumns: true,
      headerTooltip: true,
      headerVisible: {json.dumps(_tabulator_header_visible)},
      height: resolveGridHeight(),
      placeholder: "No rows.",
      columns: activeColumns,
    }};
    grid = (window.MigShell && window.MigShell.mountTabulator)
      ? window.MigShell.mountTabulator("#" + gridId, opts)
      : new Tabulator("#" + gridId, opts);
    if (window.MigShell && window.MigShell.attachGridRecordNav) {{
      window.MigShell.attachGridRecordNav(grid, "#" + navId, {{apiUrl: "", pageSize: 100}});
      if (grid._migRecordNavUpdateMeta) {{
        grid._migRecordNavUpdateMeta({{data: rowsData, last_row: rowsData.length, last_page: 1}});
      }}
    }}
    const grp = document.querySelector('[data-mig-filter-group="{fslug}"]');
    if (grp && !grp.dataset.migBound) {{
      grp.dataset.migBound = "1";
      grp.querySelectorAll('input[type=radio]').forEach(function (rb) {{
        rb.addEventListener('change', mountContinuous);
      }});
    }}
    if (detailFormSlug && detailPkAttr) {{
      const _openDetailRow = function (e, row) {{
        if (e && e.target && e.target.closest && e.target.closest(".mig-row-sel-col, .tabulator-row-selection-checkbox")) {{
          return;
        }}
        const d = row.getData() || {{}};
        const pkVal = d[detailPkAttr];
        if (pkVal !== undefined && pkVal !== null && pkVal !== "") {{
          const url = {json.dumps(prefix)} + "/forms/" + encodeURIComponent(detailFormSlug) + "/" + encodeURIComponent(pkVal);
          if (window.MigShell && window.MigShell.openDocTab) window.MigShell.openDocTab({{url: url, key: "forms:" + detailFormSlug, kind: "forms", forceReload: true}});
          else window.location.href = url;
        }}
      }};
      grid.on("rowDblClick", _openDetailRow);
      grid.on("rowClick", _openDetailRow);
    }}
  }}
  mountContinuous();
}})();
</script>
{{% endblock %}}
"""

    # ---- Mode 1: Pure Datasheet / Continuous Form (DefaultView 1 or 2) ----
    if default_view in (1, 2) and tbl is not None:
        grid_sel = f"#grid-form-{fslug}"
        api_u = f"{prefix}/api/tables/{tslug or tbl['slug']}"
        hdr_canvas = _canvas_sec_html("FormHeader", stretch_container=True, grid_selector=grid_sel, api_url=api_u) if layout_mode == "canvas" else ""
        ds_html = _generate_datasheet_section(
            prefix=prefix,
            fslug=fslug,
            tslug=tslug or tbl["slug"],
            tbl=tbl,
            height_expr="320px",
            form_obj=form_obj,
            click_opens_form=False,
            dblclick_opens_form=bool(detail_form_slug),
            click_target_form_slug=detail_form_slug,
            show_nav_bar=show_record_nav,
            nav_caption=str(form_obj.get("navigation_caption") or "Record").rstrip(":"),
        )
        hdr_block = (
            f'{{% if not embedded %}}<span class="mig-page-title" hidden>{{{{ form_meta.label }}}}</span>{{% endif %}}\n<div class="mig-acc-form-frame is-full-width">\n  {hdr_canvas}\n</div>'
            if hdr_canvas
            else f'{{% if not embedded %}}\n{{% call page_header(form_meta.label, "{view_badge}") %}}\n  {back_link}\n{{% endcall %}}\n{{% endif %}}'
        )
        return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import page_header, alert_banner, record_navigation_bar %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ form_meta.label }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
{hdr_block}
<div id="mig-form-action-banner-{fslug}" class="mig-action-banner"></div>
{{% if banner %}}{{{{ alert_banner(banner[0], banner[1], banner[2]) }}}}{{% endif %}}
<div class="mig-card" style="padding:0.4rem;">
  {ds_html}
</div>
{{% endblock %}}
"""

    # ---- Mode 2: Hidden-Detail Split/List Form (DefaultView 5 + detail_pane_hidden — e.g. Asset List, Contact List) ----
    if default_view == 5 and detail_pane_hidden and tbl is not None:
        grid_sel = f"#grid-form-{fslug}"
        api_u = f"{prefix}/api/tables/{tslug or tbl['slug']}"
        ds_html = _generate_datasheet_section(
            prefix=prefix,
            fslug=fslug,
            tslug=tslug or tbl["slug"],
            tbl=tbl,
            height_expr="calc(100vh - 245px)",
            form_obj=form_obj,
            click_opens_form=bool(detail_form_slug),
            click_target_form_slug=detail_form_slug,
            show_nav_bar=show_record_nav,
            nav_caption=str(form_obj.get("navigation_caption") or "Record").rstrip(":"),
            can_add_url=f"{prefix}/forms/{detail_form_slug}?mode=new" if (detail_form_slug and allow_additions) else "",
            has_show_retired=any(hc.get("role") == "show_retired" for hc in vis_header_controls),
        )
        if layout_mode == "canvas":
            hdr_canvas = _canvas_sec_html("FormHeader", stretch_container=True, grid_selector=grid_sel, api_url=api_u)
            return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import alert_banner, record_navigation_bar %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ form_meta.label }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
{{% if not embedded %}}<span class="mig-page-title" hidden>{{{{ form_meta.label }}}}</span>{{% endif %}}
<div id="mig-form-action-banner-{fslug}" class="mig-action-banner"></div>
{{% if banner %}}{{{{ alert_banner(banner[0], banner[1], banner[2]) }}}}{{% endif %}}
<div class="mig-canvas-scroll">
  <div class="mig-acc-form-frame is-full-width" style="min-width:{fw_px}px;">
    {hdr_canvas}
    <div style="background:#ffffff;">
      {ds_html}
    </div>
  </div>
</div>
{{% endblock %}}
"""
        header_btns_g = [b for b in vis_buttons if b.get("section") == "FormHeader" and b.get("caption")]
        header_btns_html_g = "\n    ".join(
            _render_form_button(b, prefix=prefix, fslug=fslug, tslug=tslug, close_target_form_slug=close_target_form_slug, grid_selector=grid_sel, api_url=api_u)
            for b in header_btns_g
        )
        list_toolbar_html = (
            f'<div class="mig-form-header-bar">\n  <div class="mig-form-toolbar">\n    {header_btns_html_g}\n  </div>\n</div>'
            if header_btns_html_g
            else ""
        )
        return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import page_header, alert_banner, record_navigation_bar %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ form_meta.label }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
{{% if not embedded %}}
{{% call page_header(form_meta.label, "List Datasheet") %}}
  {back_link}
{{% endcall %}}
{{% endif %}}
<div id="mig-form-action-banner-{fslug}" class="mig-action-banner"></div>
{{% if banner %}}{{{{ alert_banner(banner[0], banner[1], banner[2]) }}}}{{% endif %}}
{list_toolbar_html}
<div class="mig-card" style="padding:0.45rem;">
  {ds_html}
</div>
{{% endblock %}}
"""

    # ---- Mode 3: High-Fidelity Original MS Access Form Canvas (Default for Single & Visible-Detail Split Forms — FIND-038) ----
    if layout_mode == "canvas":
        form_id = f"bound-form-{fslug}"
        save_close_id = form_id if tbl is not None else None
        autosave_attr = ' data-autosave-on-close="true"' if (tbl is not None and not show_record_nav) else ""

        canvas_hdr = _canvas_sec_html("FormHeader", save_close_form_id=save_close_id)
        canvas_det = _canvas_sec_html("Detail", save_close_form_id=save_close_id)
        canvas_ftr = _canvas_sec_html("FormFooter", save_close_form_id=save_close_id)
        canvas_sections = "\n    ".join(s for s in (canvas_hdr, canvas_det, canvas_ftr) if s)

        fallback_title_hdr = (
            '{% if not embedded %}<span class="mig-page-title" hidden>{{ form_meta.label }}</span>{% endif %}'
            if canvas_hdr
            else f'{{% if not embedded %}}\n{{% call page_header(form_meta.label, "{view_badge}") %}}{{% endcall %}}\n{{% endif %}}'
        )

        bottom_nav_html = ""
        if tbl is not None and show_record_nav:
            raw_cap = str(form_obj.get("navigation_caption") or "Record").rstrip(":")
            can_add_expr = "can_edit" if allow_additions else "False"
            bottom_nav_html = f"""{{{{ record_navigation_bar(
      mode="form",
      caption={json.dumps(raw_cap)},
      nav_id="nav-form-{fslug}",
      form_base_url="{prefix}/forms/{fslug}",
      record_nav=record_nav,
      can_add={can_add_expr},
      new_url="{prefix}/forms/{fslug}?mode=new",
    ) }}}}"""

        if default_view == 5 and not detail_pane_hidden and tbl is not None:
            ds_html = _generate_datasheet_section(
                prefix=prefix,
                fslug=fslug,
                tslug=tslug or tbl["slug"],
                tbl=tbl,
                height_expr="320px",
                form_obj=form_obj,
                click_opens_form=True,
                show_nav_bar=False,
            )
            orient_cls = {0: "mig-split-ds-top", 1: "mig-split-ds-bottom", 2: "mig-split-ds-left", 3: "mig-split-ds-right"}.get(split_orient, "mig-split-ds-bottom")
            form_block = f"""<div class="mig-split-pane-form">
    <div class="mig-acc-form-frame" style="width:{fw_px}px;">
      {canvas_sections}
      {bottom_nav_html}
    </div>
  </div>"""
            ds_block = f'<div class="mig-split-pane-datasheet"><div class="mig-card" style="padding:0.4rem;">{ds_html}</div></div>'
            split_inner = f"{ds_block}\n  {form_block}" if split_orient in (0, 2) else f"{form_block}\n  {ds_block}"
            body_html = f'<div class="mig-split-form {orient_cls}">\n  {split_inner}\n</div>'
        else:
            body_html = f"""<div class="mig-canvas-scroll">
    <div class="mig-acc-form-frame" style="width:{fw_px}px;">
      {canvas_sections}
      {bottom_nav_html}
    </div>
  </div>"""

        return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import page_header, alert_banner, record_navigation_bar %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ form_meta.label }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
{{% set rec_pk = record.get(pk_attr) %}}
{fallback_title_hdr}
<div id="mig-form-action-banner-{fslug}" class="mig-action-banner"></div>
{{% if banner %}}{{{{ alert_banner(banner[0], banner[1], banner[2]) }}}}{{% endif %}}
{{% if errors %}}{{{{ alert_banner("error", "Please fix the highlighted fields", errors.values() | join(" · ")) }}}}{{% endif %}}
<form
  id="{form_id}"
  method="post"
  novalidate
  data-can-edit="{{{{ 'true' if can_edit else 'false' }}}}"{autosave_attr}
  action="{prefix}/forms/{fslug}{{% if rec_pk %}}/{{{{ rec_pk }}}}{{% endif %}}"
  hx-post="{prefix}/forms/{fslug}{{% if rec_pk %}}/{{{{ rec_pk }}}}{{% endif %}}"
  hx-target="{{% if embedded %}}closest .mig-acc-subform{{% else %}}#mig-workspace{{% endif %}}"
>
  <input type="hidden" name="csrf_token" value="{{{{ csrf_token | default('') }}}}">
  {{% if record.get("version") %}}<input type="hidden" name="version" value="{{{{ record.get('version') }}}}">{{% endif %}}
  {body_html}
</form>
{{% endblock %}}
"""

    # ---- Mode 4: Spatial 12-Column Grid Mode (Opt-In via ir_overrides.json layout_mode = "grid") ----
    header_btns = [b for b in vis_buttons if b.get("section") == "FormHeader" and b.get("caption")]
    detail_btns = [b for b in vis_buttons if b.get("section") != "FormHeader" and b.get("caption")]
    header_btns_html = "\n    ".join(
        _render_form_button(
            b,
            prefix=prefix,
            fslug=fslug,
            tslug=tslug,
            close_target_form_slug=close_target_form_slug,
        )
        for b in header_btns
    )
    record_nav_html = ""
    if tbl is not None and show_record_nav:
        new_btn_html = (
            f"""
      {{% if can_edit %}}
        <a class="mig-btn mig-btn-secondary" href="{prefix}/forms/{fslug}?mode=new" hx-get="{prefix}/forms/{fslug}?mode=new" hx-target="#mig-workspace">+ New</a>
      {{% endif %}}"""
            if allow_additions
            else ""
        )
        record_nav_html = f"""<div class="mig-record-nav">
      {{% if record_nav.prev_pk is not none %}}
        <a class="mig-btn mig-btn-ghost" href="{prefix}/forms/{fslug}/{{{{ record_nav.prev_pk }}}}" hx-get="{prefix}/forms/{fslug}/{{{{ record_nav.prev_pk }}}}" hx-target="#mig-workspace" hx-push-url="true">&lsaquo; Prev</a>
      {{% endif %}}
      <span>{{% if record_nav.pos %}}Record {{{{ record_nav.pos }}}} of {{{{ record_nav.total }}}}{{% else %}}New ({{{{ record_nav.total }}}} total){{% endif %}}</span>
      {{% if record_nav.next_pk is not none %}}
        <a class="mig-btn mig-btn-ghost" href="{prefix}/forms/{fslug}/{{{{ record_nav.next_pk }}}}" hx-get="{prefix}/forms/{fslug}/{{{{ record_nav.next_pk }}}}" hx-target="#mig-workspace" hx-push-url="true">Next &rsaquo;</a>
      {{% endif %}}
      {{% if record_nav.options %}}
      <select aria-label="Go to record" onchange="if(this.value){{var u='{prefix}/forms/{fslug}/'+encodeURIComponent(this.value);if(window.MigShell&&window.MigShell.navigateActiveDocTab){{window.MigShell.navigateActiveDocTab(u);}}else{{window.location.href=u;}}}}">
        <option value="">Go to record...</option>
        {{% for pk_v, lbl_v in record_nav.options %}}
        <option value="{{{{ pk_v }}}}" {{% if rec_pk|string == pk_v|string %}}selected{{% endif %}}>{{{{ lbl_v }}}}</option>
        {{% endfor %}}
      </select>
      {{% endif %}}{new_btn_html}
    </div>"""

    header_bar_html = ""
    if header_btns_html or record_nav_html:
        header_bar_html = f"""<div class="mig-form-header-bar">
  <div class="mig-form-toolbar">
    {header_btns_html}
  </div>
  {record_nav_html}
</div>"""
    pre_tab_html = _render_grid_items(
        controls=[c for c in vis_controls if c["section"] == "Detail" and c.get("tab_name") is None and c.get("detail_band") in ("pre_tab", "body")],
        labels=[lb for lb in vis_labels if lb["section"] == "Detail" and lb.get("tab_name") is None and not lb.get("is_title") and lb.get("detail_band") in ("pre_tab", "body")],
        subforms=[sf for sf in vis_subforms if sf["section"] == "Detail" and sf.get("tab_name") is None and sf.get("detail_band") in ("pre_tab", "body")],
        prefix=prefix,
    )
    post_tab_html = _render_grid_items(
        controls=[c for c in vis_controls if c["section"] == "Detail" and c.get("tab_name") is None and c.get("detail_band") == "post_tab"],
        labels=[lb for lb in vis_labels if lb["section"] == "Detail" and lb.get("tab_name") is None and not lb.get("is_title") and lb.get("detail_band") == "post_tab"],
        subforms=[sf for sf in vis_subforms if sf["section"] == "Detail" and sf.get("tab_name") is None and sf.get("detail_band") == "post_tab"],
        prefix=prefix,
    )

    tabs_section_html = ""
    if tabs:
        tab_btns = "".join(
            f'<button type="button" class="mig-tab{" is-active" if i == 0 else ""}" '
            f'role="tab" aria-selected="{"true" if i == 0 else "false"}" '
            f'data-mig-tab-target="tab-{fslug}-{i}" onclick="window.MigShell && window.MigShell.activateTab(this)">'
            f"{html_lib.escape(t)}</button>"
            for i, t in enumerate(tabs)
        )
        tab_panels: list[str] = []
        for i, tname in enumerate(tabs):
            panel_inner = _render_grid_items(
                controls=[c for c in vis_controls if c.get("tab_name") == tname],
                labels=[lb for lb in vis_labels if lb.get("tab_name") == tname],
                subforms=[sf for sf in vis_subforms if sf.get("tab_name") == tname],
                prefix=prefix,
            ) or '<p class="mig-page-subtitle">No bound controls on this tab.</p>'
            hidden_attr = "" if i == 0 else ' hidden style="display:none;"'
            tab_panels.append(
                f'<div class="mig-tab-panel" role="tabpanel" data-mig-tab-panel="tab-{fslug}-{i}"{hidden_attr}>\n  {panel_inner}\n</div>'
            )
        tabs_section_html = (
            f'<div data-mig-tab-group style="margin-top:0.65rem;">\n'
            f'  <div class="mig-tabs" role="tablist">{tab_btns}</div>\n  '
            + "\n  ".join(tab_panels)
            + "\n</div>"
        )

    footer_grid_html = _render_grid_items(
        controls=[c for c in vis_controls if c["section"] == "FormFooter"],
        labels=[lb for lb in vis_labels if lb["section"] == "FormFooter"],
        subforms=[sf for sf in vis_subforms if sf["section"] == "FormFooter"],
        prefix=prefix,
    )
    footer_section_html = ""
    if footer_grid_html:
        footer_section_html = (
            '<details class="mig-form-footer-section">\n'
            "  <summary>Additional Details (Form Footer)</summary>\n"
            f'  <div style="margin-top:0.65rem;">{footer_grid_html}</div>\n'
            "</details>"
        )

    detail_btns_html = ""
    if detail_btns:
        rendered_db = "\n      ".join(
            _render_form_button(
                b,
                prefix=prefix,
                fslug=fslug,
                tslug=tslug,
                close_target_form_slug=close_target_form_slug,
            )
            for b in detail_btns
        )
        detail_btns_html = f'<div class="mig-form-toolbar" style="margin-top:0.65rem;">\n      {rendered_db}\n    </div>'

    if not (pre_tab_html or tabs_section_html or post_tab_html or footer_section_html):
        pre_tab_html = '<p class="mig-page-subtitle">Unbound or display-only form (customize in Stage 4c).</p>'

    form_card_html = f"""<div class="mig-card">
  <form
    id="bound-form-{fslug}"
    method="post"
    novalidate
    action="{prefix}/forms/{fslug}{{% if rec_pk %}}/{{{{ rec_pk }}}}{{% endif %}}"
    hx-post="{prefix}/forms/{fslug}{{% if rec_pk %}}/{{{{ rec_pk }}}}{{% endif %}}"
    hx-target="#mig-workspace"
  >
    <input type="hidden" name="csrf_token" value="{{{{ csrf_token | default('') }}}}">
    {{% if record.get("version") %}}
    <input type="hidden" name="version" value="{{{{ record.get('version') }}}}">
    {{% endif %}}
    {pre_tab_html}
    {tabs_section_html}
    {post_tab_html}
    {footer_section_html}
    {detail_btns_html}
    {{% if can_edit %}}
    <div class="mig-form-footer">
      <button type="reset" class="mig-btn mig-btn-secondary">Reset</button>
      <button type="submit" class="mig-btn mig-btn-primary">Save</button>
    </div>
    {{% endif %}}
  </form>
</div>"""

    if default_view == 5 and tbl is not None:
        orient_cls = {
            0: "mig-split-ds-top",
            1: "mig-split-ds-bottom",
            2: "mig-split-ds-left",
            3: "mig-split-ds-right",
        }.get(split_orient, "mig-split-ds-bottom")
        ds_html = _generate_datasheet_section(
            prefix=prefix,
            fslug=fslug,
            tslug=tslug or tbl["slug"],
            tbl=tbl,
            height_expr="360px",
            form_obj=form_obj,
            click_opens_form=True,
        )
        body_html = f"""<div class="mig-split-form {orient_cls}">
  <div class="mig-split-pane-form">
    {form_card_html}
  </div>
  <div class="mig-split-pane-datasheet mig-card" style="padding:0.45rem;">
    {ds_html}
  </div>
</div>"""
    else:
        body_html = form_card_html

    return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import page_header, alert_banner %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ form_meta.label }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
{{% set rec_pk = record.get(pk_attr) %}}
{{% if not embedded %}}
{{% call page_header(form_meta.label, "{view_badge}") %}}
  {back_link}
{{% endcall %}}
{{% endif %}}

<div id="mig-form-action-banner-{fslug}" class="mig-action-banner"></div>
{{% if banner %}}
  {{{{ alert_banner(banner[0], banner[1], banner[2]) }}}}
{{% endif %}}

{header_bar_html}
{body_html}
{{% endblock %}}
"""

