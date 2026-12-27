"""Pure-Python print-safe inline SVG chart renderer for MS Access ModernChart IR (FIND-077)."""

from __future__ import annotations

import html
import math
from collections.abc import Callable
from decimal import Decimal
from typing import Any

CHART_PALETTE: tuple[str, ...] = (
    "#4472C4",
    "#ED7D31",
    "#A5A5A5",
    "#FFC000",
    "#5B9BD5",
    "#70AD47",
    "#264478",
    "#9E480E",
    "#636363",
    "#997300",
    "#255E91",
    "#43682B",
)


def build_report_chart_svg(
    chart_spec: dict[str, Any],
    raw_rows: list[dict[str, Any]],
    col_lkp_maps: dict[str, dict[str, str]],
    *,
    to_decimal: Callable[[Any], Decimal | None],
    format_value: Callable[[Any, str | None], str],
) -> str | None:
    """Render a zero-dependency print-safe inline SVG chart from Access ModernChart IR."""
    axis_attr = str(chart_spec.get("axis_attr") or "").strip()
    val_attr = str(chart_spec.get("value_attr") or "").strip()
    if not axis_attr or not val_attr or not raw_rows:
        return None
    lmap = col_lkp_maps.get(axis_attr, {})
    totals: dict[str, Decimal] = {}
    for r in raw_rows:
        rv = r.get(axis_attr)
        lbl = lmap.get(str(rv), str(rv)) if rv is not None else "(Unspecified)"
        lbl = lbl.strip() or "(Unspecified)"
        dv = to_decimal(r.get(val_attr))
        if dv is None:
            continue
        totals[lbl] = totals.get(lbl, Decimal(0)) + dv
    items = [(k, v) for k, v in sorted(totals.items(), key=lambda kv: kv[0].lower()) if v > 0]
    if not items:
        return None

    ctype = str(chart_spec.get("chart_type") or "column").lower()
    title = html.escape(str(chart_spec.get("title") or "").strip())
    fmt = chart_spec.get("format")

    if ctype in ("pie", "doughnut"):
        if len(items) > 12:
            top = sorted(items, key=lambda kv: kv[1], reverse=True)
            other_sum = sum((v for _, v in top[11:]), Decimal(0))
            items = sorted(top[:11], key=lambda kv: kv[0].lower()) + [("Other", other_sum)]
        grand = float(sum((v for _, v in items), Decimal(0)))
        if grand <= 0:
            return None
        cols_per_row = min(4, max(1, len(items)))
        legend_rows = (len(items) + cols_per_row - 1) // cols_per_row
        title_y = 22 if title else 6
        legend_y0 = (title_y + 18) if title else 14
        row_h = 18
        legend_h = legend_rows * row_h
        radius = 88.0
        cx = 320.0
        cy = float(legend_y0 + legend_h + 16) + radius
        svg_h = int(cy + radius + 16)
        parts: list[str] = [
            (
                f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 {svg_h}" '
                f'role="img" aria-label="{title or "Report Chart"}" '
                f'style="width:100%;max-width:640px;height:auto;display:block;margin:0 auto;">'
            )
        ]
        if title:
            parts.append(
                f'<text x="320" y="{title_y}" text-anchor="middle" '
                f'font-family="Calibri,system-ui,Arial,sans-serif" font-size="14" '
                f'font-weight="600" fill="#595959">{title}</text>'
            )
        col_w = 560.0 / float(cols_per_row)
        for idx, (lbl, _val) in enumerate(items):
            col_c = CHART_PALETTE[idx % len(CHART_PALETTE)]
            row_i = idx // cols_per_row
            col_i = idx % cols_per_row
            lx = 48.0 + col_i * col_w
            ly = float(legend_y0 + row_i * row_h)
            short_lbl = html.escape(lbl if len(lbl) <= 20 else lbl[:19] + "…")
            parts.append(
                f'<rect x="{lx:.1f}" y="{ly - 8:.1f}" width="9" height="9" fill="{col_c}"/>'
                f'<text x="{lx + 14:.1f}" y="{ly:.1f}" font-family="Calibri,system-ui,Arial,sans-serif" '
                f'font-size="10.5" fill="#595959">{short_lbl}</text>'
            )
        if len(items) == 1:
            col_c = CHART_PALETTE[0]
            tip = html.escape(f"{items[0][0]}: {format_value(items[0][1], fmt)}")
            parts.append(
                f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius:.1f}" '
                f'fill="{col_c}" stroke="#ffffff" stroke-width="1"><title>{tip}</title></circle>'
            )
        else:
            angle = -math.pi / 2.0
            for idx, (lbl, val) in enumerate(items):
                col_c = CHART_PALETTE[idx % len(CHART_PALETTE)]
                sweep = (float(val) / grand) * 2.0 * math.pi
                end_a = angle + sweep
                x1 = cx + radius * math.cos(angle)
                y1 = cy + radius * math.sin(angle)
                x2 = cx + radius * math.cos(end_a)
                y2 = cy + radius * math.sin(end_a)
                large_arc = 1 if sweep > math.pi else 0
                pct = (float(val) / grand) * 100.0
                tip = html.escape(f"{lbl}: {format_value(val, fmt)} ({pct:.1f}%)")
                parts.append(
                    f'<path d="M {cx:.2f} {cy:.2f} L {x1:.2f} {y1:.2f} '
                    f'A {radius:.2f} {radius:.2f} 0 {large_arc} 1 {x2:.2f} {y2:.2f} Z" '
                    f'fill="{col_c}" stroke="#ffffff" stroke-width="1"><title>{tip}</title></path>'
                )
                angle = end_a
        if ctype == "doughnut":
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="44" fill="#ffffff"/>')
        parts.append("</svg>")
        return "".join(parts)

    top_items = sorted(items, key=lambda kv: kv[1], reverse=True)[:12]
    max_v = float(max(v for _, v in top_items))
    if max_v <= 0:
        return None
    bar_h = 22
    top_pad = 32 if title else 12
    svg_h = top_pad + len(top_items) * bar_h + 12
    parts = [
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 {svg_h}" '
            f'role="img" aria-label="{title or "Report Chart"}" '
            f'style="width:100%;max-width:640px;height:auto;display:block;margin:0 auto;">'
        )
    ]
    if title:
        parts.append(
            f'<text x="320" y="20" text-anchor="middle" font-family="Calibri,system-ui,Arial,sans-serif" '
            f'font-size="14" font-weight="600" fill="#595959">{title}</text>'
        )
    for idx, (lbl, val) in enumerate(top_items):
        y = top_pad + idx * bar_h
        bw = max(2.0, (float(val) / max_v) * 350.0)
        short_lbl = html.escape(lbl if len(lbl) <= 22 else lbl[:21] + "…")
        val_txt = html.escape(format_value(val, fmt))
        col_c = CHART_PALETTE[idx % len(CHART_PALETTE)]
        parts.append(
            f'<text x="155" y="{y + 13}" text-anchor="end" font-family="Calibri,system-ui,Arial,sans-serif" '
            f'font-size="10.5" fill="#475569">{short_lbl}</text>'
            f'<rect x="165" y="{y + 2}" width="{bw:.1f}" height="14" rx="2" fill="{col_c}"/>'
            f'<text x="{172 + bw:.1f}" y="{y + 13}" font-family="Calibri,system-ui,Arial,sans-serif" '
            f'font-size="10.5" fill="#334155">{val_txt}</text>'
        )
    parts.append("</svg>")
    return "".join(parts)
