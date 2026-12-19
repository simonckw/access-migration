"""Pre-implemented non-design exporters for MS Access External Data (Excel, CSV, PDF, XML, Word, HTML, Email)."""

from __future__ import annotations

import csv
import html as html_lib
import io
import re
import smtplib
import urllib.parse
import zipfile
from datetime import UTC, datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

STATIC_PRINT_CSS_PATH = Path(__file__).resolve().parents[1] / "static" / "factory-print.css"


def _safe_xml_tag(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", name.strip())
    if not cleaned or not (cleaned[0].isalpha() or cleaned[0] == "_"):
        cleaned = f"col_{cleaned}"
    return cleaned


def _format_cell(val: Any) -> str:
    if val is None:
        return ""
    return str(val)


def export_excel_bytes(
    *,
    title: str,
    columns: list[dict[str, str]],
    rows: list[dict[str, Any]],
    app_slug: str,
    object_slug: str,
) -> tuple[bytes, str, str]:
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = re.sub(r"[\\/*?:\[\]]+", "_", title)[:31] or "Export"

    header_fill = PatternFill("solid", fgColor="F1F5F9")
    header_font = Font(bold=True, color="0F172A")

    ws.append([c["label"] for c in columns])
    for cell in ws[1]:
        cell.fill = header_fill
        cell.font = header_font

    for r in rows:
        ws.append([r.get(c["key"]) for c in columns])

    for col_idx, col_meta in enumerate(columns, start=1):
        col_letter = ws.cell(row=1, column=col_idx).column_letter
        sample_lens = [len(str(col_meta["label"]))] + [
            len(_format_cell(r.get(col_meta["key"]))) for r in rows[:200]
        ]
        ws.column_dimensions[col_letter].width = max(12, min(48, max(sample_lens) + 3))

    meta_ws = wb.create_sheet("_mig_meta")
    meta_ws.sheet_state = "hidden"
    meta_ws.append(["app_slug", app_slug])
    meta_ws.append(["object_slug", object_slug])
    meta_ws.append(["exported_at_utc", datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")])
    meta_ws.append(["row_count", len(rows)])

    buf = io.BytesIO()
    wb.save(buf)
    return (
        buf.getvalue(),
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "xlsx",
    )


def export_csv_bytes(
    *,
    columns: list[dict[str, str]],
    rows: list[dict[str, Any]],
    delimiter: str = ",",
    encoding: str = "utf-8-sig",
    include_headers: bool = True,
) -> tuple[bytes, str, str]:
    delim_map = {"comma": ",", "tab": "\t", "semicolon": ";", "pipe": "|", ",": ",", "\t": "\t", ";": ";", "|": "|"}
    sep = delim_map.get(delimiter, ",")
    enc = encoding if encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1") else "utf-8-sig"

    sio = io.StringIO()
    writer = csv.writer(sio, delimiter=sep, quoting=csv.QUOTE_MINIMAL, lineterminator="\r\n")
    if include_headers:
        writer.writerow([c["label"] for c in columns])
    for r in rows:
        writer.writerow([_format_cell(r.get(c["key"])) for c in columns])

    ext = "tsv" if sep == "\t" else "csv"
    media = "text/tab-separated-values; charset=utf-8" if sep == "\t" else "text/csv; charset=utf-8"
    return sio.getvalue().encode(enc, errors="replace"), media, ext


def export_xml_bytes(
    *,
    object_slug: str,
    columns: list[dict[str, str]],
    rows: list[dict[str, Any]],
) -> tuple[bytes, str, str]:
    row_tag = _safe_xml_tag(object_slug)
    ts = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<dataroot generated="{ts}">',
    ]
    for r in rows:
        lines.append(f"  <{row_tag}>")
        for c in columns:
            val = r.get(c["key"])
            if val is not None:
                tag = _safe_xml_tag(c["key"])
                lines.append(f"    <{tag}>{xml_escape(str(val))}</{tag}>")
        lines.append(f"  </{row_tag}>")
    lines.append("</dataroot>\n")
    return "\n".join(lines).encode("utf-8"), "application/xml; charset=utf-8", "xml"


def export_html_bytes(
    *,
    title: str,
    columns: list[dict[str, str]],
    rows: list[dict[str, Any]],
    landscape: bool = False,
) -> tuple[bytes, str, str]:
    ts = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    print_css = STATIC_PRINT_CSS_PATH.read_text(encoding="utf-8") if STATIC_PRINT_CSS_PATH.is_file() else ""
    body_cls = ' class="landscape"' if landscape else ""
    ths = "".join(f"<th>{html_lib.escape(c['label'])}</th>" for c in columns)
    trs: list[str] = []
    for r in rows:
        tds = "".join(f"<td>{html_lib.escape(_format_cell(r.get(c['key'])))}</td>" for c in columns)
        trs.append(f"<tr>{tds}</tr>")
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>{html_lib.escape(title)}</title>
  <style>{print_css}</style>
</head>
<body{body_cls}>
  <div class="report-header">
    <h1>{html_lib.escape(title)}</h1>
    <div class="report-meta">Exported {ts} &middot; {len(rows)} row(s)</div>
  </div>
  <table class="report-table">
    <thead><tr>{ths}</tr></thead>
    <tbody>{"".join(trs)}</tbody>
  </table>
</body>
</html>
"""
    return doc.encode("utf-8"), "text/html; charset=utf-8", "html"


def export_pdf_bytes(
    *,
    title: str,
    columns: list[dict[str, str]],
    rows: list[dict[str, Any]],
    landscape: bool = True,
) -> tuple[bytes, str, str]:
    html_bytes, _, _ = export_html_bytes(title=title, columns=columns, rows=rows, landscape=landscape)
    html_text = html_bytes.decode("utf-8")
    try:
        import weasyprint
        from weasyprint.urls import FatalURLFetchingError, URLFetcher

        class _LocalOnlyFetcher(URLFetcher):
            def __init__(self) -> None:
                super().__init__(allowed_protocols=("file",), allow_redirects=False, fail_on_errors=True)

            def fetch(self, url: str, headers: dict[str, str] | None = None) -> Any:
                if not url.startswith("file://"):
                    msg = f"Blocked non-local URL in PDF export: {url}"
                    raise FatalURLFetchingError(msg)
                return super().fetch(url, headers=headers)

        pdf_data = weasyprint.HTML(string=html_text, url_fetcher=_LocalOnlyFetcher()).write_pdf()
        return pdf_data, "application/pdf", "pdf"
    except (ImportError, OSError, RuntimeError):
        # Graceful fallback when WeasyPrint native libraries are unavailable in minimal envs
        return html_bytes, "text/html; charset=utf-8", "html"


def export_word_bytes(
    *,
    title: str,
    columns: list[dict[str, str]],
    rows: list[dict[str, Any]],
    mail_merge_csv: bool = False,
) -> tuple[bytes, str, str]:
    if mail_merge_csv:
        return export_csv_bytes(columns=columns, rows=rows, delimiter=",", encoding="utf-8-sig", include_headers=True)

    # Pure-Python standards-compliant OOXML (.docx) generator (works with zero optional C deps)
    ts = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"

    def _cell_xml(text: str, *, bold: bool = False, shade: str | None = None) -> str:
        shd = f'<w:shd w:val="clear" w:color="auto" w:fill="{shade}"/>' if shade else ""
        rpr = "<w:rPr><w:b/><w:sz w:val=\"18\"/></w:rPr>" if bold else "<w:rPr><w:sz w:val=\"18\"/></w:rPr>"
        return (
            f"<w:tc><w:tcPr>{shd}</w:tcPr>"
            f"<w:p><w:r>{rpr}<w:t xml:space=\"preserve\">{xml_escape(text)}</w:t></w:r></w:p></w:tc>"
        )

    hdr_row = "<w:tr>" + "".join(_cell_xml(c["label"], bold=True, shade="F1F5F9") for c in columns) + "</w:tr>"
    body_rows = [
        "<w:tr>" + "".join(_cell_xml(_format_cell(r.get(c["key"]))) for c in columns) + "</w:tr>"
        for r in rows
    ]
    tbl_borders = (
        '<w:tblBorders>'
        '<w:top w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:left w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:bottom w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:right w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="E2E8F0"/>'
        "</w:tblBorders>"
    )
    doc_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{w_ns}"><w:body>'
        f'<w:p><w:r><w:rPr><w:b/><w:sz w:val="28"/></w:rPr><w:t>{xml_escape(title)}</w:t></w:r></w:p>'
        f'<w:p><w:r><w:rPr><w:sz w:val="18"/><w:color w:val="475569"/></w:rPr>'
        f'<w:t>Exported {ts} ({len(rows)} rows)</w:t></w:r></w:p>'
        f"<w:tbl><w:tblPr>{tbl_borders}</w:tblPr>{hdr_row}{''.join(body_rows)}</w:tbl>"
        "<w:sectPr><w:pgSz w:w=\"15840\" w:h=\"12240\" w:orient=\"landscape\"/></w:sectPr>"
        "</w:body></w:document>"
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        "</Relationships>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_xml)
        zf.writestr("word/document.xml", doc_xml)
    return (
        buf.getvalue(),
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "docx",
    )


def build_mailto_url(*, to_addr: str, subject: str, body: str) -> str:
    params = urllib.parse.urlencode({"subject": subject, "body": body}, quote_via=urllib.parse.quote)
    clean_to = urllib.parse.quote(to_addr.strip(), safe="@.,;")
    return f"mailto:{clean_to}?{params}"


def send_smtp_attachment(
    *,
    smtp_host: str,
    smtp_port: int,
    from_addr: str,
    to_addr: str,
    subject: str,
    body: str,
    attachment_bytes: bytes,
    attachment_name: str,
    media_type: str,
) -> None:
    msg = EmailMessage()
    msg["From"] = from_addr
    msg["To"] = to_addr
    msg["Subject"] = subject
    msg.set_content(body)
    maintype, _, subtype = media_type.split(";")[0].partition("/")
    msg.add_attachment(
        attachment_bytes,
        maintype=maintype or "application",
        subtype=subtype or "octet-stream",
        filename=attachment_name,
    )
    with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
        server.send_message(msg)


def export_dataset(
    fmt: str,
    *,
    title: str,
    app_slug: str,
    object_slug: str,
    columns: list[dict[str, str]],
    rows: list[dict[str, Any]],
    options: dict[str, Any] | None = None,
) -> tuple[bytes, str, str]:
    opts = options or {}
    if fmt == "excel":
        return export_excel_bytes(
            title=title, columns=columns, rows=rows, app_slug=app_slug, object_slug=object_slug
        )
    if fmt == "csv":
        return export_csv_bytes(
            columns=columns,
            rows=rows,
            delimiter=str(opts.get("delimiter") or ","),
            encoding=str(opts.get("encoding") or "utf-8-sig"),
            include_headers=bool(opts.get("include_headers", True)),
        )
    if fmt == "pdf":
        return export_pdf_bytes(
            title=title,
            columns=columns,
            rows=rows,
            landscape=str(opts.get("orientation", "landscape")).lower() != "portrait",
        )
    if fmt == "xml":
        return export_xml_bytes(object_slug=object_slug, columns=columns, rows=rows)
    if fmt == "word":
        return export_word_bytes(
            title=title,
            columns=columns,
            rows=rows,
            mail_merge_csv=bool(opts.get("mail_merge_csv", False)),
        )
    if fmt == "html":
        return export_html_bytes(
            title=title,
            columns=columns,
            rows=rows,
            landscape=str(opts.get("orientation", "landscape")).lower() != "portrait",
        )
    msg = f"Unsupported export format: {fmt}"
    raise ValueError(msg)
