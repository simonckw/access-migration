"""Pre-implemented non-design importers & two-step staging preview/commit for MS Access External Data.

Supports Excel (.xlsx), Text/CSV (.csv/.tsv/.txt), XML (.xml, XXE-hardened), and HTML Table (.html)
into existing IT-defined tables (never creates new tables per ASM-05).
Two-step flow:
  1. stage_import_preview() -> parses, maps columns, validates every row via Pydantic v2, computes
     Append/Upsert diff & error report without touching the database.
  2. commit_staged_import() -> commits all valid rows atomically via crud_service_gen (preserving
     VERSION optimistic locking and AUDIT_FIELD_LOG attribution).
"""

from __future__ import annotations

import csv
import io
import re
import secrets
import time
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from typing import Any

from openpyxl import load_workbook
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

# Bounded in-memory staging cache keyed by opaque stage_id (TTL 30 min, max 64 entries)
_STAGING_TTL_SECONDS = 1800
_MAX_STAGING_ENTRIES = 64
_STAGING_CACHE: dict[str, dict[str, Any]] = {}


class ImportParseError(ValueError):
    """Raised when an uploaded import file cannot be safely parsed."""


def _prune_staging_cache() -> None:
    now = time.time()
    expired = [k for k, v in _STAGING_CACHE.items() if now - v["created_at"] > _STAGING_TTL_SECONDS]
    for k in expired:
        _STAGING_CACHE.pop(k, None)
    while len(_STAGING_CACHE) >= _MAX_STAGING_ENTRIES:
        oldest = min(_STAGING_CACHE, key=lambda k: _STAGING_CACHE[k]["created_at"])
        _STAGING_CACHE.pop(oldest, None)


def _normalize_col_key(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", s.strip().lower()).strip("_")


def parse_excel_upload(data: bytes, *, sheet_name: str | None = None, max_rows: int = 10000) -> tuple[list[str], list[dict[str, Any]]]:
    try:
        wb = load_workbook(io.BytesIO(data), data_only=True, read_only=True)
    except Exception as exc:
        msg = f"Invalid Excel (.xlsx) file: {exc}"
        raise ImportParseError(msg) from exc

    try:
        if sheet_name and sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
        else:
            ws = wb.active
        if ws is None:
            return [], []
        it = ws.iter_rows(values_only=True)
        raw_headers = next(it, None)
        if not raw_headers:
            return [], []
        headers = [str(h).strip() if h is not None and str(h).strip() else f"col_{i + 1}" for i, h in enumerate(raw_headers)]
        rows: list[dict[str, Any]] = []
        for idx, vals in enumerate(it):
            if idx >= max_rows:
                break
            if vals is None or all(v is None or str(v).strip() == "" for v in vals):
                continue
            row_dict = {headers[i]: (vals[i] if i < len(vals) else None) for i in range(len(headers))}
            rows.append(row_dict)
        return headers, rows
    finally:
        wb.close()


def parse_csv_upload(
    data: bytes,
    *,
    delimiter: str = ",",
    encoding: str = "utf-8-sig",
    has_header: bool = True,
    max_rows: int = 10000,
) -> tuple[list[str], list[dict[str, Any]]]:
    delim_map = {"comma": ",", "tab": "\t", "semicolon": ";", "pipe": "|", ",": ",", "\t": "\t", ";": ";", "|": "|"}
    sep = delim_map.get(delimiter, ",")
    enc = encoding if encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1") else "utf-8-sig"
    try:
        text = data.decode(enc)
    except UnicodeDecodeError:
        text = data.decode("utf-8-sig", errors="replace")

    reader = csv.reader(io.StringIO(text), delimiter=sep)
    all_rows = list(reader)
    if not all_rows:
        return [], []
    if has_header:
        headers = [h.strip() or f"col_{i + 1}" for i, h in enumerate(all_rows[0])]
        data_rows = all_rows[1:]
    else:
        width = max(len(r) for r in all_rows)
        headers = [f"col_{i + 1}" for i in range(width)]
        data_rows = all_rows

    out: list[dict[str, Any]] = []
    for idx, vals in enumerate(data_rows):
        if idx >= max_rows:
            break
        if not vals or all(str(v).strip() == "" for v in vals):
            continue
        out.append({headers[i]: (vals[i] if i < len(vals) else "") for i in range(len(headers))})
    return headers, out


def parse_xml_upload(data: bytes, *, max_rows: int = 10000) -> tuple[list[str], list[dict[str, Any]]]:
    # Hard XXE/DTD protection even when optional defusedxml is not installed
    head_check = data[:4096].upper()
    if b"<!DOCTYPE" in head_check or b"<!ENTITY" in head_check:
        msg = "XML DOCTYPE/ENTITY declarations are forbidden for security (XXE prevention)."
        raise ImportParseError(msg)
    try:
        try:
            from defusedxml import ElementTree as SafeET  # type: ignore[import-not-found,import-untyped]
            root = SafeET.fromstring(data)
        except ImportError:
            root = ET.fromstring(data)
    except Exception as exc:
        msg = f"Invalid XML file: {exc}"
        raise ImportParseError(msg) from exc

    headers: list[str] = []
    seen_h: set[str] = set()
    rows: list[dict[str, Any]] = []
    for idx, elem in enumerate(list(root)):
        if idx >= max_rows:
            break
        rdict: dict[str, Any] = {}
        for child in list(elem):
            tag = child.tag.split("}", 1)[-1]
            if tag not in seen_h:
                seen_h.add(tag)
                headers.append(tag)
            rdict[tag] = child.text if child.text is not None else ""
        if rdict:
            rows.append(rdict)
    return headers, rows


class _HtmlTableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.in_table = False
        self.table_done = False
        self.in_row = False
        self.in_cell = False
        self.current_row: list[str] = []
        self.current_cell: list[str] = []
        self.rows: list[list[str]] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t == "table" and not self.table_done:
            self.in_table = True
        elif self.in_table and t == "tr":
            self.in_row = True
            self.current_row = []
        elif self.in_row and t in ("td", "th"):
            self.in_cell = True
            self.current_cell = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "table" and self.in_table:
            self.in_table = False
            self.table_done = True
        elif t == "tr" and self.in_row:
            self.in_row = False
            if any(c.strip() for c in self.current_row):
                self.rows.append(self.current_row)
        elif t in ("td", "th") and self.in_cell:
            self.in_cell = False
            self.current_row.append("".join(self.current_cell).strip())

    def handle_data(self, data: str) -> None:
        if self.in_cell:
            self.current_cell.append(data)


def parse_html_upload(data: bytes, *, max_rows: int = 10000) -> tuple[list[str], list[dict[str, Any]]]:
    parser = _HtmlTableParser()
    parser.feed(data.decode("utf-8", errors="replace"))
    if len(parser.rows) < 2:
        return (parser.rows[0] if parser.rows else []), []
    headers = [h or f"col_{i + 1}" for i, h in enumerate(parser.rows[0])]
    out: list[dict[str, Any]] = []
    for idx, vals in enumerate(parser.rows[1:]):
        if idx >= max_rows:
            break
        out.append({headers[i]: (vals[i] if i < len(vals) else "") for i in range(len(headers))})
    return headers, out


def parse_upload_by_format(
    fmt: str,
    data: bytes,
    *,
    options: dict[str, Any] | None = None,
    max_rows: int = 10000,
) -> tuple[list[str], list[dict[str, Any]]]:
    opts = options or {}
    if fmt == "excel":
        return parse_excel_upload(data, sheet_name=opts.get("sheet_name") or None, max_rows=max_rows)
    if fmt == "csv":
        return parse_csv_upload(
            data,
            delimiter=str(opts.get("delimiter") or ","),
            encoding=str(opts.get("encoding") or "utf-8-sig"),
            has_header=bool(opts.get("has_header", True)),
            max_rows=max_rows,
        )
    if fmt == "xml":
        return parse_xml_upload(data, max_rows=max_rows)
    if fmt == "html":
        return parse_html_upload(data, max_rows=max_rows)
    msg = f"Unsupported import format: {fmt}"
    raise ImportParseError(msg)


def build_column_mapping(
    source_headers: list[str],
    table_meta: dict[str, Any],
    explicit_mapping: dict[str, str] | None = None,
) -> dict[str, str]:
    """Map uploaded source column headers -> target ORM attribute names (case/punctuation-insensitive)."""
    cols = table_meta["columns"]
    by_norm: dict[str, str] = {}
    valid_attrs: set[str] = set()
    for c in cols:
        attr = c["attr_name"]
        valid_attrs.add(attr)
        by_norm[_normalize_col_key(attr)] = attr
        by_norm[_normalize_col_key(str(c["label"]))] = attr

    mapping: dict[str, str] = {}
    exp = explicit_mapping or {}
    for hdr in source_headers:
        if hdr in exp and exp[hdr] in valid_attrs:
            mapping[hdr] = exp[hdr]
        else:
            norm = _normalize_col_key(hdr)
            if norm in by_norm:
                mapping[hdr] = by_norm[norm]
    return mapping


def stage_import_preview(
    db: Session,
    *,
    app_slug: str,
    table_slug: str,
    table_meta: dict[str, Any],
    fmt: str,
    file_bytes: bytes,
    mode: str,
    actor: str,
    models_mod: Any,
    schemas_mod: Any,
    options: dict[str, Any] | None = None,
    explicit_mapping: dict[str, str] | None = None,
    max_rows: int = 10000,
) -> dict[str, Any]:
    """Step 1: Parse, map, validate via Pydantic v2, and stage rows without mutating the DB."""
    if mode not in ("append", "upsert"):
        mode = "append"

    headers, raw_rows = parse_upload_by_format(fmt, file_bytes, options=options, max_rows=max_rows)
    col_map = build_column_mapping(headers, table_meta, explicit_mapping=explicit_mapping)
    pk_attr = table_meta["pk_attr"]
    pk_col_meta = next((c for c in table_meta["columns"] if c["attr_name"] == pk_attr), None)
    pk_is_identity = bool(pk_col_meta and pk_col_meta.get("is_identity"))

    model = models_mod.MODEL_REGISTRY[table_slug]
    create_schema = schemas_mod.SCHEMA_REGISTRY[table_slug]["create"]
    update_schema = schemas_mod.SCHEMA_REGISTRY[table_slug]["update"]

    # Fetch existing PK -> version map for Upsert diffing
    existing_versions: dict[str, tuple[Any, int]] = {}
    if mode == "upsert":
        pk_col = getattr(model, pk_attr)
        ver_col = getattr(model, "version", None)
        if ver_col is not None:
            for rpk, rver in db.execute(select(pk_col, ver_col)).all():
                existing_versions[str(rpk)] = (rpk, int(rver or 1))
        else:
            for (rpk,) in db.execute(select(pk_col)).all():
                existing_versions[str(rpk)] = (rpk, 1)

    staged_ops: list[dict[str, Any]] = []
    preview_rows: list[dict[str, Any]] = []
    counts = {"insert": 0, "update": 0, "error": 0}

    for row_num, raw in enumerate(raw_rows, start=2):
        mapped: dict[str, Any] = {}
        for src_h, target_attr in col_map.items():
            val = raw.get(src_h)
            if val is not None and str(val).strip() != "":
                mapped[target_attr] = val

        pk_val = mapped.get(pk_attr)
        pk_key = str(pk_val).strip() if pk_val is not None else ""
        is_existing = mode == "upsert" and bool(pk_key) and pk_key in existing_versions

        if is_existing:
            typed_pk, cur_ver = existing_versions[pk_key]
            patch = {k: v for k, v in mapped.items() if k != pk_attr}
            patch["version"] = cur_ver
            try:
                dto = update_schema.model_validate(patch)
                validated = dto.model_dump(exclude_unset=True)
                validated["version"] = cur_ver
                staged_ops.append({"action": "update", "pk": typed_pk, "payload": validated})
                counts["update"] += 1
                if len(preview_rows) < 50:
                    preview_rows.append({"row_num": row_num, "status": "update", "pk": pk_key, "data": mapped, "error": ""})
            except ValidationError as exc:
                err_msg = "; ".join(f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" for e in exc.errors())
                counts["error"] += 1
                if len(preview_rows) < 50:
                    preview_rows.append({"row_num": row_num, "status": "error", "pk": pk_key, "data": mapped, "error": err_msg})
        else:
            create_payload = dict(mapped)
            if pk_is_identity and pk_attr in create_payload:
                create_payload.pop(pk_attr, None)
            try:
                dto = create_schema.model_validate(create_payload)
                validated = dto.model_dump(exclude_unset=True)
                staged_ops.append({"action": "insert", "pk": None, "payload": validated})
                counts["insert"] += 1
                if len(preview_rows) < 50:
                    preview_rows.append({"row_num": row_num, "status": "insert", "pk": pk_key or "(new)", "data": mapped, "error": ""})
            except ValidationError as exc:
                err_msg = "; ".join(f"{'.'.join(str(x) for x in e['loc'])}: {e['msg']}" for e in exc.errors())
                counts["error"] += 1
                if len(preview_rows) < 50:
                    preview_rows.append({"row_num": row_num, "status": "error", "pk": pk_key, "data": mapped, "error": err_msg})

    _prune_staging_cache()
    stage_id = secrets.token_urlsafe(24)
    _STAGING_CACHE[stage_id] = {
        "created_at": time.time(),
        "app_slug": app_slug,
        "table_slug": table_slug,
        "actor": actor,
        "mode": mode,
        "format": fmt,
        "column_mapping": col_map,
        "ops": staged_ops,
        "counts": counts,
    }

    return {
        "stage_id": stage_id,
        "headers": headers,
        "column_mapping": col_map,
        "total_rows": len(raw_rows),
        "counts": counts,
        "preview_rows": preview_rows,
        "mode": mode,
        "format": fmt,
    }


def commit_staged_import(
    db: Session,
    *,
    stage_id: str,
    app_slug: str,
    actor: str,
    request_id: str | None,
    crud_mod: Any,
) -> dict[str, Any]:
    """Step 2: Atomically commit staged operations via crud_service_gen with full AUDIT_FIELD_LOG."""
    _prune_staging_cache()
    entry = _STAGING_CACHE.get(stage_id)
    if not entry or entry["app_slug"] != app_slug or entry["actor"] != actor:
        msg = "Staging session expired or not found. Please re-upload and preview again."
        raise ImportParseError(msg)

    table_slug = entry["table_slug"]
    inserted = 0
    updated = 0
    try:
        for op in entry["ops"]:
            if op["action"] == "insert":
                crud_mod.create_record(db, table_slug, op["payload"], actor=actor, request_id=request_id)
                inserted += 1
            elif op["action"] == "update":
                crud_mod.update_record(db, table_slug, op["pk"], op["payload"], actor=actor, request_id=request_id)
                updated += 1
    except Exception:
        db.rollback()
        raise

    _STAGING_CACHE.pop(stage_id, None)
    return {
        "table_slug": table_slug,
        "inserted": inserted,
        "updated": updated,
        "skipped_errors": entry["counts"]["error"],
    }
