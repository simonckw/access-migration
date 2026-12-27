"""Jinja2 HTML template generators for tables, queries, web/print reports, and macros."""

from __future__ import annotations

import json
from typing import Any

from .schemas import _parse_access_default_literal


def _build_tabulator_columns(tbl: dict[str, Any], *, editable: bool = True) -> list[dict[str, Any]]:
    ordered_cols = sorted(
        tbl["columns"],
        key=lambda c: (
            0 if (c.get("column_order") or 0) > 0 else 1,
            c.get("column_order") or 0,
            c.get("ordinal_position", 0),
        ),
    )
    tabulator_cols: list[dict[str, Any]] = []
    for col in ordered_cols:
        label = str(col["label"])
        min_w = int(col.get("min_width_px") or max(85, len(label.strip()) * 8 + 42))
        col_w = int(col.get("width_px") or min_w)
        cdef: dict[str, Any] = {
            "title": label,
            "field": col["attr_name"],
            "width": col_w,
            "minWidth": min_w,
            "headerFilter": "input",
            "headerTooltip": True,
        }
        if col.get("column_hidden"):
            cdef["visible"] = False
        if col["py_type"] in ("Decimal", "float", "int") and not col["boolean_neg1_to_1"]:
            cdef["hozAlign"] = "right"
            cdef["cssClass"] = "mig-num"
        if col["boolean_neg1_to_1"]:
            cdef["formatter"] = "tickCross"
            cdef["hozAlign"] = "center"
            cdef["headerHozAlign"] = "center"
        elif col["py_type"] == "Decimal" and str(col.get("access_type") or "").lower() == "currency":
            cdef["formatter"] = "money"
            cdef["formatterParams"] = {"decimal": ".", "thousand": ",", "symbol": "$", "precision": 2}
            cdef["minWidth"] = max(min_w, 130)
            cdef["width"] = max(col_w, 138)
        elif col["py_type"] in ("date", "datetime"):
            cdef["formatter"] = "migDate"
        elif col.get("is_free_text"):
            cdef["formatter"] = "migRichText"
        if editable and not col["is_pk"] and not col["is_identity"] and not tbl["readonly"]:
            if col["boolean_neg1_to_1"]:
                cdef["editor"] = "tickCross"
            elif col["py_type"] in ("date", "datetime"):
                cdef["editor"] = "date"
            elif col["py_type"] == "str" and col.get("value_list"):
                cdef["editor"] = "list"
                cdef["editorParams"] = {
                    "values": list(col["value_list"]),
                    "clearable": bool(col.get("nullable", True)),
                }
            elif col["py_type"] in ("Decimal", "float") and not col["boolean_neg1_to_1"]:
                cdef["editor"] = "number"
                cdef["editorParams"] = {"step": "any"}
            elif col["py_type"] == "int" and not col["boolean_neg1_to_1"]:
                cdef["editor"] = "number"
                cdef["editorParams"] = {"step": 1}
            else:
                cdef["editor"] = "input"
        tabulator_cols.append(cdef)
    return tabulator_cols


def _build_modal_field_defs(tbl: dict[str, Any]) -> list[dict[str, Any]]:
    """Build ordered type-aware field descriptors for table `+ New Record` modal inputs (FIND-034)."""
    ordered_cols = sorted(
        tbl["columns"],
        key=lambda c: (
            0 if (c.get("column_order") or 0) > 0 else 1,
            c.get("column_order") or 0,
            c.get("ordinal_position", 0),
        ),
    )
    defs: list[dict[str, Any]] = []
    for col in ordered_cols:
        if col["is_pk"] or col["is_identity"]:
            continue
        defs.append(
            {
                "field": col["attr_name"],
                "title": str(col["label"]),
                "py_type": col["py_type"],
                "nullable": bool(col.get("nullable", True)),
                "boolean_neg1_to_1": bool(col.get("boolean_neg1_to_1", False)),
                "value_list": list(col.get("value_list") or []) if col["py_type"] == "str" else [],
                "default_value": _parse_access_default_literal(
                    col.get("default_value"), col["py_type"], bool(col.get("boolean_neg1_to_1", False))
                ),
            }
        )
    return defs


def generate_table_template(ir: dict[str, Any], tbl: dict[str, Any]) -> str:
    prefix = ir["app"]["mount_prefix"]
    tslug = tbl["slug"]
    pk_attr = tbl["pk_columns"][0].lower()
    tabulator_cols = _build_tabulator_columns(tbl, editable=True)
    modal_fields = _build_modal_field_defs(tbl)

    cols_json = json.dumps(tabulator_cols, indent=2)
    modal_fields_json = json.dumps(modal_fields, indent=2)

    return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import record_navigation_bar %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ table_meta.title }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
<span class="mig-page-title" hidden>{{{{ table_meta.title }}}}</span>
<div class="mig-acc-form-frame is-full-width mig-grid-access-nav">
  <div id="grid-{tslug}" class="tabulator"></div>
  {{{{ record_navigation_bar(
    mode="grid",
    caption="Record",
    nav_id="nav-table-{tslug}",
    can_add=can_edit,
    new_onclick="openCreateModal_{tslug}()",
    grid_selector="#grid-{tslug}",
    api_url="{prefix}/api/tables/{tslug}",
  ) }}}}
</div>

<script>
(function () {{
  const apiUrl = "{prefix}/api/tables/{tslug}";
  const pkField = "{pk_attr}";
  const csrfToken = "{{{{ csrf_token | default('') }}}}";
  const columns = {cols_json};
  const modalFields = {modal_fields_json};
  columns.forEach(function (c) {{
    if (c.editor === "date" && window.MigShell && window.MigShell.dateEditor) {{
      c.editor = window.MigShell.dateEditor;
    }}
  }});

  let grid = null;
  const gridOpts = {{
    ajaxURL: apiUrl,
    ajaxResponse: function (_url, _params, resp) {{
      if (grid && grid._migRecordNavUpdateMeta) grid._migRecordNavUpdateMeta(resp);
      return resp;
    }},
    layout: "fitDataFill",
    resizableColumns: true,
    headerTooltip: true,
    height: "calc(100vh - 235px)",
    pagination: true,
    paginationMode: "remote",
    paginationSize: 100,
    filterMode: "remote",
    sortMode: "remote",
    headerFilterLiveFilterDelay: 250,
    placeholder: "No matching records found.",
    columns: columns,
  }};
  grid = (window.MigShell && window.MigShell.mountTabulator)
    ? window.MigShell.mountTabulator("#grid-{tslug}", gridOpts)
    : new Tabulator("#grid-{tslug}", gridOpts);
  grid._migEditableFields = modalFields;
  grid._migPkField = pkField;
  grid._migReadOnly = {str(bool(tbl["readonly"])).lower()};

  if (window.MigShell && window.MigShell.attachGridRecordNav) {{
    window.MigShell.attachGridRecordNav(grid, "#nav-table-{tslug}", {{apiUrl: apiUrl, pageSize: 100}});
  }}

  grid.on("cellEdited", async function (cell) {{
    const row = cell.getRow().getData();
    const field = cell.getField();
    const rawVal = cell.getValue();
    const sendVal = rawVal === "" ? null : rawVal;
    const res = await fetch(apiUrl + "/" + encodeURIComponent(row[pkField]), {{
      method: "PATCH",
      headers: {{"Content-Type": "application/json", "X-CSRF-Token": csrfToken}},
      body: JSON.stringify({{[field]: sendVal, version: row.version}}),
    }});
    if (res.ok) {{
      const updated = await res.json();
      cell.getRow().update(updated);
      if (window.MigShell) window.MigShell.showToast({{message: "Saved", level: "success"}});
    }} else if (res.status === 409) {{
      if (window.MigShell) window.MigShell.showToast({{message: "Conflict: record modified by another user. Reloading...", level: "warning"}});
      grid.replaceData();
    }} else {{
      cell.restoreOldValue();
      if (window.MigShell) window.MigShell.showToast({{message: "Validation failed (" + res.status + ")", level: "error"}});
    }}
  }});

  window.openCreateModal_{tslug} = function () {{
    const modal = document.getElementById("modal-container");
    if (!modal) return;
    const fieldsHtml = (window.MigShell && window.MigShell.renderCreateModalFields)
      ? window.MigShell.renderCreateModalFields(modalFields)
      : modalFields.map(function (f) {{
          const t = (f.py_type === "date" || f.py_type === "datetime") ? "date" : "text";
          return '<div class="mig-field"><label>' + f.title + '</label><input type="' + t + '" name="' + f.field + '"></div>';
        }}).join("");
    modal.innerHTML =
      '<div class="mig-modal-backdrop" onclick="if(event.target===this)this.parentElement.innerHTML=\\'\\'">' +
      '<div class="mig-modal-card"><h2 class="mig-page-title" style="margin-bottom:0.75rem;">New ' + {json.dumps(tbl["legacy_name"])} + '</h2>' +
      '<form id="create-form-{tslug}" class="mig-form-grid">' + fieldsHtml +
      '<div class="mig-field-full mig-form-footer">' +
      '<button type="button" class="mig-btn mig-btn-secondary" onclick="document.getElementById(\\'modal-container\\').innerHTML=\\'\\'">Cancel</button>' +
      '<button type="submit" class="mig-btn mig-btn-primary">Save</button>' +
      '</div></form></div></div>';
    const form = document.getElementById("create-form-{tslug}");
    form.addEventListener("submit", async function (ev) {{
      ev.preventDefault();
      const payload = {{}};
      new FormData(form).forEach(function (v, k) {{ if (String(v).trim() !== "") payload[k] = v; }});
      const res = await fetch(apiUrl, {{
        method: "POST",
        headers: {{"Content-Type": "application/json", "X-CSRF-Token": csrfToken}},
        body: JSON.stringify(payload),
      }});
      if (res.ok) {{
        modal.innerHTML = "";
        grid.replaceData();
        if (window.MigShell) window.MigShell.showToast({{message: "Record created", level: "success"}});
      }} else {{
        if (window.MigShell) window.MigShell.showToast({{message: "Save failed (" + res.status + ")", level: "error"}});
      }}
    }});
  }};
}})();
</script>
{{% endblock %}}
"""


def generate_query_template(ir: dict[str, Any], q_obj: dict[str, Any]) -> str:
    qslug = q_obj["slug"]
    return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import alert_banner, record_navigation_bar %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ query_meta.label }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
<span class="mig-page-title" hidden>{{{{ query_meta.label }}}}</span>
{{% if review_note %}}
  {{{{ alert_banner("info", "Stage 4a Review Note", review_note) }}}}
  <div class="mig-card">
    <strong>Transpiled SQL Preview</strong>
    <pre style="margin-top:0.5rem;overflow-x:auto;font-size:0.8rem;">{{{{ query_meta.transpiled_sql }}}}</pre>
  </div>
{{% else %}}
  <div class="mig-acc-form-frame is-full-width mig-grid-access-nav">
    <div id="grid-query-{qslug}" class="tabulator"></div>
    {{{{ record_navigation_bar(
      mode="grid",
      caption="Record",
      nav_id="nav-query-{qslug}",
      can_add=False,
      grid_selector="#grid-query-{qslug}",
    ) }}}}
  </div>
  <script>
  (function () {{
    const cols = {{{{ columns | tojson }}}}.map(function (c) {{
      const label = String(c).replace(/_/g, " ").replace(/\\b\\w/g, function (ch) {{ return ch.toUpperCase(); }});
      const minW = Math.max(95, Math.min(260, label.length * 8 + 38));
      return {{title: label, field: c, minWidth: minW, headerFilter: "input", headerTooltip: true, formatter: "migRichText"}};
    }});
    const rowsData = [
      {{% for r in rows %}}
      {{ {{% for c in columns %}}{{{{ c | tojson }}}}: {{{{ (r.get(c) if r.get(c) is not none else "") | string | tojson }}}}{{% if not loop.last %}}, {{% endif %}}{{% endfor %}} }}{{% if not loop.last %}},{{% endif %}}
      {{% endfor %}}
    ];
    const gridOpts = {{
      data: rowsData,
      layout: "fitDataFill",
      resizableColumns: true,
      headerTooltip: true,
      height: "calc(100vh - 235px)",
      placeholder: "No rows returned.",
      columns: cols,
    }};
    const grid = (window.MigShell && window.MigShell.mountTabulator)
      ? window.MigShell.mountTabulator("#grid-query-{qslug}", gridOpts)
      : new Tabulator("#grid-query-{qslug}", gridOpts);
    if (window.MigShell && window.MigShell.attachGridRecordNav) {{
      window.MigShell.attachGridRecordNav(grid, "#nav-query-{qslug}", {{apiUrl: "", pageSize: 100}});
    }}
  }})();
  </script>
{{% endif %}}
{{% endblock %}}
"""


def generate_report_template(ir: dict[str, Any], r_obj: dict[str, Any]) -> str:
    prefix = ir["app"]["mount_prefix"]
    rslug = r_obj["slug"]
    return f"""{{% if not is_htmx_partial %}}{{% extends "ui_shell/base.html" %}}{{% endif %}}
{{% from "ui_shell/macros.html" import page_header, empty_state %}}
{{% if not is_htmx_partial %}}{{% block title %}}{{{{ report.title }}}} — {{{{ app_title }}}}{{% endblock %}}{{% endif %}}
{{% block content %}}
{{% call page_header(report.title, "Generated " ~ report.generated_at_utc ~ " · " ~ report.total_rows ~ " record(s)") %}}
  <a class="mig-btn mig-btn-primary" href="{prefix}/reports/{rslug}/pdf" target="_blank">Download PDF</a>
  <a class="mig-btn mig-btn-secondary" href="{prefix}/reports/{rslug}/print" target="_blank">Print View</a>
{{% endcall %}}

{{% if report.total_rows == 0 %}}
  {{{{ empty_state("No records for report", "Load data via load_access_data.py or add records to preview this report.") }}}}
{{% elif report.layout_mode == "card" %}}
  <div class="report-card-list">
    {{% for band in report.bands %}}
      {{% for r in band.rows %}}
      {{% set disp = r.get("__disp", {{}}) %}}
      <article class="mig-card report-detail-card">
        {{% if report.columns and report.columns[0].is_wide %}}
        {{% set c0 = report.columns[0] %}}
        <div class="report-card-header">
          <span class="report-card-header-label">{{{{ c0.label }}}}</span>
          {{% if c0.drilldown and r.get(c0.drilldown.id_attr) is not none %}}
          <strong class="report-card-header-title"><a class="mig-open-link" data-mig-doc-tab-trigger data-tab-key="forms:{{{{ c0.drilldown.form_slug }}}}" data-tab-kind="forms" data-tab-force-reload="true" href="{prefix}/forms/{{{{ c0.drilldown.form_slug }}}}/{{{{ r.get(c0.drilldown.id_attr) }}}}" hx-get="{prefix}/forms/{{{{ c0.drilldown.form_slug }}}}/{{{{ r.get(c0.drilldown.id_attr) }}}}" hx-target="#mig-workspace" hx-push-url="true">{{{{ disp.get(c0.attr_name, "") }}}}</a></strong>
          {{% else %}}
          <strong class="report-card-header-title">{{{{ disp.get(c0.attr_name, "") }}}}</strong>
          {{% endif %}}
        </div>
        {{% endif %}}
        <div class="report-card-grid">
          {{% for c in report.columns %}}
            {{% if not (loop.first and c.is_wide) %}}
            <div class="report-card-field{{% if c.is_wide %}} report-card-wide{{% endif %}}">
              <span class="report-card-label">{{{{ c.label }}}}</span>
              <div class="report-card-val{{% if c.is_multiline %}} report-card-multiline{{% endif %}}{{% if c.format == 'currency' %}} mig-num{{% endif %}}">{{% if c.drilldown and r.get(c.drilldown.id_attr) is not none and disp.get(c.attr_name, "") %}}<a class="mig-open-link" data-mig-doc-tab-trigger data-tab-key="forms:{{{{ c.drilldown.form_slug }}}}" data-tab-kind="forms" data-tab-force-reload="true" href="{prefix}/forms/{{{{ c.drilldown.form_slug }}}}/{{{{ r.get(c.drilldown.id_attr) }}}}" hx-get="{prefix}/forms/{{{{ c.drilldown.form_slug }}}}/{{{{ r.get(c.drilldown.id_attr) }}}}" hx-target="#mig-workspace" hx-push-url="true">{{{{ disp.get(c.attr_name, "") }}}}</a>{{% else %}}{{{{ disp.get(c.attr_name, "") or "—" }}}}{{% endif %}}</div>
            </div>
            {{% endif %}}
          {{% endfor %}}
        </div>
      </article>
      {{% endfor %}}
    {{% endfor %}}
  </div>
{{% else %}}
  <div class="mig-card report-sheet" style="overflow-x:auto;">
    {{% if report.header_logo_uri or report.header_title %}}
    <div class="report-banner">
      {{% if report.header_logo_uri %}}<img class="report-banner-logo" src="{{{{ report.header_logo_uri }}}}" alt="">{{% endif %}}
      <div class="report-banner-text">
        <div class="report-banner-title">{{{{ report.header_title or report.title }}}}</div>
        {{% if report.header_subtitle %}}<div class="report-banner-subtitle">{{{{ report.header_subtitle }}}}</div>{{% endif %}}
      </div>
    </div>
    {{% endif %}}
    {{% for chart_svg in report.chart_svgs %}}
    <div class="report-chart-wrap">{{{{ chart_svg | safe }}}}</div>
    {{% endfor %}}
    <table class="report-table" style="width:100%;border-collapse:collapse;">
      <thead>
        <tr>
          {{% for c in report.columns %}}
          <th{{% if c.get("text_align") == "right" or c.py_type == "Decimal" %}} class="mig-num"{{% endif %}}>{{{{ c.label }}}}</th>
          {{% endfor %}}
        </tr>
      </thead>
      <tbody>
        {{% for band in report.bands %}}
          {{% if report.is_banded and report.show_group_header %}}
          <tr class="{{% if report.group_prefix_mode %}}report-alpha-header{{% else %}}report-group-header{{% endif %}}">
            <td colspan="{{{{ report.columns | length }}}}">
              {{% if report.group_prefix_mode %}}{{{{ band.group_key }}}}{{% else %}}{{{{ report.group_by_label }}}}: {{{{ band.group_key }}}} ({{{{ band.rows | length }}}}){{% endif %}}
            </td>
          </tr>
          {{% endif %}}
          {{% for r in band.rows %}}
          {{% set disp = r.get("__disp", {{}}) %}}
          <tr>
            {{% for c in report.columns %}}
            <td{{% if c.get("text_align") == "right" or c.py_type == "Decimal" %}} class="mig-num"{{% endif %}}>{{% if c.drilldown and r.get(c.drilldown.id_attr) is not none and disp.get(c.attr_name, "") %}}<a class="mig-open-link" data-mig-doc-tab-trigger data-tab-key="forms:{{{{ c.drilldown.form_slug }}}}" data-tab-kind="forms" data-tab-force-reload="true" href="{prefix}/forms/{{{{ c.drilldown.form_slug }}}}/{{{{ r.get(c.drilldown.id_attr) }}}}" hx-get="{prefix}/forms/{{{{ c.drilldown.form_slug }}}}/{{{{ r.get(c.drilldown.id_attr) }}}}" hx-target="#mig-workspace" hx-push-url="true">{{{{ disp.get(c.attr_name, "") }}}}</a>{{% else %}}{{{{ disp.get(c.attr_name, "") }}}}{{% endif %}}</td>
            {{% endfor %}}
          </tr>
          {{% endfor %}}
          {{% if report.is_banded and band.subtotals %}}
          <tr class="report-subtotal">
            {{% for c in report.columns %}}
            <td{{% if c.get("text_align") == "right" or c.py_type == "Decimal" or c.attr_name in band.subtotals %}} class="mig-num"{{% endif %}}>
              {{% if loop.first and c.attr_name not in band.subtotals %}}{{{{ band.subtotal_label }}}}{{% if report.show_group_header %}} ({{{{ band.group_key }}}}){{% endif %}}{{% elif c.attr_name in band.subtotals %}}{{{{ band.subtotals[c.attr_name] }}}}{{% endif %}}
            </td>
            {{% endfor %}}
          </tr>
          {{% endif %}}
        {{% endfor %}}
        {{% if report.grand_totals %}}
        <tr class="report-grand-total">
          {{% for c in report.columns %}}
          <td{{% if c.get("text_align") == "right" or c.py_type == "Decimal" or c.attr_name in report.grand_totals %}} class="mig-num"{{% endif %}}>
            {{% if loop.first and c.attr_name not in report.grand_totals %}}{{{{ report.grand_total_label }}}}{{% elif c.attr_name in report.grand_totals %}}{{{{ report.grand_totals[c.attr_name] }}}}{{% endif %}}
          </td>
          {{% endfor %}}
        </tr>
        {{% endif %}}
      </tbody>
    </table>
  </div>
{{% endif %}}
{{% endblock %}}
"""


def generate_report_print_template(ir: dict[str, Any], r_obj: dict[str, Any]) -> str:
    return """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{{ report.title }} — {{ app_title }}</title>
  <link rel="stylesheet" href="/static/ui-shell/factory-print.css">
  {% set ps = report.page_setup or {} %}
  {% if ps %}
  <style>
    @page {
      size: {{ ps.get("paper_size", "Letter") }} {{ ps.get("orientation", report.page_orientation or "portrait") }};
      margin: {{ ps.get("top_in", 0.5) }}in {{ ps.get("right_in", 0.5) }}in {{ ps.get("bottom_in", 0.5) }}in {{ ps.get("left_in", 0.5) }}in;
    }
  </style>
  {% endif %}
</head>
<body{% if report.page_orientation == "landscape" %} class="report-landscape"{% endif %}>
  {% if report.header_logo_uri or report.header_title %}
  <div class="report-banner">
    {% if report.header_logo_uri %}<img class="report-banner-logo" src="{{ report.header_logo_uri }}" alt="">{% endif %}
    <div class="report-banner-text">
      <h1 class="report-title report-banner-title">{{ report.header_title or report.title }}</h1>
      <p class="report-meta report-banner-subtitle">{% if report.header_subtitle %}{{ report.header_subtitle }} &middot; {% endif %}Generated {{ report.generated_at_utc }} &middot; {{ report.total_rows }} record(s)</p>
    </div>
  </div>
  {% else %}
  <div class="report-header">
    <h1 class="report-title">{{ report.title }}</h1>
    <p class="report-meta">{{ app_title }} &middot; Generated {{ report.generated_at_utc }} &middot; {{ report.total_rows }} record(s)</p>
  </div>
  {% endif %}
  {% for chart_svg in report.chart_svgs %}
  <div class="report-chart-wrap">{{ chart_svg | safe }}</div>
  {% endfor %}
  {% if report.layout_mode == "card" %}
    {% for band in report.bands %}
      {% for r in band.rows %}
      {% set disp = r.get("__disp", {}) %}
      <div class="report-detail-card">
        {% if report.columns and report.columns[0].is_wide %}
        <div class="report-card-header">
          <span class="report-card-header-label">{{ report.columns[0].label }}:</span>
          <strong class="report-card-header-title">{{ disp.get(report.columns[0].attr_name, "") }}</strong>
        </div>
        {% endif %}
        <div class="report-card-grid">
          {% for c in report.columns %}
            {% if not (loop.first and c.is_wide) %}
            <div class="report-card-field{% if c.is_wide %} report-card-wide{% endif %}">
              <span class="report-card-label">{{ c.label }}</span>
              <div class="report-card-val{% if c.is_multiline %} report-card-multiline{% endif %}">{{ disp.get(c.attr_name, "") or "—" }}</div>
            </div>
            {% endif %}
          {% endfor %}
        </div>
      </div>
      {% endfor %}
    {% endfor %}
  {% else %}
  <table class="report-table">
    <thead>
      <tr>
        {% for c in report.columns %}
        <th{% if c.get("text_align") == "right" or c.py_type == "Decimal" %} class="mig-num"{% endif %}>{{ c.label }}</th>
        {% endfor %}
      </tr>
    </thead>
    <tbody>
      {% for band in report.bands %}
        {% if report.is_banded and report.show_group_header %}
        <tr class="{% if report.group_prefix_mode %}report-alpha-header{% else %}report-group-header{% endif %}">
          <td colspan="{{ report.columns | length }}">
            {% if report.group_prefix_mode %}{{ band.group_key }}{% else %}{{ report.group_by_label }}: {{ band.group_key }} ({{ band.rows | length }}){% endif %}
          </td>
        </tr>
        {% endif %}
        {% for r in band.rows %}
        {% set disp = r.get("__disp", {}) %}
        <tr>
          {% for c in report.columns %}
          <td{% if c.get("text_align") == "right" or c.py_type == "Decimal" %} class="mig-num"{% endif %}>{{ disp.get(c.attr_name, "") }}</td>
          {% endfor %}
        </tr>
        {% endfor %}
        {% if report.is_banded and band.subtotals %}
        <tr class="report-subtotal">
          {% for c in report.columns %}
          <td{% if c.get("text_align") == "right" or c.py_type == "Decimal" or c.attr_name in band.subtotals %} class="mig-num"{% endif %}>{% if loop.first and c.attr_name not in band.subtotals %}{{ band.subtotal_label }}{% elif c.attr_name in band.subtotals %}{{ band.subtotals[c.attr_name] }}{% endif %}</td>
          {% endfor %}
        </tr>
        {% endif %}
      {% endfor %}
      {% if report.grand_totals %}
      <tr class="report-grand-total">
        {% for c in report.columns %}
        <td{% if c.get("text_align") == "right" or c.py_type == "Decimal" or c.attr_name in report.grand_totals %} class="mig-num"{% endif %}>{% if loop.first and c.attr_name not in report.grand_totals %}{{ report.grand_total_label }}{% elif c.attr_name in report.grand_totals %}{{ report.grand_totals[c.attr_name] }}{% endif %}</td>
        {% endfor %}
      </tr>
      {% endif %}
    </tbody>
  </table>
  {% endif %}
</body>
</html>
"""


def generate_macro_template(ir: dict[str, Any], m_obj: dict[str, Any]) -> str:
    return """{% if not is_htmx_partial %}{% extends "ui_shell/base.html" %}{% endif %}
{% from "ui_shell/macros.html" import page_header, alert_banner %}
{% if not is_htmx_partial %}{% block title %}{{ macro_meta.label }} — {{ app_title }}{% endblock %}{% endif %}
{% block content %}
{% call page_header(macro_meta.label, "Macro Governance Panel") %}
  <span class="mig-badge">{{ macro_meta.classification }}</span>
{% endcall %}

{% if macro_meta.classification == "asm05_prohibited" %}
  {{ alert_banner("conflict", "Retired per ASM-05", "Dynamic user-saved SQL filter macros (ApplyFilter) are retired. Use Tabulator headerFilter or request an IT-authored view.") }}
{% elif macro_meta.classification == "ui_only" %}
  {{ alert_banner("info", "UI-Only Macro", "Documented in UI_MACRO_NOTES.md; navigation and control actions are handled directly by the web shell.") }}
{% else %}
  {{ alert_banner("info", "Business Macro — Stage 4b Implementation Hook", "Port workflow steps into services/domain_service.py with AUDIT_FIELD_LOG before enabling execution.") }}
{% endif %}

<div class="mig-card">
  <strong>Detected Legacy Actions</strong>
  <ul>
    {% for act in macro_meta.actions %}
    <li><code>{{ act }}</code></li>
    {% else %}
    <li>No actions parsed.</li>
    {% endfor %}
  </ul>
</div>
{% endblock %}
"""

