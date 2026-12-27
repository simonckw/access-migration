"""Shared ReportContext builder, value formatting, WeasyPrint PDF & openpyxl exporter (SPEC-05 / FIND-080)."""

from __future__ import annotations

import io
import re
from collections import OrderedDict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, select_autoescape
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from .. import STATIC_DIR as UI_SHELL_STATIC_DIR
from .charts import build_report_chart_svg
from .pdf import render_weasyprint_pdf


@dataclass
class ReportBand:
    group_key: str
    rows: list[dict[str, Any]] = field(default_factory=list)
    subtotals: dict[str, Any] = field(default_factory=dict)
    subtotal_label: str = "Subtotal"


@dataclass
class ReportContext:
    slug: str
    title: str
    generated_at_utc: str
    is_banded: bool
    group_by_label: str | None
    columns: list[dict[str, Any]]
    bands: list[ReportBand]
    grand_totals: dict[str, Any]
    total_rows: int
    layout_mode: str = "tabular"
    page_orientation: str = "portrait"
    page_setup: dict[str, Any] = field(default_factory=dict)
    group_prefix_mode: bool = False
    grand_total_label: str = "Grand Total"
    header_logo_uri: str | None = None
    header_title: str | None = None
    header_subtitle: str | None = None
    show_group_header: bool = True
    chart_svgs: list[str] = field(default_factory=list)


def norm_key(key: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(key).strip().lower()).strip("_")


def norm_row(row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in row.items():
        nk = norm_key(k)
        if nk and nk not in out:
            out[nk] = v
    return out


def to_decimal(val: Any) -> Decimal | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, Decimal):
        return val
    try:
        return Decimal(str(val))
    except (InvalidOperation, ValueError):
        return None


def to_date_val(val: Any) -> date | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    s = str(val).strip()
    if not s:
        return None
    try:
        return date.fromisoformat(s[:10])
    except ValueError:
        return None


def format_report_value(val: Any, fmt: str | None, decimal_places: int | None = None) -> str:
    if val is None:
        return ""
    if fmt == "currency":
        d = to_decimal(val)
        if d is not None:
            dp = 2 if decimal_places is None else max(0, int(decimal_places))
            quant = Decimal(1) if dp == 0 else Decimal(f"1.{'0' * dp}")
            dq = d.quantize(quant, rounding=ROUND_HALF_EVEN)
            return f"(${abs(dq):,.{dp}f})" if dq < 0 else f"${dq:,.{dp}f}"
    if fmt == "percent":
        d = to_decimal(val)
        if d is not None:
            dp = 1 if decimal_places is None else max(0, int(decimal_places))
            return f"{d * Decimal(100):.{dp}f}%"
    if decimal_places is not None and not isinstance(val, (bool, date, datetime)):
        d = to_decimal(val)
        if d is not None:
            dp = max(0, int(decimal_places))
            quant = Decimal(1) if dp == 0 else Decimal(f"1.{'0' * dp}")
            dq = d.quantize(quant, rounding=ROUND_HALF_EVEN)
            return f"{dq:,.{dp}f}"
    if fmt == "date":
        dv = to_date_val(val)
        if dv is not None:
            return dv.isoformat()
    if isinstance(val, datetime):
        return (
            val.date().isoformat()
            if (val.hour == 0 and val.minute == 0 and val.second == 0)
            else val.strftime("%Y-%m-%d %H:%M")
        )
    if isinstance(val, date):
        return val.isoformat()
    return str(val)


def resolve_report_subtitle(
    raw_subtitle: str | None,
    query_params: dict[str, Any] | None,
) -> str | None:
    if not raw_subtitle:
        return None
    qp = query_params or {}
    sd = str(qp.get("start_date") or qp.get("txtStartDate") or "").strip()
    ed = str(qp.get("end_date") or qp.get("txtEndDate") or "").strip()
    if sd and ed and re.search(r"(?i)between\s+\S+\s+and\s+\S+", raw_subtitle):
        return re.sub(r"(?i)between\s+\S+\s+and\s+\S+", f"between {sd} and {ed}", raw_subtitle)
    if re.search(r"(?i)between\s+\d+[./-]\d+[./-]\d+\s+and\s+\d+[./-]\d+[./-]\d+", raw_subtitle):
        return None
    return raw_subtitle


def eval_aggregate_list(rows: list[dict[str, Any]], aggs: list[dict[str, Any]]) -> tuple[dict[str, str], str]:
    out: dict[str, str] = {}
    lbl = "Subtotal"
    for agg in aggs:
        align_attr = agg.get("align_attr")
        if not align_attr:
            continue
        lbl = agg.get("label") or lbl
        kind = agg.get("kind")
        src = agg.get("source_attr")
        fmt = agg.get("format")
        dp = agg.get("decimal_places")
        if kind == "count":
            cnt = (
                len(rows)
                if not src
                else sum(1 for r in rows if r.get(src) is not None and str(r.get(src)).strip() != "")
            )
            out[align_attr] = str(cnt)
        else:
            vals = [d for r in rows if src and (d := to_decimal(r.get(src))) is not None]
            if kind == "sum":
                res = sum(vals, Decimal(0))
                out[align_attr] = format_report_value(res, fmt, decimal_places=dp)
            elif kind == "avg" and vals:
                res = sum(vals, Decimal(0)) / Decimal(len(vals))
                out[align_attr] = format_report_value(res, fmt, decimal_places=dp)
            elif kind == "min" and vals:
                out[align_attr] = format_report_value(min(vals), fmt, decimal_places=dp)
            elif kind == "max" and vals:
                out[align_attr] = format_report_value(max(vals), fmt, decimal_places=dp)
    return out, lbl


def export_report_xlsx(ctx: ReportContext) -> bytes:
    import openpyxl
    from openpyxl.styles import Font, PatternFill

    wb = openpyxl.Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = ctx.title[:31]
    ws.append([c["label"] for c in ctx.columns])
    hdr_fill = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = hdr_fill

    for band in ctx.bands:
        if ctx.is_banded and ctx.show_group_header:
            banner = band.group_key if ctx.group_prefix_mode else f"{ctx.group_by_label}: {band.group_key}"
            ws.append([banner])
            ws[ws.max_row][0].font = Font(bold=True)
        for r in band.rows:
            disp = r.get("__disp") or {}
            ws.append([disp.get(c["attr_name"], "") for c in ctx.columns])
        if ctx.is_banded and band.subtotals:
            sub_row = [
                band.subtotal_label if idx == 0 else band.subtotals.get(c["attr_name"], "")
                for idx, c in enumerate(ctx.columns)
            ]
            ws.append(sub_row)
            for cell in ws[ws.max_row]:
                cell.font = Font(bold=True)
    if ctx.grand_totals:
        gt_row = [
            ctx.grand_total_label if idx == 0 else ctx.grand_totals.get(c["attr_name"], "")
            for idx, c in enumerate(ctx.columns)
        ]
        ws.append(gt_row)
        for cell in ws[ws.max_row]:
            cell.font = Font(bold=True)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


class ReportEngine:
    """App-bound reporting engine powering Web, Print Preview, WeasyPrint PDF, and openpyxl Excel."""

    def __init__(
        self,
        *,
        app_title: str,
        report_meta: dict[str, dict[str, Any]],
        print_templates_dir: Path,
        model_registry: dict[str, type[Any]],
        saved_query_meta: dict[str, Any],
        execute_saved_query: Callable[..., tuple[list[str], list[dict[str, Any]], str | None]],
        custom_queries_loader: Callable[[], Any | None] | None = None,
    ) -> None:
        self.app_title = app_title
        self.report_meta = report_meta
        self.print_templates_dir = print_templates_dir
        self.model_registry = model_registry
        self.saved_query_meta = saved_query_meta
        self.execute_saved_query = execute_saved_query
        self.custom_queries_loader = custom_queries_loader
        self._print_jinja = Environment(
            loader=FileSystemLoader(str(print_templates_dir)),
            autoescape=select_autoescape(["html", "xml"]),
        )

    def load_source_rows(
        self,
        db: Session,
        *,
        query_slug: str | None,
        table_slug: str | None,
        filter_spec: dict[str, Any] | None = None,
        query_params: dict[str, Any] | None = None,
        limit: int = 5000,
    ) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] | None = None
        if query_slug:
            if self.custom_queries_loader is not None:
                try:
                    qmod = self.custom_queries_loader()
                    if qmod is not None and hasattr(qmod, "execute_saved_query_ext"):
                        _, qrows, qnote = qmod.execute_saved_query_ext(
                            db, query_slug, limit=limit, params=query_params
                        )
                        if qnote is None:
                            rows = [norm_row(r) for r in qrows]
                except (ImportError, AttributeError, SQLAlchemyError):
                    rows = None
            if rows is None and query_slug in self.saved_query_meta:
                _, qrows, qnote = self.execute_saved_query(db, query_slug, limit=limit)
                if qnote is None:
                    rows = [norm_row(r) for r in qrows]

        if rows is None and table_slug and table_slug in self.model_registry:
            model = self.model_registry[table_slug]
            objs = list(db.execute(select(model).limit(limit)).scalars().all())
            col_names = [c.name.lower() for c in model.__table__.columns]
            rows = [{cn: getattr(obj, cn, None) for cn in col_names} for obj in objs]

        rows = rows or []
        if filter_spec:
            kind = filter_spec.get("kind")
            attr = filter_spec.get("attr")
            today = datetime.now(UTC).date()
            filtered: list[dict[str, Any]] = []
            for r in rows:
                v = r.get(attr) if attr else None
                dv = to_date_val(v)
                if kind == "null_or_after_today":
                    keep = v is None or (dv is not None and (dv >= today if filter_spec.get("inclusive") else dv > today))
                elif kind == "on_or_before_today":
                    keep = dv is not None and (dv <= today if filter_spec.get("inclusive") else dv < today)
                elif kind == "is_null":
                    keep = v is None or str(v).strip() == ""
                elif kind == "is_not_null":
                    keep = v is not None and str(v).strip() != ""
                else:
                    keep = True
                if keep:
                    filtered.append(r)
            rows = filtered
        return rows

    def build_report_context(
        self,
        db: Session,
        report_slug: str,
        query_params: dict[str, Any] | None = None,
    ) -> ReportContext:
        meta = self.report_meta[report_slug]
        cols: list[dict[str, Any]] = list(meta.get("columns", []))
        break_levels: list[dict[str, Any]] = list(meta.get("break_levels", []))

        raw_rows = self.load_source_rows(
            db,
            query_slug=meta.get("resolved_query_slug"),
            table_slug=meta.get("resolved_table_slug"),
            filter_spec=meta.get("filter_spec"),
            query_params=query_params,
        )

        lkp_cache: dict[tuple[str | None, str | None, str, str], dict[str, str]] = {}

        def _get_lkp_map(lkp: dict[str, Any]) -> dict[str, str]:
            key = (
                lkp.get("source_query_slug"),
                lkp.get("source_table_slug"),
                str(lkp["key_attr"]),
                str(lkp["display_attr"]),
            )
            if key not in lkp_cache:
                lrows = self.load_source_rows(db, query_slug=key[0], table_slug=key[1])
                lkp_cache[key] = {
                    str(lr[key[2]]): str(lr[key[3]])
                    for lr in lrows
                    if lr.get(key[2]) is not None and lr.get(key[3]) is not None
                }
            return lkp_cache[key]

        col_lkp_maps: dict[str, dict[str, str]] = {
            c["attr_name"]: _get_lkp_map(c["lookup"]) for c in cols if c.get("lookup")
        }
        bl_lkp_maps: dict[str, dict[str, str]] = {
            bl["attr_name"]: _get_lkp_map(bl["lookup"])
            for bl in break_levels
            if bl.get("lookup") and bl.get("attr_name")
        }

        for r in raw_rows:
            for attr, lmap in bl_lkp_maps.items():
                rv = r.get(attr)
                if rv is not None:
                    r[f"{attr}__group_disp"] = lmap.get(str(rv), str(rv))

        for bl in reversed(break_levels):
            ba = bl.get("attr_name")
            if ba:
                use_key = f"{ba}__group_disp" if ba in bl_lkp_maps else ba
                raw_rows.sort(
                    key=lambda r, attr=use_key: (r.get(attr) is None, str(r.get(attr) or "").lower()),  # type: ignore[misc]
                    reverse=bool(bl.get("sort_desc")),
                )

        primary_group = next((bl for bl in break_levels if bl.get("group_header") and bl.get("attr_name")), None)
        group_prefix_mode = bool(primary_group and primary_group.get("prefix_upper"))
        grouped: OrderedDict[str, list[dict[str, Any]]] = OrderedDict()
        if primary_group:
            gattr = primary_group["attr_name"]
            interval = max(1, int(primary_group.get("group_interval") or 1))
            for r in raw_rows:
                raw_g = r.get(f"{gattr}__group_disp") if gattr in bl_lkp_maps else r.get(gattr)
                s_g = "" if raw_g is None else str(raw_g).strip()
                if group_prefix_mode:
                    gval = s_g[:interval].upper() if s_g else "#"
                else:
                    gval = s_g if s_g else "(Unspecified)"
                grouped.setdefault(gval, []).append(r)
        else:
            grouped["All Records"] = raw_rows

        grp_aggs: list[dict[str, Any]] = list(meta.get("group_aggregates") or [])
        rpt_aggs: list[dict[str, Any]] = list(meta.get("report_aggregates") or [])
        numeric_attrs = [c["attr_name"] for c in cols if c.get("py_type") == "Decimal"]
        running_all: dict[str, Decimal] = {a: Decimal(0) for a in numeric_attrs}
        bands: list[ReportBand] = []

        for gkey, grows in grouped.items():
            running_group: dict[str, Decimal] = {a: Decimal(0) for a in numeric_attrs}
            prev_vals: dict[str, Any] = {}
            enriched_rows: list[dict[str, Any]] = []
            for r in grows:
                er = dict(r)
                disp: dict[str, str] = {}
                for a in numeric_attrs:
                    d = to_decimal(r.get(a))
                    if d is not None:
                        running_group[a] += d
                        running_all[a] += d
                for c in cols:
                    attr = c["attr_name"]
                    raw_v = r.get(attr)
                    if attr in col_lkp_maps and raw_v is not None:
                        shown_v: Any = col_lkp_maps[attr].get(str(raw_v), str(raw_v))
                    else:
                        shown_v = raw_v
                    if c.get("running_sum") == "over_group" and attr in running_group:
                        er[f"{attr}__running"] = running_group[attr]
                        shown_v = running_group[attr]
                    elif c.get("running_sum") == "over_all" and attr in running_all:
                        er[f"{attr}__running"] = running_all[attr]
                        shown_v = running_all[attr]
                    show_flag = True
                    if c.get("hide_duplicates"):
                        show_flag = raw_v != prev_vals.get(attr)
                        prev_vals[attr] = raw_v
                    er[f"{attr}__show"] = show_flag
                    disp[attr] = (
                        format_report_value(shown_v, c.get("format"), decimal_places=c.get("decimal_places"))
                        if show_flag
                        else ""
                    )
                er["__disp"] = disp
                enriched_rows.append(er)

            subtotals, sub_lbl = eval_aggregate_list(grows, grp_aggs) if grp_aggs else ({}, "Subtotal")
            bands.append(ReportBand(group_key=gkey, rows=enriched_rows, subtotals=subtotals, subtotal_label=sub_lbl))

        grand_totals, grand_lbl = eval_aggregate_list(raw_rows, rpt_aggs) if rpt_aggs else ({}, "Grand Total")
        chart_svgs = [
            svg
            for cspec in (meta.get("charts") or [])
            if (
                svg := build_report_chart_svg(
                    cspec,
                    raw_rows,
                    col_lkp_maps,
                    to_decimal=to_decimal,
                    format_value=format_report_value,
                )
            )
            is not None
        ]
        resolved_subtitle = resolve_report_subtitle(meta.get("header_subtitle"), query_params)

        return ReportContext(
            slug=report_slug,
            title=meta.get("label") or report_slug,
            generated_at_utc=datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
            is_banded=bool(primary_group),
            group_by_label=(primary_group.get("label") or primary_group.get("control_source")) if primary_group else None,
            columns=cols,
            bands=bands,
            grand_totals=grand_totals,
            total_rows=len(raw_rows),
            layout_mode=str(meta.get("layout_mode") or "tabular"),
            page_orientation=str(meta.get("page_orientation") or "portrait"),
            page_setup=dict(meta.get("page_setup") or {}),
            group_prefix_mode=group_prefix_mode,
            grand_total_label=grand_lbl,
            header_logo_uri=meta.get("header_logo_uri"),
            header_title=meta.get("header_title"),
            header_subtitle=resolved_subtitle,
            show_group_header=bool(meta.get("show_group_header", True)),
            chart_svgs=chart_svgs,
        )

    def render_pdf(
        self,
        html_content: str,
        *,
        allowed_roots: Sequence[Path] | None = None,
    ) -> bytes:
        roots = list(allowed_roots) if allowed_roots is not None else [self.print_templates_dir, UI_SHELL_STATIC_DIR]
        return render_weasyprint_pdf(html_content, allowed_roots=roots)

    def render_report_pdf_bytes(
        self,
        db: Session,
        report_slug: str,
        *,
        app_title: str | None = None,
        query_params: dict[str, Any] | None = None,
    ) -> bytes:
        rctx = self.build_report_context(db, report_slug, query_params=query_params)
        return self.render_context_pdf_bytes(rctx, app_title=app_title)

    def render_context_pdf_bytes(
        self,
        rctx: ReportContext,
        *,
        app_title: str | None = None,
    ) -> bytes:
        tpl = self._print_jinja.get_template(f"{rctx.slug}.html")
        raw_html = tpl.render(report=rctx, app_title=app_title or self.app_title)
        css_uri = (UI_SHELL_STATIC_DIR / "factory-print.css").as_uri()
        pdf_html = raw_html.replace('href="/static/ui-shell/factory-print.css"', f'href="{css_uri}"')
        return self.render_pdf(pdf_html)
